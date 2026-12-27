"""Reproducible, researcher-reviewed publication package assembly."""
from __future__ import annotations
import hashlib
import json
import zipfile
from pathlib import Path
from datetime import datetime, timezone
from app.manuscript_export import export_manuscript
from app.publication_templates import get_template


def _bib_escape(value: str) -> str:
    return value.replace("\\", "\\\\").replace("{", "\\{").replace("}", "\\}").replace("%", "\\%").replace("&", "\\&")


def build_publication_package(manuscript: dict, papers: list[dict], formats: list[str], target_name: str, output_dir: str, claims: list[dict], store):
    root = Path(output_dir)
    root.mkdir(parents=True, exist_ok=True)
    package = root / f"{manuscript['id']}-v{manuscript['version']}-{hashlib.sha256(str(datetime.now(timezone.utc).timestamp()).encode()).hexdigest()[:10]}.zip"
    cited_ids = {item for section in manuscript["sections"] for item in section.get("citations", [])}
    cited = [paper for paper in papers if paper["id"] in cited_ids]
    integrity = {
        "unknown_citation_ids": sorted(cited_ids - {paper["id"] for paper in papers}),
        "uncited_content_sections": [section["heading"] for section in manuscript["sections"] if section.get("body", "").strip() and not section.get("citations")],
        "claim_evidence": [],
    }
    for claim in claims:
        summary = store.claim_evidence_summary(manuscript["project_id"], claim["id"])
        integrity["claim_evidence"].append({"claim_id": claim["id"], "status": summary.get("assessment_status", summary.get("status", "unassessed")), "evidence_count": summary.get("evidence_count", 0), "supporting_count": summary.get("supporting_count", 0), "contradicting_count": summary.get("contradicting_count", 0)})
    bib_entries = []
    for i, paper in enumerate(cited, 1):
        key = f"researchos{i}"
        authors = " and ".join(paper.get("authors") or ["Unknown"])
        fields = {"title": paper["title"], "author": authors, "year": str(paper.get("year") or "n.d.")}
        if paper.get("doi"): fields["doi"] = paper["doi"]
        if paper.get("source_url"): fields["url"] = paper["source_url"]
        bib_entries.append("@article{" + key + ",\n" + ",\n".join(f"  {name} = {{{_bib_escape(str(value))}}}" for name, value in fields.items()) + "\n}")
    files = {}
    for fmt in formats:
        path = root / f"manuscript.{fmt}"
        export_manuscript(manuscript, papers, fmt, str(path), target_name)
        files[path.name] = path.read_bytes()
        path.unlink(missing_ok=True)
    files["references.bib"] = ("\n\n".join(bib_entries) + "\n").encode()
    files["source-register.json"] = json.dumps([{"id": p["id"], "title": p["title"], "authors": p.get("authors", []), "year": p.get("year"), "doi": p.get("doi"), "source_url": p.get("source_url")} for p in cited], indent=2, ensure_ascii=False).encode()
    files["integrity-report.json"] = json.dumps(integrity, indent=2, ensure_ascii=False).encode()
    template = get_template(target_name)
    headings = [section["heading"].casefold() for section in manuscript["sections"]]
    aliases = {
        "title": bool(manuscript.get("title", "").strip()),
        "title and abstract": bool(manuscript.get("title", "").strip()) and any("abstract" in heading for heading in headings),
        "title page": any("title page" in heading for heading in headings),
        "keywords": any(term in heading for heading in headings for term in ("keywords", "index terms")),
        "index terms": any(term in heading for heading in headings for term in ("index terms", "keywords")),
        "methods": any(term in heading for heading in headings for term in ("methods", "method")),
        "method": any(term in heading for heading in headings for term in ("methods", "method")),
        "main body": any("introduction" in heading for heading in headings),
        "declarations": any(term in heading for heading in headings for term in ("ethics", "funding", "availability")),
        "other information": any(term in heading for heading in headings for term in ("ethics", "funding", "availability")),
    }
    missing_sections = [
        required for required in template["required_sections"]
        if not aliases.get(required.casefold(), any(required.casefold() in heading for heading in headings))
    ]
    checklist = {
      "template": template,
      "status": "researcher_review_required",
      "missing_required_sections": missing_sections,
      "manuscript_format": {"style": template.get("style"), "citation_style": template.get("citation_style")},
      "checks": [
        {"item":"Required manuscript sections", "status":"missing_sections_flagged" if missing_sections else "heading_presence_only_researcher_review_required"},
        {"item":"Author identity, affiliation and corresponding author details", "status":"researcher_metadata_required"},
        {"item":"Abstract word count and structured abstract rules", "status":"verify_target_venue_instructions"},
        {"item":"Journal/conference word limits, layout and anonymization", "status":"verify_current_target_instructions"},
        {"item":"References and DOI resolution", "status":"citation_ids_checked_metadata_not_verified"},
        {"item":"Figure/table numbering, captions, alt text and permissions", "status":"researcher_review_required"},
        {"item":"Ethics approval, consent and animal welfare declarations", "status":"researcher_declaration_required"},
        {"item":"Funding and conflict-of-interest statements", "status":"researcher_declaration_required"},
        {"item":"Data and code availability statements", "status":"researcher_declaration_required"},
        {"item":"Reporting guideline", "status":"researcher_must_complete"},
        {"item":"Copyright, license and third-party permissions", "status":"researcher_review_required"},
      ],
      "external_submission": "not_performed; researcher must submit",
    }
    files["submission-checklist.json"] = json.dumps(checklist, indent=2).encode()
    files["PACKAGE-README.md"] = (f"# ResearchOS submission package\n\nManuscript: {manuscript['title']} (version {manuscript['version']})\nTarget profile: {target_name}\n\nThis is a preparation bundle, not a journal-specific compliance certification. Complete every researcher review item before submission.\n\nIncluded files: " + ", ".join(sorted(files)) + "\n").encode()
    manifest = {"schema_version":1,"manuscript_id":manuscript["id"],"manuscript_version":manuscript["version"],"created_at":datetime.now(timezone.utc).isoformat(),"target_name":target_name,"files":{name:hashlib.sha256(data).hexdigest() for name,data in sorted(files.items())}}
    files["SHA256SUMS.json"] = json.dumps(manifest, indent=2).encode()
    with zipfile.ZipFile(package, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name, data in files.items(): archive.writestr(name, data)
    return str(package), manifest
