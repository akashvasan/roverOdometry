PYTHON ?= python3
TECTONIC ?= tectonic
ROOT := ..
BUILD := $(ROOT)/.cache/final-paper
OUTPUT := $(ROOT)/output/pdf
PAPER := FRI_Fall_2026_final

.PHONY: all assets v2 assets-v2
all: assets
	mkdir -p $(BUILD) $(OUTPUT)
	$(TECTONIC) $(PAPER).tex --outdir $(BUILD) --keep-logs
	cp $(BUILD)/$(PAPER).pdf $(OUTPUT)/$(PAPER).pdf

assets:
	cd $(ROOT) && MPLCONFIGDIR=.cache/paper-matplotlib $(PYTHON) scripts/build_paper_assets.py

v2: assets-v2
	mkdir -p $(BUILD)-v2 $(OUTPUT)
	$(TECTONIC) $(PAPER)_v2.tex --outdir $(BUILD)-v2 --keep-logs
	cp $(BUILD)-v2/$(PAPER)_v2.pdf $(OUTPUT)/$(PAPER)_v2.pdf

assets-v2:
	cd $(ROOT) && MPLCONFIGDIR=.cache/paper-matplotlib $(PYTHON) scripts/build_paper_assets_v2.py
