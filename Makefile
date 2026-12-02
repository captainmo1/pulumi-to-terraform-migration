# Entry points for local work. Nothing here touches AWS unless its name says so (publish-*).
# Tool versions are pinned in docs/versions.md.
SHELL := /bin/bash
.DEFAULT_GOAL := help

PRE_COMMIT_VERSION := 4.7.0
RUFF_VERSION       := 0.17.6
PRE_COMMIT := uvx pre-commit@$(PRE_COMMIT_VERSION)
RUFF       := uvx ruff@$(RUFF_VERSION)

.PHONY: help
help: ## List targets
	@grep -E '^[a-zA-Z0-9_-]+:.*?## ' $(MAKEFILE_LIST) | awk -F':.*?## ' '{printf "  %-22s %s\n", $$1, $$2}'

.PHONY: hooks
hooks: ## Install the git pre-commit hook
	$(PRE_COMMIT) install

.PHONY: lint
lint: ## Run all pre-commit hooks on every file (fmt, tflint, ruff, gitleaks)
	$(PRE_COMMIT) run --all-files

.PHONY: fmt
fmt: ## Format Python and Terraform
	$(RUFF) format .
	$(RUFF) check --fix .
	terraform fmt -recursive

.PHONY: test
test: ## Run all local tests
	@echo "no tests yet"

.PHONY: check
check: lint test ## Everything that must pass before a commit
