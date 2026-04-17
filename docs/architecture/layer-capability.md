# Capability Layer

## Purpose

This layer contains the reasoning and generation capabilities that power the agent workflow.

## Modules

### Schema Element Extraction

- identify relevant tables and columns
- narrow the schema search space
- construct a task-specific schema subgraph

### Structural Example Retrieval

- retrieve semantically similar examples
- emphasize SQL structural similarity
- support joins, grouping, nesting, having, and set operations

### Complexity-Aware Generation

- use lightweight prompts for simple queries
- use relation-constrained prompting for multi-table queries
- use stepwise prompting for difficult SQL generation

### SQL Validation and Self-Repair

- execute generated SQL
- capture syntax and semantic failures
- iteratively repair SQL using execution feedback

### Result Explanation

- summarize query intent and result meaning
- explain metric definitions when needed
- optionally expose SQL and reasoning path to users
