# Data Processing Agreement (DPA) — Template

**Status:** Template for municipal legal sign-off  
**Regulation:** GDPR Art. 28  
**Project:** GeoTwin LDT (101226211)

> Replace all `{{PLACEHOLDER}}` values before signature. This template is not a signed contract.

---

## Parties

| Role | Legal name | Registered address | Contact / DPO |
| --- | --- | --- | --- |
| **Controller** | {{CONTROLLER_LEGAL_NAME}} | {{CONTROLLER_ADDRESS}} | {{CONTROLLER_DPO_EMAIL}} |
| **Processor** | {{PROCESSOR_LEGAL_NAME}} | {{PROCESSOR_ADDRESS}} | {{PROCESSOR_CONTACT_EMAIL}} |

**Effective date:** {{EFFECTIVE_DATE}}  
**Term:** {{TERM_END_DATE}} or until terminated under §12

---

## 1. Subject matter and duration

The Processor provides hosting, operation, and maintenance of the GeoTwin Local Digital Twin platform for the Controller’s public-task environmental decision support, for the duration of the Agreement.

## 2. Nature and purpose of processing

| Item | Description |
| --- | --- |
| Purpose | Authentication, RBAC, audit logging, AI advisory workflows, cross-pilot sharing under ODRL |
| Categories of data subjects | Municipal staff, researchers, administrators |
| Categories of personal data | Keycloak identifiers (`sub`), username, email, name, roles, IP (pseudonymized in logs) |
| Special categories (Art. 9) | None |

## 3. Instructions

The Processor processes personal data only on documented instructions from the Controller, including this DPA and the GeoTwin [PD1](../deliverables/PD1-Data-Management-Plan.md), unless required by Union or Member State law.

## 4. Confidentiality

Persons authorized to process personal data are bound by confidentiality obligations.

## 5. Security (Art. 32)

Technical and organisational measures include: TLS in transit, access control (OIDC/RBAC), audit logging, pseudonymization of audit identifiers, encrypted backups for secrets, and retention enforcement as described in PD1 and Backup-Retention-DR.

## 6. Sub-processors

| Sub-processor | Service | Location |
| --- | --- | --- |
| {{SUBPROCESSOR_CLOUD_NAME}} | Infrastructure / VMs | {{SUBPROCESSOR_REGION}} (EEA) |

The Processor shall notify the Controller of intended changes to sub-processors with {{SUBPROCESSOR_NOTICE_DAYS}} days’ notice.

## 7. Data-subject rights assistance

The Processor assists the Controller with requests under GDPR Arts. 15–22 via platform endpoints (`/api/privacy/me/*`, `/api/me/*`) and operational support.

## 8. Breach notification

The Processor notifies the Controller without undue delay and no later than **{{BREACH_NOTICE_HOURS}} hours** after becoming aware of a personal-data breach, following the [incident-response playbook](incident-response-playbook.md).

## 9. Deletion and return

On termination, the Processor deletes or returns personal data within **{{DELETION_DAYS}} days**, except where retention is required by law. Audit records may be retained in anonymized form.

## 10. Audits

The Controller may request reasonable evidence of compliance (logs, RoPA extract, DGB checklist) not more than once per calendar year unless a breach or supervisory authority request requires more.

## 11. International transfers

Personal data remain in the EEA unless the Controller instructs otherwise and an appropriate transfer mechanism is documented.

## 12. Termination

Either party may terminate for material breach not cured within {{CURE_DAYS}} days of written notice.

---

## Signatures

| | Controller | Processor |
| --- | --- | --- |
| Name | {{CONTROLLER_SIGNATORY_NAME}} | {{PROCESSOR_SIGNATORY_NAME}} |
| Title | {{CONTROLLER_SIGNATORY_TITLE}} | {{PROCESSOR_SIGNATORY_TITLE}} |
| Date | {{CONTROLLER_SIGN_DATE}} | {{PROCESSOR_SIGN_DATE}} |
| Signature | ________________ | ________________ |
