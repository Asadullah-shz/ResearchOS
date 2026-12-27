"""DOCX, LaTeX, and PDF export for revisioned manuscripts."""
from __future__ import annotations

from pathlib import Path
from xml.sax.saxutils import escape

from docx import Document
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer


def _references(manuscript: dict, papers: list[dict]) -> list[dict]:
    used = {
        paper_id
        for section in manuscript["sections"]
        for paper_id in section.get("citations", [])
    }
    return [paper for paper in papers if paper["id"] in used]


def _citation_numbers(papers: list[dict]) -> dict[str, int]:
    return {paper["id"]: index for index, paper in enumerate(papers, start=1)}


def _section_citation_text(section: dict, numbers: dict[str, int]) -> str:
    citations = [numbers[item] for item in section.get("citations", []) if item in numbers]
    return f" [{', '.join(str(number) for number in citations)}]" if citations else ""


def _latex_escape(value: str) -> str:
    replacements = {
        "\\": r"\textbackslash{}",
        "&": r"\&",
        "%": r"\%",
        "$": r"\$",
        "#": r"\#",
        "_": r"\_",
        "{": r"\{",
        "}": r"\}",
        "~": r"\textasciitilde{}",
        "^": r"\textasciicircum{}",
    }
    return "".join(replacements.get(char, char) for char in value)


def export_manuscript(manuscript: dict, papers: list[dict], export_format: str, output_path: str) -> Path:
    path = Path(output_path)
    references = _references(manuscript, papers)
    numbers = _citation_numbers(references)

    if export_format == "latex":
        lines = [
            r"\documentclass[12pt]{article}",
            r"\usepackage[utf8]{inputenc}",
            r"\usepackage[T1]{fontenc}",
            r"\usepackage{hyperref}",
            r"\title{" + _latex_escape(manuscript["title"]) + "}",
            r"\begin{document}",
            r"\maketitle",
        ]
        for section in sorted(manuscript["sections"], key=lambda item: item.get("order", 0)):
            lines.append(r"\section*{" + _latex_escape(section["heading"]) + "}")
            body = _latex_escape(section.get("body", "")).replace("\n", r"\par " + "\n")
            body += _section_citation_text(section, numbers)
            lines.append(body)
        if references:
            lines.append(r"\begin{thebibliography}{99}")
            for paper in references:
                number = numbers[paper["id"]]
                title = _latex_escape(paper.get("title", "Untitled"))
                authors = _latex_escape(", ".join(paper.get("authors", [])))
                year = paper.get("year") or "n.d."
                doi = _latex_escape(paper.get("doi") or "")
                lines.append(r"\bibitem{ref" + str(number) + "} " + authors + ". " + title + ". " + str(year) + ". " + doi)
            lines.append(r"\end{thebibliography}")
        lines.append(r"\end{document}")
        path.write_text("\n\n".join(lines), encoding="utf-8")
        return path

    if export_format == "docx":
        document = Document()
        document.add_heading(manuscript["title"], 0)
        for section in sorted(manuscript["sections"], key=lambda item: item.get("order", 0)):
            document.add_heading(section["heading"], level=1)
            paragraph = section.get("body", "") + _section_citation_text(section, numbers)
            if paragraph:
                document.add_paragraph(paragraph)
        if references:
            document.add_heading("References", level=1)
            for paper in references:
                authors = ", ".join(paper.get("authors", [])) or "Author unknown"
                year = paper.get("year") or "n.d."
                doi = paper.get("doi")
                citation = f"[{numbers[paper['id']]}] {authors} ({year}). {paper.get('title', 'Untitled')}."
                if doi:
                    citation += f" https://doi.org/{doi}"
                document.add_paragraph(citation)
        document.save(path)
        return path

    if export_format == "pdf":
        styles = getSampleStyleSheet()
        story = [Paragraph(escape(manuscript["title"]), styles["Title"]), Spacer(1, 16)]
        for section in sorted(manuscript["sections"], key=lambda item: item.get("order", 0)):
            story.append(Paragraph(escape(section["heading"]), styles["Heading2"]))
            body = section.get("body", "") + _section_citation_text(section, numbers)
            if body:
                story.append(Paragraph(escape(body).replace("\n", "<br/>"), styles["BodyText"]))
            story.append(Spacer(1, 8))
        if references:
            story.append(Paragraph("References", styles["Heading1"]))
            for paper in references:
                authors = ", ".join(paper.get("authors", [])) or "Author unknown"
                year = paper.get("year") or "n.d."
                citation = f"[{numbers[paper['id']]}] {authors} ({year}). {paper.get('title', 'Untitled')}."
                if paper.get("doi"):
                    citation += f" https://doi.org/{paper['doi']}"
                story.append(Paragraph(escape(citation), styles["BodyText"]))
        SimpleDocTemplate(str(path), pagesize=A4).build(story)
        return path

    raise ValueError("Unsupported manuscript export format")
