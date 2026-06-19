# Πολιτικές Backup, Retention & Disaster Recovery

**Έργο:** GeoTwin — Τοπικό Ψηφιακό Δίδυμο (LDT4SSC, 101226211)  
**Έκδοση:** 1.0  
**Κατάσταση:** Αρχική πολιτική (ανάπτυξη & πιλοτική λειτουργία)

---

## 1. Σκοπός

Οι παρούσες πολιτικές ορίζουν πώς το GeoTwin **δημιουργεί αντίγραφα ασφαλείας**, **κρατά δεδομένα** και **ανακάμπτει** μετά από απώλεια δεδομένων ή διακοπή υπηρεσιών. Στόχος είναι η προστασία:

- δημοτικών και επιχειρησιακών δεδομένων (Postgres, αρχεία),
- γεωχωρικών και NGSI-LD οντοτήτων (Scorpio),
- ταυτότητας και πρόσβασης (Keycloak),
- αναπαραγωγιμότητας ρυθμίσεων (compose, realm import, `.env`).

Συμμορφώνονται με GDPR (ελαχιστοποίηση, κρυπτογράφηση αντιγράφων όπου χρειάζεται) και με τις απαιτήσεις του έργου για **Data Management Plan (PD1)**.

---

## 2. Ορισμοί

| Όρος | Ορισμός |
| --- | --- |
| **RPO** (Recovery Point Objective) | Μέγιστη αποδεκτή απώλεια δεδομένων — χρονικό διάστημα από το τελευταίο αντίγραφο. |
| **RTO** (Recovery Time Objective) | Μέγιστος χρόνος μέχρι την επαναφορά κρίσιμων υπηρεσιών. |
| **Backup** | Σημείο ανάκτησης (dump, snapshot, αντίγραφο αντικειμένων). |
| **Retention** | Διάρκεια διατήρησης αντιγράφων πριν την αυτόματη διαγραφή. |
| **DR** (Disaster Recovery) | Διαδικασίες επαναφοράς μετά από σοβαρή διακοπή (host, cluster, datacenter). |

### Στόχοι ανά περιβάλλον

| Περιβάλλον | RPO (στόχος) | RTO (στόχος) |
| --- | --- | --- |
| Τοπική ανάπτυξη | 24 h (χειροκίνητο backup) | 4 h |
| Πιλοτική λειτουργία (δήμοι) | 24 h | 8 h |
| Παραγωγή (IONOS / K8s) | 1 h (συνεχές / ημερήσιο) | 4 h |

---

## 3. Κατηγορίες δεδομένων

| Κατηγορία | Παραδείγματα | Κρίσιμοτητα | Backup |
| --- | --- | --- | --- |
| **A — Κρίσιμα** | Postgres `geotwin`, Scorpio PostGIS, Garage media, Keycloak users | Υψηλή | Ημερήσιο + offsite |
| **B — Ρυθμίσεις** | `docker-compose.yml`, realm JSON, Alembic, κώδικας | Μέτρια | Git + export |
| **C — Cache / ανανεώσιμα** | NGSI cache, Copernicus tiles, προσωρινά exports | Χαμηλή | Προαιρετικό· επαναφόρτωση από πηγή |
| **D — Μυστικά** | `.env`, Garage keys, JWT secrets | Υψηλή | Κρυπτογραφημένο backup· **όχι** σε Git |

---

## 4. Στοιχεία πλατφόρμας και πολιτική backup

### 4.1 Postgres — εφαρμογή (`geotwin-postgres`)

| Στοιχείο | Περιγραφή |
| --- | --- |
| **Τι** | ParadeDB + TimescaleDB, σχήμα εφαρμογής — μοντέλα, προβλέψεις, σενάρια |
| **Μέθοδος** | `pg_dump` (custom format `-Fc`) ή snapshot volume (παραγωγή) |
| **Συχνότητα** | Πιλοτικό: ημερήσια· Παραγωγή: κάθε 6–24 h + WAL (αν διαθέσιμο) |
| **Retention** | 7 ημερήσια, 4 εβδομαδιαία, 3 μηνιαία |
| **RPO** | ≤ 24 h (πιλοτικό) |

### 4.2 Postgres — Scorpio (`geotwin-scorpio-db`)

| Στοιχείο | Περιγραφή |
| --- | --- |
| **Τι** | NGSI-LD οντότητες, γεωχωρικά δεδομένα broker |
| **Μέθοδος** | Ξεχωριστό `pg_dump` (PostGIS) |
| **Συχνότητα** | Ίδια με κύριο Postgres |
| **Retention** | Ίδια κλιμακωτή πολιτική |
| **Σημείωση** | Αν τα δεδομένα αναπαράγονται από pipelines, RPO μπορεί να βασιστεί σε re-ingestion (κατηγορία C) για ορισμένα datasets |

### 4.3 Garage — αντικειμενική αποθήκευση

| Στοιχείο | Περιγραφή |
| --- | --- |
| **Τι** | Χάρτες, exports, media, reports (`geotwin-media`) |
| **Μέθοδος** | S3 sync (`aws s3 sync` προς endpoint Garage) ή snapshot volumes `garage_data` + `garage_meta` |
| **Συχνότητα** | Ημερήσια |
| **Retention** | 30 ημέρες rolling· μηνιαία για κρίσιμα assets |
| **Δημόσια URLs** | Μετά `make garage.setup`· το backup καλύπει τα raw objects |

### 4.4 Keycloak

| Στοιχείο | Περιγραφή |
| --- | --- |
| **Τι** | Χρήστες, ρόλοι, clients |
| **Μέθοδος** | (1) `docker/keycloak/import/geotwin-realm.json` στο Git — baseline· (2) περιοδικό realm export μέσω Admin API / `kc.sh export` σε παραγωγή |
| **Συχνότητα** | Config: κάθε αλλαγή (Git)· Users: ημερήσια export σε παραγωγή |
| **Retention** | 30 ημέρες exports· Git history για config |
| **Dev** | `make keycloak.reimport` για καθαρή επαναφορά realm |

### 4.5 Ρυθμίσεις & κώδικας

| Στοιχείο | Περιγραφή |
| --- | --- |
| **Τι** | Repo, `.env`, Docker images |
| **Μέθοδος** | Git· `.env` σε κρυπτογραφημένο backup (π.χ. age/sops) |
| **Retention** | Git: αόριστο· secrets backup: 90 ημέρες |

### 4.6 Εξωτερικές πηγές (CAMS, Sentinel, OSM, EEA)

Δεν αποτελούν primary store· **δεν απαιτείται** πλήρες backup. Κρατάμε cache 7–30 ημέρες όπου χρειάζεται· σε DR επαναφόρτωση από API.

### 4.7 Προαιρετικά (Superset)

Όταν ενεργοποιηθεί (`make superset.up`): backup metadata DB (`superset_db_data`) με ίδια πολιτική Postgres· dashboards ορίζονται στο Superset DB.

---

## 5. Πολιτική retention (σύνοψη)

| Τύπος backup | Dev | Pilot | Production |
| --- | --- | --- | --- |
| Postgres dumps | 3 τελευταία | 7 daily + 4 weekly | 7 daily + 4 weekly + 3 monthly |
| Garage objects | 1 | 14 daily | 30 daily + 3 monthly |
| Keycloak realm export | — | 7 daily | 30 daily |
| Logs / metrics | — | 14 days | 90 days |
| Secrets (encrypted) | — | 30 days | 90 days |

Αυτόματη διαγραφή: μέσω lifecycle policies στο object storage offsite (S3/IONOS) ή cron cleanup στο backup host.

---

## 6. Αποθήκευση αντιγράφων (offsite)

| Περιβάλλον | Τοποθεσία primary | Offsite |
| --- | --- | --- |
| Local dev | `storage/backups/` στο host (εκτός Git) | Χειροκίνητη αντιγραφή |
| Pilot | VM / compose host | 2ο IONOS bucket ή διαφορετική availability zone |
| Production | K8s cluster + managed DB | Geo-redundant object storage, κρυπτογράφηση at rest |

Όλα τα offsite backups: **κρυπτογράφηση** (AES-256 ή provider default)· πρόσβαση μόνο για ops role.

---

## 7. Σενάρια disaster recovery

### 7.1 Απώλεια μεμονωμένου container

**Ανίχνευση:** health check / monitoring  
**Ενέργειες:** `docker compose up -d <service>`· δεδομένα σε named volumes παραμένουν  
**RTO:** &lt; 30 min

### 7.2 Κατεστραμμένο Postgres volume

**Ανίχνευση:** API errors, `make db.check` fails  
**Ενέργειες:**

```bash
make postgres.down
# αφαίρεση volume μόνο αν απαιτείται πλήρης επαναφορά
docker compose down -v postgres   # Προσοχή: διαγράφει volume
make postgres.up
make restore.postgres FILE=storage/backups/postgres/geotwin-YYYYMMDD.dump
make migrate
```

**RTO:** 1–4 h· **RPO:** τελευταίο backup

### 7.3 Απώλεια Garage bucket

**Ενέργειες:** `make garage.up`· restore από `storage/backups/garage/` ή S3 sync· `make garage.setup` για public read  
**RTO:** 2–8 h (ανά μέγεθος)

### 7.4 Απώλεια Keycloak (χρήστες)

**Ενέργειες:** `make keycloak.reimport` (baseline από Git)· restore user export αν υπάρχει· επαναέκδοση credentials  
**RTO:** 1–2 h

### 7.5 Πλήρης απώλεια host

**Ενέργειες:** νέο VM / cluster· restore Git· restore encrypted `.env`· επαναφορά Postgres + Garage από offsite· `make keycloak.setup` ή import· επαλήθευση Scorpio  
**RTO:** 4–8 h (πιλοτικό)

### 7.6 Ransomware / compromise

Αποσύνδεση affected systems· επαναφορά από **offsite backup προγενέστερη του compromise**· rotation όλων secrets· αναθεώρηση access logs (Keycloak).

---

## 8. Δοκιμές και αναθεώρηση

| Δραστηριότητα | Συχνότητα | Υπεύθυνος |
| --- | --- | --- |
| Restore test Postgres (dev) | Τριμηνιαία | Τεχνική ομάδα |
| Restore test Garage (sample objects) | Τριμηνιαία | Τεχνική ομάδα |
| Keycloak reimport drill | Τριμηνιαία | Τεχνική ομάδα |
| Πλήρες DR tabletop (pilot) | Ετησίως | Lead + πιλοτικοί δήμοι |
| Αναθεώρηση πολιτικής | Ετησίως ή μετά major architecture change | Lead |

Αποτελέσματα δοκιμών: σύντομο log στο `docs/` ή ticket (RTO πραγματικό, gaps).

---

## 9. Ευθύνες

| Ρόλος | Ευθύνη |
| --- | --- |
| **LIONCODE (τεχνικός επικεφαλής)** | Υλοποίηση backup jobs, monitoring, restore runbooks |
| **Πιλοτικοί δήμοι** | Αναφορά διακοπών, acceptance RTO για υπηρεσίες προς πολίτες |
| **LabGeo / APΘ** | Κρίσιμα επιστημονικά datasets (αν hosted locally) |
| **IONOS / cloud provider** | SLA infrastructure (production) |

---

## 10. Τοπική ανάπτυξη — εντολές

```bash
make backup.postgres      # dump geotwin DB → storage/backups/postgres/
make backup.scorpio       # dump Scorpio PostGIS → storage/backups/scorpio/
make backup.garage        # archive Garage volumes → storage/backups/garage/
make backup.all           # όλα τα παραπάνω

make restore.postgres FILE=storage/backups/postgres/geotwin-YYYYMMDD-HHMMSS.dump
```

Προαπαιτούμενα: υπηρεσίες τρέχουν (`make postgres.up`, `make garage.up`, κ.λπ.).

Αντίγραφα στο `storage/backups/` **δεν** commit-άρονται (βλ. `.gitignore`).

---

## 11. Παραγωγή (στόχος — Kubernetes / IONOS)

- **Postgres:** managed service με automated backups + PITR όπου διαθέσιμο.
- **Garage / S3:** cross-region replication ή sync σε 2ο bucket.
- **Keycloak:** production mode με persistent DB (όχι μόνο dev H2)· realm export cronJob.
- **Secrets:** external secrets operator / vault· όχι σε images.
- **Monitoring:** alerts on backup job failure, disk full, replication lag.

---

## 12. Σχετικά έγγραφα

- [Description.md](./Description.md) — αρχιτεκτονική & πακέτα εργασίας
- [References.md](./References.md) — εξωτερικές πηγές δεδομένων
- `storage/backup/README.md` — backup scripts & restore helpers

---

*Τελευταία ενημέρωση: συντάχθηκε για PD1 / λειτουργική ετοιμότητα πιλοτικών δήμων Nestos & Sandanski.*
