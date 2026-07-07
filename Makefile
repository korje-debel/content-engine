.PHONY: help install lint format typecheck test check build serve mcp clean

help:            ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | \
	  awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-12s\033[0m %s\n", $$1, $$2}'

install:         ## Install with all dev + optional extras
	pip install -e ".[dev,llm,api,mcp]"

lint:            ## Ruff lint + format check
	ruff check src tests
	ruff format --check src tests

format:          ## Auto-format with ruff
	ruff format src tests
	ruff check --fix src tests

typecheck:       ## Pyright type check
	pyright src

test:            ## Run the test suite
	pytest -q

check: lint typecheck test  ## Run the full quality gate

build:           ## Build sdist + wheel
	python -m build

serve:           ## Run the HTTP API
	ce-serve

mcp:             ## Run the MCP server (stdio)
	ce-mcp

clean:           ## Remove build artifacts and caches
	rm -rf dist build *.egg-info .pytest_cache .ruff_cache
	find . -type d -name __pycache__ -exec rm -rf {} +
