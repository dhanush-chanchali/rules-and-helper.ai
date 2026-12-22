"""LLM providers behind one small streaming interface."""
import json
from collections.abc import Iterator
from typing import Protocol

import httpx

from app.core.config import Settings

GEMINI_OPENAI_URL = "https://generativelanguage.googleapis.com/v1beta/openai"


class ProviderError(RuntimeError):
    """The LLM could not be reached or rejected the request."""


class Provider(Protocol):
    name: str
    model: str

    def stream(self, messages: list[dict]) -> Iterator[str]: ...
    def check(self) -> str | None:
        """Return None when ready, otherwise a readable problem."""


class OllamaProvider:
    name = "ollama"

    def __init__(self, s: Settings):
        self.base, self.model = (s.llm_base_url or "http://localhost:11434").rstrip("/"), s.llm_model
        self.timeout, self.context = s.llm_timeout_seconds, s.llm_context_tokens

    def stream(self, messages):
        body = {"model": self.model, "messages": messages, "stream": True, "think": False, "keep_alive": "60m",
                "options": {"temperature": 0, "seed": 7, "num_ctx": self.context, "num_predict": 900}}
        try:
            with httpx.stream("POST", f"{self.base}/api/chat", json=body, timeout=self.timeout) as r:
                if r.status_code != 200:
                    r.read()
                    raise ProviderError(f"Ollama returned {r.status_code}: {r.text[:200]}")
                for line in r.iter_lines():
                    if line:
                        data = json.loads(line)
                        if data.get("error"):
                            raise ProviderError(f"Ollama: {data['error']}")
                        yield data.get("message", {}).get("content", "")
        except httpx.HTTPError as e:
            raise ProviderError(f"Cannot reach Ollama at {self.base} ({type(e).__name__}). Run `ollama serve`.") from e

    def check(self):
        try:
            tags = httpx.get(f"{self.base}/api/tags", timeout=3).json()["models"]
        except (httpx.HTTPError, KeyError, ValueError):
            return "Ollama is not running. Start it with `ollama serve`."
        names = {m["name"] for m in tags}
        if self.model in names or f"{self.model}:latest" in names:
            return None
        return f"Model {self.model} is not installed. Run `ollama pull {self.model}`."


class OpenAICompatibleProvider:
    def __init__(self, s: Settings, name: str, default_url: str):
        self.name, self.model = name, s.llm_model
        self.base = (s.llm_base_url or default_url).rstrip("/")
        self.key, self.timeout = s.llm_api_key, s.llm_timeout_seconds

    def stream(self, messages):
        if problem := self.check():
            raise ProviderError(problem)
        body = {"model": self.model, "messages": messages, "stream": True, "temperature": 0}
        try:
            with httpx.stream("POST", f"{self.base}/chat/completions", json=body, timeout=self.timeout,
                              headers={"Authorization": f"Bearer {self.key}"}) as r:
                if r.status_code != 200:
                    r.read()
                    raise ProviderError(f"{self.name} returned {r.status_code}: {r.text[:200]}")
                for line in r.iter_lines():
                    if line.startswith("data:") and line[5:].strip() != "[DONE]":
                        choices = json.loads(line[5:]).get("choices") or [{}]
                        yield choices[0].get("delta", {}).get("content") or ""
        except httpx.HTTPError as e:
            raise ProviderError(f"Cannot reach {self.name} ({type(e).__name__}).") from e

    def check(self):
        return None if self.key else f"LLM_API_KEY is not set for provider '{self.name}'."


def create_provider(s: Settings) -> Provider:
    if s.llm_provider == "ollama":
        return OllamaProvider(s)
    if s.llm_provider == "openai":
        return OpenAICompatibleProvider(s, "openai", "https://api.openai.com/v1")
    if s.llm_provider == "gemini":
        return OpenAICompatibleProvider(s, "gemini", GEMINI_OPENAI_URL)
    raise ValueError(f"Unknown LLM_PROVIDER: {s.llm_provider}")
