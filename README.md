# SRSA

Schema-Retrieval SQL Agent (SRSA) is an agentic Text-to-SQL system extended from SSL-SQL.

This repository now contains a runnable SRSA prototype with:

- real CSpider SQLite database integration
- configurable OpenAI-compatible LLM access
- fallback example-based execution when no live LLM is configured
- interactive ChatBI-style web UI

## Current Scope

- Define the four-layer system architecture
- Provide shared contracts and interface definitions
- Provide a runnable workflow over real CSpider SQLite databases
- Provide an optional live LLM path through an OpenAI-compatible API
- Prepare directories for configuration, prompts, data assets, experiments, and logs

## Architecture Layers

- User Layer
- Agent Control Layer
- Capability Layer
- Tool Layer

## Main References

- [framework.md](./framework.md)
- [PROJECT_STRUCTURE.md](./PROJECT_STRUCTURE.md)
- [docs/architecture/system-overview.md](./docs/architecture/system-overview.md)
- [src/srsa/interfaces.md](./src/srsa/interfaces.md)

## Run The Skeleton

```bash
PYTHONPATH=src python3 -m srsa --db-id concert_singer "我们有多少歌手？"
```

## Run The Web UI

```bash
PYTHONPATH=src python3 -m srsa.server --host 127.0.0.1 --port 8000
```

Then open `http://127.0.0.1:8000`.

You can also use the bundled launcher:

```bash
./scripts/run_web.sh
```

## Real Runtime Configuration

The runtime reads these environment variables. It also auto-loads repo-root `.env` and `.env.local` files, so you do not need to export them in every shell.

```bash
export SRSA_DATASET_ROOT=/path/to/CSpider
export SRSA_DEFAULT_DB_ID=concert_singer
export SRSA_OPENAI_BASE_URL=https://dashscope.aliyuncs.com/compatible-mode/v1
export SRSA_OPENAI_API_KEY=...
export SRSA_OPENAI_MODEL=qwen-plus
```

If `SRSA_OPENAI_API_KEY` and `SRSA_OPENAI_MODEL` are not set, SRSA falls back to retrieved CSpider examples and rule-based orchestration.

DashScope-compatible aliases are also supported:

```bash
export DASHSCOPE_API_KEY=...
export DASHSCOPE_MODEL=qwen-plus
```

Recommended setup:

```bash
cp .env.example .env
```

Then edit `.env` and set your real `DASHSCOPE_API_KEY`, after which you can start the web server directly:

```bash
./scripts/run_web.sh
```

## Run Smoke Tests

```bash
PYTHONPATH=src python3 -m unittest tests/test_smoke.py
```
