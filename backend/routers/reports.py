from __future__ import annotations

import io
from datetime import datetime, timezone
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

import models
from config import settings
from database import get_db
from routers.auth import get_current_user
from routers.coaching import build_coaching_plan
from services.pdf_generator import build_coaching_plan_pdf, build_session_assessment_pdf

router = APIRouter(prefix="/api/v1/reports", tags=["Reports & Export System"])


def _owned_session(session_id: int, user: models.User, db: Session) -> models.DebateSession:
    session = (
        db.query(models.DebateSession)
        .filter(models.DebateSession.id == session_id, models.DebateSession.user_id == user.id)
        .first()
    )
    if not session:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Debate session not found.")
    return session


def _session_data(session_id: int, user: models.User, db: Session) -> dict:
    session = _owned_session(session_id, user, db)
    score = (
        db.query(models.PerformanceScore)
        .filter(models.PerformanceScore.session_id == session.id, models.PerformanceScore.user_id == user.id)
        .order_by(models.PerformanceScore.created_at.desc(), models.PerformanceScore.id.desc())
        .first()
    )
    metric = (
        db.query(models.PresentationMetric)
        .filter(models.PresentationMetric.session_id == session.id, models.PresentationMetric.user_id == user.id)
        .order_by(models.PresentationMetric.created_at.desc(), models.PresentationMetric.id.desc())
        .first()
    )
    analyses = (
        db.query(models.ArgumentAnalysis)
        .filter(models.ArgumentAnalysis.session_id == session.id, models.ArgumentAnalysis.user_id == user.id)
        .order_by(models.ArgumentAnalysis.created_at.asc(), models.ArgumentAnalysis.id.asc())
        .all()
    )
    turns = (
        db.query(models.SimulationTurn)
        .filter(models.SimulationTurn.session_id == session.id, models.SimulationTurn.user_id == user.id)
        .order_by(models.SimulationTurn.turn_index.asc())
        .all()
    )
    feedback = (
        db.query(models.CoachFeedback)
        .filter(models.CoachFeedback.session_id == session.id, models.CoachFeedback.learner_id == user.id)
        .order_by(models.CoachFeedback.created_at.desc())
        .all()
    )
    certificate = (
        db.query(models.Certificate)
        .filter(
            models.Certificate.session_id == session.id,
            models.Certificate.user_id == user.id,
            models.Certificate.revoked_at.is_(None),
        )
        .order_by(models.Certificate.issued_at.desc())
        .first()
    )
    fallacies = [fallacy.fallacy_type for analysis in analyses for fallacy in analysis.fallacies]
    return {
        "session": session,
        "score": score,
        "metric": metric,
        "analyses": analyses,
        "turns": turns,
        "feedback": feedback,
        "fallacies": fallacies,
        "certificate": certificate,
    }


def _report_lines(data: dict) -> list[str]:
    session = data["session"]
    score = data["score"]
    metric = data["metric"]
    certificate = data.get("certificate")
    lines = [
        "DEBATE SESSION",
        f"Topic: {session.topic}",
        f"Title: {session.title}",
        f"Format: {session.format} | Position: {session.assigned_position}",
        f"Status: {session.status}",
        f"Certificate: {certificate.certificate_id} ({certificate.score:.1f}%)" if certificate else "Certificate: Not issued",
        "",
        "PERFORMANCE SCORE",
        f"Overall weighted score: {score.overall_weighted_score:.2f}%" if score else "Overall weighted score: Not scored",
        f"Argument quality: {score.argument_quality:.2f}%" if score else "Argument quality: Not scored",
        f"Evidence use: {score.evidence_use:.2f}%" if score else "Evidence use: Not scored",
        f"Logical consistency: {score.logical_consistency:.2f}%" if score else "Logical consistency: Not scored",
        f"Rebuttal effectiveness: {score.rebuttal_effectiveness:.2f}%" if score else "Rebuttal effectiveness: Not scored",
        f"Communication skills: {score.communication_skills:.2f}%" if score else "Communication skills: Not scored",
        "",
        "PRESENTATION METRICS",
        f"Speaking pace: {metric.speech_pace_wpm:.2f} WPM" if metric else "Speaking pace: Not analyzed",
        f"Filler words: {metric.filler_words_count}" if metric else "Filler words: Not analyzed",
        f"Clarity: {metric.clarity_score:.2f}%" if metric else "Clarity: Not analyzed",
        f"Confidence: {metric.confidence_score:.2f}%" if metric else "Confidence: Not analyzed",
        f"Engagement: {metric.engagement_score:.2f}%" if metric else "Engagement: Not analyzed",
        "",
        "FALLACIES DETECTED",
        ", ".join(sorted(set(data["fallacies"]))) if data["fallacies"] else "None recorded",
        "",
        "SIMULATION TURNS",
    ]
    for turn in data["turns"]:
        lines.extend([
            f"Turn {turn.turn_index} // {turn.opponent_persona}",
            f"User argument: {turn.user_argument}",
            f"Opponent rebuttal: {turn.opponent_rebuttal}",
            f"Rebuttal strength: {turn.rebuttal_strength_percent:.1f}% | Coaching: {turn.coaching_tip}",
        ])
    if data["feedback"]:
        lines.extend(["", "COACH FEEDBACK"])
        for item in data["feedback"]:
            rating = f" ({item.rating:.1f}/100)" if item.rating is not None else ""
            lines.append(f"{item.content}{rating}")
    lines.append(f"Generated at: {datetime.now(timezone.utc).replace(tzinfo=None).isoformat(timespec='seconds')}Z")
    return lines


def generate_pdf_bytes(title: str, content_lines: list[str]) -> bytes:
    """Backward-compatible wrapper using the multi-page PDF generator."""
    from services.pdf_generator import _fallback_multipage_pdf
    return _fallback_multipage_pdf(title, content_lines)


@router.get("/export/pdf/{session_id}")
def export_pdf_report(
    session_id: int,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    data = _session_data(session_id, current_user, db)
    pdf_bytes = build_session_assessment_pdf(data, fallback_lines=_report_lines(data))
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename=logos_ai_session_{session_id}_assessment.pdf"},
    )


@router.post("/export/pdf/{session_id}/async")
def enqueue_pdf_report(
    session_id: int,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Queue PDF generation via Celery when Redis is reachable; fallback to inline build otherwise."""
    data = _session_data(session_id, current_user, db)
    try:
        from tasks import compile_pdf_report

        task = compile_pdf_report.delay(session_id, current_user.id)
        return {"status": "queued", "task_id": task.id, "session_id": session_id, "mode": "celery"}
    except Exception:
        pdf_bytes = build_session_assessment_pdf(data, fallback_lines=_report_lines(data))
        reports_dir = Path(settings.UPLOAD_DIR).resolve() / "reports"
        reports_dir.mkdir(parents=True, exist_ok=True)
        cache_path = reports_dir / f"report_{session_id}_{current_user.id}.pdf"
        cache_path.write_bytes(pdf_bytes)
        return {
            "status": "ready",
            "task_id": f"sync-{session_id}-{current_user.id}",
            "session_id": session_id,
            "mode": "sync-fallback",
            "size": len(pdf_bytes),
            "filename": f"logos_ai_session_{session_id}_assessment.pdf",
        }


@router.get("/tasks/{task_id}")
def get_report_task_status(
    task_id: str,
    current_user: models.User = Depends(get_current_user),
):
    if task_id.startswith("sync-"):
        parts = task_id.split("-")
        if len(parts) == 3 and parts[1].isdigit() and parts[2].isdigit():
            session_id, owner_id = int(parts[1]), int(parts[2])
            if owner_id != current_user.id and current_user.role != "Administrator":
                raise HTTPException(status_code=403, detail="You do not own this report task.")
            cache_path = Path(settings.UPLOAD_DIR).resolve() / "reports" / f"report_{session_id}_{owner_id}.pdf"
            return {
                "task_id": task_id,
                "status": "ready" if cache_path.exists() else "missing",
                "size": cache_path.stat().st_size if cache_path.exists() else 0,
            }
        raise HTTPException(status_code=404, detail="Report task not found.")

    try:
        from celery.result import AsyncResult
        from celery_app import celery_app

        result = AsyncResult(task_id, app=celery_app)
        payload = {"task_id": task_id, "status": result.status.lower()}
        if result.successful():
            info = result.result if isinstance(result.result, dict) else {}
            if info.get("user_id") and info["user_id"] != current_user.id and current_user.role != "Administrator":
                raise HTTPException(status_code=403, detail="You do not own this report task.")
            payload.update({"status": "ready", "size": info.get("size", 0), "filename": info.get("filename")})
        elif result.failed():
            payload.update({"status": "failed"})
        return payload
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=503, detail="Task queue backend is unavailable.") from exc


@router.get("/tasks/{task_id}/download")
def download_report_task(
    task_id: str,
    current_user: models.User = Depends(get_current_user),
):
    reports_root = (Path(settings.UPLOAD_DIR).resolve() / "reports").resolve()
    if task_id.startswith("sync-"):
        parts = task_id.split("-")
        if len(parts) != 3 or not parts[1].isdigit() or not parts[2].isdigit():
            raise HTTPException(status_code=404, detail="Report task not found.")
        session_id, owner_id = int(parts[1]), int(parts[2])
        if owner_id != current_user.id and current_user.role != "Administrator":
            raise HTTPException(status_code=403, detail="You do not own this report task.")
        path = (reports_root / f"report_{session_id}_{owner_id}.pdf").resolve()
        filename = f"logos_ai_session_{session_id}_assessment.pdf"
    else:
        try:
            from celery.result import AsyncResult
            from celery_app import celery_app

            result = AsyncResult(task_id, app=celery_app)
        except Exception as exc:
            raise HTTPException(status_code=503, detail="Task queue backend is unavailable.") from exc
        if not result.successful() or not isinstance(result.result, dict):
            raise HTTPException(status_code=409, detail="Report task is not ready for download.")
        info = result.result
        if info.get("user_id") != current_user.id and current_user.role != "Administrator":
            raise HTTPException(status_code=403, detail="You do not own this report task.")
        path = Path(str(info.get("path", ""))).resolve()
        filename = str(info.get("filename") or "logos_ai_assessment.pdf")

    if path.parent != reports_root or not path.exists():
        raise HTTPException(status_code=404, detail="Compiled report file not found.")
    return Response(
        content=path.read_bytes(),
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )


@router.get("/export/excel/{session_id}")
def export_excel_report(
    session_id: int,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    data = _session_data(session_id, current_user, db)
    try:
        from openpyxl import Workbook
        from openpyxl.styles import Font, PatternFill
    except ImportError as exc:
        raise HTTPException(status_code=503, detail="XLSX export dependency is not installed.") from exc

    session, score, metric, certificate = data["session"], data["score"], data["metric"], data.get("certificate")
    workbook = Workbook()
    header_fill = PatternFill(start_color="EEF2FF", end_color="EEF2FF", fill_type="solid")
    bold_font = Font(bold=True)

    sheet = workbook.active
    sheet.title = "Session Report"
    sheet.append(["LOGOS.AI SESSION REPORT"])
    sheet["A1"].font = Font(bold=True, size=14, color="4F46E5")
    sheet.append(["Session ID", session.id])
    sheet.append(["Topic", session.topic])
    sheet.append(["Title", session.title])
    sheet.append(["Format", session.format])
    sheet.append(["Position", session.assigned_position])
    sheet.append(["Status", session.status])
    sheet.append(["Certificate ID", certificate.certificate_id if certificate else "Not issued"])
    sheet.append([])
    sheet.append(["Metric", "Value", "Weight"])
    for cell in sheet[sheet.max_row]:
        cell.font = bold_font
        cell.fill = header_fill

    if score:
        for label, value, weight in [
            ("Argument quality", score.argument_quality, "30%"),
            ("Evidence use", score.evidence_use, "20%"),
            ("Logical consistency", score.logical_consistency, "20%"),
            ("Rebuttal effectiveness", score.rebuttal_effectiveness, "15%"),
            ("Communication skills", score.communication_skills, "15%"),
            ("Overall weighted score", score.overall_weighted_score, "100%"),
        ]:
            sheet.append([label, value, weight])
    if metric:
        sheet.append(["Speaking pace (WPM)", metric.speech_pace_wpm, "N/A"])
        sheet.append(["Filler words", metric.filler_words_count, "N/A"])
        sheet.append(["Clarity", metric.clarity_score, "N/A"])
        sheet.append(["Confidence", metric.confidence_score, "N/A"])
        sheet.append(["Engagement", metric.engagement_score, "N/A"])
        if metric.duration_seconds is not None:
            sheet.append(["Duration (seconds)", metric.duration_seconds, "N/A"])
        if metric.pause_count is not None:
            sheet.append(["Pause count", metric.pause_count, "N/A"])

    analysis_sheet = workbook.create_sheet("Argument Analyses")
    analysis_sheet.append(["ID", "Claim", "Evidence", "Reasoning", "Clarity", "Relevance", "Logic", "Persuasiveness", "Fallacies"])
    for cell in analysis_sheet[1]:
        cell.font = bold_font
        cell.fill = header_fill
    for analysis in data["analyses"]:
        fallacy_names = ", ".join(f.fallacy_type for f in (analysis.fallacies or [])) or "None"
        analysis_sheet.append([
            analysis.id,
            analysis.claim_identified,
            analysis.evidence_strength,
            analysis.reasoning_quality,
            analysis.clarity_score,
            analysis.relevance_score,
            analysis.logical_consistency,
            analysis.persuasiveness_score,
            fallacy_names,
        ])

    turns_sheet = workbook.create_sheet("Simulation Turns")
    turns_sheet.append(["Turn", "Persona", "User argument", "Opponent rebuttal", "Strength", "Coaching tip"])
    for cell in turns_sheet[1]:
        cell.font = bold_font
        cell.fill = header_fill
    for turn in data["turns"]:
        turns_sheet.append([
            turn.turn_index,
            turn.opponent_persona,
            turn.user_argument,
            turn.opponent_rebuttal,
            turn.rebuttal_strength_percent,
            turn.coaching_tip,
        ])

    feedback_sheet = workbook.create_sheet("Coach Feedback")
    feedback_sheet.append(["Coach ID", "Rating", "Feedback", "Created at"])
    for cell in feedback_sheet[1]:
        cell.font = bold_font
        cell.fill = header_fill
    for item in data["feedback"]:
        feedback_sheet.append([
            item.coach_id,
            item.rating,
            item.content,
            item.created_at.isoformat() if item.created_at else "",
        ])

    for current_sheet in workbook.worksheets:
        for column in current_sheet.columns:
            current_sheet.column_dimensions[column[0].column_letter].width = min(
                max(len(str(cell.value or "")) for cell in column) + 2, 60
            )

    output = io.BytesIO()
    workbook.save(output)
    return Response(
        content=output.getvalue(),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename=logos_ai_session_{session_id}_report.xlsx"},
    )


@router.get("/export/coaching/pdf/{user_id}")
def export_coaching_pdf_report(
    user_id: int,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You can only export your own coaching plan.")
    plan = build_coaching_plan(current_user.id, db)
    pdf_bytes = build_coaching_plan_pdf(current_user.full_name, plan)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename=logos_ai_user_{user_id}_coaching_plan.pdf"},
    )


@router.get("/export/summary/{session_id}")
def get_session_summary_report(
    session_id: int,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    data = _session_data(session_id, current_user, db)
    score, metric, certificate = data["score"], data["metric"], data.get("certificate")
    return {
        "platform": "LOGOS.AI",
        "session_id": session_id,
        "title": data["session"].title,
        "topic": data["session"].topic,
        "status": data["session"].status,
        "weighted_performance_score": score.overall_weighted_score if score else None,
        "fallacies_detected": sorted(set(data["fallacies"])),
        "speech_pace_wpm": metric.speech_pace_wpm if metric else None,
        "filler_words_count": metric.filler_words_count if metric else None,
        "certificate_id": certificate.certificate_id if certificate else None,
    }
