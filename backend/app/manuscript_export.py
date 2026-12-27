"""Template-aware DOCX, LaTeX and PDF manuscript rendering.

IEEE conference exports use IEEEtran LaTeX and a two-column PDF layout.
Rendered templates are structural starting points, not venue compliance claims.
"""
from __future__ import annotations

import re
from pathlib import Path
from xml.sax.saxutils import escape

from docx import Document
from docx.shared import Inches, Pt
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY
from reportlab.lib.pagesizes import A4, letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import BaseDocTemplate, Frame, PageTemplate, Paragraph, Spacer

from app.publication_templates import get_template


def _references(manuscript: dict, papers: list[dict]) -> list[dict]:
    used = {pid for section in manuscript["sections"] for pid in section.get("citations", [])}
    return [paper for paper in papers if paper["id"] in used]


def _citation_numbers(papers: list[dict]) -> dict[str, int]:
    return {paper["id"]: i for i, paper in enumerate(papers, 1)}


def _citation_text(paper: dict, number: int, style: str) -> str:
    if style == "author_year":
        authors = paper.get("authors") or ["Author unknown"]
        surnames = [author.split()[-1] for author in authors]
        name = surnames[0] + (" et al." if len(surnames) > 2 else (" & " + surnames[1] if len(surnames) == 2 else ""))
        return f"({name}, {paper.get('year') or 'n.d.'})"
    return f"[{number}]"


def _section_citations(section: dict, papers_by_id: dict, numbers: dict, style: str) -> str:
    items = [_citation_text(papers_by_id[pid], numbers[pid], style)
             for pid in section.get("citations", []) if pid in papers_by_id]
    return " " + ", ".join(dict.fromkeys(items)) if items else ""


def _latex_escape(value: str) -> str:
    replacements = {"\\": r"\textbackslash{}", "&": r"\&", "%": r"\%", "$": r"\$",
                    "#": r"\#", "_": r"\_", "{": r"\{", "}": r"\}",
                    "~": r"\textasciitilde{}", "^": r"\textasciicircum{}"}
    return "".join(replacements.get(ch, ch) for ch in value)


def _bibitem(paper: dict, number: int) -> str:
    authors = ", ".join(paper.get("authors") or ["Author unknown"])
    entry = f'{authors}, "{paper.get("title", "Untitled")}."'
    if paper.get("year"):
        entry += f", {paper['year']}."
    if paper.get("doi"):
        entry += f" doi: {paper['doi']}."
    elif paper.get("source_url"):
        entry += f" {paper['source_url']}."
    return rf"\bibitem{{ref{number}}} {_latex_escape(entry)}"


def _latex_export(manuscript: dict, references: list[dict], path: Path, template: dict) -> Path:
    style = template["style"]
    if style == "ieee":
        lines = [r"\documentclass[conference]{IEEEtran}", r"\IEEEoverridecommandlockouts",
                 r"\usepackage[T1]{fontenc}", r"\usepackage{cite}", r"\usepackage{graphicx}",
                 r"\usepackage{booktabs}", r"\usepackage{url}",
                 r"\title{" + _latex_escape(manuscript["title"]) + "}",
                 r"\author{\IEEEauthorblockN{Author name required}\IEEEauthorblockA{Affiliation and contact details required}}",
                 r"\begin{document}", r"\maketitle"]
    elif style == "acm":
        lines = [r"\documentclass[sigconf,review]{acmart}",
                 r"\title{" + _latex_escape(manuscript["title"]) + "}",
                 r"\author{Author name required}", r"\affiliation{\institution{Institution required}}",
                 r"\begin{document}"]
    else:
        lines = [r"\documentclass[12pt]{article}", r"\usepackage[margin=1in]{geometry}",
                 r"\usepackage[T1]{fontenc}", r"\usepackage{hyperref}", r"\usepackage{booktabs}",
                 r"\title{" + _latex_escape(manuscript["title"]) + "}",
                 r"\author{Author name and affiliation required}", r"\begin{document}", r"\maketitle"]

    sections = sorted(manuscript["sections"], key=lambda item: item.get("order", 0))
    papers_by_id, numbers = {p["id"]: p for p in references}, _citation_numbers(references)
    abstract = next((s for s in sections if s["heading"].casefold() == "abstract"), None)
    if abstract:
        lines.append(r"\begin{abstract}")
        lines.append(_latex_escape(abstract.get("body", "")))
        lines.append(r"\end{abstract}")
    term_section = next((s for s in sections if s["heading"].casefold() in {"index terms", "keywords"}), None)
    if style == "ieee" and term_section:
        lines.extend([r"\begin{IEEEkeywords}", _latex_escape(term_section.get("body", "")), r"\end{IEEEkeywords}"])
    elif style == "acm" and term_section:
        lines.append(r"\keywords{" + _latex_escape(term_section.get("body", "")) + "}")

    for item in sections:
        if item is abstract or item is term_section or item["heading"].casefold() == "references":
            continue
        heading = re.sub(r"^[IVX]+\.\s*", "", item["heading"])
        lines.append(r"\section{" + _latex_escape(heading) + "}")
        body = _latex_escape(item.get("body", ""))
        body = body.replace("\n\n", r"\par\medskip " + "\n").replace("\n", r"\par " + "\n")
        body += _latex_escape(_section_citations(item, papers_by_id, numbers, template["citation_style"]))
        lines.append(body)
    if references:
        lines.append(r"\begin{thebibliography}{99}")
        lines.extend(_bibitem(p, numbers[p["id"]]) for p in references)
        lines.append(r"\end{thebibliography}")
    lines.append(r"\end{document}")
    path.write_text("\n\n".join(lines) + "\n", encoding="utf-8")
    return path


def _set_docx_columns(section, count: int) -> None:
    cols = section._sectPr.find(qn("w:cols"))
    if cols is None:
        cols = OxmlElement("w:cols")
        section._sectPr.append(cols)
    cols.set(qn("w:num"), str(count))
    cols.set(qn("w:space"), "360")


def _docx_export(manuscript: dict, references: list[dict], path: Path, template: dict) -> Path:
    document = Document()
    section = document.sections[0]
    ieee = template["style"] == "ieee"
    section.top_margin = section.bottom_margin = Inches(0.7 if ieee else 1)
    section.left_margin = section.right_margin = Inches(0.7 if ieee else 1)
    normal = document.styles["Normal"]
    normal.font.name = "Times New Roman" if ieee or template["style"] == "apa7" else "Calibri"
    normal.font.size = Pt(9 if ieee else 11)
    title = document.add_heading(manuscript["title"], 0)
    title.alignment = 1
    sections = sorted(manuscript["sections"], key=lambda item: item.get("order", 0))
    papers_by_id, numbers = {p["id"]: p for p in references}, _citation_numbers(references)
    for item in sections:
        heading = item["heading"]
        if heading.casefold() == "references":
            continue
        if heading.casefold() in {"index terms", "keywords"}:
            p = document.add_paragraph()
            p.add_run("Index Terms—" if ieee else "Keywords: ").bold = True
            p.add_run(item.get("body", ""))
            continue
        document.add_heading(heading, level=1)
        body = item.get("body", "")
        citation = _section_citations(item, papers_by_id, numbers, template["citation_style"])
        if body:
            for block in body.split("\n"):
                if block.strip():
                    document.add_paragraph(block)
            if citation:
                document.add_paragraph(citation)
    if references:
        document.add_heading("References", level=1)
        for paper in references:
            number = numbers[paper["id"]]
            authors = ", ".join(paper.get("authors") or ["Author unknown"])
            entry = f"[{number}] {authors} ({paper.get('year') or 'n.d.'}). {paper.get('title', 'Untitled')}."
            if paper.get("doi"):
                entry += f" https://doi.org/{paper['doi']}"
            document.add_paragraph(entry)
    if ieee:
        _set_docx_columns(section, 2)
    document.save(path)
    return path


def _pdf_export(manuscript: dict, references: list[dict], path: Path, template: dict) -> Path:
    styles = getSampleStyleSheet()
    ieee = template["style"] == "ieee"
    styles.add(ParagraphStyle(name="ResearchTitle", parent=styles["Title"], fontName="Times-Bold",
                              fontSize=16 if ieee else 18, leading=19 if ieee else 22,
                              alignment=TA_CENTER, spaceAfter=10))
    styles.add(ParagraphStyle(name="ResearchBody", parent=styles["BodyText"], fontName="Times-Roman",
                              fontSize=8 if ieee else 10, leading=9.5 if ieee else 14,
                              alignment=TA_JUSTIFY, spaceAfter=5))
    styles.add(ParagraphStyle(name="ResearchHeading", parent=styles["Heading2"], fontName="Times-Bold",
                              fontSize=9 if ieee else 12, leading=11 if ieee else 15, spaceBefore=7, spaceAfter=4))
    styles.add(ParagraphStyle(name="ResearchSmall", parent=styles["BodyText"], fontName="Times-Roman",
                              fontSize=7 if ieee else 9, leading=8.5 if ieee else 12, spaceAfter=3))
    page_size = letter if template["style"] == "apa7" else A4
    margin = 42 if ieee else 54
    doc = BaseDocTemplate(str(path), pagesize=page_size, leftMargin=margin, rightMargin=margin,
                          topMargin=margin, bottomMargin=margin)
    if ieee:
        gap = 13
        width = (page_size[0] - 2 * margin - gap) / 2
        frames = [Frame(margin, margin, width, page_size[1]-2*margin, id="col1", leftPadding=2, rightPadding=2),
                  Frame(margin+width+gap, margin, width, page_size[1]-2*margin, id="col2", leftPadding=2, rightPadding=2)]
    else:
        frames = [Frame(margin, margin, page_size[0]-2*margin, page_size[1]-2*margin, id="body")]
    doc.addPageTemplates([PageTemplate(id="main", frames=frames)])
    story = [Paragraph(escape(manuscript["title"]), styles["ResearchTitle"]), Spacer(1, 8)]
    sections = sorted(manuscript["sections"], key=lambda item: item.get("order", 0))
    numbers = _citation_numbers(references)
    abstract = next((s for s in sections if s["heading"].casefold() == "abstract"), None)
    if abstract:
        story.append(Paragraph("<b>Abstract—</b>" + escape(abstract.get("body", "")).replace("\n", "<br/>"), styles["ResearchBody"]))
    terms = next((s for s in sections if s["heading"].casefold() in {"index terms", "keywords"}), None)
    if ieee and terms:
        story.append(Paragraph("<b>Index Terms—</b>" + escape(terms.get("body", "")), styles["ResearchBody"]))
    for item in sections:
        if item is abstract or item is terms or item["heading"].casefold() == "references":
            continue
        story.append(Paragraph(escape(item["heading"]), styles["ResearchHeading"]))
        body = escape(item.get("body", "")).replace("\n", "<br/>")
        if body:
            body += escape(_section_citations(item, {p["id"]: p for p in references}, numbers, template["citation_style"]))
            story.append(Paragraph(body, styles["ResearchBody"]))
    if references:
        story.append(Paragraph("References", styles["ResearchHeading"]))
        for paper in references:
            number = numbers[paper["id"]]
            authors = ", ".join(paper.get("authors") or ["Author unknown"])
            entry = f"[{number}] {authors} ({paper.get('year') or 'n.d.'}). {paper.get('title', 'Untitled')}."
            if paper.get("doi"):
                entry += f" https://doi.org/{paper['doi']}"
            story.append(Paragraph(escape(entry), styles["ResearchSmall"]))
    doc.build(story)
    return path


def export_manuscript(manuscript: dict, papers: list[dict], export_format: str, output_path: str,
                      template_id: str = "generic_academic_v1") -> Path:
    path = Path(output_path)
    template = get_template(template_id)
    references = _references(manuscript, papers)
    if export_format == "latex":
        return _latex_export(manuscript, references, path, template)
    if export_format == "docx":
        return _docx_export(manuscript, references, path, template)
    if export_format == "pdf":
        return _pdf_export(manuscript, references, path, template)
    raise ValueError("Unsupported manuscript export format")
