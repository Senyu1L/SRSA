from __future__ import annotations

from typing import Protocol


class MetadataStore(Protocol):
    """Provide table, column, alias, and metric metadata."""

    def get_table_description(self, table_name: str) -> str | None:
        """Return the human-readable description of a table."""

    def get_column_description(self, table_name: str, column_name: str) -> str | None:
        """Return the human-readable description of a column."""

    def resolve_alias(self, alias: str) -> str | None:
        """Resolve a business alias to a canonical schema or metric name."""
