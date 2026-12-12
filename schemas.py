"""
FastAPI 요청 및 응답 Pydantic 스키마 정의
"""
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    """챗봇 질의 요청 모델"""
    question: str = Field(..., description="사용자 자연어 질문", examples=["소아과 진료 건수는 몇건인가요?"])
    thinking_level: Optional[str] = Field(None, description="생각 수준 (예: 'low' 또는 None)")
    max_retries: int = Field(3, description="SQL 오류 발생 시 최대 재시도 횟수")


class CostInfo(BaseModel):
    """토큰 사용량 및 비용 정보 모델"""
    llm_calls: int = Field(..., description="LLM 호출 횟수")
    input_tokens: int = Field(..., description="일반 입력(Prompt) 토큰 수")
    cached_tokens: int = Field(0, description="캐시 읽기 토큰 수")
    output_tokens: int = Field(..., description="출력(Completion) 토큰 수")
    total_tokens: int = Field(..., description="총 토큰 수")
    cost_usd: float = Field(..., description="총 비용 (USD)")
    cost_krw: float = Field(..., description="총 비용 (KRW)")
    elapsed_seconds: float = Field(..., description="실행 소요 시간 (초)")


class ChatResponse(BaseModel):
    """챗봇 질의 최종 응답 모델"""
    question: str = Field(..., description="사용자 질문")
    answer: str = Field(..., description="에이전트 최종 응답 텍스트")
    sql: Optional[str] = Field(None, description="생성된 SELECT SQL 쿼리")
    is_safe: bool = Field(True, description="보안 검사 통과 여부")
    safety_reason: Optional[str] = Field(None, description="보안 검사 결과 설명")
    is_valid: bool = Field(True, description="쿼리 유효성 검증 통과 여부")
    validation_reason: Optional[str] = Field(None, description="유효성 검증 결과 설명")
    retry_count: int = Field(0, description="자가 치유 재시도 횟수")
    cost: CostInfo = Field(..., description="실행 비용 및 토큰 분석 정보")
    query_result: Optional[List[Dict[str, Any]]] = Field(None, description="DB 조회 데이터 (dict 레코드 리스트)")

