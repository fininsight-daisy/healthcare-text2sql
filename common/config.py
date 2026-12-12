"""
- 경로·환경변수(.env) 처리. 
- 어느 폴더에서 실행해도 lecture_test/.env 를 읽도록 함
"""
import os
from pathlib import Path

from dotenv import load_dotenv

PROJECT_DIR = Path(__file__).resolve().parent.parent
ENV_FILE = PROJECT_DIR / ".env"

load_dotenv(ENV_FILE)

# 환경변수 로드 
def get_env(name):
    """환경변수를 읽는다. 없으면 무엇을 고쳐야 하는지 한국어로 알려준다."""
    value = os.getenv(name)
    if not value:
        raise RuntimeError(
            f"환경변수 {name} 이(가) 없습니다. "
            f"{ENV_FILE} 파일에 {name}=값 줄이 있는지 확인하세요 "
            f"(.env.example 참고)."
        ) from None
    return value

# 파일 로드 
def load_text(file_name):
    """프로젝트 폴더 기준 경로의 텍스트 파일을 읽는다. 예: load_text("db/metadata.md")"""
    path = Path(file_name)
    if not path.is_absolute():
        path = PROJECT_DIR / path
    if not path.exists():
        raise RuntimeError(f"파일을 찾을 수 없습니다: {path}") from None
    return path.read_text(encoding="utf-8")
