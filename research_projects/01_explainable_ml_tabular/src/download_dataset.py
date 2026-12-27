"""Download and verify the genuine UCI Adult Income dataset (CC BY 4.0)."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import httpx
import pandas as pd

ROOT = Path(r"d:\ResearchOS\research_projects\01_explainable_ml_tabular")
RAW = ROOT / "data" / "raw"
PROC = ROOT / "data" / "processed"
RAW.mkdir(parents=True, exist_ok=True)
PROC.mkdir(parents=True, exist_ok=True)

URLS = {
    "adult.data": "https://archive.ics.uci.edu/ml/machine-learning-databases/adult/adult.data",
    "adult.test": "https://archive.ics.uci.edu/ml/machine-learning-databases/adult/adult.test",
    "adult.names": "https://archive.ics.uci.edu/ml/machine-learning-databases/adult/adult.names",
}

COLUMNS = [
    "age", "workclass", "fnlwgt", "education", "education-num",
    "marital-status", "occupation", "relationship", "race", "sex",
    "capital-gain", "capital-loss", "hours-per-week", "native-country", "income",
]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    provenance: dict = {
        "dataset_name": "UCI Adult (Census Income)",
        "source_page": "https://archive.ics.uci.edu/dataset/2/adult",
        "doi": "10.24432/C5XW20",
        "license": "CC BY 4.0",
        "authors": "Barry Becker and Ronny Kohavi (1996)",
        "downloaded_at": datetime.now(timezone.utc).isoformat(),
        "files": {},
    }

    with httpx.Client(follow_redirects=True, timeout=60) as client:
        for name, url in URLS.items():
            dest = RAW / name
            print(f"Downloading {name} from {url}...", flush=True)
            r = client.get(url)
            r.raise_for_status()
            dest.write_bytes(r.content)
            digest = sha256_file(dest)
            provenance["files"][name] = {"url": url, "bytes": len(r.content), "sha256": digest}
            print(f"  -> {len(r.content):,} bytes | SHA-256={digest[:16]}...")

    # Clean official train + test CSVs with exact provenance
    train_df = pd.read_csv(RAW / "adult.data", names=COLUMNS, skipinitialspace=True, na_values="?")
    test_df = pd.read_csv(RAW / "adult.test", names=COLUMNS, skipinitialspace=True, na_values="?", skiprows=1)
    train_df["income"] = train_df["income"].astype(str).str.strip().str.rstrip(".")
    test_df["income"] = test_df["income"].astype(str).str.strip().str.rstrip(".")
    train_df["target"] = (train_df["income"] == ">50K").astype(int)
    test_df["target"] = (test_df["income"] == ">50K").astype(int)
    train_df["official_split"] = "train"
    test_df["official_split"] = "test"

    # Drop exact 'income' duplicate target string in model-ready CSV; keep target 0/1
    combined = pd.concat([train_df, test_df], ignore_index=True)

    # Record data integrity summary BEFORE dropping/imputing anything
    missing_train = train_df[COLUMNS].isna().sum().to_dict()
    missing_test = test_df[COLUMNS].isna().sum().to_dict()
    dup_train = int(train_df[COLUMNS].duplicated().sum())
    dup_test = int(test_df[COLUMNS].duplicated().sum())
    # Exact feature overlap between official train and test (leakage audit!)
    feat_cols = [c for c in COLUMNS if c not in ("income", "fnlwgt")]
    train_keys = set(train_df[feat_cols].fillna("__NA__").astype(str).agg("|".join, axis=1))
    test_keys = test_df[feat_cols].fillna("__NA__").astype(str).agg("|".join, axis=1)
    overlap_count = int(test_keys.isin(train_keys).sum())

    # Save cleaned CSVs for ResearchOS ingestion + experiment pipeline
    clean_cols = [c for c in COLUMNS if c != "income"] + ["target"]
    train_out = PROC / "adult_train_clean.csv"
    test_out = PROC / "adult_test_clean.csv"
    combined_out = PROC / "adult_full_clean.csv"
    # ResearchOS-friendly CSV (numeric + string, bounded sample or full — 48,842 rows fits ResearchOS 100k limit!)
    train_df[clean_cols].to_csv(train_out, index=False)
    test_df[clean_cols].to_csv(test_out, index=False)
    combined[clean_cols + ["official_split"]].to_csv(combined_out, index=False)

    # Also save numeric-only ResearchOS CSV (for ResearchOS built-in RandomForest baseline compatibility)
    ros_df = combined.copy()
    for col in ["age", "fnlwgt", "education-num", "capital-gain", "capital-loss", "hours-per-week"]:
        ros_df[col] = pd.to_numeric(ros_df[col], errors="coerce").fillna(0)
    ros_df["is_male"] = (ros_df["sex"] == "Male").astype(int)
    ros_df["is_married"] = ros_df["marital-status"].astype(str).str.startswith("Married").astype(int)
    ros_cols = [
        "age", "education-num", "capital-gain", "capital-loss", "hours-per-week",
        "is_male", "is_married", "target",
    ]
    ros_out = PROC / "adult_researchos_tabular.csv"
    ros_df[ros_cols].to_csv(ros_out, index=False)

    provenance["integrity"] = {
        "train_rows": int(len(train_df)),
        "test_rows": int(len(test_df)),
        "total_rows": int(len(combined)),
        "feature_columns": 14,
        "train_positive_rate": round(float(train_df["target"].mean()), 6),
        "test_positive_rate": round(float(test_df["target"].mean()), 6),
        "train_missing_values": {k: int(v) for k, v in missing_train.items() if v > 0},
        "test_missing_values": {k: int(v) for k, v in missing_test.items() if v > 0},
        "train_exact_duplicates": dup_train,
        "test_exact_duplicates": dup_test,
        "train_test_feature_overlap_rows_excl_fnlwgt": overlap_count,
        "fnlwgt_note": "fnlwgt is the Census sampling weight (not a true predictive feature of an individual); excluded from modeling to avoid survey-weight leakage.",
    }
    provenance["processed_files"] = {
        p.name: {"bytes": p.stat().st_size, "sha256": sha256_file(p)}
        for p in (train_out, test_out, combined_out, ros_out)
    }

    (ROOT / "data" / "dataset_provenance.json").write_text(json.dumps(provenance, indent=2), encoding="utf-8")
    print("\nDataset integrity summary:")
    print(json.dumps(provenance["integrity"], indent=2))


if __name__ == "__main__":
    main()
