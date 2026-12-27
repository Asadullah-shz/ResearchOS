from dataclasses import dataclass
from typing import Literal

Relation = Literal["supports", "contradicts", "qualifies", "mentions"]

@dataclass(frozen=True)
class EvidenceAssessment:
    relation: Relation
    rationale: str
    assessment: Literal["candidate", "researcher_assessed", "uncertain"] = "candidate"

def validate_candidate_assessment(claim: str, passage: str, relation: str, rationale: str) -> EvidenceAssessment:
    """Validate structure only. This deliberately does not infer scientific support from text similarity."""
    allowed = {"supports", "contradicts", "qualifies", "mentions"}
    if relation not in allowed:
        raise ValueError("Unsupported evidence relation")
    if len(claim.strip()) < 8:
        raise ValueError("Claim text must contain at least 8 characters")
    if len(passage.strip()) < 8:
        raise ValueError("Evidence passage must contain at least 8 characters")
    if len(rationale.strip()) < 5:
        raise ValueError("Assessment rationale must explain the proposed relation")
    return EvidenceAssessment(relation=relation, rationale=rationale.strip(), assessment="candidate")

def citation_label(filename: str, page_number: int, chunk_id: str) -> str:
    """A local source locator, not a formal bibliographic citation."""
    safe_name = filename.replace("[", "(").replace("]", ")")
    return f"{safe_name}, p. {page_number} [evidence:{chunk_id}]"

def draft_integrity_warnings(claims: list[dict]) -> list[str]:
    """Basic deterministic checks; does not certify factual accuracy or citation quality."""
    warnings = []
    for index, claim in enumerate(claims, start=1):
        if not claim.get("evidence"):
            warnings.append(f"Claim {index} has no linked source evidence.")
        if claim.get("assessment_status") in {"unassessed", "mixed_evidence", "has_contradiction"}:
            warnings.append(f"Claim {index} needs researcher review ({claim.get('assessment_status')}).")
    if not claims:
        warnings.append("No claims were supplied for evidence integrity review.")
    warnings.append("Automated checks cannot establish truth, causal validity, or complete source coverage.")
    return warnings
