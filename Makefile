COMPOSE := docker compose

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

ifneq (,$(wildcard .env))
include .env
export
endif

.PHONY: help env postgres.up postgres.down postgres.logs postgres.build postgres.reset \
	garage.up garage.down garage.logs garage.setup infra.up infra.down infra.logs keycloak

help: ## Show this help message
	@grep -h -E '^[a-zA-Z0-9_.-]+:.*?## .*$$' $(MAKEFILE_LIST) | \
		awk 'BEGIN {FS = ":.*?## "}; {printf "\033[36m%-20s\033[0m %s\n", $$1, $$2}'

env: ## Copy .env.example to .env if missing
	@test -f .env || cp .env.example .env
	@echo ".env is ready (edit credentials before starting services)."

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

garage.setup: env ## Allow public read on the Garage media bucket (direct object URLs)
	python3 $(CURDIR)/scripts/garage_setup.py

superset: ## Fetch apache superset
	git clone --depth=1  https://github.com/apache/superset.git docker/superset

superset.up: ## Start Superset
	cd docker/superset && docker compose -f docker-compose-non-dev.yml up

superset.down: ## Start Superset
	cd docker/superset && docker compose -f docker-compose-non-dev.yml down

infra.up: env ## Start Postgres and Garage
	$(COMPOSE) up -d postgres garage

infra.down: ## Stop Postgres and Garage
	$(COMPOSE) stop postgres garage

infra.logs: ## Tail Postgres and Garage logs
	$(COMPOSE) logs -f postgres garage

keycloak: ## Run Keycloak dev server (foreground)
	docker run --rm \
		-p $(KEYCLOAK_BIND_HOST):$(KEYCLOAK_PORT):8080 \
		-e KC_BOOTSTRAP_ADMIN_USERNAME=$(KEYCLOAK_ADMIN_USERNAME) \
		-e KC_BOOTSTRAP_ADMIN_PASSWORD=$(KEYCLOAK_ADMIN_PASSWORD) \
		$(KEYCLOAK_IMAGE) start-dev
