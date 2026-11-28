"""NARS template (JMC 2023-1 Annex B) loading, minimum-field check and summaries.

The portal never becomes the asset registry: NARS stays the BTr's authoritative
dataset. This module only reads an agency's accomplished template (CSV or Excel)
and checks it against the minimum fields the BTr uses in its review
(Annex D item 5.2.6.3).
"""
import io
import re

import pandas as pd

# Canonical column -> (Annex B code, label, accepted header aliases)
COLUMNS = {
    "org_code": ("A.1", "Organization code / UACS", ["organization code", "uacs", "org code"]),
    "asset_account_code": ("A.2", "Asset account code", ["asset account code", "account code"]),
    "asset_type": ("A.3", "Asset type", ["asset type", "type"]),
    "asset_name": ("A.4", "Asset name", ["asset name", "name"]),
    "asset_description": ("A.5", "Asset description", ["asset description", "description"]),
    "region": ("B.1", "Region", ["region"]),
    "province": ("B.2", "Province", ["province"]),
    "city": ("B.3", "City / municipality", ["city", "municipality", "city/municipality"]),
    "latitude": ("B.8", "Latitude", ["latitude", "lat"]),
    "longitude": ("B.9", "Longitude", ["longitude", "lon", "long"]),
    "owner": ("C.1", "Owner of the asset", ["owner", "owner of the asset", "ownership"]),
    "mode_of_acquisition": ("C.3", "Mode of acquisition / conveyance", ["mode of acquisition", "mode of acquisition / conveyance"]),
    "acquisition_date": ("C.4", "Date of acquisition", ["date of acquisition", "acquisition date"]),
    "acquisition_cost": ("D.1.2", "Acquisition cost", ["acquisition cost", "cost"]),
    "accumulated_depreciation": ("D.1.3", "Accumulated depreciation", ["accumulated depreciation"]),
    "net_book_value": ("D.1.4", "Net book value", ["net book value", "nbv"]),
    "useful_life_years": ("D.1.5", "Estimated useful life (years)", ["life", "useful life", "estimated useful life"]),
    "years_used": ("D.1.6", "Number of years used", ["number of years used", "years used"]),
    "replacement_value": ("D.2", "Replacement / sound value", ["replacement value", "sound value", "replacement/sound value"]),
    "market_value": ("D.3", "Market value", ["market value"]),
    "appraised_value": ("D.5", "Appraised value", ["appraised value"]),
    "assessed_value": ("D.6", "Assessed value", ["assessed value"]),
    "insured": ("E.1", "Is the property insured? (Yes/No)", ["insured", "is the property insured", "is the property insured?"]),
    "insurer": ("E.7", "Insurer", ["insurer", "insurer name"]),
    "sum_insured": ("E.3", "Total coverage", ["total coverage", "sum insured"]),
    "asset_condition": ("F.1", "Asset condition (Good/Fair/Poor)", ["asset condition", "condition"]),
    "structural_condition": ("F.2", "Structural condition", ["structural condition"]),
    "annual_users": ("F.3", "Average number of occupants / users", ["users", "occupants", "number of users"]),
    "mitigation_measures": ("F.5", "Mitigation measures", ["mitigation measures"]),
    "remarks": ("G", "Remarks", ["remarks"]),
}
VALUE_COLS = ["acquisition_cost", "net_book_value", "replacement_value", "market_value", "appraised_value", "assessed_value"]

# Annex D item 5.2.6.3 minimum information.
MINIMUM = [
    ("5.2.6.3.1", "General information: asset name, type and description", ["asset_name", "asset_type", "asset_description"], "all"),
    ("5.2.6.3.2", "Location: at least the region", ["region"], "all"),
    ("5.2.6.3.3", "Legal and ownership: owner identified", ["owner"], "all"),
    ("5.2.6.3.4", "Financial: at least one form of valuation", VALUE_COLS, "any"),
    ("5.2.6.3.5", "Insurance: whether insured or not", ["insured"], "all"),
    ("5.2.6.3.6", "Technical: asset condition and structural condition", ["asset_condition", "structural_condition"], "all"),
]


def _norm(s):
    s = str(s).strip().lower()
    s = re.sub(r"\(([a-g](\.\d+)*\.?)\)", "", s)       # drop "(A.4.)" codes
    return re.sub(r"\s+", " ", s).strip(" .:")


def _code_of(header):
    m = re.search(r"\(?\b([A-G](?:\.\d+)+)\.?\)?", str(header))
    return m.group(1) if m else None


def standardize(df):
    """Rename columns to canonical names using aliases or Annex B codes."""
    by_alias = {}
    by_code = {}
    for key, (code, label, aliases) in COLUMNS.items():
        by_code[code] = key
        for a in aliases + [key, label.lower()]:
            by_alias[_norm(a)] = key
    rename = {}
    for col in df.columns:
        key = by_alias.get(_norm(col)) or by_code.get(_code_of(col) or "")
        if key and key not in rename.values():
            rename[col] = key
    out = df.rename(columns=rename)
    for c in VALUE_COLS + ["sum_insured", "useful_life_years", "years_used", "annual_users", "accumulated_depreciation"]:
        if c in out:
            out[c] = pd.to_numeric(out[c].astype(str).str.replace(r"[^\d.\-]", "", regex=True), errors="coerce")
    return out


def read(file_or_path, name=""):
    name = name or getattr(file_or_path, "name", str(file_or_path))
    if str(name).lower().endswith((".xlsx", ".xls")):
        df = pd.read_excel(file_or_path)
    else:
        data = file_or_path.read() if hasattr(file_or_path, "read") else open(file_or_path, "rb").read()
        df = pd.read_csv(io.BytesIO(data) if isinstance(data, bytes) else io.StringIO(data))
    return standardize(df.dropna(how="all"))


def _present(series):
    return series.notna() & (series.astype(str).str.strip() != "") & (series.astype(str).str.lower() != "nan")


def check_minimum(df):
    """Return (summary rows, per-asset gaps dataframe)."""
    rows = []
    gaps = pd.DataFrame(index=df.index)
    for ref, label, cols, rule in MINIMUM:
        have = [c for c in cols if c in df]
        if not have:
            ok = pd.Series(False, index=df.index)
        else:
            mask = pd.concat([_present(df[c]) for c in have], axis=1)
            ok = mask.any(axis=1) if rule == "any" else mask.all(axis=1) & (len(have) == len(cols))
        gaps[ref] = ~ok
        missing_cols = [COLUMNS[c][1] for c in cols if c not in df]
        rows.append({"Annex D item": ref, "Requirement": label,
                     "Assets complete": int(ok.sum()), "Assets": len(df),
                     "Complete (%)": float(round(100 * ok.mean(), 1)) if len(df) else 0.0,
                     "Missing columns": ", ".join(missing_cols) if (rule == "all" and missing_cols) or (rule == "any" and not have) else ""})
    name_col = df["asset_name"] if "asset_name" in df else pd.Series([f"Row {i+2}" for i in range(len(df))], index=df.index)
    lab = {ref: label.split(":")[0] for ref, label, _, _ in MINIMUM}
    gap_list = []
    for idx in df.index:
        miss = [lab[r] for r in gaps.columns if gaps.at[idx, r]]
        if miss:
            gap_list.append({"Asset": name_col[idx], "Missing": "; ".join(miss)})
    return rows, pd.DataFrame(gap_list)


def completeness_pct(df):
    rows, _ = check_minimum(df)
    return float(round(sum(r["Complete (%)"] for r in rows) / len(rows), 1)) if rows else 0.0


def best_value(df):
    """One valuation per asset: replacement > appraised > market > NBV > acquisition cost > assessed."""
    order = ["replacement_value", "appraised_value", "market_value", "net_book_value", "acquisition_cost", "assessed_value"]
    val = pd.Series(float("nan"), index=df.index)
    for c in order:
        if c in df:
            val = val.fillna(df[c])
    return val


def facts(df, agency=""):
    """Numbers derived from the inventory with no AI. Every figure the drafting
    modules may quote comes from here, so it can be checked."""
    v = best_value(df)
    f = {"agency": agency, "asset_count": int(len(df)), "total_value_php": float(v.sum(skipna=True)),
         "valued_assets": int(v.notna().sum()), "minimum_fields_complete_pct": completeness_pct(df),
         "assets_with_minimum_field_gaps": int(len(check_minimum(df)[1]))}
    if "mitigation_measures" in df:
        f["assets_with_mitigation_measures"] = int(_present(df["mitigation_measures"]).sum())
    if "asset_type" in df:
        f["by_type"] = {k: int(x) for k, x in df.groupby("asset_type").size().sort_values(ascending=False).items()}
        f["value_by_type_php"] = {k: float(x) for k, x in v.groupby(df["asset_type"]).sum().round(2).items()}
    if "region" in df:
        f["by_region"] = {k: int(x) for k, x in df.groupby("region").size().sort_values(ascending=False).items()}
    if "asset_condition" in df:
        cond = df["asset_condition"].astype(str).str.strip().str.title().replace({"Nan": "Not reported"})
        f["by_condition"] = {k: int(x) for k, x in cond.value_counts().items()}
        f["poor_condition_pct"] = float(round(100 * (cond == "Poor").mean(), 1))
    if "insured" in df:
        ins = df["insured"].astype(str).str.strip().str.lower().str.startswith("y")
        f["insured_count"] = int(ins.sum())
        f["insured_pct"] = float(round(100 * ins.mean(), 1))
        f["uninsured_value_php"] = float(v[~ins].sum(skipna=True))
    if "useful_life_years" in df and "years_used" in df:
        rem = (df["useful_life_years"] - df["years_used"])
        f["assets_past_useful_life"] = int((rem <= 0).sum())
        f["assets_within_3_years_of_end_of_life"] = int(((rem > 0) & (rem <= 3)).sum())
        f["average_age_years"] = round(float(df["years_used"].mean()), 1)
    return f


def table_by(df, col):
    if col not in df:
        return pd.DataFrame()
    v = best_value(df)
    t = pd.DataFrame({"Assets": df.groupby(col).size(), "Value (PHP)": v.groupby(df[col]).sum()})
    return t.sort_values("Assets", ascending=False).reset_index().rename(columns={col: COLUMNS[col][1]})


def template_csv():
    """Blank template with the canonical headers (Annex B codes in brackets)."""
    headers = [f"{label} ({code})" for key, (code, label, _) in COLUMNS.items()]
    return ",".join(f'"{h}"' for h in headers) + "\n"
