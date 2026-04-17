from typing import Protocol

from srsa.contracts.models import SchemaSubgraph


class SchemaGraphTool(Protocol):
    """Access schema graph structure and relation paths."""

    def get_neighbors(self, table_name: str) -> list[str]:
        """Return directly connected tables."""

    def extract_subgraph(self, seed_entities: list[str], max_hops: int = 2) -> SchemaSubgraph:
        """Build a task-specific schema subgraph from seed entities."""
