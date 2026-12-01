"""Children's text is screened on the Kazakhstan gateway; the main provider only if it is down."""

import asyncio

import pytest

from app.config import Settings
from app.providers import ProviderError
from app.worker import Worker, gateway_moderator


class Judge:
    """A text provider that answers moderation with a fixed decision (or fails)."""

    def __init__(self, allowed=True, error=None):
        self.allowed, self.error, self.calls = allowed, error, 0

    async def generate(self, prompt, schema):
        self.calls += 1
        if self.error:
            raise ProviderError(self.error)
        return {"allowed": self.allowed}


def worker(main, moderator):
    return Worker(None, main, None, Settings(), moderator=moderator)


def test_the_gateway_screens_and_the_main_provider_is_not_asked():
    main, gateway = Judge(), Judge()
    asyncio.run(worker(main, gateway).moderate({"premise": "Ракета из картона"}))
    assert (gateway.calls, main.calls) == (1, 0)


def test_a_gateway_rejection_stands():
    main, gateway = Judge(), Judge(allowed=False)
    with pytest.raises(ProviderError) as caught:
        asyncio.run(worker(main, gateway).moderate({"premise": "плохой текст"}))
    assert caught.value.code == "student_text_rejected" and main.calls == 0


@pytest.mark.parametrize(
    "error", ["provider_unavailable", "provider_timeout", "invalid_provider_output"]
)
def test_a_broken_gateway_falls_back_to_the_main_provider(error):
    main, gateway = Judge(allowed=False), Judge(error=error)
    with pytest.raises(ProviderError) as caught:
        asyncio.run(worker(main, gateway).moderate({"premise": "плохой текст"}))
    assert caught.value.code == "student_text_rejected" and main.calls == 1  # still screened


def test_without_a_gateway_the_main_provider_screens():
    main = Judge()
    asyncio.run(worker(main, None).moderate({"premise": "Ракета"}))
    assert main.calls == 1


def test_the_gateway_is_used_only_when_configured():
    async def build(settings):
        async with gateway_moderator(settings) as moderator:
            return moderator

    assert asyncio.run(build(Settings())) is None
    configured = Settings(
        gateway_url="https://gateway.example/v1", gateway_key="secret-gateway-key"
    )
    provider = asyncio.run(build(configured))
    assert provider.http.settings.text_model == "openai/gpt-oss-safeguard-20b"
    assert provider.http.settings.api_base_url == "https://gateway.example/v1"
    assert "secret-gateway-key" not in repr(configured)


def test_the_gateway_writes_comic_text_with_thinking_off():
    import httpx

    from app.worker import configured_providers

    settings = Settings(
        provider="gateway",
        art_mode="prepared",
        gateway_url="https://gateway.example/v1",
        gateway_key="secret-gateway-key",
    )
    sent = {}

    async def run():
        async with configured_providers(settings) as (text, image):
            assert image is None  # prepared art: nothing is drawn

            async def capture(path, **kw):
                sent.update(path=path, body=kw["json"])
                return {"choices": [{"finish_reason": "stop", "message": {"content": '{"a": 1}'}}]}

            text.http.post = capture
            return await text.generate("prompt", {"type": "object"})

    assert asyncio.run(run()) == {"a": 1}
    body = sent["body"]
    assert sent["path"] == "chat/completions" and body["model"] == "moonshotai/Kimi-K2.6"
    assert body["chat_template_kwargs"] == {"enable_thinking": False, "thinking": False}
    assert body["max_completion_tokens"] == 16000 and "reasoning_effort" not in body
    assert isinstance(httpx.AsyncClient, type)


def test_the_gateway_provider_needs_prepared_art():
    with pytest.raises(ValueError, match="prepared"):
        Settings(provider="gateway", art_mode="live")
