import time

class UsageTracker:
    def __init__(self):
        self.session_tokens_in = 0
        self.session_tokens_out = 0
        self.session_audio_seconds = 0
        self.session_tts_chars = 0
        
        # Approximate Costs (Public Pricing as of late 2024/2025)
        # OpenAI GPT-4o-mini
        self.cost_per_1m_in = 0.15
        self.cost_per_1m_out = 0.60
        # Deepgram Nova-2
        self.cost_per_min_stt = 0.0058 
        # Deepgram Aura TTS (Approx $0.015/1k chars)
        self.cost_per_1m_char = 15.00

    def add_llm_usage(self, prompt_tokens, completion_tokens):
        self.session_tokens_in += prompt_tokens
        self.session_tokens_out += completion_tokens
        
    def add_stt_usage(self, duration_seconds):
        self.session_audio_seconds += duration_seconds
        
    def add_stt_audio(self, audio_bytes_len):
        # Approx duration for 16kHz, 16-bit, 1-channel audio
        # 32000 bytes/sec
        seconds = audio_bytes_len / 32000
        self.add_stt_usage(seconds)

    def add_tts_usage(self, char_count):
        self.session_tts_chars += char_count

    def get_stats(self):
        # Calculate Costs
        cost_llm = (self.session_tokens_in / 1_000_000 * self.cost_per_1m_in) + \
                   (self.session_tokens_out / 1_000_000 * self.cost_per_1m_out)
        
        cost_stt = (self.session_audio_seconds / 60) * self.cost_per_min_stt
        
        cost_tts = (self.session_tts_chars / 1_000_000) * self.cost_per_1m_char
        
        total_cost = cost_llm + cost_stt + cost_tts
        
        return {
            "tokens_in": self.session_tokens_in,
            "tokens_out": self.session_tokens_out,
            "stt_seconds": round(self.session_audio_seconds, 2),
            "tts_chars": self.session_tts_chars,
            "total_cost": round(total_cost, 6)
        }
