from typing import Protocol

from srsa.contracts.models import AgentState, ParsedIntent, RetrievedExample, SchemaSubgraph


class StructuralRetriever(Protocol):
    """Retrieve semantically and structurally similar examples."""

    def retrieve(
        self,
        parsed_intent: ParsedIntent,
        schema_subgraph: SchemaSubgraph,
        top_k: int = 5,
    ) -> list[RetrievedExample]:
        """Return structurally relevant question-SQL references."""

    def update_state(self, state: AgentState) -> AgentState:
        """Attach retrieval results to the workflow state."""
