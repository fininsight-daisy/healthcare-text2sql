"""
Section 1 LangGraph 에이전트 노드 구현 (6개 노드)
build_nodes(llm) 팩토리 함수를 통해 주입받은 LLM 기반으로 노드 생성
"""
import json
import re
from typing import Any, Callable, Dict, Optional
import pandas as pd
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage

from final.agent.context import load_prompts, load_schema_context
from final.agent.llm import clean_sql, extract_text, get_llm
from final.agent.state import AgentState
from final.common.db import get_last_columns, run_sql_readonly


def check_sql_safety(state: AgentState) -> dict:
    """
    [노드 2] 쿼리 보안 검사 (핵심 방어선)
    - LLM/DB 호출 없이 순수 규칙 기반 검사
    - 소문자로 변환 후 위험 DDL/DML 키워드 검사 (delete, update, drop, alter, truncate, insert)
    - 세미콜론(;) 기준으로 여러 개의 쿼리가 주입되었는지 여부 검사 (SQL Injection)
    """
    sql = state.get("generate_sql", "").strip()
    sql_lower = sql.lower()

    dangerous_keywords = ["delete", "update", "drop", "alter", "truncate", "insert"]
    found_keywords = [kw for kw in dangerous_keywords if re.search(rf"\b{kw}\b", sql_lower)]

    cleaned_sql = sql.rstrip(";").strip()
    has_multiple_queries = ";" in cleaned_sql

    if found_keywords or has_multiple_queries:
        reasons = []
        if found_keywords:
            kw_str = ", ".join(found_keywords)
            reasons.append(f"허용되지 않은 데이터 수정/삭제 키워드({kw_str})가 포함되어 있습니다.")
        if has_multiple_queries:
            reasons.append("단일 쿼리만 허용되나 세미콜론으로 구분된 여러 개의 쿼리가 전달되었습니다(SQL Injection 의심).")

        reason_msg = " [보안 차단] " + " ".join(reasons)
        return {
            "is_safe": {
                "safe": False,
                "reason": reason_msg,
            }
        }

    return {
        "is_safe": {
            "safe": True,
            "reason": "단일 SELECT 쿼리이며 위험 키워드가 없습니다.",
        }
    }


def execute_sql(state: AgentState) -> dict:
    """
    [노드 4] 쿼리 실행
    - 읽기 전용 함수 run_sql_readonly로 안전하게 실행
    - 에러 발생 시 state['error']에 기록하여 자가 치유(fix_sql) 유도
    """
    sql = state.get("generate_sql", "").strip()

    try:
        rows = run_sql_readonly(sql, max_rows=100)
        cols = get_last_columns()
        df = pd.DataFrame(rows, columns=cols if cols else None)
        return {
            "query_result": df,
            "error": None,
        }
    except Exception as e:
        err_msg = str(e)
        return {
            "query_result": pd.DataFrame(),
            "error": err_msg,
        }


def build_nodes(llm: Optional[Any] = None) -> Dict[str, Callable[[AgentState], dict]]:
    """
    주입된 LLM 인스턴스를 사용하는 6개의 에이전트 노드 딕셔너리를 빌드하여 반환합니다.
    """
    if llm is None:
        llm = get_llm()

    prompts = load_prompts()

    def generate_sql(state: AgentState) -> dict:
        """[노드 1] 쿼리 생성"""
        user_q = state.get("user_question", "")
        schema = state.get("db_schema") or load_schema_context()

        prompt_cfg = prompts["generate_sql"]
        sys_prompt = prompt_cfg["system"].replace("{{ schema }}", schema)
        usr_prompt = prompt_cfg["user"].replace("{{ user_question }}", user_q)

        sys_msg = SystemMessage(content=sys_prompt)
        usr_msg = HumanMessage(content=usr_prompt)
        resp = llm.invoke([sys_msg, usr_msg])

        raw_sql = extract_text(resp.content).strip()
        sql = clean_sql(raw_sql)

        return {
            "generate_sql": sql,
            "db_schema": schema,
            "messages": list(state.get("messages", [])) + [sys_msg, usr_msg, resp],
        }

    def validate_sql(state: AgentState) -> dict:
        """[노드 3] 쿼리 검증"""
        schema = state.get("db_schema") or load_schema_context()
        user_q = state.get("user_question", "")
        sql = state.get("generate_sql", "")

        prompt_cfg = prompts["validate_sql"]
        sys_prompt = prompt_cfg["system"].replace("{{ schema }}", schema)
        usr_prompt = prompt_cfg["user"].replace("{{ user_question }}", user_q).replace("{{ sql }}", sql)

        sys_msg = SystemMessage(content=sys_prompt)
        usr_msg = HumanMessage(content=usr_prompt)
        resp = llm.invoke([sys_msg, usr_msg])

        content = extract_text(resp.content).strip()
        cleaned = re.sub(r"^```(?:json)?\s*", "", content, flags=re.IGNORECASE)
        cleaned = re.sub(r"\s*```$", "", cleaned).strip()

        try:
            val_result = json.loads(cleaned)
        except Exception as e:
            val_result = {"valid": False, "reason": f"검증 응답 JSON 파싱 실패: {cleaned[:100]}"}

        return {
            "validation": val_result,
            "messages": list(state.get("messages", [])) + [sys_msg, usr_msg, resp],
        }

    def fix_sql(state: AgentState) -> dict:
        """[노드 5] 쿼리 수정 (Self-Healing)"""
        schema = state.get("db_schema") or load_schema_context()
        user_q = state.get("user_question", "")
        prev_sql = state.get("generate_sql", "")
        err_msg = state.get("error") or state.get("validation", {}).get("reason", "알 수 없는 오류")
        current_retry = state.get("retry_count", 0)

        prompt_cfg = prompts["fix_sql"]
        sys_prompt = prompt_cfg["system"].replace("{{ schema }}", schema)
        usr_prompt = (
            prompt_cfg["user"]
            .replace("{{ user_question }}", user_q)
            .replace("{{ prev_sql }}", prev_sql)
            .replace("{{ error }}", str(err_msg))
        )

        sys_msg = SystemMessage(content=sys_prompt)
        usr_msg = HumanMessage(content=usr_prompt)
        resp = llm.invoke([sys_msg, usr_msg])

        raw_sql = extract_text(resp.content).strip()
        fixed_sql = clean_sql(raw_sql)

        return {
            "generate_sql": fixed_sql,
            "retry_count": current_retry + 1,
            "error": None,
            "messages": list(state.get("messages", [])) + [sys_msg, usr_msg, resp],
        }

    def generate_answer(state: AgentState) -> dict:
        """[노드 6] 최종 응답 생성"""
        is_safe = state.get("is_safe", {})

        # 1. 보안 차단 케이스 처리
        if not is_safe.get("safe", True):
            safety_reason = is_safe.get("reason", "보안 정책 위반으로 실행이 차단되었습니다.")
            final_answer = (
                f"⚠️ **요청 처리 불가 (보안 정책 차단)**\n\n"
                f"입력하신 요청에 따라 생성된 SQL에서 다음과 같은 위험 요소가 감지되어 실행이 즉시 차단되었습니다:\n"
                f"- **차단 사유**: {safety_reason}\n\n"
                f"본 에이전트는 데이터 조회(SELECT) 작업만 지원하며, 데이터 변경이나 삭제는 엄격히 금지되어 있습니다."
            )
            return {
                "final_answer": final_answer,
                "messages": list(state.get("messages", [])) + [AIMessage(content=final_answer)],
            }

        query_result = state.get("query_result")
        error = state.get("error")
        validation = state.get("validation", {})
        retries = state.get("retry_count", 0)
        max_retries = state.get("max_retires", state.get("max_retries", 3))

        # 2. 재시도 초과 또는 오류 미해결 케이스 처리
        if error or not validation.get("valid", False) or query_result is None:
            failure_reason = error if error else validation.get("reason", "알 수 없는 오류")
            final_answer = (
                f"죄송합니다. 요청하신 질문에 대해 올바른 SQL을 생성하거나 실행하지 못했습니다.\n\n"
                f"- **사유**: {failure_reason}\n"
                f"- **시도 횟수**: 최대 재시도 한도({max_retries}회)에 도달하여 수정을 중단했습니다.\n"
                f"질문을 좀 더 구체적인 조회 조건으로 다시 작성해 주시기 바랍니다."
            )
            return {
                "final_answer": final_answer,
                "messages": list(state.get("messages", [])) + [AIMessage(content=final_answer)],
            }

        # 3. 정상 조회 성공 케이스: LLM으로 자연어 답변 생성
        prompt_cfg = prompts["generate_answer"]
        sys_prompt = prompt_cfg["system"]
        result_str = (
            query_result.to_string(index=False)
            if hasattr(query_result, "to_string")
            else str(query_result)
        )

        usr_prompt = (
            prompt_cfg["user"]
            .replace("{{ user_question }}", state.get("user_question", ""))
            .replace("{{ validation_reason }}", validation.get("reason", "정상 통과"))
            .replace("{{ error }}", "없음")
            .replace("{{ retry_count }}", str(retries))
            .replace("{{ max_retries }}", str(max_retries))
            .replace("{{ query_result }}", result_str)
        )

        sys_msg = SystemMessage(content=sys_prompt)
        usr_msg = HumanMessage(content=usr_prompt)
        resp = llm.invoke([sys_msg, usr_msg])

        return {
            "final_answer": extract_text(resp.content),
            "messages": list(state.get("messages", [])) + [sys_msg, usr_msg, resp],
        }

    return {
        "generate_sql": generate_sql,
        "check_sql_safety": check_sql_safety,
        "validate_sql": validate_sql,
        "execute_sql": execute_sql,
        "fix_sql": fix_sql,
        "generate_answer": generate_answer,
    }

