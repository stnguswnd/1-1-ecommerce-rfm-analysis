# 요구사항-증빙 대응

| 조건 | 검증 명령/함수 | 기대 | 현재 증빙·판정 |
|---|---|---|---|
| 실제 구매·상품·이미지 연결, 1000행/8열 | `python -m src.run --data-dir data/hm --output reports/real --figures figures/real` | 원자료 전체 고객 이력 유지 | BLOCKED: DATA_ACCESS.md, source_access.json |
| 원본 보존/ID문자열/many-to-one/금액 대조 | unittest / `load_data` | 변경·증폭 없음 | PASS 합성, reports/unittest.log |
| 그룹 중앙값 및 전역 fallback | unittest / `handle_missing_values` | 전체 결측 그룹 처리, 전역결측 오류 | PASS 합성 |
| 이미지 정규화·벡터통계·문자길이 | unittest / `add_features` | 0/1 평균·표준편차 정확, 키 매핑 | PASS 합성; 실제 사진 BLOCKED |
| IQR 양끝/원매출 보존 | unittest / `detect_outliers` | 경계값 정상, 원장 동일 | PASS 합성; synthetic/iqr_sensitivity.csv |
| RFM 주문수/기준일/동점/4그룹 | unittest / `calculate_rfm` | 당일0, 미래 제외, 동점 동일, 4그룹 | PASS 합성 200고객/4그룹; 실제분포 BLOCKED |
| 고객수·매출비중 대조 | CLI `src.run` | 200명·232113 가상단위 | synthetic/segments.csv, summary.json |
| EDA 6그림 | CLI `src.run` | 축/단위/제목·표시 | figures/*.png, visual_review.md (에이전트 검토) |
| 노트북 순차 새커널 실행 | `jupyter-nbconvert --execute ...` | 오류출력 0 | notebooks/analysis_report.ipynb 합성 실행 |
| 평균·중앙값·표준편차·사분위/상관2쌍 | `src.run` / notebook | 상품 단위로 산출 | synthetic/product_statistics.csv, correlations.csv |
| 인사이트3/반증/출처·한계 | README | 수치·행동·기대 분리 | PASS 합성 가설 설명; 실제 검증 BLOCKED |
| 평가17문항 | local/EVALUATION.md | 각 답변/꼬리/경로/명령/수치 | 17개 완료, 로컬 제외 |
| 독립 Git/최종HEAD clone | git 및 README 첫 명령들 | 독립 설치·테스트·CLI | ROOT .codex-run/1-1.md에 실제 실행 기록 |

전체 미션 판정은 실데이터 차단 때문에 BLOCKED이며 자동 검사 PASS와 구별한다. 선택 확장은 미수행이다.
