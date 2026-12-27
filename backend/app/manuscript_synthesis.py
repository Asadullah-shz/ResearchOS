"""Deterministic, provenance-preserving candidate manuscript synthesis."""
from __future__ import annotations
import json

def build_evidence_grounded_sections(plan: dict, papers: list[dict], experiments: list[dict], store) -> list[dict]:
    content = plan["content"]
    paper_lines = []
    for paper in papers:
        authors = ", ".join(paper.get("authors") or []) or "Authors not recorded"
        year = paper.get("year") or "n.d."
        doi = paper.get("doi")
        paper_lines.append(f"- {paper['title']} ({authors}, {year})" + (f"; DOI: {doi}" if doi else "") + f" [project paper ID: {paper['id']}] .")
    literature_body = ("The project literature inventory contains saved records. These are candidate sources; metadata has not been verified as support for any particular claim.\n\n" + ("\n".join(paper_lines) if paper_lines else "No saved papers are available. Literature synthesis remains incomplete."))
    result_lines, run_ids = [], []
    for experiment in experiments:
        for run in store.list_experiment_runs(experiment["project_id"], experiment["id"]):
            if run["status"] != "completed":
                continue
            run_ids.append(run["id"])
            result_lines.append(f"### {experiment['config'].get('name', experiment['id'])}\n- Experiment: {experiment['id']}\n- Run: {run['id']}\n- Type: {experiment['config'].get('experiment_type')}\n- Machine-recorded result: {json.dumps(run['result'], ensure_ascii=False, sort_keys=True)}\n- Reproducibility manifest: {json.dumps(run['manifest'], ensure_ascii=False, sort_keys=True)}")
    objectives = "\n".join(f"- {item}" for item in content.get("objectives", []))
    hypotheses = "\n".join(f"- {item}" for item in content.get("hypotheses", [])) or "No hypotheses were recorded in the approved protocol."
    methods = content.get("methodology", "Methodology not recorded.")
    limitations = ["Only saved project paper metadata and completed experiment runs are included.", "No passage-level evidence claims have been promoted to verified findings.", "Bias, missingness, external validity, measurement validity and protocol deviations require researcher assessment."]
    return [
      {"heading":"Introduction and research objectives","body":f"Research question: {content['research_question']}\n\nObjectives:\n{objectives}\n\nHypotheses:\n{hypotheses}","order":1,"citations":[]},
      {"heading":"Literature inventory (candidate sources)","body":literature_body,"order":2,"citations":[p["id"] for p in papers]},
      {"heading":"Methods","body":f"Approved protocol: {plan['plan_id']} version {plan['version']} (SHA-256: {plan['content_sha256']}).\n\n{methods}\n\nVerify this section against actual execution records.","order":3,"citations":[]},
      {"heading":"Results (recorded outputs)","body":"\n\n".join(result_lines) if result_lines else "No completed experiment runs were selected. Results cannot be drafted until an approved experiment has completed.","order":4,"citations":[],"experiment_run_ids":run_ids},
      {"heading":"Discussion (researcher interpretation required)","body":"Interpretation is intentionally withheld. Compare recorded results with prespecified hypotheses and literature; assess practical significance, uncertainty, contradictions and null findings. No causal or generalizable conclusion is inferred automatically.","order":5,"citations":[]},
      {"heading":"Limitations and unresolved checks","body":"\n".join(f"- {item}" for item in limitations),"order":6,"citations":[]}
    ]
