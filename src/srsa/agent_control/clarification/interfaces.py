from typing import Protocol

from srsa.contracts.models import AgentState, ClarificationDecision, ParsedIntent


class ClarificationAgent(Protocol):
    """Decide whether a follow-up question is required."""

    def decide(self, parsed_intent: ParsedIntent, state: AgentState) -> ClarificationDecision:
        """Return whether clarification is needed and which questions to ask."""

    def apply(self, state: AgentState) -> AgentState:
        """Attach clarification decision outputs to the workflow state."""
