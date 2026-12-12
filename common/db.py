"""PostgreSQL 접속·실행 헬퍼.

안전장치 (수강생 코드에서는 보이지 않음):
- 한 번에 SQL 한 문장만 실행한다 (prepared statement 사용 → "DELETE ...; COMMIT" 같은 다중 문장 차단).
- 실행 후 항상 ROLLBACK 한다 → 실습 중 데이터가 바뀌지 않는다.
- 쿼리는 10초가 지나면 취소되고, 결과는 기본 100행까지만 가져온다.

- `run_sql` : 관리자 계정으로 실행, 실행 후 항상 ROLLBACK (실습 보호)
- `run_sql_readonly` : **읽기 전용 계정**으로 실행 (SELECT 외에는 DB가 거부) → **LLM이 만든 SQL은 항상 이쪽으로 실행**합니다.
- 두 함수 모두 결과를 `(튜플 목록)` 으로 돌려줌
"""
import psycopg
from common.config import get_env

DEFAULT_MAX_ROWS = 100
TIMEOUT = "10s"

_last_columns = []

# DB 연결 함수 
def _connect(readonly):
    # 1. 사용자 계정 불러오기 
    if readonly:
        user = get_env("DB_READONLY_USER")
        password = get_env("DB_READONLY_PASSWORD")
    else:
        user = get_env("DB_USER")
        password = get_env("DB_PASSWORD")
    
    # 2. DB 연결: 커넥터 반환 
    try:
        return psycopg.connect(
            host=get_env("DB_HOST"), 
            port=get_env("DB_PORT"),
            dbname=get_env("DB_NAME"), 
            user=user, 
            password=password,
            connect_timeout=5,
        )
    except psycopg.OperationalError as error:
        message = str(error)
        if "password authentication failed" in message:                         # 비밀번호가 틀렸을 경우 
            hint = f"DB 계정({user}) 또는 비밀번호가 틀렸습니다. .env 를 확인하세요."
        elif "does not exist" in message:                                       # DB / 계정이 없을 경우 
            hint = "DB 이름 또는 계정이 없습니다. .env 의 DB_NAME·계정명을 확인하세요."
        else:                                                                   # 컨테이너가 down된 등, DB에 연결이 안 될 경우 
            hint = ("DB에 연결할 수 없습니다. Podman 컨테이너(khis-pg)가 실행 중인지, "
                    ".env 의 DB_HOST·DB_PORT 가 맞는지 확인하세요.")
        raise RuntimeError(hint) from None


# <<아래 _run함수는 모듈에서 실제로 동작되는 실체 함수>>
# sql 실행 & 조회 함수  -> 결과 데이터 반환 
def _run(sql, readonly, max_rows): # sql, 권한, 불러올 최대 데이터 수 전달
    global _last_columns
    conn = _connect(readonly) # DB 연결 

    try:
        cur = conn.cursor() # DB 연결에서 SQL을 실행하고 결과를 받아오는 객체 생성 
        cur.execute(f"SET statement_timeout = '{TIMEOUT}'") # 쿼리 제한시간 설정 (해당 연결(세션)에서 실행되는 쿼리 하나가 최대 얼마까지 걸릴 수 있는지 제한 시간 지정)
        cur.execute(sql, prepare=True) # 쿼리가 SELECT이면 결과가 커서에 담기고, 이후 fetchmany/fetchall로 꺼냄 

        # SELECT가 아닌 문장(INSERT/UPDATE/DELETE/DROP …)이 실행된 경우
        if cur.description is None: # cur.description: 결과 컬럼 정보 
            _last_columns = []
            print(f"※ 데이터 변경 문장이 실행되었습니다(영향 행 수 {cur.rowcount}). "
                  "실습 보호를 위해 저장하지 않고 취소(ROLLBACK)했습니다.")
            return []

        # SELECT가 실행된 경우 -> 결과 컬럼이름 저장 
        _last_columns = [column.name for column in cur.description]

        # 만약 요청된 행 수가 있을 경우 해당 행 만큼 가져오기 
        if max_rows:
            return cur.fetchmany(max_rows) # 결과 행 가져오기 
        
        # 요청된 행 수가 없을 경우 쿼리 결과의 모든 행 불러오기 
        return cur.fetchall()

    # 결과에 상관없이 아래를 무조건 실행
    finally:
        conn.rollback() # 롤백: 트랜잭션(여러 작업을 한 단위로 묶은 것)에 한 모든 변경을 취소하고, 트랜잭션 시작 전 상태로 되돌림
        conn.close() # 연결 종료

# <<아래 두 개의 run 함수는 실제로 app에서 호출하는 함수>>
# _run을 read_only=False로만 호출 
def run_sql(sql, max_rows=DEFAULT_MAX_ROWS):
    """앱 계정으로 SQL 한 문장을 실행하고 결과 행 목록(list of tuple)을 돌려준다."""
    return _run(sql, readonly=False, max_rows=max_rows)

# _run을 read_only로만 호출 
def run_sql_readonly(sql, max_rows=DEFAULT_MAX_ROWS):
    """읽기 전용 계정(readonly_user)으로 SQL 한 문장을 실행한다 (3일차 보안 실습)."""
    return _run(sql, readonly=True, max_rows=max_rows)

# 직전 실행 결과의 컬럼 이름 목록 반환 
def get_last_columns():
    """직전 실행 결과의 컬럼 이름 목록."""
    return list(_last_columns)

# 결과 행과 컬럼을 함께 보기 좋게 출력 
def print_rows(rows, limit=20):
    """결과를 컬럼 이름과 함께 보기 좋게 출력한다 (최대 limit 행)."""
    if _last_columns:
        print(" | ".join(_last_columns))
        print("-" * 40)
    for row in rows[:limit]:
        print(" | ".join(str(value) for value in row))
    if len(rows) > limit:
        print(f"... (총 {len(rows)}행 중 {limit}행만 표시)")
    print(f"({len(rows)}행)")

# AI 전달용: DB의 테이블이름과 특성 목로을 프롬프트에 넣기 좋은 형태(문자열)로 반환
def get_schema_text():
    """DB의 테이블·컬럼 목록을 프롬프트에 넣기 좋은 문자열로 돌려준다 (설명 없음)."""
    rows = run_sql_readonly(
        "SELECT table_name, column_name, data_type "
        "FROM information_schema.columns "
        "WHERE table_schema = 'public' "
        "ORDER BY table_name, ordinal_position",
        max_rows=None,
    )

    tables = {}
    for table_name, column_name, data_type in rows:
        tables.setdefault(table_name, []).append(f"{column_name} {data_type}")

    lines = []
    for table_name, columns in tables.items():
        lines.append(f"{table_name}({', '.join(columns)})")

    return "\n".join(lines)


if __name__ == "__main__":
    print("=== DB 연결 및 쿼리 실행 테스트 ===")
    
    # 1. 간단한 연결/쿼리 테스트 (현재 시간 및 버전 조회)
    try:
        test_sql = "SELECT * FROM encounters;"
        results = run_sql_readonly(test_sql)
        print("\n[1] 기본 쿼리 테스트:")
        print_rows(results)
    except Exception as e:
        print(f"\n[실패] 기본 쿼리 실행 중 오류: {e}")

    # 2. 스키마 정보 조회 테스트
    try:
        print("\n[2] 테이블 스키마 텍스트 조회:")
        schema_text = get_schema_text()
        if schema_text:
            print(schema_text)
        else:
            print("(조회된 public 테이블이 없습니다)")
    except Exception as e:
        print(f"\n[실패] 스키마 조회 중 오류: {e}")
