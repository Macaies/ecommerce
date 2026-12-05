"""EXTRACT: download the Olist dataset from Kaggle into data/raw/.

Requires a Kaggle API token (https://www.kaggle.com/settings -> API -> Create New Token),
saved as ~/.kaggle/kaggle.json or ~/.kaggle/access_token.

Skips the download when all expected files are already present (idempotent);
pass force=True (CLI: --force-download) to re-download.
"""
from etl.config import KAGGLE_DATASET, RAW_DIR, RAW_FILES
from etl.runlog import log_step


def run(run_id: str, force: bool = False) -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    missing = [f for f in RAW_FILES if not (RAW_DIR / f).exists()]

    with log_step(run_id, "extract", KAGGLE_DATASET) as step:
        if missing or force:
            import kaggle  # imported lazily: authenticating needs the token, not needed when cached

            kaggle.api.authenticate()
            kaggle.api.dataset_download_files(KAGGLE_DATASET, path=str(RAW_DIR), unzip=True, quiet=True)
            step.message = "downloaded from Kaggle"
        else:
            step.message = "cached: all files already in data/raw"

        still_missing = [f for f in RAW_FILES if not (RAW_DIR / f).exists()]
        if still_missing:
            raise FileNotFoundError(f"expected files not found after download: {still_missing}")
        step.rows_out = len(RAW_FILES)  # here: number of files
