# SRSA Interface Map

This file maps architecture modules to interface definition files.

## Shared Contracts

- `src/srsa/contracts/enums.py`
- `src/srsa/contracts/models.py`
- `src/srsa/contracts/runtime.py`
- `src/srsa/contracts/errors.py`

## User Layer

- `src/srsa/user_layer/interfaces.py`

## Agent Control Layer

- `src/srsa/agent_control/intent_parser/interfaces.py`
- `src/srsa/agent_control/clarification/interfaces.py`
- `src/srsa/agent_control/planner/interfaces.py`
- `src/srsa/agent_control/execution_controller/interfaces.py`

## Capability Layer

- `src/srsa/capability_layer/schema_extraction/interfaces.py`
- `src/srsa/capability_layer/structural_retrieval/interfaces.py`
- `src/srsa/capability_layer/sql_generation/interfaces.py`
- `src/srsa/capability_layer/validation_repair/interfaces.py`
- `src/srsa/capability_layer/result_explanation/interfaces.py`

## Tool Layer

- `src/srsa/tool_layer/schema_graph/interfaces.py`
- `src/srsa/tool_layer/vector_retrieval/interfaces.py`
- `src/srsa/tool_layer/sql_executor/interfaces.py`
- `src/srsa/tool_layer/metadata_store/interfaces.py`
- `src/srsa/tool_layer/conversation_memory/interfaces.py`
- `src/srsa/tool_layer/logging_monitoring/interfaces.py`
