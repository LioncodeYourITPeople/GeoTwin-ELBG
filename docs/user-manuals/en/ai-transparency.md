# AI transparency

GeoTwin uses artificial intelligence to help municipalities understand air quality and compare policy options. This page explains what that means in plain language.

## What AI does in GeoTwin

| Feature | What you see | Model role |
| --- | --- | --- |
| **Forecasts** | Short-term pollution outlooks | LSTM forecasting (advisory) |
| **Health risk scores** | Risk classification / red zones | Random Forest (advisory) |
| **What-if scenarios** | Estimated impact of interventions | Scenario engine using ML outputs |
| **Sensitivity analysis** | Ranked policy levers | Statistical / ML-assisted ranking |
| **Proposals** | Suggested actions for review | Packaged AI advice for humans |

All of these outputs are **advisory**. They do not automatically change municipal policy, issue fines, or grant/deny rights.

## How we tell you it is AI

Under the EU AI Act (Regulation 2024/1689), GeoTwin is treated as a **limited-risk** system for transparency. You will see:

- A one-time **AI disclosure** when you first use the dashboard
- A persistent **AI notice** on ML, map, scenarios, sensitivity, analytics, and proposals pages
- Per-proposal **transparency metadata** (model versions, confidence, human-oversight reminder)

## Limitations

- Estimates are statistical — not physical simulations of every street
- Confidence can be medium or low when input data are sparse
- Explainability via SHAP feature attribution is available on risk-alert proposals (TreeExplainer for Random Forest, GradientExplainer for LSTM)
- Bias and fairness across neighbourhoods are assessed automatically via `ml assess-fairness` (geographic, demographic-context, and vulnerability coverage diagnostics); see [Fairness Assessment](../../ml/Fairness.md)

## Human review

AI proposals must be **approved, adapted, or rejected** by an authorised municipal operator before any operational action. The audit trail records who decided and why.

## Your questions

- Technical: use **System health** or contact your GeoTwin coordinator  
- Privacy: see [Data and privacy](data-and-privacy.md) or your municipality’s DPO  
- Project ethics: [Ethics Impact Assessment](../../Ethics-Impact-Assessment.md) and [PD1](../../PD1-Data-Management-Plan.md)
