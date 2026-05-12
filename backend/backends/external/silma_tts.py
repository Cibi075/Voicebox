"""SILMA TTS — POST /synthesize with base64 reference audio (zero-shot voice cloning)."""

from __future__ import annotations

import base64
import io
import os
from pathlib import Path
from typing import Optional

import httpx
import numpy as np
import soundfile as sf


URL = os.environ.get("SILMA_TTS_URL", "").strip()
TIMEOUT = float(os.environ.get("SILMA_TTS_TIMEOUT", "300"))
SPEED = float(os.environ.get("SILMA_TTS_DEFAULT_SPEED", "1.0"))


def enabled() -> bool:
    return bool(URL)


class SilmaTTSBackend:
    """Calls SILMA's /synthesize endpoint."""

    async def load_model(self, model_size: str = "default") -> None:
        pass

    def unload_model(self) -> None:
        pass

    def is_loaded(self) -> bool:
        return True

    def _is_model_cached(self, model_size: Optional[str] = None) -> bool:
        return True

    async def create_voice_prompt(self, audio_path, reference_text, use_cache=True):
        wav = Path(audio_path).read_bytes()
        return {
            "voice_type": "cloned",
            "preset_engine": "silma",
            "ref_audio_b64": base64.b64encode(wav).decode("ascii"),
            "ref_text": reference_text or "",
        }, False

    async def combine_voice_prompts(self, audio_paths, reference_texts):
        raise NotImplementedError("SILMA uses a single reference clip per profile.")

    async def generate(self, text, voice_prompt, language="en", seed=None, instruct=None):
        payload = {
            "text": text,
            "ref_audio_b64": voice_prompt.get("ref_audio_b64"),
            "ref_text": voice_prompt.get("ref_text") or "",
            "speed": SPEED,
            "seed": seed,
        }
        async with httpx.AsyncClient(timeout=TIMEOUT) as client:
            r = await client.post(URL, json=payload)
            r.raise_for_status()
            wav_bytes = r.content

        audio, sr = sf.read(io.BytesIO(wav_bytes), dtype="float32")
        if audio.ndim > 1:
            audio = audio.mean(axis=1)
        return audio, sr
