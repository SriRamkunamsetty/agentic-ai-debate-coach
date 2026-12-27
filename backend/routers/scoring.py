from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from database import get_db
from routers.auth import get_current_user
from services.ai_engine import ai_engine_service
import models
import schemas

router = APIRouter(prefix="/api/v1/scoring", tags=["Performance Scoring Engine"])


def compute_session_components(session_id: int, db: Session) -> tuple[float, float, float, float, float, bool]:
    """Derive 5 weighted score components strictly from persisted session records."""
    latest_analysis = (
        db.query(models.ArgumentAnalysis)
        .filter(models.ArgumentAnalysis.session_id == session_id)
        .order_by(models.ArgumentAnalysis.created_at.desc(), models.ArgumentAnalysis.id.desc())
        .first()
    )
    latest_metric = (
        db.query(models.PresentationMetric)
        .filter(models.PresentationMetric.session_id == session_id)
        .order_by(models.PresentationMetric.created_at.desc(), models.PresentationMetric.id.desc())
        .first()
    )
    turns = (
        db.query(models.SimulationTurn)
        .filter(models.SimulationTurn.session_id == session_id)
        .all()
    )
    has_data = bool(latest_analysis or latest_metric or turns)

    argument_quality = round(float(latest_analysis.persuasiveness_score or 0.0), 1) if latest_analysis else 0.0
    evidence_use = round(float(latest_analysis.evidence_strength or 0.0), 1) if latest_analysis else 0.0
    logic = round(float(latest_analysis.logical_consistency or 0.0), 1) if latest_analysis else 0.0
    communication = (
        round((float(latest_metric.confidence_score or 0.0) + float(latest_metric.clarity_score or 0.0) + float(latest_metric.engagement_score or 0.0)) / 3.0, 1)
        if latest_metric
        else 0.0
    )
    rebuttal_effectiveness = (
        round(sum(float(turn.rebuttal_strength_percent or 0.0) for turn in turns) / len(turns), 1)
        if turns
        else argument_quality
    )
    return argument_quality, evidence_use, logic, rebuttal_effectiveness, communication, has_data


@router.post("/calculate", response_model=schemas.WeightedScoreResponse)
def calculate_score(
    session_id: int,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Recompute and persist the authoritative weighted score from server-side session data.

    Client-supplied component scores are intentionally ignored so scores and
    certificates cannot be forged.
    """
    debate_session = (
        db.query(models.DebateSession)
        .filter(models.DebateSession.id == session_id, models.DebateSession.user_id == current_user.id)
        .first()
    )
    if not debate_session:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Debate session not found for this user.")

    arg_quality, evidence, logic, rebuttal, comms, has_data = compute_session_components(session_id, db)
    if not has_data:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Run at least one argument analysis, simulation turn, or presentation analysis before calculating a score.",
        )

    overall = ai_engine_service.calculate_weighted_score(arg_quality, evidence, logic, rebuttal, comms)
    score_rec = models.PerformanceScore(
        session_id=session_id,
        user_id=current_user.id,
        argument_quality=arg_quality,
        evidence_use=evidence,
        logical_consistency=logic,
        rebuttal_effectiveness=rebuttal,
        communication_skills=comms,
        overall_weighted_score=overall,
    )
    db.add(score_rec)
    db.commit()
    return {
        "session_id": session_id,
        "argument_quality": arg_quality,
        "evidence_use": evidence,
        "logical_consistency": logic,
        "rebuttal_effectiveness": rebuttal,
        "communication_skills": comms,
        "overall_weighted_score": overall,
    }
