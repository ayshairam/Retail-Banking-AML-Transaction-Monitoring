"""One command for the full offline data + ML pipeline (all data is SYNTHETIC).

    python -m ml.run_pipeline            # generate -> ETL (Pandas) -> features -> EDA -> train
"""
import subprocess
import sys

STEPS = [
    ["-m", "ml.generate_dataset", "--customers", "1000"],
    ["-m", "app.etl.pipeline", "--input", "../data/raw/synthetic_transactions_raw.csv", "--output", "../data/processed"],
    ["-m", "ml.build_features"],
    ["-m", "ml.eda"],
    ["-m", "ml.train_models"],
]

if __name__ == "__main__":
    for step in STEPS:
        print(f"\n=== python {' '.join(step)}", flush=True)
        subprocess.run([sys.executable, *step], check=True)
