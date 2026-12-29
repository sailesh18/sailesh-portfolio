"""Chat with a real LLM through Unity Gateway (Databricks AI Gateway).

Same pattern as rag/embeddings.py: pure logic, no Streamlit. The chat completions API lives at
POST {host}/ai-gateway/mlflow/v1/chat/completions and speaks the OpenAI chat format; auth comes
from the runtime identity (WorkspaceClient), so it works unchanged inside a Databricks App.
"""
import json

import requests
from databricks.sdk import WorkspaceClient

CHAT_MODELS = {
    "llama-3-3-70b": {"service": "workspace.default.databricks-llama-3-3-70b-instruct", "label": "Llama 3.3 70B", "short": "Llama"},
    "qwen3-next-80b": {"service": "workspace.default.databricks-qwen3-next-80b-a3b-instruct", "label": "Qwen3 Next 80B", "short": "Qwen"},
    "gpt-oss-120b": {"service": "workspace.default.databricks-gpt-oss-120b", "label": "GPT-OSS 120B", "short": "GPT"},
    "gemma-3-12b": {"service": "workspace.default.databricks-gemma-3-12b", "label": "Gemma 3 12B", "short": "Gemma"},
}


def _resolve(key_or_service):
    """A CHAT_MODELS key, or a full model-service name such as workspace.default.databricks-llama-70b."""
    return CHAT_MODELS.get(key_or_service, {}).get("service", key_or_service)


class ChatClient:
    """Calls the Unity Gateway MLflow chat completions API (/ai-gateway/mlflow/v1/chat/completions)."""

    def __init__(self, model_key):
        self.service = _resolve(model_key)
        self.name = f"Databricks: {self.service}"
        self._w = WorkspaceClient()   # Apps runtime provides host + OAuth client credentials

    @property
    def _url(self):
        return f"{self._w.config.host.rstrip('/')}/ai-gateway/mlflow/v1/chat/completions"

    @property
    def _headers(self):
        return {**self._w.config.authenticate(), "Content-Type": "application/json"}

    def complete(self, messages, max_tokens=1024, temperature=0.4):
        """One shot: send the whole conversation, return the assistant text."""
        resp = requests.post(self._url, headers=self._headers, timeout=180, json={
            "model": self.service, "messages": messages,
            "max_tokens": max_tokens, "temperature": temperature,
        })
        resp.raise_for_status()
        return resp.json()["choices"][0]["message"]["content"]

    def stream(self, messages, max_tokens=1024, temperature=0.4):
        """Yield assistant text token by token (SSE). Falls back to one shot if the service
        does not answer with a stream."""
        try:
            resp = requests.post(self._url, headers=self._headers, timeout=(15, 90), stream=True, json={
                "model": self.service, "messages": messages,
                "max_tokens": max_tokens, "temperature": temperature, "stream": True,
            })
            resp.raise_for_status()
            got = False
            for line in resp.iter_lines(decode_unicode=True, chunk_size=1):
                if not line or not line.startswith("data:"):
                    continue
                payload = line[5:].strip()
                if payload == "[DONE]":
                    break
                try:
                    chunk = json.loads(payload)
                except ValueError:
                    continue
                choices = chunk.get("choices") or []
                delta = (choices[0].get("delta") or {}).get("content") if choices else None
                if delta:
                    got = True
                    yield delta
            if got:
                return
        except (requests.RequestException, KeyError):
            pass
        yield self.complete(messages, max_tokens=max_tokens, temperature=temperature)
