#!/usr/bin/env python3
"""
SmartEnt Differential Diagnostic Parser & Semantic Spec Verifier
Project: An Adaptive Multi-Agent LLM Framework for Automated Smart Contract Generation and Self-Healing Security in Semiconductor Provenance
"""

import json
import re
from typing import Any, Dict, List, Optional, Tuple

try:
    from smartent.core.schema import AuditFinding, RepairDirective, SeverityLevel
except ImportError:
    from schema import AuditFinding, RepairDirective, SeverityLevel


ACTIONABLE_SEVERITIES = {SeverityLevel.HIGH, SeverityLevel.MEDIUM}


def verify_semantic_spec(
    solidity_code: str,
    design_spec: Optional[Dict[str, Any]] = None
) -> List[AuditFinding]:
    """
    Verifies generated Solidity against Module 1's `design_spec` to detect semantic
    or authorization bypasses (e.g., restricted functions missing access modifiers).
    Supports both single-line and multi-line Solidity function signatures.
    """
    if not solidity_code or not design_spec:
        return []

    findings: List[AuditFinding] = []

    for func in design_spec.get("functions") or []:
        fname = func.get("name", "")
        required_access = (func.get("access") or "").strip()
        if not fname or required_access in ("", "public", "external", "public view", "external view"):
            continue

        pattern = re.compile(rf"function\s+{re.escape(fname)}\s*\([^)]*\)\s*([^{{;]+)", re.DOTALL)
        match = pattern.search(solidity_code)
        if match:
            sig_tail = match.group(1)
            if required_access not in sig_tail and "only" not in sig_tail:
                line_no = solidity_code[:match.start()].count("\n") + 1
                findings.append(AuditFinding(
                    tool="SemanticSpec",
                    severity=SeverityLevel.HIGH,
                    swc_id="SWC-105",
                    check="missing-access-modifier",
                    line_start=line_no,
                    line_end=line_no,
                    description=f"Function `{fname}` requires `{required_access}` per SystemDesignSpec but lacks access control."
                ))

    return findings


def _lines_overlap(a_start: int, a_end: int, b_start: int, b_end: int) -> bool:
    # Bytecode-only findings (line 0) with matching SWC should merge with source-mapped findings
    if a_start == 0 or b_start == 0:
        return True
    return not (a_end < b_start or b_end < a_start)


def deduplicate_findings(findings: List[AuditFinding]) -> List[AuditFinding]:
    """
    Deduplicates overlapping High/Medium findings across Slither and Mythril
    by matching `(swc_id, line_overlap)`, keeping the highest-severity entry.
    """
    deduped: List[AuditFinding] = []
    severity_rank = {
        SeverityLevel.HIGH: 3,
        SeverityLevel.MEDIUM: 2,
        SeverityLevel.LOW: 1,
        SeverityLevel.INFORMATIONAL: 0,
        SeverityLevel.OPTIMIZATION: 0,
    }

    for candidate in findings:
        merged = False
        for idx, existing in enumerate(deduped):
            same_swc = (
                candidate.swc_id != "SWC-000"
                and candidate.swc_id == existing.swc_id
                and _lines_overlap(candidate.line_start, candidate.line_end, existing.line_start, existing.line_end)
            )
            same_check = (
                candidate.check == existing.check
                and _lines_overlap(candidate.line_start, candidate.line_end, existing.line_start, existing.line_end)
            )
            if same_swc or same_check:
                # Prefer source-mapped finding (line_start > 0) or higher severity
                prefer_candidate = (
                    severity_rank[candidate.severity] > severity_rank[existing.severity]
                    or (existing.line_start == 0 and candidate.line_start > 0 and severity_rank[candidate.severity] == severity_rank[existing.severity])
                )
                if prefer_candidate:
                    deduped[idx] = candidate
                merged = True
                break
        if not merged:
            deduped.append(candidate)

    return deduped


def _summarize_finding(finding: AuditFinding) -> str:
    summary = " ".join((finding.description or finding.check).split())
    if len(summary) > 220:
        summary = summary[:217] + "..."
    return summary


def parse_and_filter_diagnostics(
    raw_findings: List[AuditFinding],
    design_spec: Optional[Dict[str, Any]] = None,
    solidity_code: str = ""
) -> Dict[str, Any]:
    """
    Filters raw scanner findings to retain only actionable High/Medium issues,
    deduplicates cross-scanner overlaps, computes Noise Reduction %, and builds
    structured RepairDirectives for the Developer Agent.
    """
    semantic_findings = verify_semantic_spec(solidity_code, design_spec)
    all_raw = list(raw_findings) + semantic_findings
    raw_count = len(all_raw)

    actionable = [f for f in all_raw if f.severity in ACTIONABLE_SEVERITIES]
    unique_actionable = deduplicate_findings(actionable)

    directives = [
        RepairDirective(
            tool=f.tool,
            severity=f.severity,
            swc_id=f.swc_id,
            check=f.check,
            line_start=f.line_start,
            line_end=f.line_end,
            diagnostic_summary=_summarize_finding(f)
        )
        for f in unique_actionable
    ]

    filtered_count = len(directives)
    noise_reduction_pct = (
        round(((raw_count - filtered_count) / raw_count) * 100.0, 2)
        if raw_count > 0
        else 0.0
    )

    directive_dicts = [d.model_dump() for d in directives]
    prompt_block = json.dumps(directive_dicts, indent=2) if directive_dicts else "[]"

    return {
        "raw_findings_count": raw_count,
        "filtered_findings_count": filtered_count,
        "noise_reduction_pct": noise_reduction_pct,
        "directives": directives,
        "directive_dicts": directive_dicts,
        "prompt_block": prompt_block,
        "security_passed": filtered_count == 0
    }
