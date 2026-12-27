"""Toulmin Argument Structural Parser & Graph Generator.

Deconstructs argumentative discourse into the six core components of Stephen
Toulmin's model (Claim, Grounds/Data, Warrant, Backing, Qualifier, Rebuttal).
Uses the unified multi-provider LLM gateway when configured, falling back to
deterministic clause/pattern extraction otherwise.

Crucially, `structural_completeness_percent` is computed BEFORE inserting any
placeholder hints so incomplete arguments receive accurate, non-inflated scores.
"""

from __future__ import annotations

import re
from typing import Any, Dict, List

try:
    from services.llm_gateway import llm_gateway
except ImportError:  # pragma: no cover
    llm_gateway = None


def _build_graph(claim: str, data_points: List[str], warrants: List[str], backings: List[str], qualifiers: List[str], rebuttals: List[str]) -> Dict[str, Any]:
    nodes = [
        {"id": "claim", "label": "Claim (Assertion)", "content": claim, "category": "claim", "color": "#4f46e5"},
        {"id": "grounds", "label": "Data (Grounds)", "content": data_points[0], "category": "data", "color": "#10b981"},
        {"id": "warrant", "label": "Warrant (Bridge)", "content": warrants[0], "category": "warrant", "color": "#f59e0b"},
        {"id": "backing", "label": "Backing (Authority)", "content": backings[0], "category": "backing", "color": "#06b6d4"},
        {"id": "qualifier", "label": "Qualifier (Scope)", "content": qualifiers[0], "category": "qualifier", "color": "#8b5cf6"},
        {"id": "rebuttal", "label": "Rebuttal (Reservation)", "content": rebuttals[0], "category": "rebuttal", "color": "#f43f5e"},
    ]
    edges = [
        {"source": "grounds", "target": "warrant", "label": "supported by"},
        {"source": "backing", "target": "warrant", "label": "certifies"},
        {"source": "warrant", "target": "claim", "label": "entails"},
        {"source": "qualifier", "target": "claim", "label": "modulates"},
        {"source": "rebuttal", "target": "claim", "label": "constrains"},
    ]
    return {"nodes": nodes, "edges": edges}


class ToulminEngine:
    def _parse_with_llm(self, text: str) -> Dict[str, Any] | None:
        if llm_gateway is None:
            return None
        system_prompt = (
            "You are a formal argumentation analyst applying Stephen Toulmin's 6-part model. "
            "Extract ONLY what is genuinely present in the text (use empty arrays [] for missing elements). "
            "Return strict JSON with exact keys:\n"
            '{"claim": str, "grounds": [str], "warrants": [str], "backings": [str], '
            '"qualifiers": [str], "rebuttals": [str], "structural_completeness_percent": 0-100, "critique": str}'
        )
        parsed, tag = llm_gateway.complete_json(system_prompt, text, temperature=0.2, max_tokens=1100)
        if not parsed or not parsed.get("claim"):
            return None

        def _as_list(val: Any) -> List[str]:
            if isinstance(val, list):
                return [str(x).strip() for x in val if str(x).strip()]
            if isinstance(val, str) and val.strip():
                return [val.strip()]
            return []

        claim = str(parsed["claim"]).strip()
        grounds = _as_list(parsed.get("grounds"))
        warrants = _as_list(parsed.get("warrants"))
        backings = _as_list(parsed.get("backings"))
        qualifiers = _as_list(parsed.get("qualifiers"))
        rebuttals = _as_list(parsed.get("rebuttals"))
        missing_parts = [
            name for name, vals in (
                ("grounds", grounds), ("warrants", warrants),
                ("backings", backings), ("qualifiers", qualifiers), ("rebuttals", rebuttals),
            ) if not vals
        ]

        try:
            completeness = float(parsed.get("structural_completeness_percent", 0))
        except (TypeError, ValueError):
            completeness = 20.0 + (5 - len(missing_parts)) * 16.0
        completeness = round(max(0.0, min(100.0, completeness)), 1)

        disp_grounds = grounds or ["Not explicitly stated — add empirical evidence or data."]
        disp_warrants = warrants or ["Not explicitly stated — explain why the evidence proves the claim."]
        disp_backings = backings or ["Not explicitly stated — cite a precedent, study, or principle."]
        disp_qualifiers = qualifiers or ["Not explicitly stated — scope certainty (e.g. likely, in most cases)."]
        disp_rebuttals = rebuttals or ["Not explicitly stated — note conditions that would invalidate the claim."]

        return {
            "claim": claim,
            "data": disp_grounds,
            "grounds": disp_grounds,
            "warrants": disp_warrants,
            "backings": disp_backings,
            "qualifiers": disp_qualifiers,
            "rebuttals": disp_rebuttals,
            "missing_components": missing_parts,
            "structural_completeness_percent": completeness,
            "critique": str(parsed.get("critique") or "").strip(),
            "analysis_mode": tag or "llm",
            "graph": _build_graph(claim, disp_grounds, disp_warrants, disp_backings, disp_qualifiers, disp_rebuttals),
        }

    def parse_argument(self, text: str) -> Dict[str, Any]:
        normalized = " ".join((text or "").split())
        if not normalized:
            raise ValueError("Argument text cannot be empty.")

        llm_res = self._parse_with_llm(normalized)
        if llm_res is not None:
            return llm_res

        sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", normalized) if s.strip()] or [normalized]
        clauses = [
            c.strip()
            for c in re.split(r"\s*(?:;|,\s+and\s+|\b(?=because|since|unless)\b)\s*", normalized, flags=re.IGNORECASE)
            if c.strip()
        ] or [normalized]

        claim = clauses[0] if len(sentences) == 1 and len(clauses) > 1 else sentences[0]
        data_points: List[str] = []
        warrants: List[str] = []
        backings: List[str] = []
        qualifiers: List[str] = []
        rebuttals: List[str] = []

        data_patterns = [
            r"\b(?:study|studies|data|statistics?|research|survey|report|observed|measured|show|shows|confirm|\d+%|\$\d+)\b",
            r"\b(?:according to|evidence shows|experiments? indicate|collateral damage)\b",
        ]
        warrant_patterns = [
            r"\b(?:because|since|therefore|thus|hence|leads to|results in|implies that|as a consequence|guarantees)\b",
        ]
        backing_patterns = [
            r"\b(?:historical precedents?|peer[- ]reviewed|consensus|jurisprudence|expert analysis|panel reports?)\b",
            r"\b(?:fundamental principles?|constitutional|established methodology)\b",
        ]
        qualifier_patterns = [
            r"\b(?:probably|presumably|almost certainly|in most cases|typically|likely|plausibly|inevitably|urgently)\b",
        ]
        rebuttal_patterns = [
            r"\b(?:unless|except when|provided that|on the condition that|notwithstanding|even if|barring)\b",
        ]

        segments = sentences[1:] if len(sentences) > 1 else (clauses[1:] if len(clauses) > 1 else sentences)
        for s in segments:
            if any(re.search(p, s, re.IGNORECASE) for p in data_patterns):
                data_points.append(s)
            if any(re.search(p, s, re.IGNORECASE) for p in warrant_patterns):
                warrants.append(s)
            if any(re.search(p, s, re.IGNORECASE) for p in backing_patterns):
                backings.append(s)
            if any(re.search(p, s, re.IGNORECASE) for p in rebuttal_patterns):
                rebuttals.append(s)

        for s in sentences:
            for p in qualifier_patterns:
                match = re.search(p, s, re.IGNORECASE)
                if match:
                    qualifiers.append(match.group(0).strip().capitalize())
                    break

        # Score completeness BEFORE populating placeholder text!
        present = {
            "claim": bool(claim),
            "grounds": bool(data_points),
            "warrants": bool(warrants),
            "backings": bool(backings),
            "qualifiers": bool(qualifiers),
            "rebuttals": bool(rebuttals),
        }
        weights = {"claim": 20.0, "grounds": 20.0, "warrants": 20.0, "backings": 15.0, "qualifiers": 10.0, "rebuttals": 15.0}
        completeness_score = round(sum(weights[k] for k, ok in present.items() if ok), 1)
        missing_parts = [k for k, ok in present.items() if not ok]

        critique = (
            f"All 6 Toulmin components detected."
            if not missing_parts
            else f"Missing explicit {', '.join(missing_parts)}. Strengthen your argument by stating those elements clearly."
        )

        disp_data = data_points or ["Not explicitly stated — add empirical evidence, statistics, or examples."]
        disp_warrants = warrants or ["Not explicitly stated — connect your evidence to your claim with 'because' or 'therefore'."]
        disp_backings = backings or ["Not explicitly stated — reinforce your warrant with precedent or expert consensus."]
        disp_qualifiers = qualifiers or ["Not explicitly stated — specify scope (e.g., likely, typically, in most cases)."]
        disp_rebuttals = rebuttals or ["Not explicitly stated — acknowledge exceptions using 'unless' or 'even if'."]

        return {
            "claim": claim,
            "data": disp_data,
            "grounds": disp_data,
            "warrants": disp_warrants,
            "backings": disp_backings,
            "qualifiers": disp_qualifiers,
            "rebuttals": disp_rebuttals,
            "missing_components": missing_parts,
            "structural_completeness_percent": completeness_score,
            "critique": critique,
            "analysis_mode": "heuristic-fallback",
            "graph": _build_graph(claim, disp_data, disp_warrants, disp_backings, disp_qualifiers, disp_rebuttals),
        }


toulmin_engine = ToulminEngine()
