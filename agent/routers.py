"""
조건부 분기 라우터 함수 (3개)
"""
from final.agent.state import AgentState


def route_after_safety(state: AgentState) -> str:
    """
    SQL 보안 검사 결과에 따른 분기 라우터:
    - safe == True  -> 'validate_sql'로 진행
    - safe == False -> 'generate_answer'로 즉시 이동 (보안 차단)
    """
    is_safe_info = state.get("is_safe", {})
    if is_safe_info.get("safe", True):
        return "validate_sql"
    return "generate_answer"


def route_after_validation(state: AgentState) -> str:
    """
    SQL 검증 결과에 따른 라우터:
    - valid == True  -> 'execute_sql'
    - valid == False -> retry_count < max_retries이면 'fix_sql', 이상이면 'generate_answer'
    """
    val = state.get("validation", {})
    retries = state.get("retry_count", 0)
    max_retries = state.get("max_retires", state.get("max_retries", 3))

    if val.get("valid") is True:
        return "execute_sql"

    if retries >= max_retries:
        return "generate_answer"

    return "fix_sql"


def check_query_status(state: AgentState) -> str:
    """
    DB 실행 결과에 따른 라우터:
    - error 없음 -> 'generate_answer'
    - error 발생 -> retry_count < max_retries이면 'fix_sql', 이상이면 'generate_answer'
    """
    err = state.get("error")
    retries = state.get("retry_count", 0)
    max_retries = state.get("max_retires", state.get("max_retries", 3))

    if not err:
        return "generate_answer"

    if retries >= max_retries:
        return "generate_answer"

    return "fix_sql"

