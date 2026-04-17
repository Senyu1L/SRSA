from typing import Protocol

from srsa.contracts.models import AgentState, FinalResponse


class ResultExplainer(Protocol):
    """Transform execution outputs into a user-facing answer."""

    def explain(self, state: AgentState) -> FinalResponse:
        """Build a final natural-language response from workflow state."""
