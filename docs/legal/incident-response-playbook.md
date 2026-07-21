# Personal Data & Security Incident Response Playbook

**Project:** GeoTwin LDT (101226211)  
**Related:** [PD1](../deliverables/PD1-Data-Management-Plan.md), DPA breach clause, DGB ToR

---

## 1. Scope

Applies to suspected or confirmed:

- Unauthorized access to GeoTwin personal data or restricted municipal datasets  
- Loss, alteration, or disclosure of Keycloak account data, audit logs, or share grants  
- Misconfiguration exposing restricted API distributions  
- AI-system integrity incidents that could mislead operators (secondary: notify DGB)

---

## 2. Severity

| Level | Examples | Notify DPO / DGB | Notify supervisory authority |
| --- | --- | --- | --- |
| **P1 Critical** | Active breach, mass PII exposure | Immediate | Within 72h if GDPR Art. 33 applies |
| **P2 High** | Restricted data exposed to wrong pilot | < 4h | Assess with DPO |
| **P3 Medium** | Single-account compromise contained | < 24h | Usually not |
| **P4 Low** | Failed intrusion, no data access | Next business day | No |

---

## 3. Response steps

### Detect & triage (0–1 h)

1. Capture alerts (access audit anomalies, admin reports, health monitoring).  
2. Assign incident lead: {{INCIDENT_LEAD_ROLE}}.  
3. Preserve evidence: do not wipe logs; export relevant `security_audit_events` / app logs.  

### Contain (1–4 h)

1. Revoke compromised sessions / rotate secrets (`AUDIT_PEPPER`, DB, Garage keys as needed).  
2. Disable affected API routes or share grants.  
3. Isolate pilot scope if cross-pilot leakage suspected.  

### Assess (same day)

1. Categories of data subjects and personal data affected.  
2. Likelihood of risk to rights and freedoms.  
3. Document in incident log: `docs/compliance/evidence/incidents/{{YYYY-MM-DD}}-{{ID}}.md` (create when needed).  

### Notify

| Audience | When |
| --- | --- |
| Controller DPO | Per DPA (default ≤ 24–72 h) |
| DGB Chair | P1/P2 immediately |
| Affected users | If high risk (Art. 34) |
| Supervisory authority | Art. 33 within 72 h when required |

### Eradicate & recover

1. Patch root cause; restore from clean backups if needed (Backup-Retention-DR).  
2. Re-enable services after verification.  

### Post-incident (≤ 14 days)

1. Lessons-learned report to DGB.  
2. Update PD1 / RoPA / playbook if controls change.  

---

## 4. Contacts (fill at adoption)

| Role | Name | Phone / Email |
| --- | --- | --- |
| Incident lead | {{INCIDENT_LEAD_NAME}} | {{INCIDENT_LEAD_CONTACT}} |
| Nestos DPO | {{NESTOS_DPO}} | {{NESTOS_DPO_CONTACT}} |
| Sandanski DPO | {{SANDANSKI_DPO}} | {{SANDANSKI_DPO_CONTACT}} |
| Platform on-call | {{ONCALL_CONTACT}} | {{ONCALL_CONTACT}} |

---

## 5. Evidence checklist

- [ ] Timeline of detection and containment  
- [ ] Access audit export (hashed actors)  
- [ ] List of affected records / grants  
- [ ] Notification copies  
- [ ] Remediation PR / ticket links  
