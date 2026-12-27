from docx import Document
import fitz

from app.manuscript_export import export_manuscript


def sample():
    manuscript = {
        "title": "Evidence-Based Research",
        "sections": [
            {"heading": "Abstract", "body": "Structured abstract content.", "order": 1, "citations": []},
            {"heading": "I. Introduction", "body": "A concise introduction.", "order": 2, "citations": ["paper-1"]},
            {"heading": "II. Methods", "body": "A reproducible method.", "order": 3, "citations": []},
            {"heading": "III. Results", "body": "Recorded metrics.", "order": 4, "citations": [], "tables": [{"caption": "Table I. Model performance.", "columns": ["Model", "MAE"], "rows": [["Random Forest", "0.47"]], "note": "Test split."}]},
            {"heading": "Index Terms", "body": "machine learning; reproducibility", "order": 4, "citations": []},
        ],
    }
    papers = [{"id": "paper-1", "title": "A Relevant Study", "authors": ["A. Author"],
               "year": 2025, "doi": "10.1000/example"}]
    return manuscript, papers


def test_docx_export_contains_sections_and_references(tmp_path):
    manuscript, papers = sample()
    path = export_manuscript(manuscript, papers, "docx", str(tmp_path / "paper.docx"))
    document = Document(path)
    text = "\n".join(p.text for p in document.paragraphs)
    assert "Evidence-Based Research" in text
    assert "Introduction" in text
    assert "A Relevant Study" in text
    assert len(document.tables) == 1
    assert "Random Forest" in document.tables[0].cell(1, 0).text


def test_ieee_latex_uses_ieeetran_class_and_numeric_references(tmp_path):
    manuscript, papers = sample()
    path = export_manuscript(manuscript, papers, "latex", str(tmp_path / "paper.tex"), "ieee_conference_v1")
    text = path.read_text(encoding="utf-8")
    assert r"\documentclass[conference]{IEEEtran}" in text
    assert r"\begin{IEEEkeywords}" in text
    assert r"\bibitem{ref1}" in text
    assert "[1]" in text
    assert r"\begin{table}" in text
    assert "Random Forest" in text


def test_ieee_pdf_is_two_column_and_contains_manuscript_content(tmp_path):
    manuscript, papers = sample()
    path = export_manuscript(manuscript, papers, "pdf", str(tmp_path / "paper.pdf"), "ieee_conference_v1")
    document = fitz.open(path)
    text = "\n".join(page.get_text() for page in document)
    document.close()
    assert "Evidence-Based Research" in text
    assert "A Relevant Study" in text
    assert "Index Terms" in text
    assert "Table I. Model performance." in text
    assert "Random Forest" in text


def test_apa_latex_uses_article_class(tmp_path):
    manuscript, papers = sample()
    path = export_manuscript(manuscript, papers, "latex", str(tmp_path / "apa.tex"), "apa7_manuscript_v1")
    text = path.read_text(encoding="utf-8")
    assert r"\documentclass[12pt]{article}" in text
    assert r"\bibitem[A. Author (2025)]{ref1}" in text


def test_pdf_renders_markdown_without_leaking_syntax(tmp_path):
    manuscript, papers = sample()
    manuscript["sections"][2]["body"] = (
        "### Reproducibility checks\n\n"
        "The **primary analysis** used " + chr(96) + "RandomForestRegressor" + chr(96) + ".\n\n"
        "- Dataset integrity was reviewed.\n"
        "- The held-out test split was retained.\n\n"
        "1. Fit the baseline model.\n"
        "2. Evaluate test metrics."
    )
    path = export_manuscript(manuscript, papers, "pdf", str(tmp_path / "markdown.pdf"))
    document = fitz.open(path)
    text = "\n".join(page.get_text() for page in document)
    document.close()

    assert "Reproducibility checks" in text
    assert "primary analysis" in text
    assert "RandomForestRegressor" in text
    assert "Dataset integrity was reviewed." in text
    assert "Evaluate test metrics." in text
    assert "###" not in text
    assert "**" not in text
    assert chr(96) not in text


def test_pdf_strips_jats_xml_hides_ccs_in_apa7_and_rounds_table_floats(tmp_path):
    manuscript, papers = sample()
    manuscript["sections"].append({"heading": "CCS Concepts", "body": "ACM only.", "order": 5, "citations": []})
    manuscript["sections"][1]["body"] = "<jats:p>Clean abstract text.</jats:p>"
    manuscript["sections"][3]["tables"][0]["rows"] = [["Random Forest", "0.4649596225015141"]]
    path = export_manuscript(manuscript, papers, "pdf", str(tmp_path / "apa_clean.pdf"), "apa7_manuscript_v1")
    document = fitz.open(path)
    text = "\n".join(page.get_text() for page in document)
    document.close()

    assert "<jats:p>" not in text
    assert "</jats:p>" not in text
    assert "Clean abstract text." in text
    assert "CCS Concepts" not in text
    assert "I. Introduction" not in text
    assert "0.4650" in text
    assert "0.4649596225015141" not in text


def test_latex_strips_jats_and_converts_markdown_bold(tmp_path):
    manuscript, papers = sample()
    manuscript["sections"][0]["body"] = "**Background:** <jats:p>Study summary.</jats:p>"
    path = export_manuscript(manuscript, papers, "latex", str(tmp_path / "clean.tex"), "ieee_conference_v1")
    text = path.read_text(encoding="utf-8")
    assert r"\textbf{Background:}" in text
    assert "<jats:p>" not in text
    assert "**" not in text
