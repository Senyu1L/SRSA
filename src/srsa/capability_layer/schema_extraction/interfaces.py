from typing import Protocol

from srsa.contracts.models import AgentState, ParsedIntent, SchemaSubgraph


class SchemaExtractor(Protocol):
    """Resolve the relevant schema slice for the current task."""

    def extract(self, parsed_intent: ParsedIntent, state: AgentState) -> SchemaSubgraph:
        """Return a task-specific schema subgraph."""

    def update_state(self, state: AgentState) -> AgentState:
        """Attach the extracted schema subgraph to the workflow state."""
