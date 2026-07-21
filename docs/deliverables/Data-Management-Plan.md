# Data Management Plan — GeoTwin LDT

**Project:** GeoTwin — Local Digital Twin (LDT4SSC, 101226211)  
**Deliverable:** PD1  
**Version:** 1.1  
**Status:** Pilot operation  

> **Canonical PD1 document:** [PD1-Data-Management-Plan.md](PD1-Data-Management-Plan.md)  
> **Legal templates:** [legal/](../legal/) (DPA, DSA, DGB ToR, RoPA, incident playbook)  
> **Evidence:** [compliance/evidence/](../compliance/evidence/)

---

## 1. Purpose

This Data Management Plan (DMP) summarizes how the GeoTwin platform collects, processes, stores, shares, and retains data. The formal PD1 package (classification, DSA/DPA, DGB) lives in the documents linked above. It ensures compliance with:

- **GDPR** (Regulation 2016/679) — personal data protection
- **EU AI Act** (Regulation 2024/1689) — transparency for AI-generated content
- **PD1 project requirements** — Data Management Plan & Ethics

---

## 2. Data Categories

| Category | Examples | Sensitivity | GDPR Scope |
|---|---|---|---|
| **Environmental** | Air quality (PM2.5, NO₂), weather, satellite composites | Non-personal | No |
| **Geographic** | Municipal boundaries, land use, points of interest | Non-personal | No |
| **Operational** | User actions, scenario runs, proposal approvals | Pseudonymized | Yes (audit) |
| **Personal** | Account name, email, role | Personal | Yes |
| **ML outputs** | Forecasts, risk scores, proposals | Non-personal (AI-generated) | EU AI Act |

---

## 3. Legal Basis for Processing

| Processing Activity | Legal Basis (GDPR Art. 6) | Justification |
|---|---|---|
| User authentication & RBAC | Art. 6(1)(e) — public interest | Necessary for platform access control |
| Audit logging (proposals, data sharing) | Art. 6(1)(e) — public interest | Required for accountability and transparency |
| AI-generated advisory proposals | Art. 6(1)(e) — public interest | Environmental health risk forecasting for municipalities |
| Data sharing across pilots | Art. 6(1)(e) — public interest | Cross-border cooperation under LDT4SSC |

**Special categories (Art. 9):** Not processed. No health data, no biometric data, no political opinions.

---

## 4. Data Minimization

- **Personal data stored:** Only `sub` (Keycloak UUID), `username`, `email`, `name`, `roles`
- **Audit logs:** User names are pseudonymized (SHA-256 hash) — only pseudonym identifiers are stored in `proposal_audit_events`, `data_share_audit_events`, `proposal_comments`
- **No tracking cookies:** Only session cookies for Keycloak authentication
- **No analytics:** No third-party tracking or analytics tools

---

## 5. Data Retention

| Data Type | Retention Period | Justification |
|---|---|---|
| Environmental observations | Indefinite (TimescaleDB) | Long-term trend analysis, regulatory compliance |
| Proposals & audit events | Indefinite (anonymized on user deletion) | Accountability, audit trail |
| Data share grants | 90 days (time-boxed, auto-revoked) | Cross-border data access control |
| ML models & datasets | Project lifetime | Reproducibility, model governance |
| Backups (Postgres) | 7 daily + 4 weekly + 3 monthly | Disaster recovery |
| Backups (Garage/S3) | 30 daily + 3 monthly | Object storage DR |
| Backups (Keycloak) | 30 daily exports | User recovery |

---

## 6. Data Sharing

### 6.1 Cross-Pilot Sharing

- **Mechanism:** ODRL policy-based access control
- **Access tiers:** Open, Restricted, Confidential
- **Workflow:** Request → Approve/Reject → Time-boxed grant → Access → Revoke → Audit
- **Legal basis:** Public interest (Art. 6(1)(e)), cross-border cooperation

### 6.2 External Sharing

No personal data is shared with external parties. Environmental data is published as open data via the DCAT-AP catalog.

---

## 7. Technical Security Measures

| Measure | Implementation |
|---|---|
| **Encryption in transit** | TLS (HTTPS) via reverse proxy |
| **Authentication** | Keycloak OIDC, JWT tokens |
| **Authorization** | RBAC (admin, municipal-employee, researcher) + pilot scoping |
| **Audit logging** | Structured HTTP access logs, append-only audit event tables |
| **Pseudonymization** | SHA-256 deterministic hash for display names in audit logs |
| **Data isolation** | Pilot-scoped access (Nestos, Sandanski) |
| **Backup encryption** | Encrypted backups for secrets (category D) |

---

## 8. Data Subject Rights

| Right | Implementation |
|---|---|
| **Access (Art. 15)** | `GET /api/me/data` — returns all personal data |
| **Portability (Art. 20)** | `GET /api/me/export` — JSON export |
| **Erasure (Art. 17)** | `DELETE /api/me` — anonymizes all PII |
| **Rectification** | Via Keycloak account management |

---

## 9. AI Transparency (EU AI Act)

- **Classification:** Limited Risk
- **System role:** Advisory only — no automated decisions
- **Human oversight:** All AI proposals require human approval before action
- **Transparency measures:**
  - Global AI disclosure banner on dashboard
  - Per-proposal transparency metadata (model versions, confidence, explainability)
  - Disclaimers in English and Greek
  - Link to EU AI Act documentation

---

## 10. Data Protection Impact Assessment (DPIA)

### 10.1 Scope

Processing of personal data (user accounts) and AI-generated advisory content for environmental health risk assessment.

### 10.2 Risk Assessment

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| Unauthorized access to personal data | Low | Medium | RBAC, OIDC, pilot scoping |
| AI output presented as fact | Low | High | Mandatory human review, disclaimers |
| Cross-border data leakage | Low | High | ODRL policies, time-boxed grants, audit trail |
| Data retention beyond necessity | Medium | Medium | Automated purge, retention policies |
| Re-identification from audit logs | Low | Medium | Pseudonymization of display names |

### 10.3 Residual Risk

**Low.** The platform processes minimal personal data, uses pseudonymization for audit logs, and requires human oversight for all AI outputs.

---

## 11. Responsibilities

| Role | Responsibility |
|---|---|
| **Municipal DPO** | Data subject rights, local legal compliance |
| **GeoTwin Coordinator** | Platform operation, user management |
| **Project Team** | Technical implementation, DMP maintenance |

---

## 12. Review Schedule

This DMP is reviewed:
- At each major release
- When new data types are introduced
- When processing activities change
- Annually during pilot operation
