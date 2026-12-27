"""Fail-closed scientific manuscript readiness checks.

This gate evaluates whether a generated manuscript package contains the minimum
traceable artifacts needed for human scientific assessment. It does not certify
novelty, correctness, ethics approval, or journal acceptance.
"""
from __future__ import annotations

from dataclasses import dataclass, asdict
from typing import Any


REQUIRED_SECTIONS = (
    "title",
    "abstract",
    "introduction",
    "related_work",
    "methods",
    "results",
    "discussion",
    "limitations",
    "conclusion",
    "references",
)


@dataclass(frozen=True)
class ReadinessIssue:
    code: str
    severity: str
    message: str


def assess_manuscript_readiness(
    manuscript: dict[str, Any],
    *,
    references: list[dict[str, Any]] | None = None,
    evidence_links: list[dict[str, Any]] | None = None,
    dataset_manifest: dict[str, Any] | None = None,
    experiment_runs: list[dict[str, Any]] | None = None,
    ethics: dict[str, Any] | None = None,
    venue_requirements: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Return auditable blockers and warnings; never infer missing evidence."""
    references = references or []
    evidence_links = evidence_links or []
    experiment_runs = experiment_runs or []
    ethics = ethics or {}
    venue_requirements = venue_requirements or {}
    sections = manuscript.get("sections") or {}
    normalized = {
        str(key).strip().casefold().replace(" ", "_"): value
        for key, value in sections.items()
    } if isinstance(sections, dict) else {
        str(item.get("heading", "")).strip().casefold().replace(" ", "_"): item.get("body", "")
        for item in sections if isinstance(item, dict)
    }

    issues: list[ReadinessIssue] = []
    for name in REQUIRED_SECTIONS:
        value = manuscript.get(name) if name == "title" else normalized.get(name)
        if not isinstance(value, str) or not value.strip():
            issues.append(ReadinessIssue(
                f"missing_section_{name}", "blocker",
                f"The manuscript is missing a substantive {name.replace('_', ' ')} section.",
            ))

    verified_refs = [
        item for item in references
        if item.get("doi") or item.get("source_url")
    ]
    if not verified_refs:
        issues.append(ReadinessIssue(
            "no_verifiable_references", "blocker",
            "No reference has a DOI or source URL that can be independently checked.",
        ))

    if not evidence_links:
        issues.append(ReadinessIssue(
            "no_claim_evidence_links", "blocker",
            "No manuscript claims are linked to supporting or contradicting evidence.",
        ))

    if not dataset_manifest:
        issues.append(ReadinessIssue(
            "missing_dataset_provenance", "blocker",
            "A dataset provenance manifest is missing.",
        ))
    else:
        for key in ("sha256", "source", "license"):
            if not dataset_manifest.get(key):
                issues.append(ReadinessIssue(
                    f"dataset_manifest_missing_{key}", "blocker",
                    f"Dataset provenance is missing {key}.",
                ))

    completed_runs = [
        run for run in experiment_runs
        if run.get("status") == "completed" and isinstance(run.get("result"), dict)
    ]
    if not completed_runs:
        issues.append(ReadinessIssue(
            "no_completed_experiments", "blocker",
            "No completed experiment with a recorded result is available.",
        ))

    ethics_status = str(ethics.get("status", "")).casefold()
    if ethics_status not in {"not_required", "approved", "exempt"}:
        issues.append(ReadinessIssue(
            "ethics_status_unresolved", "blocker",
            "Ethics status is unresolved; document approval, exemption, or a justified not-required determination.",
        ))

    required = venue_requirements.get("required_sections", [])
    missing_venue_sections = [
        str(item).strip().casefold().replace(" ", "_")
        for item in required
        if str(item).strip().casefold().replace(" ", "_") not in normalized
    ]
    if missing_venue_sections:
        issues.append(ReadinessIssue(
            "venue_sections_missing", "blocker",
            "Target venue-required sections are missing: " + ", ".join(missing_venue_sections),
        ))

    blockers = [item for item in issues if item.severity == "blocker"]
    return {
        "status": "blocked" if blockers else "ready_for_human_scientific_review",
        "publishability_certified": False,
        "issue_count": len(issues),
        "blocker_count": len(blockers),
        "issues": [asdict(item) for item in issues],
        "disclaimer": (
            "This automated structural and provenance gate is not peer review and "
            "does not certify scientific validity, novelty, ethical compliance, or acceptance."
        ),
    }
