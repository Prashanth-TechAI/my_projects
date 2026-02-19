import logging
import requests
from typing import Optional, List
from langchain.llms.base import LLM
from pydantic import PrivateAttr
from utils.config import settings

class GroqLLM(LLM):
    _model: str = PrivateAttr()
    _api_key: str = PrivateAttr()
    _request_timeout: int = PrivateAttr()
    def __init__(
        self,
        model: str = "llama-3.3-70b-versatile",
        api_key: Optional[str] = None,
        request_timeout: int = 30,
        **data
    ):
        super().__init__(**data)
        self._model = model
        self._api_key = api_key or settings.GROQ_API_KEY
        self._request_timeout = request_timeout

    @property
    def model(self) -> str:
        return self._model

    @property
    def _llm_type(self) -> str:
        return "groq"

    def _call(self, prompt: str, stop: Optional[List[str]] = None) -> str:
        headers = {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": "You are Homelead AI, trained on Homelead data to answers user queries."},
                {"role": "user", "content": prompt}
            ],
        }

        logging.debug(f"Sending payload to Groq API: {payload}")

        try:
            response = requests.post(
                "https://api.groq.com/openai/v1/chat/completions",
                json=payload,
                headers=headers,
                timeout=self._request_timeout,
            )
            response.raise_for_status()
            data = response.json()
            logging.debug(f"Groq API response: {data}")

            if "choices" in data and data["choices"]:
                content = data["choices"][0]["message"].get("content", "").strip()
                return content if content else "I'm sorry, I couldn't generate a response."
            else:
                return "No relevant data returned from the Groq LLM."

        except requests.exceptions.HTTPError as http_err:
            logging.error(f"HTTP error from Groq API: {http_err}")
            return "There was an HTTP error calling the LLM API."
        except requests.exceptions.Timeout:
            logging.error("Request to Groq API timed out.")
            return "The request to the LLM timed out."
        except Exception as err:
            logging.error(f"Unexpected error calling Groq API: {err}")
            return "An unexpected error occurred while processing your request."

    def predict(self, prompt: str, stop: Optional[List[str]] = None) -> str:
        return self._call(prompt, stop)
