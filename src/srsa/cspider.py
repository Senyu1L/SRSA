from __future__ import annotations

import json
import re
import sqlite3
from dataclasses import dataclass
from difflib import SequenceMatcher
from pathlib import Path

from srsa.contracts.models import JoinRelation, RetrievedExample, SchemaEntityRef, SchemaSubgraph
from srsa.contracts.enums import RetrievalKind


@dataclass
class CSpiderDatabaseInfo:
    db_id: str
    sqlite_path: Path
    table_names: list[str]
    table_names_original: list[str]


class CSpiderCatalog:
    def __init__(self, dataset_root: Path) -> None:
        self.dataset_root = dataset_root
        self.database_root = dataset_root / "database"
        self._tables = self._load_json(dataset_root / "tables.json")
        self._dev_examples = self._load_json(dataset_root / "dev.json")
        self._databases = self._build_databases()

    def list_databases(self) -> list[CSpiderDatabaseInfo]:
        return list(self._databases.values())

    def has_database(self, db_id: str) -> bool:
        return db_id in self._databases

    def default_db_id(self) -> str:
        if "concert_singer" in self._databases:
            return "concert_singer"
        return next(iter(self._databases))

    def get_database_info(self, db_id: str) -> CSpiderDatabaseInfo:
        return self._databases[db_id]

    def get_db_path(self, db_id: str) -> Path:
        return self.get_database_info(db_id).sqlite_path

    def list_database_summaries(self) -> list[dict]:
        summaries = []
        for info in self.list_databases():
            summaries.append(
                {
                    "db_id": info.db_id,
                    "table_count": len(info.table_names_original),
                    "sqlite_path": str(info.sqlite_path),
                }
            )
        return summaries

    def extract_schema_subgraph(self, db_id: str, query_text: str = "") -> SchemaSubgraph:
        record = self._schema_record(db_id)
        tables: list[SchemaEntityRef] = []
        columns: list[SchemaEntityRef] = []
        joins: list[JoinRelation] = []

        table_names = record["table_names_original"]
        for table_name in table_names:
            tables.append(SchemaEntityRef(entity_type="table", name=table_name))

        column_names_original = record["column_names_original"]
        for table_idx, column_name in column_names_original:
            if table_idx < 0:
                continue
            table_name = table_names[table_idx]
            columns.append(SchemaEntityRef(entity_type="column", name=f"{table_name}.{column_name}"))

        primary_keys = set(record.get("primary_keys", []))
        for left_idx, right_idx in record.get("foreign_keys", []):
            left_table_idx, left_column = column_names_original[left_idx]
            right_table_idx, right_column = column_names_original[right_idx]
            if left_table_idx < 0 or right_table_idx < 0:
                continue
            left_table = table_names[left_table_idx]
            right_table = table_names[right_table_idx]
            joins.append(
                JoinRelation(
                    left_table=left_table,
                    right_table=right_table,
                    join_condition=f'{left_table}."{left_column}" = {right_table}."{right_column}"',
                )
            )

        return SchemaSubgraph(tables=tables, columns=columns, joins=joins)

    def search_examples(self, db_id: str, query_text: str, top_k: int = 5) -> list[RetrievedExample]:
        query_text_lower = query_text.lower()
        matches: list[RetrievedExample] = []
        for item in self._dev_examples:
            if item.get("db_id") != db_id:
                continue
            question = item.get("question", "")
            sql = item.get("query", "")
            score = self._similarity(query_text_lower, question.lower())
            matches.append(
                RetrievedExample(
                    question=question,
                    sql=sql,
                    score=score,
                    retrieval_kind=RetrievalKind.HYBRID,
                    tags=[db_id],
                )
            )
        matches.sort(key=lambda example: example.score, reverse=True)
        return matches[:top_k]

    def search_related_tables(self, db_id: str, query_text: str, top_k: int = 4) -> list[str]:
        schema = self.introspect_database(db_id)
        query_lower = query_text.lower()
        query_tokens = self._tokenize(query_text)
        scored: list[tuple[float, str]] = []
        for table_name, columns in schema.items():
            score = 0.0
            table_lower = table_name.lower()
            table_tokens = self._tokenize(table_name)
            aliases = self._table_aliases(db_id, table_name, columns)
            if table_lower in query_lower:
                score += 3.0
            score += len(query_tokens.intersection(table_tokens)) * 1.5
            for alias in aliases:
                alias_lower = alias.lower()
                if alias_lower and alias_lower in query_lower:
                    score += 3.4 if any(ord(char) > 127 for char in alias_lower) else 2.4
            for column in columns:
                column_lower = column.lower()
                column_tokens = self._tokenize(column)
                if column_lower in query_lower:
                    score += 1.2
                score += len(query_tokens.intersection(column_tokens)) * 0.6
            if score > 0:
                scored.append((score, table_name))
        scored.sort(key=lambda item: item[0], reverse=True)
        return [table_name for _, table_name in scored[:top_k]]

    def introspect_database(self, db_id: str) -> dict[str, list[str]]:
        db_path = self.get_db_path(db_id)
        schema: dict[str, list[str]] = {}
        connection = sqlite3.connect(db_path)
        try:
            cursor = connection.cursor()
            for table_name in self.get_database_info(db_id).table_names_original:
                rows = cursor.execute(f'PRAGMA table_info("{table_name}")').fetchall()
                schema[table_name] = [row[1] for row in rows]
        finally:
            connection.close()
        return schema

    def _build_databases(self) -> dict[str, CSpiderDatabaseInfo]:
        databases: dict[str, CSpiderDatabaseInfo] = {}
        for record in self._tables:
            db_id = record["db_id"]
            sqlite_path = self.database_root / db_id / f"{db_id}.sqlite"
            if not sqlite_path.exists():
                continue
            databases[db_id] = CSpiderDatabaseInfo(
                db_id=db_id,
                sqlite_path=sqlite_path,
                table_names=record["table_names"],
                table_names_original=record["table_names_original"],
            )
        return databases

    def _schema_record(self, db_id: str) -> dict:
        for record in self._tables:
            if record["db_id"] == db_id:
                return record
        raise KeyError(f"Unknown db_id: {db_id}")

    def _load_json(self, path: Path):
        with path.open("r", encoding="utf-8") as handle:
            return json.load(handle)

    def _similarity(self, left: str, right: str) -> float:
        return SequenceMatcher(a=left, b=right).ratio()

    def _tokenize(self, text: str) -> set[str]:
        normalized = text.lower().replace("_", " ")
        tokens = {item for item in re.split(r"[^a-zA-Z0-9]+", normalized) if item}
        return tokens

    def _table_aliases(self, db_id: str, table_name: str, columns: list[str]) -> set[str]:
        aliases = {table_name.lower(), table_name.lower().replace("_", " ")}
        aliases.update(column.lower() for column in columns)

        db_aliases = {
            "concert_singer": {
                "singer": {"歌手", "艺人", "歌星", "演唱者"},
                "concert": {"演唱会", "音乐会", "演出", "表演"},
                "stadium": {"场馆", "体育馆", "会场", "场地"},
                "singer_in_concert": {"参演", "参加演唱会", "歌手演唱会", "出演关系"},
            }
        }
        aliases.update(db_aliases.get(db_id, {}).get(table_name, set()))
        return aliases
