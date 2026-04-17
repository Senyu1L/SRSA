from __future__ import annotations

from typing import Protocol

from srsa.contracts.models import AgentState, DialogueTurn, UserQuery


class UserInteractionPort(Protocol):
    """User-facing interaction boundary."""

    def receive_query(self, query_text: str, session_id: str | None = None) -> UserQuery:
        """Normalize an incoming user query into a runtime object."""

    def append_dialogue_turn(self, state: AgentState, turn: DialogueTurn) -> AgentState:
        """Append a dialogue turn and return the updated workflow state."""

    def merge_clarification_answer(self, state: AgentState, answer_text: str) -> AgentState:
        """Merge a clarification answer into the current workflow state."""
