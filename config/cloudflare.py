"""The second AI provider: Cloudflare Workers AI.

It runs the same open models as Groq, so plans stay alike when it steps in.
Its free plan gives 10,000 "neurons" a day, about 20 trips, and then refuses
requests instead of charging. Cloudflare doesn't keep prompts or train on them.
"""

import os
import time

import requests
from dotenv import load_dotenv
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, convert_to_openai_messages
from langchain_core.outputs import ChatGeneration, ChatResult
from pydantic import SecretStr

load_dotenv()

_URL = "https://api.cloudflare.com/client/v4/accounts/{}/ai/v1/chat/completions"
_TIMEOUT_SECONDS = 90
# Cloudflare stops at 256 unless told otherwise, which cuts plans short.
_MAX_TOKENS = 8192
_USED_UP = 3036   # Their code for "today's free allowance is gone".


def _settings():
    return [(os.getenv(name) or "").strip() for name in (
        "CLOUDFLARE_ACCOUNT_ID", "CLOUDFLARE_API_TOKEN")]


def configured():
    return all(_settings())


class CloudflareError(RuntimeError):
    """`status_code` is as on Groq's errors; 0 means no answer."""

    def __init__(self, status_code, code=""):
        super().__init__(f"Cloudflare answered {status_code} {code}".strip())
        self.status_code = status_code


class ChatCloudflare(BaseChatModel):

    model_name: str
    account_id: SecretStr
    api_token: SecretStr

    @property
    def _llm_type(self):
        return "cloudflare"

    def _ask(self, messages):
        # What goes wrong is raised afresh: requests' own errors hold the
        # address, and with it the account id.
        try:
            response = requests.post(
                _URL.format(self.account_id.get_secret_value()),
                headers={"Authorization":
                         f"Bearer {self.api_token.get_secret_value()}"},
                json={
                    "model": self.model_name,
                    "messages": convert_to_openai_messages(messages),
                    "temperature": 0,
                    "max_tokens": _MAX_TOKENS,
                    "reasoning_effort": "low",
                },
                timeout=_TIMEOUT_SECONDS)
        except requests.RequestException:
            raise CloudflareError(0) from None
        try:
            reply = response.json()
        except ValueError:
            reply = {}
        if response.ok and reply.get("choices"):
            return reply
        errors = reply.get("errors") or [{}]
        code = errors[0].get("code", "") if isinstance(errors[0], dict) else ""
        error = CloudflareError(
            response.status_code, code if isinstance(code, int) else "")
        error.used_up = code == _USED_UP
        raise error

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        try:
            reply = self._ask(messages)
        except CloudflareError as error:
            busy = error.status_code == 429 or error.status_code >= 500
            if not busy or getattr(error, "used_up", False):
                raise
            time.sleep(2)
            reply = self._ask(messages)
        text = (reply["choices"][0].get("message") or {}).get("content") or ""
        return ChatResult(
            generations=[ChatGeneration(message=AIMessage(content=text))],
            llm_output={"token_usage": reply.get("usage") or {},
                        "model_name": self.model_name})


def make(model, **options):
    """The model on Cloudflare, or None if it isn't set up."""
    account_id, api_token = _settings()
    if not (account_id and api_token):
        return None
    return ChatCloudflare(model_name=f"@cf/{model}", account_id=account_id,
                          api_token=api_token, **options)
