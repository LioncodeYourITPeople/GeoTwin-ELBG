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

.PHONY: help env postgres.up postgres.down postgres.logs postgres.build postgres.reset \
	garage.up garage.down garage.logs garage.setup scorpio.up scorpio.up.kafka scorpio.down scorpio.logs \
	infra.up infra.down infra.logs keycloak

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

scorpio.up: ## Start Scorpio NGSI-LD broker (PostGIS, no Kafka)
	$(COMPOSE) up -d scorpio-db scorpio

scorpio.up.kafka: ## Start Scorpio with Kafka (scaling-ready stack)
	$(COMPOSE) $(SCORPIO_COMPOSE_KAFKA) up -d scorpio-db scorpio-kafka scorpio

scorpio.down: ## Stop Scorpio broker stack
	-$(COMPOSE) $(SCORPIO_COMPOSE_KAFKA) stop scorpio scorpio-kafka scorpio-db
	$(COMPOSE) stop scorpio scorpio-db

scorpio.logs: ## Tail Scorpio broker logs
	$(COMPOSE) logs -f scorpio

superset: ## Fetch apache superset
	git clone --depth=1  https://github.com/apache/superset.git docker/superset

superset.up: ## Start Superset
	cd docker/superset && docker compose -f docker-compose-non-dev.yml up

superset.down: ## Start Superset
	cd docker/superset && docker compose -f docker-compose-non-dev.yml down

infra.up: env ## Start Postgres, Garage, and Scorpio
	$(COMPOSE) up -d postgres garage scorpio-db scorpio

infra.down: ## Stop Postgres, Garage, and Scorpio
	-$(COMPOSE) $(SCORPIO_COMPOSE_KAFKA) stop scorpio scorpio-kafka scorpio-db
	$(COMPOSE) stop postgres garage scorpio scorpio-db

infra.logs: ## Tail Postgres, Garage, and Scorpio logs
	$(COMPOSE) logs -f postgres garage scorpio

keycloak: ## Run Keycloak dev server (foreground)
	docker run --rm \
		-p $(KEYCLOAK_BIND_HOST):$(KEYCLOAK_PORT):8080 \
		-e KC_BOOTSTRAP_ADMIN_USERNAME=$(KEYCLOAK_ADMIN_USERNAME) \
		-e KC_BOOTSTRAP_ADMIN_PASSWORD=$(KEYCLOAK_ADMIN_PASSWORD) \
		$(KEYCLOAK_IMAGE) start-dev
