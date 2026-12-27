from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func
from sqlalchemy.orm import Session

import models
import schemas
from config import settings
from database import get_db
from routers.auth import get_current_user, require_role
from services.ai_engine import FALLACY_PATTERNS, ai_engine_service
from services.llm_gateway import llm_gateway
from services.telemetry import telemetry_tracker

router = APIRouter(prefix="/api/v1/dashboards", tags=["Dashboard & Analytics"])


def _utc_now_naive() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _require_self(user_id: int, current_user: models.User) -> None:
    if user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You can only access your own dashboard.")


@router.get("/learner/{user_id}", response_model=schemas.LearnerDashboardResponse)
def get_learner_dashboard(
    user_id: int,
    current_user: models.User = Depends(require_role(["Learner"])),
    db: Session = Depends(get_db),
):
    _require_self(user_id, current_user)
    now = _utc_now_naive()
    week_ago = now - timedelta(days=7)
    two_weeks_ago = now - timedelta(days=14)

    completed_sessions = (
        db.query(models.DebateSession)
        .filter(models.DebateSession.user_id == user_id, models.DebateSession.status.in_(["Completed", "Ended"]))
        .all()
    )
    completed = len(completed_sessions)
    debates_this_week = sum(1 for s in completed_sessions if s.created_at and s.created_at >= week_ago)
    debates_prev_week = sum(1 for s in completed_sessions if s.created_at and two_weeks_ago <= s.created_at < week_ago)
    weekly_debates_delta = debates_this_week - debates_prev_week

    score_rows = (
        db.query(models.PerformanceScore)
        .filter(models.PerformanceScore.user_id == user_id)
        .order_by(models.PerformanceScore.created_at.asc(), models.PerformanceScore.id.asc())
        .all()
    )
    latest_scores = score_rows[-10:]
    average_score = sum(item.overall_weighted_score for item in score_rows) / len(score_rows) if score_rows else 0.0
    score_trend_delta = (
        round(score_rows[-1].overall_weighted_score - score_rows[-2].overall_weighted_score, 1)
        if len(score_rows) >= 2
        else None
    )

    metrics = db.query(models.PresentationMetric).filter(models.PresentationMetric.user_id == user_id).all()
    paced_metrics = [m for m in metrics if m.speech_pace_wpm and m.speech_pace_wpm > 0]
    average_wpm = sum(item.speech_pace_wpm for item in paced_metrics) / len(paced_metrics) if paced_metrics else None
    average_fillers = sum(item.filler_words_count for item in metrics) / len(metrics) if metrics else None

    fallacy_counts = (
        db.query(models.FallacyLog.fallacy_type, func.count(models.FallacyLog.id))
        .filter(models.FallacyLog.user_id == user_id)
        .group_by(models.FallacyLog.fallacy_type)
        .order_by(func.count(models.FallacyLog.id).desc())
        .all()
    )
    most_frequent_fallacy = fallacy_counts[0][0] if fallacy_counts else None
    most_frequent_fallacy_count = int(fallacy_counts[0][1]) if fallacy_counts else 0

    # Determine an actually avoided fallacy:
    # 1) Prefer a fallacy seen in earlier analyses that did NOT reappear in the latest 3 analyses.
    # 2) Otherwise, pick a clean supported fallacy if the user has completed at least 1 analysis without triggering it.
    top_fallacy_avoided = None
    recent_analyses = (
        db.query(models.ArgumentAnalysis)
        .filter(models.ArgumentAnalysis.user_id == user_id)
        .order_by(models.ArgumentAnalysis.created_at.desc(), models.ArgumentAnalysis.id.desc())
        .limit(15)
        .all()
    )
    if recent_analyses:
        latest_ids = {a.id for a in recent_analyses[:3]}
        older_ids = {a.id for a in recent_analyses[3:]}
        recent_types = {
            row[0]
            for row in db.query(models.FallacyLog.fallacy_type)
            .filter(models.FallacyLog.analysis_id.in_(latest_ids))
            .all()
        } if latest_ids else set()
        older_counts = (
            db.query(models.FallacyLog.fallacy_type, func.count(models.FallacyLog.id))
            .filter(models.FallacyLog.analysis_id.in_(older_ids))
            .group_by(models.FallacyLog.fallacy_type)
            .order_by(func.count(models.FallacyLog.id).desc())
            .all()
        ) if older_ids else []
        for f_type, _ in older_counts:
            if f_type not in recent_types:
                top_fallacy_avoided = f_type
                break
        if top_fallacy_avoided is None:
            ever_seen = {f_type for f_type, _ in fallacy_counts}
            for candidate in FALLACY_PATTERNS.keys():
                if candidate not in ever_seen:
                    top_fallacy_avoided = candidate
                    break

    unread = (
        db.query(models.Notification)
        .filter(models.Notification.user_id == user_id, models.Notification.is_read.is_(False))
        .count()
    )

    recommendations = []
    if average_wpm is None:
        recommendations.append("Complete a presentation analysis to establish your speaking baseline.")
    elif average_wpm > 160:
        recommendations.append("Practice deliberate pauses and target a speaking pace below 160 WPM.")
    elif average_wpm < 110:
        recommendations.append("Build a more dynamic delivery by gradually increasing your speaking pace.")
    else:
        recommendations.append("Maintain your current speaking pace and vary emphasis between claims.")
    if average_fillers is not None and average_fillers >= 3:
        recommendations.append("Replace filler words with silent pauses during rebuttal preparation.")
    if most_frequent_fallacy:
        recommendations.append(f"Review {most_frequent_fallacy} examples and rewrite affected claims.")
    if not recommendations:
        recommendations.append("Start your first debate simulation to receive personalized coaching.")

    return {
        "role": "Learner",
        "user_id": user_id,
        "total_debates_completed": completed,
        "debates_this_week": debates_this_week,
        "weekly_debates_delta": weekly_debates_delta,
        "average_overall_score": round(average_score, 2),
        "score_trend_delta": score_trend_delta,
        "recent_performance_trend": [round(item.overall_weighted_score, 2) for item in latest_scores],
        "top_fallacy_avoided": top_fallacy_avoided,
        "most_frequent_fallacy": most_frequent_fallacy,
        "most_frequent_fallacy_count": most_frequent_fallacy_count,
        "recommended_exercises": recommendations[:5],
        "total_presentations": len(metrics),
        "average_speech_pace_wpm": round(average_wpm, 2) if average_wpm is not None else None,
        "average_filler_words": round(average_fillers, 2) if average_fillers is not None else None,
        "unread_notifications": unread,
    }


@router.get("/coach/{user_id}", response_model=schemas.CoachDashboardResponse)
def get_coach_dashboard(
    user_id: int,
    current_user: models.User = Depends(require_role(["Debate Coach", "Educator", "Administrator"])),
    db: Session = Depends(get_db),
):
    _require_self(user_id, current_user)
    all_learners = (
        db.query(models.User)
        .filter(models.User.role == "Learner", models.User.is_active.is_(True))
        .order_by(models.User.full_name.asc())
        .all()
    )

    # Debate Coaches are strictly scoped to their Active CoachAssignment cohort.
    if current_user.role == "Debate Coach":
        assignments = (
            db.query(models.CoachAssignment)
            .filter(models.CoachAssignment.coach_id == current_user.id, models.CoachAssignment.status == "Active")
            .all()
        )
        assigned_ids = {a.learner_id for a in assignments}
        assignment_scope = "assigned"
        scoped_learners = [u for u in all_learners if u.id in assigned_ids]
        unassigned_learners = [
            {
                "user_id": u.id,
                "full_name": u.full_name,
                "email": u.email,
                "experience_level": u.experience_level,
            }
            for u in all_learners
            if u.id not in assigned_ids
        ]
    else:
        assignment_scope = "all"
        scoped_learners = all_learners
        unassigned_learners = []

    scoped_ids = [u.id for u in scoped_learners]
    assigned_learners_summary = []
    learner_scores = []
    pending_sessions = []

    for learner in scoped_learners:
        avg = (
            db.query(func.avg(models.PerformanceScore.overall_weighted_score))
            .filter(models.PerformanceScore.user_id == learner.id)
            .scalar()
        )
        completed_list = (
            db.query(models.DebateSession)
            .filter(models.DebateSession.user_id == learner.id, models.DebateSession.status.in_(["Completed", "Ended"]))
            .order_by(models.DebateSession.created_at.desc())
            .all()
        )
        learner_pending = [s for s in completed_list if not s.feedback]
        for s in learner_pending[:3]:
            pending_sessions.append({
                "session_id": s.id,
                "learner_id": learner.id,
                "learner_name": learner.full_name,
                "title": s.title,
                "topic": s.topic,
                "status": s.status,
            })
        avg_val = round(float(avg), 2) if avg is not None else None
        assigned_learners_summary.append({
            "user_id": learner.id,
            "full_name": learner.full_name,
            "email": learner.email,
            "experience_level": learner.experience_level,
            "average_score": avg_val,
            "completed_sessions": len(completed_list),
            "pending_evaluations": len(learner_pending),
        })
        if avg_val is not None:
            learner_scores.append({"user_id": learner.id, "full_name": learner.full_name, "average_score": avg_val})

    learner_scores.sort(key=lambda item: item["average_score"], reverse=True)

    gap_rows = (
        db.query(models.FallacyLog.fallacy_type, func.count(models.FallacyLog.id))
        .filter(models.FallacyLog.user_id.in_(scoped_ids))
        .group_by(models.FallacyLog.fallacy_type)
        .order_by(func.count(models.FallacyLog.id).desc())
        .limit(5)
        .all()
    ) if scoped_ids else []

    feedback = (
        db.query(models.CoachFeedback)
        .filter(models.CoachFeedback.coach_id == current_user.id)
        .order_by(models.CoachFeedback.created_at.desc())
        .limit(10)
        .all()
    )

    return {
        "role": current_user.role,
        "assignment_scope": assignment_scope,
        "assigned_students_count": len(scoped_learners),
        "assigned_learners": assigned_learners_summary,
        "unassigned_learners": unassigned_learners,
        "top_performers": learner_scores[:5],
        "class_skill_gaps": [row[0] for row in gap_rows],
        "pending_evaluations": sum(item["pending_evaluations"] for item in assigned_learners_summary),
        "pending_sessions": pending_sessions[:12],
        "recent_feedback": feedback,
    }


@router.get("/educator/{user_id}", response_model=schemas.EducatorDashboardResponse)
def get_educator_dashboard(
    user_id: int,
    current_user: models.User = Depends(require_role(["Educator", "Administrator"])),
    db: Session = Depends(get_db),
):
    _require_self(user_id, current_user)
    learners = (
        db.query(models.User)
        .filter(models.User.role == "Learner", models.User.is_active.is_(True))
        .all()
    )
    levels = (
        db.query(models.User.experience_level, func.count(models.User.id))
        .filter(models.User.role == "Learner", models.User.is_active.is_(True))
        .group_by(models.User.experience_level)
        .all()
    )
    topics = (
        db.query(models.DebateSession.topic, func.count(models.DebateSession.id))
        .group_by(models.DebateSession.topic)
        .order_by(func.count(models.DebateSession.id).desc())
        .limit(10)
        .all()
    )
    active_cohorts = (
        db.query(func.count(func.distinct(models.CoachAssignment.coach_id)))
        .filter(models.CoachAssignment.status == "Active")
        .scalar()
        or 0
    )
    active_classes = int(active_cohorts) if active_cohorts > 0 else (1 if learners else 0)
    avg_score = db.query(func.avg(models.PerformanceScore.overall_weighted_score)).scalar()
    total_presentations = db.query(func.count(models.PresentationMetric.id)).scalar() or 0

    rankings = []
    for learner in learners:
        l_avg = (
            db.query(func.avg(models.PerformanceScore.overall_weighted_score))
            .filter(models.PerformanceScore.user_id == learner.id)
            .scalar()
        )
        completed_count = (
            db.query(func.count(models.DebateSession.id))
            .filter(models.DebateSession.user_id == learner.id, models.DebateSession.status.in_(["Completed", "Ended"]))
            .scalar()
            or 0
        )
        rankings.append({
            "user_id": learner.id,
            "full_name": learner.full_name,
            "experience_level": learner.experience_level,
            "completed_sessions": int(completed_count),
            "average_score": round(float(l_avg), 2) if l_avg is not None else 0.0,
        })
    rankings.sort(key=lambda r: (r["average_score"], r["completed_sessions"]), reverse=True)

    return {
        "role": current_user.role,
        "active_classes": active_classes,
        "total_enrolled_students": len(learners),
        "total_presentations_analyzed": int(total_presentations),
        "average_class_score": round(float(avg_score or 0.0), 2),
        "student_rankings": rankings[:15],
        "debate_topics_assigned": [topic for topic, _ in topics],
        "topic_breakdown": [{"topic": topic, "sessions_count": int(cnt)} for topic, cnt in topics],
        "learner_count_by_level": {level or "Unknown": int(count) for level, count in levels},
    }


@router.get("/admin", response_model=schemas.AdminDashboardResponse)
def get_admin_dashboard(
    current_user: models.User = Depends(require_role(["Administrator"])),
    db: Session = Depends(get_db),
):
    snap = telemetry_tracker.get_snapshot()
    role_rows = db.query(models.User.role, func.count(models.User.id)).group_by(models.User.role).all()
    role_distribution = {role or "Unknown": int(cnt) for role, cnt in role_rows}

    llm_snap = llm_gateway.status_snapshot()
    llm_health = llm_snap["health"]

    agent_statuses = [
        {"name": "Argument & Fallacy Engine", "status": "online", "mode": llm_snap["last_provider_used"] or llm_health},
        {"name": "Toulmin 6-Part Parser", "status": "online", "mode": llm_snap["configured_providers"][0] if llm_snap["configured_providers"] else "heuristic"},
        {"name": "3-Judge WSDC/BP Panel", "status": "online", "mode": llm_snap["configured_providers"][0] if llm_snap["configured_providers"] else "heuristic-swarm"},
        {"name": "Fact Checker Agent", "status": "online", "mode": llm_snap["configured_providers"][0] if llm_snap["configured_providers"] else "regex-audit"},
        {"name": "Moderator Agent", "status": "online", "mode": "rules-engine"},
        {"name": "Speech Prosody Engine", "status": "online", "mode": settings.TRANSCRIPTION_PROVIDER},
        {"name": "Neural Voice Engine", "status": "online", "mode": settings.TTS_PROVIDER},
    ]

    recent_audits = (
        db.query(models.AuditEvent)
        .order_by(models.AuditEvent.created_at.desc(), models.AuditEvent.id.desc())
        .limit(12)
        .all()
    )

    return {
        "role": "Administrator",
        "platform_users_total": db.query(models.User).count(),
        "role_distribution": role_distribution,
        "active_assignments": db.query(models.CoachAssignment).filter(models.CoachAssignment.status == "Active").count(),
        "certificates_issued": db.query(models.Certificate).filter(models.Certificate.revoked_at.is_(None)).count(),
        "active_ai_agents": len(agent_statuses),
        "agent_statuses": agent_statuses,
        "llm_api_health": llm_health,
        "llm_failures": int(ai_engine_service.llm_failures),
        "system_latency_ms": snap["avg_latency_ms"],
        "p95_latency_ms": snap["p95_latency_ms"],
        "uptime_percentage": snap["uptime_percentage"],
        "uptime_seconds": snap["uptime_seconds"],
        "total_requests": snap["total_requests"],
        "error_5xx_count": snap["error_5xx_count"],
        "sessions_total": db.query(models.DebateSession).count(),
        "completed_sessions_total": db.query(models.DebateSession).filter(models.DebateSession.status.in_(["Completed", "Ended"])).count(),
        "recent_audit_events": recent_audits,
    }
