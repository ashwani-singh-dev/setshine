"""Optional cloud voices: OpenAI speech and ElevenLabs.

Both return raw 24 kHz 16-bit PCM, played by Setshine's own player so
interruption works the same as with local voices. Each request re-checks
privacy policy, because reply text is sent to the provider.
"""

from __future__ import annotations

import logging

import httpx
import numpy as np

from setshine.core.errors import PolicyViolation, SpeechSynthesisError
from setshine.core.protocols import SecretStore
from setshine.core.types import AudioClip, Location, ProviderHealth, VoiceInfo
from setshine.providers.llm.base import detail_text, error_for_status
from setshine.security.policies import PrivacyGuard

log = logging.getLogger(__name__)

SAMPLE_RATE = 24_000
OPENAI_VOICES = (
    "alloy",
    "ash",
    "ballad",
    "coral",
    "echo",
    "fable",
    "nova",
    "onyx",
    "sage",
    "shimmer",
    "verse",
)


def _pcm(data: bytes) -> AudioClip:
    if len(data) % 2:
        data = data[:-1]
    samples = np.frombuffer(data, dtype="<i2").astype(np.float32) / 32768.0
    return AudioClip(samples, SAMPLE_RATE)


class _CloudTTS:
    id = ""
    display_name = ""
    location: Location = "cloud"
    sample_rate = SAMPLE_RATE
    secret = ""

    def __init__(
        self,
        secrets: SecretStore,
        guard: PrivacyGuard,
        *,
        transport: httpx.AsyncBaseTransport | None = None,
        timeout_s: float = 30.0,
    ) -> None:
        self._secrets = secrets
        self._guard = guard
        self._client = httpx.AsyncClient(timeout=timeout_s, transport=transport)

    def _key(self) -> str:
        self._guard.check_provider(self.id, "cloud")
        key = self._secrets.get(self.secret)
        if not key:
            raise SpeechSynthesisError(
                f"{self.display_name} voice isn't set up.",
                action="Add an API key in Settings › AI Models.",
                action_id="open_models",
            )
        return key

    async def health(self) -> ProviderHealth:
        if not self._secrets.has(self.secret):
            return ProviderHealth("not-configured", "No API key")
        if not self._guard.cloud_allowed(self.id):
            return ProviderHealth("unavailable", "Not allowed in Privacy settings")
        return ProviderHealth("available")

    def _fail(self, resp: httpx.Response) -> SpeechSynthesisError:
        err = error_for_status(
            resp.status_code,
            provider=self.id,
            name=self.display_name,
            model="voice",
            detail=detail_text(resp.text),
        )
        return SpeechSynthesisError(
            err.title, reason=err.reason, action=err.action, retryable=err.retryable
        )


class OpenAISpeech(_CloudTTS):
    id = "openai_tts"
    display_name = "OpenAI"
    secret = "openai"  # name of the Keychain entry, not a value  # noqa: S105
    model = "gpt-4o-mini-tts"

    async def list_voices(self) -> list[VoiceInfo]:
        return [
            VoiceInfo(v, v.title(), "en-US", provider=self.id, tags=("cloud",))
            for v in OPENAI_VOICES
        ]

    async def synthesize(
        self, text: str, *, voice: str, speed: float = 1.0, tone: str | None = None
    ) -> AudioClip:
        key = self._key()
        body: dict[str, object] = {
            "model": self.model, "voice": voice if voice in OPENAI_VOICES else "alloy",
            "input": text, "response_format": "pcm", "speed": speed,
        }  # fmt: skip
        if tone:
            body["instructions"] = f"Speak in a natural, {tone} tone."
        resp = await self._client.post(
            "https://api.openai.com/v1/audio/speech",
            headers={"Authorization": f"Bearer {key}"},
            json=body,
        )
        if resp.status_code != 200:
            raise self._fail(resp)
        return _pcm(resp.content)


class ElevenLabsSpeech(_CloudTTS):
    id = "elevenlabs"
    display_name = "ElevenLabs"
    secret = "elevenlabs"  # name of the Keychain entry, not a value  # noqa: S105
    model = "eleven_multilingual_v2"

    async def list_voices(self) -> list[VoiceInfo]:
        try:
            key = self._key()
        except (PolicyViolation, SpeechSynthesisError):
            return []
        resp = await self._client.get(
            "https://api.elevenlabs.io/v1/voices", headers={"xi-api-key": key}
        )
        if resp.status_code != 200:
            return []
        return [
            VoiceInfo(
                v["voice_id"],
                v.get("name", v["voice_id"]),
                "multi",
                provider=self.id,
                tags=("cloud",),
            )
            for v in resp.json().get("voices", [])
            if isinstance(v, dict) and isinstance(v.get("voice_id"), str)
        ]

    async def synthesize(
        self, text: str, *, voice: str, speed: float = 1.0, tone: str | None = None
    ) -> AudioClip:
        key = self._key()
        if not voice or not voice.isalnum():
            raise SpeechSynthesisError(
                "Choose an ElevenLabs voice in Settings › Voice.", action_id="open_voice"
            )
        resp = await self._client.post(
            f"https://api.elevenlabs.io/v1/text-to-speech/{voice}",
            params={"output_format": "pcm_24000"},
            headers={"xi-api-key": key},
            json={
                "text": text,
                "model_id": self.model,
                "voice_settings": _eleven_style(tone, speed),
            },
        )
        if resp.status_code != 200:
            raise self._fail(resp)
        return _pcm(resp.content)


def _eleven_style(tone: str | None, speed: float) -> dict[str, float]:
    """More style and less stability for lively tones; steadier for calm ones."""
    lively = tone in ("excited", "cheerful", "playful")
    soft = tone in ("calm", "empathetic", "reassuring", "serious")
    return {
        "speed": speed,
        "stability": 0.35 if lively else 0.7 if soft else 0.5,
        "style": 0.6 if lively else 0.15 if soft else 0.3,
    }


def build_cloud_tts(
    provider_id: str, secrets: SecretStore, guard: PrivacyGuard
) -> OpenAISpeech | ElevenLabsSpeech:
    if provider_id == "openai_tts":
        return OpenAISpeech(secrets, guard)
    if provider_id == "elevenlabs":
        return ElevenLabsSpeech(secrets, guard)
    raise SpeechSynthesisError("That voice provider isn't known.")
