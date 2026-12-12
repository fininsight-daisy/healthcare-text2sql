"""
AgentState 정의 (AgentStateV3 정리본)
보안 검사 및 자가 치유(Self-Healing)를 지원하는 워크플로우 상태 관리
"""
from typing import Any, List, Optional, TypedDict


class AgentState(TypedDict, total=False):
    """
    Agent State:
    - messages: 누적 대화 메시지 히스토리 (List[AnyMessage])
    - db_schema: 데이터베이스 스키마 및 메타데이터 설명 (str)
    - user_question: 사용자 자연어 질의 (str)
    - generate_sql: LLM이 생성하거나 수정한 SELECT SQL 쿼리 (str)
    - is_safe: 쿼리 보안 검사 결과 (dict: {"safe": bool, "reason": str})
    - validation: LLM의 쿼리 검증 결과 (dict: {"valid": bool, "reason": str})
    - query_result: DB 실행 결과 DataFrame (pd.DataFrame 또는 Any)
    - error: SQL 실행 시 발생한 에러 메시지 (Optional[str])
    - retry_count: 현재 재시도 횟수 (int)
    - max_retires: 최대 허용 재시도 횟수 (int, 기본 3회)
    - max_retries: max_retires의 별칭 (호환성 지원)
    - final_answer: 최종 사용자에게 전달할 응답 메시지 (str)
    """
    messages: List[Any]
    db_schema: str
    user_question: str
    generate_sql: str
    is_safe: dict
    validation: dict
    query_result: Any
    error: Optional[str]
    retry_count: int
    max_retires: int
    max_retries: int
    final_answer: str

