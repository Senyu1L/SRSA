from __future__ import annotations

from typing import Protocol

from srsa.contracts.models import AgentState, SQLCandidate, SchemaSubgraph, TaskPlan


class SQLGenerator(Protocol):
    """Generate SQL from planning artifacts and schema context."""

    def generate(
        self,
        plan: TaskPlan,
        schema_subgraph: SchemaSubgraph,
        examples_sql: list[str] | None = None,
    ) -> SQLCandidate:
        """Return the initial SQL draft."""

    def update_state(self, state: AgentState) -> AgentState:
        """Attach the generated SQL candidate to the workflow state."""
