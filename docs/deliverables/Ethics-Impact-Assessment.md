# Ethics Impact Assessment — GeoTwin LDT

**Project:** GeoTwin — Local Digital Twin (LDT4SSC, 101226211)  
**Version:** 1.0  
**Status:** Initial (pilot operation)

---

## 1. Purpose

This Ethics Impact Assessment evaluates the ethical implications of the GeoTwin platform, which uses AI models for environmental health risk forecasting and policy scenario analysis. It aligns with:

- **EU AI Act** (Regulation 2024/1689)
- **EU Ethics Guidelines for Trustworthy AI** (HLEG)
- **PD1 project requirements**

---

## 2. AI System Classification

| Attribute | Value |
|---|---|
| **EU AI Act risk level** | Limited Risk (Art. 50 — transparency obligations) |
| **System role** | Advisory — no automated decision-making |
| **Human oversight** | Mandatory — all AI outputs require human approval |
| **Use case** | Environmental health risk forecasting, policy scenario analysis |

---

## 3. Fundamental Rights Impact

### 3.1 Right to Non-Discrimination

- **Risk:** AI models could produce biased risk assessments across pilot municipalities
- **Mitigation:**
  - Models trained on open Copernicus/Sentinel data (no demographic bias)
  - Sensitivity analysis to identify factor influence
  - Human review of all proposals before action
  - Cross-border validation (Nestos + Sandanski)

### 3.2 Right to Privacy

- **Risk:** Personal data processing for user accounts
- **Mitigation:**
  - Minimal personal data (name, email, role only)
  - Pseudonymization in audit logs
  - No profiling, no behavioral tracking
  - No special category data (Art. 9)

### 3.3 Right to Information

- **Risk:** Users may not understand AI-generated content
- **Mitigation:**
  - Global AI disclosure banner
  - Per-proposal transparency metadata
  - Disclaimers in English and Greek
  - Plain-language user manuals

---

## 4. Ethical Principles Assessment

| Principle | Assessment | Status |
|---|---|---|
| **Human agency** | All AI outputs are advisory; humans decide | Compliant |
| **Technical robustness** | LSTM + Random Forest models with validation metrics | Compliant |
| **Privacy & data governance** | GDPR compliance, pseudonymization, minimal data | Compliant |
| **Transparency** | AI disclosure, disclaimers, explainability (SHAP) | Compliant |
| **Diversity & non-discrimination** | Open data sources, cross-border validation; automated fairness assessment | Compliant |
| **Social & environmental well-being** | Environmental health monitoring for public good | Compliant |
| **Accountability** | Audit trails, human oversight, DMP | Compliant |

---

## 5. AI Transparency Measures

### 5.1 Dashboard-Level Disclosure

- Persistent AI disclosure banner on all pages
- Explains that some results are AI-generated and advisory-only

### 5.2 Proposal-Level Transparency

Each AI proposal includes:
- **System role:** "advisory"
- **Risk classification:** "limited_risk"
- **Model versions:** LSTM and RF model identifiers
- **Confidence level:** High/Medium/Low with confidence intervals
- **Explainability:** SHAP feature attribution method
- **Disclaimers:** English and Greek
- **Regulation reference:** EU AI Act

### 5.3 Human-in-the-Loop

- Proposals go through: Created → Pending Review → Under Review → Approved/Adapted/Rejected
- All transitions logged in append-only audit trail
- Decision rationale required for approval/rejection

---

## 6. Bias Monitoring

| Bias Type | Monitoring Approach |
|---|---|
| **Geographic bias** | Cross-pilot validation (Nestos, Sandanski); automated fairness report (`ml assess-fairness`) with per-pilot F1 disparity flags |
| **Temporal bias** | Seasonal model retraining (weekly) |
| **Feature bias** | SHAP explainability, sensitivity analysis |
| **Data bias** | Open data sources (Copernicus, EEA, OSM) |
| **Demographic-context bias** | Aggregate Eurostat elderly/children share bins; risk-label rate comparison across bins (no individual profiling) |
| **Vulnerability coverage** | Facility-type and pilot-level coverage rates for alerts and high-risk zones |

Fairness assessment report: `artifacts/fairness/fairness_report.json`; method documentation: `docs/ml/Fairness.md`.

---

## 7. Stakeholder Consultation

| Stakeholder | Consultation |
|---|---|
| Municipal staff (Nestos, Sandanski) | User requirements, pilot operation |
| Municipal DPOs | Data protection measures |
| Project consortium | Technical architecture, ethics review |
| Citizens (indirect) | Environmental health data as public good |

---

## 8. Conclusion

The GeoTwin platform presents **low ethical risk** due to:
1. Advisory-only AI with mandatory human oversight
2. Minimal personal data processing
3. Comprehensive transparency measures
4. Open data sources with no demographic profiling
5. Cross-border validation reducing geographic bias

**Recommendation:** Proceed with pilot operation under current ethical safeguards. Review annually or when processing activities change.
