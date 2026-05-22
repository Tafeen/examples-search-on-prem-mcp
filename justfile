default:
	@just --list

start:
	uv run search-on-prem-mcp

stop:
	@echo "stdio MCP server stops when the client process exits"

wipe:
	rm -rf .venv .ruff_cache .pytest_cache dist build *.egg-info

test-e2e:
	uv run pytest

test:
	uv run pytest

lint-format:
	uv run ruff format .
	uv run ruff check . --fix
