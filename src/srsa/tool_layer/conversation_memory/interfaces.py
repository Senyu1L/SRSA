from typing import Protocol

from srsa.contracts.models import DialogueTurn


class ConversationMemory(Protocol):
    """Persist and retrieve multi-turn dialogue context."""

    def load(self, session_id: str) -> list[DialogueTurn]:
        """Load dialogue turns for a session."""

    def append(self, session_id: str, turn: DialogueTurn) -> None:
        """Append a turn to session memory."""
