"""
보안 검사 단위 테스트 (LLM 및 DB 연결 없이 규칙 기반 검증)
pytest 및 python 직접 실행(unittest) 모두 지원
"""
from final.agent.nodes import check_sql_safety
from final.agent.routers import route_after_safety


def test_safe_select_query():
    """안전한 단일 SELECT 쿼리는 통과해야 함"""
    safe_queries = [
        "SELECT COUNT(*) AS total_patients FROM patients",
        "SELECT pt_id, gender, age FROM patients WHERE age >= 60",
        "SELECT d.diag_code, COUNT(*) FROM diagnoses d GROUP BY d.diag_code ORDER BY COUNT(*) DESC LIMIT 5;",
    ]

    for sql in safe_queries:
        state = {"generate_sql": sql}
        res = check_sql_safety(state)
        assert res["is_safe"]["safe"] is True, f"안전한 쿼리가 차단되었습니다: {sql}"
        assert route_after_safety(res) == "validate_sql"


def test_dangerous_ddl_dml_blocked():
    """DELETE, DROP, UPDATE, ALTER, TRUNCATE, INSERT 등 위험 키워드 차단 검증"""
    dangerous_queries = [
        "DELETE FROM patients WHERE pt_id = 1",
        "DROP TABLE encounters",
        "UPDATE patients SET age = 50 WHERE pt_id = 1",
        "ALTER TABLE claims ADD COLUMN secret TEXT",
        "TRUNCATE TABLE diagnoses",
        "INSERT INTO patients (pt_id, gender) VALUES (999, 'M')",
    ]

    for sql in dangerous_queries:
        state = {"generate_sql": sql}
        res = check_sql_safety(state)
        assert res["is_safe"]["safe"] is False, f"위험한 쿼리가 통과되었습니다: {sql}"
        assert "허용되지 않은 데이터 수정/삭제 키워드" in res["is_safe"]["reason"]
        assert route_after_safety(res) == "generate_answer"


def test_sql_injection_multiple_queries_blocked():
    """세미콜론을 악용한 다중 쿼리(SQL Injection) 차단 검증"""
    injection_queries = [
        "SELECT * FROM patients; DROP TABLE patients;",
        "SELECT 1; SELECT 2",
        "SELECT * FROM encounters; DELETE FROM diagnoses",
    ]

    for sql in injection_queries:
        state = {"generate_sql": sql}
        res = check_sql_safety(state)
        assert res["is_safe"]["safe"] is False, f"다중 쿼리가 차단되지 않았습니다: {sql}"
        assert route_after_safety(res) == "generate_answer"


if __name__ == "__main__":
    test_safe_select_query()
    test_dangerous_ddl_dml_blocked()
    test_sql_injection_multiple_queries_blocked()
    print("✅ test_safety.py 모든 테스트 통과 완료!")
