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
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT
from reportlab.lib.pagesizes import A4, letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import (BaseDocTemplate, Frame, Image, PageTemplate, Paragraph, Spacer, Table, TableStyle, ListFlowable, ListItem, Preformatted)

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


def _strip_markup_tags(value: str) -> str:
    """Strip JATS/HTML/XML tags from provider metadata (e.g. <jats:p>) safely."""
    cleaned = re.sub(r"</?[A-Za-z][A-Za-z0-9:_-]*(?:\s[^>]*)?>", " ", value or "")
    return re.sub(r"[ \t]+", " ", cleaned)


def _format_cell(value: object) -> str:
    """Round long bare floats in tables to 4 decimals while preserving scientific notation and text."""
    text = str(value)
    if re.fullmatch(r"-?\d+\.\d{6,}", text.strip()):
        try:
            return f"{float(text):.4f}"
        except ValueError:
            return text
    return text


def _latex_inline(value: str) -> str:
    """Convert basic Markdown inline formatting to LaTeX commands after stripping XML tags."""
    text = _strip_markup_tags(value)
    tokens: list[tuple[str, str]] = []

    def stash(cmd: str, inner: str) -> str:
        idx = len(tokens)
        tokens.append((cmd, inner))
        return f"\x00TK{idx}\x00"

    text = re.sub(r"\*\*(.+?)\*\*|__(.+?)__", lambda m: stash("textbf", m.group(1) or m.group(2)), text)
    text = re.sub(r"(?<!\*)\*([^*\n]+)\*(?!\*)", lambda m: stash("textit", m.group(1)), text)
    text = re.sub(r"\x60([^\x60\n]+)\x60", lambda m: stash("texttt", m.group(1)), text)
    escaped = _latex_escape(text)
    for idx, (cmd, inner) in enumerate(tokens):
        escaped = escaped.replace(_latex_escape(f"\x00TK{idx}\x00"), "\\" + cmd + "{" + _latex_escape(inner) + "}")
    return escaped


def _add_docx_markdown_runs(paragraph, value: str) -> None:
    """Append Word runs honoring **bold**, *italic* and `code` markers after stripping XML tags."""
    text = _strip_markup_tags(value)
    pattern = re.compile(r"(\*\*(.+?)\*\*|__(.+?)__|\*([^*\n]+)\*|\x60([^\x60\n]+)\x60)")
    pos = 0
    for match in pattern.finditer(text):
        if match.start() > pos:
            paragraph.add_run(text[pos:match.start()])
        if match.group(2) is not None or match.group(3) is not None:
            run = paragraph.add_run(match.group(2) or match.group(3))
            run.bold = True
        elif match.group(4) is not None:
            run = paragraph.add_run(match.group(4))
            run.italic = True
        elif match.group(5) is not None:
            run = paragraph.add_run(match.group(5))
            run.font.name = "Courier New"
        pos = match.end()
    if pos < len(text):
        paragraph.add_run(text[pos:])


def _latex_escape(value: str) -> str:
    replacements = {"\\": r"\textbackslash{}", "&": r"\&", "%": r"\%", "$": r"\$",
                    "#": r"\#", "_": r"\_", "{": r"\{", "}": r"\}",
                    "~": r"\textasciitilde{}", "^": r"\textasciicircum{}"}
    return "".join(replacements.get(ch, ch) for ch in value)


def _reference_entry(paper: dict, number: int, citation_style: str) -> str:
    authors = ", ".join(paper.get("authors") or ["Author unknown"])
    year = paper.get("year") or "n.d."
    prefix = f"[{number}] " if citation_style == "numeric" else ""
    entry = f"{prefix}{authors} ({year}). {paper.get('title', 'Untitled')}."
    if paper.get("doi"):
        entry += f" https://doi.org/{paper['doi']}"
    elif paper.get("source_url"):
        entry += f" {paper['source_url']}"
    return entry


def _bibitem(paper: dict, number: int, citation_style: str) -> str:
    authors = ", ".join(paper.get("authors") or ["Author unknown"])
    year = paper.get("year") or "n.d."
    entry = f'{authors}, "{paper.get("title", "Untitled")}."'
    if paper.get("doi"):
        entry += f" doi: {paper['doi']}."
    elif paper.get("source_url"):
        entry += f" {paper['source_url']}."
    if citation_style == "author_year":
        label = authors.split(",")[0] + f" ({year})"
        return rf"\bibitem[{_latex_escape(label)}]{{ref{number}}} {_latex_escape(entry)}"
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
                 r"\begin{document}", r"\maketitle"]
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
        lines.append(_latex_inline(abstract.get("body", "")))
        lines.append(r"\end{abstract}")
    term_section = next((s for s in sections if s["heading"].casefold() in {"index terms", "keywords"}), None)
    if style == "ieee" and term_section:
        lines.extend([r"\begin{IEEEkeywords}", _latex_inline(term_section.get("body", "")), r"\end{IEEEkeywords}"])
    elif style == "acm" and term_section:
        lines.append(r"\keywords{" + _latex_inline(term_section.get("body", "")) + "}")

    for item in sections:
        if item is abstract or item is term_section or item["heading"].casefold() == "references":
            continue
        if style != "acm" and item["heading"].casefold() == "ccs concepts":
            continue
        heading = re.sub(r"^[IVX]+\.\s*", "", item["heading"])
        lines.append(r"\section{" + _latex_escape(heading) + "}")
        body = _latex_inline(item.get("body", ""))
        body = body.replace("\n\n", r"\par\medskip " + "\n").replace("\n", r"\par " + "\n")
        body += _latex_escape(_section_citations(item, papers_by_id, numbers, template["citation_style"]))
        lines.append(body)
        for table_data in item.get("tables", []):
            columns = table_data.get("columns", [])
            if not columns:
                continue
            lines.extend([r"\begin{table}[htbp]", r"\centering",
                          r"\caption{" + _latex_escape(table_data.get("caption", "Results table")) + "}",
                          r"\begin{tabular}{" + ("l" * len(columns)) + "}", r"\toprule"])
            lines.append(" & ".join(_latex_escape(str(value)) for value in columns) + r" \\")
            lines.append(r"\midrule")
            for row in table_data.get("rows", []):
                lines.append(" & ".join(_latex_escape(_format_cell(value)) for value in row) + r" \\")
            lines.extend([r"\bottomrule", r"\end{tabular}", r"\end{table}"])
            if table_data.get("note"):
                lines.append(r"\noindent\footnotesize{" + _latex_escape(table_data["note"]) + "}")
        for fig in item.get("figures", []):
            fig_path = Path(fig.get("path", ""))
            lines.extend([r"\begin{figure}[htbp]", r"\centering",
                          r"\includegraphics[width=\columnwidth]{" + _latex_escape(fig_path.name) + "}",
                          r"\caption{" + _latex_escape(fig.get("caption", "Figure")) + "}",
                          r"\end{figure}"])
    if references:
        lines.append(r"\begin{thebibliography}{99}")
        lines.extend(_bibitem(p, numbers[p["id"]], template["citation_style"]) for p in references)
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
    two_column = template["style"] in {"ieee", "acm"}
    section.top_margin = section.bottom_margin = Inches(0.7 if two_column else 1)
    section.left_margin = section.right_margin = Inches(0.7 if two_column else 1)
    normal = document.styles["Normal"]
    normal.font.name = "Times New Roman" if ieee or template["style"] == "apa7" else "Calibri"
    normal.font.size = Pt(9 if two_column else 11)
    title = document.add_heading(manuscript["title"], 0)
    title.alignment = 1
    sections = sorted(manuscript["sections"], key=lambda item: item.get("order", 0))
    papers_by_id, numbers = {p["id"]: p for p in references}, _citation_numbers(references)
    for item in sections:
        heading = item["heading"]
        if heading.casefold() == "references":
            continue
        if template["style"] != "acm" and heading.casefold() == "ccs concepts":
            continue
        if heading.casefold() in {"index terms", "keywords"}:
            if template["style"] == "apa7":
                continue
            p = document.add_paragraph()
            p.add_run("Index Terms—" if ieee else "Keywords: ").bold = True
            p.add_run(item.get("body", ""))
            continue
        display_heading = re.sub(r"^[IVX]+\.\s*", "", heading) if template["style"] == "apa7" else heading
        document.add_heading(display_heading, level=1)
        body = item.get("body", "")
        citation = _section_citations(item, papers_by_id, numbers, template["citation_style"])
        if body:
            for block in body.split("\n"):
                if block.strip():
                    p = document.add_paragraph()
                    _add_docx_markdown_runs(p, block)
            if citation:
                document.add_paragraph(citation.strip())
        for table_data in item.get("tables", []):
            columns = table_data.get("columns", [])
            if not columns:
                continue
            caption = table_data.get("caption", "Results table")
            if template["style"] == "apa7":
                caption = re.sub(r"^Table\s+[IVX]+\.\s*", "Table. ", caption)
            document.add_paragraph(caption)
            table = document.add_table(rows=1, cols=len(columns))
            table.style = "Table Grid"
            for index, value in enumerate(columns):
                table.rows[0].cells[index].text = str(value)
            for row in table_data.get("rows", []):
                cells = table.add_row().cells
                for index, value in enumerate(row[:len(columns)]):
                    cells[index].text = _format_cell(value)
            if table_data.get("note"):
                note = document.add_paragraph("Note. " + table_data["note"])
                note.style = "Caption"
        for fig in item.get("figures", []):
            fig_path = Path(fig.get("path", ""))
            if fig_path.is_file():
                document.add_picture(str(fig_path), width=Inches(3.2 if two_column else 6.0))
                cap = document.add_paragraph(fig.get("caption", "Figure"))
                cap.style = "Caption"
                if fig.get("note"):
                    note = document.add_paragraph("Note. " + fig["note"])
                    note.style = "Caption"
    if references:
        document.add_heading("References", level=1)
        for paper in references:
            number = numbers[paper["id"]]
            document.add_paragraph(_reference_entry(paper, number, template["citation_style"]))
    if two_column:
        _set_docx_columns(section, 2)
    document.save(path)
    return path



def _markdown_inline(value: str) -> str:
    """Convert a safe subset of Markdown inline syntax to ReportLab paragraph markup."""
    text = escape(_strip_markup_tags(value))
    text = re.sub(
        r"\[([^\]]+)\]\((https?://[^\s)]+)\)",
        lambda match: f'<link href="{match.group(2)}" color="blue">{match.group(1)}</link>',
        text,
    )
    text = re.sub(r"\*\*(.+?)\*\*|__(.+?)__", lambda m: f"<b>{m.group(1) or m.group(2)}</b>", text)
    text = re.sub(r"(?<!\*)\*([^*\n]+)\*(?!\*)|(?<!_)_([^_\n]+)_(?!_)",
                  lambda m: f"<i>{m.group(1) or m.group(2)}</i>", text)
    text = re.sub(r"\x60([^\x60\n]+)\x60", r'<font name="Courier">\1</font>', text)
    return text


def _markdown_flowables(value: str, styles) -> list:
    """Render manuscript Markdown as semantic PDF paragraphs, lists and code blocks."""
    lines = (value or "").replace("\r\n", "\n").replace("\r", "\n").split("\n")
    story: list = []
    paragraph: list[str] = []
    list_items: list[str] = []
    list_kind: str | None = None
    code_lines: list[str] | None = None

    def flush_paragraph() -> None:
        if paragraph:
            content = "<br/>".join(_markdown_inline(line.strip()) for line in paragraph)
            story.append(Paragraph(content, styles["ResearchBody"]))
            paragraph.clear()

    def flush_list() -> None:
        nonlocal list_kind
        if list_items:
            items = [ListItem(Paragraph(_markdown_inline(item), styles["ResearchBody"]),
                             leftIndent=10, bulletColor=colors.black) for item in list_items]
            story.append(ListFlowable(items, bulletType="bullet" if list_kind == "bullet" else "1",
                                      start="1", leftIndent=15, bulletFontName="Times-Roman",
                                      bulletFontSize=7, spaceAfter=4))
            list_items.clear()
        list_kind = None

    fence = chr(96) * 3
    for raw in lines:
        line = raw.strip()
        if code_lines is not None:
            if line.startswith(fence):
                story.append(Preformatted("\n".join(code_lines), styles["ResearchCode"]))
                code_lines = None
            else:
                code_lines.append(raw)
            continue
        if line.startswith(fence):
            flush_paragraph()
            flush_list()
            code_lines = []
            continue
        if not line:
            flush_paragraph()
            flush_list()
            continue

        heading = re.match(r"^(#{1,6})\s+(.+?)\s*#*$", line)
        if heading:
            flush_paragraph()
            flush_list()
            level = min(len(heading.group(1)), 3)
            story.append(Paragraph(_markdown_inline(heading.group(2)),
                                   styles[f"ResearchMarkdownH{level}"]))
            continue

        bullet = re.match(r"^(?:[-+*])\s+(.+)$", line)
        numbered = re.match(r"^\d+[.)]\s+(.+)$", line)
        if bullet or numbered:
            flush_paragraph()
            kind = "bullet" if bullet else "number"
            if list_kind and list_kind != kind:
                flush_list()
            list_kind = kind
            list_items.append((bullet or numbered).group(1))
            continue

        quote = re.match(r"^>\s?(.*)$", line)
        if quote:
            flush_paragraph()
            flush_list()
            story.append(Paragraph("<i>" + _markdown_inline(quote.group(1)) + "</i>",
                                   styles["ResearchBody"]))
            continue

        if line.startswith("Reproducibility manifest:"):
            flush_paragraph()
            flush_list()
            story.append(Paragraph(escape(line), styles["ResearchManifest"]))
            continue

        flush_list()
        paragraph.append(line)

    if code_lines is not None:
        story.append(Preformatted("\n".join(code_lines), styles["ResearchCode"]))
    flush_paragraph()
    flush_list()
    return story


def _pdf_export(manuscript: dict, references: list[dict], path: Path, template: dict) -> Path:
    styles = getSampleStyleSheet()
    ieee = template["style"] == "ieee"
    two_column = template["style"] in {"ieee", "acm"}
    styles.add(ParagraphStyle(name="ResearchTitle", parent=styles["Title"], fontName="Times-Bold",
                              fontSize=16 if two_column else 18, leading=19 if two_column else 22,
                              alignment=TA_CENTER, spaceAfter=10))
    styles.add(ParagraphStyle(name="ResearchBody", parent=styles["BodyText"], fontName="Times-Roman",
                              fontSize=8 if two_column else 10, leading=9.5 if two_column else 14,
                              alignment=TA_JUSTIFY, spaceAfter=5))
    styles.add(ParagraphStyle(name="ResearchHeading", parent=styles["Heading2"], fontName="Times-Bold",
                              fontSize=9 if two_column else 12, leading=11 if two_column else 15, spaceBefore=7, spaceAfter=4))
    styles.add(ParagraphStyle(name="ResearchSmall", parent=styles["BodyText"], fontName="Times-Roman",
                              fontSize=7 if two_column else 9, leading=8.5 if two_column else 12, spaceAfter=3))
    styles.add(ParagraphStyle(name="ResearchMarkdownH1", parent=styles["Heading1"], fontName="Times-Bold",
                              fontSize=11 if two_column else 14, leading=13 if two_column else 17, spaceBefore=7, spaceAfter=4))
    styles.add(ParagraphStyle(name="ResearchMarkdownH2", parent=styles["Heading2"], fontName="Times-Bold",
                              fontSize=9 if two_column else 12, leading=11 if two_column else 15, spaceBefore=6, spaceAfter=3))
    styles.add(ParagraphStyle(name="ResearchMarkdownH3", parent=styles["Heading3"], fontName="Times-BoldItalic",
                              fontSize=8 if two_column else 11, leading=10 if two_column else 14, spaceBefore=5, spaceAfter=2))
    styles.add(ParagraphStyle(name="ResearchCode", parent=styles["Code"], fontName="Courier",
                              fontSize=6.5 if two_column else 8, leading=8 if two_column else 10, spaceAfter=4))
    styles.add(ParagraphStyle(name="ResearchManifest", parent=styles["BodyText"], fontName="Courier",
                              fontSize=5.8 if two_column else 7.2, leading=7.2 if two_column else 9,
                              alignment=TA_LEFT, spaceAfter=4))
    page_size = letter if template["style"] == "apa7" else A4
    margin = 42 if two_column else 54
    doc = BaseDocTemplate(str(path), pagesize=page_size, leftMargin=margin, rightMargin=margin,
                          topMargin=margin, bottomMargin=margin)
    if two_column:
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
        story.append(Paragraph("<b>Abstract—</b>", styles["ResearchBody"]))
        story.extend(_markdown_flowables(abstract.get("body", ""), styles))
    terms = next((s for s in sections if s["heading"].casefold() in {"index terms", "keywords"}), None)
    if ieee and terms:
        story.append(Paragraph("<b>Index Terms—</b>", styles["ResearchBody"]))
        story.extend(_markdown_flowables(terms.get("body", ""), styles))
    for item in sections:
        if item is abstract or item is terms or item["heading"].casefold() == "references":
            continue
        if template["style"] != "acm" and item["heading"].casefold() == "ccs concepts":
            continue
        heading_text = re.sub(r"^[IVX]+\.\s*", "", item["heading"]) if template["style"] == "apa7" else item["heading"]
        story.append(Paragraph(escape(heading_text), styles["ResearchHeading"]))
        body = item.get("body", "")
        if body:
            story.extend(_markdown_flowables(body, styles))
            citation = _section_citations(item, {p["id"]: p for p in references}, numbers, template["citation_style"])
            if citation:
                story.append(Paragraph(escape(citation.strip()), styles["ResearchBody"]))
        for table_data in item.get("tables", []):
            columns = table_data.get("columns", [])
            if not columns:
                continue
            caption = table_data.get("caption", "Results table")
            if template["style"] == "apa7":
                caption = re.sub(r"^Table\s+[IVX]+\.\s*", "Table. ", caption)
            story.append(Paragraph(escape(caption), styles["ResearchSmall"]))
            data = [[Paragraph("<b>" + escape(str(value)) + "</b>", styles["ResearchSmall"]) for value in columns]]
            for row in table_data.get("rows", []):
                data.append([Paragraph(escape(_format_cell(value)), styles["ResearchSmall"]) for value in row[:len(columns)]])
            table_width = (page_size[0] - 2 * margin - 13) / 2 if two_column else page_size[0] - 2 * margin
            table = Table(data, colWidths=[table_width / len(columns)] * len(columns), repeatRows=1, hAlign="LEFT")
            table.setStyle(TableStyle([
                ("GRID", (0, 0), (-1, -1), 0.25, colors.grey),
                ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 3),
                ("RIGHTPADDING", (0, 0), (-1, -1), 3),
            ]))
            story.append(table)
            if table_data.get("note"):
                story.append(Paragraph("Note. " + escape(table_data["note"]), styles["ResearchSmall"]))
        for fig in item.get("figures", []):
            fig_path = Path(fig.get("path", ""))
            if fig_path.is_file():
                target_w = ((page_size[0] - 2 * margin - 13) / 2 - 4) if two_column else (page_size[0] - 2 * margin)
                img = Image(str(fig_path))
                aspect = img.imageHeight / float(img.imageWidth or 1)
                img.drawWidth = target_w
                img.drawHeight = min(target_w * aspect, page_size[1] * 0.42)
                if img.drawHeight < target_w * aspect:
                    img.drawWidth = img.drawHeight / aspect
                story.append(Spacer(1, 4))
                story.append(img)
                story.append(Paragraph("<i>" + escape(fig.get("caption", "Figure")) + "</i>", styles["ResearchSmall"]))
                if fig.get("note"):
                    story.append(Paragraph("Note. " + escape(fig["note"]), styles["ResearchSmall"]))
    if references:
        story.append(Paragraph("References", styles["ResearchHeading"]))
        for paper in references:
            number = numbers[paper["id"]]
            entry = _reference_entry(paper, number, template["citation_style"])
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
