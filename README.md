# 🌲 TrailScope Insights
### Discovering Nature Through Data.

**Repository:** https://github.com/ivanduzunov/trailscope-insights

## 1. Project Overview

TrailScope Insights is a data science project exploring the relationship between hiking infrastructure and tourism activity across European regions.

The project combines geospatial data from OpenStreetMap (OSM), tourism statistics from Eurostat, and geographical boundaries from Eurostat GISCO.

The analysis focuses on the NUTS 2 regional level across the 27 European Union member states (EU-27).

The initial development phase uses Bulgaria as a proof of concept for the OSM extraction workflow. The data collection pipelines have subsequently been extended to retrieve Eurostat tourism statistics and GISCO regional boundaries for all EU-27 countries.

## 2. Research Question

**Is there an association between hiking infrastructure availability and tourism activity across EU regions?**

The project aims to explore the spatial distribution of hiking infrastructure, identify regional patterns, and investigate potential relationships between hiking trail availability and tourism intensity.

## 3. Research Objectives

- Analyze the geographical distribution of hiking infrastructure across European regions.
- Measure hiking trail availability and density at regional level.
- Explore tourism activity using tourist accommodation statistics.
- Investigate the relationship between hiking infrastructure and tourism intensity.
- Identify regional patterns and potential clusters based on infrastructure and tourism characteristics.
- Examine seasonal variations in tourism activity.

## 4. Research Hypotheses

- **H1:** Regions with higher hiking trail density tend to have higher tourism intensity.
- **H2:** Hiking infrastructure is unevenly distributed across EU regions.
- **H3:** Tourism activity demonstrates seasonal variation.
- **H4:** European regions can be grouped based on hiking infrastructure and tourism characteristics.

## 5. Data Sources

The project combines data from the following sources:

| Source | Dataset / Data | Purpose |
|---|---|---|
| OpenStreetMap | Hiking route relations | Hiking infrastructure |
| Eurostat | `tour_occ_nin2m` | Tourist nights by NUTS 2 region |
| Eurostat | `tgs00096` | Regional population (planned) |
| Eurostat GISCO | NUTS 2024 boundaries | Regional geospatial analysis |

### 5.1 OpenStreetMap

Hiking route data is extracted from historical Geofabrik OpenStreetMap snapshots.

The current proof of concept uses the Bulgaria extract from **1 January 2025**.

Relevant OSM tags include:

- `type=route`
- `route=hiking`
- `network=iwn`
- `network=nwn`
- `network=rwn`
- `network=lwn`

Source: https://download.geofabrik.de/europe/bulgaria.html

The extraction workflow identifies hiking route relations, processes their member ways, and calculates geodesic route lengths.

### 5.2 Eurostat

Tourism activity is measured using the Eurostat dataset:

**Dataset:** `tour_occ_nin2m` — Nights spent at tourist accommodation establishments by month and NUTS 2 region.

The current extraction uses:

- Reference year: 2024
- Geographic level: NUTS 2
- Accommodation types: Hotels and similar accommodation, holiday and other short-stay accommodation, camping grounds, recreational vehicle parks and trailer parks (`I551-I553`)
- Unit: Number of nights
- Geographic coverage: EU-27

Both monthly observations and annual totals are retained.

Official dataset: https://ec.europa.eu/eurostat/databrowser/view/tour_occ_nin2m/default/table

Regional population statistics will be integrated in a subsequent development phase.

### 5.3 GISCO

Regional geographical boundaries are retrieved from Eurostat GISCO.

Configuration:

- NUTS version: 2024
- Geographic level: NUTS 2
- Resolution: 1:1 million
- Coordinate reference system: EPSG:3035
- Geographic coverage: EU-27

Official source: https://gisco-services.ec.europa.eu/distribution/v2/nuts/geojson/

## 6. Project Structure

```text
trailscope-insights/
├── data/
│   ├── raw/
│   │   ├── osm/
│   │   ├── eurostat/
│   │   └── gisco/
│   ├── interim/
│   │   └── osm/
│   └── processed/
│       ├── eurostat/
│       └── gisco/
├── notebooks/
├── src/
│   └── data_collection/
│       ├── __init__.py
│       ├── osm_extractor.py
│       ├── eurostat_extractor.py
│       └── gisco_extractor.py
├── scripts/
│   ├── download_osm.py
│   ├── download_eurostat.py
│   ├── download_gisco.py
│   ├── run_pipeline.py
│   └── inspect_zero_length_relations.py
├── tests/
│   ├── test_osm.py
│   ├── test_eurostat.py
│   └── test_gisco.py
├── requirements.txt
├── .gitignore
└── README.md
```

The `data/` directory is excluded from Git. Raw, intermediate, and processed datasets are generated locally by the data collection pipelines.

## 7. Technologies

The project currently uses:

- Python 3.12
- Pandas
- NumPy
- PyOsmium
- PyProj
- Requests
- GeoPandas
- Shapely
- Matplotlib
- Seaborn
- Jupyter Notebook
- Pytest

## 8. Installation and Setup

### Prerequisites

- Python 3.12
- Git
- Internet connection
- Osmium Tool CLI

The OSM extraction process uses the `osmium` command-line utility in addition to the Python dependencies.

On macOS, it can be installed using Homebrew:

```bash
brew install osmium-tool
```

On Ubuntu/Debian:

```bash
sudo apt-get update
sudo apt-get install osmium-tool
```

### 8.1 Clone the repository

```bash
git clone https://github.com/ivanduzunov/trailscope-insights.git
cd trailscope-insights
```

### 8.2 Create a virtual environment

```bash
python3.12 -m venv .venv
```

### 8.3 Activate the environment

macOS / Linux:

```bash
source .venv/bin/activate
```

### 8.4 Install dependencies

```bash
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

### 8.5 Verify installation

```bash
python --version
python -m pip check
osmium --version
```

## 9. Running the Data Collection Pipeline

The project provides a unified pipeline that executes all three data collection workflows sequentially:

1. OpenStreetMap
2. Eurostat
3. GISCO

### 9.1 Run all pipelines

From the repository root:

```bash
python scripts/run_pipeline.py
```

The pipeline automatically checks whether the required source and processed files already exist.

Existing files are reused whenever possible, avoiding unnecessary downloads and processing.

### 9.2 Force download and reprocessing

To download and process all data sources again:

```bash
python scripts/run_pipeline.py --force
```

**Note:** This option forces all three pipelines to run again. The historical Bulgaria OSM extract is approximately 142 MB.

### 9.3 Run individual pipelines

Each data source can also be processed independently:

```bash
python scripts/download_osm.py
python scripts/download_eurostat.py
python scripts/download_gisco.py
```

To force an individual pipeline:

```bash
python scripts/download_osm.py --force
python scripts/download_eurostat.py --force
python scripts/download_gisco.py --force
```

## 10. Generated Datasets

The pipelines generate the following files.

### 10.1 OpenStreetMap

```text
data/
├── raw/
│   └── osm/
│       └── bulgaria-250101.osm.pbf
├── interim/
│   └── osm/
│       └── bulgaria-hiking.osm.pbf
└── processed/
    └── bulgaria-hiking-routes.csv
```

The processed dataset contains hiking route metadata, member way counts, mapped and missing way counts, calculated route lengths, and completeness indicators.

### 10.2 Eurostat

```text
data/
├── raw/
│   └── eurostat/
│       └── tourism_nights_2024.json
└── processed/
    └── eurostat/
        └── tourism_nights_2024.csv
```

The processed dataset retains monthly observations and annual totals for EU-27 NUTS 2 regions.

### 10.3 GISCO

```text
data/
├── raw/
│   └── gisco/
│       └── nuts2_2024.geojson
└── processed/
    └── gisco/
        └── nuts2_2024_eu27.geojson
```

The processed GeoJSON contains EU-27 NUTS 2 geographical boundaries in EPSG:3035.

## 11. Current Data Collection Results

All three data collection pipelines have been executed successfully.

### 11.1 OpenStreetMap — Bulgaria

| Metric | Result |
|---|---:|
| Country | Bulgaria |
| OSM snapshot | 2025-01-01 |
| Extracted hiking routes | 415 |
| Total mapped route length | 5,093.87 km |
| Complete routes | 406 |

The reported total route length is the sum of the extracted route relation lengths. It should not be interpreted as the total length of unique physical hiking trails because different route relations may share the same OSM ways.

### 11.2 Eurostat — Tourism Statistics

| Metric | Result |
|---|---:|
| Reference year | 2024 |
| EU-27 NUTS 2 regions | 244 |
| Total observations | 3,172 |
| Monthly observations | 2,928 |
| Annual observations | 244 |
| Missing tourist nights | 0 |
| Duplicate observations | 0 |

The 3,172 observations consist of 244 annual totals and 2,928 monthly observations.

### 11.3 GISCO — Regional Boundaries

| Metric | Result |
|---|---:|
| NUTS version | 2024 |
| Geographic level | NUTS 2 |
| EU-27 regions | 244 |
| Coordinate reference system | EPSG:3035 |
| Missing geometries | 0 |
| Invalid geometries | 1 |

The processed boundaries contain 244 regions, matching the geographic coverage of the Eurostat tourism dataset.

One invalid geometry has been identified and requires investigation before spatial analysis.

## 12. Running Tests

The project includes dataset integrity tests for all three data sources.

To execute the test suite:

```bash
python -m pytest -v
```

The current test suite contains 16 tests covering:

- Dataset existence.
- Expected columns.
- Expected regional coverage.
- Expected observation counts.
- Missing values.
- Duplicate observations.
- Coordinate reference system.
- Geometry types and validity-related checks.
- OSM route counts and route lengths.

**Current status:** 16 tests passing.

These tests validate the generated datasets. More comprehensive unit and integration tests for the extraction and processing functions are planned.

## 13. Limitations

Several limitations must be considered during the analysis:

- OpenStreetMap is community-maintained, so geographical coverage and data completeness may vary between regions.
- Different hiking route relations may share physical trail segments.
- The current OSM extraction focuses on direct way members of hiking route relations; nested relations may require additional processing.
- The OSM snapshot date (1 January 2025) does not represent a complete measurement of infrastructure throughout 2024.
- Tourist nights represent general tourism activity and are not a direct measurement of hiking or adventure tourism participation.
- One invalid GISCO geometry requires investigation before spatial operations.
- Statistical associations do not necessarily imply causal relationships.

These limitations will be considered when designing the final analytical methodology.

## 14. Future Work

The next development phases include:

1. Investigate and handle the invalid GISCO geometry.
2. Integrate regional population statistics from Eurostat.
3. Extend OSM data collection from Bulgaria to all EU-27 countries.
4. Improve OSM processing to identify unique hiking trail segments.
5. Assign hiking infrastructure to NUTS 2 regions using spatial operations.
6. Calculate regional hiking trail density and tourism intensity.
7. Perform exploratory data analysis (EDA).
8. Create geographical and statistical visualizations.
9. Conduct statistical hypothesis testing.
10. Explore regional clustering and identify patterns.

## 15. Data Attribution

OpenStreetMap data is made available under the Open Database License (ODbL).

© OpenStreetMap contributors.

https://www.openstreetmap.org/copyright

Eurostat data and GISCO geographical boundaries are subject to their respective reuse and attribution requirements.