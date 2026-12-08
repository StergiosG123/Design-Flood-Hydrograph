# Design Flood Hydrograph (SCS-CN, SCS UH 484) – International

*Ελληνικά: [μετάβαση στο ελληνικό κείμενο](#ελληνικά)*

Author: Stergios Galanos · Version 2.0 · 2026  
License: see [LICENSE](LICENSE)  

## About

Design Flood Hydrograph (SCS-CN, SCS UH 484) – International is a Python Toolbox for ArcGIS Pro. It produces design flood hydrographs, hyetographs and intensity-duration-frequency (IDF) curve charts, and computes the peak discharge directly and the sediment discharge indirectly for a watershed, straight from the data available in ArcGIS Pro. It uses the Curve Number method and the dimensionless unit hydrograph of the United States Department of Agriculture – Natural Resources Conservation Service (USDA-NRCS) with a peak rate factor (PRF) of 484. It runs on ArcGIS Pro 3.0.3 or later with a Basic license (Python 3.9 or later).

A version for QGIS (3.22 or later) with the same computations is also included.

## Workflow

1. Area-weighted Curve Number (CN) of the watershed from CN polygons, with optional CN increase on burned areas.
2. CN for antecedent moisture conditions AMC I, II and III.
3. Design rainfall for each return period T, with areal reduction.
4. Time of concentration, storm duration and design hyetograph.
5. Effective rainfall with the SCS-CN method (Ia = 0.2 S).
6. SCS unit hydrograph (PRF 484) and convolution.
7. Flood hydrographs for every T × AMC scenario and for the design scenario.
8. Optional Stiny–Herheulidze sediment discharge (Q + G).

## Method options

| Step | Options |
|---|---|
| Rainfall | Koutsoyiannis / Greek EGY IDF formula · Sherman IDF formula · depth-duration-frequency table (CSV, e.g. NOAA Atlas 14) |
| Areal reduction | None · Greece EGY · USA Leclerc & Schaake (1972) · UK FSR/FEH · constant · table |
| Time of concentration | Giandotti · Kirpich · NRCS lag · Témez · user tc · user lag; optional tc(T) |
| Storm duration | Greek FRMP rule (smallest of 6/12/24/48 h ≥ 3·tc) · fixed |
| Storm pattern | Alternating block · worst profile · NRCS 24-h Type I / IA / II / III · user pattern (CSV) |

**Presets:** *Custom (international)* for any country, and *Greece* with the specifications of the Greek Flood Risk Management Plans.

## Installation

- **ArcGIS Pro:** Catalog → Toolboxes → right-click → *Add Toolbox* → select the `.pyt` file.
- **QGIS:** Processing → Toolbox → Python icon → *Add Script to Toolbox…* → select the `.py` file.

## Outputs

CSV tables (scenario summary, hydrographs, rainfall, unit hydrograph, IDF check, hydrologic parameters), PNG charts, the CN × watershed intersection shapefile, and the design peak discharge Qmax and Q + G.

## Limitations

- UK FSR/FEH areal reduction is valid only for watersheds smaller than 100 km².
- The user is responsible for checking the input data and the results and their compliance with the applicable specifications.

## Citation

Stergios Galanos (2026). *Design Flood Hydrograph (SCS-CN, SCS UH 484) – International*, version 2.0.

---



