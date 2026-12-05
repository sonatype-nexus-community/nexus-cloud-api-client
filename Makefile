# Makefile for nexus-cloud-api-client
#
# Targets:
#   spec        - Fetch and patch the OpenAPI spec (requires update-spec.py from another agent)
#   generate    - Generate Go client code
#   verify      - Run Go build, vet, and tests
#   all         - spec, generate, verify
#   clean       - Remove generated output
#   bump-version - Set the next date-based VERSION (1.YYYYMM.PATCH)
#   help        - Show this help

.PHONY: spec generate verify all clean bump-version help

SPEC_PATH ?= ./spec/openapi.yaml
OUT_DIR ?= ./out/go

spec:
	@echo "Running spec update..."
	python update-spec.py

generate:
	@echo "Generating client code..."
	./scripts/generate.sh

verify:
	@echo "Verifying generated code..."
	./scripts/verify-go.sh

all: spec generate verify

clean:
	@echo "Cleaning generated output..."
	rm -rf out/
	rm -rf .cache/

bump-version:
	@echo "Setting next date-based version..."
	@./scripts/bump-version.sh
	@echo "Version is now $$(cat VERSION)"

help:
	@echo "Makefile for nexus-cloud-api-client"
	@echo ""
	@echo "Targets:"
	@echo "  spec        - Fetch and patch the OpenAPI spec (requires update-spec.py)"
	@echo "  generate    - Generate Go client code"
	@echo "  verify      - Run Go build, vet, and tests"
	@echo "  all         - spec, generate, verify"
	@echo "  clean       - Remove generated output"
	@echo "  bump-version - Set the next date-based VERSION (1.YYYYMM.PATCH)"
	@echo "  help        - Show this help"
	@echo ""
	@echo "Environment variables:"
	@echo "  SPEC_PATH   - Path to OpenAPI spec (default: ./spec/openapi.yaml)"
	@echo "  OUT_DIR     - Output directory (default: ./out/go)"
