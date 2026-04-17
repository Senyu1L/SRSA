from __future__ import annotations

from typing import Protocol

from srsa.contracts.models import AgentState, ParsedIntent, UserQuery


class IntentParser(Protocol):
    """Classify query type and extract task slots."""

    def parse(self, query: UserQuery, dialogue_history: list[str] | None = None) -> ParsedIntent:
        """Parse a user query into a structured intent object."""

    def update_state(self, state: AgentState) -> AgentState:
        """Parse intent and attach it to the workflow state."""
