# GeoTwin-ELBG: Συμπληρωματικές απαντήσεις για κενά PD3 / Rq14

Έγγραφο συντονισμού κοινοπραξίας (Ελληνικά, με αγγλική τεχνική ορολογία όπου είναι κοινή πρακτική στο LDT4SSC). Τεκμηριώνει αποφάσεις για το PD3 και τις απαιτήσεις του προγράμματος.

**Ανοιχτός κώδικας:** [https://github.com/LioncodeYourITPeople/GeoTwin-ELBG](https://github.com/LioncodeYourITPeople/GeoTwin-ELBG)

**Hosting:** Η παραγωγική υποδομή (και τα σχέδια PD3) στο **Hetzner Cloud (EE)**, Docker Compose / VM, ίδια stack. Τα δεδομένα παραμένουν σε data centres ΕΕ (συμμόρφωση GDPR).

---

## 1. MLflow: χρησιμοποιείται τελικά;

**Τρέχουσα κατάσταση:** Όχι ως MLflow server. Στο PD1 είχαμε σχεδιάσει MLflow· στην υλοποίηση το αντικαταστήσαμε με **custom model registry** (εκδόσεις, stages, artifacts) και **model cards** στον **DCAT-AP catalog**.

**Για το PD3:** Να γράψουμε «custom MLOps registry (MLflow-compatible concept)» και όχι «MLflow server».

**Για το ΑΠΘ:** Το MLflow **μπορεί να προστεθεί** αν το θεωρούν πιο βολικό για τα δικά τους πειράματα· δεν είναι προαπαιτούμενο για τη λειτουργία του πιλότου.

---

## 2. Alerts με email

**Απαίτηση δήμων:** Ναι, και οι δύο δήμοι ζήτησαν email εκτός από in-app / dashboard.

**Τρέχουσα κατάσταση:**

- **Υλοποιημένο:** alerts από inference, governance proposals, in-app notifications· προαιρετικό email layer (απενεργοποιημένο by default στο pilot deploy).
- **Όχι ενεργό end-to-end:** production SMTP / email δεν είναι ρυθμισμένο.

**Για το PD3:** «Υποστηρίζεται email· προγραμματισμένη ενεργοποίηση SMTP σε production / UAT με τους δήμους.»

---

## 3. Garage αντί MinIO

**Ναι.** Object storage (COG, sidecars, uploads, STAC metadata) γίνεται σε **Garage** (S3-compatible, AGPL), όχι MinIO.

---

## 4. Σύντομοι ορισμοί (μία φράση το καθένα)

| Όρος | Ορισμός |
| --- | --- |
| **Nestos IoT / e-Nestos** | Υπάρχουσα δημοτική πλατφόρμα (αισθητήρες, citizen app), **optional** μελλοντική πηγή, όχι στο κρίσιμο KPI path (Copernicus-first). |
| **SALib** | Βιβλιοθήκη Python (MIT) για **sensitivity analysis** στην Service 2 (what-if / policy levers), όχι CFD προσομοίωση. |

---

## 5. Σχέδια (Rq14)

Τα παρακάτω Mermaid blocks είναι η πηγή· εξαγωγή PNG για το αγγλικό PD3. **Κάθε διάγραμμα δείχνει ρητά και τις δύο παράλληλες ροές** (Nestos GR και Sandanski BG), ακόμη κι όταν τα βήματα είναι ίδια στη λογική.

### 5.1 Deployment

- **Μία κοινή codebase**, δύο **pilot cases**: `nestos`, `sandanski`.
- **Ανά instance (ή κοινό cluster με ξεχωριστά Keycloak realms):** Docker Compose: Postgres/TimescaleDB, Garage, Scorpio, Keycloak, FastAPI REST, scheduled ingestion, async jobs worker, Next.js dashboard.
- **Εξωτερικές πηγές (EE):** Copernicus CAMS, Copernicus Data Space (openEO/Sentinel), EEA, OpenStreetMap, Eurostat, δημοτικά GIS vulnerability.
- **Cross-border:** Scorpio subscriptions, DCAT-AP catalog, LDES, **in-process ODRL dataspace**.

```mermaid
flowchart TB
  subgraph Deploy [GeoTwin deployment Hetzner EU cloud]
    subgraph Fed [Federation]
      direction LR
      CAT[DCAT-AP] --- LDES --- DS[ODRL]
    end

    subgraph Pilots [Pilot instances]
      direction LR

      subgraph Lane_Nestos [Nestos GR]
        direction TB
        SRC_N[EU data and Nestos GIS]
        CRON_N[Ingest]
        CORE_N[Scorpio TimescaleDB Garage]
        ML_N[ML nestos]
        APP_N[REST API and Dashboard]
        SRC_N --> CRON_N --> CORE_N --> ML_N --> APP_N
      end

      subgraph Lane_Sandanski [Sandanski BG]
        direction TB
        SRC_S[EU data and Sandanski GIS]
        CRON_S[Ingest]
        CORE_S[Scorpio TimescaleDB Garage]
        ML_S[ML sandanski]
        APP_S[REST API and Dashboard]
        SRC_S --> CRON_S --> CORE_S --> ML_S --> APP_S
      end
    end

    JW[Jobs worker] --> CORE_N
    JW --> CORE_S
    CORE_N -. cross-border subscriptions .- CORE_S
    APP_N --> CAT
    APP_S --> CAT
    APP_N -. ODRL .- DS
    APP_S -. ODRL .- DS
  end
```

### 5.2 Data flow: Service 1 (environmental health risk → alert)

| Βήμα | Τι γίνεται |
| --- | --- |
| 1 | Scheduled Bonobo pipelines: CAMS, Sentinel, EEA, OSM, boundaries → NGSI-LD entities |
| 2 | Historization στο TimescaleDB + rasters/sidecars στο Garage |
| 3 | Build training dataset → εκπαίδευση LSTM + Random Forest (model registry) |
| 4 | Daily inference: πρόβλεψη 48–72h + risk scoring |
| 5 | Publish `AirQualityObserved` (extensions: forecast flags, horizons, dataSource) στο Scorpio |
| 6 | Threshold checks → risk alerts → proposals (human-in-the-loop) → dashboard (+ email όταν ενεργό) |

```mermaid
flowchart TB
  E1[Shared EU inputs]

  subgraph S1_Pilots [Service 1 environmental health risk]
    direction LR

    subgraph Lane_Nestos_S1 [Nestos GR]
      direction TB
      N1[Ingest] --> N2[NGSI-LD and POIs]
      N2 --> N3[Persist]
      N3 --> N4[Dataset]
      N4 --> N5[LSTM and RF]
      N5 --> N6[Publish]
      N6 --> N7[Alerts]
      N7 --> N8[Dashboard]
    end

    subgraph Lane_Sandanski_S1 [Sandanski BG]
      direction TB
      S1[Ingest] --> S2[NGSI-LD and POIs]
      S2 --> S3[Persist]
      S3 --> S4[Dataset]
      S4 --> S5[LSTM and RF]
      S5 --> S6[Publish]
      S6 --> S7[Alerts]
      S7 --> S8[Dashboard]
    end
  end

  E1 --> N1
  E1 --> S1
  N6 -. cross-border alerts .- S6
```

### 5.3 Data flow: Service 2 (what-if / sensitivity)

| Βήμα | Τι γίνεται |
| --- | --- |
| 1 | Ιστορικές χρονοσειρές από database (CAMS/Sentinel) |
| 2 | Ο χρήστης ορίζει scenario στο dashboard (MapLibre) |
| 3 | Async job: sensitivity analysis (SALib) |
| 4 | Αποτελέσματα μέσω REST API + governance proposals, **χωρίς** αυτόματη εκτέλεση policy |

```mermaid
flowchart TB
  H1[Shared historized time series]

  subgraph S2_Pilots [Service 2 what-if sensitivity]
    direction LR

    subgraph Lane_Nestos_S2 [Nestos GR]
      direction TB
      N1[Scenario UI] --> N2[Levers]
      N2 --> N3[Async job]
      N3 --> N4[SALib]
      N4 --> N5[REST map]
      N5 --> N6[Proposal]
      N6 --> N7[Decision]
    end

    subgraph Lane_Sandanski_S2 [Sandanski BG]
      direction TB
      S1[Scenario UI] --> S2[Levers]
      S2 --> S3[Async job]
      S3 --> S4[SALib]
      S4 --> S5[REST map]
      S5 --> S6[Proposal]
      S6 --> S7[Decision]
    end
  end

  H1 --> N1
  H1 --> S1
```

---

## 6. Πίνακας επτά επιπέδων LDT (εργαλεία, άδειες, τι αλλάζει ο δήμος)

Ευθυγράμμιση με το LDT4SSC seven-layer blueprint: **πραγματική** υλοποίηση (χωρίς MLflow server, χωρίς GeoServer· map layers μέσω native REST / PostGIS).

| Επίπεδο LDT | Ρόλος στο GeoTwin-ELBG | Κύρια εργαλεία | Άδεια (FOSS) | Τι μπορεί να αλλάξει **μόνος του ο δήμος** (χωρίς custom development) |
| --- | --- | --- | --- | --- |
| 1: Data sources | Copernicus, EEA, OSM, municipal GIS | External APIs + αρχεία δήμου | CC BY κ.λπ. (ανά πηγή) | Upload / ενημέρωση **vulnerability POIs**, τοπικών catalog metadata |
| 2: Data acquisition | ETL, scheduling | Bonobo pipelines, host cron | Apache-2.0 | Όχι pipelines· **παράδοση αρχείων** στον data steward |
| 3: Knowledge | ML, geo analytics, history | PyTorch LSTM, scikit-learn RF, PostGIS, SALib | Apache-2.0 / BSD / MIT | Όχι training· **approve / reject** AI proposals στο dashboard |
| 4: Interoperability | NGSI-LD, catalog, sharing | Scorpio, DCAT-AP, LDES, ODRL dataspace | BSD-3 / MIT | **Αίτηση / έγκριση** cross-border sharing (ODRL workflow) |
| 5: Services | Forecast, risk, scenarios, REST | FastAPI, ML jobs | MIT | Χρήση με ρόλους Keycloak· alert tuning κατόπιν συμφωνίας |
| 6: Orchestration | Deploy, ops | Docker Compose, Postgres, Garage, Keycloak | Mixed FOSS (ανά component) | Όχι· **LIONCODE / DevOps** |
| 7: Visualisation | Dashboard, map | Next.js, MapLibre GL | MIT / BSD-3 | UI γλώσσες (i18n), χρήστες στο realm του δήμου |

**FOSS inventory:** ξεχωριστή λίστα open-source components και licenses για το PD3 / MIMs (συνημμένο ή annex του παραδοτέου).

---

## 7. Model cards (σύνοψη ~½ σελίδα έκαστο)

Οι πλήρεις κάρτες είναι διαθέσιμες μέσω **catalog API** (dataset records `geotwin-model-card-lstm`, `geotwin-model-card-rf-risk`).

### 7.1 LSTM: air quality forecast

| Θέμα | Περιεχόμενο |
| --- | --- |
| **Τι κάνει** | Encoder–decoder LSTM· πρόβλεψη **PM2.5 / NO2** 48–72 ώρες (6h steps). |
| **Inputs** | Historized `AirQualityObserved` + weather / context covariates από unified training dataset. |
| **Training** | Copernicus/CAMS time series, train/val/test ανά pilot case· production version στο model registry. |
| **Metrics** | RMSE/MAE στα 48h / 72h horizons· επικύρωση vs EEA (LabGeo)· rolling backtest. |
| **Limitations** | Εξαρτάται από downscaling και πλήρες history· όχι ιατρική διάγνωση· **human-in-the-loop** για ενέργειες. |
| **Explainability** | SHAP (όπου διαθέσιμο στο model card). |

### 7.2 Random Forest: environmental health risk

| Θέμα | Περιεχόμενο |
| --- | --- |
| **Τι κάνει** | Classification **low / moderate / high** risk ανά περιοχή και vulnerability overlay. |
| **Inputs** | Environmental covariates, Eurostat demographics· όχι τρέχουσες τιμές ρύπων ως features (anti-leakage). |
| **Training** | Rule-based labels (PM2.5/NO2 thresholds + vulnerable population rules)· επανεκπαίδευση σε schedule. |
| **Metrics** | Accuracy, precision/recall/F1, confusion matrix· fairness assessment (LabGeo). |
| **Limitations** | Environmental proxy, όχι clinical outcome· coverage = completeness vulnerability POIs. |
| **Explainability** | SHAP TreeExplainer. |

---

## 8. Data models (entities, storage, publication)

### 8.1 Βασικές οντότητες NGSI-LD (FIWARE Smart Data Models + GeoTwin extensions)

| Entity type | Χρήση |
| --- | --- |
| **AirQualityObserved** | CAMS/EEA observations, **LSTM forecasts**, **RF risk level**, active alerts |
| **WeatherObserved** | Meteorological covariates |
| **PointOfInterest** | Schools, hospitals, care homes, `vulnerabilityScore` |

Επιπλέον GeoTwin attributes: `pilotCase`, `dataSource`, `isForecast`, `forecastHorizonHours`, `facilityType`.

### 8.2 Τι προσΘέσαμε

- Extension namespace GeoTwin για pilot-specific metadata.
- Schema validation στις οντότητες broker.
- Model cards ως catalog datasets.
- Provenance (W3C PROV-O) για traceability βασικών assets.

### 8.3 Πού αποθηκεύονται forecast και risk

| Output | Storage |
| --- | --- |
| **Τρέχουσα κατάσταση / API** | Scorpio (NGSI-LD entities) |
| **Ιστορικό time series** | TimescaleDB (broker historization) |
| **Model artifacts** | Model registry + versioned files |
| **Risk scores / red zones** | Structured files (parquet, GeoJSON) + map layers |
| **Rasters / COG** | Garage |

Forecast entities: `dataSource=forecast`, `isForecast=true`. Risk και alerts σε `AirQualityObserved` και σχετικά alert properties.

### 8.4 Public publication (στόχος)

| Τι | Πού |
| --- | --- |
| Κώδικας, IaC, τεκμηρίωση | GitHub + **LDT4SSC Assets Repository** |
| Open datasets / model card metadata | DCAT public distributions, LDES streams |
| Restricted municipal history | Μόνο με ODRL approval, όχι bulk open release |

---

## 9. ΑΠΘ: τέσσερις ερωτήσεις ναι/όχι

| # | Ερώτηση | Απάντηση | Σχόλιο |
| --- | --- | --- | --- |
| **α)** | Κατεβάζουν data και forecasts μέσω API; | **Ναι (by design)** / **Όχι ακόμη (operational)** | REST + catalog + open routes όπως στην πρόταση· **δεν υπάρχει production URL** εκτός dev/staging έργου. |
| **β)** | Σύνδεση από Colab / GCP / servers ΑΠΘ; | **Ναι, HTTPS + credentials** | **REST endpoints** και **DCAT catalog**· όχι dedicated VPN για Colab. Σύνδεση από όπου επιτρέπουν endpoints και Keycloak (ή service account κατόπιν συμφωνίας). |
| **γ)** | Συνεχίζουν με MLflow από τη μεριά τους; | **Ναι, δεν επηρεάζει το έργο** | Τα πειράματά τους· δεν εκθέτουμε MLflow server. Optional MLflow στο μέλλον αν συμφωνηθεί. |
| **δ)** | Τα production models μένουν στο δικό μας registry; | **Ναι (προς το παρόν)** | Production artifacts στο GeoTwin registry· **όχι public** μέχρι consortium policy / catalog publication. |

---

## 10. Τρίτος δήμος: requirements, χρόνος, κόστος, GitHub

### 10.1 Τεχνικά βήματα

1. Νέο pilot case (configuration, map extent, catalog entries).
2. Keycloak realm + municipal operator roles.
3. Ingestion για τη γεωγραφία (ίδια pipelines, νέα extent).
4. Municipal vulnerability POIs (GIS).
5. Training LSTM/RF στο split του δήμου (ή federated dataset).
6. DNS, TLS, backups, monitoring.
7. (Optional) ODRL sharing με άλλους δήμους.

**Εκτίμηση:** **4–8 εβδομάδες** MVP (ingestion + dashboard + inference)· **+2–4 εβδομάδες** UAT, email, production hardening.

### 10.2 Cloud cost (ενδεικτικά)

Ένα πλήρης GeoTwin stack σε 1 VM (8 vCPU, 16–32 GB RAM, 200+ GB SSD, Copernicus egress):

| Μοντέλο | Hetzner Cloud (ενδεικτικά) |
| --- | --- |
| **Ξεχωριστό VM ανά δήμο** | ~**25–55 €/μήνα** ανά δήμο |
| **Κοινό cluster, δύο realms** | ~**40–80 €/μήνα** + block storage |
| Backups / snapshots | +5–15 €/μήνα |

*Επιβεβαίωση με quote Hetzner την ημέρα deploy. Δεν περιλαμβάνουν domain, SMTP, support.*

### 10.3 GitHub

**https://github.com/LioncodeYourITPeople/GeoTwin-ELBG**

