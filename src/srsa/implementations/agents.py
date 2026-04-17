from __future__ import annotations

import re

from srsa.agent_control.clarification.interfaces import ClarificationAgent
from srsa.agent_control.intent_parser.interfaces import IntentParser
from srsa.agent_control.planner.interfaces import TaskPlanner
from srsa.capability_layer.result_explanation.interfaces import ResultExplainer
from srsa.capability_layer.schema_extraction.interfaces import SchemaExtractor
from srsa.capability_layer.sql_generation.interfaces import SQLGenerator
from srsa.capability_layer.structural_retrieval.interfaces import StructuralRetriever
from srsa.capability_layer.validation_repair.interfaces import SQLRepairer, SQLValidator, ValidationRepairCoordinator
from srsa.contracts.enums import ClarificationStatus, QueryType, RetrievalKind, ValidationStatus, WorkflowStage
from srsa.contracts.errors import SQLGenerationError, ValidationFailedError
from srsa.contracts.models import (
    AgentState,
    ClarificationDecision,
    ClarificationQuestion,
    FinalResponse,
    ParsedIntent,
    PlanStep,
    RepairAttempt,
    SQLCandidate,
    SchemaSubgraph,
    SlotValue,
    TaskPlan,
    ValidationReport,
)
from srsa.contracts.runtime import ModelRequest, RetrievalRequest
from srsa.cspider import CSpiderCatalog
from srsa.llm import OpenAICompatibleClient
from srsa.tool_layer.metadata_store.interfaces import MetadataStore
from srsa.tool_layer.schema_graph.interfaces import SchemaGraphTool
from srsa.tool_layer.sql_executor.interfaces import SQLExecutor
from srsa.tool_layer.vector_retrieval.interfaces import VectorRetrievalTool


class RuleBasedIntentParser(IntentParser):
    def parse(self, query, dialogue_history: list[str] | None = None) -> ParsedIntent:
        text = (query.normalized_text or query.raw_text).lower()
        parsed = ParsedIntent(confidence=0.65)

        if not self._looks_like_database_query(text):
            parsed.is_database_query = False
            parsed.domain_rationale = (
                "这看起来不是一个数据库查询问题。"
                "你可以改成数据问答方式，例如："
                "“我们有多少歌手？”、“列出年龄最大的 3 位歌手”或“统计每个国家的歌手数量”。"
            )
            parsed.query_type = QueryType.UNKNOWN
            return parsed

        if any(token in text for token in ("top", "best-selling", "best selling")):
            parsed.query_type = QueryType.SORTING
            parsed.sorting.append("descending")
        elif any(token in text for token in ("poorly", "lowest", "worst")):
            parsed.query_type = QueryType.SORTING
            parsed.sorting.append("ascending")
        elif any(token in text for token in ("how many", "count", "多少", "几个", "几位", "统计", "总数")):
            parsed.query_type = QueryType.AGGREGATION
        else:
            parsed.query_type = QueryType.AGGREGATION

        if "product" in text:
            parsed.target_entities.append("products")
        if "store" in text:
            parsed.target_entities.append("stores")
        if not parsed.target_entities:
            parsed.target_entities.append("sales")

        if any(token in text for token in ("revenue", "poorly", "lowest")):
            parsed.metrics.append("revenue")
            parsed.slots.append(SlotValue(name="metric", value="revenue", confidence=0.8, source="rule"))
        else:
            parsed.metrics.append("quantity")
            parsed.slots.append(SlotValue(name="metric", value="quantity", confidence=0.8, source="rule"))

        if "this month" in text or "current month" in text:
            parsed.slots.append(SlotValue(name="time_range", value="current month", confidence=0.9, source="rule"))
        elif "last 30 days" in text or "recently" in text:
            parsed.slots.append(SlotValue(name="time_range", value="last 30 days", confidence=0.75, source="rule"))
        elif any(token in text for token in ("recent", "latest", "current", "最近", "近期", "本月", "这个月")):
            parsed.missing_slots.append("time_range")

        return parsed

    def _looks_like_database_query(self, text: str) -> bool:
        data_tokens = (
            "多少",
            "几个",
            "哪些",
            "哪个",
            "有哪",
            "有哪些",
            "统计",
            "查询",
            "列出",
            "显示",
            "查找",
            "找出",
            "筛选",
            "排序",
            "平均",
            "总数",
            "最高",
            "最低",
            "最大",
            "最小",
            "排名",
            "前",
            "count",
            "show",
            "list",
            "find",
            "select",
            "top",
            "order by",
            "group by",
            "where",
        )
        casual_tokens = ("你好", "hello", "hi", "你是谁", "介绍一下你自己", "天气怎么样", "讲个笑话")
        if any(token in text for token in casual_tokens):
            return False
        if any(token in text for token in data_tokens):
            return True
        return bool(re.search(r"\b(19|20)\d{2}\b|(?:19|20)\d{2}年", text))

    def update_state(self, state: AgentState) -> AgentState:
        state.parsed_intent = self.parse(state.query, [turn.content for turn in state.dialogue_history])
        state.stage = WorkflowStage.INTENT_PARSED
        return state


class RuleBasedClarificationAgent(ClarificationAgent):
    def decide(self, parsed_intent: ParsedIntent, state: AgentState) -> ClarificationDecision:
        if not parsed_intent.missing_slots:
            return ClarificationDecision(
                status=ClarificationStatus.NOT_REQUIRED,
                rationale="当前查询所需的关键槽位已经足够。",
            )
        questions = [
            ClarificationQuestion(
                question="请补充这个查询的时间范围。",
                target_slot="time_range",
                rationale="当前问题包含模糊时间表达，生成 SQL 之前需要更明确的时间约束。",
            )
        ]
        return ClarificationDecision(
            status=ClarificationStatus.REQUIRED,
            questions=questions,
            unresolved_slots=list(parsed_intent.missing_slots),
            rationale="当前查询仍缺少必要条件，暂时不能稳定生成 SQL。",
        )

    def apply(self, state: AgentState) -> AgentState:
        if state.parsed_intent is None:
            return state
        state.clarification_decision = self.decide(state.parsed_intent, state)
        if state.clarification_decision.status == ClarificationStatus.REQUIRED:
            state.stage = WorkflowStage.CLARIFICATION_REQUIRED
        else:
            state.stage = WorkflowStage.CLARIFIED
        return state


class BasicSchemaExtractor(SchemaExtractor):
    def __init__(self, schema_graph: SchemaGraphTool) -> None:
        self.schema_graph = schema_graph

    def extract(self, parsed_intent: ParsedIntent, state: AgentState) -> SchemaSubgraph:
        targets = parsed_intent.target_entities or ["sales"]
        return self.schema_graph.extract_subgraph(targets)

    def update_state(self, state: AgentState) -> AgentState:
        if state.parsed_intent is None:
            return state
        state.schema_subgraph = self.extract(state.parsed_intent, state)
        state.stage = WorkflowStage.SCHEMA_EXTRACTED
        return state


class BasicStructuralRetriever(StructuralRetriever):
    def __init__(self, vector_tool: VectorRetrievalTool) -> None:
        self.vector_tool = vector_tool

    def retrieve(self, parsed_intent: ParsedIntent, schema_subgraph: SchemaSubgraph, top_k: int = 5):
        query = " ".join(parsed_intent.target_entities + parsed_intent.metrics + parsed_intent.sorting)
        examples = self.vector_tool.search_examples(RetrievalRequest(query=query, top_k=top_k))
        for example in examples:
            example.retrieval_kind = RetrievalKind.HYBRID
        return examples

    def update_state(self, state: AgentState) -> AgentState:
        if state.parsed_intent is None or state.schema_subgraph is None:
            return state
        state.retrieved_examples = self.retrieve(state.parsed_intent, state.schema_subgraph)
        state.stage = WorkflowStage.EXAMPLES_RETRIEVED
        return state


class BasicTaskPlanner(TaskPlanner):
    def plan(self, parsed_intent: ParsedIntent, schema_subgraph: SchemaSubgraph, examples_context: list[str] | None = None) -> TaskPlan:
        target_tables = [table.name for table in schema_subgraph.tables]
        filters = [slot.value for slot in parsed_intent.slots if slot.name == "time_range"]
        aggregations = ["SUM(revenue)"] if "revenue" in parsed_intent.metrics else ["SUM(quantity)"]
        grouping = ["products.product_name"] if "products" in parsed_intent.target_entities else ["stores.store_name"]
        sorting = list(parsed_intent.sorting or ["descending"])
        return TaskPlan(
            objective="Generate a ranked analytical SQL query from user intent.",
            target_tables=target_tables,
            join_path=[join.join_condition for join in schema_subgraph.joins],
            filters=filters,
            aggregations=aggregations,
            grouping=grouping,
            sorting=sorting,
            steps=[
                PlanStep(step_id="1", description="Select the fact table and required dimensions."),
                PlanStep(step_id="2", description="Apply the resolved time filter."),
                PlanStep(step_id="3", description="Aggregate and rank the result set."),
            ],
        )

    def update_state(self, state: AgentState) -> AgentState:
        if state.parsed_intent is None or state.schema_subgraph is None:
            return state
        example_sql = [item.sql for item in state.retrieved_examples]
        state.task_plan = self.plan(state.parsed_intent, state.schema_subgraph, example_sql)
        state.stage = WorkflowStage.PLANNED
        return state


class BasicSQLGenerator(SQLGenerator):
    def generate(self, plan: TaskPlan, schema_subgraph: SchemaSubgraph, examples_sql: list[str] | None = None) -> SQLCandidate:
        has_products = any(table.name == "products" for table in schema_subgraph.tables)
        time_filter = "current month"
        if plan.filters:
            time_filter = plan.filters[0]

        if has_products:
            where_clause = (
                "DATE_TRUNC('month', s.sale_date) = DATE_TRUNC('month', CURRENT_DATE)"
                if time_filter == "current month"
                else "s.sale_date >= CURRENT_DATE - INTERVAL '30 days'"
            )
            sql = (
                "SELECT p.product_name, SUM(s.quantity) AS total_quantity "
                "FROM sales s JOIN products p ON s.product_id = p.product_id "
                f"WHERE {where_clause} "
                "GROUP BY p.product_name ORDER BY total_quantity DESC LIMIT 5;"
            )
        else:
            where_clause = (
                "DATE_TRUNC('month', s.sale_date) = DATE_TRUNC('month', CURRENT_DATE)"
                if time_filter == "current month"
                else "s.sale_date >= CURRENT_DATE - INTERVAL '30 days'"
            )
            sort_direction = "ASC" if "ascending" in plan.sorting else "DESC"
            sql = (
                "SELECT st.store_name, SUM(s.revenue) AS total_revenue "
                "FROM sales s JOIN stores st ON s.store_id = st.store_id "
                f"WHERE {where_clause} "
                f"GROUP BY st.store_name ORDER BY total_revenue {sort_direction} LIMIT 5;"
            )
        return SQLCandidate(sql=sql, reasoning="Generated from task plan and mock schema context.", dialect="postgres", confidence=0.72)

    def update_state(self, state: AgentState) -> AgentState:
        if state.task_plan is None or state.schema_subgraph is None:
            return state
        state.sql_candidate = self.generate(state.task_plan, state.schema_subgraph, [item.sql for item in state.retrieved_examples])
        state.stage = WorkflowStage.SQL_GENERATED
        return state


class BasicSQLValidator(SQLValidator):
    def __init__(self, executor: SQLExecutor) -> None:
        self.executor = executor

    def validate(self, candidate: SQLCandidate, state: AgentState) -> ValidationReport:
        result = self.executor.execute(candidate.sql)
        semantic_issues = self._semantic_issues(candidate.sql, state)
        if not result.success:
            return ValidationReport(
                status=ValidationStatus.FAILED,
                issues=[result.error_message or "unknown execution error"],
                execution_result=result,
            )
        if semantic_issues:
            return ValidationReport(
                status=ValidationStatus.ABNORMAL_RESULT,
                issues=semantic_issues,
                execution_result=result,
            )
        if result.row_count == 0:
            return ValidationReport(
                status=ValidationStatus.ABNORMAL_RESULT,
                issues=["empty result set"],
                execution_result=result,
            )
        return ValidationReport(status=ValidationStatus.PASSED, execution_result=result)

    def _semantic_issues(self, sql: str, state: AgentState) -> list[str]:
        query_text = state.query.raw_text.lower()
        normalized_sql = sql.lower()
        issues: list[str] = []
        if any(token in query_text for token in ("每个", "各个", "每位", "每名", "per ")) and any(
            token in query_text for token in ("数量", "多少", "count", "几个")
        ):
            if "group by" not in normalized_sql:
                issues.append("query asks for per-entity aggregation but SQL is missing GROUP BY")
        if any(token in query_text for token in ("名字", "姓名", "name")) and " name" not in normalized_sql and '"name"' not in normalized_sql:
            issues.append("query asks for a name field but SQL does not project name")
        if "演唱会" in query_text and any(token in query_text for token in ("数量", "多少", "count", "几个")):
            if "singer_in_concert" not in normalized_sql and "concert" not in normalized_sql:
                issues.append("query asks for concert counts but SQL does not reference concert linkage tables")
        return issues


class BasicSQLRepairer(SQLRepairer):
    def repair(self, candidate: SQLCandidate, report: ValidationReport, state: AgentState) -> RepairAttempt:
        repaired_sql = candidate.sql.replace("unknown_table", "sales").replace("INVALID", "sales")
        validation_report = None
        return RepairAttempt(
            iteration=len(state.repair_history) + 1,
            input_sql=candidate.sql,
            repaired_sql=repaired_sql,
            rationale="Replace invalid placeholders with known mock tables.",
            validation_report=validation_report,
        )


class BasicValidationRepairCoordinator(ValidationRepairCoordinator):
    def __init__(self, validator: SQLValidator, repairer: SQLRepairer) -> None:
        self.validator = validator
        self.repairer = repairer

    def run(self, state: AgentState, max_iterations: int = 3) -> AgentState:
        if state.sql_candidate is None:
            return state

        for _ in range(max_iterations):
            report = self.validator.validate(state.sql_candidate, state)
            state.validation_report = report
            if report.status == ValidationStatus.PASSED:
                state.stage = WorkflowStage.SQL_VALIDATED if not state.repair_history else WorkflowStage.SQL_REPAIRED
                return state

            repair = self.repairer.repair(state.sql_candidate, report, state)
            state.repair_history.append(repair)
            state.sql_candidate = SQLCandidate(
                sql=repair.repaired_sql,
                reasoning=repair.rationale,
                dialect=state.sql_candidate.dialect,
                confidence=state.sql_candidate.confidence,
            )

        state.stage = WorkflowStage.FAILED
        raise ValidationFailedError("Validation and repair loop did not converge within the retry limit.")


class BasicResultExplainer(ResultExplainer):
    def __init__(self, metadata_store: MetadataStore) -> None:
        self.metadata_store = metadata_store

    def explain(self, state: AgentState) -> FinalResponse:
        if state.clarification_decision and state.clarification_decision.status == ClarificationStatus.REQUIRED:
            question = state.clarification_decision.questions[0].question
            return FinalResponse(
                answer_text=question,
                reasoning_summary=state.clarification_decision.rationale,
            )

        rows = state.validation_report.execution_result.rows if state.validation_report and state.validation_report.execution_result else []
        if not rows:
            return FinalResponse(
                answer_text="当前查询没有返回可展示的结果。",
                sql=state.sql_candidate.sql if state.sql_candidate else None,
                reasoning_summary="SQL 已执行，但结果集为空。",
                execution_result=state.validation_report.execution_result if state.validation_report else None,
            )

        first_row = rows[0]
        lead_pair = next(iter(first_row.items()))
        summary = f"结果首行：{lead_pair[0]} = {lead_pair[1]}。"
        return FinalResponse(
            answer_text=summary,
            sql=state.sql_candidate.sql if state.sql_candidate else None,
            reasoning_summary="已根据 SQL 执行结果生成自然语言回答。",
            execution_result=state.validation_report.execution_result if state.validation_report else None,
        )


class CSpiderIntentParser(RuleBasedIntentParser):
    def __init__(self, catalog: CSpiderCatalog, db_id: str) -> None:
        self.catalog = catalog
        self.db_id = db_id

    def parse(self, query, dialogue_history: list[str] | None = None) -> ParsedIntent:
        parsed = super().parse(query, dialogue_history)
        normalized_query = (query.normalized_text or query.raw_text).lower()
        schema = self.catalog.introspect_database(self.db_id)
        related_tables = self.catalog.search_related_tables(self.db_id, query.raw_text, top_k=3)

        if not parsed.is_database_query and self._should_force_database_query(normalized_query, schema, related_tables):
            parsed = ParsedIntent(
                is_database_query=True,
                query_type=QueryType.AGGREGATION if any(token in normalized_query for token in ("how many", "count", "多少", "几个", "几位", "统计", "总数")) else QueryType.UNKNOWN,
                confidence=max(parsed.confidence, 0.68),
            )

        if not parsed.is_database_query:
            return parsed

        parsed.target_entities = [item for item in parsed.target_entities if item in schema]

        if any(token in normalized_query for token in ("how many", "count", "多少", "几个", "几位")):
            parsed.metrics = ["count"]

        for table_name, columns in schema.items():
            if table_name.lower() in normalized_query and table_name not in parsed.target_entities:
                parsed.target_entities.append(table_name)
            for column in columns:
                if column.lower() in normalized_query and column not in parsed.dimensions:
                    parsed.dimensions.append(column)

        if not parsed.target_entities:
            parsed.target_entities.extend(related_tables)
        if not parsed.target_entities:
            parsed.target_entities.extend(list(schema.keys())[:2])
        return parsed

    def _should_force_database_query(self, normalized_query: str, schema: dict[str, list[str]], related_tables: list[str]) -> bool:
        return bool(related_tables or self._has_schema_keyword_overlap(normalized_query, schema))

    def _has_schema_keyword_overlap(self, normalized_query: str, schema: dict[str, list[str]]) -> bool:
        for table_name, columns in schema.items():
            if table_name.lower() in normalized_query:
                return True
            for column in columns:
                if column.lower() in normalized_query:
                    return True
        return False

    def _has_data_request_shape(self, normalized_query: str) -> bool:
        data_request_tokens = (
            "多少",
            "几个",
            "几位",
            "哪些",
            "哪个",
            "有哪些",
            "列出",
            "显示",
            "查询",
            "查找",
            "找出",
            "统计",
            "平均",
            "总数",
            "最高",
            "最低",
            "最大",
            "最小",
            "排名",
            "按",
            "order",
            "sort",
            "count",
            "show",
            "list",
            "find",
            "top",
        )
        if any(token in normalized_query for token in data_request_tokens):
            return True
        return bool(re.search(r"\b(19|20)\d{2}\b|(?:19|20)\d{2}年", normalized_query))


class LLMIntentParser(CSpiderIntentParser):
    def __init__(self, catalog: CSpiderCatalog, db_id: str, llm_client: OpenAICompatibleClient) -> None:
        super().__init__(catalog, db_id)
        self.llm_client = llm_client

    def parse(self, query, dialogue_history: list[str] | None = None) -> ParsedIntent:
        self._current_query_text = query.raw_text
        try:
            fallback = super().parse(query, dialogue_history)
            try:
                payload = self._parse_with_llm(query, dialogue_history or [])
                return self._payload_to_parsed_intent(payload, fallback)
            except RuntimeError:
                return fallback
        finally:
            self._current_query_text = ""

    def _parse_with_llm(self, query, dialogue_history: list[str]) -> dict:
        schema = self.catalog.introspect_database(self.db_id)
        schema_lines = []
        for table_name, columns in list(schema.items())[:12]:
            schema_lines.append(f"- {table_name}({', '.join(columns[:12])})")

        history_lines = self._build_history_lines(query.raw_text, dialogue_history)
        prompt = "\n".join(
            [
                f"database_id: {self.db_id}",
                f"user_question: {query.raw_text}",
                "weak_reference_history:",
                *(history_lines or ["- none"]),
                "schema:",
                *schema_lines,
                '只返回一个 JSON 对象，字段必须严格为: {"is_database_query": boolean, "domain_rationale": string, "query_type": string, "target_entities": string[], "metrics": string[], "dimensions": string[], "filters": string[], "sorting": string[], "slots": [{"name": string, "value": string, "confidence": number}], "missing_slots": string[], "confidence": number}.',
                "约束:",
                "0. 先判断用户问题是否属于数据库/SQL问答请求。",
                "0.1 如果不是数据库/SQL问答请求，is_database_query 必须为 false，target_entities 等数组尽量为空。",
                "0.2 如果不是数据库/SQL问答请求，domain_rationale 必须直接用中文引导用户改写成可执行的数据查询问题，并给出 2 到 3 个简短示例。",
                "0.3 必须优先依据当前这一轮的 user_question 独立判断，不要沿用历史轮次里已经出现过的结论。",
                "1. query_type 只能是 unknown/statistical/filtering/sorting/aggregation/relational 之一。",
                "2. target_entities 只能填写 schema 中真实存在的表名。",
                "3. slots 只保留对 SQL 生成真正有帮助的结构化信息。",
                "4. missing_slots 只包含真正阻塞 SQL 生成的缺失条件。",
                "5. 如果是数据库问题，请基于问题关键词自动选择最相关的表，不要要求用户手工选表。",
                "6. 不要输出 markdown，不要输出解释。",
            ]
        )
        response = self.llm_client.complete(
            ModelRequest(
                prompt=prompt,
                system_prompt=(
                    "你是数据库问答系统中的意图解析器。"
                    "你的第一任务是判断用户问题是不是数据库/SQL问答。"
                    "如果不是，就明确引导用户改写成数据查询问题。"
                    "如果是，才继续抽取意图和相关表。"
                    "你只能返回严格 JSON。"
                    "不要猜测不存在的表名。"
                ),
                temperature=0.0,
                metadata={"response_format": {"type": "json_object"}},
            )
        )
        return self._extract_json_object(response.content)

    def _payload_to_parsed_intent(self, payload: dict, fallback: ParsedIntent) -> ParsedIntent:
        schema = self.catalog.introspect_database(self.db_id)
        valid_tables = set(schema.keys())
        query_type_raw = str(payload.get("query_type", fallback.query_type.value)).lower()
        query_type = QueryType(query_type_raw) if query_type_raw in {item.value for item in QueryType} else fallback.query_type
        slots = []
        for item in payload.get("slots", []):
            if not isinstance(item, dict):
                continue
            name = str(item.get("name", "")).strip()
            value = str(item.get("value", "")).strip()
            if not name or not value:
                continue
            confidence = item.get("confidence", 0.0)
            try:
                confidence_value = float(confidence)
            except (TypeError, ValueError):
                confidence_value = 0.0
            slots.append(SlotValue(name=name, value=value, confidence=confidence_value, source="llm"))

        parsed = ParsedIntent(
            is_database_query=bool(payload.get("is_database_query", True)),
            domain_rationale=str(payload.get("domain_rationale", "")).strip() or fallback.domain_rationale,
            query_type=query_type,
            target_entities=[item for item in payload.get("target_entities", []) if item in valid_tables],
            metrics=[str(item) for item in payload.get("metrics", []) if str(item).strip()],
            dimensions=[str(item) for item in payload.get("dimensions", []) if str(item).strip()],
            filters=[str(item) for item in payload.get("filters", []) if str(item).strip()],
            sorting=[str(item) for item in payload.get("sorting", []) if str(item).strip()],
            slots=slots or fallback.slots,
            missing_slots=[str(item) for item in payload.get("missing_slots", []) if str(item).strip()],
            confidence=self._safe_float(payload.get("confidence"), fallback.confidence),
        )
        if not parsed.is_database_query and self._should_force_database_query(
            self._current_query_text.lower(),
            schema,
            self.catalog.search_related_tables(self.db_id, self._current_query_text, top_k=3),
        ):
            parsed.is_database_query = True
            parsed.domain_rationale = None
            parsed.query_type = fallback.query_type
            parsed.target_entities = fallback.target_entities
            parsed.metrics = fallback.metrics
            parsed.dimensions = fallback.dimensions
            parsed.filters = fallback.filters
            parsed.sorting = fallback.sorting
            parsed.slots = fallback.slots
            parsed.missing_slots = fallback.missing_slots
            parsed.confidence = max(parsed.confidence, fallback.confidence)
        if not parsed.is_database_query:
            parsed.query_type = QueryType.UNKNOWN
            parsed.target_entities = []
            parsed.metrics = []
            parsed.dimensions = []
            parsed.filters = []
            parsed.sorting = []
            parsed.slots = []
            parsed.missing_slots = []
            return parsed
        if not parsed.target_entities:
            parsed.target_entities = fallback.target_entities or self.catalog.search_related_tables(self.db_id, self._current_query_text, top_k=3)
        if not parsed.metrics:
            parsed.metrics = fallback.metrics
        if self._has_ambiguous_time_expression(payload, fallback):
            if "time_range" not in parsed.missing_slots:
                parsed.missing_slots.append("time_range")
            parsed.slots = [slot for slot in parsed.slots if slot.name not in {"time_range", "year_threshold", "date_range"}]
        return parsed

    def _extract_json_object(self, content: str) -> dict:
        fenced = re.findall(r"```(?:json)?\s*(.*?)```", content, flags=re.DOTALL | re.IGNORECASE)
        candidate = fenced[0].strip() if fenced else content.strip()
        start = candidate.find("{")
        end = candidate.rfind("}")
        if start >= 0 and end > start:
            candidate = candidate[start : end + 1]
        try:
            import json

            return json.loads(candidate)
        except Exception as exc:
            raise RuntimeError(f"Could not parse intent JSON payload: {content}") from exc

    def _safe_float(self, value, default: float) -> float:
        try:
            return float(value)
        except (TypeError, ValueError):
            return default

    def _build_history_lines(self, current_query: str, dialogue_history: list[str]) -> list[str]:
        current = current_query.strip()
        ignored_fragments = (
            "这看起来不是一个数据库查询问题",
            "请补充这个查询的时间范围",
            "你好！我是数据库问答助手",
        )
        history_lines = []
        for item in dialogue_history[-4:]:
            text = str(item).strip()
            if not text or text == current:
                continue
            if any(fragment in text for fragment in ignored_fragments):
                continue
            history_lines.append(f"- {text}")
        return history_lines[-2:]

    def _has_ambiguous_time_expression(self, payload: dict, fallback: ParsedIntent) -> bool:
        raw_text = ""
        ambiguous_tokens = ("recent", "recently", "latest", "current", "最近", "近期", "本月", "这个月")
        explicit_patterns = (
            r"\b\d{4}\b",
            r"\b\d+\s*天\b",
            r"\b\d+\s*day",
            r"\bthis month\b",
            r"\blast\s*\d+\s*days\b",
            r"\bcurrent month\b",
        )
        # fall back to the original query text through the rule-based parse context
        # because the LLM payload itself should not be trusted for concrete relative-time resolution.
        if hasattr(self, "_current_query_text"):
            raw_text = getattr(self, "_current_query_text")
        text = raw_text.lower()
        if not any(token in text for token in ambiguous_tokens):
            return False
        return not any(re.search(pattern, text, flags=re.IGNORECASE) for pattern in explicit_patterns)


class CSpiderSchemaExtractor(BasicSchemaExtractor):
    def __init__(self, catalog: CSpiderCatalog, db_id: str, schema_graph: SchemaGraphTool) -> None:
        super().__init__(schema_graph)
        self.catalog = catalog
        self.db_id = db_id

    def extract(self, parsed_intent: ParsedIntent, state: AgentState) -> SchemaSubgraph:
        targets = parsed_intent.target_entities
        subgraph = self.schema_graph.extract_subgraph(targets)
        return subgraph if subgraph.tables else self.catalog.extract_schema_subgraph(self.db_id)


class LLMClarificationAgent(RuleBasedClarificationAgent):
    def __init__(self, catalog: CSpiderCatalog, db_id: str, llm_client: OpenAICompatibleClient) -> None:
        self.catalog = catalog
        self.db_id = db_id
        self.llm_client = llm_client

    def decide(self, parsed_intent: ParsedIntent, state: AgentState) -> ClarificationDecision:
        if not parsed_intent.is_database_query:
            return ClarificationDecision(
                status=ClarificationStatus.NOT_REQUIRED,
                rationale=parsed_intent.domain_rationale,
            )
        fallback = super().decide(parsed_intent, state)
        try:
            payload = self._decide_with_llm(parsed_intent, state)
            return self._payload_to_decision(payload, fallback)
        except RuntimeError:
            return fallback

    def _decide_with_llm(self, parsed_intent: ParsedIntent, state: AgentState) -> dict:
        schema = self.catalog.introspect_database(self.db_id)
        schema_lines = []
        for table_name, columns in list(schema.items())[:10]:
            schema_lines.append(f"- {table_name}({', '.join(columns[:8])})")

        prompt = "\n".join(
            [
                f"database_id: {self.db_id}",
                f"user_question: {state.query.raw_text}",
                f"is_database_query: {parsed_intent.is_database_query}",
                f"parsed_query_type: {parsed_intent.query_type.value}",
                f"target_entities: {', '.join(parsed_intent.target_entities) or 'none'}",
                f"metrics: {', '.join(parsed_intent.metrics) or 'none'}",
                f"dimensions: {', '.join(parsed_intent.dimensions) or 'none'}",
                f"filters: {', '.join(parsed_intent.filters) or 'none'}",
                f"sorting: {', '.join(parsed_intent.sorting) or 'none'}",
                f"slots: {', '.join(f'{slot.name}={slot.value}' for slot in parsed_intent.slots) or 'none'}",
                f"current_missing_slots: {', '.join(parsed_intent.missing_slots) or 'none'}",
                "schema:",
                *schema_lines,
                '只返回一个 JSON 对象，字段必须严格为: {"status": string, "rationale": string, "unresolved_slots": string[], "questions": [{"question": string, "target_slot": string, "rationale": string}]}.',
                "约束:",
                "1. status 只能是 not_required 或 required。",
                "2. 只有在缺失条件会显著影响 SQL 正确性时，才返回 required。",
                "3. questions 最多 2 个，问题必须简洁明确，可直接让用户回答。",
                "4. 不要输出 markdown，不要输出解释性前缀。",
            ]
        )
        response = self.llm_client.complete(
            ModelRequest(
                prompt=prompt,
                system_prompt=(
                    "你是数据库问答系统中的澄清决策器。"
                    "你只能返回严格 JSON。"
                    "不要为了追求完整而过度澄清。"
                ),
                temperature=0.0,
                metadata={"response_format": {"type": "json_object"}},
            )
        )
        return self._extract_json_object(response.content)

    def _payload_to_decision(self, payload: dict, fallback: ClarificationDecision) -> ClarificationDecision:
        raw_status = str(payload.get("status", fallback.status.value)).lower()
        status = ClarificationStatus.REQUIRED if raw_status == "required" else ClarificationStatus.NOT_REQUIRED
        questions = []
        for item in payload.get("questions", [])[:2]:
            if not isinstance(item, dict):
                continue
            question = str(item.get("question", "")).strip()
            target_slot = str(item.get("target_slot", "")).strip()
            rationale = str(item.get("rationale", "")).strip() or None
            if question and target_slot:
                questions.append(
                    ClarificationQuestion(
                        question=question,
                        target_slot=target_slot,
                        rationale=rationale,
                    )
                )
        decision = ClarificationDecision(
            status=status,
            questions=questions if status == ClarificationStatus.REQUIRED else [],
            unresolved_slots=[str(item) for item in payload.get("unresolved_slots", []) if str(item).strip()],
            rationale=str(payload.get("rationale", "")).strip() or fallback.rationale,
        )
        if fallback.status == ClarificationStatus.REQUIRED and decision.status != ClarificationStatus.REQUIRED:
            return fallback
        if status == ClarificationStatus.REQUIRED and not decision.questions:
            return fallback
        return decision

    def _extract_json_object(self, content: str) -> dict:
        fenced = re.findall(r"```(?:json)?\s*(.*?)```", content, flags=re.DOTALL | re.IGNORECASE)
        candidate = fenced[0].strip() if fenced else content.strip()
        start = candidate.find("{")
        end = candidate.rfind("}")
        if start >= 0 and end > start:
            candidate = candidate[start : end + 1]
        try:
            import json

            return json.loads(candidate)
        except Exception as exc:
            raise RuntimeError(f"Could not parse clarification JSON payload: {content}") from exc


class CSpiderTaskPlanner(BasicTaskPlanner):
    def plan(self, parsed_intent: ParsedIntent, schema_subgraph: SchemaSubgraph, examples_context: list[str] | None = None) -> TaskPlan:
        target_tables = [table.name for table in schema_subgraph.tables]
        filters = [slot.value for slot in parsed_intent.slots if slot.name == "time_range"]
        grouping = parsed_intent.dimensions[:2]
        sorting = list(parsed_intent.sorting)
        aggregations: list[str] = []
        if any(metric in ("count", "number") for metric in parsed_intent.metrics):
            aggregations.append("COUNT(*)")
        elif parsed_intent.metrics:
            aggregations.extend(parsed_intent.metrics[:2])

        return TaskPlan(
            objective="Answer the question on the selected database.",
            target_tables=target_tables,
            join_path=[join.join_condition for join in schema_subgraph.joins[:4]],
            filters=filters,
            aggregations=aggregations,
            grouping=grouping,
            sorting=sorting,
            steps=[
                PlanStep(step_id="1", description="Identify the most relevant tables from the selected database."),
                PlanStep(step_id="2", description="Apply filters and joins that are supported by the schema."),
                PlanStep(step_id="3", description="Return a SQLite query that directly answers the user question."),
            ],
        )

    def update_state(self, state: AgentState) -> AgentState:
        if state.parsed_intent is None or state.schema_subgraph is None:
            return state
        state.task_plan = self.plan(state.parsed_intent, state.schema_subgraph, [item.sql for item in state.retrieved_examples])
        state.task_plan.objective = state.query.raw_text
        state.stage = WorkflowStage.PLANNED
        return state


class ConfigurableSQLGenerator(SQLGenerator):
    def __init__(self, *, db_id: str, catalog: CSpiderCatalog, llm_client: OpenAICompatibleClient | None = None) -> None:
        self.db_id = db_id
        self.catalog = catalog
        self.llm_client = llm_client

    def generate(self, plan: TaskPlan, schema_subgraph: SchemaSubgraph, examples_sql: list[str] | None = None) -> SQLCandidate:
        if self.llm_client is not None:
            try:
                return self._generate_with_llm(plan, schema_subgraph, examples_sql or [])
            except RuntimeError as exc:
                fallback = self._generate_with_fallback(plan, schema_subgraph, examples_sql or [])
                fallback.reasoning = f"Online LLM SQL generation failed: {exc}. 已回退到本地 schema 驱动 SQL 生成。"
                fallback.confidence = max(fallback.confidence, 0.55)
                return fallback
        return self._generate_with_fallback(plan, schema_subgraph, examples_sql or [])

    def update_state(self, state: AgentState) -> AgentState:
        if state.task_plan is None or state.schema_subgraph is None:
            return state
        state.sql_candidate = self.generate(state.task_plan, state.schema_subgraph, [item.sql for item in state.retrieved_examples])
        state.stage = WorkflowStage.SQL_GENERATED
        return state

    def _generate_with_llm(self, plan: TaskPlan, schema_subgraph: SchemaSubgraph, examples_sql: list[str]) -> SQLCandidate:
        schema_lines = []
        for table in schema_subgraph.tables[:12]:
            table_columns = [
                column.name.split(".", 1)[1]
                for column in schema_subgraph.columns
                if column.name.split(".", 1)[0] == table.name
            ]
            schema_lines.append(f"- {table.name}({', '.join(table_columns[:12])})")
        join_lines = [f"- {join.join_condition}" for join in schema_subgraph.joins[:8]]
        example_lines = [f"Example SQL: {sql}" for sql in examples_sql[:2]]
        prompt = "\n".join(
            [
                f"database_id: {self.db_id}",
                f"question: {plan.objective}",
                "schema:",
                *schema_lines,
                "join_relations:",
                *join_lines,
                "planning_context:",
                f"target_tables: {', '.join(plan.target_tables)}",
                f"filters: {', '.join(plan.filters) or 'none'}",
                f"grouping: {', '.join(plan.grouping) or 'none'}",
                f"sorting: {', '.join(plan.sorting) or 'none'}",
                *example_lines,
                '只返回一个 JSON 对象，字段必须严格为: {"sql": string, "reasoning": string}.',
                "约束:",
                "1. 只能输出 SQLite 可执行的单条 SELECT 语句。",
                "2. 不要输出 markdown，不要输出解释性前后缀，不要输出多个 SQL。",
                "3. 只能使用 schema 中存在的表和列。",
                "4. 除非问题明确要求，禁止使用 SELECT *。",
                "5. 如需聚合，请确保 GROUP BY 正确。",
            ]
        )
        response = self.llm_client.complete(
            ModelRequest(
                prompt=prompt,
                system_prompt=(
                    "你是一个严谨的 Text-to-SQL 生成器。"
                    "你只能返回严格 JSON，且 sql 字段必须是单条 SQLite SELECT 语句。"
                    "如果不确定，也必须尽量基于给定 schema 生成最保守、可执行的 SQL。"
                ),
                temperature=0.0,
                metadata={"response_format": {"type": "json_object"}},
            )
        )
        payload = self._extract_json_object(response.content)
        sql = (payload.get("sql") or "").strip()
        if not sql:
            raise RuntimeError("LLM response did not include SQL.")
        self._validate_generated_sql(sql, schema_subgraph)
        reasoning = (payload.get("reasoning") or "Generated by live LLM.").strip()
        return SQLCandidate(sql=sql, reasoning=reasoning, dialect="sqlite", confidence=0.82)

    def _generate_with_fallback(self, plan: TaskPlan, schema_subgraph: SchemaSubgraph, examples_sql: list[str]) -> SQLCandidate:
        heuristic = self._generate_with_schema_heuristics(plan, schema_subgraph)
        if heuristic is not None:
            return heuristic

        if examples_sql:
            return SQLCandidate(
                sql=examples_sql[0],
                reasoning="当前未启用在线模型，回退到相似度最高的示例 SQL。",
                dialect="sqlite",
                confidence=0.45,
            )

        if plan.target_tables:
            table_name = plan.target_tables[0]
            return SQLCandidate(
                sql=f'SELECT COUNT(*) AS count FROM "{table_name}" LIMIT 1;',
                reasoning="当前未命中高质量示例，回退到首个目标表的保守统计查询。",
                dialect="sqlite",
                confidence=0.2,
            )

        return SQLCandidate(
            sql="SELECT 1 AS value;",
            reasoning="当前未识别到可靠目标表，回退到最小可执行查询。",
            dialect="sqlite",
            confidence=0.1,
        )

    def _generate_with_schema_heuristics(self, plan: TaskPlan, schema_subgraph: SchemaSubgraph) -> SQLCandidate | None:
        question = (plan.objective or "").lower()
        table_names = {table.name.lower() for table in schema_subgraph.tables}

        if "singer" in table_names:
            if any(token in question for token in ("年龄最大", "年纪最大", "oldest", "最大")):
                limit = self._extract_limit(question) or 3
                return SQLCandidate(
                    sql=f'SELECT Name, Age FROM singer ORDER BY Age DESC LIMIT {limit}',
                    reasoning="基于 schema 识别到 singer 表和年龄排序意图，本地生成年龄降序查询。",
                    dialect="sqlite",
                    confidence=0.72,
                )
            if any(token in question for token in ("每个国家", "各个国家", "按国家", "country")) and any(
                token in question for token in ("歌手数量", "数量", "多少", "count", "统计")
            ):
                return SQLCandidate(
                    sql="SELECT Country, COUNT(*) AS singer_count FROM singer GROUP BY Country ORDER BY singer_count DESC",
                    reasoning="基于 schema 识别到 singer.Country，本地生成按国家统计歌手数量的查询。",
                    dialect="sqlite",
                    confidence=0.72,
                )
            if any(token in question for token in ("多少歌手", "歌手有多少", "how many singers", "count singer")):
                return SQLCandidate(
                    sql="SELECT COUNT(*) AS singer_count FROM singer",
                    reasoning="基于 schema 识别到 singer 表，本地生成歌手总数查询。",
                    dialect="sqlite",
                    confidence=0.7,
                )

        if {"singer", "singer_in_concert"}.issubset(table_names) and any(
            token in question for token in ("演唱会的数量", "演唱会数量", "concert count", "number of concerts")
        ):
            if any(token in question for token in ("每个歌手", "各个歌手", "每位歌手", "名字", "姓名", "name")):
                return SQLCandidate(
                    sql=(
                        "SELECT singer.Name, COUNT(singer_in_concert.concert_ID) AS concert_count "
                        "FROM singer LEFT JOIN singer_in_concert ON singer.\"Singer_ID\" = singer_in_concert.\"Singer_ID\" "
                        "GROUP BY singer.\"Singer_ID\", singer.Name "
                        "ORDER BY concert_count DESC, singer.Name ASC"
                    ),
                    reasoning="基于 singer 与 singer_in_concert 的连接关系，本地生成每位歌手的演唱会数量统计查询。",
                    dialect="sqlite",
                    confidence=0.76,
                )

        projection_sql = self._generate_projection_sql(question, schema_subgraph)
        if projection_sql is not None:
            return projection_sql

        return None

    def _extract_limit(self, question: str) -> int | None:
        match = re.search(r"\b(\d+)\b", question)
        if match:
            return int(match.group(1))
        chinese_map = {"一": 1, "二": 2, "两": 2, "三": 3, "四": 4, "五": 5}
        for token, value in chinese_map.items():
            if f"{token}位" in question or f"{token}个" in question or f"前{token}" in question:
                return value
        return None

    def _generate_projection_sql(self, question: str, schema_subgraph: SchemaSubgraph) -> SQLCandidate | None:
        requested_columns: list[tuple[str, str]] = []
        question_has_listing_intent = any(token in question for token in ("列出", "有哪些", "显示", "查看", "list", "show"))
        if not question_has_listing_intent:
            return None

        alias_map = {
            "name": ("名字", "姓名", "名称", "name"),
            "theme": ("主题", "theme"),
            "country": ("国家", "country"),
            "age": ("年龄", "age"),
            "concert_name": ("演唱会名称", "音乐会名称", "concert name"),
        }

        for table in schema_subgraph.tables:
            for column in schema_subgraph.columns:
                if "." not in column.name:
                    continue
                table_name, column_name = column.name.split(".", 1)
                if table_name != table.name:
                    continue
                lowered = column_name.lower()
                aliases = alias_map.get(lowered, ()) + (lowered,)
                if any(alias in question for alias in aliases):
                    requested_columns.append((table.name, column_name))

        if not requested_columns:
            return None

        primary_table = requested_columns[0][0]
        selected_columns = []
        for table_name, column_name in requested_columns:
            if table_name == primary_table and column_name not in selected_columns:
                selected_columns.append(column_name)
        if not selected_columns:
            return None

        columns_sql = ", ".join(f'"{column}"' for column in selected_columns)
        return SQLCandidate(
            sql=f'SELECT DISTINCT {columns_sql} FROM "{primary_table}" LIMIT 20',
            reasoning="基于 schema 和问题中的字段词，本地生成字段列举查询。",
            dialect="sqlite",
            confidence=0.68,
        )

    def _extract_json_object(self, content: str) -> dict:
        fenced = re.findall(r"```(?:json)?\s*(.*?)```", content, flags=re.DOTALL | re.IGNORECASE)
        candidate = fenced[0].strip() if fenced else content.strip()
        start = candidate.find("{")
        end = candidate.rfind("}")
        if start >= 0 and end > start:
            candidate = candidate[start : end + 1]
        try:
            import json

            return json.loads(candidate)
        except Exception as exc:
            raise RuntimeError(f"Could not parse LLM JSON payload: {content}") from exc

    def _validate_generated_sql(self, sql: str, schema_subgraph: SchemaSubgraph) -> None:
        normalized = sql.strip().lower()
        if not normalized.startswith("select"):
            raise RuntimeError(f"Generated SQL is not a SELECT statement: {sql}")
        if ";" in normalized[:-1]:
            raise RuntimeError(f"Generated SQL contains multiple statements: {sql}")
        forbidden = ("drop ", "delete ", "update ", "insert ", "alter ", "create ", "attach ", "pragma ")
        if any(token in normalized for token in forbidden):
            raise RuntimeError(f"Generated SQL contains forbidden operations: {sql}")
        table_names = {table.name.lower() for table in schema_subgraph.tables}
        mentioned = set(re.findall(r"(?:from|join)\s+\"?([a-zA-Z_][\w]*)\"?", normalized))
        if mentioned and not mentioned.issubset(table_names):
            raise RuntimeError(f"Generated SQL references unknown tables: {sql}")


class ConfigurableSQLRepairer(SQLRepairer):
    def __init__(self, llm_client: OpenAICompatibleClient | None = None, db_id: str | None = None, catalog: CSpiderCatalog | None = None) -> None:
        self.llm_client = llm_client
        self.db_id = db_id
        self.catalog = catalog

    def repair(self, candidate: SQLCandidate, report: ValidationReport, state: AgentState) -> RepairAttempt:
        if self.llm_client is not None and self.db_id and self.catalog is not None:
            try:
                repaired_sql = self._repair_with_llm(candidate, report, state)
                return RepairAttempt(
                    iteration=len(state.repair_history) + 1,
                    input_sql=candidate.sql,
                    repaired_sql=repaired_sql,
                    rationale="已基于执行报错和 schema 约束重新生成修复 SQL。",
                )
            except RuntimeError:
                pass
        return RepairAttempt(
            iteration=len(state.repair_history) + 1,
            input_sql=candidate.sql,
            repaired_sql=candidate.sql,
            rationale="当前没有可用的在线修复路径，保留原 SQL。",
        )

    def _repair_with_llm(self, candidate: SQLCandidate, report: ValidationReport, state: AgentState) -> str:
        schema_subgraph = state.schema_subgraph or self.catalog.extract_schema_subgraph(self.db_id)
        schema_lines = [table.name for table in schema_subgraph.tables[:12]]
        join_lines = [join.join_condition for join in schema_subgraph.joins[:8]]
        prompt = "\n".join(
            [
                f"database_id: {self.db_id}",
                f"question: {state.query.raw_text}",
                f"failed_sql: {candidate.sql}",
                f"execution_error: {'; '.join(report.issues)}",
                f"available_tables: {', '.join(schema_lines)}",
                f"join_relations: {'; '.join(join_lines) or 'none'}",
                '只返回一个 JSON 对象，字段必须严格为: {"sql": string, "reasoning": string}.',
                "修复约束:",
                "1. 保持语义尽量不变，只修复报错点。",
                "2. 只能使用 schema 中存在的表、列和连接关系。",
                "3. 只能输出单条 SQLite SELECT 语句。",
                "4. 不要输出 markdown，不要解释，不要道歉。",
            ]
        )
        response = self.llm_client.complete(
            ModelRequest(
                prompt=prompt,
                system_prompt=(
                    "你是一个 SQL 修复器。"
                    "你只能返回严格 JSON，sql 字段必须是修复后的单条 SQLite SELECT。"
                ),
                temperature=0.0,
                metadata={"response_format": {"type": "json_object"}},
            )
        )
        payload = self._extract_json_object(response.content)
        repaired_sql = (payload.get("sql") or "").strip()
        if not repaired_sql:
            raise RuntimeError("LLM repair response did not include SQL.")
        self._validate_repaired_sql(repaired_sql, schema_subgraph)
        return repaired_sql

    def _extract_json_object(self, content: str) -> dict:
        fenced = re.findall(r"```(?:json)?\s*(.*?)```", content, flags=re.DOTALL | re.IGNORECASE)
        candidate = fenced[0].strip() if fenced else content.strip()
        start = candidate.find("{")
        end = candidate.rfind("}")
        if start >= 0 and end > start:
            candidate = candidate[start : end + 1]
        try:
            import json

            return json.loads(candidate)
        except Exception as exc:
            raise RuntimeError(f"Could not parse repair JSON payload: {content}") from exc

    def _validate_repaired_sql(self, sql: str, schema_subgraph: SchemaSubgraph) -> None:
        normalized = sql.strip().lower()
        if not normalized.startswith("select"):
            raise RuntimeError(f"Repaired SQL is not a SELECT statement: {sql}")
        if ";" in normalized[:-1]:
            raise RuntimeError(f"Repaired SQL contains multiple statements: {sql}")
        table_names = {table.name.lower() for table in schema_subgraph.tables}
        mentioned = set(re.findall(r"(?:from|join)\s+\"?([a-zA-Z_][\w]*)\"?", normalized))
        if mentioned and not mentioned.issubset(table_names):
            raise RuntimeError(f"Repaired SQL references unknown tables: {sql}")
