"""Download the Olist Brazilian E-Commerce dataset from Kaggle into data/raw/.

Requires a Kaggle API token (https://www.kaggle.com/settings -> API -> Create New Token),
saved as ~/.kaggle/kaggle.json or ~/.kaggle/access_token.

Run from the project root:
    .venv\\Scripts\\python python\\00_download_data.py
"""
from pathlib import Path

import kaggle

DATASET_ID = "olistbr/brazilian-ecommerce"
RAW_DIR = Path(__file__).resolve().parents[1] / "data" / "raw"
EXPECTED_FILES = 9


def main() -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    existing = sorted(RAW_DIR.glob("*.csv"))
    if len(existing) >= EXPECTED_FILES:
        print(f"Already downloaded: {len(existing)} CSV files in {RAW_DIR}")
        return

    kaggle.api.authenticate()
    kaggle.api.dataset_download_files(DATASET_ID, path=str(RAW_DIR), unzip=True, quiet=False)

    files = sorted(RAW_DIR.glob("*.csv"))
    print(f"\nDownloaded {len(files)} files to {RAW_DIR}:")
    for f in files:
        print(f"  {f.name:<45} {f.stat().st_size / 1e6:6.1f} MB")


if __name__ == "__main__":
    main()
