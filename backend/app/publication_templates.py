"""Versioned manuscript and reporting-guideline profiles.

Profiles define structure and formatting defaults; they are not certification of
compliance with a particular journal, conference, or current author instructions.
"""
from __future__ import annotations

TEMPLATES = {
    "generic_academic_v1": {
        "version": "1.0.0", "label": "Generic academic journal manuscript",
        "style": "generic", "citation_style": "author_year",
        "required_sections": ["Abstract", "Introduction", "Methods", "Results", "Discussion", "Conclusion", "References"],
        "reporting_guideline": "Select the reporting guideline appropriate to the study design and discipline.",
    },
    "ieee_conference_v1": {
        "version": "1.1.0", "label": "IEEE conference paper",
        "style": "ieee", "citation_style": "numeric",
        "required_sections": ["Title", "Abstract", "Index Terms", "Introduction", "Related Work", "Methods", "Results", "Discussion", "Conclusion", "References"],
        "reporting_guideline": "Use the exact conference-provided IEEE template; verify page limits, copyright notice, anonymization and reference rules.",
    },
    "acm_article_v1": {
        "version": "1.0.0", "label": "ACM article",
        "style": "acm", "citation_style": "numeric",
        "required_sections": ["Abstract", "CCS Concepts", "Keywords", "Introduction", "Related Work", "Methods", "Results", "Discussion", "Conclusion", "References"],
        "reporting_guideline": "Use the current ACM Primary Article Template and venue-specific review/submission options.",
    },
    "springer_journal_v1": {
        "version": "1.0.0", "label": "Springer Nature journal article",
        "style": "springer", "citation_style": "numeric",
        "required_sections": ["Abstract", "Introduction", "Methods", "Results", "Discussion", "Conclusion", "Declarations", "References"],
        "reporting_guideline": "Verify the selected journal's article type, declarations, reference style and current instructions.",
    },
    "elsevier_journal_v1": {
        "version": "1.0.0", "label": "Elsevier journal article",
        "style": "elsevier", "citation_style": "numeric",
        "required_sections": ["Abstract", "Keywords", "Introduction", "Methods", "Results", "Discussion", "Conclusion", "References"],
        "reporting_guideline": "Verify the target journal's Guide for Authors, highlights, graphical abstract and declaration requirements.",
    },
    "apa7_manuscript_v1": {
        "version": "1.0.0", "label": "APA 7 manuscript",
        "style": "apa7", "citation_style": "author_year",
        "required_sections": ["Title Page", "Abstract", "Introduction", "Method", "Results", "Discussion", "References"],
        "reporting_guideline": "Verify APA 7 discipline-specific reporting, title page, tables, figures and bias-free language requirements.",
    },
    "vancouver_biomedical_v1": {
        "version": "1.0.0", "label": "Vancouver biomedical manuscript",
        "style": "vancouver", "citation_style": "numeric",
        "required_sections": ["Abstract", "Introduction", "Methods", "Results", "Discussion", "Conclusion", "References"],
        "reporting_guideline": "Verify ICMJE recommendations and the target journal's exact Vancouver variant.",
    },
    "prisma_2020_v1": {
        "version": "1.0.0", "label": "PRISMA 2020 systematic review",
        "style": "generic", "citation_style": "numeric",
        "required_sections": ["Abstract", "Introduction", "Methods", "Results", "Discussion", "Other Information"],
        "reporting_guideline": "Complete PRISMA 2020 checklist and flow diagram from actual search, screening, eligibility and inclusion records.",
    },
    "strobe_v4_v1": {
        "version": "1.0.0", "label": "STROBE observational study",
        "style": "generic", "citation_style": "numeric",
        "required_sections": ["Title and Abstract", "Introduction", "Methods", "Results", "Discussion", "Other Information"],
        "reporting_guideline": "Select the correct STROBE extension and verify every applicable item.",
    },
}


def get_template(template_id: str) -> dict:
    try:
        return {"id": template_id, **TEMPLATES[template_id]}
    except KeyError as exc:
        raise ValueError(f"Unknown publication template: {template_id}") from exc
