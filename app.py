"""
FastAPI 진입점 애플리케이션
엔드포인트:
- GET  /health : 서비스 상태 점검
- POST /chat   : Text-to-SQL 자가 치유 에이전트 실행 및 토큰/비용 반환
"""
import os
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from langchain_core.messages import HumanMessage
import pandas as pd

# 상위 폴더 및 현재 폴더 경로 등록
CURRENT_DIR = Path(__file__).resolve().parent
if str(CURRENT_DIR.parent) not in sys.path:
    sys.path.insert(0, str(CURRENT_DIR.parent))
if str(CURRENT_DIR) not in sys.path:
    sys.path.insert(0, str(CURRENT_DIR))

from final.agent.context import load_schema_context
from final.agent.graph import build_graph
from final.agent.llm import get_llm
from final.cost.tracker import run_agent_with_cost
from final.schemas import ChatRequest, ChatResponse, CostInfo

app = FastAPI(
    title="보건의료 Text-to-SQL Agent Chatbot API",
    description="LangGraph 기반 자가 치유(Self-Healing) 및 토큰 비용 추적 데이터 분석 챗봇 서비스",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 정적 파일 서빙 (UI)
STATIC_DIR = CURRENT_DIR / "static"
if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.get("/")
def serve_ui():
    """웹 UI 대시보드 페이지 반환"""
    index_file = STATIC_DIR / "index.html"
    if index_file.exists():
        return FileResponse(index_file)
    return {"message": "UI index.html 파일을 찾을 수 없습니다."}

# 기본 에이전트 그래프 인스턴스 (lazy singleton)
_default_app = None


def get_agent_runner(thinking_level: Optional[str] = None):
    """지정된 thinking_level에 맞는 LangGraph 앱을 가져옵니다."""
    global _default_app
    if thinking_level:
        custom_llm = get_llm(thinking_level=thinking_level)
        return build_graph(custom_llm)

    if _default_app is None:
        _default_app = build_graph()
    return _default_app


@app.get("/health")
def health_check() -> Dict[str, str]:
    """서비스 상태 및 설정된 모델 확인"""
    return {
        "status": "ok",
        "model": os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
    }


@app.post("/chat", response_model=ChatResponse)
def chat_endpoint(request: ChatRequest) -> ChatResponse:
    """
    자연어 질의를 수신하여 SQL 생성, 보안 검사, 유효성 검증, DB 실행 및
    토큰/비용 추적 결과를 포함한 최종 답변을 생성합니다.
    """
    try:
        agent_runner = get_agent_runner(request.thinking_level)
        schema_text = load_schema_context()

        init_state = {
            "user_question": request.question,
            "db_schema": schema_text,
            "retry_count": 0,
            "max_retires": request.max_retries,
            "max_retries": request.max_retries,
            "messages": [HumanMessage(content=request.question)],
        }

        final_state, cost_info = run_agent_with_cost(agent_runner, init_state)

        # 쿼리 결과 변환 (DataFrame -> List[dict])
        raw_result = final_state.get("query_result")
        result_records: Optional[List[Dict[str, Any]]] = None
        if isinstance(raw_result, pd.DataFrame):
            result_records = raw_result.to_dict(orient="records")
        elif isinstance(raw_result, list):
            result_records = raw_result

        is_safe_dict = final_state.get("is_safe", {})
        val_dict = final_state.get("validation", {})

        return ChatResponse(
            question=request.question,
            answer=final_state.get("final_answer", "답변을 생성하지 못했습니다."),
            sql=final_state.get("generate_sql"),
            is_safe=is_safe_dict.get("safe", True),
            safety_reason=is_safe_dict.get("reason"),
            is_valid=val_dict.get("valid", True),
            validation_reason=val_dict.get("reason"),
            retry_count=final_state.get("retry_count", 0),
            cost=CostInfo(**cost_info),
            query_result=result_records,
        )

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"에이전트 처리 중 오류 발생: {str(e)}")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("final.app:app", host="0.0.0.0", port=8000, reload=True)

