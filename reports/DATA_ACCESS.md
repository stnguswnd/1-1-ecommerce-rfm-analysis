# Microsoft 공개 상품·거래 샘플과 기업 원장 접근 조사

[Microsoft AdventureWorksDW](https://github.com/microsoft/sql-server-samples/tree/7f0630c531f83af7b78e371e55401c71b2c0de9c/samples/databases/adventure-works/data-warehouse-install-script)에서 5개 CSV를 확보했다. 원문이 허용한 공개 예제 데이터로 [분석](aw/analysis.md)을 마쳤다. [원본 해시와 버전](aw/source.json)을 검증했고, 아래 기록은 별도 실사업자 원장에 대한 이전 접근 조사다.

## 기업 원장 조사 이력

2026-12-28 확인. 실데이터 결합 분석은 **BLOCKED**이며 합성 fixture 성적을 실측으로 집계하지 않는다. 이미지·고객 키가 연결되는 원본 제공물은 작업 폴더에 없었다.

| 후보 | 공식 근거와 접근 시험 | 결론 |
|---|---|---|
| H&M | [공식 데이터](https://www.kaggle.com/competitions/h-and-m-personalized-fashion-recommendations/data)는 articles, transactions, article_id로 연결되는 images를 명시한다. [규칙](https://www.kaggle.com/competitions/h-and-m-personalized-fashion-recommendations/rules)은 비상업·학술 사용, 비참여자에게 원자료 재배포 제한을 둔다. 데이터 페이지에 로그인 및 규칙 수락이 필요하다고 표시된다. 비인증 직접 파일 HEAD는 HTTP 404였다(`source_access.json`). | 공식 접근/원본 파일 필요. 404만으로 인증이 원인이라고 단정하지 않는다. 미확인 미러의 이용권을 원본 승인 대신 사용하지 않았다. |
| Visuelle 2.0 | [제작 연구실 공식 페이지](https://humaticslab.github.io/forecasting/visuelle)는 상품 사진·가격 시계열과 익명 고객 구매 자료를 제공한다고 설명한다. [공식 코드](https://github.com/HumaticsLAB/visuelle2.0-code)도 같은 신청 양식을 안내한다. [신청 양식](https://forms.gle/8Sk431AsEgCot9Kv5)은 웹 도구로 열기 실패. | 공식 안내상 양식 제출 후 다운로드 링크 제공. 사용자의 소속/연락처를 대신 작성하거나 제출하지 않았다. 가격은 정규화된 단위라 통화를 추정하면 안 된다. |
| Octaprice | [배포자](https://github.com/octaprice/ecommerce-product-dataset)는 상품 메타데이터·이미지·가격 중심의 연구용 자료를 제공한다. | 고객별 실제 구매 원장 미포함. 다른 거래와 임의 결합하지 않았다. |
| UCI/Olist/리뷰 자료 | 구매 원장만 있거나 구매 금액·빈도 대신 리뷰만 있다. | 원장과 동일 상품 사진의 연결을 보장하지 못해 이번 실제 멀티모달 판정의 대체 데이터로 쓰지 않았다. |

재개: 사용 권한이 있는 H&M `articles.csv`, `transactions_train.csv`, `images/`를 `local/hm-original/`에 준비한다. `python -m src.prepare hm --source local/hm-original --output data/hm --customers 200 --seed 42`는 고객 해시 표본을 선정한 뒤 원본 전체를 다시 읽어 선택 고객의 전체 이력을 보존한다. `python -m src.run --data-dir data/hm --output reports/real --figures figures/real`로 실험한다. 실제 사진 누락, 4그룹 조건, 최소 행수 및 금액 대조를 다시 검토해야 한다. 기존 합성 증빙은 별도로 보존한다.

실데이터 이용권/자료 수급, 실제 분포의 4그룹 검증, 실제 사진 통계·실데이터 인사이트·실데이터 노트북은 아직 완료하지 못했다. 본 저장소의 소스·단위 테스트·합성 실행은 이 차단과 독립적으로 재현 가능하다.

## 추가 대안 조사 — MIT Amazon 구매 이력과 ASIN 이미지

2026-12-28 추가 확인. [제작 연구진 프로젝트](https://aberke.github.io/amazon-study/)는 5천여 명의 실제 구매 이력에 날짜·가격·수량·ASIN·상품명·카테고리가 있다고 설명한다. [제작자 data README](https://github.com/aberke/amazon-study/tree/master/data)는 전체 구매 자료의 공식 배포 위치로 [Harvard Dataverse](https://dataverse.harvard.edu/dataset.xhtml?persistentId=doi:10.7910/DVN/YGLYDY)를 안내한다. 따라서 실제 원장과 상품 ASIN 기반 이미지의 정확한 조인이 가능한 유망한 대안이다.

그러나 Dataverse 웹 페이지는 JavaScript 봇 확인 화면을 반환했고 공개 dataset API는 HTTP403이었다. 같은 제한을 다른 경로로 우회하지 않았다. 제작자가 별도로 직접 공개한 [예제 CSV](https://github.com/aberke/amazon-study/blob/master/data/amazon-data-examples/01-Jan-2018_to_20-Mar-2023.csv)는 228행이다. 고객 이메일·주소·구매자명 등의 열도 있어 값은 출력하거나 파일로 저장하지 않고 행수·스키마만 확인했다. 이 예제로 1000행/다중 고객 세분화 조건을 충족할 수 없다.

제안된 `images.amazon.com/images/P/{ASIN}.01.LZZZZZZZ.jpg` 경로도 예제의 실제 ASIN 한 건으로 시험했으나 HTTP403이어서 즉시 중단했다. 이미지 내용을 받지 못해 placeholder 여부나 동일 상품 사진 여부를 확인할 수 없었다. 응답 코드와 시각은 [amazon_access_probe.json](amazon_access_probe.json)에 기록했다.

[Amazon Reviews 2023의 공식 스키마](https://amazon-reviews-2023.github.io/)는 상품 메타데이터의 키가 `parent_asin`이며 색상/사이즈 등 변형 ASIN이 같은 부모에 속할 수 있다고 설명한다. 따라서 거래 ASIN을 부모 ASIN과 임의로 같다고 가정해 사진을 붙이면 안 된다. 정확한 ASIN→부모 매핑과 사진 검증, 실제 거래 원장 확보가 선행되어야 한다. 리뷰 시각·가격을 실제 구매 시각·금액으로 대체하지 않았다.

추가 대안 조사 후에도 실데이터 판정은 BLOCKED다. 권한 있는 전체 구매 CSV와 정확한 상품 이미지 매핑을 확보하면 고객 단위로 추출한 전체 관측 이력에 대해 원장 분석을 재개할 수 있다. 민감한 설문·인구통계·건강 정보는 이 RFM 과제에 필요 없으며 수집·결합하지 않는다.
