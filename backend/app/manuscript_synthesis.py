"""Deterministic, provenance-preserving manuscript synthesis from approved artifacts."""
from __future__ import annotations
import json


def build_evidence_grounded_sections(plan: dict, papers: list[dict], experiments: list[dict], store, project_id: str) -> list[dict]:
    content = plan["content"]
    paper_lines = []
    for paper in papers:
        authors = ", ".join(paper.get("authors") or []) or "Authors not recorded"
        year = paper.get("year") or "n.d."
        doi = paper.get("doi")
        paper_lines.append(f"- {paper['title']} ({authors}, {year})" + (f"; DOI: {doi}" if doi else "") + f" [project paper ID: {paper['id']}].")
    literature_body = ("Saved project records are candidate sources. Bibliographic metadata and abstracts are not treated as verified support for individual claims.\n\n" + ("\n".join(paper_lines) if paper_lines else "No saved papers are available; literature synthesis remains incomplete."))
    result_lines, run_ids = [], []
    for experiment in experiments:
        for run in store.list_experiment_runs(project_id, experiment["id"]):
            if run["status"] != "completed":
                continue
            run_ids.append(run["id"])
            result_lines.append(f"### {experiment['config'].get('name', experiment['id'])}\n- Experiment ID: {experiment['id']}\n- Run ID: {run['id']}\n- Type: {experiment['config'].get('experiment_type')}\n- Machine-recorded result: {json.dumps(run['result'], ensure_ascii=False, sort_keys=True)}\n- Reproducibility manifest: {json.dumps(run['manifest'], ensure_ascii=False, sort_keys=True)}")
    claim_lines, contradictions, claim_ids, evidence_chunk_ids = [], [], [], set()
    for claim in store.list_evidence_claims(project_id):
        summary = store.claim_evidence_summary(project_id, claim["id"])
        links = store.list_claim_evidence(project_id, claim["id"])
        claim_ids.append(claim["id"])
        evidence_chunk_ids.update(link["chunk_id"] for link in links)
        claim_lines.append(f"- Claim {claim['id']}: {claim.get('claim_text', claim.get('text', 'Claim text unavailable'))}; evidence links={summary.get('evidence_count', 0)}; support={summary.get('supporting_count', 0)}; contradiction={summary.get('contradicting_count', 0)}; status={summary.get('status', 'unassessed')}.")
        if summary.get("contradicting_count", 0) or summary.get("status") == "mixed_evidence":
            contradictions.append(f"- Claim {claim['id']} has researcher-linked contradictory or mixed evidence; review required.")
    objectives = "\n".join(f"- {item}" for item in content.get("objectives", []))
    hypotheses = "\n".join(f"- {item}" for item in content.get("hypotheses", [])) or "No hypotheses were recorded in the approved protocol."
    methods = content.get("methodology", "Methodology not recorded.")
    limitations = ["Only saved project literature metadata, linked evidence records and completed experiment runs are included.", "Evidence relations reflect current researcher-entered assessments; automated checks do not determine scientific support.", "Potential bias, missingness, external validity, measurement validity, protocol deviations and unlinked evidence require researcher assessment.", "Discussion and causal/generalizable interpretation must be written and approved by the researcher."]
    return [
      {"heading":"Introduction and research objectives","body":f"Research question: {content['research_question']}\n\nObjectives:\n{objectives}\n\nHypotheses:\n{hypotheses}","order":1,"citations":[]},
      {"heading":"Literature inventory (candidate sources)","body":literature_body,"order":2,"citations":[p["id"] for p in papers]},
      {"heading":"Evidence map and contradictions","body":"\n".join(claim_lines + contradictions) if claim_lines else "No project claims have been linked to evidence passages. Add claims and researcher-assessed evidence before making literature-supported conclusions.","order":3,"citations":[],"claim_ids":claim_ids,"evidence_chunk_ids":sorted(evidence_chunk_ids),"contradiction_flags":contradictions},
      {"heading":"Methods","body":f"Approved protocol: {plan['plan_id']} version {plan['version']} (SHA-256: {plan['content_sha256']}).\n\n{methods}\n\nVerify this section against actual execution records.","order":4,"citations":[]},
      {"heading":"Results (recorded outputs)","body":"\n\n".join(result_lines) if result_lines else "No completed experiment runs were selected. Results cannot be drafted until an approved experiment has completed.","order":5,"citations":[],"experiment_run_ids":run_ids},
      {"heading":"Discussion (researcher interpretation required)","body":"Interpretation is intentionally withheld. Compare recorded results with prespecified hypotheses and researcher-assessed evidence; assess practical significance, uncertainty, contradictions and null findings. No causal or generalizable conclusion is inferred automatically.","order":6,"citations":[]},
      {"heading":"Limitations and unresolved checks","body":"\n".join(f"- {item}" for item in limitations),"order":7,"citations":[]}
    ]
