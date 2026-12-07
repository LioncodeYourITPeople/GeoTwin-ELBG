ROOT := $(abspath $(dir $(lastword $(MAKEFILE_LIST)))/../..)
KSERVE := $(abspath $(dir $(lastword $(MAKEFILE_LIST)))/..)
PYTHON ?= $(ROOT)/.venv/bin/python
IMAGE_NAME ?= geotwin-random-forest-risk
TAG ?= v1
REGISTRY ?= ain-registry-int.ldttoolbox.app/user1/ai-models-registry
INFER_SRC ?= $(KSERVE)/infer_classifier.py

.PHONY: check release bd tag push publish serve

check:
	$(PYTHON) $(KSERVE)/check_runner.py $(abspath $(dir $(lastword $(MAKEFILE_LIST))))

release:
	rm -rf release
	mkdir -p release
	cp main.py model.json requirements.txt Procfile .python-version README.md Dockerfile release/
	cp $(KSERVE)/common.py release/common.py
	cp $(INFER_SRC) release/infer.py
	if [ -d artifacts ]; then cp -R artifacts release/artifacts; fi

bd: release
	@if command -v pack >/dev/null 2>&1; then \
		pack build $(IMAGE_NAME):$(TAG) --builder=heroku/builder:24 --path release/; \
	else \
		echo "pack is not installed; building with docker"; \
		docker build -t $(IMAGE_NAME):$(TAG) release; \
	fi

tag:
	docker tag $(IMAGE_NAME):$(TAG) $(REGISTRY)/$(IMAGE_NAME):$(TAG)

push: tag
	docker push $(REGISTRY)/$(IMAGE_NAME):$(TAG)

publish:
	@$(PYTHON) $(KSERVE)/publish_status.py $(IMAGE_NAME):$(TAG); test $$? -eq 0 && $(MAKE) push || true

serve:
	$(PYTHON) main.py
