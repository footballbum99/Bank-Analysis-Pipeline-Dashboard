
import pandas as pd
from pathlib import Path
import glob, os, re, shutil
from difflib import get_close_matches
# =========================================================
# HELPER FUNCTIONS
# =========================================================
def load_master():
    if master_path.exists():
        df = pd.read_csv(master_path)
        for c in ("Posting Date", "transaction_date"):
            if c in df.columns:
                df[c] = pd.to_datetime(df[c], errors="coerce")
        return df
    return pd.DataFrame(columns=final_cols)

def file_date(path):
    """Best-effort date from filename; fall back to mtime."""
    stem = Path(path).stem
    for pat in (r"(\d{4}-\d{2}-\d{2})", r"(\d{4}_\d{2}_\d{2})", r"(\d{8})"):
        m = re.search(pat, stem)
        if m:
            d = pd.to_datetime(m.group(1), errors="coerce")
            if pd.notna(d):
                return d
    return pd.Timestamp(os.path.getmtime(path), unit="s")

def clean_amount(series):
    """Remove $, commas, convert to numeric."""
    return (
        series.astype(str)
              .str.replace(",", "", regex=False)
              .str.replace("$", "", regex=False)
              .pipe(pd.to_numeric, errors="coerce")
    )

def clean_dates(series):
    """Convert to datetime safely."""
    return pd.to_datetime(series, errors="coerce")

APOS = r"['\u2018\u2019\u02bc`\u00b4]"  

def clean_merchant(desc):
    """Matching key: insensitive to case, spacing, and apostrophes."""
    if not isinstance(desc, str) or pd.isna(desc):
        return None

    x = re.sub(APOS, '', desc)                        # John's -> Johns (no space left behind)
    x = re.sub(r'(?<=[A-Za-z])\s+([sS])\b', r'\1', x) # repair legacy "John s" -> "Johns"
    x = re.sub(r'[xX]{2,}\d*', ' ', x)  # RarmnashvillerentXX5491 -> Rarmnashvillerent
    x = re.sub(r'\b\d{3,}\b', ' ', x)             # long numeric tokens 
    x = re.sub(r'-\s*\d+', ' ', x)                # trailing "-1234"
    x = re.sub(r'\d+', ' ', x)                    # any remaining digits
    x = re.sub(r'[^A-Za-z ]', ' ', x)             # punctuation / symbols
    x = re.sub(r'\b[A-Za-z]*[xX]{2}\b', ' ', x)   # masked tokens: xx, XX, StoreXX
    x = re.sub(r'\b[Tt][Ss][Tt]\b', ' ', x)  
    return re.sub(r'\s+', ' ', x).strip()

def validate_data(df, subset=None, drop_dupes=True, verbose=True):
   
    report = {}
    needed = ["transaction_date", "Credit Debit Indicator", "Type"]

    missing_cols = [c for c in needed if c not in df.columns]
    if missing_cols:
        raise KeyError(f"Missing required columns: {missing_cols}")

    out = df.copy()
    before = len(out)

    for col in ["Credit Debit Indicator", "Type"]:
        if out[col].dtype == "object" or pd.api.types.is_string_dtype(out[col]):
            out[col] = out[col].replace(r"^\s*$", pd.NA, regex=True)

    for col in needed:
        report[f"missing_{col}"] = int(out[col].isna().sum())

    dupe_mask = out.duplicated(subset=subset, keep="first")
    report["duplicate_rows"] = int(dupe_mask.sum())

    if drop_dupes and report["duplicate_rows"]:
        out = out.loc[~dupe_mask]

    report["rows_before"] = before
    report["rows_after"] = len(out)
    report["rows_removed"] = before - len(out)

    if verbose:
        print("\n=== DATA VALIDATION ===")
        for col in needed:
            print(f"Missing {col}: {report[f'missing_{col}']}")
        print(f"Duplicate rows: {report['duplicate_rows']}")
        print(f"Rows: {before} -> {len(out)}  (removed {report['rows_removed']})")

    return out.reset_index(drop=True), report

# ---------- config ----------
data_folder = Path(
    os.environ.get("BANK_INPUT_DIR", Path.home() / "Downloads")
).expanduser()
project_dir = Path(
    os.environ.get("BANK_DATA_DIR", Path.home() / "bank-analysis-data")
).expanduser()
master_path  = project_dir / "all_trans.csv"
dict_path    = project_dir / "Vendor_Dictionary.csv"
OVERLAP_DAYS = 5
project_dir.mkdir(parents=True, exist_ok=True)

final_cols = [
    "Posting Date", "transaction_date", "$ Amount",
    "Credit Debit Indicator", "Type", "Type Group",
    "Description", "Vendor", "Category", "Allocation",
]

rename_map = {
    "Posting Date":           "Posting Date",
    "Transaction Date":       "transaction_date",
    "Amount":                 "$ Amount",
    "Credit Debit Indicator": "Credit Debit Indicator",
    "type":                   "Type",
    "Type Group":             "Type Group",
    "Description":            "Description",
    "Category":               "Category",
}

allocation_map = {
    "Dividend":             "🏦 Income",
    "Payment Received":     "🏦 Income",
    "Paychecks/Salary":     "🏦 Income",
    "Investment Income":    "🏦 Income",   
    "Loan Proceeds":        "🏦 Income",   

    "Rent":                 "💸 Expenses — Cost of Living",
    "Utilities":            "💸 Expenses — Cost of Living",
    "Phone Services":       "💸 Expenses — Cost of Living",
    "Insurance":            "💸 Expenses — Cost of Living",
    "Groceries":            "💸 Expenses — Cost of Living",
    "Gasoline/Fuel":        "💸 Expenses — Cost of Living",
    "General Merchandise":  "💸 Expenses — Cost of Living",
    "Home Improvement":     "💸 Expenses — Cost of Living",

    "Restaurants/Dining":   "🍽️ Lifestyle & Personal",
    "Telephone Services":   "🍽️ Lifestyle & Personal",
    "Fun":                  "🍽️ Lifestyle & Personal",
    "Clothing/Shoes":       "🍽️ Lifestyle & Personal",
    "Personal Care":        "🍽️ Lifestyle & Personal",
    "Family":               "🍽️ Lifestyle & Personal",
    "Travel":               "🍽️ Lifestyle & Personal",
    "Hobby":                "🍽️ Lifestyle & Personal",
    "Japan":                "🍽️ Lifestyle & Personal",
    "Jeep":                 "🍽️ Lifestyle & Personal",
    "Car":                  "🍽️ Lifestyle & Personal",
    "Health/Med":           "🍽️ Lifestyle & Personal",
    "MISC":                 "🍽️ Lifestyle & Personal",

    "Taxes/Gov":            "💼 Financial / Administrative",
    "Taxes/Gov/StdLoans":   "💼 Financial / Administrative",
    "Interest":             "💼 Financial / Administrative",
    "StdLoans":             "💼 Financial / Administrative",
    "Transfers":            "💼 Financial / Administrative",
    "Securities Trades":    "💼 Financial / Administrative",
    "ATM Fee":              "💼 Financial / Administrative",
    "Other Expenses":       "💼 Financial / Administrative",
}
allocation_map_norm = {k.strip().casefold(): v for k, v in allocation_map.items()}
csv_files = glob.glob(str(data_folder / "transactions*.csv"))

# ---------- 1) master + cutoff ----------
cutoff = pd.Timestamp.min  

if master_path.exists():
    master = load_master()
    initial_count = len(master)
    master["Posting Date"] = pd.to_datetime(master["Posting Date"], errors="coerce")
    max_date = master["Posting Date"].max()
    
    if pd.notna(max_date):
        cutoff = max_date - pd.Timedelta(days=OVERLAP_DAYS)
        print(f"Master max Posting Date: {max_date.date()}  |  cutoff: {cutoff.date()}")
        csv_files = [f for f in csv_files if file_date(f) >= cutoff]
    else:
        print("Master exists, but 'Posting Date' has no valid dates. Reading all files.")
else:
    master = pd.DataFrame(columns=final_cols)  
    initial_count = 0

# ---------- 2) file filter ----------
if not csv_files:
    print("No new transaction files found.")
    raise SystemExit()

print(f"Reading {len(csv_files)} file(s):")
for f in csv_files:
    print("  ", Path(f).name)

# ---------- 3) build new batch ----------
required_headers = {
    "Posting Date",
    "Transaction Date",
    "Amount",
    "Credit Debit Indicator",
    "type",
    "Description",
}
frames = []
for f in csv_files:
    df = pd.read_csv(f)
    missing = sorted(required_headers - set(df.columns))
    if missing:
        raise ValueError(f"{Path(f).name} is missing required columns: {missing}")
    df = df[[c for c in rename_map if c in df.columns]].rename(columns=rename_map)
    frames.append(df)

new_batch = pd.concat(frames, ignore_index=True)

# unify transaction-date column name once
if "Transaction Date" in new_batch.columns:
    if "transaction_date" not in new_batch.columns:
        new_batch = new_batch.rename(columns={"Transaction Date": "transaction_date"})
    else:
        new_batch = new_batch.drop(columns="Transaction Date")

# parse dates (only once)
for c in ("Posting Date", "transaction_date"):
    if c in new_batch.columns:
        new_batch[c] = pd.to_datetime(new_batch[c], errors="coerce")

# cutoff filter — cheap, so do it before fuzzy matching
if "Posting Date" in new_batch.columns:
    new_batch = new_batch[new_batch["Posting Date"] >= cutoff].copy()
else:
    print("Warning: no 'Posting Date' column; skipping cutoff filter")

# ---------- 4) normalize new batch ----------
if "Posting Date" in new_batch.columns:
    new_batch["Posting Date"] = clean_dates(new_batch["Posting Date"])
if "transaction_date" in new_batch.columns:
    new_batch["transaction_date"] = clean_dates(new_batch["transaction_date"])

new_batch["$ Amount"]    = pd.to_numeric(clean_amount(new_batch["$ Amount"]), errors="coerce")
new_batch["Description"] = new_batch["Description"].apply(clean_merchant)

# normalized lookup key derived from cleaned description
new_batch["_vk"] = (
    new_batch["Description"].astype("string").str.strip().str.casefold()
)
new_batch.loc[new_batch["_vk"].eq(""), "_vk"] = pd.NA

# ---------- 4b) vendor + category resolution against the dictionary ----------
if Path(dict_path).exists():
    df_dict = pd.read_csv(dict_path, dtype="string").dropna(subset=["Vendor", "Category"])

    ref = (
        pd.DataFrame({
            "key":      df_dict["Vendor"].str.strip().str.casefold(),
            "Vendor":   df_dict["Vendor"].str.strip(),
            "Category": df_dict["Category"].str.strip(),
        })
        .drop_duplicates(subset="key", keep="first")
        .set_index("key")
    )
    ref_keys = sorted(ref.index.tolist())

    resolved = {}
    for k in new_batch["_vk"].dropna().unique():
        if k in ref.index:
            resolved[k] = ref.loc[k]
            continue
        close = get_close_matches(k, ref_keys, n=1, cutoff=0.75)
        if close:
            resolved[k] = ref.loc[close[0]]

    if resolved:
        lookup = pd.DataFrame.from_dict(resolved, orient="index") 
        matched_vendor = new_batch["_vk"].map(lookup["Vendor"]).astype("string")
        matched_cat    = new_batch["_vk"].map(lookup["Category"]).astype("string")
    else:
        matched_vendor = pd.Series(pd.NA, index=new_batch.index, dtype="string")
        matched_cat    = pd.Series(pd.NA, index=new_batch.index, dtype="string")

    new_batch["Vendor"]   = matched_vendor.fillna(
        new_batch["Description"].astype("string")
    )
    new_batch["Category"] = matched_cat
else:
    print(f"Warning: {dict_path} not found.")
    new_batch["Vendor"]   = new_batch["Description"].astype("string")
    new_batch["Category"] = pd.NA

new_batch = new_batch.drop(columns="_vk")

# ---------- 5) append to master ----------
combined_df = pd.concat(
    [master, new_batch.reindex(columns=final_cols)], ignore_index=True
)

combined_df["Posting Date"]     = clean_dates(combined_df["Posting Date"])
combined_df["transaction_date"] = clean_dates(combined_df["transaction_date"])
combined_df["$ Amount"]         = pd.to_numeric(combined_df["$ Amount"], errors="coerce")

# ---------- 6) fill remaining blank categories from master history ----------
if "Category" not in combined_df.columns:
    combined_df["Category"] = pd.NA

cat = combined_df["Category"].astype("string").str.strip()
cat = cat.mask(cat.eq(""))
cat = cat.mask(cat.str.casefold().isin({"nan", "none", "n/a", "na", "-"}))

vendor_keys = combined_df["Vendor"].astype("string").str.strip().str.casefold()
vendor_keys = vendor_keys.mask(vendor_keys.eq(""))

# learn vendor -> category from rows that already have a category in master
known = combined_df.loc[cat.notna() & vendor_keys.notna(), ["Vendor"]].copy()
known["_vk"] = vendor_keys[cat.notna() & vendor_keys.notna()].values
vendor_to_cat = (
    known.drop_duplicates(subset="_vk", keep="first")
         .set_index("_vk")["Vendor"]
)
# re-map to Category values (categories travel with the vendor they came from)
vendor_to_cat = combined_df.loc[cat.notna() & vendor_keys.notna()] \
                    .assign(_vk=vendor_keys[cat.notna() & vendor_keys.notna()].values) \
                    .drop_duplicates(subset="_vk", keep="first") \
                    .set_index("_vk")["Category"]

cat = cat.fillna(vendor_keys.map(vendor_to_cat))
combined_df["Category"] = cat.astype("string")

combined_df["Category"] = cat

# ---------- 7) allocation ----------
alloc = combined_df["Category"].str.casefold().map(allocation_map_norm)
unknown_cats = combined_df.loc[alloc.isna(), "Category"].dropna().unique()
if len(unknown_cats):
    print(f"Warning: {len(unknown_cats)} category(ies) -> 'Other': {list(unknown_cats)[:20]}")
combined_df["Allocation"] = alloc.fillna("Other")

rejects = combined_df[combined_df.isna().any(axis=1)]
if len(rejects):
    rejects.to_csv(project_dir / "rejects.csv", index=False)
    print(f"Rejected {len(rejects)} rows -> rejects.csv")

df_final, report = validate_data(
    combined_df.reindex(columns=final_cols),
    subset=None,
    drop_dupes=True,
    verbose=True,
)

new_rows_added = len(df_final) - initial_count
print(f"Added {new_rows_added} new unique rows. Total: {len(df_final)}")

# ---------- 10) backup + single write ----------
if master_path.exists():
    shutil.copy2(master_path, master_path.with_name(
        f"all_trans_{pd.Timestamp.now():%Y%m%d_%H%M%S}.bak.csv"))
df_final.to_csv(master_path, index=False)
print(f"Master updated -> {master_path}")
