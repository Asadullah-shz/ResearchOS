# Reproducibility Instructions — Topic 1

## Environment
- OS: Windows (Python 3.12)
- Key libraries: `numpy`, `pandas`, `scipy`, `scikit-learn`, `xgboost`, `shap`, `matplotlib`, `seaborn`, `statsmodels`, `httpx`, `joblib`
- ResearchOS Stack: Podman Compose (`researchos-postgres`, `researchos-redis`, `researchos-api`, `researchos-worker`, `researchos-web`)

## Exact Reproduction Steps
```powershell
# 1. Fetch & verify academic literature (Crossref + OpenAlex)
python research_projects/01_explainable_ml_tabular/src/fetch_literature.py

# 2. Download genuine UCI Adult dataset & verify SHA-256 + integrity
python research_projects/01_explainable_ml_tabular/src/download_dataset.py

# 3. Execute 5-model x 5-seed ML, SHAP, stability, faithfulness & statistical tests
python research_projects/01_explainable_ml_tabular/src/run_experiments.py

# 4. Generate all 7 publication-quality 300 DPI figures
python research_projects/01_explainable_ml_tabular/src/generate_figures.py

# 5. Rebuild ResearchOS (if updated) and execute end-to-end ingestion, synthesis & IEEE/APA7 exports
python research_projects/01_explainable_ml_tabular/src/publish_via_researchos.py
```

## Directory Structure
- `data/raw/` — Untouched UCI `adult.data`, `adult.test`, `adult.names`
- `data/processed/` — Cleaned official train/test CSVs + ResearchOS numeric tabular CSV
- `data/dataset_provenance.json` — URLs, license (`CC BY 4.0`), byte sizes, SHA-256 checksums, leakage audit
- `literature/` — `verified_references.json`, `literature_matrix.md`, `references.bib`
- `src/` — All reproducible scripts
- `experiments/logs/` — `all_seed_runs.csv`, `experiment_bundle.json`, `shap_seed42_arrays.npz`
- `experiments/models/` — Saved `joblib` preprocessor and seed-42 model checkpoints
- `tables/` — Aggregated comparison, stability, SHAP, cross-family agreement & statistical test CSVs
- `figures/` — 7 publication-grade 300 DPI PNG figures
- `manuscript/` — Final IEEE Conference PDF, APA 7 PDF, DOCX, LaTeX (`.tex`), BibTeX, G7 submission ZIP
- `qa/` — PDF extraction verification, visual inspection notes, and complete E2E execution report
