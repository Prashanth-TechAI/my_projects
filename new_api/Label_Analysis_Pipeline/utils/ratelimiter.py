import time
import threading
from collections import deque
from typing import Optional
from functools import wraps
import logging

logger = logging.getLogger(__name__)

class SharedGroqRateLimiter:
    
    _instance = None
    _lock = threading.Lock()
    
    def __new__(cls):
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
                    cls._instance._initialize()
        return cls._instance
    
    def _initialize(self):
        self.requests_per_minute = 30
        self.requests_per_day = 14400
        self.tokens_per_minute = 30000
        
        self.minute_calls = deque()
        self.day_calls = deque() 
        self.minute_tokens = deque()
        self.call_lock = threading.Lock()
        
        logger.info(f"Groq rate limiter initialized: {self.requests_per_minute}/min, {self.requests_per_day}/day")
    
    def can_make_request(self, estimated_tokens: int = 1000) -> tuple[bool, str]:
        with self.call_lock:
            now = time.time()
            
            self._cleanup_old_entries(now)
            
            if len(self.minute_calls) >= self.requests_per_minute:
                wait_time = 60 - (now - self.minute_calls[0])
                return False, f"Minute limit exceeded. Wait {wait_time:.1f}s"
            
            if len(self.day_calls) >= self.requests_per_day:
                return False, "Daily limit exceeded"
            
            current_minute_tokens = sum(tokens for _, tokens in self.minute_tokens)
            if current_minute_tokens + estimated_tokens > self.tokens_per_minute:
                return False, f"Token limit would be exceeded ({current_minute_tokens + estimated_tokens}/{self.tokens_per_minute})"
            
            return True, "OK"
    
    def record_request(self, actual_tokens: int = 1000):
        """Record a successful request"""
        with self.call_lock:
            now = time.time()
            
            # Record the request
            self.minute_calls.append(now)
            self.day_calls.append(now)
            self.minute_tokens.append((now, actual_tokens))
            
            logger.debug(f"Recorded Groq request: {actual_tokens} tokens. "
                        f"Minute: {len(self.minute_calls)}/{self.requests_per_minute}, "
                        f"Day: {len(self.day_calls)}/{self.requests_per_day}")
    
    def _cleanup_old_entries(self, now: float):
        while self.minute_calls and now - self.minute_calls[0] > 60:
            self.minute_calls.popleft()
        
        while self.minute_tokens and now - self.minute_tokens[0][0] > 60:
            self.minute_tokens.popleft()
        
        while self.day_calls and now - self.day_calls[0] > 86400:
            self.day_calls.popleft()
    
    def get_stats(self) -> dict:
        with self.call_lock:
            now = time.time()
            self._cleanup_old_entries(now)
            
            current_minute_tokens = sum(tokens for _, tokens in self.minute_tokens)
            
            return {
                "requests_this_minute": len(self.minute_calls),
                "requests_limit_minute": self.requests_per_minute,
                "requests_this_day": len(self.day_calls),
                "requests_limit_day": self.requests_per_day,
                "tokens_this_minute": current_minute_tokens,
                "tokens_limit_minute": self.tokens_per_minute,
                "can_make_request": self.can_make_request()[0]
            }

groq_limiter = SharedGroqRateLimiter()

def groq_rate_limit(estimated_tokens: int = 1000):
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            can_proceed, reason = groq_limiter.can_make_request(estimated_tokens)
            
            if not can_proceed:
                logger.warning(f"Groq API call blocked: {reason}")
                raise GroqRateLimitError(f"Groq API rate limit: {reason}")
            
            try:
                result = func(*args, **kwargs)
                
                actual_tokens = estimated_tokens
                if hasattr(result, 'usage') and hasattr(result.usage, 'total_tokens'):
                    actual_tokens = result.usage.total_tokens
                
                groq_limiter.record_request(actual_tokens)
                
                return result
                
            except Exception as e:
                groq_limiter.record_request(estimated_tokens // 2)
                raise
        
        return wrapper
    return decorator

class GroqRateLimitError(Exception):
    pass

groq_api_call = groq_rate_limit(1000)