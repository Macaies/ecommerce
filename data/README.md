# Data

Data files are **not committed** to this repository (size + licence). Rebuild them locally:

| Folder | Contents | How to create |
|---|---|---|
| `raw/` | 9 original Olist CSVs (~140 MB) | `python python/00_download_data.py` |
| `processed/` | 9 cleaned tables + `cleaning_log.csv` | Run `notebooks/01_data_cleaning.ipynb` |

**Source:** [Olist Brazilian E-Commerce Public Dataset](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) (CC BY-NC-SA 4.0)

Column definitions: [`docs/data_dictionary.md`](../docs/data_dictionary.md)
