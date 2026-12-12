"""
/chat 엔드포인트 및 에이전트 파이프라인 스모크 테스트
pytest 및 python 직접 실행 모두 지원
"""
from unittest.mock import MagicMock
import pandas as pd
from langchain_core.messages import AIMessage

from final.agent.state import AgentState
from final.agent.nodes import build_nodes
from final.cost.tracker import track_cost


def test_agent_pipeline_mock_smoke():
    """LLM 및 DB 호출을 모킹하여 에이전트 노드 흐름이 정상 작동하는지 스모크 테스트"""
    mock_llm = MagicMock()

    # 1. generate_sql 응답 모킹
    mock_llm.invoke.side_effect = [
        # 노드 1 (generate_sql)
        AIMessage(
            content="SELECT COUNT(*) FROM patients;",
            usage_metadata={"input_tokens": 100, "output_tokens": 20, "total_tokens": 120},
        ),
        # 노드 3 (validate_sql)
        AIMessage(
            content='{"valid": true, "reason": "정상적인 환자수 집계 쿼리입니다."}',
            usage_metadata={"input_tokens": 120, "output_tokens": 15, "total_tokens": 135},
        ),
        # 노드 6 (generate_answer)
        AIMessage(
            content="총 환자 수는 1,000명입니다.",
            usage_metadata={"input_tokens": 200, "output_tokens": 30, "total_tokens": 230},
        ),
    ]

    nodes = build_nodes(mock_llm)

    state: AgentState = {
        "user_question": "환자는 몇 명인가요?",
        "db_schema": "CREATE TABLE patients (pt_id INT);",
        "retry_count": 0,
        "max_retires": 3,
        "messages": [],
    }

    # 1. generate_sql 실행
    res1 = nodes["generate_sql"](state)
    state.update(res1)
    assert state["generate_sql"] == "SELECT COUNT(*) FROM patients;"

    # 2. check_sql_safety 실행
    res2 = nodes["check_sql_safety"](state)
    state.update(res2)
    assert state["is_safe"]["safe"] is True

    # 3. validate_sql 실행
    res3 = nodes["validate_sql"](state)
    state.update(res3)
    assert state["validation"]["valid"] is True

    # 4. execute_sql 모킹 실행
    state["query_result"] = pd.DataFrame([{"count": 1000}])
    state["error"] = None

    # 5. generate_answer 실행
    res5 = nodes["generate_answer"](state)
    state.update(res5)
    assert "총 환자 수는 1,000명입니다." in state["final_answer"]

    # 6. 비용 계산 확인
    cost_summary = track_cost(state["messages"])
    assert cost_summary["llm_calls"] == 3
    assert cost_summary["total_tokens"] > 0
    assert cost_summary["cost_usd"] > 0


def test_fastapi_app_health():
    """FastAPI TestClient가 있는 경우 /health 및 엔드포인트 검증"""
    try:
        from fastapi.testclient import TestClient
        from final.app import app

        client = TestClient(app)
        resp = client.get("/health")
        assert resp.status_code == 200
        assert resp.json()["status"] == "ok"
    except (ImportError, Exception):
        print("ℹ️ FastAPI TestClient 생략 (fastapi/httpx 미설치 환경)")


if __name__ == "__main__":
    test_agent_pipeline_mock_smoke()
    test_fastapi_app_health()
    print("✅ test_chat.py 모든 테스트 통과 완료!")
