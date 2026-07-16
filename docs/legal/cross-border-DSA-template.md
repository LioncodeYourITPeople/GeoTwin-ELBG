# Cross-Border Data Sharing Agreement (DSA) — Template

**Status:** Template for Nestos ↔ Sandanski (and future pilots) legal sign-off  
**Project:** GeoTwin LDT (101226211)  
**Related:** ODRL policies in `catalog/policies/`, sharing workflow in `sharing/`

> Replace all `{{PLACEHOLDER}}` values before signature.

---

## Parties

| Role | Organisation | Pilot ID | Contact |
| --- | --- | --- | --- |
| **Provider** | {{PROVIDER_ORG_NAME}} | {{PROVIDER_PILOT_ID}} | {{PROVIDER_CONTACT_EMAIL}} |
| **Consumer** | {{CONSUMER_ORG_NAME}} | {{CONSUMER_PILOT_ID}} | {{CONSUMER_CONTACT_EMAIL}} |

**Effective date:** {{EFFECTIVE_DATE}}  
**Governing law:** {{GOVERNING_LAW}}  
**Supervisory authority:** {{SUPERVISORY_AUTHORITY}}

---

## 1. Purpose

Cross-border cooperation for environmental monitoring, risk forecasting, and municipal decision support under the LDT4SSC GeoTwin project. Shared data supports public interest (GDPR Art. 6(1)(e)).

## 2. Datasets in scope

| Dataset ID | Access level | Policy ID | Max grant duration |
| --- | --- | --- | --- |
| {{DATASET_ID_1}} | restricted | {{POLICY_ID}} | {{MAX_GRANT_DAYS}} days |
| {{DATASET_ID_2}} | {{ACCESS_LEVEL}} | {{POLICY_ID}} | {{MAX_GRANT_DAYS}} days |

Exact technical access is mediated by GeoTwin ODRL share requests and grants; this DSA provides the legal framework for those grants.

## 3. Permitted uses

- Research and municipal operational analysis within the GeoTwin pilots
- Aggregation and visualisation in GeoTwin dashboards under granted scope
- Publication of **non-personal**, aggregated open outputs where licenses allow

**Prohibited:** re-identification attempts; onward transfer to third parties without a new DSA; use for automated decisions producing legal effects on individuals.

## 4. Technical controls

1. Authenticated access (Keycloak) with pilot scoping  
2. ODRL policy evaluation before distribution endpoints serve data  
3. Time-boxed grants with automatic expiry/revocation  
4. Append-only audit of share requests, decisions, and access  

## 5. Retention and return

Consumer retains shared extracts only for the grant period plus {{POST_GRANT_RETENTION_DAYS}} days for audit, then deletes or anonymizes copies outside GeoTwin system-of-record retention.

## 6. Breach and incident response

Parties follow [incident-response-playbook.md](incident-response-playbook.md) and notify each other within {{BREACH_NOTICE_HOURS}} hours of a suspected breach affecting shared data.

## 7. Liability and IP

{{LIABILITY_CLAUSE}}  
Background IP remains with the originating party. Foreground project IP follows the consortium agreement {{CONSORTIUM_AGREEMENT_REF}}.

## 8. Term and termination

Term ends on {{TERM_END_DATE}} or upon written notice of {{NOTICE_DAYS}} days. Surviving clauses: confidentiality, audit, liability.

---

## Signatures

| | Provider | Consumer |
| --- | --- | --- |
| Name | {{PROVIDER_SIGNATORY}} | {{CONSUMER_SIGNATORY}} |
| Date | {{PROVIDER_SIGN_DATE}} | {{CONSUMER_SIGN_DATE}} |
| Signature | ________________ | ________________ |
