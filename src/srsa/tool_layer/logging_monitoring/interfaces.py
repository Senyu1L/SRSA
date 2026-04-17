from typing import Protocol

from srsa.contracts.models import AgentState
from srsa.contracts.runtime import LogEvent


class LoggingMonitor(Protocol):
    """Record workflow traces and monitoring events."""

    def log_event(self, event: LogEvent) -> None:
        """Record a single workflow event."""

    def snapshot_state(self, state: AgentState) -> None:
        """Persist a state snapshot for observability or debugging."""
