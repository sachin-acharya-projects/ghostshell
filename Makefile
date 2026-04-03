.PHONY: install lint format typecheck clean run-server run-client build publish

# Python environment variables
PYTHON := python3
VENV := venv
BIN := $(VENV)/bin
PIP := $(BIN)/pip

# Define the package directory
PACKAGE := ghostshell
BIN_NAME := ghostshell

# Create virtual environment and install dependencies
install:
	$(PYTHON) -m venv $(VENV)
	$(PIP) install --upgrade pip
	$(PIP) install -e .
	$(PIP) install ruff mypy build twine

# Run linters
lint:
	$(BIN)/ruff check $(PACKAGE)/

# Apply formatting fixes
format:
	$(BIN)/ruff check --fix $(PACKAGE)/
	$(BIN)/ruff format $(PACKAGE)/

# Run static type checking
typecheck:
	$(BIN)/mypy $(PACKAGE)/

# Build the package
build:
	rm -rf dist/
	$(BIN)/python -m build

# Publish to PyPI
publish: build
	$(BIN)/twine upload dist/*

# Start the server
run-server:
	$(BIN)/$(BIN_NAME) -v

# Start the client
run-client:
	$(BIN)/$(BIN_NAME) -c -v

# Clean build artifacts
clean:
	rm -rf $(VENV)
	rm -rf .ruff_cache
	rm -rf .mypy_cache
	rm -rf *.egg-info
	find . -type d -name "__pycache__" -exec rm -rf {} +
