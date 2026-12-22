COMPOSE := docker compose
DM_COMPOSE := docker compose -f docker-compose.data-modeller.yml
PART_COMPOSE := docker compose -f docker-compose.participate.yml
VULENS_COMPOSE := docker compose -f docker-compose.vulens.yml
EDC_COMPOSE := docker compose -f docker-compose.yml -f docker-compose.edc.yml
VENV_DIR := .venv
PYTHON := $(VENV_DIR)/bin/python
PIP := $(VENV_DIR)/bin/pip
UVICORN := $(VENV_DIR)/bin/uvicorn
ALEMBIC := $(VENV_DIR)/bin/alembic
REST_DIR := rest
STORAGE_DIR := storage
DB_DIR := storage/db
BACKEND_PORT ?= 8000
PYTHON_LIB_PATH := $(CURDIR):$(CURDIR)/$(STORAGE_DIR):$(CURDIR)/$(REST_DIR)
DASHBOARD_DIR := dashboard
DASHBOARD_PORT ?= 3000
DOCS_SERVICE_DIR := docs/service
DOCS_SERVICE_PORT ?= 4000

POSTGRES_USER ?= geotwin
POSTGRES_PASSWORD ?= geotwin
POSTGRES_DB ?= geotwin
POSTGRES_PORT ?= 5432
LOCAL_DATABASE_URL ?= postgresql+asyncpg://$(POSTGRES_USER):$(POSTGRES_PASSWORD)@localhost:$(POSTGRES_PORT)/$(POSTGRES_DB)

KEYCLOAK_BIND_HOST ?= 127.0.0.1
KEYCLOAK_PORT ?= 8080
KEYCLOAK_ADMIN_USERNAME ?= admin
KEYCLOAK_ADMIN_PASSWORD ?= admin
KEYCLOAK_IMAGE ?= quay.io/keycloak/keycloak:26.6.3

GARAGE_PORT ?= 3900
GARAGE_WEB_PORT ?= 3902
GARAGE_ADMIN_PORT ?= 3903
GARAGE_S3_ENDPOINT ?= http://localhost:$(GARAGE_PORT)
GARAGE_S3_PUBLIC_ENDPOINT ?= http://localhost:$(GARAGE_PORT)
GARAGE_WEB_PUBLIC_ENDPOINT ?= http://localhost:$(GARAGE_WEB_PORT)
GARAGE_REGION ?= garage
GARAGE_BUCKET ?= geotwin-media
GARAGE_CONTAINER ?= geotwin-garage

SCORPIO_PORT ?= 9090
SCORPIO_IMAGE ?= scorpiobroker/all-in-one-runner:java-latest
SCORPIO_KAFKA_VERSION ?= 3.8.1
SCORPIO_DB_PORT ?= 5434
SCORPIO_DB_USER ?= ngb
SCORPIO_DB_PASSWORD ?= ngb
SCORPIO_DB ?= ngb

ifneq (,$(wildcard .env))
include .env
export
endif

SCORPIO_COMPOSE_KAFKA := -f docker-compose.yml -f docker/scorpio/compose.kafka.yml

.PHONY: help
help: ## Show this help message
	@grep -h -E '^[a-zA-Z0-9_.-]+:.*?## .*$$' $(MAKEFILE_LIST) | \
		awk 'BEGIN {FS = ":.*?## "}; {printf "\033[36m%-30s\033[0m %s\n", $$1, $$2}'

.PHONY: setup
setup: ## Start the local stack (./setup up). Also: ./setup down | logs
	@./setup up

.PHONY: env
env: ## Copy .env.example to .env if missing
	@test -f .env || cp .env.example .env
	@echo ".env is ready (edit credentials before starting services)."

.PHONY: sourceme
sourceme: ## Print the command to activate the shared Python environment
	@echo "source scripts/sourceme"

$(VENV_DIR)/bin/activate: requirements.txt auth/requirements.txt storage/db/requirements.txt storage/files/requirements.txt storage/broker/requirements.txt storage/map/requirements.txt storage/pipelines/requirements.txt sources/requirements.txt rest/requirements.txt ml/requirements.txt vendor/jobs/requirements.txt vendor/messaging/requirements.txt
	@command -v python3.12 >/dev/null 2>&1 && PY=python3.12 || PY=python3.11; \
	$$PY -m venv $(VENV_DIR)
	INSTALL_DEV=0 PATH="$(abspath $(VENV_DIR))/bin:$$PATH" bash scripts/install-python-deps.sh

.PHONY: install
install: $(VENV_DIR)/bin/activate ## Create venv and install Python dependencies

.PHONY: install.dev
install.dev: install ## Install dev/test dependencies
	$(PIP) install -r requirements-dev.txt

.PHONY: test
test: install.dev ## Run Python tests
	PYTHONPATH=$(PYTHON_LIB_PATH) $(PYTHON) -m pytest tests/

.PHONY: smoke.stack
smoke.stack: install ## HTTP smoke against a running API (SMOKE_BASE_URL, SMOKE_STRICT_INFRA=1)
	$(PYTHON) $(CURDIR)/scripts/smoke_stack.py

.PHONY: perf.endpoints
perf.endpoints: install ## Hot-endpoint latency budgets against a running API
	$(PYTHON) $(CURDIR)/scripts/perf_hot_endpoints.py

.PHONY: perf.audit
perf.audit: ## Sample host, containers, and health probes; write .geotwin/perf/
	$(PYTHON) $(CURDIR)/scripts/perf_audit.py

.PHONY: validate.api
validate.api: smoke.stack perf.endpoints ## Smoke + perf against running API (see docs/platform/Validation.md)

.PHONY: dashboard.e2e
dashboard.e2e: ## Playwright a11y + critical path (builds dashboard; PLAYWRIGHT_MOCK_AUTH=1 by default)
	@test -f $(DASHBOARD_DIR)/.env.local || cp $(DASHBOARD_DIR)/.env.example $(DASHBOARD_DIR)/.env.local
	cd $(DASHBOARD_DIR) && npm ci && npm run build && \
	PLAYWRIGHT_MOCK_AUTH=$${PLAYWRIGHT_MOCK_AUTH:-1} npm run e2e

.PHONY: validate.dashboard
validate.dashboard: dashboard.e2e ## Alias for dashboard Playwright suite

.PHONY: evidence.pack
evidence.pack: install.dev ## Refresh pytest logs, stage redacted docs, dashboard screenshots
	@EVIDENCE_DATE=$$(date +%Y-%m-%d); \
	$(PYTHON) $(CURDIR)/scripts/evidence_pack_run_tests.py --date $$EVIDENCE_DATE
	$(PYTHON) $(CURDIR)/scripts/evidence_pack_stage_docs.py
	@mkdir -p \
		evidence-pack/GeoTwin/WP2_Requirements_Architecture/04_Demos_and_Screenshots \
		evidence-pack/GeoTwin/WP3_Data_Interoperability/04_Demos_and_Screenshots \
		evidence-pack/GeoTwin/WP4_AI_Models_Services/04_Demos_and_Screenshots \
		evidence-pack/GeoTwin/WP5_Interfaces_Pilot/04_Demos_and_Screenshots \
		evidence-pack/GeoTwin/WP6_Dissemination_Compliance/04_Demos_and_Screenshots
	@test -f $(DASHBOARD_DIR)/.env.local || cp $(DASHBOARD_DIR)/.env.example $(DASHBOARD_DIR)/.env.local
	@EVIDENCE_DATE=$$(date +%Y-%m-%d); \
	cd $(DASHBOARD_DIR) && npm ci && npm run build && \
	EVIDENCE_PACK_DATE=$$EVIDENCE_DATE \
	EVIDENCE_API_BASE_URL=$${EVIDENCE_API_BASE_URL:-$${SMOKE_BASE_URL:-http://127.0.0.1:$(BACKEND_PORT)}} \
	PLAYWRIGHT_MOCK_AUTH=$${PLAYWRIGHT_MOCK_AUTH:-1} \
	npx playwright test --project=evidence-pack

.PHONY: db.check
db.check: env install ## Verify Postgres connectivity
	PYTHONPATH=$(PYTHON_LIB_PATH) \
	DATABASE_URL=$(LOCAL_DATABASE_URL) \
	$(PYTHON) $(CURDIR)/scripts/check_db.py

.PHONY: postgres.extensions
postgres.extensions: ## Ensure TimescaleDB/PostGIS extensions (existing volumes)
	@bash $(CURDIR)/scripts/ensure_postgres_extensions.sh

.PHONY: migrate
migrate: env install postgres.extensions ## Apply Alembic migrations to local Postgres
	cd $(DB_DIR) && \
	PYTHONPATH=$(CURDIR)/$(STORAGE_DIR) \
	DATABASE_URL=$(LOCAL_DATABASE_URL) \
	$(CURDIR)/$(ALEMBIC) upgrade head

.PHONY: migrate.revision
migrate.revision: env install ## Create a new Alembic revision (MSG="description")
	@test -n "$(MSG)" || (echo 'Usage: make migrate.revision MSG="add users table"' && exit 1)
	cd $(DB_DIR) && \
	PYTHONPATH=$(CURDIR)/$(STORAGE_DIR) \
	DATABASE_URL=$(LOCAL_DATABASE_URL) \
	$(CURDIR)/$(ALEMBIC) revision --autogenerate -m "$(MSG)"

.PHONY: dev.backend
dev.backend: install ## Run the REST API with auto-reload
	cd $(REST_DIR) && \
	PYTHONPATH=$(PYTHON_LIB_PATH) \
	$(CURDIR)/$(UVICORN) app.main:app --reload --host 0.0.0.0 --port $(BACKEND_PORT)

.PHONY: dev.dashboard
dev.dashboard: env ## Run the Next.js dashboard (http://localhost:3000)
	@test -f $(DASHBOARD_DIR)/.env.local || cp $(DASHBOARD_DIR)/.env.example $(DASHBOARD_DIR)/.env.local
	@echo "Ensure Keycloak is ready: make keycloak.wait"
	@# Prefer npm run dev only — npm install on every start re-copies public workers and
	@# can fight Turbopack file watchers. Use make dashboard.install when deps change.
	cd $(DASHBOARD_DIR) && npm run dev -- --port $(DASHBOARD_PORT)

.PHONY: dev.docs
dev.docs: install ## Run the docs site (http://localhost:4000)
	devdocs -p 4000

.PHONY: dashboard.install
dashboard.install: ## Install dashboard npm dependencies (npm ci)
	cd $(DASHBOARD_DIR) && npm ci

.PHONY: dashboard.lint
dashboard.lint: dashboard.install ## Lint the Next.js dashboard
	cd $(DASHBOARD_DIR) && npm run lint

.PHONY: dashboard.build
dashboard.build: dashboard.install ## Build the Next.js dashboard for production
	cd $(DASHBOARD_DIR) && npm run build

.PHONY: postgres.up
postgres.up: ## Start Postgres (TimescaleDB + PostGIS)
	$(COMPOSE) up -d postgres

.PHONY: postgres.down
postgres.down: ## Stop Postgres
	$(COMPOSE) stop postgres

.PHONY: postgres.logs
postgres.logs: ## Tail Postgres logs
	$(COMPOSE) logs -f postgres

.PHONY: postgres.build
postgres.build: ## Rebuild Postgres image
	$(COMPOSE) build postgres

.PHONY: postgres.reset
postgres.reset: ## Stop Postgres and delete persisted data
	$(COMPOSE) down -v

.PHONY: garage.up
garage.up: ## Start Garage object storage
	$(COMPOSE) up -d garage

.PHONY: garage.down
garage.down: ## Stop Garage
	$(COMPOSE) stop garage

.PHONY: garage.logs
garage.logs: ## Tail Garage logs
	$(COMPOSE) logs -f garage

.PHONY: garage.setup
garage.setup: env install ## Allow public read on the Garage media bucket (direct object URLs)
	$(PYTHON) $(CURDIR)/scripts/garage_setup

.PHONY: garage.check
garage.check: env install ## Verify Garage bucket connectivity
	PYTHONPATH=$(PYTHON_LIB_PATH) \
	$(PYTHON) $(CURDIR)/scripts/check_garage.py

.PHONY: broker.check
broker.check: env install ## Verify Scorpio NGSI-LD broker connectivity
	PYTHONPATH=$(PYTHON_LIB_PATH) \
	$(PYTHON) $(CURDIR)/scripts/check_broker.py

.PHONY: cams.check
cams.check: env install ## Verify CAMS ADS personal access token connectivity
	PYTHONPATH=$(PYTHON_LIB_PATH) \
	$(PYTHON) $(CURDIR)/scripts/check_cams.py

# data.clear / data.clear.dry-run — also available in the dashboard under Operator tools → Reset collected data.

.PHONY: data.clear.dry-run
data.clear.dry-run: env install ## Preview ingested data that would be deleted from Postgres
	PYTHONPATH=$(PYTHON_LIB_PATH) \
	$(PYTHON) $(CURDIR)/scripts/clear_collected_data.py --dry-run

.PHONY: data.clear
data.clear: env install ## Delete all ingested observations and derived artifacts (requires CONFIRM=1)
	@test "$(CONFIRM)" = "1" || (echo 'Refusing to wipe collected data without CONFIRM=1. Example: make data.clear CONFIRM=1' && exit 1)
	PYTHONPATH=$(PYTHON_LIB_PATH) \
	$(PYTHON) $(CURDIR)/scripts/clear_collected_data.py --confirm

.PHONY: pipelines.demo
pipelines.demo: env install ## Run combined CAMS AQ+weather graph (prefer split targets)
	PYTHONPATH=$(PYTHON_LIB_PATH) \
	$(PYTHON) -m pipelines.run cams_demo

.PHONY: pipelines.all
pipelines.all: env install ## Run all ingestion Bonobo pipelines
	PYTHONPATH=$(PYTHON_LIB_PATH) \
	$(PYTHON) -m pipelines.run all

.PHONY: pipelines.cams-aq
pipelines.cams-aq: env install ## Run CAMS air-quality pipeline
	PYTHONPATH=$(PYTHON_LIB_PATH) \
	$(PYTHON) -m pipelines.run cams_air_quality

.PHONY: pipelines.cams-weather
pipelines.cams-weather: env install ## Run CAMS weather pipeline
	PYTHONPATH=$(PYTHON_LIB_PATH) \
	$(PYTHON) -m pipelines.run cams_weather

.PHONY: pipelines.cams
pipelines.cams: pipelines.cams-aq pipelines.cams-weather ## Run CAMS AQ then weather (separate graphs)

.PHONY: pipelines.eea
pipelines.eea: env install ## Run EEA reference station pipeline
	PYTHONPATH=$(PYTHON_LIB_PATH) \
	$(PYTHON) -m pipelines.run eea_stations

.PHONY: pipelines.eea-measurements
pipelines.eea-measurements: env install ## Run EEA pollutant measurement pipeline
	PYTHONPATH=$(PYTHON_LIB_PATH) \
	$(PYTHON) -m pipelines.run eea_measurements

.PHONY: pipelines.dem
pipelines.dem: env install ## Run Copernicus DEM openEO pipeline
	PYTHONPATH=$(PYTHON_LIB_PATH) \
	$(PYTHON) -m pipelines.run dem_openeo

.PHONY: pipelines.osm
pipelines.osm: env install ## Run OSM road network pipeline
	PYTHONPATH=$(PYTHON_LIB_PATH) \
	$(PYTHON) -m pipelines.run osm_roads

.PHONY: pipelines.eurostat
pipelines.eurostat: env install ## Run Eurostat context pipeline
	PYTHONPATH=$(PYTHON_LIB_PATH) \
	$(PYTHON) -m pipelines.run eurostat_context

.PHONY: pipelines.sentinel
pipelines.sentinel: env install ## Run Sentinel STAC catalog pipeline
	PYTHONPATH=$(PYTHON_LIB_PATH) \
	$(PYTHON) -m pipelines.run sentinel_catalog

.PHONY: pipelines.sentinel-openeo
pipelines.sentinel-openeo: env install ## Run Sentinel openEO indicator composite pipeline
	PYTHONPATH=$(PYTHON_LIB_PATH) \
	$(PYTHON) -m pipelines.run sentinel_openeo

.PHONY: auth.openeo-login
auth.openeo-login: env install ## Interactive CDSE openEO device login → refresh token for .env
	PYTHONPATH=$(PYTHON_LIB_PATH) \
	$(PYTHON) scripts/auth/openeo_device_login.py

.PHONY: pipelines.sentinel-openeo-ingest
pipelines.sentinel-openeo-ingest: env install ## Ingest already-finished CDSE openEO jobs into Garage/PostGIS
	PYTHONPATH=$(PYTHON_LIB_PATH) \
	$(PYTHON) -m pipelines.openeo_ingest_finished

.PHONY: pipelines.reference-geodata
pipelines.reference-geodata: env install ## Load reference vector layers into PostGIS (OSM, EEA, INSPIRE)
	PYTHONPATH=$(PYTHON_LIB_PATH) \
	$(PYTHON) -m pipelines.run reference_geodata

.PHONY: pipelines.scorpio-sync
pipelines.scorpio-sync: env install ## Sync Scorpio entity locations into PostGIS for WFS
	PYTHONPATH=$(PYTHON_LIB_PATH) \
	$(PYTHON) -m pipelines.run scorpio_to_postgis

.PHONY: backfill
backfill: env install ## Backfill historical source data (optional UNTIL=ISO8601, BUILD=1, CAMS_TIMEOUT=seconds)
	PYTHONPATH=$(PYTHON_LIB_PATH) \
	$(PYTHON) -m pipelines.backfill \
	$(if $(UNTIL),--until $(UNTIL),) \
	$(if $(SOURCES),--sources $(SOURCES),) \
	$(if $(CAMS_TIMEOUT),--cams-timeout $(CAMS_TIMEOUT),) \
	$(if $(filter 1 true yes,$(BUILD)),--build-dataset,)

.PHONY: backfill.training
backfill.training: env install ## Backfill then rebuild ML training dataset (optional UNTIL=ISO8601)
	PYTHONPATH=$(PYTHON_LIB_PATH) \
	$(PYTHON) -m pipelines.backfill --build-dataset \
	$(if $(UNTIL),--until $(UNTIL),) \
	$(if $(SOURCES),--sources $(SOURCES),)

.PHONY: ml.build-dataset
ml.build-dataset: env install ## Build unified ML training dataset (requires infra + pipelines)
	PYTHONPATH=$(PYTHON_LIB_PATH) \
	$(PYTHON) -m ml build-dataset --output .geotwin/data/processed/training

.PHONY: ml.dummy-dataset
ml.dummy-dataset: env install ## Build synthetic ML training dataset (no ingestion required)
	PYTHONPATH=$(PYTHON_LIB_PATH) \
	$(PYTHON) -m ml build-dummy-dataset --output .geotwin/data/processed/training

.PHONY: ml.train
ml.train: env install ## Train Random Forest health risk classifier on exported dataset artifacts
	PYTHONPATH=$(PYTHON_LIB_PATH) \
	$(PYTHON) -m ml train-rf --dataset-dir .geotwin/data/processed/training --output .geotwin/data/processed/models/random_forest

.PHONY: ml.downscaling
ml.downscaling: env install ## Build neighbourhood AQ downscaling artifacts (grid + residual model)
	PYTHONPATH=$(PYTHON_LIB_PATH) \
	$(PYTHON) -m ml build-downscaling --synthetic --output .geotwin/data/processed/downscaling

.PHONY: ml.downscaling.live
ml.downscaling.live: env install ## Live LabGeo downscaling (EEA + DEM/OSM/Sentinel + CAMS; no --synthetic)
	PYTHONPATH=$(PYTHON_LIB_PATH) \
	$(PYTHON) -m ml build-downscaling --output .geotwin/data/processed/downscaling

.PHONY: ml.validate-eea
ml.validate-eea: env install ## LabGeo validation report (downscaled/CAMS vs EEA reference)
	PYTHONPATH=$(PYTHON_LIB_PATH) \
	$(PYTHON) -m ml validate-eea --synthetic --rebuild --downscaling-dir .geotwin/data/processed/downscaling --output .geotwin/ml/validation-reports

.PHONY: ml.validate-eea.live
ml.validate-eea.live: env install ## Live LabGeo validation (no --synthetic)
	PYTHONPATH=$(PYTHON_LIB_PATH) \
	$(PYTHON) -m ml validate-eea --rebuild --downscaling-dir .geotwin/data/processed/downscaling --output .geotwin/ml/validation-reports

.PHONY: ml.assess-fairness
ml.assess-fairness: env install ## Bias and fairness assessment (geographic, demographic, vulnerability coverage)
	PYTHONPATH=$(PYTHON_LIB_PATH) \
	$(PYTHON) -m ml assess-fairness --fixtures --dataset-dir .geotwin/data/processed/training --model-dir .geotwin/data/processed/models/random_forest --output .geotwin/ml/fairness-reports

.PHONY: ml.assess-fairness.live
ml.assess-fairness.live: env install ## Fairness assessment using live poi_vulnerability export (no --fixtures)
	PYTHONPATH=$(PYTHON_LIB_PATH) \
	$(PYTHON) -m ml assess-fairness --dataset-dir .geotwin/data/processed/training --model-dir .geotwin/data/processed/models/random_forest --output .geotwin/ml/fairness-reports

.PHONY: ml.verify-model
ml.verify-model: env install ## Verify Random Forest model quality with fixture fairness/EEA checks (CI-safe)
	PYTHONPATH=$(PYTHON_LIB_PATH) \
	$(PYTHON) -m ml verify-model --model random-forest-risk --fixtures \
		--output .geotwin/ml/quality-reports

.PHONY: ml.verify-model.live
ml.verify-model.live: env install ## Verify Random Forest model quality with live fairness and EEA validation
	PYTHONPATH=$(PYTHON_LIB_PATH) \
	$(PYTHON) -m ml verify-model --model random-forest-risk \
		--output .geotwin/ml/quality-reports

.PHONY: governance.seed-proposals
governance.seed-proposals: env install ## Seed demo proposals for human-oversight review (all 3 AI source types)
	PYTHONPATH=$(PYTHON_LIB_PATH) \
	$(PYTHON) -m ml seed-proposals $(if $(FRESH),--fresh,)

.PHONY: governance.seed-alerts
governance.seed-alerts: env install ## Seed demo active risk alerts for /alerts and map overlay
	PYTHONPATH=$(PYTHON_LIB_PATH) \
	$(PYTHON) -m ml seed-alerts $(if $(FRESH),--fresh,)

.PHONY: cron.start
cron.start: env install ## Start ingestion scheduler in background (vendor.cron via python -m cron start)
	PYTHONPATH=$(PYTHON_LIB_PATH) \
	$(PYTHON) -m cron start

.PHONY: cron.stop
cron.stop: env install ## Stop background ingestion scheduler
	PYTHONPATH=$(PYTHON_LIB_PATH) \
	$(PYTHON) -m cron stop

.PHONY: cron.status
cron.status: env install ## Show ingestion scheduler status
	PYTHONPATH=$(PYTHON_LIB_PATH) \
	$(PYTHON) -m cron status

.PHONY: cron.list
cron.list: env install ## List ingestion cron schedules
	PYTHONPATH=$(PYTHON_LIB_PATH) \
	$(PYTHON) -m cron list

.PHONY: cron.run-now
cron.run-now: env install ## Run one ingestion pipeline now (make cron.run-now JOB=cams)
	PYTHONPATH=$(PYTHON_LIB_PATH) \
	$(PYTHON) -m cron run-now $(JOB)

.PHONY: jobs.worker
jobs.worker: env install ## Run Procrastinate worker in foreground (async scenario runs)
	PYTHONPATH=$(PYTHON_LIB_PATH) \
	$(PYTHON) -m jobs worker

.PHONY: jobs.start
jobs.start: env install ## Start Procrastinate worker in background
	PYTHONPATH=$(PYTHON_LIB_PATH) \
	$(PYTHON) -m jobs start

.PHONY: jobs.stop
jobs.stop: env install ## Stop background Procrastinate worker
	PYTHONPATH=$(PYTHON_LIB_PATH) \
	$(PYTHON) -m jobs stop

.PHONY: jobs.status
jobs.status: env install ## Show Procrastinate worker status (JSON)
	PYTHONPATH=$(PYTHON_LIB_PATH) \
	$(PYTHON) -m jobs status

.PHONY: jobs.schema
jobs.schema: env install ## Apply Procrastinate schema to local Postgres
	PYTHONPATH=$(PYTHON_LIB_PATH) \
	$(PYTHON) -m jobs schema

.PHONY: backup.postgres
backup.postgres: env ## Dump geotwin Postgres to .geotwin/backups/geotwin/
	chmod +x $(CURDIR)/storage/backup/postgres_dump.sh
	$(CURDIR)/storage/backup/postgres_dump.sh postgres geotwin

.PHONY: backup.scorpio
backup.scorpio: env ## Dump Scorpio PostGIS to .geotwin/backups/scorpio/
	chmod +x $(CURDIR)/storage/backup/postgres_dump.sh
	$(CURDIR)/storage/backup/postgres_dump.sh scorpio-db scorpio

.PHONY: backup.garage
backup.garage: env ## Archive Garage Docker volumes to .geotwin/backups/garage/
	chmod +x $(CURDIR)/storage/backup/garage_archive.sh
	$(CURDIR)/storage/backup/garage_archive.sh

.PHONY: backup.all
backup.all: backup.postgres backup.scorpio backup.garage ## Run all local backup scripts

.PHONY: restore.postgres
restore.postgres: env ## Restore geotwin Postgres from dump (FILE=.geotwin/backups/geotwin/...)
	@test -n "$(FILE)" || (echo 'Usage: make restore.postgres FILE=.geotwin/backups/geotwin/geotwin-YYYYMMDD-HHMMSS.dump' && exit 1)
	chmod +x $(CURDIR)/storage/backup/postgres_restore.sh
	$(CURDIR)/storage/backup/postgres_restore.sh "$(FILE)" postgres

.PHONY: restore.scorpio
restore.scorpio: env ## Restore Scorpio PostGIS from dump (FILE=.geotwin/backups/scorpio/...)
	@test -n "$(FILE)" || (echo 'Usage: make restore.scorpio FILE=.geotwin/backups/scorpio/scorpio-YYYYMMDD-HHMMSS.dump' && exit 1)
	chmod +x $(CURDIR)/storage/backup/postgres_restore.sh
	$(CURDIR)/storage/backup/postgres_restore.sh "$(FILE)" scorpio-db

.PHONY: restore.garage
restore.garage: env ## Restore Garage volumes from archive (FILE=.geotwin/backups/garage/...)
	@test -n "$(FILE)" || (echo 'Usage: make restore.garage FILE=.geotwin/backups/garage/garage-volumes-YYYYMMDD-HHMMSS.tar.gz' && exit 1)
	chmod +x $(CURDIR)/storage/backup/garage_restore.sh
	$(CURDIR)/storage/backup/garage_restore.sh "$(FILE)"

.PHONY: scorpio.up
scorpio.up: ## Start Scorpio NGSI-LD broker (PostGIS, no Kafka)
	$(COMPOSE) up -d scorpio-db scorpio

.PHONY: scorpio.up.kafka
scorpio.up.kafka: ## Start Scorpio with Kafka (scaling-ready stack)
	$(COMPOSE) $(SCORPIO_COMPOSE_KAFKA) up -d scorpio-db scorpio-kafka scorpio

.PHONY: scorpio.down
scorpio.down: ## Stop Scorpio broker stack
	-$(COMPOSE) $(SCORPIO_COMPOSE_KAFKA) stop scorpio scorpio-kafka scorpio-db
	$(COMPOSE) stop scorpio scorpio-db

.PHONY: scorpio.logs
scorpio.logs: ## Tail Scorpio broker logs
	$(COMPOSE) logs -f scorpio

.PHONY: keycloak.up
keycloak.up: ## Start Keycloak dev server
	$(COMPOSE) up -d keycloak
	@echo "Keycloak is starting (first boot can take 1-2 minutes). Run: make keycloak.wait"

.PHONY: keycloak.up.solo
keycloak.up.solo: ## Stop heavy stacks, then start Keycloak (helps on low-memory Docker VMs)
	-$(COMPOSE) stop scorpio scorpio-db 2>/dev/null
	$(COMPOSE) up -d keycloak
	@echo "Heavy services stopped. Run: make keycloak.wait && make keycloak.setup"

.PHONY: keycloak.down
keycloak.down: ## Stop Keycloak
	$(COMPOSE) stop keycloak

.PHONY: keycloak.logs
keycloak.logs: ## Tail Keycloak logs
	$(COMPOSE) logs -f keycloak

.PHONY: keycloak.wait
keycloak.wait: ## Block until Keycloak responds on port 8080
	@echo "Waiting for Keycloak at http://$(KEYCLOAK_BIND_HOST):$(KEYCLOAK_PORT) ..."
	@for i in $$(seq 1 90); do \
		if curl -fsS "http://$(KEYCLOAK_BIND_HOST):$(KEYCLOAK_PORT)/realms/master" >/dev/null 2>&1; then \
			echo "Keycloak is ready."; \
			exit 0; \
		fi; \
		sleep 2; \
	done; \
	echo "Keycloak did not become ready. Check memory usage and run: make keycloak.logs" >&2; \
	exit 1

.PHONY: keycloak.setup
keycloak.setup: env keycloak.wait ## Update realm/clients via Admin API (optional if import file is used)
	$(CURDIR)/scripts/keycloak_setup

.PHONY: data-modeller.up
data-modeller.up: ## Start EU LDT Data Modeller (Nestos :5001, Sandanski :5002, APIs :3010/:3011)
	$(DM_COMPOSE) up -d --build
	# Sidecars use network_mode:service:dm-backend*; recreate so socat shares the live netns (avoids login loop).
	$(DM_COMPOSE) up -d --force-recreate dm-keycloak-proxy dm-keycloak-proxy-sandanski

.PHONY: data-modeller.down
data-modeller.down: ## Stop EU LDT Data Modeller
	$(DM_COMPOSE) stop

.PHONY: data-modeller.seed
data-modeller.seed: ## Import GeoTwin NGSI-LD schema presets into the Data Modeller
	$(DM_COMPOSE) up -d --force-recreate dm-keycloak-proxy dm-keycloak-proxy-sandanski
	$(PYTHON) scripts/seed_data_modeller.py

.PHONY: data-modeller.logs
data-modeller.logs: ## Tail EU LDT Data Modeller logs
	$(DM_COMPOSE) logs -f dm-backend dm-frontend dm-backend-sandanski dm-frontend-sandanski dm-postgres

.PHONY: participate.up
participate.up: ## Start EU LDT Participate (Decidim UI :5010)
	$(PART_COMPOSE) up -d --build

.PHONY: participate.down
participate.down: ## Stop EU LDT Participate
	$(PART_COMPOSE) stop

.PHONY: participate.logs
participate.logs: ## Tail EU LDT Participate logs
	$(PART_COMPOSE) logs -f participate participate-postgres participate-redis

.PHONY: edc.up
edc.up: ## Start local EDC management stubs (Nestos + Sandanski ports)
	$(EDC_COMPOSE) up -d --build edc-management-nestos edc-management-sandanski

.PHONY: edc.down
edc.down: ## Stop EDC management stubs
	$(EDC_COMPOSE) stop edc-management-nestos edc-management-sandanski

.PHONY: edc.logs
edc.logs: ## Tail EDC management stub logs
	$(EDC_COMPOSE) logs -f edc-management-nestos edc-management-sandanski

.PHONY: edc.bootstrap
edc.bootstrap: env ## Sync restricted DCAT datasets to EDC assets + contract definitions
	PYTHONPATH=$(PYTHON_LIB_PATH) $(PYTHON) -m sharing.edc.bootstrap

.PHONY: edc.negotiate-dev
edc.negotiate-dev: env ## Dev smoke: consumer-side contract negotiation against peer stub
	PYTHONPATH=$(PYTHON_LIB_PATH) $(PYTHON) -m sharing.edc.negotiate_dev

.PHONY: edc.pull-dev
edc.pull-dev: env ## HttpData smoke: GET protected distribution with transfer JWT (GRANT_ID=...)
	PYTHONPATH=$(PYTHON_LIB_PATH) $(PYTHON) -m sharing.edc.pull_dev $(GRANT_ID)

.PHONY: edc.verify
edc.verify: env ## Check EDC config and management API reachability
	PYTHONPATH=$(PYTHON_LIB_PATH) $(PYTHON) -m sharing.edc.pull_dev verify

.PHONY: vulens.up
vulens.up: ## Start EU LDT VuLens (inference API :5020)
	$(VULENS_COMPOSE) up -d --build

.PHONY: vulens.down
vulens.down: ## Stop EU LDT VuLens
	$(VULENS_COMPOSE) stop

.PHONY: vulens.logs
vulens.logs: ## Tail EU LDT VuLens logs
	$(VULENS_COMPOSE) logs -f vulens

.PHONY: keycloak.roles
keycloak.roles: env keycloak.wait ## Create GeoTwin realm roles and groups (Admin API)
	PYTHONPATH=$(CURDIR) $(PYTHON) $(CURDIR)/scripts/keycloak_roles_setup.py

.PHONY: keycloak.reimport
keycloak.reimport: ## Recreate Keycloak container and import nestos+sandanski realms from docker/keycloak/import
	$(COMPOSE) up -d --force-recreate keycloak
	@echo "Recreating Keycloak with nestos/sandanski realm import. Run: make keycloak.wait"

.PHONY: infra.up
infra.up: env ## Start Postgres, Garage, and Scorpio
	$(COMPOSE) up -d postgres garage scorpio-db scorpio

.PHONY: infra.down
infra.down: ## Stop Postgres, Garage, and Scorpio
	-$(COMPOSE) $(SCORPIO_COMPOSE_KAFKA) stop scorpio scorpio-kafka scorpio-db
	$(COMPOSE) stop postgres garage scorpio scorpio-db

.PHONY: bundle-deploy-pack
bundle-deploy-pack: ## Minimal GHCR deploy archive under dist/ (see docker/GHCR.md)
	bash scripts/bundle-deploy-pack

.PHONY: infra.logs
infra.logs: ## Tail Postgres, Garage, and Scorpio logs
	$(COMPOSE) logs -f postgres garage scorpio
