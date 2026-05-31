"""
Streamlit dashboard for US Census Congressional District data.

Visualizes Total Population (plus a few additional socio-economic measures)
for every US Congressional District in Arizona, Michigan, Pennsylvania, and
Wisconsin, using the 2022 American Community Survey 5-Year Estimates,
Detailed Tables dataset (api.census.gov/data/2022/acs/acs5).

Run:
    streamlit run app.py
"""

from __future__ import annotations

import io
import json
import os

import pandas as pd
import plotly.express as px
import requests
import streamlit as st

# --------------------------------------------------------------------------
# Configuration
# --------------------------------------------------------------------------
st.set_page_config(
    page_title="Congressional District Explorer — ACS 2022",
    page_icon="🗳️",
    layout="wide",
)

DATASET = "https://api.census.gov/data/2022/acs/acs5"
HERE = os.path.dirname(os.path.abspath(__file__))


def _default_key() -> str:
    """Read the Census API key from Streamlit secrets (Community Cloud) or env.

    Intentionally NOT hardcoded so the public repo never ships a live key.
    Users can also paste a key into the sidebar at runtime.
    """
    try:
        if "CENSUS_API_KEY" in st.secrets:
            return str(st.secrets["CENSUS_API_KEY"])
    except Exception:  # noqa: BLE001 - no secrets file is a normal local case
        pass
    return os.environ.get("CENSUS_API_KEY", "")


DEFAULT_KEY = _default_key()

STATES = {"04": "Arizona", "26": "Michigan", "42": "Pennsylvania", "55": "Wisconsin"}

# Census variable -> (friendly column name, human label, formatting hint)
MEASURES = {
    "B01003_001E": ("total_population", "Total population", "{:,.0f}"),
    "B19013_001E": ("median_household_income", "Median household income", "${:,.0f}"),
    "B01002_001E": ("median_age", "Median age", "{:.1f}"),
    "B19301_001E": ("per_capita_income", "Per capita income", "${:,.0f}"),
    "B25077_001E": ("median_home_value", "Median home value", "${:,.0f}"),
    "B25064_001E": ("median_gross_rent", "Median gross rent", "${:,.0f}"),
    "B25001_001E": ("total_housing_units", "Total housing units", "{:,.0f}"),
}
COL_TO_LABEL = {col: label for (col, label, _) in MEASURES.values()}
LABEL_TO_COL = {label: col for (col, label, _) in MEASURES.values()}
COL_TO_FMT = {col: fmt for (col, _, fmt) in MEASURES.values()}
NUMERIC_COLS = list(COL_TO_LABEL.keys())


# --------------------------------------------------------------------------
# Data loading (cached)
# --------------------------------------------------------------------------
@st.cache_data(show_spinner="Querying the US Census API…")
def fetch_census(state_fips: tuple[str, ...], api_key: str) -> pd.DataFrame:
    params = {
        "get": "NAME," + ",".join(MEASURES.keys()),
        "for": "congressional district:*",
        "in": "state:" + ",".join(state_fips),
        "key": api_key,
    }
    resp = requests.get(DATASET, params=params, timeout=60)
    resp.raise_for_status()
    rows = resp.json()
    df = pd.DataFrame(rows[1:], columns=rows[0])

    rename = {code: col for code, (col, _, _) in MEASURES.items()}
    rename["NAME"] = "district_name"
    rename["state"] = "state_fips"
    rename["congressional district"] = "congressional_district"
    df = df.rename(columns=rename)

    df["state"] = df["state_fips"].map(STATES)
    # GEOID matches the GeoJSON boundary file: STATEFP + CD (e.g. "0401").
    df["GEOID"] = df["state_fips"] + df["congressional_district"]
    df["district_label"] = (
        df["state"] + " CD-" + df["congressional_district"].str.lstrip("0")
    )

    for col in NUMERIC_COLS:
        s = pd.to_numeric(df[col], errors="coerce")
        # Census suppression sentinels are large negatives; treat as missing.
        df[col] = s.where(s >= 0)

    order = (
        ["state_fips", "state", "congressional_district", "GEOID",
         "district_label", "district_name"] + NUMERIC_COLS
    )
    return df[order].sort_values(["state", "congressional_district"]).reset_index(drop=True)


@st.cache_data(show_spinner=False)
def load_geojson() -> dict | None:
    path = os.path.join(HERE, "districts.geojson")
    if not os.path.exists(path):
        return None
    with open(path) as fh:
        return json.load(fh)


# --------------------------------------------------------------------------
# Sidebar controls
# --------------------------------------------------------------------------
st.sidebar.header("Controls")
api_key = st.sidebar.text_input(
    "Census API key", value=DEFAULT_KEY, type="password",
    help="Get a free key at https://api.census.gov/data/key_signup.html",
)
chosen_states = st.sidebar.multiselect(
    "States", options=list(STATES.values()), default=list(STATES.values()),
)
metric_label = st.sidebar.selectbox(
    "Metric to map / chart", options=list(LABEL_TO_COL.keys()), index=0,
)
metric_col = LABEL_TO_COL[metric_label]

st.sidebar.markdown("---")
st.sidebar.caption(
    "Source: 2022 ACS 5-Year Estimates, Detailed Tables\n\n"
    "`api.census.gov/data/2022/acs/acs5`"
)

# --------------------------------------------------------------------------
# Load data
# --------------------------------------------------------------------------
st.title("🗳️ Congressional District Explorer")
st.caption(
    "Total population and socio-economic measures for every US Congressional "
    "District in Arizona, Michigan, Pennsylvania, and Wisconsin — "
    "2022 American Community Survey 5-Year Estimates."
)

fips_for_chosen = tuple(f for f, name in STATES.items() if name in chosen_states)
if not fips_for_chosen:
    st.warning("Select at least one state in the sidebar.")
    st.stop()

if not api_key:
    st.info(
        "Enter a Census API key in the sidebar to load live data "
        "(free key: https://api.census.gov/data/key_signup.html). "
        "On Streamlit Community Cloud, set it as a secret named `CENSUS_API_KEY`."
    )
    st.stop()

try:
    data = fetch_census(fips_for_chosen, api_key)
except Exception as exc:  # noqa: BLE001 - surface any API/network error to the UI
    st.error(f"Could not load data from the Census API: {exc}")
    fallback = os.path.join(HERE, "census_districts.csv")
    if os.path.exists(fallback):
        st.info("Showing the bundled `census_districts.csv` snapshot instead.")
        data = pd.read_csv(fallback, dtype={"state_fips": str, "congressional_district": str})
        data["GEOID"] = data["state_fips"] + data["congressional_district"]
        data["district_label"] = (
            data["state"] + " CD-" + data["congressional_district"].str.lstrip("0")
        )
        data = data[data["state"].isin(chosen_states)]
    else:
        st.stop()

fmt = COL_TO_FMT[metric_col]

# --------------------------------------------------------------------------
# KPI row
# --------------------------------------------------------------------------
c1, c2, c3, c4 = st.columns(4)
c1.metric("Districts", f"{len(data):,}")
c2.metric("Total population", f"{data['total_population'].sum():,.0f}")
c3.metric("Median household income (median)", f"${data['median_household_income'].median():,.0f}")
c4.metric("Median age (avg)", f"{data['median_age'].mean():.1f}")

st.markdown("---")

# --------------------------------------------------------------------------
# Choropleth map
# --------------------------------------------------------------------------
st.subheader(f"🗺️ {metric_label} by district")
geojson = load_geojson()
if geojson is None:
    st.info(
        "Map geometry (`districts.geojson`) not found — skipping the map. "
        "Run `python build_geojson.py` to generate it."
    )
else:
    map_df = data.dropna(subset=[metric_col])
    fig_map = px.choropleth(
        map_df,
        geojson=geojson,
        locations="GEOID",
        featureidkey="properties.GEOID",
        color=metric_col,
        color_continuous_scale="Viridis",
        scope="usa",
        hover_name="district_label",
        hover_data={
            "GEOID": False,
            metric_col: ":,",
            "total_population": ":,",
            "median_household_income": ":,",
        },
        labels=COL_TO_LABEL,
    )
    fig_map.update_geos(fitbounds="locations", visible=False)
    fig_map.update_layout(margin=dict(l=0, r=0, t=0, b=0), height=520,
                          coloraxis_colorbar_title_text="")
    st.plotly_chart(fig_map, width="stretch")

# --------------------------------------------------------------------------
# Ranked bar chart + scatter, side by side
# --------------------------------------------------------------------------
left, right = st.columns(2)

with left:
    st.subheader(f"📊 {metric_label} — ranked")
    bar_df = (
        data.dropna(subset=[metric_col])
        .sort_values(metric_col, ascending=True)
        .set_index("district_label")
    )
    fig_bar = px.bar(
        bar_df, x=metric_col, y=bar_df.index, color="state", orientation="h",
        labels={metric_col: metric_label, "y": ""},
        height=max(420, 16 * len(bar_df)),
    )
    fig_bar.update_layout(margin=dict(l=0, r=0, t=10, b=0), yaxis_title="")
    st.plotly_chart(fig_bar, width="stretch")

with right:
    st.subheader("💰 Income vs. population")
    sc_df = data.dropna(subset=["median_household_income", "total_population"])
    fig_sc = px.scatter(
        sc_df, x="total_population", y="median_household_income",
        color="state", size="total_housing_units", size_max=22,
        hover_name="district_label",
        labels={
            "total_population": "Total population",
            "median_household_income": "Median household income ($)",
        },
        height=460,
    )
    fig_sc.update_layout(margin=dict(l=0, r=0, t=10, b=0))
    st.plotly_chart(fig_sc, width="stretch")

# --------------------------------------------------------------------------
# Data table + download
# --------------------------------------------------------------------------
st.markdown("---")
st.subheader("📋 Data")
display_cols = ["state", "congressional_district", "district_name"] + NUMERIC_COLS
st.dataframe(
    data[display_cols].rename(columns=COL_TO_LABEL),
    width="stretch", hide_index=True,
)

csv_buf = io.StringIO()
data[["state_fips", "state", "congressional_district", "district_name"] + NUMERIC_COLS].to_csv(
    csv_buf, index=False
)
st.download_button(
    "⬇️ Download CSV", data=csv_buf.getvalue(),
    file_name="census_districts.csv", mime="text/csv",
)
