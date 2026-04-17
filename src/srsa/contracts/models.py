from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .enums import ClarificationStatus, QueryType, RetrievalKind, ValidationStatus, WorkflowStage


@dataclass
class DialogueTurn:
    role: str
    content: str
    turn_id: str | None = None


@dataclass
class UserQuery:
    raw_text: str
    normalized_text: str | None = None
    session_id: str | None = None
    user_id: str | None = None
    db_id: str | None = None


@dataclass
class SlotValue:
    name: str
    value: str
    confidence: float = 0.0
    source: str | None = None


@dataclass
class ParsedIntent:
    is_database_query: bool = True
    domain_rationale: str | None = None
    query_type: QueryType = QueryType.UNKNOWN
    target_entities: list[str] = field(default_factory=list)
    metrics: list[str] = field(default_factory=list)
    dimensions: list[str] = field(default_factory=list)
    filters: list[str] = field(default_factory=list)
    sorting: list[str] = field(default_factory=list)
    slots: list[SlotValue] = field(default_factory=list)
    missing_slots: list[str] = field(default_factory=list)
    confidence: float = 0.0


@dataclass
class ClarificationQuestion:
    question: str
    target_slot: str
    rationale: str | None = None


@dataclass
class ClarificationDecision:
    status: ClarificationStatus
    questions: list[ClarificationQuestion] = field(default_factory=list)
    unresolved_slots: list[str] = field(default_factory=list)
    rationale: str | None = None


@dataclass
class SchemaEntityRef:
    entity_type: str
    name: str
    description: str | None = None


@dataclass
class JoinRelation:
    left_table: str
    right_table: str
    join_condition: str


@dataclass
class SchemaSubgraph:
    tables: list[SchemaEntityRef] = field(default_factory=list)
    columns: list[SchemaEntityRef] = field(default_factory=list)
    joins: list[JoinRelation] = field(default_factory=list)


@dataclass
class RetrievedExample:
    question: str
    sql: str
    score: float
    retrieval_kind: RetrievalKind = RetrievalKind.HYBRID
    tags: list[str] = field(default_factory=list)


@dataclass
class PlanStep:
    step_id: str
    description: str
    depends_on: list[str] = field(default_factory=list)


@dataclass
class TaskPlan:
    objective: str
    target_tables: list[str] = field(default_factory=list)
    join_path: list[str] = field(default_factory=list)
    filters: list[str] = field(default_factory=list)
    aggregations: list[str] = field(default_factory=list)
    grouping: list[str] = field(default_factory=list)
    sorting: list[str] = field(default_factory=list)
    steps: list[PlanStep] = field(default_factory=list)


@dataclass
class SQLCandidate:
    sql: str
    reasoning: str | None = None
    dialect: str | None = None
    confidence: float = 0.0


@dataclass
class ExecutionResult:
    success: bool
    rows: list[dict[str, Any]] = field(default_factory=list)
    columns: list[str] = field(default_factory=list)
    row_count: int = 0
    error_message: str | None = None


@dataclass
class ValidationReport:
    status: ValidationStatus
    issues: list[str] = field(default_factory=list)
    execution_result: ExecutionResult | None = None


@dataclass
class RepairAttempt:
    iteration: int
    input_sql: str
    repaired_sql: str
    rationale: str | None = None
    validation_report: ValidationReport | None = None


@dataclass
class FinalResponse:
    answer_text: str
    sql: str | None = None
    reasoning_summary: str | None = None
    execution_result: ExecutionResult | None = None


@dataclass
class AgentState:
    query: UserQuery
    dialogue_history: list[DialogueTurn] = field(default_factory=list)
    stage: WorkflowStage = WorkflowStage.RECEIVED
    active_db_id: str | None = None
    parsed_intent: ParsedIntent | None = None
    clarification_decision: ClarificationDecision | None = None
    schema_subgraph: SchemaSubgraph | None = None
    retrieved_examples: list[RetrievedExample] = field(default_factory=list)
    task_plan: TaskPlan | None = None
    sql_candidate: SQLCandidate | None = None
    validation_report: ValidationReport | None = None
    repair_history: list[RepairAttempt] = field(default_factory=list)
    final_response: FinalResponse | None = None
