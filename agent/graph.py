"""
LangGraph 그래프 빌드 및 컴파일 모듈
"""
from typing import Any, Optional
from langgraph.graph import END, START, StateGraph

from final.agent.nodes import build_nodes
from final.agent.routers import (
    check_query_status,
    route_after_safety,
    route_after_validation,
)
from final.agent.state import AgentState


def build_graph(llm: Optional[Any] = None):
    """
    StateGraph를 구성하고 컴파일하여 실행 가능한 Runnable 앱을 반환합니다.
    """
    nodes = build_nodes(llm)
    workflow = StateGraph(AgentState)

    # 1. 노드 등록 (6개)
    for name, func in nodes.items():
        workflow.add_node(name, func)

    # 2. 기본 엣지: START -> generate_sql -> check_sql_safety
    workflow.add_edge(START, "generate_sql")
    workflow.add_edge("generate_sql", "check_sql_safety")

    # 3. 보안 분기 엣지
    workflow.add_conditional_edges(
        "check_sql_safety",
        route_after_safety,
        {
            "validate_sql": "validate_sql",
            "generate_answer": "generate_answer",
        },
    )

    # 4. 쿼리 검증 분기 엣지
    workflow.add_conditional_edges(
        "validate_sql",
        route_after_validation,
        {
            "execute_sql": "execute_sql",
            "fix_sql": "fix_sql",
            "generate_answer": "generate_answer",
        },
    )

    # 5. DB 실행 결과 분기 엣지
    workflow.add_conditional_edges(
        "execute_sql",
        check_query_status,
        {
            "generate_answer": "generate_answer",
            "fix_sql": "fix_sql",
        },
    )

    # 6. 자가 치유(fix_sql) 후 재검증(validate_sql)
    workflow.add_edge("fix_sql", "validate_sql")

    # 7. 최종 답변 생성 후 종료
    workflow.add_edge("generate_answer", END)

    return workflow.compile()

