import argparse

from srsa.runtime import SRSARuntime


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run the minimal SRSA workflow skeleton.")
    parser.add_argument("--db-id", default=None, help="Target CSpider database id.")
    parser.add_argument("query", nargs="+", help="Natural language database question.")
    return parser


def main() -> int:
    args = build_parser().parse_args()
    query_text = " ".join(args.query)
    runtime = SRSARuntime()
    state = runtime.run_query(query_text, db_id=args.db_id)

    print(f"Stage: {state.stage.value}")
    if state.active_db_id:
        print(f"DB: {state.active_db_id}")
    if state.final_response:
        print(f"Answer: {state.final_response.answer_text}")
        if state.final_response.sql:
            print(f"SQL: {state.final_response.sql}")
    if state.clarification_decision and state.clarification_decision.questions:
        for item in state.clarification_decision.questions:
            print(f"Clarification: {item.question}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
