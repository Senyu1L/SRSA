from __future__ import annotations

from typing import Protocol

from srsa.contracts.models import AgentState, ParsedIntent, SchemaSubgraph, TaskPlan


class TaskPlanner(Protocol):
    """Build an intermediate SQL-oriented plan before generation."""

    def plan(
        self,
        parsed_intent: ParsedIntent,
        schema_subgraph: SchemaSubgraph,
        examples_context: list[str] | None = None,
    ) -> TaskPlan:
        """Produce a plan from user intent, schema context, and examples."""

    def update_state(self, state: AgentState) -> AgentState:
        """Attach the generated plan to the workflow state."""
