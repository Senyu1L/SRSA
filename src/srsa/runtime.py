from __future__ import annotations

from srsa.config import SRSASettings, load_settings
from srsa.contracts.models import AgentState, DialogueTurn
from srsa.cspider import CSpiderCatalog
from srsa.implementations.agents import (
    BasicResultExplainer,
    BasicSQLValidator,
    BasicStructuralRetriever,
    BasicValidationRepairCoordinator,
    CSpiderIntentParser,
    LLMClarificationAgent,
    LLMIntentParser,
    CSpiderSchemaExtractor,
    CSpiderTaskPlanner,
    ConfigurableSQLGenerator,
    ConfigurableSQLRepairer,
    RuleBasedClarificationAgent,
)
from srsa.implementations.orchestrator import BasicExecutionController
from srsa.implementations.tools import (
    CSpiderMetadataStore,
    CSpiderSchemaGraphTool,
    CSpiderVectorRetrievalTool,
    InMemoryConversationMemory,
    InMemoryLoggingMonitor,
    SQLiteSQLExecutor,
)
from srsa.implementations.user import BasicUserInteractionPort
from srsa.llm import OpenAICompatibleClient


class SRSARuntime:
    """Runtime that supports real CSpider SQLite databases and an optional live LLM path."""

    def __init__(self, settings: SRSASettings | None = None) -> None:
        self.settings = settings or load_settings()
        self.catalog = CSpiderCatalog(self.settings.dataset_root)
        self.user_port = BasicUserInteractionPort()
        self.memory = InMemoryConversationMemory()
        self.logger = InMemoryLoggingMonitor()
        self.llm_client = OpenAICompatibleClient(self.settings) if self.settings.llm_enabled else None

    def list_databases(self) -> list[dict]:
        return self.catalog.list_database_summaries()

    def resolve_db_id(self, db_id: str | None = None) -> str:
        candidate = db_id or self.settings.default_db_id
        if not self.catalog.has_database(candidate):
            return self.catalog.default_db_id()
        return candidate

    def run_query(self, query_text: str, session_id: str = "demo-session", db_id: str | None = None) -> AgentState:
        resolved_db_id = self.resolve_db_id(db_id)
        query = self.user_port.receive_query(query_text, session_id=session_id)
        query.db_id = resolved_db_id
        state = AgentState(query=query, active_db_id=resolved_db_id)

        history = self.memory.load(session_id)
        state.dialogue_history.extend(history)
        new_turn = DialogueTurn(role="user", content=query_text)
        state.dialogue_history.append(new_turn)
        self.memory.append(session_id, new_turn)

        controller = self._build_controller(resolved_db_id)
        final_state = controller.run(state)
        if final_state.final_response:
            self.memory.append(session_id, DialogueTurn(role="assistant", content=final_state.final_response.answer_text))
        return final_state

    def _build_controller(self, db_id: str) -> BasicExecutionController:
        metadata_store = CSpiderMetadataStore(self.catalog, db_id)
        schema_graph = CSpiderSchemaGraphTool(self.catalog, db_id)
        vector_tool = CSpiderVectorRetrievalTool(self.catalog, db_id)
        executor = SQLiteSQLExecutor(self.catalog.get_db_path(db_id))

        intent_parser = (
            LLMIntentParser(self.catalog, db_id, self.llm_client)
            if self.llm_client is not None
            else CSpiderIntentParser(self.catalog, db_id)
        )
        clarification_agent = (
            LLMClarificationAgent(self.catalog, db_id, self.llm_client)
            if self.llm_client is not None
            else RuleBasedClarificationAgent()
        )
        schema_extractor = CSpiderSchemaExtractor(self.catalog, db_id, schema_graph)
        retriever = BasicStructuralRetriever(vector_tool)
        planner = CSpiderTaskPlanner()
        sql_generator = ConfigurableSQLGenerator(db_id=db_id, catalog=self.catalog, llm_client=self.llm_client)
        validator = BasicSQLValidator(executor)
        repairer = ConfigurableSQLRepairer(llm_client=self.llm_client, db_id=db_id, catalog=self.catalog)
        validation_repair = BasicValidationRepairCoordinator(validator, repairer)
        result_explainer = BasicResultExplainer(metadata_store)

        return BasicExecutionController(
            intent_parser=intent_parser,
            clarification_agent=clarification_agent,
            schema_extractor=schema_extractor,
            retriever=retriever,
            planner=planner,
            sql_generator=sql_generator,
            validation_repair=validation_repair,
            result_explainer=result_explainer,
            logger=self.logger,
        )
