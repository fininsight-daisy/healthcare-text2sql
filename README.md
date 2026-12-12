# 보건의료 Text-to-SQL 자가 치유(Self-Healing) Agent 챗봇 서비스 (`final`)

FastAPI와 LangGraph를 기반으로 구축된 보건의료 데이터 분석 챗봇 서비스입니다.  
사용자의 자연어 질문을 바탕으로 SQL을 생성하고, 보안 검사 및 스키마 유효성 검증, 쿼리 자가 치유(Self-Healing), DB 읽기 전용 실행, 그리고 토큰 사용량/비용 추적 기능을 제공합니다.

---

## 1. 프로젝트 아키텍처 및 워크플로우

```mermaid
flowchart TD
    START([START: 자연어 질의]) --> generate_sql["1. generate_sql\n(SELECT 쿼리 생성)"]
    generate_sql --> check_sql_safety{"2. check_sql_safety\n(위험 키워드/인젝션 검사)"}
    
    check_sql_safety -- "🚨 위험 감지 (safe=False)" --> generate_answer["6. generate_answer\n(보안 차단 안내)"]
    check_sql_safety -- "✅ 안전 (safe=True)" --> validate_sql["3. validate_sql\n(사실성·연관성 검증)"]
    
    validate_sql --> route_val{"검증 결과"}
    route_val -- "✅ 통과 (valid=True)" --> execute_sql["4. execute_sql\n(읽기 전용 실행)"]
    route_val -- "❌ 반려 & 재시도 가능" --> fix_sql["5. fix_sql\n(자가 치유: 쿼리 수정)"]
    route_val -- "❌ 반려 & 재시도 초과" --> generate_answer
    
    execute_sql --> route_db{"DB 실행 결과"}
    route_db -- "✅ 성공 (error=None)" --> generate_answer
    route_db -- "❌ DB 에러 & 재시도 가능" --> fix_sql
    route_db -- "❌ DB 에러 & 재시도 초과" --> generate_answer
    
    fix_sql --> validate_sql
    generate_answer --> END([END: 최종 답변 및 비용 반환])
```

---

## 2. 폴더 구성 (`final/`)

```
final/
├── app.py                 # FastAPI 진입점: POST /chat, GET /health
├── schemas.py             # 요청·응답 Pydantic 모델 (ChatRequest, ChatResponse, CostInfo)
├── agent/                 # Section 1 에이전트 모듈
│   ├── __init__.py
│   ├── state.py           # AgentState 정의 (보안/검증/결과/재시도 관리)
│   ├── llm.py             # get_llm(), extract_text(), clean_sql()
│   ├── context.py         # load_schema_context(), load_prompts()
│   ├── nodes.py           # 6개 노드 (build_nodes(llm) 팩토리 제공)
│   ├── routers.py         # 3개 조건부 분기 라우터 (safety, validation, status)
│   └── graph.py           # build_graph(llm) -> 컴파일된 StateGraph 앱 반환
├── cost/                  # Section 2 비용 및 토큰 계산 모듈
│   ├── __init__.py
│   ├── pricing.py         # 단가(일반 입력, 캐시 입력, 출력) 및 환율 단일 관리
│   └── tracker.py         # AIMessage usage 집계, 비용 산출, 실행 시간 측정
├── common/                # 공통 DB 및 설정 유틸리티
│   ├── __init__.py
│   ├── config.py          # .env 로드 및 경로 관리
│   └── db.py              # PostgreSQL 읽기 전용 연결 (run_sql_readonly)
├── prompts/
│   ├── agent_prompts.yaml # 노드별 시스템/사용자 프롬프트 템플릿
│   └── db_schema.md       # LLM 참조용 DB 스키마 및 가이드라인
├── tests/
│   ├── __init__.py
│   ├── test_safety.py     # 위험 SQL 및 Injection 차단 단위 테스트 (LLM·DB 불필요)
│   ├── test_cost.py       # 가짜 AIMessage를 이용한 토큰/비용 계산 검증 단위 테스트
│   └── test_chat.py       # /chat 및 전체 파이프라인 스모크 테스트 (Mocking 지원)
├── static/                # 웹 대시보드 UI 리소스 (프론트엔드)
│   ├── index.html         # 대화형 웹 챗봇 화면 (파라미터 설정, 추천 질문, 인스펙터)
│   ├── style.css          # 의료 도메인 맞춤 모던 테마 스타일시트
│   └── app.js             # 비동기 통신, 누적 비용 계산, SQL 복사, 데이터 테이블 렌더링
├── .env.example           # 환경 변수 설정 템플릿
├── requirements.txt       # 실행에 필요한 의존성 패키지 목록
└── README.md              # 프로젝트 안내 문서
```

---

## 3. 핵심 구성 요소 상세

### 3.1 `agent/` (Section 1)
- **`state.py`**: 대화 메시지(`messages`), 질의(`user_question`), 생성 SQL(`generate_sql`), 보안 검사 결과(`is_safe`), 검증 결과(`validation`), DB 결과(`query_result`), 오류 내용(`error`), 재시도 횟수(`retry_count`)를 관리합니다.
- **`nodes.py`**:
  1. `generate_sql`: 질문과 스키마를 바탕으로 초기 SELECT 쿼리 생성
  2. `check_sql_safety`: DDL/DML 키워드(`DROP`, `DELETE`, `UPDATE` 등) 및 다중 세미콜론 검출 (LLM 호출 없는 빠른 방어선)
  3. `validate_sql`: 스키마 사실성, 질의 연관성, 충분성을 LLM을 통해 JSON 형태로 엄격 검증
  4. `execute_sql`: `run_sql_readonly`를 통해 10초 타임아웃 및 읽기 전용으로 안전하게 실행
  5. `fix_sql`: 검증 반려 사유나 DB 에러 메시지를 LLM에 피드백하여 쿼리를 수정(자가 치유)
  6. `generate_answer`: 보안 차단 안내, 재시도 초과 안내, 또는 조회 결과 기반 자연어 최종 답변 생성
- **`routers.py`**: `route_after_safety`, `route_after_validation`, `check_query_status`의 3가지 분기 로직 처리.

### 3.2 `cost/` (Section 2)
- **`pricing.py`**:
  - Gemini Flash 기준 단가:
    - 일반 입력: $0.075 / 1M 토큰
    - 프롬프트 캐시 읽기: $0.01875 / 1M 토큰 (약 75% 할인)
    - 출력: $0.30 / 1M 토큰
  - 기준 환율: 1,400원/USD
- **`tracker.py`**: LangGraph 실행 결과 상태의 `AIMessage`들로부터 `usage_metadata`를 순회 수집하여 실제 비용과 토큰 및 처리 소요 시간을 정확하게 계산.

---

## 4. 설치 및 실행 방법

### 4.1 환경 변수 설정
`final/.env.example` 파일을 복사하여 `.env` 파일을 생성하고 키를 설정합니다:
```bash
cp final/.env.example final/.env
```
`.env` 파일 내용:
```env
GEMINI_MODEL=gemini-3.8-flash
GEMINI_API_KEY=your_gemini_api_key

DB_HOST=localhost
DB_PORT=5432
DB_NAME=khis_sample
DB_USER=khis_admin
DB_PASSWORD=khis_admin_pw
DB_READONLY_USER=readonly_user
DB_READONLY_PASSWORD=readonly_pass
```

### 4.2 패키지 설치
```bash
pip install -r final/requirements.txt
```

### 4.3 서버 실행 및 웹 UI 접속
```bash
# final 폴더 상위 또는 프로젝트 루트에서 실행
uvicorn final.app:app --host 0.0.0.0 --port 8000 --reload
```
서버 실행 후 브라우저에서 아래 주소로 접속합니다:
- **웹 UI 챗봇 대시보드**: [http://localhost:8000/](http://localhost:8000/)  
  - 직관적인 대화형 챗봇 인터페이스
  - 실시간 보안 통과/차단 배지 및 검증 사유 표시
  - 생성된 SQL 원클릭 복사
  - DB 조회 결과 데이터 인터랙티브 테이블
  - 세션 누적 토큰 및 원화(KRW)/달러(USD) 비용 실시간 집계
  - Thinking Level(`기본`, `low`) 및 재시도 횟수(1~5회) 설정
- **REST API 문서 (Swagger)**: [http://localhost:8000/docs](http://localhost:8000/docs)

---

## 5. API 규격

### 5.1 `GET /health`
- **설명**: 서버 상태 확인
- **응답 예시**:
```json
{
  "status": "ok",
  "model": "gemini-3.8-flash"
}
```

### 5.2 `POST /chat`
- **요청 본문 (`ChatRequest`)**:
```json
{
  "question": "소아과 진료 건수는 몇건인가요?",
  "thinking_level": null,
  "max_retries": 3
}
```
- **응답 본문 (`ChatResponse`)**:
```json
{
  "question": "소아과 진료 건수는 몇건인가요?",
  "answer": "데이터베이스 조회 결과, 소아과(진료과목코드: PED)의 총 진료 건수는 1,234건입니다.",
  "sql": "SELECT COUNT(*) AS cnt FROM encounters WHERE dept_code = 'PED';",
  "is_safe": true,
  "safety_reason": "단일 SELECT 쿼리이며 위험 키워드가 없습니다.",
  "is_valid": true,
  "validation_reason": "정상적인 소아과 진료 건수 집계 쿼리입니다.",
  "retry_count": 0,
  "cost": {
    "llm_calls": 3,
    "input_tokens": 2840,
    "cached_tokens": 1200,
    "output_tokens": 150,
    "total_tokens": 4190,
    "cost_usd": 0.000180,
    "cost_krw": 0.252,
    "elapsed_seconds": 2.45
  },
  "query_result": [
    {
      "cnt": 1234
    }
  ]
}
```

---

## 6. 테스트 수행

모든 단위 테스트는 `pytest` 또는 `python` 명령어로 바로 실행할 수 있습니다:

```bash
# 1. 보안 검사 규칙 테스트 (위험 쿼리/SQL Injection 차단)
python -m pytest final/tests/test_safety.py

# 2. 토큰 및 비용 집계 계산 검증 테스트
python -m pytest final/tests/test_cost.py

# 3. 에이전트 파이프라인 및 엔드포인트 스모크 테스트
python -m pytest final/tests/test_chat.py
```

