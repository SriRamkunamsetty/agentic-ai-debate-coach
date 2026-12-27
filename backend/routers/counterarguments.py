from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Body, Depends, HTTPException, status
from pydantic import BaseModel, Field

import models
from routers.auth import get_current_user
from services.ai_engine import ai_engine_service

router = APIRouter(prefix="/api/v1/counterarguments", tags=["Counterargument Generation Engine"])


class CounterargumentBody(BaseModel):
    speech_text: str = Field(min_length=1, max_length=20000)


@router.post("/generate")
def generate_counterarguments(
    speech_text: Optional[str] = None,
    payload: Optional[CounterargumentBody] = Body(default=None),
    current_user: models.User = Depends(get_current_user),
):
    text = (payload.speech_text if payload else speech_text or "").strip()
    if not text:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="speech_text cannot be blank.")
    res = ai_engine_service.analyze_argument(text)
    return {
        "claim": res["claim_identified"],
        "rebuttal_types_count": len(res["counterarguments"]),
        "rebuttals": res["counterarguments"],
        "analysis_mode": res.get("analysis_mode", "heuristic-fallback"),
    }
