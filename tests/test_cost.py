"""
토큰 집계 및 비용 계산 단위 테스트 (가짜 AIMessage를 이용한 검증)
pytest 및 python 직접 실행 모두 지원
"""
from langchain_core.messages import AIMessage, HumanMessage

from final.cost.pricing import (
    PRICE_CACHED_USD,
    PRICE_INPUT_USD,
    PRICE_OUTPUT_USD,
    USD_TO_KRW,
)
from final.cost.tracker import track_cost


def test_track_cost_basic():
    """기본 입력/출력 토큰 집계 및 비용 검증"""
    msg1 = AIMessage(
        content="SELECT 1",
        usage_metadata={
            "input_tokens": 1000,
            "output_tokens": 200,
            "total_tokens": 1200,
        },
    )
    msg2 = AIMessage(
        content="답변입니다.",
        usage_metadata={
            "input_tokens": 2000,
            "output_tokens": 300,
            "total_tokens": 2300,
        },
    )
    human_msg = HumanMessage(content="질문입니다.")

    messages = [human_msg, msg1, human_msg, msg2]
    res = track_cost(messages, elapsed_time=1.23)

    assert res["llm_calls"] == 2
    assert res["input_tokens"] == 3000
    assert res["cached_tokens"] == 0
    assert res["output_tokens"] == 500
    assert res["total_tokens"] == 3500

    expected_usd = (3000 * PRICE_INPUT_USD) + (500 * PRICE_OUTPUT_USD)
    expected_krw = expected_usd * USD_TO_KRW

    assert abs(res["cost_usd"] - expected_usd) < 1e-9
    assert abs(res["cost_krw"] - expected_krw) < 1e-6
    assert res["elapsed_seconds"] == 1.23


def test_track_cost_with_caching():
    """캐시 읽기(cache_read) 토큰 분리 및 할인 단가 적용 검증"""
    msg = AIMessage(
        content="캐시 테스트",
        usage_metadata={
            "input_tokens": 5000,
            "output_tokens": 100,
            "total_tokens": 5100,
            "input_token_details": {
                "cache_read": 4000,
            },
        },
    )

    res = track_cost([msg], elapsed_time=0.5)

    assert res["llm_calls"] == 1
    assert res["input_tokens"] == 1000   # 5000 - 4000
    assert res["cached_tokens"] == 4000
    assert res["output_tokens"] == 100

    expected_usd = (
        (1000 * PRICE_INPUT_USD)
        + (4000 * PRICE_CACHED_USD)
        + (100 * PRICE_OUTPUT_USD)
    )
    expected_krw = expected_usd * USD_TO_KRW

    assert abs(res["cost_usd"] - expected_usd) < 1e-9
    assert abs(res["cost_krw"] - expected_krw) < 1e-6


if __name__ == "__main__":
    test_track_cost_basic()
    test_track_cost_with_caching()
    print("✅ test_cost.py 모든 테스트 통과 완료!")
