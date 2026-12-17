# 🌲 TrailScope Insights
### Discovering Nature Through Data.
**Repository:** https://github.com/ivanduzunov/trailscope-insights

## 1. Project Overview

TrailScope Insights is a data science project focused on exploring the relationship between hiking infrastructure and tourism activity across European regions.

The project combines geospatial data from OpenStreetMap (OSM) with tourism and population statistics from Eurostat to investigate how the availability of hiking infrastructure relates to regional tourism patterns.

The initial development phase focuses on Bulgaria as a proof of concept. The long-term objective is to extend the analysis to all 27 European Union member states.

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

The project will combine data from the following sources:

| Source | Dataset / Data | Purpose |
|---|---|---|
| OpenStreetMap | Hiking route relations | Hiking infrastructure |
| Eurostat | `tour_occ_nin2` | Tourist nights by NUTS 2 region |
| Eurostat | `tgs00096` | Regional population |
| Eurostat GISCO | NUTS 2024 boundaries | Regional geospatial analysis |

### OpenStreetMap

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

### Eurostat

Eurostat tourism and population statistics will be integrated in subsequent development phases.

The main tourism reference year is 2024.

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
├── notebooks/
├── src/
│   └── data_collection/
│       └── osm_extractor.py
├── scripts/
│   ├── download_osm.py
│   └── run_osm_pipeline.py
├── reports/
│   └── figures/
├── docs/
├── requirements.txt
├── .gitignore
└── README.md
```

Note: The directory structure represents the planned project organization. Some directories and data collection modules will be added as development progresses.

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

## 8. Installation and Setup

### Prerequisites

- Python 3.12
- Git

### Clone the repository

```bash
git clone https://github.com/ivanduzunov/trailscope-insights.git
cd trailscope-insights
```

### Create a virtual environment

```bash
python3.12 -m venv .venv
```

### Activate the environment

macOS / Linux:

```bash
source .venv/bin/activate
```

### Install dependencies

```bash
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### Verify installation

```bash
pip check
```

## 9. Running the OSM Pipeline

The current pipeline extracts hiking route relations from OpenStreetMap for Bulgaria.

Run:

```bash
python scripts/run_osm_pipeline.py
```

The pipeline consists of three main steps:

1. **Download OSM source:** Downloads the historical Geofabrik PBF extract if it is not already available locally.
2. **Extract hiking relations:** Filters the original extract to identify hiking route relations.
3. **Process hiking routes:** Processes the filtered data and generates a CSV dataset containing extracted route information.

Generated files:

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

The pipeline reuses existing files to avoid unnecessary downloads and processing.

To force a complete re-download and reprocessing:

```bash
python scripts/run_osm_pipeline.py --force
```

The source PBF file is approximately 142 MB, so the first execution requires an internet connection and sufficient disk space.

## 10. Current Results – Bulgaria

The initial Bulgaria extraction was successfully completed using the OpenStreetMap snapshot from 1 January 2025.

| Metric | Result |
|---|---:|
| Extracted hiking routes | 415 |
| Total mapped route length | 5,093.87 km |
| Complete routes | 406 |
| OSM snapshot | 2025-01-01 |

The resulting dataset is stored in:

`data/processed/bulgaria-hiking-routes.csv`

The reported total route length is the sum of the extracted route relation lengths. It should not be interpreted as the total length of unique physical hiking trails because different route relations may share the same OSM ways.

## 11. Limitations

Several limitations must be considered during the analysis:

- OpenStreetMap is community-maintained, so geographical coverage and data completeness may vary between regions.
- Different hiking route relations may share physical trail segments.
- The current extraction focuses on direct way members of hiking route relations; nested relations may require additional processing.
- The OSM snapshot date (1 January 2025) does not represent a complete measurement of infrastructure throughout 2024.
- Tourist nights represent general tourism activity and are not a direct measurement of hiking or adventure tourism participation.
- Statistical associations do not necessarily imply causal relationships.

These limitations will be considered when designing the final analytical methodology.

## 12. Future Work

The next development phases include:

1. Improve the OSM processing workflow to identify unique hiking trail segments.
2. Extend OSM data collection from Bulgaria to all EU-27 countries.
3. Integrate Eurostat regional tourism statistics.
4. Integrate regional population data.
5. Download and process NUTS 2 geographical boundaries from Eurostat GISCO.
6. Assign hiking infrastructure to NUTS 2 regions using spatial operations.
7. Perform exploratory data analysis (EDA).
8. Create geographical and statistical visualizations.
9. Conduct statistical hypothesis testing.
10. Explore regional clustering and identify patterns.

## 13. Data Attribution

OpenStreetMap data is made available under the Open Database License (ODbL).

© OpenStreetMap contributors.

https://www.openstreetmap.org/copyright

Eurostat data and GISCO geographical boundaries will be attributed according to their respective reuse and attribution requirements.