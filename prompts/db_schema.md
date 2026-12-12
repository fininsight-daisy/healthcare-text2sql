# khis_sample DB 스키마 (SQL 생성용 참고 문서)

AI 에이전트(Antigravity 등)가 SQL을 만들 때 이 문서의 테이블·컬럼·코드값만 사용한다.
문서에 없는 테이블이나 컬럼은 만들어 쓰지 않는다. 확신이 없으면 추측하지 말고 사용자에게 되묻는다.

## 1. 접속 정보

| 항목 | 값 |
|---|---|
| DBMS | PostgreSQL 16 (컨테이너 `khis-pg`) |
| Database | `khis_sample` |
| Host / Port | `localhost` / `5432` |
| User / Password | `readonly_user` / `readonly_pass` |
| 권한 | SELECT 전용(읽기 전용 트랜잭션), 쿼리 10초 제한 |

- INSERT, UPDATE, DELETE, DDL은 작성하지 않는다. 조회(SELECT)만 한다.
- 가상(합성) 보건의료 데이터이며 진료일은 2025-01-01 ~ 2025-12-31이다. 환자 이름 등 개인정보 컬럼은 없다.

## 2. 테이블 관계

```
patients (pt_id) ──< encounters >── institutions (inst_id)
                          │
        ┌─────────────────┼─────────────────┐
   diagnoses          prescriptions        claims
  (1진료:1~3진단)     (1진료:0~3처방)    (1진료:1청구)

code_master : 코드 → 한글 이름 사전 (어떤 FK도 걸려 있지 않음)
```

중심 테이블은 `encounters`(진료 1건 = 1행)이고, 진단·처방·청구는 모두 `enc_id`로 연결된다.

| 테이블 | 설명 | 행 수(약) | PK |
|---|---|---|---|
| encounters | 진료 | 8,000 | enc_id |
| patients | 환자 | 2,000 | pt_id |
| institutions | 의료기관 | 60 | inst_id |
| diagnoses | 진단 | 14,374 | dx_id |
| prescriptions | 처방 | 14,775 | rx_id |
| claims | 청구 | 8,000 | claim_id |
| code_master | 코드 사전 | 34 | (code_group, code) |

## 3. 컬럼 정의

### encounters (진료)
| 컬럼 | 타입 | 설명 |
|---|---|---|
| enc_id | INTEGER PK | 진료 ID |
| pt_id | INTEGER FK → patients | 환자 ID |
| inst_id | INTEGER FK → institutions | 의료기관 ID |
| enc_dt | DATE | 진료일 |
| dept_cd | VARCHAR(4) | 진료과 코드 (DEPT) |
| inout_cd | CHAR(1) | 입원/외래 구분 (INOUT): `I` 입원, `O` 외래 |
| los_days | INTEGER | 재원일수 (기본 0) |

### patients (환자)
| 컬럼 | 타입 | 설명 |
|---|---|---|
| pt_id | INTEGER PK | 환자 ID |
| sex_cd | CHAR(1) | 성별 코드 (SEX) |
| birth_dt | DATE | 생년월일 |
| region_cd | VARCHAR(2) | 거주 지역 코드 (REGION), **NULL 있음** |

### institutions (의료기관)
| 컬럼 | 타입 | 설명 |
|---|---|---|
| inst_id | INTEGER PK | 기관 ID |
| inst_name | VARCHAR(50) | 기관명 (예: 경기의원07) |
| type_cd | CHAR(1) | 기관 종별 코드 (INST_TYPE) |
| region_cd | VARCHAR(2) | 기관 소재 지역 코드 (REGION) |

### diagnoses (진단)
| 컬럼 | 타입 | 설명 |
|---|---|---|
| dx_id | INTEGER PK | 진단 ID |
| enc_id | INTEGER FK → encounters | 진료 ID |
| dx_cd | VARCHAR(5) | 진단 코드 (DX) |
| main_yn | CHAR(1) | 주진단 여부 (`Y`/`N`), 진료당 주진단은 1건 |

### prescriptions (처방)
| 컬럼 | 타입 | 설명 |
|---|---|---|
| rx_id | INTEGER PK | 처방 ID |
| enc_id | INTEGER FK → encounters | 진료 ID |
| drug_cd | VARCHAR(10) | 약품 코드 (예: D001) |
| days | INTEGER | 투약일수 |
| amt | INTEGER | 약제비(원) = 일수 × 1일 약값 |

### claims (청구)
| 컬럼 | 타입 | 설명 |
|---|---|---|
| claim_id | INTEGER PK | 청구 ID |
| enc_id | INTEGER FK → encounters | 진료 ID (진료당 1건) |
| amt | INTEGER | 청구액(원) |
| st_cd | CHAR(1) | 청구 상태 (CLAIM_ST): `A` 접수, `P` 지급, `R` 반려 |

### code_master (코드 사전)
| 컬럼 | 타입 | 설명 |
|---|---|---|
| code_group | VARCHAR(10) | 코드 그룹 |
| code | VARCHAR(10) | 코드 값 |
| code_name | VARCHAR(50) | 한글 이름 |

## 4. 코드값 (code_master)

같은 코드 `1`이 그룹마다 뜻이 다르다. 한글 이름으로 바꿀 때는 반드시 `code_group` 조건을 함께 건다.

| 사용 컬럼 | code_group | 코드 → 이름 |
|---|---|---|
| patients.sex_cd | SEX | 1 남, 2 여 |
| encounters.inout_cd | INOUT | I 입원, O 외래 |
| claims.st_cd | CLAIM_ST | A 접수, P 지급, R 반려 |
| patients.region_cd, institutions.region_cd | REGION | 11 서울, 26 부산, 27 대구, 28 인천, 41 경기 |
| institutions.type_cd | INST_TYPE | 1 상급종합, 2 종합병원, 3 병원, 4 의원 |
| encounters.dept_cd | DEPT | IM 내과, GS 외과, PD 소아청소년과, OB 산부인과, OS 정형외과, NR 신경과 |
| diagnoses.dx_cd | DX | I10 본태성 고혈압, E11 2형 당뇨병, J00 급성 비인두염, J18 폐렴, K29 위염, M54 요통, N39 요로감염, G43 편두통, F32 우울 에피소드, S82 하퇴 골절, O80 자연분만, A09 감염성 위장염 |

코드 이름 JOIN 예시:

```sql
SELECT p.region_cd, cm.code_name AS region_name, COUNT(*) AS cnt
FROM patients p
LEFT JOIN code_master cm
       ON cm.code_group = 'REGION' AND cm.code = p.region_cd
GROUP BY p.region_cd, cm.code_name
ORDER BY p.region_cd;
```

## 5. SQL 작성 규칙 (필수)

1. **PostgreSQL 문법**을 쓴다. 월 추출은 `EXTRACT(MONTH FROM enc_dt)::int`, 정렬·그룹은 별칭 사용 가능.
2. 코드 생성 후 한글 주석으로 코드 설명도 추가로 작성