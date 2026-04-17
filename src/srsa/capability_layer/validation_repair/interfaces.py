from typing import Protocol

from srsa.contracts.models import AgentState, RepairAttempt, SQLCandidate, ValidationReport


class SQLValidator(Protocol):
    """Validate generated SQL using execution feedback."""

    def validate(self, candidate: SQLCandidate, state: AgentState) -> ValidationReport:
        """Execute and assess the current SQL candidate."""


class SQLRepairer(Protocol):
    """Repair invalid or abnormal SQL candidates iteratively."""

    def repair(self, candidate: SQLCandidate, report: ValidationReport, state: AgentState) -> RepairAttempt:
        """Return a repaired SQL candidate and repair rationale."""


class ValidationRepairCoordinator(Protocol):
    """Coordinate validation and iterative repair loops."""

    def run(self, state: AgentState, max_iterations: int = 3) -> AgentState:
        """Validate, repair if needed, and update the workflow state."""
