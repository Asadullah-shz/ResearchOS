"""Versioned submission-checklist profiles; profiles are guidance, not compliance certification."""
from __future__ import annotations

TEMPLATES = {
    "generic_academic_v1": {
        "version": "1.0.0", "label": "Generic academic manuscript",
        "required_sections": ["Introduction", "Methods", "Results", "Discussion", "References"],
        "reporting_guideline": "Select the guideline appropriate to the study design and discipline.",
    },
    "ieee_conference_v1": {
        "version": "1.0.0", "label": "IEEE conference paper checklist",
        "required_sections": ["Title", "Abstract", "Index Terms", "Introduction", "Methods", "Results", "Conclusion", "References"],
        "reporting_guideline": "Verify the exact conference template, page limit, anonymization and reference rules.",
    },
    "apa7_manuscript_v1": {
        "version": "1.0.0", "label": "APA 7 manuscript checklist",
        "required_sections": ["Title Page", "Abstract", "Main Body", "References"],
        "reporting_guideline": "Verify APA 7 discipline-specific reporting and table/figure requirements.",
    },
    "prisma_2020_v1": {
        "version": "1.0.0", "label": "PRISMA 2020 systematic review checklist",
        "required_sections": ["Title", "Abstract", "Introduction", "Methods", "Results", "Discussion", "Other Information"],
        "reporting_guideline": "Complete the PRISMA 2020 checklist and flow diagram using actual screening records.",
    },
    "strobe_v4_v1": {
        "version": "1.0.0", "label": "STROBE observational study checklist",
        "required_sections": ["Title and Abstract", "Introduction", "Methods", "Results", "Discussion", "Other Information"],
        "reporting_guideline": "Select the correct STROBE extension and verify every applicable item.",
    },
}


def get_template(template_id: str) -> dict:
    try:
        return {"id": template_id, **TEMPLATES[template_id]}
    except KeyError as exc:
        raise ValueError(f"Unknown publication template: {template_id}") from exc
