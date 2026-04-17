from typing import Protocol

from srsa.contracts.models import AgentState, FinalResponse


class ExecutionController(Protocol):
    """Coordinate retrieval, generation, validation, repair, and response."""

    def run(self, state: AgentState) -> AgentState:
        """Run the end-to-end workflow from the current stage."""

    def finalize(self, state: AgentState) -> FinalResponse:
        """Build the final response package from the completed state."""
