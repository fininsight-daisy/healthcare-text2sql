"""강의용 공통 헬퍼. 수강생은 아래 함수를 import해서 한 줄로 호출만 한다.

    from common import ask_llm, run_sql, load_text
"""
import sys

# Windows 콘솔에서 한글이 깨지지 않도록 출력 인코딩을 UTF-8로 맞춘다
for stream in (sys.stdout, sys.stderr):
    if hasattr(stream, "reconfigure"):
        stream.reconfigure(encoding="utf-8")

from common.config import PROJECT_DIR, load_text  # noqa: E402
# from common.llm import ask_llm, clean_sql, get_last_usage  # noqa: E402
from common.db import (  # noqa: E402
    get_schema_text, print_rows, run_sql, run_sql_readonly,
)
# from common.usage import calc_cost  # noqa: E402

# __all__ = [
#     "PROJECT_DIR", "load_text",
#     "ask_llm", "clean_sql", "get_last_usage",
#     "run_sql", "run_sql_readonly", "print_rows", "get_schema_text",
#     "calc_cost",
# ]

__all__ = [
    "PROJECT_DIR", "load_text",
    "run_sql", "run_sql_readonly", "print_rows", "get_schema_text",
    "calc_cost",
]
