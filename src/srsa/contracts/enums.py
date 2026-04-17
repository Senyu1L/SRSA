from enum import Enum


class QueryType(str, Enum):
    UNKNOWN = "unknown"
    STATISTICAL = "statistical"
    FILTERING = "filtering"
    SORTING = "sorting"
    AGGREGATION = "aggregation"
    RELATIONAL = "relational"


class WorkflowStage(str, Enum):
    RECEIVED = "received"
    INTENT_PARSED = "intent_parsed"
    CLARIFICATION_REQUIRED = "clarification_required"
    CLARIFIED = "clarified"
    SCHEMA_EXTRACTED = "schema_extracted"
    EXAMPLES_RETRIEVED = "examples_retrieved"
    PLANNED = "planned"
    SQL_GENERATED = "sql_generated"
    SQL_VALIDATED = "sql_validated"
    SQL_REPAIRED = "sql_repaired"
    ANSWER_READY = "answer_ready"
    FAILED = "failed"


class ClarificationStatus(str, Enum):
    NOT_REQUIRED = "not_required"
    REQUIRED = "required"
    RESOLVED = "resolved"


class ValidationStatus(str, Enum):
    PASSED = "passed"
    FAILED = "failed"
    ABNORMAL_RESULT = "abnormal_result"


class RetrievalKind(str, Enum):
    SEMANTIC = "semantic"
    STRUCTURAL = "structural"
    HYBRID = "hybrid"
