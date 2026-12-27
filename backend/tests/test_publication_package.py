import hashlib
import json
import zipfile

from app.publication_package import build_publication_package


class FakeStore:
    def claim_evidence_summary(self, project_id, claim_id):
        return {"status": "mixed_evidence", "evidence_count": 2, "supporting_count": 1, "contradicting_count": 1}


def test_publication_bundle_contains_sources_checklist_and_checksums(tmp_path):
    manuscript = {
        "id": "manuscript-1", "project_id": "project-1", "title": "A test manuscript",
        "version": 3, "sections": [{"heading": "Introduction", "body": "A sourced introduction.", "order": 1, "citations": ["paper-1"]}],
    }
    papers = [{"id": "paper-1", "title": "Source study", "authors": ["A. Researcher"], "year": 2025, "doi": "10.1000/example"}]
    package_path, manifest = build_publication_package(manuscript, papers, ["latex"], "generic_academic_v1", str(tmp_path), [{"id": "claim-1"}], FakeStore())
    with zipfile.ZipFile(package_path) as archive:
        names = set(archive.namelist())
        assert {"manuscript.latex", "references.bib", "source-register.json", "integrity-report.json", "submission-checklist.json", "SHA256SUMS.json"}.issubset(names)
        source_register = json.loads(archive.read("source-register.json"))
        assert source_register[0]["id"] == "paper-1"
        sums = json.loads(archive.read("SHA256SUMS.json"))
        assert sums["files"]["references.bib"] == hashlib.sha256(archive.read("references.bib")).hexdigest()
        checklist = json.loads(archive.read("submission-checklist.json"))
        assert checklist["template"]["id"] == "generic_academic_v1"
        assert checklist["template"]["version"] == "1.0.0"
    assert manifest["manuscript_version"] == 3
