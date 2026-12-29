# Automotive Procurement Risk Agent

A Streamlit decision-support prototype for the SIOM Nashik Case 2 passenger-car mechanical assembly plant.

## Run locally

1. Install Python 3.10 or later.
2. Extract the ZIP file.
3. Open a terminal in the extracted `automotive_procurement_risk_agent` folder.
4. Create and activate a virtual environment (recommended):

   **macOS/Linux**
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   ```

   **Windows**
   ```powershell
   py -m venv .venv
   .venv\Scripts\activate
   ```

5. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
6. Start the app:
   ```bash
   streamlit run app.py
   ```
7. Streamlit will open the application in your browser (usually http://localhost:8501).

## Included case dataset

`data/case2_components.csv` contains 39 visible components (P01–P19 and P21–P40). P20 was not visible in the supplied case screenshots and is intentionally not invented. P19 CV=12% and P40 CV=40% are assumptions based on the submitted presentation's data note.

The case presentation's stated thresholds are used as defaults:
- ABC: A up to 70%; B up to 90%; C above 90%.
- SDE: Easy <=30 days; Difficult 31–90 days; Scarce >90 days.
- XYZ: X <=10%; Y >10% to 25%; Z >25%.

Boundary note: The case slide describes XYZ as X <=10, Y 10 to 25, Z >25. This app assigns exactly 10 to X and values above 10 through 25 to Y to avoid overlapping categories. The ABC algorithm uses the cumulative percentage after adding each ranked component. Rounded percentages can differ slightly from the case slide.

## Input file schema

Required columns:
- part_number
- component
- annual_requirement
- unit_price_inr
- supplier_location
- lead_time_days
- cv_percent

Optional columns:
- supplier_performance_otif_pct (defaults to 95)
- open_orders_units (defaults to 0)
- baseline_lead_time_days (defaults to lead_time_days)
- demand_surge_percent (defaults to 0)

## What it does

- Validates input fields and flags suspicious or incomplete data.
- Computes annual consumption value, ABC, SDE, XYZ, pairwise MUSIC and triple MUSIC.
- Creates risk levels, exceptions and explainable procurement recommendations.
- Simulates the three case scenarios: P07 lead-time extension, P06 demand increase and P01 supplier disruption.
- Exports CSV and Excel reports.

## Important limitations

This is an academic prototype and uses transparent, rule-based decision support. It does not connect to a live ERP, supplier portal or external LLM. The recommendations are advisory, not purchase orders or sourcing approvals. Before operational use, calibrate thresholds, service levels, safety-stock formulae, supplier performance data and approval workflows with the organisation.

The case PPT includes additional numerical claims such as reorder points and safety-stock quantities. Those should only be operationalised after confirming the demand/stock policy assumptions and the source data.
