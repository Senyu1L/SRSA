import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from srsa.config import SRSASettings
from srsa.contracts.enums import WorkflowStage
from srsa.runtime import SRSARuntime


class RuntimeSmokeTest(unittest.TestCase):
    def build_runtime(self) -> SRSARuntime:
        return SRSARuntime(
            settings=SRSASettings(
                dataset_root=ROOT / "data" / "CSpider",
                default_db_id="concert_singer",
                llm_mode="disabled",
                openai_base_url="",
                openai_api_key="",
                openai_model="",
                request_timeout_seconds=30,
            )
        )

    def test_real_database_query_reaches_answer(self) -> None:
        runtime = self.build_runtime()
        state = runtime.run_query("我们有多少歌手？", db_id="concert_singer")
        self.assertEqual(state.stage, WorkflowStage.ANSWER_READY)
        self.assertIsNotNone(state.final_response)
        self.assertIn("结果首行", state.final_response.answer_text)
        self.assertEqual(state.active_db_id, "concert_singer")
        self.assertIsNotNone(state.parsed_intent)
        self.assertTrue(state.parsed_intent.is_database_query)
        self.assertIn("singer", state.parsed_intent.target_entities)

    def test_ambiguous_time_query_requests_clarification(self) -> None:
        runtime = self.build_runtime()
        state = runtime.run_query("Show recent singers", db_id="concert_singer")
        self.assertEqual(state.stage, WorkflowStage.CLARIFICATION_REQUIRED)
        self.assertIsNotNone(state.final_response)
        self.assertIn("时间范围", state.final_response.answer_text)

    def test_non_database_query_short_circuits(self) -> None:
        runtime = self.build_runtime()
        state = runtime.run_query("你好，你是谁？", db_id="concert_singer")
        self.assertEqual(state.stage, WorkflowStage.ANSWER_READY)
        self.assertIsNotNone(state.final_response)
        self.assertIsNotNone(state.parsed_intent)
        self.assertFalse(state.parsed_intent.is_database_query)
        self.assertIsNone(state.sql_candidate)

    def test_database_query_is_not_misclassified_after_chitchat(self) -> None:
        runtime = self.build_runtime()
        runtime.run_query("你好，你是谁？", session_id="mixed-session", db_id="concert_singer")
        state = runtime.run_query("2014年有哪些演唱会？", session_id="mixed-session", db_id="concert_singer")
        self.assertIsNotNone(state.parsed_intent)
        self.assertTrue(state.parsed_intent.is_database_query)
        self.assertIn("concert", state.parsed_intent.target_entities)
        self.assertNotIn("这看起来不是一个数据库查询问题", state.final_response.answer_text if state.final_response else "")

    def test_top_singers_query_uses_schema_driven_sql_fallback(self) -> None:
        runtime = self.build_runtime()
        state = runtime.run_query("列出年龄最大的 3 位歌手", db_id="concert_singer")
        self.assertEqual(state.stage, WorkflowStage.ANSWER_READY)
        self.assertIsNotNone(state.sql_candidate)
        self.assertIn("FROM singer", state.sql_candidate.sql)
        self.assertIn("ORDER BY Age DESC", state.sql_candidate.sql)

    def test_schema_related_question_is_treated_as_database_query(self) -> None:
        runtime = self.build_runtime()
        state = runtime.run_query("演唱会有哪些主题", db_id="concert_singer")
        self.assertIsNotNone(state.parsed_intent)
        self.assertTrue(state.parsed_intent.is_database_query)
        self.assertIn("concert", state.parsed_intent.target_entities)
        self.assertIsNotNone(state.sql_candidate)
        self.assertIn('FROM "concert"', state.sql_candidate.sql)
        self.assertIn('"Theme"', state.sql_candidate.sql)


if __name__ == "__main__":
    unittest.main()
