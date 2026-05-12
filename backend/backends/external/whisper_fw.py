"""Whisper FW (faster-whisper large-v3) — OpenAI-compatible /v1/audio/transcriptions."""

from __future__ import annotations

import os
from typing import Optional

import httpx


URL = os.environ.get("WHISPER_FW_URL", "").strip()
MODEL = os.environ.get("WHISPER_FW_MODEL", "Systran/faster-whisper-large-v3")
TIMEOUT = float(os.environ.get("WHISPER_REMOTE_TIMEOUT", "600"))


def enabled() -> bool:
    return bool(URL)


class WhisperFwSTTBackend:
    """Calls the faster-whisper server's /v1/audio/transcriptions."""

    model_size = "large"

    async def load_model(self, model_size: Optional[str] = None) -> None:
        pass

    def unload_model(self) -> None:
        pass

    def is_loaded(self) -> bool:
        return True

    def _is_model_cached(self, model_size: Optional[str] = None) -> bool:
        return True

    async def transcribe(self, audio_path, language=None, model_size=None):
        data = {"model": MODEL, "response_format": "json"}
        if language:
            data["language"] = language

        async with httpx.AsyncClient(timeout=TIMEOUT) as client:
            with open(audio_path, "rb") as fp:
                files = {"file": (os.path.basename(audio_path), fp, "audio/wav")}
                r = await client.post(URL, data=data, files=files)
            r.raise_for_status()
            return (r.json().get("text") or "").strip()
