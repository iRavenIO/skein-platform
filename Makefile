.PHONY: check fmt

PACKAGES := $(patsubst %/pyproject.toml,%,$(wildcard packages/*/pyproject.toml))
TEMPLATES := $(patsubst %/pyproject.toml,%,$(wildcard templates/*/pyproject.toml))

# No network, no Docker, no cluster.
check:
	uv run ruff check .
	uv run ruff format --check .
	uv run mypy scripts tests
	@set -e; for folder in $(PACKAGES) $(TEMPLATES); do \
	  echo "mypy $$folder"; MYPYPATH=$$folder/src uv run mypy $$folder/src $$folder/tests; \
	done
	uv run pytest -q
	uv run skein lint $(PACKAGES) $(TEMPLATES)
	uv run skein docs $(PACKAGES) --out wiki/ --check

fmt:
	uv run ruff format .
	uv run ruff check --fix .
