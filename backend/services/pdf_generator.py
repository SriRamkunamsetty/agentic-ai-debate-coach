"""Production multi-page PDF report generator backed by ReportLab.

Produces cleanly wrapped, styled, paginated PDF reports with Page X of Y footers
for both debate session assessments and personalized coaching plans. Includes a
minimal multi-page plain-text fallback only if ReportLab is unavailable.
"""

from __future__ import annotations

import io
import textwrap
from datetime import datetime, timezone
from typing import Any, Dict, List
from xml.sax.saxutils import escape

try:
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.pdfgen import canvas as rl_canvas
    from reportlab.platypus import (
        HRFlowable,
        Paragraph,
        SimpleDocTemplate,
        Spacer,
        Table,
        TableStyle,
    )

    HAS_REPORTLAB = True
except ImportError:  # pragma: no cover - fallback only for minimal environments
    HAS_REPORTLAB = False


INDIGO = "#4F46E5"
SLATE_DARK = "#0F172A"
SLATE_TEXT = "#334155"
SLATE_MUTED = "#64748B"
BORDER_LIGHT = "#CBD5E1"
BG_SUBTLE = "#F8FAFC"
BG_HEADER = "#EEF2FF"
EMERALD = "#059669"
ROSE = "#E11D48"


def _safe(value: Any) -> str:
    return escape("" if value is None else str(value))


def _timestamp_utc() -> str:
    return datetime.now(timezone.utc).replace(tzinfo=None).strftime("%Y-%m-%d %H:%M UTC")


def _pdf_escape_raw(value: str) -> str:
    return value.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def _fallback_multipage_pdf(title: str, lines: List[str]) -> bytes:
    """Minimal multi-page plain-text PDF generator if ReportLab is unavailable."""
    wrapped: List[str] = []
    for raw in lines:
        if not raw:
            wrapped.append("")
        else:
            wrapped.extend(textwrap.wrap(raw, width=92) or [""])

    lines_per_page = 42
    pages = [wrapped[i : i + lines_per_page] for i in range(0, max(1, len(wrapped)), lines_per_page)]
    objects: List[bytes] = []

    # 1: Catalog, 2: Pages, 3: Font
    kids_refs = []
    page_objs_start = 4
    for idx in range(len(pages)):
        kids_refs.append(f"{page_objs_start + idx * 2} 0 R")

    objects.append(b"<< /Type /Catalog /Pages 2 0 R >>")
    objects.append(f"<< /Type /Pages /Kids [{' '.join(kids_refs)}] /Count {len(pages)} >>".encode())
    objects.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")

    for p_idx, page_lines in enumerate(pages, 1):
        stream = ["BT", "/F1 13 Tf", "45 795 Td", f"({_pdf_escape_raw(title[:90])}) Tj", "/F1 9 Tf", "0 -10 Td"]
        for line in page_lines:
            stream.extend(["0 -16 Td", f"({_pdf_escape_raw(line)}) Tj"])
        stream.extend(["0 -20 Td", f"(Page {p_idx} of {len(pages)}) Tj", "ET"])
        content = "\n".join(stream).encode("latin-1", "replace")
        page_num_obj = page_objs_start + (p_idx - 1) * 2
        content_num_obj = page_num_obj + 1
        objects.append(
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents {content_num_obj} 0 R "
            f"/Resources << /Font << /F1 3 0 R >> >> >>".encode()
        )
        objects.append(b"<< /Length " + str(len(content)).encode() + b" >>\nstream\n" + content + b"\nendstream")

    body = [b"%PDF-1.4\n"]
    offsets = [0]
    current = len(body[0])
    for idx, obj in enumerate(objects, 1):
        offsets.append(current)
        block = f"{idx} 0 obj\n".encode() + obj + b"\nendobj\n"
        body.append(block)
        current += len(block)

    xref_offset = current
    body.append(f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode())
    body.extend(f"{off:010d} 00000 n \n".encode() for off in offsets[1:])
    body.extend([
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n".encode(),
        str(xref_offset).encode(),
        b"\n%%EOF\n",
    ])
    return b"".join(body)


def _numbered_canvas_factory():
    """Creates a ReportLab Canvas subclass that stamps 'Page X of Y' footers."""

    class NumberedCanvas(rl_canvas.Canvas):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            self._saved_page_states: List[Dict[str, Any]] = []

        def showPage(self):
            self._saved_page_states.append(dict(self.__dict__))
            self._startPage()

        def save(self):
            total_pages = len(self._saved_page_states)
            for state in self._saved_page_states:
                self.__dict__.update(state)
                self._draw_footer(total_pages)
                super().showPage()
            super().save()

        def _draw_footer(self, total_pages: int):
            self.saveState()
            self.setStrokeColor(colors.HexColor(BORDER_LIGHT))
            self.setLineWidth(0.5)
            self.line(18 * mm, 14 * mm, A4[0] - 18 * mm, 14 * mm)
            self.setFont("Helvetica", 8)
            self.setFillColor(colors.HexColor(SLATE_MUTED))
            self.drawString(18 * mm, 9.5 * mm, "LOGOS.AI · Agentic Debate Coach & Presentation Analysis Platform")
            self.drawRightString(A4[0] - 18 * mm, 9.5 * mm, f"Page {self._pageNumber} of {total_pages}")
            self.restoreState()

    return NumberedCanvas


def _styles() -> Dict[str, Any]:
    base = getSampleStyleSheet()
    return {
        "eyebrow": ParagraphStyle(
            "Eyebrow",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=8,
            leading=10,
            textColor=colors.HexColor(INDIGO),
            spaceAfter=2,
        ),
        "title": ParagraphStyle(
            "DocTitle",
            parent=base["Title"],
            fontName="Helvetica-Bold",
            fontSize=19,
            leading=23,
            textColor=colors.HexColor(SLATE_DARK),
            alignment=0,
            spaceAfter=4,
        ),
        "subtitle": ParagraphStyle(
            "DocSubtitle",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=9,
            leading=12,
            textColor=colors.HexColor(SLATE_MUTED),
            spaceAfter=10,
        ),
        "h2": ParagraphStyle(
            "SectionHeading",
            parent=base["Heading2"],
            fontName="Helvetica-Bold",
            fontSize=11.5,
            leading=15,
            textColor=colors.HexColor(SLATE_DARK),
            spaceBefore=12,
            spaceAfter=5,
        ),
        "body": ParagraphStyle(
            "BodyText",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=8.8,
            leading=12.5,
            textColor=colors.HexColor(SLATE_TEXT),
        ),
        "body_bold": ParagraphStyle(
            "BodyBold",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=8.8,
            leading=12.5,
            textColor=colors.HexColor(SLATE_DARK),
        ),
        "small": ParagraphStyle(
            "SmallText",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=8,
            leading=11,
            textColor=colors.HexColor(SLATE_TEXT),
        ),
        "th": ParagraphStyle(
            "TableHeader",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=8,
            leading=10,
            textColor=colors.HexColor(SLATE_DARK),
        ),
    }


def _styled_table(rows: List[List[Any]], col_widths: List[float], header: bool = True) -> Table:
    tbl = Table(rows, colWidths=col_widths, repeatRows=1 if header else 0)
    commands = [
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 7),
        ("RIGHTPADDING", (0, 0), (-1, -1), 7),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor(BORDER_LIGHT)),
    ]
    if header:
        commands.append(("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(BG_HEADER)))
        commands.append(("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor(BG_SUBTLE)]))
    else:
        commands.append(("ROWBACKGROUNDS", (0, 0), (-1, -1), [colors.HexColor(BG_SUBTLE), colors.white]))
    tbl.setStyle(TableStyle(commands))
    return tbl


def _score_bar_cell(value: float, width_mm: float = 38.0) -> Table:
    pct = max(0.0, min(100.0, float(value or 0.0)))
    filled = max(0.5, (pct / 100.0) * width_mm) * mm
    empty = max(0.0, (width_mm * mm) - filled)
    color_hex = EMERALD if pct >= 80 else INDIGO if pct >= 60 else ROSE
    bar_cols = [filled, empty] if empty > 0.2 else [filled]
    bar_data = [[""] * len(bar_cols)]
    bar = Table(bar_data, colWidths=bar_cols, rowHeights=[5 * mm * 0.65])
    bar_style = [
        ("BACKGROUND", (0, 0), (0, 0), colors.HexColor(color_hex)),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ("TOPPADDING", (0, 0), (-1, -1), 0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
    ]
    if len(bar_cols) > 1:
        bar_style.append(("BACKGROUND", (1, 0), (1, 0), colors.HexColor("#E2E8F0")))
    bar.setStyle(TableStyle(bar_style))
    return bar


def build_session_assessment_pdf(data: Dict[str, Any], fallback_lines: List[str] | None = None) -> bytes:
    """Build a multi-page styled PDF assessment report for a debate session."""
    session = data["session"]
    if not HAS_REPORTLAB:
        return _fallback_multipage_pdf(
            f"LOGOS.AI ASSESSMENT REPORT // SESSION {session.id}",
            fallback_lines or [f"Session #{session.id}: {session.title}", f"Topic: {session.topic}"],
        )

    score = data.get("score")
    metric = data.get("metric")
    analyses = data.get("analyses") or []
    turns = data.get("turns") or []
    feedback = data.get("feedback") or []
    fallacies = data.get("fallacies") or []
    certificate = data.get("certificate")

    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=16 * mm,
        bottomMargin=20 * mm,
        title=f"LOGOS.AI Session {session.id} Assessment Report",
        author="LOGOS.AI",
    )
    st = _styles()
    content_w = A4[0] - 36 * mm
    story: List[Any] = []

    # Header Banner
    story.append(Paragraph("LOGOS.AI · DEBATE &amp; PRESENTATION ASSESSMENT REPORT", st["eyebrow"]))
    story.append(Paragraph(f"Session #{session.id}: {_safe(session.title)}", st["title"]))
    story.append(
        Paragraph(
            f"Generated {_timestamp_utc()} &nbsp;|&nbsp; Status: <b>{_safe(session.status)}</b> "
            f"&nbsp;|&nbsp; Format: {_safe(session.format)} &nbsp;|&nbsp; Position: {_safe(session.assigned_position)}",
            st["subtitle"],
        )
    )
    story.append(HRFlowable(width="100%", thickness=1.5, color=colors.HexColor(INDIGO), spaceAfter=8))

    # Session Overview Table
    story.append(Paragraph("1. Session Overview", st["h2"]))
    overview_rows = [
        [Paragraph("<b>Topic / Motion</b>", st["small"]), Paragraph(_safe(session.topic), st["body"])],
        [Paragraph("<b>Format</b>", st["small"]), Paragraph(_safe(session.format), st["body"])],
        [Paragraph("<b>Assigned Position</b>", st["small"]), Paragraph(_safe(session.assigned_position), st["body"])],
        [
            Paragraph("<b>Certificate Status</b>", st["small"]),
            Paragraph(
                f"Issued · <b>{_safe(certificate.certificate_id)}</b> ({certificate.score:.1f}%)"
                if certificate
                else "Not yet issued (requires Completed status &amp; overall score &ge; 80%)",
                st["body"],
            ),
        ],
    ]
    story.append(_styled_table(overview_rows, [content_w * 0.28, content_w * 0.72], header=False))

    # Weighted Performance Score
    story.append(Paragraph("2. Weighted Performance Score", st["h2"]))
    if score:
        score_rows = [
            [
                Paragraph("Dimension", st["th"]),
                Paragraph("Weight", st["th"]),
                Paragraph("Score", st["th"]),
                Paragraph("Proficiency Bar", st["th"]),
            ]
        ]
        for label, weight, val in [
            ("Argument Quality", "30%", score.argument_quality),
            ("Evidence Use", "20%", score.evidence_use),
            ("Logical Consistency", "20%", score.logical_consistency),
            ("Rebuttal Effectiveness", "15%", score.rebuttal_effectiveness),
            ("Communication Skills", "15%", score.communication_skills),
            ("Overall Weighted Score", "100%", score.overall_weighted_score),
        ]:
            style = st["body_bold"] if label.startswith("Overall") else st["body"]
            score_rows.append([
                Paragraph(label, style),
                Paragraph(weight, style),
                Paragraph(f"{float(val or 0.0):.1f}%", style),
                _score_bar_cell(val, width_mm=48.0),
            ])
        story.append(
            _styled_table(
                score_rows,
                [content_w * 0.34, content_w * 0.14, content_w * 0.16, content_w * 0.36],
            )
        )
    else:
        story.append(Paragraph("No weighted performance score recorded yet for this session.", st["body"]))

    # Presentation & Vocal Prosody Metrics
    story.append(Paragraph("3. Presentation &amp; Vocal Prosody Metrics", st["h2"]))
    if metric:
        metric_rows = [
            [Paragraph("Metric", st["th"]), Paragraph("Measured Value", st["th"]), Paragraph("Metric", st["th"]), Paragraph("Measured Value", st["th"])],
            [
                Paragraph("Speaking Pace", st["small"]),
                Paragraph(f"{metric.speech_pace_wpm:.1f} WPM", st["body_bold"]),
                Paragraph("Filler Words", st["small"]),
                Paragraph(f"{metric.filler_words_count} ({_safe(metric.filler_words_list or 'None')})", st["body"]),
            ],
            [
                Paragraph("Confidence Score", st["small"]),
                Paragraph(f"{metric.confidence_score:.1f}%", st["body_bold"]),
                Paragraph("Clarity Score", st["small"]),
                Paragraph(f"{metric.clarity_score:.1f}%", st["body_bold"]),
            ],
            [
                Paragraph("Engagement Score", st["small"]),
                Paragraph(f"{metric.engagement_score:.1f}%", st["body_bold"]),
                Paragraph("Audio Duration / Pauses", st["small"]),
                Paragraph(
                    f"{metric.duration_seconds:.1f}s · {metric.pause_count or 0} pauses"
                    if metric.duration_seconds
                    else "Transcript-only analysis",
                    st["body"],
                ),
            ],
        ]
        story.append(
            _styled_table(metric_rows, [content_w * 0.22, content_w * 0.28, content_w * 0.22, content_w * 0.28])
        )
        if getattr(metric, "ai_feedback", None):
            story.append(Spacer(1, 5))
            cleaned_feedback = metric.ai_feedback.replace("**", "").replace("\n", "<br/>")
            story.append(Paragraph(f"<b>AI Vocal Coaching Notes:</b><br/>{_safe_with_breaks(cleaned_feedback)}", st["small"]))
    else:
        story.append(Paragraph("No presentation analysis recorded for this session yet.", st["body"]))

    # Fallacies & Argument Analyses
    story.append(Paragraph("4. Argument Analyses &amp; Detected Fallacies", st["h2"]))
    if analyses:
        a_rows = [[Paragraph("#", st["th"]), Paragraph("Identified Claim", st["th"]), Paragraph("Evid. / Logic / Pers.", st["th"]), Paragraph("Fallacies Flagged", st["th"])]]
        for idx, analysis in enumerate(analyses, 1):
            f_names = ", ".join(f.fallacy_type for f in (analysis.fallacies or [])) or "None"
            scores_str = (
                f"Ev: {analysis.evidence_strength:.0f}%<br/>"
                f"Lg: {analysis.logical_consistency:.0f}%<br/>"
                f"Pr: {analysis.persuasiveness_score:.0f}%"
            )
            a_rows.append([
                Paragraph(str(idx), st["small"]),
                Paragraph(_safe(analysis.claim_identified or analysis.raw_speech_text[:280]), st["small"]),
                Paragraph(scores_str, st["small"]),
                Paragraph(_safe(f_names), st["small"]),
            ])
        story.append(_styled_table(a_rows, [content_w * 0.06, content_w * 0.50, content_w * 0.20, content_w * 0.24]))
    else:
        summary_fallacies = ", ".join(sorted(set(fallacies))) if fallacies else "None recorded"
        story.append(Paragraph(f"Fallacies detected: {_safe(summary_fallacies)}.", st["body"]))

    # Simulation Turns (automatically paginates across pages!)
    story.append(Paragraph(f"5. Debate Simulation Turns ({len(turns)})", st["h2"]))
    if turns:
        t_rows = [[Paragraph("Turn", st["th"]), Paragraph("User Argument", st["th"]), Paragraph("AI Opponent Rebuttal", st["th"]), Paragraph("Strength &amp; Coaching", st["th"])]]
        for turn in turns:
            t_rows.append([
                Paragraph(f"<b>#{turn.turn_index}</b><br/>{_safe(turn.opponent_persona)}", st["small"]),
                Paragraph(_safe(turn.user_argument), st["small"]),
                Paragraph(_safe(turn.opponent_rebuttal), st["small"]),
                Paragraph(f"<b>{turn.rebuttal_strength_percent:.1f}%</b><br/>{_safe(turn.coaching_tip)}", st["small"]),
            ])
        story.append(_styled_table(t_rows, [content_w * 0.14, content_w * 0.28, content_w * 0.34, content_w * 0.24]))
    else:
        story.append(Paragraph("No simulation turns recorded in this session.", st["body"]))

    # Coach Feedback
    if feedback:
        story.append(Paragraph(f"6. Coach Feedback ({len(feedback)})", st["h2"]))
        fb_rows = [[Paragraph("Rating", st["th"]), Paragraph("Feedback", st["th"]), Paragraph("Date", st["th"])]]
        for item in feedback:
            rating = f"{item.rating:.1f}/100" if item.rating is not None else "—"
            date_str = item.created_at.strftime("%Y-%m-%d") if item.created_at else "—"
            fb_rows.append([
                Paragraph(rating, st["body_bold"]),
                Paragraph(_safe(item.content), st["small"]),
                Paragraph(date_str, st["small"]),
            ])
        story.append(_styled_table(fb_rows, [content_w * 0.16, content_w * 0.68, content_w * 0.16]))

    doc.build(story, canvasmaker=_numbered_canvas_factory())
    return buf.getvalue()


def _safe_with_breaks(text: str) -> str:
    return "<br/>".join(_safe(part) for part in text.split("<br/>"))


def build_coaching_plan_pdf(user_name: str, plan: Dict[str, Any]) -> bytes:
    """Build a styled multi-page PDF report for a user's personalized coaching plan."""
    lines = [
        "COACHING PROFILE & PROGRESS SUMMARY",
        f"User: {user_name}",
        f"Status: {plan['progress_status']}",
        "",
        "SKILL GAP SUMMARY",
        plan["skill_gap_summary"],
        "",
        "TARGETED RECOMMENDATIONS",
        *[f"- {r}" for r in plan["targeted_recommendations"]],
        "",
        "LEARNING PATH",
        *[f"{idx}. {s}" for idx, s in enumerate(plan["learning_path_steps"], 1)],
    ]
    if not HAS_REPORTLAB:
        return _fallback_multipage_pdf("LOGOS.AI COACHING PROGRESS REPORT", lines)

    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=16 * mm,
        bottomMargin=20 * mm,
        title=f"LOGOS.AI Coaching Plan - {user_name}",
        author="LOGOS.AI",
    )
    st = _styles()
    content_w = A4[0] - 36 * mm
    story: List[Any] = [
        Paragraph("LOGOS.AI · PERSONALIZED COACHING REPORT", st["eyebrow"]),
        Paragraph(f"Coaching Plan for {_safe(user_name)}", st["title"]),
        Paragraph(f"Generated {_timestamp_utc()} &nbsp;|&nbsp; Level: <b>{_safe(plan['progress_status'])}</b>", st["subtitle"]),
        HRFlowable(width="100%", thickness=1.5, color=colors.HexColor(INDIGO), spaceAfter=10),
        Paragraph("1. Skill Gap Summary", st["h2"]),
        Paragraph(_safe(plan["skill_gap_summary"]), st["body"]),
        Paragraph("2. Targeted Recommendations", st["h2"]),
    ]

    rec_rows = [[Paragraph("#", st["th"]), Paragraph("Actionable Recommendation", st["th"])]]
    for idx, rec in enumerate(plan["targeted_recommendations"], 1):
        rec_rows.append([Paragraph(str(idx), st["body_bold"]), Paragraph(_safe(rec), st["body"])])
    story.append(_styled_table(rec_rows, [content_w * 0.08, content_w * 0.92]))

    story.append(Paragraph("3. Structured Learning Path", st["h2"]))
    path_rows = [[Paragraph("Step", st["th"]), Paragraph("Module / Focus Area", st["th"])]]
    for idx, step in enumerate(plan["learning_path_steps"], 1):
        path_rows.append([Paragraph(f"Step {idx}", st["body_bold"]), Paragraph(_safe(step), st["body"])])
    story.append(_styled_table(path_rows, [content_w * 0.16, content_w * 0.84]))

    doc.build(story, canvasmaker=_numbered_canvas_factory())
    return buf.getvalue()
