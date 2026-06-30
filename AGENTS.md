This file provides guidance to LLM model when working with code in this repository.

## Commands

```bash
# Install dependencies
uv sync

# Run directly via uv (equivalent to summarizer)
uv run summarizer <input>

# Lint
ruff check
ruff format
```

## Run tests

Tests live in `tests/`. Run with:

```bash
uv run pytest
```

## Design

The tool is a lightweight wrapper around the `llm` CLI (https://llm.datasette.io/).
It extracts text from URLs using `trafilatura` and passes it to `llm` via temporary files.

The default model is read from `~/datasette.llm/default_model.txt` if available.
The default prompt is configured for tech article summarization and TTS extraction for macOS.
