from docx import Document
import fitz

from app.manuscript_export import export_manuscript


def sample():
    manuscript = {
        "title": "Evidence-Based Research",
        "sections": [
            {
                "heading": "Introduction",
                "body": "A concise introduction.",
                "order": 0,
                "citations": ["paper-1"],
            },
            {
                "heading": "Methods",
                "body": "A reproducible method.",
                "order": 1,
                "citations": [],
            },
        ],
    }
    papers = [{
        "id": "paper-1",
        "title": "A Relevant Study",
        "authors": ["A. Author"],
        "year": 2025,
        "doi": "10.1000/example",
    }]
    return manuscript, papers


def test_docx_export_contains_sections_and_references(tmp_path):
    manuscript, papers = sample()
    path = export_manuscript(manuscript, papers, "docx", str(tmp_path / "paper.docx"))
    document = Document(path)
    text = "\n".join(paragraph.text for paragraph in document.paragraphs)
    assert "Evidence-Based Research" in text
    assert "Introduction" in text
    assert "A Relevant Study" in text


def test_latex_export_contains_citation_and_bibliography(tmp_path):
    manuscript, papers = sample()
    path = export_manuscript(manuscript, papers, "latex", str(tmp_path / "paper.tex"))
    text = path.read_text(encoding="utf-8")
    assert r"\cite" not in text
    assert r"\bibitem{ref1}" in text
    assert "Introduction" in text


def test_pdf_export_contains_manuscript_content(tmp_path):
    manuscript, papers = sample()
    path = export_manuscript(manuscript, papers, "pdf", str(tmp_path / "paper.pdf"))
    document = fitz.open(path)
    text = "\n".join(page.get_text() for page in document)
    document.close()
    assert "Evidence-Based Research" in text
    assert "A Relevant Study" in text
