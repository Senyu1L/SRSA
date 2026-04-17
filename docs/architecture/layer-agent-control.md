# Agent Control Layer

## Core Role

This layer is the system orchestrator. It decides which stage the current task should enter and manages task state across the full workflow.

## Submodules

### Intent Parsing and Slot Identification

- classify query type
- extract key entities and slots
- detect candidate dimensions and metrics

### Clarification Decision

- assess whether the current query is sufficiently specified
- generate targeted follow-up questions
- integrate clarification responses into task state

### Task Planning

- determine target tables
- identify join paths
- decide filters, aggregations, sorting, and grouping
- produce an intermediate reasoning plan for SQL generation

### Execution Control

- schedule retrieval and generation steps
- coordinate execution, validation, and repair
- manage retries, limits, and final output state

## State Management

The orchestration state should preserve:

- user query and dialogue history
- extracted slots
- schema routing results
- retrieved examples
- plan artifacts
- generated SQL candidates
- execution feedback
- repair history
