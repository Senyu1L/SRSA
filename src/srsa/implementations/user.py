from __future__ import annotations

from srsa.contracts.models import AgentState, DialogueTurn, UserQuery
from srsa.user_layer.interfaces import UserInteractionPort


class BasicUserInteractionPort(UserInteractionPort):
    """Minimal user-facing adapter."""

    def receive_query(self, query_text: str, session_id: str | None = None) -> UserQuery:
        normalized = " ".join(query_text.strip().split())
        return UserQuery(raw_text=query_text, normalized_text=normalized, session_id=session_id)

    def append_dialogue_turn(self, state: AgentState, turn: DialogueTurn) -> AgentState:
        state.dialogue_history.append(turn)
        return state

    def merge_clarification_answer(self, state: AgentState, answer_text: str) -> AgentState:
        state.dialogue_history.append(DialogueTurn(role="user", content=answer_text))
        if state.query.normalized_text:
            state.query.normalized_text = f"{state.query.normalized_text}; clarification: {answer_text}"
        else:
            state.query.normalized_text = answer_text
        return state
