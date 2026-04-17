# Workflow

## End-to-End Stages

1. Receive user query
2. Parse intent and extract slots
3. Detect missing information and clarify
4. Extract schema subgraph
5. Retrieve structural examples
6. Build task plan
7. Generate SQL
8. Execute and validate SQL
9. Repair SQL iteratively if needed
10. Generate final natural language answer

## Workflow Characteristics

- Supports single-turn and multi-turn interaction
- Uses planning before SQL generation for controllability
- Uses execution feedback for closed-loop repair
- Produces both SQL results and human-readable explanations
