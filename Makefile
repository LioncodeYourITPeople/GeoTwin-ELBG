COMPOSE := docker compose

KEYCLOAK_BIND_HOST ?= 127.0.0.1
KEYCLOAK_PORT ?= 8080
KEYCLOAK_ADMIN_USERNAME ?= admin
KEYCLOAK_ADMIN_PASSWORD ?= admin
KEYCLOAK_IMAGE ?= quay.io/keycloak/keycloak:26.6.3

ifneq (,$(wildcard .env))
include .env
export
endif

.PHONY: help postgres.up postgres.down postgres.logs postgres.build postgres.reset keycloak

help: ## Show this help message
	@grep -h -E '^[a-zA-Z0-9_.-]+:.*?## .*$$' $(MAKEFILE_LIST) | \
		awk 'BEGIN {FS = ":.*?## "}; {printf "\033[36m%-20s\033[0m %s\n", $$1, $$2}'

postgres.up: ## Start Postgres (ParadeDB + TimescaleDB)
	$(COMPOSE) up -d postgres

postgres.down: ## Stop Postgres
	$(COMPOSE) down

postgres.logs: ## Tail Postgres logs
	$(COMPOSE) logs -f postgres

postgres.build: ## Rebuild Postgres image
	$(COMPOSE) build postgres

postgres.reset: ## Stop Postgres and delete persisted data
	$(COMPOSE) down -v

keycloak: ## Run Keycloak dev server (foreground)
	docker run --rm \
		-p $(KEYCLOAK_BIND_HOST):$(KEYCLOAK_PORT):8080 \
		-e KC_BOOTSTRAP_ADMIN_USERNAME=$(KEYCLOAK_ADMIN_USERNAME) \
		-e KC_BOOTSTRAP_ADMIN_PASSWORD=$(KEYCLOAK_ADMIN_PASSWORD) \
		$(KEYCLOAK_IMAGE) start-dev
