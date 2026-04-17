from __future__ import annotations

import argparse
import json
from dataclasses import asdict, is_dataclass
from datetime import datetime
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from srsa.runtime import SRSARuntime

WEB_ROOT = Path(__file__).resolve().parents[2] / "webapp"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run the SRSA demo web server.")
    parser.add_argument("--host", default="127.0.0.1", help="Host to bind.")
    parser.add_argument("--port", type=int, default=8000, help="Port to bind.")
    return parser


def build_payload(state) -> dict:
    payload = dataclass_to_dict(state)
    runtime_status = build_runtime_status(SRSARequestHandler.runtime)
    payload["recommended_questions"] = []
    payload["clarification_options"] = build_clarification_options(state)
    payload["chart_card"] = build_chart_card(state)
    payload["active_db_id"] = state.active_db_id
    payload["runtime_status"] = runtime_status
    payload["final_output"] = build_final_output(state)
    payload["summary_cards"] = [
        {
            "label": "当前阶段",
            "value": state.stage.value,
        },
        {
            "label": "模型通道",
            "value": "在线大模型" if runtime_status["llm_enabled"] else "本地回退",
        },
        {
            "label": "在线模型",
            "value": runtime_status["model_name"] or "未配置",
        },
        {
            "label": "检索示例数",
            "value": str(len(state.retrieved_examples)),
        },
        {
            "label": "修复轮次",
            "value": str(len(state.repair_history)),
        },
    ]
    return payload


def build_clarification_options(state) -> list[dict]:
    if not state.clarification_decision or state.clarification_decision.status.value != "required":
        return []

    base_query = state.query.raw_text
    unresolved_slots = state.clarification_decision.unresolved_slots
    options: list[dict] = []
    if "time_range" in unresolved_slots:
        options = [
            {"label": "本月", "value": "this month", "query": f"{base_query} this month"},
            {"label": "近 30 天", "value": "last 30 days", "query": f"{base_query} last 30 days"},
            {"label": "近期", "value": "recently", "query": f"{base_query} recently"},
        ]
    return options


def build_chart_card(state) -> dict | None:
    report = state.validation_report
    if report is None:
        return None
    execution = report.execution_result
    if execution is None or not execution.rows or len(execution.columns) < 2:
        return None

    label_key = execution.columns[0]
    value_key = execution.columns[1]
    points = []
    for row in execution.rows[:8]:
        value = row.get(value_key)
        if isinstance(value, (int, float)):
            points.append({"label": str(row.get(label_key, "")), "value": value})

    if not points:
        return None

    return {
        "title": f"{label_key} 的 {value_key}",
        "label_key": label_key,
        "value_key": value_key,
        "points": points,
    }


def build_runtime_status(runtime: SRSARuntime) -> dict:
    settings = runtime.settings
    return {
        "llm_enabled": settings.llm_enabled,
        "model_name": settings.openai_model,
        "base_url": settings.openai_base_url,
    }


def build_final_output(state) -> dict:
    execution = state.validation_report.execution_result if state.validation_report else None
    generated_sql = _resolve_generated_sql(state)
    execution_error = execution.error_message if execution else None
    if execution_error is None and state.final_response and state.stage.value == "failed":
        execution_error = state.final_response.reasoning_summary
    if state.stage.value == "clarification_required":
        execution_status = "clarification_required"
    else:
        execution_status = "success" if execution and execution.success else "failed"
    return {
        "user_query": state.query.raw_text,
        "intent": {
            "task_type": "sql_query" if state.parsed_intent and state.parsed_intent.is_database_query else "non_sql_query",
            "logic": _infer_logic_operator(state.query.raw_text),
        },
        "related_schema": _build_related_schema(state),
        "generated_sql": generated_sql,
        "execution_info": {
            "status": execution_status,
            "error": execution_error,
            "row_count": execution.row_count if execution else 0,
        },
        "result_preview": execution.rows[:5] if execution else [],
        "final_answer": state.final_response.answer_text if state.final_response else "",
    }


def _infer_logic_operator(query_text: str) -> str:
    text = query_text.lower()
    if " 或 " in query_text or "或者" in query_text or " or " in text:
        return "or"
    if " 和 " in query_text or "并且" in query_text or " and " in text:
        return "and"
    return "single"


def _resolve_generated_sql(state) -> str | None:
    if state.repair_history:
        repaired_sql = state.repair_history[-1].repaired_sql
        if repaired_sql:
            return repaired_sql
    if state.final_response and state.final_response.sql:
        return state.final_response.sql
    if state.sql_candidate and state.sql_candidate.sql:
        return state.sql_candidate.sql
    return None


def _build_related_schema(state) -> dict:
    schema = state.schema_subgraph
    if schema is None:
        return {"tables": [], "join_paths": []}

    columns_by_table: dict[str, list[str]] = {}
    for column in schema.columns:
        if "." not in column.name:
            continue
        table_name, column_name = column.name.split(".", 1)
        bucket = columns_by_table.setdefault(table_name, [])
        if column_name not in bucket:
            bucket.append(column_name)

    tables = []
    for table in schema.tables:
        tables.append(
            {
                "name": table.name,
                "columns": columns_by_table.get(table.name, []),
            }
        )

    return {
        "tables": tables,
        "join_paths": [join.join_condition for join in schema.joins],
    }


def dataclass_to_dict(value):
    if is_dataclass(value):
        return {key: dataclass_to_dict(item) for key, item in asdict(value).items()}
    if isinstance(value, list):
        return [dataclass_to_dict(item) for item in value]
    if isinstance(value, dict):
        return {key: dataclass_to_dict(item) for key, item in value.items()}
    return value


class SRSARequestHandler(BaseHTTPRequestHandler):
    runtime = SRSARuntime()
    session_runs: dict[str, list[dict]] = {}

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path == "/api/health":
            self._send_json({"status": "ok", "runtime_status": build_runtime_status(self.runtime)})
            return
        if parsed.path == "/api/examples":
            db_id = self.runtime.resolve_db_id()
            examples = self.runtime.catalog.search_examples(db_id, "count records", top_k=6)
            self._send_json({"examples": [item.question for item in examples], "db_id": db_id})
            return
        if parsed.path == "/api/databases":
            self._send_json(
                {
                    "databases": self.runtime.list_databases(),
                    "default_db_id": self.runtime.resolve_db_id(),
                }
            )
            return
        if parsed.path.startswith("/api/sessions/"):
            session_id = parsed.path.removeprefix("/api/sessions/").strip("/")
            self._send_json({"session_id": session_id, "runs": self.session_runs.get(session_id, [])})
            return
        self._serve_static(parsed.path)

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path != "/api/query":
            self._send_json({"error": "Not found"}, status=HTTPStatus.NOT_FOUND)
            return

        length = int(self.headers.get("Content-Length", "0"))
        raw_body = self.rfile.read(length)
        try:
            body = json.loads(raw_body.decode("utf-8"))
        except json.JSONDecodeError:
            self._send_json({"error": "Invalid JSON body"}, status=HTTPStatus.BAD_REQUEST)
            return

        query = str(body.get("query", "")).strip()
        session_id = str(body.get("session_id", "web-demo")).strip() or "web-demo"
        db_id = str(body.get("db_id", "")).strip() or None
        if not query:
            self._send_json({"error": "Query is required"}, status=HTTPStatus.BAD_REQUEST)
            return

        state = self.runtime.run_query(query, session_id=session_id, db_id=db_id)
        payload = build_payload(state)
        payload["recommended_questions"] = [
            item.question for item in self.runtime.catalog.search_examples(state.active_db_id, query, top_k=6)
        ]
        self._record_session_run(session_id, query, payload)
        payload["session_history"] = self.session_runs.get(session_id, [])
        payload["available_databases"] = self.runtime.list_databases()
        self._send_json(payload)

    def _serve_static(self, path: str) -> None:
        relative = "index.html" if path in ("/", "") else path.lstrip("/")
        file_path = (WEB_ROOT / relative).resolve()
        if not str(file_path).startswith(str(WEB_ROOT)) or not file_path.exists() or not file_path.is_file():
            self._send_json({"error": "Not found"}, status=HTTPStatus.NOT_FOUND)
            return

        content_type = "text/plain; charset=utf-8"
        if file_path.suffix == ".html":
            content_type = "text/html; charset=utf-8"
        elif file_path.suffix == ".css":
            content_type = "text/css; charset=utf-8"
        elif file_path.suffix == ".js":
            content_type = "application/javascript; charset=utf-8"

        data = file_path.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _send_json(self, payload: dict, status: HTTPStatus = HTTPStatus.OK) -> None:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, format: str, *args) -> None:
        return

    def _record_session_run(self, session_id: str, query: str, payload: dict) -> None:
        final_response = payload.get("final_response") or {}
        sql_candidate = payload.get("sql_candidate") or {}
        run = {
            "run_id": f"{session_id}-{len(self.session_runs.get(session_id, [])) + 1}",
            "query": query,
            "stage": payload.get("stage"),
            "answer": final_response.get("answer_text"),
            "timestamp": datetime.now().strftime("%H:%M:%S"),
            "sql_preview": sql_candidate.get("sql"),
        }
        history = self.session_runs.setdefault(session_id, [])
        history.insert(0, run)
        del history[12:]


def main() -> int:
    args = build_parser().parse_args()
    server = ThreadingHTTPServer((args.host, args.port), SRSARequestHandler)
    print(f"SRSA web server running at http://{args.host}:{args.port}")
    runtime_status = build_runtime_status(SRSARequestHandler.runtime)
    print(
        "LLM status:",
        "enabled" if runtime_status["llm_enabled"] else "disabled",
        f"model={runtime_status['model_name'] or 'none'}",
        f"base_url={runtime_status['base_url']}",
    )
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
