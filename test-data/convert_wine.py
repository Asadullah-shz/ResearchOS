from pathlib import Path
from zipfile import ZipFile

import pandas as pd

column_names = [
    "status",
    "duration",
    "credit_history",
    "purpose",
    "amount",
    "savings",
    "employment_duration",
    "installment_rate",
    "personal_status_sex",
    "other_debtors",
    "present_residence",
    "property",
    "age",
    "other_installment_plans",
    "housing",
    "number_credits",
    "job",
    "people_liable",
    "telephone",
    "foreign_worker",
    "credit_risk",
]

archive_path = Path(__file__).with_name("south+german+credit.zip")
with ZipFile(archive_path) as archive:
    with archive.open("SouthGermanCredit.asc") as data_file:
        df = pd.read_csv(data_file, sep=r"\s+", header=0, names=column_names)

df.to_csv("south_german_credit.csv", index=False)

print("Dataset saved successfully")
print(df.shape)
print(df.head())