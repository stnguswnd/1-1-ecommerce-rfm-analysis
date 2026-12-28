# 원문 요구사항과 실행 증빙

| 원문 항목 | 구현 | 실행 증빙 |
|---|---|---|
| 출처, 1,000행·8열 이상, 세 유형 이상 | [원본 5개 검증](../src/adventureworks.py), DataAnalyzer.load_data | [Microsoft 공개 샘플](aw/source.json) 32,152행·16열, 수치·범주·문자열·날짜·사진 |
| OOP, 기초 탐색과 단계별 Markdown | [DataAnalyzer](../src/pipeline.py)의 네 필수 메서드, add_features | [분석 노트북](../notebooks/analysis_report.ipynb) 5개 코드 셀 및 해석 |
| 벡터화, 결측과 IQR | image_statistics, handle_missing_values, detect_outliers | [요약](aw/summary.json) 사진 123개 키의 평균·표준편차, 누락 35건 별도 대치, [민감도](aw/iqr_sensitivity.csv) |
| 기초 통계, 상관 2쌍 이상 | [분석 실행](../src/run.py), 노트북 | [사분위](aw/product_statistics.csv), [정가·밝기·이름 길이](aw/correlations.csv) |
| 6종 시각화, 제목·축 | src.run.run | [그림 검토](visual_review.md), [결과물](../figures/aw) |
| 주문 기준 RFM 4개 그룹 이상 | calculate_rfm, rank_score, assign_segments | [5개 그룹](aw/segments.csv), 11,418명, 합계 14,326,476.0186 USD |
| 한국어 README, 인사이트 3개와 검증 | [README](../README.md) | VIP·장기 미구매·최근 단발 구매 대상 정책과 검증안 |
| Python 3.8 이상, 분석 패키지 4개 제한 | [requirements](../requirements.txt), [개발 도구](../requirements-dev.txt) | 3.13.5, [검사 32개](unittest.log), 직접 금지 패키지 호출 없음 |

공개 예제 분석을 완료했다. H&M의 실사업자 자료는 [별도 접근 조사](DATA_ACCESS.md)에 기록한다. 실제 캠페인·선택 확장·원격 제출은 미실행이다.
