"""
토큰 집계 및 비용, 소요 시간 계산 모듈
"""
import time
from typing import Any, Dict, List, Tuple
from langchain_core.messages import AIMessage

from final.cost.pricing import (
    PRICE_INPUT_USD,
    PRICE_CACHED_USD,
    PRICE_OUTPUT_USD,
    USD_TO_KRW,
)


def track_cost(messages: List[Any], elapsed_time: float = 0.0) -> Dict[str, Any]:
    """
    대화 메시지 목록에서 AIMessage의 토큰 사용량을 집계하고 비용을 계산합니다.
    """
    total_input_tokens = 0
    total_cached_tokens = 0
    total_output_tokens = 0
    llm_calls = 0

    for msg in messages:
        if isinstance(msg, AIMessage):
            llm_calls += 1
            meta = getattr(msg, "usage_metadata", None)
            if not meta and hasattr(msg, "response_metadata") and isinstance(msg.response_metadata, dict):
                meta = msg.response_metadata.get("usage_metadata")

            if meta:
                in_tok = meta.get("input_tokens", 0) or meta.get("prompt_token_count", 0)
                out_tok = meta.get("output_tokens", 0) or meta.get("candidates_token_count", 0)

                cache_details = meta.get("input_token_details") or {}
                if isinstance(cache_details, dict):
                    c_tok = (
                        cache_details.get("cache_read", 0)
                        or meta.get("cached_content_token_count", 0)
                        or meta.get("cache_read_input_tokens", 0)
                    )
                else:
                    c_tok = meta.get("cached_content_token_count", 0)

                raw_in_tok = max(0, in_tok - c_tok)
                total_input_tokens += raw_in_tok
                total_cached_tokens += c_tok
                total_output_tokens += out_tok

    cost_usd = (
        (total_input_tokens * PRICE_INPUT_USD)
        + (total_cached_tokens * PRICE_CACHED_USD)
        + (total_output_tokens * PRICE_OUTPUT_USD)
    )
    cost_krw = cost_usd * USD_TO_KRW
    total_tokens = total_input_tokens + total_cached_tokens + total_output_tokens

    return {
        "llm_calls": llm_calls,
        "input_tokens": total_input_tokens,
        "cached_tokens": total_cached_tokens,
        "output_tokens": total_output_tokens,
        "total_tokens": total_tokens,
        "cost_usd": cost_usd,
        "cost_krw": cost_krw,
        "elapsed_seconds": round(elapsed_time, 3),
    }


def run_agent_with_cost(app: Any, initial_state: dict) -> Tuple[dict, Dict[str, Any]]:
    """
    에이전트를 실행하고 최종 상태와 실행 비용 정보를 함께 반환합니다.
    """
    start_time = time.perf_counter()
    final_state = app.invoke(initial_state)
    elapsed_time = time.perf_counter() - start_time

    messages = final_state.get("messages", [])
    cost_summary = track_cost(messages, elapsed_time=elapsed_time)

    return final_state, cost_summary

