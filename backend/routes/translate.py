"""Translation endpoint backed by the TranslateGemma server."""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from ..backends.external.translategemma import TranslateGemmaClient, enabled

router = APIRouter()


class TranslateRequest(BaseModel):
    text: str
    source_lang_code: str
    target_lang_code: str
    max_new_tokens: int = 200


class TranslateResponse(BaseModel):
    translation: str


@router.post("/translate", response_model=TranslateResponse)
async def translate(req: TranslateRequest):
    """Translate text between languages via TranslateGemma."""
    if not enabled():
        raise HTTPException(
            status_code=503,
            detail="Translation server not configured. Set TRANSLATEGEMMA_URL.",
        )

    client = TranslateGemmaClient()
    translation = await client.translate_text(
        text=req.text,
        source_lang_code=req.source_lang_code,
        target_lang_code=req.target_lang_code,
        max_new_tokens=req.max_new_tokens,
    )
    return TranslateResponse(translation=translation)
