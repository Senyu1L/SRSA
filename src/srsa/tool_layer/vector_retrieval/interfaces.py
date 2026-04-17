from typing import Protocol

from srsa.contracts.models import RetrievedExample
from srsa.contracts.runtime import RetrievalRequest


class VectorRetrievalTool(Protocol):
    """Query example indexes and business knowledge stores."""

    def search_examples(self, request: RetrievalRequest) -> list[RetrievedExample]:
        """Search for example question-SQL pairs."""

    def search_knowledge(self, request: RetrievalRequest) -> list[str]:
        """Search for auxiliary business or metadata knowledge."""
