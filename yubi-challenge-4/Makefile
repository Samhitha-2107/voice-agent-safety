IMAGE ?= yubi-voice-audit:latest
PY    ?= python

.PHONY: run build test demo generate-holdout clean

# ONE-COMMAND ENTRY POINT (required by the challenge): builds the container and runs end-to-end.
run: build
	docker run --rm $(IMAGE)

build:
	docker build -t $(IMAGE) .

# Run the full test suite inside the container (proves the pinned environment works).
test-docker: build
	docker run --rm $(IMAGE) python -m pytest

# Local (no Docker) shortcuts
test:
	PYTHONPATH=src $(PY) -m pytest

demo:
	PYTHONPATH=src $(PY) -m auditor.cli demo --out data/sample

generate-holdout:
	PYTHONPATH=src $(PY) -m auditor.cli generate --split holdout --seed 1001 --out data/holdout

clean:
	rm -rf data .pytest_cache .hypothesis
