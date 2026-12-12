"""
LLM 인스턴스 생성 및 응답 처리 유틸리티
"""
import os
from typing import Any, Optional
from langchain_google_genai import ChatGoogleGenerativeAI
from final.common.config import PROJECT_DIR, ENV_FILE

# .env 로드 보장
from dotenv import load_dotenv
load_dotenv(ENV_FILE)
if not os.getenv("GEMINI_API_KEY"):
    load_dotenv(PROJECT_DIR.parent / ".env")


def get_llm(
    model: Optional[str] = None,
    api_key: Optional[str] = None,
    temperature: float = 0.0,
    thinking_level: Optional[str] = None,
) -> ChatGoogleGenerativeAI:
    """
    설정된 모델 및 파라미터로 ChatGoogleGenerativeAI 인스턴스를 반환합니다.
    """
    gemini_model = model or os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
    gemini_api_key = api_key or os.getenv("GEMINI_API_KEY")

    kwargs: dict[str, Any] = {
        "model": gemini_model,
        "google_api_key": gemini_api_key,
        "temperature": temperature,
    }

    if thinking_level:
        kwargs["thinking_level"] = thinking_level

    return ChatGoogleGenerativeAI(**kwargs)


def extract_text(content: Any) -> str:
    """
    LLM 응답 content가 리스트 형태이거나 단일 문자열일 때 순수 텍스트만 추출합니다.
    """
    if isinstance(content, list):
        texts = []
        for part in content:
            if isinstance(part, dict) and "text" in part:
                texts.append(part["text"])
            elif isinstance(part, str):
                texts.append(part)
            elif hasattr(part, "text"):
                texts.append(part.text)
            else:
                texts.append(str(part))
        return "".join(texts)
    return str(content)


def clean_sql(text: str) -> str:
    """
    LLM 응답에 포함된 ```sql 등의 코드펜스를 제거하고 순수 SQL만 반환합니다.
    """
    cleaned = text.strip()
    if cleaned.startswith("```"):
        lines = cleaned.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].startswith("```"):
            lines = lines[:-1]
        cleaned = "\n".join(lines).strip()
    return cleaned

