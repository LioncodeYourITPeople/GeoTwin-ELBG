COMPOSE := docker compose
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

CKAN_BIND_HOST ?= 127.0.0.1
CKAN_PORT ?= 5000
CKAN_SITE_URL ?= http://localhost:5000
CKAN_DB_USER ?= ckan
CKAN_DB_PASSWORD ?= ckan
CKAN_DB_NAME ?= ckan
CKAN_SYSADMIN_NAME ?= ckan_admin
CKAN_SYSADMIN_PASSWORD ?= ckan_admin
CKAN_ORG ?= geotwin
CKAN_OIDC_CLIENT_ID ?= geotwin-ckan
CKAN_OIDC_CLIENT_SECRET ?= geotwin-ckan-secret

ifneq (,$(wildcard .env))
include .env
export
endif

SCORPIO_COMPOSE_KAFKA := -f docker-compose.yml -f docker/scorpio/compose.kafka.yml

.PHONY: help env sourceme install install.dev test db.check garage.check broker.check backup.postgres backup.scorpio backup.garage backup.all restore.postgres migrate migrate.revision dev.backend dev.dashboard dashboard.install dashboard.lint dashboard.build cron.start cron.stop cron.status cron.list cron.run-now postgres.up postgres.down postgres.logs postgres.build postgres.reset \
	garage.up garage.down garage.logs garage.setup scorpio.up scorpio.up.kafka scorpio.down scorpio.logs \
	keycloak.up keycloak.up.solo keycloak.down keycloak.logs keycloak.wait keycloak.setup keycloak.roles keycloak.reimport \
	ckan.up ckan.up.solo ckan.down ckan.logs ckan.wait ckan.setup catalog.sync catalog.up \
	pipelines.demo pipelines.all pipelines.cams pipelines.eea pipelines.osm pipelines.eurostat pipelines.sentinel pipelines.sentinel-openeo \
	infra.up infra.down infra.logs

help: ## Show this help message
	@grep -h -E '^[a-zA-Z0-9_.-]+:.*?## .*$$' $(MAKEFILE_LIST) | \
		awk 'BEGIN {FS = ":.*?## "}; {printf "\033[36m%-20s\033[0m %s\n", $$1, $$2}'

env: ## Copy .env.example to .env if missing
	@test -f .env || cp .env.example .env
	@echo ".env is ready (edit credentials before starting services)."

sourceme: ## Print the command to activate the shared Python environment
	@echo "source scripts/sourceme"

$(VENV_DIR)/bin/activate: requirements.txt auth/requirements.txt storage/db/requirements.txt storage/files/requirements.txt storage/broker/requirements.txt storage/pipelines/requirements.txt sources/requirements.txt rest/requirements.txt
	@command -v python3.12 >/dev/null 2>&1 && PY=python3.12 || PY=python3.11; \
	$$PY -m venv $(VENV_DIR)
	$(PIP) install --upgrade pip
	$(PIP) install -r requirements.txt

install: $(VENV_DIR)/bin/activate ## Create venv and install Python dependencies

install.dev: install ## Install dev/test dependencies
	$(PIP) install -r requirements-dev.txt

test: install.dev ## Run Python tests
	PYTHONPATH=$(PYTHON_LIB_PATH) $(PYTHON) -m pytest tests/

db.check: env install ## Verify Postgres connectivity
	PYTHONPATH=$(PYTHON_LIB_PATH) \
	DATABASE_URL=$(LOCAL_DATABASE_URL) \
	$(PYTHON) $(CURDIR)/scripts/check_db.py

migrate: env install ## Apply Alembic migrations to local Postgres
	cd $(DB_DIR) && \
	PYTHONPATH=$(CURDIR)/$(STORAGE_DIR) \
	DATABASE_URL=$(LOCAL_DATABASE_URL) \
	$(CURDIR)/$(ALEMBIC) upgrade head

migrate.revision: env install ## Create a new Alembic revision (MSG="description")
	@test -n "$(MSG)" || (echo 'Usage: make migrate.revision MSG="add users table"' && exit 1)
	cd $(DB_DIR) && \
	PYTHONPATH=$(CURDIR)/$(STORAGE_DIR) \
	DATABASE_URL=$(LOCAL_DATABASE_URL) \
	$(CURDIR)/$(ALEMBIC) revision --autogenerate -m "$(MSG)"

dev.backend: install ## Run the REST API with auto-reload
	cd $(REST_DIR) && \
	PYTHONPATH=$(PYTHON_LIB_PATH) \
	$(CURDIR)/$(UVICORN) app.main:app --reload --host 0.0.0.0 --port $(BACKEND_PORT)

dev.dashboard: env ## Run the Next.js dashboard (http://localhost:3000)
	@test -f $(DASHBOARD_DIR)/.env.local || cp $(DASHBOARD_DIR)/.env.example $(DASHBOARD_DIR)/.env.local
	@echo "Ensure Keycloak is ready: make keycloak.wait"
	cd $(DASHBOARD_DIR) && npm install && npm run dev -- --port $(DASHBOARD_PORT)

dashboard.install: ## Install dashboard npm dependencies (npm ci)
	cd $(DASHBOARD_DIR) && npm ci

dashboard.lint: dashboard.install ## Lint the Next.js dashboard
	cd $(DASHBOARD_DIR) && npm run lint

dashboard.build: dashboard.install ## Build the Next.js dashboard for production
	cd $(DASHBOARD_DIR) && npm run build

postgres.up: ## Start Postgres (ParadeDB + TimescaleDB)
	$(COMPOSE) up -d postgres

postgres.down: ## Stop Postgres
	$(COMPOSE) stop postgres

postgres.logs: ## Tail Postgres logs
	$(COMPOSE) logs -f postgres

postgres.build: ## Rebuild Postgres image
	$(COMPOSE) build postgres

postgres.reset: ## Stop Postgres and delete persisted data
	$(COMPOSE) down -v

garage.up: ## Start Garage object storage
	$(COMPOSE) up -d garage

garage.down: ## Stop Garage
	$(COMPOSE) stop garage

garage.logs: ## Tail Garage logs
	$(COMPOSE) logs -f garage

garage.setup: env install ## Allow public read on the Garage media bucket (direct object URLs)
	$(PYTHON) $(CURDIR)/scripts/garage_setup

garage.check: env install ## Verify Garage bucket connectivity
	PYTHONPATH=$(PYTHON_LIB_PATH) \
	$(PYTHON) $(CURDIR)/scripts/check_garage.py

broker.check: env install ## Verify Scorpio NGSI-LD broker connectivity
	PYTHONPATH=$(PYTHON_LIB_PATH) \
	$(PYTHON) $(CURDIR)/scripts/check_broker.py

pipelines.demo: env install ## Run CAMS demo Bonobo pipeline (requires infra.up + migrate)
	PYTHONPATH=$(PYTHON_LIB_PATH) \
	$(PYTHON) -m pipelines.run cams_demo

pipelines.all: env install ## Run all ingestion Bonobo pipelines
	PYTHONPATH=$(PYTHON_LIB_PATH) \
	$(PYTHON) -m pipelines.run all

pipelines.cams: pipelines.demo ## Alias for CAMS pipeline

pipelines.eea: env install ## Run EEA reference station pipeline
	PYTHONPATH=$(PYTHON_LIB_PATH) \
	$(PYTHON) -m pipelines.run eea_stations

pipelines.osm: env install ## Run OSM road network pipeline
	PYTHONPATH=$(PYTHON_LIB_PATH) \
	$(PYTHON) -m pipelines.run osm_roads

pipelines.eurostat: env install ## Run Eurostat context pipeline
	PYTHONPATH=$(PYTHON_LIB_PATH) \
	$(PYTHON) -m pipelines.run eurostat_context

pipelines.sentinel: env install ## Run Sentinel STAC catalog pipeline
	PYTHONPATH=$(PYTHON_LIB_PATH) \
	$(PYTHON) -m pipelines.run sentinel_catalog

pipelines.sentinel-openeo: env install ## Run Sentinel openEO indicator composite pipeline
	PYTHONPATH=$(PYTHON_LIB_PATH) \
	PIPELINES_SENTINEL_OPENEO_USE_MOCK=true \
	$(PYTHON) -m pipelines.run sentinel_openeo

cron.start: env install ## Start ingestion scheduler in background (python -m cron start)
	PYTHONPATH=$(PYTHON_LIB_PATH) \
	$(PYTHON) -m cron start

cron.stop: env install ## Stop background ingestion scheduler
	PYTHONPATH=$(PYTHON_LIB_PATH) \
	$(PYTHON) -m cron stop

cron.status: env install ## Show ingestion scheduler status
	PYTHONPATH=$(PYTHON_LIB_PATH) \
	$(PYTHON) -m cron status

cron.list: env install ## List ingestion cron schedules
	PYTHONPATH=$(PYTHON_LIB_PATH) \
	$(PYTHON) -m cron list

cron.run-now: env install ## Run one ingestion pipeline now (make cron.run-now JOB=cams)
	PYTHONPATH=$(PYTHON_LIB_PATH) \
	$(PYTHON) -m cron run-now $(JOB)

backup.postgres: env ## Dump geotwin Postgres to storage/backups/postgres/
	chmod +x $(CURDIR)/storage/backup/postgres_dump.sh
	$(CURDIR)/storage/backup/postgres_dump.sh postgres geotwin

backup.scorpio: env ## Dump Scorpio PostGIS to storage/backups/scorpio/
	chmod +x $(CURDIR)/storage/backup/postgres_dump.sh
	$(CURDIR)/storage/backup/postgres_dump.sh scorpio-db scorpio

backup.garage: env ## Archive Garage Docker volumes to storage/backups/garage/
	chmod +x $(CURDIR)/storage/backup/garage_archive.sh
	$(CURDIR)/storage/backup/garage_archive.sh

backup.all: backup.postgres backup.scorpio backup.garage ## Run all local backup scripts

restore.postgres: env ## Restore geotwin Postgres from dump (FILE=storage/backups/postgres/...)
	@test -n "$(FILE)" || (echo 'Usage: make restore.postgres FILE=storage/backups/postgres/geotwin-YYYYMMDD-HHMMSS.dump' && exit 1)
	chmod +x $(CURDIR)/storage/backup/postgres_restore.sh
	$(CURDIR)/storage/backup/postgres_restore.sh "$(FILE)" postgres

scorpio.up: ## Start Scorpio NGSI-LD broker (PostGIS, no Kafka)
	$(COMPOSE) up -d scorpio-db scorpio

scorpio.up.kafka: ## Start Scorpio with Kafka (scaling-ready stack)
	$(COMPOSE) $(SCORPIO_COMPOSE_KAFKA) up -d scorpio-db scorpio-kafka scorpio

scorpio.down: ## Stop Scorpio broker stack
	-$(COMPOSE) $(SCORPIO_COMPOSE_KAFKA) stop scorpio scorpio-kafka scorpio-db
	$(COMPOSE) stop scorpio scorpio-db

scorpio.logs: ## Tail Scorpio broker logs
	$(COMPOSE) logs -f scorpio

keycloak.up: ## Start Keycloak dev server
	$(COMPOSE) up -d keycloak
	@echo "Keycloak is starting (first boot can take 1-2 minutes). Run: make keycloak.wait"

keycloak.up.solo: ## Stop heavy stacks, then start Keycloak (helps on low-memory Docker VMs)
	-$(COMPOSE) stop scorpio scorpio-db 2>/dev/null
	$(COMPOSE) up -d keycloak
	@echo "Heavy services stopped. Run: make keycloak.wait && make keycloak.setup"

keycloak.down: ## Stop Keycloak
	$(COMPOSE) stop keycloak

keycloak.logs: ## Tail Keycloak logs
	$(COMPOSE) logs -f keycloak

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

keycloak.setup: env keycloak.wait ## Update realm/clients via Admin API (optional if import file is used)
	$(CURDIR)/scripts/keycloak_setup

keycloak.roles: env keycloak.wait ## Create GeoTwin realm roles and groups (Admin API)
	PYTHONPATH=$(CURDIR) $(PYTHON) $(CURDIR)/scripts/keycloak_roles_setup.py

keycloak.reimport: ## Recreate Keycloak container and import geotwin realm from docker/keycloak/import
	$(COMPOSE) up -d --force-recreate keycloak
	@echo "Recreating Keycloak with realm import. Run: make keycloak.wait"

ckan.up: ## Start CKAN catalog stack (db, redis, solr, ckan)
	$(COMPOSE) up -d --build ckan-db ckan-redis ckan-solr ckan
	@echo "CKAN is starting (first boot can take 2-3 minutes). Run: make ckan.wait"

ckan.up.solo: ## Stop heavy stacks, then start CKAN (helps on low-memory Docker VMs)
	-$(COMPOSE) stop scorpio scorpio-db keycloak 2>/dev/null
	$(COMPOSE) up -d --build ckan-db ckan-redis ckan-solr ckan
	@echo "Heavy services stopped. Run: make ckan.wait && make ckan.setup"

ckan.down: ## Stop CKAN catalog stack
	$(COMPOSE) stop ckan ckan-solr ckan-redis ckan-db

ckan.logs: ## Tail CKAN logs
	$(COMPOSE) logs -f ckan

ckan.wait: ## Block until CKAN responds on port 5000
	@echo "Waiting for CKAN at $(CKAN_SITE_URL) (first boot with Solr can take 3-5 min on Apple Silicon) ..."
	@for i in $$(seq 1 120); do \
		if curl -fsS "$(CKAN_SITE_URL)/api/3/action/status_show" >/dev/null 2>&1; then \
			echo "CKAN is ready."; \
			exit 0; \
		fi; \
		sleep 3; \
	done; \
	echo "CKAN did not become ready. Check memory usage and run: make ckan.logs" >&2; \
	exit 1

ckan.setup: env install ckan.wait ## Bootstrap CKAN org and API token (writes CKAN_API_KEY to .env)
	PYTHONPATH=$(PYTHON_LIB_PATH) \
	$(PYTHON) $(CURDIR)/scripts/ckan_setup.py --write-env

catalog.sync: env install ## Sync dataset manifest to CKAN (requires ckan.setup)
	PYTHONPATH=$(PYTHON_LIB_PATH) \
	$(PYTHON) -m catalog --all

catalog.up: ckan.up keycloak.up ## Start CKAN and Keycloak for open data catalog development

infra.up: env ## Start Postgres, Garage, and Scorpio
	$(COMPOSE) up -d postgres garage scorpio-db scorpio

infra.down: ## Stop Postgres, Garage, and Scorpio
	-$(COMPOSE) $(SCORPIO_COMPOSE_KAFKA) stop scorpio scorpio-kafka scorpio-db
	$(COMPOSE) stop postgres garage scorpio scorpio-db

infra.logs: ## Tail Postgres, Garage, and Scorpio logs
	$(COMPOSE) logs -f postgres garage scorpio
