# Congressional District Explorer — ACS 2022

A Streamlit dashboard that visualizes **Total Population** (plus several
additional socio-economic measures) for every US Congressional District in
**Arizona, Michigan, Pennsylvania, and Wisconsin**, using the
**2022 American Community Survey 5-Year Estimates, Detailed Tables** dataset.

## The data request

The base requirement — Total Population of every congressional district in the
four states, written to CSV — is satisfied by this Census API URL:

```
https://api.census.gov/data/2022/acs/acs5?get=NAME,B01003_001E&for=congressional%20district:*&in=state:04,26,42,55&key=YOUR_KEY
```

- `B01003_001E` — Total population
- `state:04,26,42,55` — Arizona, Michigan, Pennsylvania, Wisconsin (FIPS codes)
- `for=congressional district:*` — every district in those states

The app and `generate_csv.py` request a few **additional fields** for richer
visualizations:

| Variable      | Meaning                                   |
|---------------|-------------------------------------------|
| `B01003_001E` | Total population (required)               |
| `B19013_001E` | Median household income                   |
| `B01002_001E` | Median age                                |
| `B19301_001E` | Per capita income                         |
| `B25077_001E` | Median home value (owner-occupied)        |
| `B25064_001E` | Median gross rent                         |
| `B25001_001E` | Total housing units                       |

## Files

| File                   | Purpose                                                        |
|------------------------|----------------------------------------------------------------|
| `census_districts.csv` | The CSV deliverable (47 districts, FIPS + CD + population + extras) |
| `generate_csv.py`      | Builds the request URL, calls the API, writes the CSV          |
| `app.py`               | The Streamlit dashboard                                        |
| `districts.geojson`    | Trimmed/simplified 118th-CD boundaries for the choropleth map  |
| `build_geojson.py`     | Regenerates `districts.geojson` from the official Census file  |
| `requirements.txt`     | App dependencies                                              |

## Visualizations

1. **Choropleth map** (`st.plotly_chart` + Plotly Express, backed by official
   Census cartographic boundaries) — the chosen metric shaded across districts.
2. **Ranked horizontal bar chart** — districts sorted by the chosen metric,
   colored by state.
3. **Scatter plot** — median household income vs. total population, bubble size
   = housing units, colored by state.
4. **KPI metric cards** and an **interactive table** with a CSV download button.

Streamlit natively supports several charting backends — Vega-Lite/Altair
(`st.bar_chart`, `st.altair_chart`), Plotly (`st.plotly_chart`), and maps via
PyDeck (`st.map`, `st.pydeck_chart`). This app uses Plotly because the
choropleth needs to join district polygons to a GEOID key.

## Run it

```bash
pip install -r requirements.txt
streamlit run app.py
```

Enter a free Census API key in the sidebar (get one at
<https://api.census.gov/data/key_signup.html>), or provide it via the
`CENSUS_API_KEY` environment variable. Use the sidebar to choose states and the
metric to map/chart.

### Deploying to Streamlit Community Cloud

Point the app at `app.py`, then add your key under **Settings → Secrets**:

```toml
CENSUS_API_KEY = "your_key_here"
```

The key is read from `st.secrets` / the environment and is **never** committed
to this repo.

### Regenerate the deliverables (optional)

```bash
export CENSUS_API_KEY=your_key
python generate_csv.py     # rewrites census_districts.csv
python build_geojson.py    # rewrites districts.geojson (needs: pip install geopandas pyogrio)
```
