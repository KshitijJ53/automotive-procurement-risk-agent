import streamlit as st
import pandas as pd
import numpy as np
from io import BytesIO
from engine import validate_data, classify, build_risk_register, pairwise_tables, simulate_scenario

st.set_page_config(page_title="Automotive Procurement Risk Agent", page_icon="🚗", layout="wide")
st.title("🚗 Automotive Procurement Risk Agent")
st.caption("AI-assisted decision support | Passenger-car mechanical assembly plant | Prototype")

with st.sidebar:
    st.header("Agent controls")
    abc_a = st.number_input("ABC A threshold (%)", 1, 99, 70)
    abc_b = st.number_input("ABC B threshold (%)", int(abc_a)+1, 100, 90)
    easy_days = st.number_input("Easy lead time: up to (days)", 1, 365, 30)
    scarce_days = st.number_input("Scarce lead time: above (days)", int(easy_days), 730, 90)
    x_cv = st.number_input("X CV upper threshold (%)", 0, 100, 10)
    y_cv = st.number_input("Y CV upper threshold (%)", int(x_cv)+1, 200, 25)
    st.divider()
    st.caption("Case defaults: ABC 70/90; SDE 30/90 days; XYZ 10/25% CV.")

@st.cache_data
def load_sample():
    return pd.read_csv("data/case2_components.csv")

uploaded = st.file_uploader("Upload component master (CSV or Excel)", type=["csv","xlsx"])
if uploaded:
    try:
        raw = pd.read_csv(uploaded) if uploaded.name.lower().endswith(".csv") else pd.read_excel(uploaded)
        source_name = uploaded.name
    except Exception as e:
        st.error(f"Could not read file: {e}")
        st.stop()
else:
    raw = load_sample()
    source_name = "Built-in Case 2 sample data"
    st.info("Showing the supplied Case 2 sample dataset. Upload your own CSV/XLSX to analyse another dataset.")

errors, warnings = validate_data(raw)
for e in errors: st.error(e)
for w in warnings: st.warning(w)
if errors:
    st.stop()

# Optional defaults for agent fields not visible in source dataset.
if "supplier_performance_otif_pct" not in raw: raw["supplier_performance_otif_pct"] = 95.0
if "open_orders_units" not in raw: raw["open_orders_units"] = 0
if "baseline_lead_time_days" not in raw: raw["baseline_lead_time_days"] = raw["lead_time_days"]
if "demand_surge_percent" not in raw: raw["demand_surge_percent"] = 0.0

classified = classify(raw, abc_a, abc_b, easy_days, scarce_days, x_cv, y_cv)
risk = build_risk_register(classified)
total_value = classified["annual_consumption_value"].sum()
critical_count = (risk["risk_level"] == "Critical").sum()
exception_count = (risk["exception"] != "No active exception").sum()

t1,t2,t3,t4,t5,t6 = st.tabs(["Overview","Classifications","MUSIC matrix","Risk register","Scenario simulator","Reports"])
with t1:
    st.subheader("Procurement control tower")
    c1,c2,c3,c4 = st.columns(4)
    c1.metric("Components analysed", len(classified))
    c2.metric("Annual consumption value", f"₹{total_value/10000000:.2f} Cr")
    c3.metric("Critical-risk parts", int(critical_count))
    c4.metric("Active exceptions", int(exception_count))
    st.markdown("#### Highest-value components")
    st.dataframe(classified[["part_number","component","annual_consumption_value","cumulative_percent","ABC","SDE","XYZ","MUSIC"]].head(10), use_container_width=True, hide_index=True)
    st.markdown("#### Risk distribution")
    st.bar_chart(risk["risk_level"].value_counts().reindex(["Critical","High","Elevated","Moderate","Routine"]).fillna(0))
    st.caption(f"Data source: {source_name}. All recommendations are advisory and require human approval.")

with t2:
    st.subheader("ABC, SDE and XYZ classifications")
    st.markdown("**ABC:** annual consumption value = annual requirement × unit price. **SDE:** actual end-to-end lead time. **XYZ:** CV% supplied in the dataset.")
    st.dataframe(classified[["part_number","component","annual_consumption_value","share_percent","cumulative_percent","ABC","lead_time_days","SDE","cv_percent","XYZ"]], use_container_width=True, hide_index=True)
    st.download_button("Download classification CSV", classified.to_csv(index=False).encode("utf-8"), "classified_components.csv", "text/csv")

with t3:
    st.subheader("Pairwise and triple MUSIC")
    tables = pairwise_tables(classified)
    cols = st.columns(3)
    for col,(name,tab) in zip(cols,tables.items()):
        with col:
            st.markdown(f"**{name}**")
            st.dataframe(tab, use_container_width=True)
    st.markdown("#### Triple MUSIC group summary")
    summary = classified.groupby("MUSIC", as_index=False).agg(parts=("part_number","count"), annual_value=("annual_consumption_value","sum"))
    summary["share_of_spend_pct"] = summary["annual_value"] / total_value * 100
    summary["priority"] = summary["MUSIC"].apply(lambda x: "Critical" if x.endswith("SZ") else ("High" if x.startswith("A") and "S" in x else "Medium"))
    st.dataframe(summary.sort_values("annual_value",ascending=False), use_container_width=True, hide_index=True)
    st.bar_chart(summary.set_index("MUSIC")["parts"])

with t4:
    st.subheader("Supplier risk and exception register")
    st.caption("Exceptions are triggered by S-Z classification, lead-time drift above 20%, OTIF below 90%, or demand surge above 25%.")
    filters = st.multiselect("Filter risk level", ["Critical","High","Elevated","Moderate","Routine"], default=["Critical","High","Elevated"])
    view = risk[risk["risk_level"].isin(filters)]
    st.dataframe(view[["part_number","component","supplier_location","lead_time_days","cv_percent","MUSIC","risk_level","exception","recommended_actions"]], use_container_width=True, hide_index=True)
    selected = st.selectbox("Inspect a component", risk["part_number"].tolist())
    row = risk[risk["part_number"] == selected].iloc[0]
    st.markdown(f"### {selected} — {row['component']}")
    st.write(f"**Classification:** {row['MUSIC']} | **Risk:** {row['risk_level']} | **Supplier:** {row['supplier_location']}")
    for action in row["recommended_actions"].split(" | "): st.write("• " + action)

with t5:
    st.subheader("Management scenario simulator")
    scenario = st.selectbox("Select case scenario", ["P07 lead time: 105 → 150 days","P06 demand: +40%","P01 temporary supplier disruption"])
    sim_raw, notes = simulate_scenario(raw, scenario)
    sim_class = classify(sim_raw, abc_a, abc_b, easy_days, scarce_days, x_cv, y_cv)
    sim_risk = build_risk_register(sim_class)
    for note in notes: st.info(note)
    part = "P07" if scenario.startswith("P07") else ("P06" if scenario.startswith("P06") else "P01")
    before = classify(raw, abc_a, abc_b, easy_days, scarce_days, x_cv, y_cv)
    b = before[before.part_number == part].iloc[0]
    a = sim_class[sim_class.part_number == part].iloc[0]
    x,y,z = st.columns(3)
    x.metric(f"{part} ABC", str(a["ABC"]), delta=f"was {b['ABC']}" if a["ABC"] != b["ABC"] else None)
    y.metric(f"{part} SDE", str(a["SDE"]), delta=f"was {b['SDE']}" if a["SDE"] != b["SDE"] else None)
    z.metric(f"{part} MUSIC", str(a["MUSIC"]), delta=f"was {b['MUSIC']}" if a["MUSIC"] != b["MUSIC"] else None)
    st.dataframe(sim_risk[sim_risk.part_number == part][["part_number","annual_consumption_value","lead_time_days","ABC","SDE","XYZ","MUSIC","risk_level","exception","recommended_actions"]], use_container_width=True, hide_index=True)
    st.warning("Scenario outputs are decision-support estimates. Confirm live stock, open purchase orders, supplier capacity and transit status before acting.")

with t6:
    st.subheader("Management report")
    st.write("The agent recommends prioritising S-Z parts, protecting high-value long-lead components, and maintaining lean replenishment for stable, easily available components.")
    report = risk[["part_number","component","supplier_location","annual_consumption_value","ABC","SDE","XYZ","MUSIC","risk_level","exception","recommended_actions"]].copy()
    st.download_button("Download procurement risk report (CSV)", report.to_csv(index=False).encode("utf-8"), "procurement_risk_report.csv", "text/csv")
    out = BytesIO()
    with pd.ExcelWriter(out, engine="openpyxl") as writer:
        classified.to_excel(writer, sheet_name="Classifications", index=False)
        risk.to_excel(writer, sheet_name="Risk Register", index=False)
        for name,tab in pairwise_tables(classified).items():
            tab.to_excel(writer, sheet_name=name.replace("-","_"))
    st.download_button("Download full Excel report", out.getvalue(), "automotive_procurement_risk_report.xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

st.divider()
st.caption("Prototype note: this version uses transparent rules and generated explanations rather than a paid LLM API. It does not place orders, change suppliers or modify ERP records.")
