from __future__ import annotations

import sqlite3

from srsa.contracts.models import DialogueTurn, ExecutionResult, JoinRelation, RetrievedExample, SchemaEntityRef, SchemaSubgraph
from srsa.contracts.runtime import LogEvent, RetrievalRequest
from srsa.cspider import CSpiderCatalog
from srsa.demo_data import ALIASES, EXAMPLES, METRICS, MOCK_RESULTS, SCHEMA
from srsa.tool_layer.conversation_memory.interfaces import ConversationMemory
from srsa.tool_layer.logging_monitoring.interfaces import LoggingMonitor
from srsa.tool_layer.metadata_store.interfaces import MetadataStore
from srsa.tool_layer.schema_graph.interfaces import SchemaGraphTool
from srsa.tool_layer.sql_executor.interfaces import SQLExecutor
from srsa.tool_layer.vector_retrieval.interfaces import VectorRetrievalTool


class InMemoryConversationMemory(ConversationMemory):
    def __init__(self) -> None:
        self._sessions: dict[str, list[DialogueTurn]] = {}

    def load(self, session_id: str) -> list[DialogueTurn]:
        return list(self._sessions.get(session_id, []))

    def append(self, session_id: str, turn: DialogueTurn) -> None:
        self._sessions.setdefault(session_id, []).append(turn)


class InMemoryLoggingMonitor(LoggingMonitor):
    def __init__(self) -> None:
        self.events: list[LogEvent] = []
        self.snapshots: list[str] = []

    def log_event(self, event: LogEvent) -> None:
        self.events.append(event)

    def snapshot_state(self, state) -> None:
        self.snapshots.append(f"{state.stage.value}:{state.query.normalized_text}")


class StaticMetadataStore(MetadataStore):
    def get_table_description(self, table_name: str) -> str | None:
        table = SCHEMA.get(table_name)
        return table["description"] if table else None

    def get_column_description(self, table_name: str, column_name: str) -> str | None:
        table = SCHEMA.get(table_name)
        if not table:
            return None
        return table["columns"].get(column_name)

    def resolve_alias(self, alias: str) -> str | None:
        return ALIASES.get(alias.lower()) or METRICS.get(alias.lower())


class StaticSchemaGraphTool(SchemaGraphTool):
    def get_neighbors(self, table_name: str) -> list[str]:
        table = SCHEMA.get(table_name, {})
        return list(table.get("neighbors", []))

    def extract_subgraph(self, seed_entities: list[str], max_hops: int = 2) -> SchemaSubgraph:
        tables: list[SchemaEntityRef] = []
        columns: list[SchemaEntityRef] = []
        joins: list[JoinRelation] = []
        included = set(seed_entities or ["sales"])
        if "products" in included:
            included.add("sales")
        if "stores" in included:
            included.add("sales")

        for table_name in sorted(included):
            spec = SCHEMA.get(table_name)
            if not spec:
                continue
            tables.append(SchemaEntityRef(entity_type="table", name=table_name, description=spec["description"]))
            for column_name, description in spec["columns"].items():
                columns.append(
                    SchemaEntityRef(
                        entity_type="column",
                        name=f"{table_name}.{column_name}",
                        description=description,
                    )
                )

        if {"sales", "products"}.issubset(included):
            joins.append(JoinRelation("sales", "products", "sales.product_id = products.product_id"))
        if {"sales", "stores"}.issubset(included):
            joins.append(JoinRelation("sales", "stores", "sales.store_id = stores.store_id"))

        return SchemaSubgraph(tables=tables, columns=columns, joins=joins)


class StaticVectorRetrievalTool(VectorRetrievalTool):
    def search_examples(self, request: RetrievalRequest) -> list[RetrievedExample]:
        query = request.query.lower()
        matches: list[RetrievedExample] = []
        for example in EXAMPLES:
            score = 0.2
            if "product" in query and "products" in example["tags"]:
                score += 0.4
            if "store" in query and "stores" in example["tags"]:
                score += 0.4
            if "month" in query and "monthly" in example["tags"]:
                score += 0.2
            matches.append(
                RetrievedExample(
                    question=example["question"],
                    sql=example["sql"],
                    score=min(score, 0.95),
                    tags=list(example["tags"]),
                )
            )
        return sorted(matches, key=lambda item: item.score, reverse=True)[: request.top_k]

    def search_knowledge(self, request: RetrievalRequest) -> list[str]:
        hints: list[str] = []
        for alias, value in ALIASES.items():
            if alias in request.query.lower():
                hints.append(f"{alias} -> {value}")
        return hints[: request.top_k]


class MockSQLExecutor(SQLExecutor):
    def execute(self, sql: str) -> ExecutionResult:
        normalized = sql.lower()
        if "unknown_table" in normalized or "invalid" in normalized:
            return ExecutionResult(
                success=False,
                error_message="relation does not exist or SQL contains invalid reference",
            )
        if "product_name" in normalized and "total_quantity" in normalized:
            payload = MOCK_RESULTS["product_ranking"]
            return ExecutionResult(
                success=True,
                rows=payload["rows"],
                columns=payload["columns"],
                row_count=len(payload["rows"]),
            )
        if "store_name" in normalized and "total_revenue" in normalized:
            payload = MOCK_RESULTS["store_low_revenue"]
            return ExecutionResult(
                success=True,
                rows=payload["rows"],
                columns=payload["columns"],
                row_count=len(payload["rows"]),
            )
        payload = MOCK_RESULTS["generic_count"]
        return ExecutionResult(
            success=True,
            rows=payload["rows"],
            columns=payload["columns"],
            row_count=len(payload["rows"]),
        )


class CSpiderMetadataStore(MetadataStore):
    def __init__(self, catalog: CSpiderCatalog, db_id: str) -> None:
        self.catalog = catalog
        self.db_id = db_id
        self._schema = catalog.introspect_database(db_id)

    def get_table_description(self, table_name: str) -> str | None:
        if table_name not in self._schema:
            return None
        return f'Table "{table_name}" in database "{self.db_id}".'

    def get_column_description(self, table_name: str, column_name: str) -> str | None:
        if table_name not in self._schema:
            return None
        if column_name not in self._schema[table_name]:
            return None
        return f'Column "{column_name}" in table "{table_name}".'

    def resolve_alias(self, alias: str) -> str | None:
        return alias


class CSpiderSchemaGraphTool(SchemaGraphTool):
    def __init__(self, catalog: CSpiderCatalog, db_id: str) -> None:
        self.catalog = catalog
        self.db_id = db_id
        self._subgraph = catalog.extract_schema_subgraph(db_id)

    def get_neighbors(self, table_name: str) -> list[str]:
        neighbors: list[str] = []
        for join in self._subgraph.joins:
            if join.left_table == table_name:
                neighbors.append(join.right_table)
            elif join.right_table == table_name:
                neighbors.append(join.left_table)
        return sorted(set(neighbors))

    def extract_subgraph(self, seed_entities: list[str], max_hops: int = 2) -> SchemaSubgraph:
        if not seed_entities:
            return self._subgraph

        target_tokens = {token.lower() for token in seed_entities}
        tables = []
        columns = []
        included_tables = set()
        for table in self._subgraph.tables:
            if table.name.lower() in target_tokens or any(token in table.name.lower() for token in target_tokens):
                tables.append(table)
                included_tables.add(table.name)
        if not tables:
            return self._subgraph

        for column in self._subgraph.columns:
            table_name = column.name.split(".", 1)[0]
            if table_name in included_tables:
                columns.append(column)

        joins = [
            join for join in self._subgraph.joins if join.left_table in included_tables or join.right_table in included_tables
        ]
        return SchemaSubgraph(tables=tables, columns=columns, joins=joins)


class CSpiderVectorRetrievalTool(VectorRetrievalTool):
    def __init__(self, catalog: CSpiderCatalog, db_id: str) -> None:
        self.catalog = catalog
        self.db_id = db_id

    def search_examples(self, request: RetrievalRequest) -> list[RetrievedExample]:
        return self.catalog.search_examples(self.db_id, request.query, top_k=request.top_k)

    def search_knowledge(self, request: RetrievalRequest) -> list[str]:
        schema = self.catalog.introspect_database(self.db_id)
        hits: list[str] = []
        query = request.query.lower()
        for table_name, columns in schema.items():
            if table_name.lower() in query:
                hits.append(f"table:{table_name}")
            for column in columns:
                if column.lower() in query:
                    hits.append(f"column:{table_name}.{column}")
        return hits[: request.top_k]


class SQLiteSQLExecutor(SQLExecutor):
    def __init__(self, sqlite_path) -> None:
        self.sqlite_path = sqlite_path

    def execute(self, sql: str) -> ExecutionResult:
        connection = sqlite3.connect(self.sqlite_path)
        connection.row_factory = sqlite3.Row
        try:
            cursor = connection.cursor()
            rows = cursor.execute(sql).fetchall()
            normalized_rows = [dict(row) for row in rows]
            columns = list(normalized_rows[0].keys()) if normalized_rows else [item[0] for item in cursor.description or []]
            return ExecutionResult(
                success=True,
                rows=normalized_rows,
                columns=columns,
                row_count=len(normalized_rows),
            )
        except sqlite3.Error as exc:
            return ExecutionResult(success=False, error_message=str(exc))
        finally:
            connection.close()
