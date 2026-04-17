from srsa.agent_control.execution_controller.interfaces import ExecutionController
from srsa.contracts.enums import ClarificationStatus, WorkflowStage
from srsa.contracts.models import AgentState, DialogueTurn, FinalResponse
from srsa.contracts.errors import SQLGenerationError, ValidationFailedError
from srsa.contracts.runtime import LogEvent


class BasicExecutionController(ExecutionController):
    """Serial orchestrator for the minimal runnable flow."""

    def __init__(
        self,
        *,
        intent_parser,
        clarification_agent,
        schema_extractor,
        retriever,
        planner,
        sql_generator,
        validation_repair,
        result_explainer,
        logger,
    ) -> None:
        self.intent_parser = intent_parser
        self.clarification_agent = clarification_agent
        self.schema_extractor = schema_extractor
        self.retriever = retriever
        self.planner = planner
        self.sql_generator = sql_generator
        self.validation_repair = validation_repair
        self.result_explainer = result_explainer
        self.logger = logger

    def run(self, state: AgentState) -> AgentState:
        self._log(state, "workflow_started", "Starting SRSA workflow.")
        state = self.intent_parser.update_state(state)
        self._snapshot(state)
        if state.parsed_intent and not state.parsed_intent.is_database_query:
            state.final_response = FinalResponse(
                answer_text=state.parsed_intent.domain_rationale
                or "这不是一个数据库查询问题。请改成你想统计、筛选、排序或查询的数据问题后再提问。",
                reasoning_summary="系统已判定该问题不属于数据库/SQL 问答流程。",
            )
            state.stage = WorkflowStage.ANSWER_READY
            self._log(state, "non_database_query", state.final_response.answer_text)
            return state

        state = self.clarification_agent.apply(state)
        self._snapshot(state)
        if state.clarification_decision and state.clarification_decision.status == ClarificationStatus.REQUIRED:
            state.final_response = self.result_explainer.explain(state)
            state.stage = WorkflowStage.CLARIFICATION_REQUIRED
            self._log(state, "clarification_required", state.final_response.answer_text)
            return state

        state = self.schema_extractor.update_state(state)
        self._snapshot(state)

        state = self.retriever.update_state(state)
        self._snapshot(state)

        state = self.planner.update_state(state)
        self._snapshot(state)

        try:
            state = self.sql_generator.update_state(state)
            self._snapshot(state)

            state = self.validation_repair.run(state)
            self._snapshot(state)
        except (SQLGenerationError, ValidationFailedError) as exc:
            state.stage = WorkflowStage.FAILED
            state.final_response = FinalResponse(
                answer_text="SQL 生成或校验失败，当前没有返回默认结果。",
                reasoning_summary=str(exc),
                sql=state.sql_candidate.sql if state.sql_candidate else None,
                execution_result=state.validation_report.execution_result if state.validation_report else None,
            )
            self._log(state, "workflow_failed", str(exc))
            return state

        state.final_response = self.finalize(state)
        state.stage = WorkflowStage.ANSWER_READY
        self._log(state, "workflow_completed", "Final response generated.")
        return state

    def finalize(self, state: AgentState) -> FinalResponse:
        return self.result_explainer.explain(state)

    def _log(self, state: AgentState, name: str, message: str) -> None:
        self.logger.log_event(LogEvent(name=name, stage=state.stage.value, message=message))

    def _snapshot(self, state: AgentState) -> None:
        self.logger.snapshot_state(state)
