"""OpenAI models served from Azure, by key.

The request is the chat-completions one the existing pipeline makes, with
`max_completion_tokens` and no temperature, which is what the reasoning
models accept. Everything specific to Azure is in this file.
"""
from __future__ import annotations

from catcore.contracts import model as contracts

from . import Answer, ModelError


def _cause(err: Exception) -> str:
    """One of the fixed causes, from the client's own classes of error."""
    import openai

    if isinstance(err, openai.APITimeoutError):
        return "model-timeout"
    if isinstance(err, openai.RateLimitError):
        return "quota" if "insufficient_quota" in str(err) else "rate-limit"
    if isinstance(err, openai.APIConnectionError | openai.InternalServerError):
        return "service-error"
    if isinstance(err, openai.AuthenticationError | openai.PermissionDeniedError | openai.NotFoundError):
        return "setup"
    return "unknown"


class AzureOpenAIModel:
    def __init__(self, settings: contracts.ModelSettings, key: str, *, timeout_s: float, retries: int) -> None:
        if not key:
            raise ModelError("setup")
        from openai import AzureOpenAI

        self._deployment = settings.deployment
        #: What a record of a call names as the model.
        self.name = settings.deployment
        self._client = AzureOpenAI(
            api_key=key,
            azure_endpoint=settings.endpoint.rstrip("/"),
            api_version=settings.api_version,
            timeout=timeout_s,
            max_retries=retries,
        )

    def ask(self, system: str, user: str, *, json: bool = False, max_tokens: int = 4000) -> Answer:
        import openai

        request: dict = {
            "model": self._deployment,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
            "max_completion_tokens": max_tokens,
        }
        if json:
            request["response_format"] = {"type": "json_object"}
        try:
            reply = self._client.chat.completions.create(**request)
        except openai.OpenAIError as err:
            raise ModelError(_cause(err)) from None
        usage = reply.usage
        return Answer(
            text=reply.choices[0].message.content or "",
            model=reply.model or self._deployment,
            tokens_in=getattr(usage, "prompt_tokens", 0) or 0,
            tokens_out=getattr(usage, "completion_tokens", 0) or 0,
        )
