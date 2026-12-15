# Bank Analysis Pipeline Dashboard

An end-to-end personal finance dashboard that cleans bank transaction CSVs,
maps merchants to categories, and presents spending and income summaries.

## Requirements

- Python 3.10 or later
- Bank statement CSV exports with the headers described below

## Installation

```bash
git clone https://github.com/footballbum99/Bank-Analysis-Pipeline-Dashboard-.git
cd Bank-Analysis-Pipeline-Dashboard-
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
python -m pip install -r requirements.txt
```

## Configure private data and login

By default, the ETL reads `transactions*.csv` from `~/Downloads` and writes
the cleaned `all_trans.csv` file to `~/bank-analysis-data`. You can override
these locations with `BANK_INPUT_DIR` and `BANK_DATA_DIR` environment
variables. Both scripts use the same `BANK_DATA_DIR`.

Copy `Vendor_Dictionary.example.csv` to
`~/bank-analysis-data/Vendor_Dictionary.csv` and add your vendor/category
mappings. Unmatched merchants retain their cleaned description as the vendor
and receive the `Other` allocation.

Configure a login before running the dashboard:

```bash
mkdir -p .streamlit
cp .streamlit/secrets.toml.example .streamlit/secrets.toml
```

Edit `.streamlit/secrets.toml` and replace both example values with your own.
The local secrets file is ignored by Git; do not commit credentials or bank
statements. To use environment-specific secret management, populate the
equivalent `auth` section through Streamlit's secrets configuration.

## Run

Put bank exports named `transactions*.csv` in the input directory, then run:

```bash
python etl_pipeline.py
streamlit run dashboard.py
```

The dashboard also has a sidebar button to run the ETL and reload the data.
It is intended for trusted, local use; use HTTPS and a properly secured host
if you expose it to a network.

## Input CSV columns

The ETL requires these source headers in every statement CSV:

| Bank export header | Cleaned column |
| --- | --- |
| `Posting Date` | `Posting Date` |
| `Transaction Date` | `transaction_date` |
| `Amount` | `$ Amount` |
| `Credit Debit Indicator` | `Credit Debit Indicator` |
| `type` | `Type` |
| `Description` | `Description` |

`Type Group` and `Category` are optional source columns. The
`Vendor_Dictionary.csv` file must contain `Vendor` and `Category` columns.

## Tests

```bash
python -m unittest discover -s tests -v
```

The repository includes an MIT license; see [LICENSE](LICENSE).
