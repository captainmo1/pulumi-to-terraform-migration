# Entry points for local work. Nothing here touches AWS unless its name says so (publish-*).
# CLI versions come from mise.toml (activate mise, or prefix with `mise exec --`); see docs/versions.md.
SHELL := /bin/bash
.DEFAULT_GOAL := help

# Also set by mise.toml; repeated so `make` works without mise activated.
export AWS_PROFILE ?= p2tf
export AWS_REGION  ?= eu-north-1

PRE_COMMIT_VERSION := 4.7.0
RUFF_VERSION       := 0.17.6
PRE_COMMIT := uvx pre-commit@$(PRE_COMMIT_VERSION)
RUFF       := uvx ruff@$(RUFF_VERSION)
UV         := uv

APP_DIST    := dist/write-counter.tar.gz
COMPOSE     := docker compose -f app/compose.yaml
LOCAL_DB    := postgresql://app:local-dev-only@127.0.0.1:5432/writecounter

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
test: app-test scripts-test ## Run all local tests (no Docker, no AWS)

.PHONY: scripts-test
scripts-test: ## Tests for scripts/ (gen_imports.py, on sanitized fixtures)
	cd scripts && $(UV) run --frozen pytest -q

.PHONY: gen-imports
gen-imports: ## Import blocks + report: make gen-imports STACK=data [WAVE=pilot] OUT=terraform/data
	@test -n "$(STACK)" -a -n "$(OUT)" || { echo "usage: make gen-imports STACK=<project> [WAVE=<wave>] OUT=<layer dir>"; exit 1; }
	@mkdir -p build/imports
	pulumi -C pulumi/$(STACK) stack export --stack prod --file $(CURDIR)/build/imports/$(STACK).stack-export.json
	$(UV) run --project scripts python scripts/gen_imports.py \
		--export build/imports/$(STACK).stack-export.json --mapping scripts/import-mapping.yaml \
		--stack $(STACK) $(if $(WAVE),--wave $(WAVE)) \
		--account-expr data.aws_caller_identity.current.account_id \
		--imports-out $(OUT)/imports.tf --report-out build/imports/$(STACK)$(if $(WAVE),-$(WAVE))-report.md

## ---- app -------------------------------------------------------------------

.PHONY: app-test
app-test: ## Unit tests for the app (in-memory store)
	cd app && $(UV) run --frozen pytest -q

.PHONY: app-test-integration
app-test-integration: ## Store tests against the compose Postgres
	$(COMPOSE) up -d --wait postgres
	cd app && TEST_DATABASE_URL=$(LOCAL_DB) $(UV) run --frozen pytest -q -m integration

.PHONY: app-up
app-up: ## Start nginx + app + postgres locally on http://localhost:8080
	$(COMPOSE) up -d --build --wait

.PHONY: app-down
app-down: ## Stop the local stack and delete its data
	$(COMPOSE) down -v

.PHONY: app-smoke
app-smoke: ## End-to-end smoke test through nginx (needs app-up)
	./app/smoke.sh http://localhost:8080

.PHONY: app-dist
app-dist: ## Build the deployable tarball (aarch64 / CPython 3.12 wheels vendored in)
	rm -rf build/app dist && mkdir -p build/app/write-counter dist
	cd app && $(UV) export --frozen --no-dev --no-emit-project --format requirements.txt -o ../build/app/requirements.txt -q
	cd app && $(UV) build --wheel --out-dir ../build/app/wheel -q
	$(UV) pip install -q --target build/app/write-counter/vendor --python-version 3.12 \
		--python-platform aarch64-manylinux_2_28 --only-binary :all: -r build/app/requirements.txt
	$(UV) pip install -q --target build/app/write-counter/vendor --python-version 3.12 \
		--python-platform aarch64-manylinux_2_28 --no-deps build/app/wheel/*.whl
	cp -R app/nginx app/deploy build/app/write-counter/
	git log -1 --format=%h -- app > build/app/write-counter/VERSION
	COPYFILE_DISABLE=1 tar --no-xattrs -czf $(APP_DIST) -C build/app write-counter
	@echo "built $(APP_DIST) ($$(cat build/app/write-counter/VERSION))"

.PHONY: publish-app
publish-app: app-dist ## [AWS] Upload the tarball: make publish-app ARTIFACT_BUCKET=<bucket>
	@test -n "$(ARTIFACT_BUCKET)" || { echo "set ARTIFACT_BUCKET=\$$(pulumi -C pulumi/data stack output artifact_bucket --stack prod)"; exit 1; }
	@test -z "$$(git status --porcelain -- app)" || { echo "commit app/ first: the tarball is stamped with its last commit"; exit 1; }
	@# Upload once, then point app/write-counter.tar.gz at it with a server-side copy: half the
	@# upload, and new instances only ever see a release that finished uploading.
	AWS_RETRY_MODE=adaptive AWS_MAX_ATTEMPTS=10 aws s3 cp --only-show-errors $(APP_DIST) \
		s3://$(ARTIFACT_BUCKET)/app/releases/write-counter-$$(cat build/app/write-counter/VERSION).tar.gz
	AWS_RETRY_MODE=adaptive AWS_MAX_ATTEMPTS=10 aws s3 cp --only-show-errors \
		s3://$(ARTIFACT_BUCKET)/app/releases/write-counter-$$(cat build/app/write-counter/VERSION).tar.gz \
		s3://$(ARTIFACT_BUCKET)/app/write-counter.tar.gz
	@echo "published write-counter-$$(cat build/app/write-counter/VERSION) to s3://$(ARTIFACT_BUCKET)/app/"

.PHONY: pulumi-check
pulumi-check: ## Every legacy Pulumi project carries an identical tagging.py
	@for f in pulumi/*/tagging.py; do cmp -s "$$f" pulumi/network/tagging.py || { echo "$$f differs from pulumi/network/tagging.py"; exit 1; }; done
	@echo "tagging.py identical in: $$(ls -d pulumi/*/ | tr '\n' ' ')"

## ---- verify ----------------------------------------------------------------

.PHONY: metrics-up
metrics-up: ## Local VictoriaMetrics + Grafana for the load graph (http://localhost:3000)
	docker compose -f verify/metrics/compose.yaml up -d --wait

.PHONY: metrics-down
metrics-down: ## Stop the local metrics stack (keeps its data volume)
	docker compose -f verify/metrics/compose.yaml down

.PHONY: check
check: lint pulumi-check test ## Everything that must pass before a commit
