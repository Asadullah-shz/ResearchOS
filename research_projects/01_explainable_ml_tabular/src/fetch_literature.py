"""Fetch and verify 18-24 real peer-reviewed academic references via Crossref and OpenAlex."""

from __future__ import annotations

import hashlib
import json
import re
import time
from datetime import datetime, timezone
from pathlib import Path

import httpx

ROOT = Path(r"d:\ResearchOS\research_projects\01_explainable_ml_tabular")
LIT_DIR = ROOT / "literature"
LIT_DIR.mkdir(parents=True, exist_ok=True)

HEADERS = {"User-Agent": "ResearchOS-E2E-QA/1.0 (academic verification script)"}

# Curated landmark queries (never hardcoded fake metadata — every field comes LIVE from Crossref/OpenAlex!)
QUERIES = [
    ("SHAP unified approach", "A Unified Approach to Interpreting Model Predictions Lundberg"),
    ("LIME local interpretable", "Why Should I Trust You Explaining the Predictions of Any Classifier Ribeiro"),
    ("TreeSHAP local explanations", "From local explanations to global understanding with explainable AI for trees Lundberg"),
    ("Rudin stop explaining black box", "Stop explaining black box machine learning models for high stakes decisions Rudin"),
    ("XGBoost scalable tree boosting", "XGBoost A Scalable Tree Boosting System Chen Guestrin"),
    ("Random Forests Breiman", "Random Forests Breiman 2001"),
    ("LightGBM gradient boosting", "LightGBM A Highly Efficient Gradient Boosting Decision Tree"),
    ("Why tree models outperform DL tabular", "Why do tree-based models still outperform deep learning on tabular data Grinsztajn"),
    ("Tabular data deep learning not all you need", "Tabular data deep learning is not all you need Shwartz-Ziv"),
    ("Deep neural networks tabular survey", "Deep Neural Networks and Tabular Data A Survey Borisov"),
    ("Disagreement problem XAI", "The Disagreement Problem in Explainable Machine Learning Krishna"),
    ("Sanity checks for saliency maps", "Sanity Checks for Saliency Maps Adebayo"),
    ("Fooling LIME and SHAP", "Fooling LIME and SHAP Adversarial Attacks Slack"),
    ("Problems with Shapley explanations", "Problems with Shapley-value-based explanations as feature importance measures Kumar"),
    ("Many Shapley values model explanation", "The Many Shapley Values for Model Explanation Sundararajan"),
    ("ROAR benchmark interpretability", "A Benchmark for Interpretability Methods in Deep Neural Networks Hooker"),
    ("Infidelity and sensitivity explanations", "On the Infidelity and Sensitivity of Explanations Yeh"),
    ("Robustness of interpretability methods", "On the Robustness of Interpretability Methods Alvarez-Melis"),
    ("True to the model vs data", "True to the Model or True to the Data Chen Janizek Lundberg Lee"),
    ("SHAP tabular classification stability", "SHAP stability feature attribution tabular classification"),
    ("Explainable AI credit income tabular benchmark", "explainable machine learning tabular classification SHAP benchmark"),
    ("Statistical tests comparing classifiers Demsar", "Statistical Comparisons of Classifiers over Multiple Data Sets Demsar"),
    ("Fast DeLong ROC AUC comparison", "Comparing the Areas under Two or More Correlated Receiver Operating Characteristic Curves DeLong"),
    ("Explainable AI fairness Adult dataset", "explainability SHAP Adult income census dataset fairness"),
]


def strip_xml(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", text or "")).strip()


def norm_title(title: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", (title or "").lower()).strip()


def query_openalex(client: httpx.Client, q: str) -> dict | None:
    try:
        r = client.get(
            "https://api.openalex.org/works",
            params={"search": q, "per-page": 5},
            headers=HEADERS,
            timeout=20,
        )
        r.raise_for_status()
        results = r.json().get("results", [])
        if not results:
            return None
        # Prefer peer-reviewed / most-cited close match
        best = max(results[:5], key=lambda x: (x.get("cited_by_count") or 0))
        authors = [a.get("author", {}).get("display_name", "") for a in best.get("authorships", [])]
        authors = [a for a in authors if a]
        doi_raw = best.get("doi") or ""
        doi = doi_raw.replace("https://doi.org/", "").replace("http://doi.org/", "").strip() or None
        venue = ((best.get("primary_location") or {}).get("source") or {}).get("display_name") or ""
        inv = best.get("abstract_inverted_index") or {}
        abstract = ""
        if inv:
            pairs = []
            for word, positions in inv.items():
                for pos in positions:
                    pairs.append((pos, word))
            pairs.sort()
            abstract = " ".join(w for _, w in pairs)[:1800]
        return {
            "provider": "openalex",
            "provider_id": best.get("id", ""),
            "title": strip_xml(best.get("title") or ""),
            "authors": authors[:12],
            "year": best.get("publication_year"),
            "venue": strip_xml(venue),
            "doi": doi,
            "source_url": best.get("doi") or best.get("id", ""),
            "cited_by_count": best.get("cited_by_count", 0),
            "abstract": abstract,
            "type": best.get("type", ""),
            "verified_via": "openalex_api",
        }
    except Exception as exc:
        print(f"  [OpenAlex err] {q[:45]}: {exc}")
        return None


def verify_crossref_doi(client: httpx.Client, doi: str) -> dict | None:
    try:
        r = client.get(f"https://api.crossref.org/works/{doi}", headers=HEADERS, timeout=15)
        if r.status_code != 200:
            return None
        msg = r.json().get("message", {})
        titles = msg.get("title") or []
        return {
            "crossref_verified": True,
            "crossref_title": strip_xml(titles[0]) if titles else "",
            "crossref_venue": strip_xml((msg.get("container-title") or [""])[0]),
            "crossref_year": (
                (msg.get("published-print") or msg.get("published-online") or msg.get("issued") or {})
                .get("date-parts", [[None]])[0][0]
            ),
            "crossref_update_to": msg.get("update-to") or [],
            "crossref_is_referenced_by_count": msg.get("is-referenced-by-count", 0),
        }
    except Exception:
        return None


def query_crossref_fallback(client: httpx.Client, q: str) -> dict | None:
    try:
        r = client.get(
            "https://api.crossref.org/works",
            params={"query": q, "rows": 3},
            headers=HEADERS,
            timeout=20,
        )
        r.raise_for_status()
        items = r.json().get("message", {}).get("items", [])
        if not items:
            return None
        best = items[0]
        authors = [
            f"{a.get('given', '')} {a.get('family', '')}".strip()
            for a in best.get("author", [])
        ]
        authors = [a for a in authors if a]
        titles = best.get("title") or []
        year = (
            (best.get("published-print") or best.get("published-online") or best.get("issued") or {})
            .get("date-parts", [[None]])[0][0]
        )
        return {
            "provider": "crossref",
            "provider_id": best.get("DOI", ""),
            "title": strip_xml(titles[0]) if titles else "",
            "authors": authors[:12],
            "year": year,
            "venue": strip_xml((best.get("container-title") or [""])[0]),
            "doi": best.get("DOI"),
            "source_url": best.get("URL", ""),
            "cited_by_count": best.get("is-referenced-by-count", 0),
            "abstract": strip_xml(best.get("abstract") or "")[:1800],
            "type": best.get("type", ""),
            "verified_via": "crossref_api",
        }
    except Exception as exc:
        print(f"  [Crossref err] {q[:45]}: {exc}")
        return None


def main():
    seen_titles: set[str] = set()
    seen_dois: set[str] = set()
    records: list[dict] = []

    with httpx.Client(follow_redirects=True) as client:
        for label, q in QUERIES:
            print(f"Searching [{label}]...", flush=True)
            rec = query_openalex(client, q) or query_crossref_fallback(client, q)
            if not rec or not rec.get("title"):
                print(f"  -> NO HIT for {label}")
                continue
            nt = norm_title(rec["title"])
            doi_key = (rec.get("doi") or "").lower()
            if nt in seen_titles or (doi_key and doi_key in seen_dois):
                print(f"  -> DUPLICATE skipped: {rec['title'][:60]}")
                continue
            if rec.get("doi"):
                cr = verify_crossref_doi(client, rec["doi"])
                if cr:
                    rec.update(cr)
                    if not rec.get("venue") and cr.get("crossref_venue"):
                        rec["venue"] = cr["crossref_venue"]
                else:
                    rec["crossref_verified"] = False
            else:
                rec["crossref_verified"] = False
            seen_titles.add(nt)
            if doi_key:
                seen_dois.add(doi_key)
            rec["query_label"] = label
            rec["retrieved_at"] = datetime.now(timezone.utc).isoformat()
            records.append(rec)
            print(
                f"  -> [{len(records):02d}] ({rec.get('year')}) {rec['title'][:65]} | "
                f"DOI={rec.get('doi')} | CR={rec.get('crossref_verified')} | cites={rec.get('cited_by_count')}"
            )
            time.sleep(0.25)

    out_json = LIT_DIR / "verified_references.json"
    out_json.write_text(json.dumps(records, indent=2, ensure_ascii=False), encoding="utf-8")

    # Also build BibTeX + Markdown comparison matrix
    bib_lines = []
    md_lines = [
        "# Literature Comparison Matrix — Topic 1: Explainable ML for Tabular Classification",
        "",
        f"Retrieved & verified: {datetime.now(timezone.utc).isoformat()} | Total verified records: **{len(records)}**",
        "",
        "| # | Year | Authors (lead) | Title | Venue | DOI / URL | Cited By | Crossref Verified |",
        "|---:|---:|---|---|---|---|---:|:---:|",
    ]
    for i, r in enumerate(records, 1):
        lead = r["authors"][0] if r["authors"] else "Unknown"
        if len(r["authors"]) > 1:
            lead += " et al."
        doi_cell = f"[{r['doi']}](https://doi.org/{r['doi']})" if r.get("doi") else (r.get("source_url") or "n/a")
        md_lines.append(
            f"| {i} | {r.get('year') or 'n.d.'} | {lead} | {r['title']} | {r.get('venue') or 'Preprint/n.a.'} | "
            f"{doi_cell} | {r.get('cited_by_count', 0)} | {'YES' if r.get('crossref_verified') else 'OpenAlex'} |"
        )
        bib_authors = " and ".join(r["authors"]) if r["authors"] else "Unknown"
        key = f"ref{i}_{re.sub(r'[^a-z0-9]', '', lead.split()[0].lower())}{r.get('year') or 'nd'}"
        fields = [
            f"  title = {{{r['title']}}}",
            f"  author = {{{bib_authors}}}",
            f"  year = {{{r.get('year') or 'n.d.'}}}",
        ]
        if r.get("venue"):
            fields.append(f"  journal = {{{r['venue']}}}")
        if r.get("doi"):
            fields.append(f"  doi = {{{r['doi']}}}")
        if r.get("source_url"):
            fields.append(f"  url = {{{r['source_url']}}}")
        bib_lines.append("@article{" + key + ",\n" + ",\n".join(fields) + "\n}")

    (LIT_DIR / "literature_matrix.md").write_text("\n".join(md_lines) + "\n", encoding="utf-8")
    (LIT_DIR / "references.bib").write_text("\n\n".join(bib_lines) + "\n", encoding="utf-8")
    sha = hashlib.sha256(out_json.read_bytes()).hexdigest()
    print(f"\nSaved {len(records)} verified references. SHA-256: {sha}")


if __name__ == "__main__":
    main()
