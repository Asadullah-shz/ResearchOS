"""Structured scientific manuscript synthesis with explicit provenance and review gaps."""
from __future__ import annotations

import json
import re


def _metric_lines(result: dict) -> list[str]:
    lines = []
    for split_name in ("validation_metrics", "test_metrics", "metrics"):
        metrics = result.get(split_name)
        if isinstance(metrics, dict):
            values = ", ".join(
                f"{key.upper()}={value}" for key, value in metrics.items()
                if isinstance(value, (int, float)) and key not in {"count", "n"}
            )
            if values:
                lines.append(f"{split_name.replace('_', ' ').title()} (n={metrics.get('count', metrics.get('n', 'not recorded'))}): {values}.")
    for key, value in result.items():
        if key in {"validation_metrics", "test_metrics", "metrics", "training", "features", "warnings"}:
            continue
        if isinstance(value, (int, float, str, bool)):
            lines.append(f"{key.replace('_', ' ').title()}: {value}.")
    return lines


def _experiment_record(experiment: dict, run: dict) -> str:
    config = experiment.get("config") or {}
    result = run.get("result") or {}
    manifest = run.get("manifest") or {}
    lines = [
        f"Experiment: {config.get('name', experiment.get('id', 'Unnamed experiment'))}.",
        f"Method: {config.get('experiment_type', result.get('method', 'not recorded'))}.",
        f"Model: {result.get('model', 'Not applicable or not recorded')}.",
        f"Dataset SHA-256: {manifest.get('dataset_sha256', experiment.get('dataset_sha256', 'not recorded'))}.",
        f"Configuration SHA-256: {manifest.get('experiment_config_sha256', experiment.get('config_sha256', 'not recorded'))}.",
        f"Random seed: {manifest.get('seed', config.get('seed', 'not recorded'))}.",
    ]
    if result.get("features"):
        lines.append("Predictors: " + ", ".join(result["features"]) + ".")
    if result.get("target"):
        lines.append(f"Outcome: {result['target']}.")
    lines.extend(_metric_lines(result))
    if result.get("coefficient") is not None:
        lines.append(f"Correlation coefficient: {result['coefficient']}; p-value: {result.get('p_value', 'not recorded')}; confidence interval: {result.get('confidence_interval', 'not recorded')}.")
    if result.get("warnings"):
        lines.append("Execution warnings: " + " ".join(str(item) for item in result["warnings"]))
    if manifest:
        lines.append("Reproducibility manifest: " + json.dumps(manifest, sort_keys=True, ensure_ascii=False))
    return "\n".join(lines)


def build_evidence_grounded_sections(plan: dict, papers: list[dict], experiments: list[dict], store, project_id: str) -> list[dict]:
    content = plan["content"]
    question = content.get("research_question", "Research question not recorded.")
    objectives = content.get("objectives", [])
    hypotheses = content.get("hypotheses", [])
    keywords = list(dict.fromkeys(re.findall(r"[A-Za-z][A-Za-z0-9-]{2,}", question)))[:8]

    paper_records = []
    for index, paper in enumerate(papers, 1):
        authors = ", ".join(paper.get("authors") or []) or "Authors not recorded"
        year = paper.get("year") or "n.d."
        doi = paper.get("doi")
        result_summaries = []
    for experiment in experiments:
        for run in store.list_experiment_runs(project_id, experiment["id"]):
            if run["status"] == "completed":
                compact = "; ".join(_metric_lines(run.get("result") or {}))
                if compact:
                    result_summaries.append(f"{experiment.get('config', {}).get('name', experiment['id'])}: {compact}")
    abstract_results = " ".join(result_summaries) if result_summaries else "No completed experiment metrics are available."
    abstract = (paper.get("abstract") or "").strip()
        record = f"[{index}] {paper.get('title', 'Untitled')} — {authors} ({year})"
        if doi:
            record += f". DOI: https://doi.org/{doi}"
        if abstract:
            record += f"\nIndexed abstract (metadata; not independently verified): {abstract}"
        record += f"\nProject source ID: {paper['id']}."
        paper_records.append(record)
    literature_body = (
        "The following records were retrieved and saved during the project's literature discovery. "
        "They are a source inventory, not a completed critical literature review. Abstracts and metadata "
        "must be checked against the publisher or repository full text before substantive claims are made.\n\n"
        + ("\n\n".join(paper_records) if paper_records else
           "No saved literature records are available. The literature review cannot be completed until relevant sources are screened and saved.")
    )

    claim_lines, contradictions, claim_ids, evidence_chunk_ids = [], [], [], set()
    for claim in store.list_evidence_claims(project_id):
        summary = store.claim_evidence_summary(project_id, claim["id"])
        links = store.list_claim_evidence(project_id, claim["id"])
        claim_ids.append(claim["id"])
        evidence_chunk_ids.update(link["chunk_id"] for link in links)
        claim_lines.append(
            f"- Claim {claim['id']}: {claim.get('claim_text', claim.get('text', 'Claim text unavailable'))}; "
            f"links={summary.get('evidence_count', 0)}; supporting={summary.get('supporting_count', 0)}; "
            f"contradicting={summary.get('contradicting_count', 0)}; assessment={summary.get('status', 'unassessed')}."
        )
        if summary.get("contradicting_count", 0) or summary.get("status") == "mixed_evidence":
            contradictions.append(f"- Claim {claim['id']} has mixed or contradictory researcher-linked evidence and requires adjudication.")
    evidence_body = "\n".join(claim_lines + contradictions) if claim_lines else (
        "No claims have been linked to inspected source passages. Do not make literature-supported factual claims "
        "until passages have been reviewed and linked."
    )

    run_records, run_ids = [], []
    for experiment in experiments:
        for run in store.list_experiment_runs(project_id, experiment["id"]):
            if run["status"] != "completed":
                continue
            run_ids.append(run["id"])
            run_records.append(_experiment_record(experiment, run))
    results_body = "\n\n".join(run_records) if run_records else (
        "No completed experiment runs were selected. Results must not be inferred or fabricated."
    )

    objective_text = "\n".join(f"- {item}" for item in objectives) or "Objectives were not recorded."
    hypothesis_text = "\n".join(f"- {item}" for item in hypotheses) or "No prespecified hypotheses were recorded."
    methodology = content.get("methodology", "Methodology not recorded.")
    inclusion = "\n".join(f"- {item}" for item in content.get("inclusion_criteria", [])) or "No explicit inclusion criteria recorded."
    exclusion = "\n".join(f"- {item}" for item in content.get("exclusion_criteria", [])) or "No explicit exclusion criteria recorded."

    abstract = (
        f"**Background:** This study addresses the following research question: {question}\n\n"
        f"**Objective:** {', '.join(objectives) if objectives else 'Objectives were not recorded.'}\n\n"
        f"**Methods:** {methodology}\n\n"
        f"**Results:** {abstract_results}\n\n"
        "**Conclusion:** The recorded results are preliminary outputs from the specified dataset and analysis. "
        "Interpretation, external validation and comparison with prior work require researcher review. "
        "This abstract is a structured candidate and must be revised after scientific review."
    )

    methods_body = (
        f"Approved protocol: {plan['plan_id']} version {plan['version']} "
        f"(SHA-256: {plan['content_sha256']}).\n\n"
        f"Research design and analysis plan:\n{methodology}\n\n"
        f"Objectives:\n{objective_text}\n\nHypotheses:\n{hypothesis_text}\n\n"
        f"Inclusion criteria:\n{inclusion}\n\nExclusion criteria:\n{exclusion}\n\n"
        "The exact dataset checksum, experiment configuration checksum, software versions, seed and run identifiers "
        "are retained in the experiment records below. Verify that the implemented procedure matches the approved protocol."
    )
    experiment_setup = "\n\n".join(
        f"- {experiment.get('config', {}).get('name', experiment['id'])}: "
        f"type={experiment.get('config', {}).get('experiment_type')}; "
        f"configuration SHA-256={experiment.get('config_sha256', 'not recorded')}; "
        f"dataset SHA-256={experiment.get('dataset_sha256', 'not recorded')}."
        for experiment in experiments
    ) or "No experiment configurations were selected."

    discussion = (
        "The recorded outputs are reported descriptively above. Statistical significance, predictive performance "
        "and practical significance are distinct concepts and must not be conflated. Compare each result with the "
        "prespecified hypotheses and the full-text literature. Assess uncertainty, model calibration, residual "
        "structure, class or target distribution, sensitivity to preprocessing, and possible dataset shift. "
        "No causal inference or population-level generalization is justified by this analysis alone.\n\n"
        "Researcher interpretation required: explain which findings are supported, contradicted or unresolved by "
        "the inspected evidence passages; compare results with prior studies; and discuss plausible explanations "
        "without overstating the available data."
    )
    limitations = [
        "The literature inventory may contain metadata-only records; full-text screening and passage-level verification are required.",
        "Researcher-linked evidence relations are assessments, not automated proof of scientific support.",
        "The experiment outputs may represent baseline analyses without tuning or external validation; inspect each run warning.",
        "Dataset selection, measurement validity, missingness, duplicate observations, sampling bias and external validity require domain review.",
        "Protocol deviations, exclusions, preprocessing decisions and sensitivity analyses must be documented.",
        "Discussion, novelty claims, causal interpretation and generalizability require researcher assessment.",
    ]
    conclusion = (
        f"This study was designed to investigate: {question} "
        "The available completed runs provide an initial empirical record under the saved protocol and dataset version. "
        "A definitive conclusion is withheld until the researcher verifies the results, assesses robustness, completes "
        "the literature comparison and approves the interpretation."
    )
    sections = [
        {"heading": "Abstract", "body": abstract, "order": 1, "citations": []},
        {"heading": "Index Terms", "body": "; ".join(keywords) if keywords else "Keywords require researcher selection.", "order": 2, "citations": []},
        {"heading": "CCS Concepts", "body": "ACM classification concepts require author selection from the current ACM Computing Classification System.", "order": 2, "citations": []},
        {"heading": "I. Introduction", "body": (
            f"This research examines the question: {question}\n\n"
            f"The study objectives are:\n{objective_text}\n\n"
            "The motivation, disciplinary context, research gap and contribution must be completed from verified "
            "primary literature. ResearchOS does not infer novelty from search metadata. State the specific gap only "
            "after reviewing the cited full texts."
        ), "order": 3, "citations": []},
        {"heading": "II. Related Work", "body": literature_body, "order": 4, "citations": [p["id"] for p in papers]},
        {"heading": "III. Materials and Methods", "body": methods_body, "order": 5, "citations": []},
        {"heading": "IV. Dataset and Data Quality", "body": (
            "Dataset provenance, license, checksum, row and column counts, missingness, duplicate observations, "
            "inclusion/exclusion decisions and preprocessing must be reported from the registered dataset and its "
            "integrity report. The exact dataset checksum is preserved in the experiment reproducibility manifest. "
            "Document whether repeated rows represent legitimate repeated measurements or data duplication."
        ), "order": 6, "citations": []},
        {"heading": "V. Experimental Setup", "body": experiment_setup, "order": 7, "citations": []},
        {"heading": "VI. Results", "body": results_body, "order": 8, "citations": [], "experiment_run_ids": run_ids},
        {"heading": "VII. Discussion", "body": discussion, "order": 9, "citations": [], "requires_researcher_review": True},
        {"heading": "VIII. Limitations and Threats to Validity", "body": "\n".join(f"- {item}" for item in limitations), "order": 10, "citations": []},
        {"heading": "IX. Conclusion", "body": conclusion, "order": 11, "citations": []},
        {"heading": "Data and Code Availability", "body": "Provide the dataset source, license, immutable version/checksum, analysis code repository and access conditions. ResearchOS has not published these materials externally.", "order": 12, "citations": []},
        {"heading": "Ethics Statement", "body": "Researcher declaration required. State whether ethics approval, consent, animal welfare review or an exemption applies. Do not leave this statement unresolved for submission.", "order": 13, "citations": []},
        {"heading": "Funding and Conflicts of Interest", "body": "Researcher declaration required: disclose funding sources and competing interests, or explicitly state that none apply.", "order": 14, "citations": []},
        {"heading": "References", "body": "References are generated from cited project records. Verify author names, titles, venue, volume, pages, year and DOI against authoritative publisher records.", "order": 15, "citations": [p["id"] for p in papers]},
        {"heading": "Evidence Traceability and Review Status", "body": evidence_body, "order": 16, "citations": [], "claim_ids": claim_ids, "evidence_chunk_ids": sorted(evidence_chunk_ids), "contradiction_flags": contradictions},
    ]
    return sections
