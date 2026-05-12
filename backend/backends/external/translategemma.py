"""TranslateGemma — POST /translate/text and /translate/image."""

from __future__ import annotations

import os

import httpx


URL = os.environ.get("TRANSLATEGEMMA_URL", "").strip().rstrip("/")
TIMEOUT = float(os.environ.get("TRANSLATEGEMMA_TIMEOUT", "120"))


def enabled() -> bool:
    return bool(URL)


class TranslateGemmaClient:
    """Calls the TranslateGemma server's /translate/text and /translate/image endpoints."""

    async def translate_text(
        self,
        text: str,
        source_lang_code: str,
        target_lang_code: str,
        max_new_tokens: int = 200,
    ) -> str:
        payload = {
            "text": text,
            "source_lang_code": source_lang_code,
            "target_lang_code": target_lang_code,
            "max_new_tokens": max_new_tokens,
        }
        async with httpx.AsyncClient(timeout=TIMEOUT) as client:
            r = await client.post(f"{URL}/translate/text", json=payload)
            r.raise_for_status()
            return (r.json().get("translation") or "").strip()

    async def translate_image(
        self,
        image_url: str,
        source_lang_code: str,
        target_lang_code: str,
        max_new_tokens: int = 200,
    ) -> str:
        payload = {
            "url": image_url,
            "source_lang_code": source_lang_code,
            "target_lang_code": target_lang_code,
            "max_new_tokens": max_new_tokens,
        }
        async with httpx.AsyncClient(timeout=TIMEOUT) as client:
            r = await client.post(f"{URL}/translate/image", json=payload)
            r.raise_for_status()
            return (r.json().get("translation") or "").strip()
