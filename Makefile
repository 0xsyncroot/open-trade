.PHONY: dev build test deploy deploy-skill logs clean setup stop restart status lint fmt backup help

# Default target
help: ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | awk 'BEGIN {FS = ":.*?## "}; {printf "\033[36m%-20s\033[0m %s\n", $$1, $$2}'

# ===== Setup & Dev =====

setup: ## First-time setup: create .env, start infra, apply index templates
	@bash scripts/setup.sh

dev: ## Start all services in development mode (hot reload)
	docker compose -f docker-compose.yml -f docker-compose.dev.yml up --build

dev-detach: ## Start dev services in background
	docker compose -f docker-compose.yml -f docker-compose.dev.yml up --build -d

dev-infra: ## Start only infrastructure (OpenSearch, Redis, monitoring)
	docker compose up -d opensearch-node1 redis prometheus grafana node-exporter

# ===== Build =====

build: ## Build all Docker images
	docker compose build

build-engine: ## Build trading engine image
	docker compose build trading-engine

build-pipeline: ## Build data pipeline image
	docker compose build data-pipeline

build-frontend: ## Build frontend image
	docker compose build frontend

# ===== Test =====

test: test-engine test-pipeline test-frontend ## Run all tests

test-engine: ## Run trading engine tests
	cd trading_engine && python -m pytest --cov -v

test-pipeline: ## Run data pipeline tests
	cd data-pipeline && python -m pytest --cov -v

test-frontend: ## Run frontend tests
	cd frontend && npm test -- --passWithNoTests

test-integration: ## Run integration tests (requires running infra)
	python -m pytest tests/integration/ -v

test-env-up: ## Start test environment (single-node OpenSearch + Redis)
	docker compose -f docker/docker-compose.test.yml up -d --wait

test-env-down: ## Stop test environment
	docker compose -f docker/docker-compose.test.yml down -v

lint: ## Lint all code
	ruff check trading_engine/ data-pipeline/
	cd frontend && npm run lint

fmt: ## Format all Python code
	ruff format trading_engine/ data-pipeline/

# ===== Deploy =====

deploy: ## Build and start all services in production mode
	docker compose up --build -d

deploy-skill: ## Deploy ZeroClaw skill (symlink to ~/.zeroclaw/workspace/skills/)
	@bash scripts/deploy-skill.sh

deploy-pull: ## Pull latest images and restart
	docker compose pull
	docker compose up -d

# ===== Operations =====

logs: ## Tail logs from all services
	docker compose logs -f

logs-engine: ## Tail trading engine logs
	docker compose logs -f trading-engine

logs-pipeline: ## Tail data pipeline logs
	docker compose logs -f data-pipeline

logs-frontend: ## Tail frontend logs
	docker compose logs -f frontend

logs-opensearch: ## Tail OpenSearch logs
	docker compose logs -f opensearch-node1 opensearch-node2

status: ## Show status of all services
	docker compose ps

stop: ## Stop all services
	docker compose down

restart: ## Restart all services
	docker compose down
	docker compose up -d

restart-engine: ## Restart trading engine only
	docker compose restart trading-engine

restart-pipeline: ## Restart data pipeline only
	docker compose restart data-pipeline

# ===== Cleanup =====

clean: ## Stop services and remove containers
	docker compose down --remove-orphans

clean-volumes: ## Stop services, remove containers AND data volumes
	docker compose down -v --remove-orphans

clean-images: ## Remove all project Docker images
	docker compose down --rmi all --remove-orphans

clean-all: clean-volumes clean-images ## Full cleanup: containers, volumes, images

# ===== Monitoring =====

open-grafana: ## Open Grafana in browser
	@echo "Grafana: http://localhost:3001 (admin/admin)"

open-prometheus: ## Open Prometheus in browser
	@echo "Prometheus: http://localhost:9090"

open-dashboards: ## Open OpenSearch Dashboards in browser
	@echo "OpenSearch Dashboards: http://localhost:5601"

# ===== OpenSearch =====

os-health: ## Check OpenSearch cluster health
	@curl -sk https://localhost:9200/_cluster/health?pretty -u admin:$${OPENSEARCH_PASSWORD:-OpenTrade2025Secure}

os-indices: ## List OpenSearch indices
	@curl -sk https://localhost:9200/_cat/indices?v -u admin:$${OPENSEARCH_PASSWORD:-OpenTrade2025Secure}

os-templates: ## Apply index templates to OpenSearch
	@bash scripts/setup.sh

# ===== Backup =====

backup: ## Backup OpenSearch indices and Redis data
	@bash scripts/backup.sh

health: ## Check health of all services
	@bash scripts/health-check.sh
