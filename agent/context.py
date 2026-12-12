"""
스키마 컨텍스트 및 프롬프트 로더 모듈
"""
from pathlib import Path
from typing import Any, Dict
import yaml

from final.common.config import PROJECT_DIR
from final.common.db import get_schema_text


def load_schema_context() -> str:
    """
    LLM에게 전달할 DB 스키마 설명서를 로드합니다.
    1. final/prompts/db_schema.md
    2. 루트 db_schema.md
    3. fallback: DB 테이블 목록 + db/metadata.md
    """
    candidate_paths = [
        PROJECT_DIR / "prompts" / "db_schema.md",
        PROJECT_DIR / "db_schema.md",
        PROJECT_DIR.parent / "db_schema.md",
        Path("prompts/db_schema.md"),
        Path("db_schema.md"),
    ]

    for p in candidate_paths:
        if p.exists():
            return p.read_text(encoding="utf-8")

    # fallback
    try:
        from final.common.config import load_text
        return get_schema_text() + "\n\n" + load_text("db/metadata.md")
    except Exception:
        return get_schema_text()


def load_prompts() -> Dict[str, Any]:
    """
    agent_prompts.yaml 파일을 로드하여 딕셔너리로 반환합니다.
    """
    candidate_paths = [
        PROJECT_DIR / "prompts" / "agent_prompts.yaml",
        PROJECT_DIR / "agent_prompts.yaml",
        PROJECT_DIR.parent / "01_3_prompt.yaml",
        Path("prompts/agent_prompts.yaml"),
        Path("01_3_prompt.yaml"),
    ]

    for p in candidate_paths:
        if p.exists():
            with open(p, "r", encoding="utf-8") as f:
                return yaml.safe_load(f)

    raise FileNotFoundError(f"프롬프트 파일을 찾을 수 없습니다: {candidate_paths}")

