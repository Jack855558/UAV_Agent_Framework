import requests

from adapters.base import LLMAdapter


class OllamaAdapter(LLMAdapter):

    def __init__(
        self,
        model="qwen2.5:3b",
        base_url="http://192.168.64.1:11434",
        timeout=120
    ):

        self.model = model
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    def generate(self, messages):

        payload = {
            "model": self.model,
            "messages": messages,
            "stream": False,
            "format": "json",
            "options": {
                "temperature": 0
            }
        }

        response = requests.post(
            f"{self.base_url}/api/chat",
            json=payload,
            timeout=self.timeout
        )

        response.raise_for_status()

        data = response.json()

        return data["message"]["content"]