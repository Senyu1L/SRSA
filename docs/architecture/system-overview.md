# System Overview

## Positioning

SRSA extends SSL-SQL from a single-round Text-to-SQL pipeline into an agentic database question answering system.

The system is designed to support:

- natural language intent understanding
- missing-slot detection and clarification
- schema grounding and structural retrieval
- task planning before SQL generation
- execution validation and automatic repair
- natural language result explanation

## Four-Layer Architecture

### User Layer

Receives user questions and handles incomplete or ambiguous requests.

### Agent Control Layer

Manages decision flow, task decomposition, orchestration, and state transitions.

### Capability Layer

Provides schema extraction, retrieval, SQL generation, validation, repair, and explanation capabilities.

### Tool Layer

Provides schema graph, vector search, SQL execution, metadata, memory, and observability support.

## System Goal

Transform SQL generation into a closed-loop task completion process for database question answering.
