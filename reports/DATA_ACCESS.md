# 실데이터 접근 기록

2026-12-28 확인. 실데이터 결합 분석은 **BLOCKED**이며 합성 fixture 성적을 실측으로 집계하지 않는다. 이미지·고객 키가 연결되는 원본 제공물은 작업 폴더에 없었다.

| 후보 | 공식 근거와 접근 시험 | 결론 |
|---|---|---|
| H&M | [공식 데이터](https://www.kaggle.com/competitions/h-and-m-personalized-fashion-recommendations/data)는 articles, transactions, article_id로 연결되는 images를 명시한다. [규칙](https://www.kaggle.com/competitions/h-and-m-personalized-fashion-recommendations/rules)은 비상업·학술 사용, 비참여자에게 원자료 재배포 제한을 둔다. 데이터 페이지에 로그인 및 규칙 수락이 필요하다고 표시된다. 비인증 직접 파일 HEAD는 HTTP 404였다(`source_access.json`). | 공식 접근/원본 파일 필요. 404만으로 인증이 원인이라고 단정하지 않는다. 미확인 미러의 이용권을 원본 승인 대신 사용하지 않았다. |
| Visuelle 2.0 | [제작 연구실 공식 페이지](https://humaticslab.github.io/forecasting/visuelle)는 상품 사진·가격 시계열과 익명 고객 구매 자료를 제공한다고 설명한다. [공식 코드](https://github.com/HumaticsLAB/visuelle2.0-code)도 같은 신청 양식을 안내한다. [신청 양식](https://forms.gle/8Sk431AsEgCot9Kv5)은 웹 도구로 열기 실패. | 공식 안내상 양식 제출 후 다운로드 링크 제공. 사용자의 소속/연락처를 대신 작성하거나 제출하지 않았다. 가격은 정규화된 단위라 통화를 추정하면 안 된다. |
| Octaprice | [배포자](https://github.com/octaprice/ecommerce-product-dataset)는 상품 메타데이터·이미지·가격 중심의 연구용 자료를 제공한다. | 고객별 실제 구매 원장 미포함. 다른 거래와 임의 결합하지 않았다. |
| UCI/Olist/리뷰 자료 | 구매 원장만 있거나 구매 금액·빈도 대신 리뷰만 있다. | 원장과 동일 상품 사진의 연결을 보장하지 못해 이번 실제 멀티모달 판정의 대체 데이터로 쓰지 않았다. |

재개: 사용 권한이 있는 H&M `articles.csv`, `transactions_train.csv`, `images/`를 `local/hm-original/`에 준비한다. `python -m src.prepare hm --source local/hm-original --output data/hm --customers 200 --seed 42`는 고객 해시 표본을 선정한 뒤 원본 전체를 다시 읽어 선택 고객의 전체 이력을 보존한다. `python -m src.run --data-dir data/hm --output reports/real --figures figures/real`로 실험한다. 실제 사진 누락, 4그룹 조건, 최소 행수 및 금액 대조를 다시 검토해야 한다. 기존 합성 증빙은 별도로 보존한다.

실데이터 이용권/자료 수급, 실제 분포의 4그룹 검증, 실제 사진 통계·실데이터 인사이트·실데이터 노트북은 아직 완료하지 못했다. 본 저장소의 소스·단위 테스트·합성 실행은 이 차단과 독립적으로 재현 가능하다.
