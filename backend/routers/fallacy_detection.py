from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Body, Depends, HTTPException, status
from pydantic import BaseModel, Field

import models
from routers.auth import get_current_user
from services.ai_engine import FALLACY_PATTERNS, ai_engine_service

router = APIRouter(prefix="/api/v1/fallacy-detection", tags=["Logical Fallacy Detection Engine"])


class SpeechTextBody(BaseModel):
    speech_text: str = Field(min_length=1, max_length=20000)


@router.get("/supported-fallacies")
def get_supported_fallacies():
    return [
        {
            "name": name,
            "explanation": meta["explanation"],
            "correction_suggestion": meta["correction"],
        }
        for name, meta in FALLACY_PATTERNS.items()
    ]


@router.post("/audit")
def audit_fallacies(
    speech_text: Optional[str] = None,
    payload: Optional[SpeechTextBody] = Body(default=None),
    current_user: models.User = Depends(get_current_user),
):
    text = (payload.speech_text if payload else speech_text or "").strip()
    if not text:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="speech_text cannot be blank.")
    res = ai_engine_service.analyze_argument(text)
    return {
        "text": text,
        "fallacies_detected_count": len(res["fallacies"]),
        "fallacies": res["fallacies"],
        "logical_consistency_score": res["logical_consistency"],
        "analysis_mode": res.get("analysis_mode", "heuristic-fallback"),
    }
