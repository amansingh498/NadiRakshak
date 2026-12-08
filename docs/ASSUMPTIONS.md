# River Health Platform (NadiRakshak) - Engineering Assumptions & Sources

## 1. Water Quality Criteria
- Standards sourced directly from **Central Pollution Control Board (CPCB)** *Water Quality Criteria for Designated Best Use (Class B: Outdoor Bathing)*.
- Primary Parameters:
  - **pH**: 6.5 – 8.5
  - **Dissolved Oxygen (DO)**: $\ge 5.0\text{ mg/L}$
  - **Biochemical Oxygen Demand (BOD)**: $\le 3.0\text{ mg/L}$
  - **Fecal Coliform**: Desirable $\le 500\text{ MPN/100 mL}$, Permissible $\le 2500\text{ MPN/100 mL}$
- Source config file: `config/standards.yaml`

## 2. Evidence Scoring & Anti-Spoofing Rules
- **GPS Proximity**: Incidents located within <= 500 m of registered river geometries receive positive verification weight.
- **In-App Camera & pHash**: 64-bit perceptual hash (pHash) calculated on ingestion. Duplicates are detected using Hamming distance <= 5 (`duplicate_phash_threshold: 5` in `config/standards.yaml`, ~7.8% bit difference), chosen to tolerate JPEG re-compression, resizing, and minor brightness shifts while avoiding false positives across distinct river scenes.
- **Corroboration**: Spatial clustering (<= 1.0 km) of citizen reports within 72 hours boosts confidence to HIGH.

## 3. Impact & Metric Estimation
- **Discharge Stopped (kL/day)**: Approximated based on standardized drain outfall capacity and municipal storm drain average flow models.
- **Downstream Population Benefitted**: Estimated from ward-level census aggregation within 10 km downstream buffer.
- *All estimated figures are explicitly labeled as estimates in UI per domain rules.*
