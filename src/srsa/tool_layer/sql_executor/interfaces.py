from typing import Protocol

from srsa.contracts.models import ExecutionResult


class SQLExecutor(Protocol):
    """Execute SQL against a configured data source."""

    def execute(self, sql: str) -> ExecutionResult:
        """Execute a SQL statement and return normalized results."""
