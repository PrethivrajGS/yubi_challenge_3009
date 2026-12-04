IMAGE ?= voiceguard-ai
PYTHON ?= python

.PHONY: build run serve test benchmark train
build:
	docker build -t $(IMAGE) .

run: build
	docker run --rm $(IMAGE) python -m scripts.demo

serve: build
	docker run --rm -p 127.0.0.1:3000:3000 -v voiceguard-data:/var/lib/voiceguard $(IMAGE)

test:
	OPENBLAS_NUM_THREADS=1 $(PYTHON) -m pytest -q

benchmark:
	OPENBLAS_NUM_THREADS=1 $(PYTHON) -m scripts.benchmark

train:
	$(PYTHON) -m scripts.generate_dataset
	OPENBLAS_NUM_THREADS=1 $(PYTHON) -m scripts.train_model
