import pandas as pd
import numpy as np

REQUIRED = ["part_number","component","annual_requirement","unit_price_inr",
            "supplier_location","lead_time_days","cv_percent"]
NUMERIC = ["annual_requirement","unit_price_inr","lead_time_days","cv_percent"]

def validate_data(df):
    errors, warnings = [], []
    missing_cols = [c for c in REQUIRED if c not in df.columns]
    if missing_cols:
        return [f"Missing required columns: {', '.join(missing_cols)}"], warnings
    if df["part_number"].isna().any():
        errors.append("Part number contains blank values.")
    if df["part_number"].duplicated().any():
        errors.append("Duplicate part numbers: " + ", ".join(df.loc[df["part_number"].duplicated(), "part_number"].astype(str)))
    for c in NUMERIC:
        vals = pd.to_numeric(df[c], errors="coerce")
        if vals.isna().any():
            errors.append(f"{c}: blank or non-numeric values found.")
        elif (vals < 0).any():
            errors.append(f"{c}: negative values are not allowed.")
    if "supplier_location" in df and df["supplier_location"].isna().any():
        errors.append("Supplier location contains blank values.")
    if "cv_percent" in df:
        if (pd.to_numeric(df["cv_percent"], errors="coerce") > 100).any():
            warnings.append("CV above 100% detected; verify the source.")
    if "lead_time_days" in df:
        if (pd.to_numeric(df["lead_time_days"], errors="coerce") > 365).any():
            warnings.append("Lead time above 365 days detected; verify the source.")
    if len(df) != 40:
        warnings.append(f"Dataset contains {len(df)} records; the case mentions 40 components. Check for missing parts (P20 is absent from the supplied case screenshots).")
    if "cv_assumption" in df and df["cv_assumption"].fillna(False).astype(bool).any():
        warnings.append("One or more CV values are marked as assumptions; verify before operational use.")
    return errors, warnings

def classify(df, abc_a=70, abc_b=90, easy_days=30, scarce_days=90, x_cv=10, y_cv=25):
    d = df.copy()
    for c in NUMERIC:
        d[c] = pd.to_numeric(d[c], errors="coerce")
    d["annual_consumption_value"] = d["annual_requirement"] * d["unit_price_inr"]
    total = d["annual_consumption_value"].sum()
    d = d.sort_values(["annual_consumption_value","part_number"], ascending=[False, True]).reset_index(drop=True)
    d["share_percent"] = d["annual_consumption_value"] / total * 100 if total else 0
    d["cumulative_percent"] = d["share_percent"].cumsum()
    # Assign class using cumulative share after adding the item, matching the case's stated cut-off convention.
    d["ABC"] = np.where(d["cumulative_percent"] <= abc_a, "A",
                 np.where(d["cumulative_percent"] <= abc_b, "B", "C"))
    d["SDE"] = np.where(d["lead_time_days"] <= easy_days, "E",
                 np.where(d["lead_time_days"] <= scarce_days, "D", "S"))
    d["XYZ"] = np.where(d["cv_percent"] <= x_cv, "X",
                 np.where(d["cv_percent"] <= y_cv, "Y", "Z"))
    d["ABC_SDE"] = d["ABC"] + d["SDE"]
    d["ABC_XYZ"] = d["ABC"] + d["XYZ"]
    d["SDE_XYZ"] = d["SDE"] + d["XYZ"]
    d["MUSIC"] = d["ABC"] + d["SDE"] + d["XYZ"]
    return d

def risk_level(row):
    if row["SDE"] == "S" and row["XYZ"] == "Z":
        return "Critical"
    if row["ABC"] == "A" and row["SDE"] == "S":
        return "High"
    if row["ABC"] == "A" and row["XYZ"] == "Z":
        return "High"
    if row["SDE"] == "S" or row["XYZ"] == "Z":
        return "Elevated"
    if row["ABC"] == "A":
        return "Moderate"
    return "Routine"

def recommend(row):
    group = row["MUSIC"]
    actions = []
    if group.endswith("SZ") or (row["SDE"] == "S" and row["XYZ"] == "Z"):
        actions += ["Treat as production-critical: review weekly",
                    "Maintain a risk-based strategic buffer; validate the buffer against service-level and carrying-cost targets",
                    "Qualify an alternate source or develop supplier capacity",
                    "Confirm capacity and shipment milestones with the supplier"]
    elif row["ABC"] == "A" and row["SDE"] == "S":
        actions += ["Use a long-term supply agreement and scheduled shipments",
                    "Review lead-time demand and safety stock monthly",
                    "Track shipment milestones and customs/inspection delays"]
    elif row["SDE"] == "D":
        actions += ["Use planned replenishment and a moderate buffer",
                    "Consolidate pickups where feasible",
                    "Review supplier OTIF and lead-time variability monthly"]
    elif row["SDE"] == "E" and row["XYZ"] in ["X","Y"]:
        actions += ["Use scheduled replenishment, JIT or kanban where operationally feasible",
                    "Keep a small, explicitly approved line-protection buffer"]
    elif row["XYZ"] == "Z":
        actions += ["Base replenishment on the production build plan and variant mix rather than historical average alone",
                    "Share rolling demand scenarios with the supplier",
                    "Review buffer and forecast weekly"]
    else:
        actions += ["Use reorder-point or min-max replenishment",
                    "Review stock cover and supplier performance monthly"]
    if row["ABC"] == "A":
        actions += ["Apply tighter price, budget and purchase-order controls"]
    if row.get("supplier_performance_otif_pct", 100) < 90:
        actions += ["Escalate supplier recovery plan: OTIF is below 90%"]
    return actions

def build_risk_register(classified, baseline=None):
    d = classified.copy()
    d["risk_level"] = d.apply(risk_level, axis=1)
    d["recommended_actions"] = d.apply(lambda r: " | ".join(recommend(r)), axis=1)
    d["exception"] = ""
    d.loc[d["MUSIC"].isin(["ASZ","BSZ"]), "exception"] += "S-Z exception; "
    if "baseline_lead_time_days" in d:
        base = pd.to_numeric(d["baseline_lead_time_days"], errors="coerce")
        drift = (d["lead_time_days"] - base) / base.replace(0, np.nan) * 100
        d.loc[drift > 20, "exception"] += "Lead time increased >20%; "
    if "supplier_performance_otif_pct" in d:
        d.loc[pd.to_numeric(d["supplier_performance_otif_pct"], errors="coerce") < 90, "exception"] += "OTIF below 90%; "
    if "demand_surge_percent" in d:
        d.loc[pd.to_numeric(d["demand_surge_percent"], errors="coerce") > 25, "exception"] += "Demand surge >25%; "
    d["exception"] = d["exception"].replace("", "No active exception")
    return d

def pairwise_tables(d):
    return {
        "ABC-SDE": pd.crosstab(d["ABC"], d["SDE"]).reindex(index=["A","B","C"], columns=["S","D","E"], fill_value=0),
        "ABC-XYZ": pd.crosstab(d["ABC"], d["XYZ"]).reindex(index=["A","B","C"], columns=["X","Y","Z"], fill_value=0),
        "SDE-XYZ": pd.crosstab(d["SDE"], d["XYZ"]).reindex(index=["S","D","E"], columns=["X","Y","Z"], fill_value=0)
    }

def simulate_scenario(df, scenario):
    d = df.copy()
    d["baseline_lead_time_days"] = d["lead_time_days"]
    d["demand_surge_percent"] = 0.0
    notes = []
    if scenario == "P07 lead time: 105 → 150 days":
        mask = d["part_number"].astype(str) == "P07"
        if not mask.any(): return d, ["P07 not found in uploaded dataset."]
        d.loc[mask, "lead_time_days"] = 150
        notes.append("P07 lead time increased to 150 days. Recalculate its SDE class and replenishment requirement.")
    elif scenario == "P06 demand: +40%":
        mask = d["part_number"].astype(str) == "P06"
        if not mask.any(): return d, ["P06 not found in uploaded dataset."]
        d.loc[mask, "annual_requirement"] = d.loc[mask, "annual_requirement"] * 1.40
        d.loc[mask, "demand_surge_percent"] = 40
        notes.append("P06 annual requirement increased by 40%; ACV and ABC rank are recalculated.")
    elif scenario == "P01 temporary supplier disruption":
        mask = d["part_number"].astype(str) == "P01"
        if not mask.any(): return d, ["P01 not found in uploaded dataset."]
        d.loc[mask, "supplier_performance_otif_pct"] = 0
        notes.append("P01 supplier disruption flagged. Activate alternate-source and expediting review.")
    return d, notes
