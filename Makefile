.PHONY: help install lint format typecheck test clean run-server run-client build publish build-payload

# Python environment variables
PYTHON := python3
VENV := venv
BIN := $(VENV)/bin
PIP := $(BIN)/pip

# Package configuration
PACKAGE := ghostshell
BIN_NAME := ghostshell
VERSION := $(shell grep -m 1 "version =" pyproject.toml | cut -d '"' -f 2)
PROJECT_DIR := $(CURDIR)

# Payload configuration
PAYLOAD_HOST ?= 127.0.0.1
PAYLOAD_PORT ?= 5555
PAYLOAD_BASE_NAME := ghostshell-client
PAYLOAD_NAME := $(PAYLOAD_BASE_NAME)-$(VERSION)

help:
	@echo "Usage: make [target] [variables]"
	@echo ""
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-15s\033[0m %s\n", $$1, $$2}'

install: ## Setup virtual environment and install dependencies
	$(PYTHON) -m venv $(VENV)
	$(PIP) install --upgrade pip
	$(PIP) install -e ".[dev]"

lint: ## Run static analysis checks
	$(BIN)/ruff check $(PACKAGE)/ tests/

format: ## Apply automated code formatting
	$(BIN)/ruff check --fix $(PACKAGE)/ tests/
	$(BIN)/ruff format $(PACKAGE)/ tests/

typecheck: ## Run static type checking
	$(BIN)/mypy $(PACKAGE)/

test: ## Run automated test suite
	$(BIN)/pytest -v

build: ## Build the Python package for distribution
	rm -rf dist/
	$(BIN)/python -m build

build-payload: ## Generate background client (Usage: make build-payload PAYLOAD_HOST=x PAYLOAD_PORT=y)
	@echo "Building background payload for $(PAYLOAD_HOST):$(PAYLOAD_PORT)..."
	@echo "import os; os.environ['GHOSTSHELL_HOST']='$(PAYLOAD_HOST)'; os.environ['GHOSTSHELL_PORT']='$(PAYLOAD_PORT)';" > build_env.py
	@cat "$(PACKAGE)/client_payload.py" >> build_env.py
	"$(BIN)/pyinstaller" --noconsole --onefile --name "$(PAYLOAD_NAME)" --distpath bin/ --clean build_env.py
	@rm build_env.py
	@echo "Payload generated in bin/$(PAYLOAD_NAME)"

publish: build ## Build and publish the package to PyPI
	$(BIN)/twine upload dist/*

run-server: ## Start the GhostShell server
	$(BIN)/$(BIN_NAME) -v

run-client: ## Start the GhostShell client
	$(BIN)/$(BIN_NAME) -c -v

clean: ## Remove all build artifacts, environments, and caches
	rm -rf $(VENV)
	rm -rf .ruff_cache
	rm -rf .mypy_cache
	rm -rf *.egg-info
	rm -rf dist/
	rm -rf build/
	rm -rf bin/
	rm -rf *.spec
	find . -type d -name "__pycache__" -exec rm -rf {} +
