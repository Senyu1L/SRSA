# Project Structure

## Repository Tree

```text
.
├── README.md
├── PROJECT_STRUCTURE.md
├── framework.md
├── configs/
├── data/
├── docs/
│   └── architecture/
├── experiments/
├── logs/
├── prompts/
├── src/
│   └── srsa/
└── tests/
```

## Design Principles

- Architecture first: reserve module boundaries before implementation
- Clear layering: orchestration, reasoning, and tools are separated
- Extensible modules: each major capability can evolve independently
- Traceable workflow: planning, execution, repair, and response remain observable

## Source Layout

### `src/srsa/user_layer`

Entry-facing interaction layer for receiving user questions, maintaining dialogue context references, and handling clarification turns.

### `src/srsa/agent_control`

Core orchestration layer responsible for intent parsing, clarification decisions, planning, and execution scheduling.

### `src/srsa/capability_layer`

Reasoning and generation capabilities inherited from and extending SSL-SQL, including schema extraction, retrieval, SQL generation, validation, repair, and response explanation.

### `src/srsa/tool_layer`

Infrastructure adapters for schema graph construction, vector retrieval, SQL execution, metadata management, memory, and logging.

## Supporting Layout

### `configs`

Configuration templates and environment-specific settings descriptions.

### `prompts`

Prompt assets grouped by agent role and task stage.

### `data`

Storage locations for schema metadata, retrieval corpora, business dictionaries, and evaluation assets.

### `experiments`

Experiment records, ablation notes, benchmark outputs, and analysis artifacts.

### `tests`

Reserved location for future unit, integration, and workflow tests.

### `logs`

Reserved location for runtime traces, execution feedback, and repair logs.
