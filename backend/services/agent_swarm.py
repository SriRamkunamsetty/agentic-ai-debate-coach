"""Multi-Agent Debate & Tournament Adjudication Swarm.

Provides specialized agentic roles for tournament sparring:
1. ModeratorAgent: Enforces rules, length thresholds, and resolution scope.
2. FactCheckerAgent: Evaluates empirical claims & citations (LLM-backed when
   configured, honest regex attribution audit otherwise).
3. TournamentJudgePanel: 3-Judge WSDC/BP panel (Matter, Manner, Method)
   evaluating argument substance, fallacies, evidence, and responsiveness.
   Uses the unified LLM gateway when configured, with an unbiased quality-based
   heuristic fallback (no hardcoded Negative head start).
"""

from __future__ import annotations

import re
from typing import Any, Dict, List

try:
    from services.ai_engine import FALLACY_PATTERNS
except ImportError:  # pragma: no cover
    FALLACY_PATTERNS = {}

try:
    from services.llm_gateway import llm_gateway
except ImportError:  # pragma: no cover
    llm_gateway = None


def _count_fallacies(text: str) -> int:
    total = 0
    for meta in FALLACY_PATTERNS.values():
        if any(re.search(p, text, flags=re.IGNORECASE | re.DOTALL) for p in meta["patterns"]):
            total += 1
    return total


def _count_evidence_signals(text: str) -> int:
    patterns = (
        r"\b\d+(?:\.\d+)?%",
        r"\$\d+(?:\.\d+)?",
        r"\b(?:study|studies|research|survey|report|data|trial|experiment|according to|evidence|peer[- ]reviewed|citation)\b",
    )
    return sum(len(re.findall(p, text, flags=re.IGNORECASE)) for p in patterns)


def _count_logic_connectors(text: str) -> int:
    return len(re.findall(r"\b(?:because|therefore|thus|hence|consequently|however|whereas|although|unless|evidence shows)\b", text, flags=re.IGNORECASE))


class ModeratorAgent:
    """Oversees debate structure, turn sequencing, and parliamentary order."""

    def validate_speech_compliance(self, speech_text: str, topic: str) -> Dict[str, Any]:
        words = speech_text.split()
        word_count = len(words)
        topic_keywords = [w.lower() for w in re.findall(r"\b\w{4,}\b", topic)]
        matches = [kw for kw in topic_keywords if kw in speech_text.lower()]
        relevance_score = min(100.0, max(20.0, (len(matches) / max(1, len(topic_keywords))) * 120.0))

        warnings: List[str] = []
        if word_count < 25:
            warnings.append("Speech length is below standard competitive debate threshold (minimum 25 words).")
        if relevance_score < 40.0:
            warnings.append(f"Speech deviates substantially from the core resolution: '{topic}'.")

        return {
            "compliant": len(warnings) == 0,
            "word_count": word_count,
            "topic_relevance_percent": round(relevance_score, 1),
            "warnings": warnings,
            "moderator_directive": "Proceed to cross-examination or rebuttal." if not warnings else warnings[0],
        }


class FactCheckerAgent:
    """Audits empirical claims, statistics, and source attributions."""

    def _audit_with_llm(self, speech_text: str, topic: str) -> Dict[str, Any] | None:
        if llm_gateway is None:
            return None
        system_prompt = (
            "You are an impartial debate fact-checker. Extract every factual, statistical, historical, "
            "or cited assertion in the speech. Evaluate plausibility and whether it has credible attribution. "
            "Never fabricate citations or claim external database lookups you did not perform. "
            "Return strict JSON with exact keys:\n"
            '{"factual_assertions_detected": int, "evidence_truth_index": 0-100, '
            '"claims": [{"assertion": str, "status": "Plausible & Attributed|Unverified Empirical Claim|Questionable / Needs Citation", '
            '"confidence_score": 0-100, "verification_note": str}], '
            '"audit_verdict": str}'
        )
        user_prompt = f"Topic: {topic}\n\nSpeech:\n{speech_text}"
        parsed, tag = llm_gateway.complete_json(system_prompt, user_prompt, temperature=0.1, max_tokens=1100)
        if not parsed or not isinstance(parsed.get("claims"), list):
            return None
        try:
            idx = round(max(0.0, min(100.0, float(parsed.get("evidence_truth_index", 0)))), 1)
            return {
                "factual_assertions_detected": int(parsed.get("factual_assertions_detected", len(parsed["claims"]))),
                "evidence_truth_index": idx,
                "claims": parsed["claims"],
                "audit_verdict": str(parsed.get("audit_verdict") or "Completed LLM fact-check"),
                "analysis_mode": tag or "llm",
            }
        except (TypeError, ValueError):
            return None

    def audit_facts(self, speech_text: str, topic: str = "General Debate Resolution") -> Dict[str, Any]:
        llm_res = self._audit_with_llm(speech_text, topic)
        if llm_res is not None:
            return llm_res

        assertions: List[Dict[str, Any]] = []
        sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", speech_text) if s.strip()]
        stat_pattern = r"(\b\d+(?:\.\d+)?%|\b\$\d+(?:\.\d+)?(?:\s*(?:billion|million|trillion))?|\b\d{4}\b|\b\d+,\d+\b)"
        study_pattern = r"\b(?:study|studies|research|survey|report|data|according to|published by|cited by)\b"

        for s in sentences:
            has_stat = bool(re.search(stat_pattern, s, re.IGNORECASE))
            has_study = bool(re.search(study_pattern, s, re.IGNORECASE))
            if has_stat or has_study:
                confidence = 82.0 if (has_stat and has_study) else 58.0
                status = "Attributed (Unverified Offline)" if (has_stat and has_study) else "Unverified Empirical Claim"
                note = (
                    "Contains empirical metric and source attribution; verify primary source directly."
                    if (has_stat and has_study)
                    else "Statistical or research claim lacking explicit verifiable primary source attribution."
                )
                assertions.append({
                    "assertion": s[:180],
                    "status": status,
                    "confidence_score": confidence,
                    "verification_note": note,
                })

        if not assertions:
            return {
                "factual_assertions_detected": 0,
                "evidence_truth_index": 0.0,
                "claims": [],
                "audit_verdict": "No verifiable empirical or statistical claims detected",
                "analysis_mode": "heuristic-fallback",
            }

        overall_truth_index = round(sum(a["confidence_score"] for a in assertions) / len(assertions), 1)
        return {
            "factual_assertions_detected": len(assertions),
            "evidence_truth_index": overall_truth_index,
            "claims": assertions,
            "audit_verdict": "Attributed (configure LLM for deeper audit)" if overall_truth_index >= 75.0 else "Caution: Unsubstantiated claims detected",
            "analysis_mode": "heuristic-fallback",
        }


class TournamentJudgePanel:
    """3-Judge WSDC/BP Adjudication Panel evaluating Matter, Manner, and Method."""

    def _adjudicate_with_llm(self, rounds: List[Dict[str, str]], topic: str) -> Dict[str, Any] | None:
        if llm_gateway is None or not rounds:
            return None
        transcript = "\n\n".join(
            f"Round {r.get('turn_index', i + 1)}:\n"
            f"  Affirmative: {r.get('user_argument', '')}\n"
            f"  Negative: {r.get('opponent_rebuttal', '')}"
            for i, r in enumerate(rounds)
        )
        system_prompt = (
            "You are a championship 3-Judge WSDC/BP debate adjudication panel: "
            "Judge 1 (Matter: substantive content, logic, evidence), "
            "Judge 2 (Manner: rhetoric, tone, persuasion, clarity), "
            "Judge 3 (Method: structure, clash, rebuttal responsiveness). "
            "Score both sides fairly on the 65-88 tournament speaker point scale based purely on "
            "argument quality (NOT raw word count). Return strict JSON with exact keys:\n"
            '{"winner": "Affirmative|Negative|Split Decision (Draw)", '
            '"margin_speaker_points": float, '
            '"affirmative_overall_points": float, "negative_overall_points": float, '
            '"judges": [{"judge_role": str, "affirmative_score": float, "negative_score": float, '
            '"decision": "Affirmative|Negative", "feedback": str}], "ballot_summary": str}'
        )
        user_prompt = f"Motion: {topic}\n\nTranscript:\n{transcript}"
        parsed, tag = llm_gateway.complete_json(system_prompt, user_prompt, temperature=0.25, max_tokens=1400)
        if not parsed or not isinstance(parsed.get("judges"), list) or len(parsed["judges"]) != 3:
            return None
        try:
            for j in parsed["judges"]:
                j["affirmative_score"] = round(max(60.0, min(90.0, float(j["affirmative_score"]))), 1)
                j["negative_score"] = round(max(60.0, min(90.0, float(j["negative_score"]))), 1)
            aff_avg = round(sum(j["affirmative_score"] for j in parsed["judges"]) / 3.0, 1)
            neg_avg = round(sum(j["negative_score"] for j in parsed["judges"]) / 3.0, 1)
            winner = "Affirmative" if aff_avg > neg_avg else "Negative" if neg_avg > aff_avg else "Split Decision (Draw)"
            margin = round(abs(aff_avg - neg_avg), 1)
            return {
                "winner": winner,
                "margin_speaker_points": margin,
                "affirmative_overall_points": aff_avg,
                "negative_overall_points": neg_avg,
                "judges": parsed["judges"],
                "ballot_summary": str(parsed.get("ballot_summary") or f"{winner} awarded the decision by {margin} speaker points."),
                "analysis_mode": tag or "llm",
            }
        except (TypeError, ValueError, KeyError):
            return None

    def adjudicate_match(self, rounds: List[Dict[str, str]], topic: str = "Debate Motion") -> Dict[str, Any]:
        llm_res = self._adjudicate_with_llm(rounds, topic)
        if llm_res is not None:
            return llm_res

        aff_text = " ".join(r.get("user_argument", "") for r in rounds)
        neg_text = " ".join(r.get("opponent_rebuttal", "") for r in rounds)

        aff_words = len(aff_text.split())
        neg_words = len(neg_text.split())
        aff_ev, neg_ev = _count_evidence_signals(aff_text), _count_evidence_signals(neg_text)
        aff_fall, neg_fall = _count_fallacies(aff_text), _count_fallacies(neg_text)
        aff_logic, neg_logic = _count_logic_connectors(aff_text), _count_logic_connectors(neg_text)

        # Symmetric baseline (73.0) with evidence, logical-structure, and fallacy adjustments.
        def clamp(v: float) -> float:
            return round(min(88.0, max(65.0, v)), 1)

        matter_aff = clamp(73.0 + min(8.0, aff_ev * 2.5) + min(5.0, aff_logic * 1.2) - aff_fall * 3.0)
        matter_neg = clamp(73.0 + min(8.0, neg_ev * 2.5) + min(5.0, neg_logic * 1.2) - neg_fall * 3.0)

        manner_aff = clamp(73.0 + min(6.0, aff_words / 45.0) + min(4.0, len(re.findall(r"[.!?]", aff_text)) * 0.8))
        manner_neg = clamp(73.0 + min(6.0, neg_words / 45.0) + min(4.0, len(re.findall(r"[.!?]", neg_text)) * 0.8))

        method_aff = clamp(73.0 + min(7.0, aff_logic * 1.8) + min(4.0, len(rounds) * 1.0) - aff_fall * 1.5)
        method_neg = clamp(73.0 + min(7.0, neg_logic * 1.8) + min(4.0, len(rounds) * 1.0) - neg_fall * 1.5)

        total_aff = round((matter_aff + manner_aff + method_aff) / 3.0, 1)
        total_neg = round((matter_neg + manner_neg + method_neg) / 3.0, 1)

        winner = "Affirmative" if total_aff > total_neg else "Negative" if total_neg > total_aff else "Split Decision (Draw)"
        margin = round(abs(total_aff - total_neg), 1)

        judges = [
            {
                "judge_role": "Matter Judge (Substantive Content & Logic)",
                "affirmative_score": matter_aff,
                "negative_score": matter_neg,
                "decision": "Affirmative" if matter_aff >= matter_neg else "Negative",
                "feedback": (
                    f"Affirmative cited {aff_ev} evidence cue(s) and {aff_fall} fallacy flag(s) vs Negative's {neg_ev} cue(s) and {neg_fall} flag(s)."
                ),
            },
            {
                "judge_role": "Manner Judge (Rhetorical Persuasion & Delivery)",
                "affirmative_score": manner_aff,
                "negative_score": manner_neg,
                "decision": "Affirmative" if manner_aff >= manner_neg else "Negative",
                "feedback": (
                    "Affirmative displayed stronger phrasing variety and rhetorical cadence."
                    if manner_aff >= manner_neg
                    else "Negative maintained stronger phrasing clarity and sentence control."
                ),
            },
            {
                "judge_role": "Method Judge (Strategy, Structure & Responsiveness)",
                "affirmative_score": method_aff,
                "negative_score": method_neg,
                "decision": "Affirmative" if method_aff >= method_neg else "Negative",
                "feedback": (
                    f"Affirmative used {aff_logic} causal/structural link(s) vs Negative's {neg_logic}."
                ),
            },
        ]

        return {
            "winner": winner,
            "margin_speaker_points": margin,
            "affirmative_overall_points": total_aff,
            "negative_overall_points": total_neg,
            "judges": judges,
            "ballot_summary": f"{winner} awarded the decision by {margin} speaker points across a 3-judge panel.",
            "analysis_mode": "heuristic-fallback",
        }


class TournamentSwarm:
    def __init__(self) -> None:
        self.moderator = ModeratorAgent()
        self.fact_checker = FactCheckerAgent()
        self.judges = TournamentJudgePanel()

    def audit_speech(self, text: str, topic: str) -> Dict[str, Any]:
        compliance = self.moderator.validate_speech_compliance(text, topic)
        facts = self.fact_checker.audit_facts(text, topic)
        return {
            "compliance": compliance,
            "fact_check": facts,
        }

    def adjudicate_match(self, rounds: List[Dict[str, str]], topic: str = "Debate Motion") -> Dict[str, Any]:
        return self.judges.adjudicate_match(rounds, topic)


tournament_swarm = TournamentSwarm()
