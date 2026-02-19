import tiktoken
from openai import AsyncOpenAI
from config import settings
from utils.logging_utils import setup_logger

logger = setup_logger("LLMService")

class LLMService:
    def __init__(self):
        self.client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY)
        self.model = settings.LLM_MODEL
        self.system_prompt = settings.SYSTEM_PROMPT
        try:
             self.tokenizer = tiktoken.encoding_for_model(self.model)
        except KeyError:
             self.tokenizer = tiktoken.get_encoding("cl100k_base")

    def _count_tokens(self, text: str) -> int:
        return len(self.tokenizer.encode(text))

    async def get_response_stream(self, user_text: str, conversation_history: list = None):
        if not user_text:
            return

        # Smart Context Management: Token-based windowing
        # Rule of thumb: keep ~2000 tokens of history + prompt
        # We construct the messages list dynamically
        
        system_message = {"role": "system", "content": self.system_prompt}
        messages = [system_message]
        
        running_token_count = self._count_tokens(self.system_prompt) + self._count_tokens(user_text)
        
        # Add history if it fits
        if conversation_history:
            # We want the most recent history. 
            # Reverse iterate or just slice from end if we knew token counts.
            # Since we have clean history list, let's iterate from end and prepend until full.
            history_to_add = []
            for msg in reversed(conversation_history):
                msg_content = msg.get("content", "")
                tokens = self._count_tokens(msg_content)
                if running_token_count + tokens > 3000: # Limit safe buffer
                    break
                history_to_add.append(msg)
                running_token_count += tokens
            
            messages.extend(reversed(history_to_add))
        
        messages.append({"role": "user", "content": user_text})

        try:
            stream = await self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                max_tokens=250,
                stream=True,
                stream_options={"include_usage": True}
            )
            
            async for chunk in stream:
                if len(chunk.choices) > 0 and chunk.choices[0].delta.content:
                    yield chunk.choices[0].delta.content
                
                if chunk.usage:
                     yield {
                         "type": "usage",
                         "prompt_tokens": chunk.usage.prompt_tokens,
                         "completion_tokens": chunk.usage.completion_tokens,
                         "total_tokens": chunk.usage.total_tokens
                     }

        except Exception as e:
            logger.error(f"LLM Error: {e}")
            yield "I'm having a bit of trouble hearing you clearly, could you say that again?"
