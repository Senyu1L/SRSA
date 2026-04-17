from __future__ import annotations

import json
import ssl
import urllib.error
import urllib.request

from srsa.config import SRSASettings
from srsa.contracts.runtime import ModelRequest, ModelResponse

try:
    import certifi
except Exception:  # pragma: no cover - fallback when certifi is unavailable
    certifi = None

try:
    import httpx
except Exception:  # pragma: no cover - fallback when httpx is unavailable
    httpx = None

try:
    from openai import OpenAI
except Exception:  # pragma: no cover - fallback when SDK is unavailable
    OpenAI = None


class OpenAICompatibleClient:
    def __init__(self, settings: SRSASettings) -> None:
        self.settings = settings
        verify_path = certifi.where() if certifi is not None else True
        self._ssl_context = (
            ssl.create_default_context(cafile=verify_path)
            if isinstance(verify_path, str)
            else ssl.create_default_context()
        )
        self._http_client = (
            httpx.Client(verify=verify_path, timeout=self.settings.request_timeout_seconds)
            if httpx is not None
            else None
        )
        self._sdk_client = (
            OpenAI(
                api_key=self.settings.openai_api_key,
                base_url=self.settings.openai_base_url,
                timeout=self.settings.request_timeout_seconds,
                http_client=self._http_client,
            )
            if OpenAI is not None
            else None
        )

    def complete(self, request: ModelRequest) -> ModelResponse:
        if self._sdk_client is not None:
            try:
                return self._complete_with_sdk(request)
            except Exception as exc:
                raise RuntimeError(f"LLM request failed via OpenAI SDK: {exc}") from exc
        return self._complete_with_urllib(request)

    def _complete_with_sdk(self, request: ModelRequest) -> ModelResponse:
        messages = []
        if request.system_prompt:
            messages.append({"role": "system", "content": request.system_prompt})
        messages.append({"role": "user", "content": request.prompt})

        extra_args = dict(request.metadata or {})
        completion = self._sdk_client.chat.completions.create(
            model=self.settings.openai_model,
            messages=messages,
            temperature=request.temperature,
            **extra_args,
        )
        try:
            message = completion.choices[0].message.content
        except (AttributeError, IndexError) as exc:
            raise RuntimeError(f"Unexpected LLM response: {completion}") from exc
        return ModelResponse(
            content=message or "",
            metadata=completion.model_dump() if hasattr(completion, "model_dump") else {},
        )

    def _complete_with_urllib(self, request: ModelRequest) -> ModelResponse:
        payload = {
            "model": self.settings.openai_model,
            "messages": [],
            "temperature": request.temperature,
        }
        if request.metadata:
            payload.update(request.metadata)
        if request.system_prompt:
            payload["messages"].append({"role": "system", "content": request.system_prompt})
        payload["messages"].append({"role": "user", "content": request.prompt})

        req = urllib.request.Request(
            url=f"{self.settings.openai_base_url.rstrip('/')}/chat/completions",
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {self.settings.openai_api_key}",
                "Content-Type": "application/json",
            },
            method="POST",
        )

        try:
            with urllib.request.urlopen(
                req,
                timeout=self.settings.request_timeout_seconds,
                context=self._ssl_context,
            ) as response:
                data = json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="ignore")
            raise RuntimeError(f"LLM request failed: HTTP {exc.code} {detail}") from exc
        except urllib.error.URLError as exc:
            raise RuntimeError(f"LLM request failed: {exc}") from exc

        try:
            message = data["choices"][0]["message"]["content"]
        except (KeyError, IndexError) as exc:
            raise RuntimeError(f"Unexpected LLM response: {data}") from exc
        return ModelResponse(content=message, metadata=data)
