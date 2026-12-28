# 상품 이미지 분석과 RFM 세분화

실행 가능한 분석기·25개 테스트·6종 그림·실행한 노트북을 제공한다. **실제 상품 사진과 구매 이력을 함께 확보하지 못해 실데이터 평가는 BLOCKED다.** 저장된 수치는 모두 직접 만든 합성 fixture의 실행 결과이며 실매출이나 마케팅 성과가 아니다. 전체 제출 완료로 판정하지 않는다.

Python 3.13.5에서 검증했다. 분석 코드는 NumPy 2.2.6, Pandas 2.2.3, Matplotlib 3.10.3, Seaborn 0.13.2만 사용한다. 노트북 도구는 `requirements-dev.txt`로 분리했다. Matplotlib이 설치하는 이미지 백엔드는 간접 의존성이며 Pillow API를 직접 호출하지 않는다.

새 clone에서 Windows PowerShell 기준:

```powershell
python -m venv .venv
.venv/Scripts/python.exe -m pip install -r requirements-dev.txt
.venv/Scripts/python.exe -m unittest discover -s tests -v
.venv/Scripts/python.exe -m src.prepare fixture --output data/synthetic
.venv/Scripts/python.exe -m src.run --data-dir data/synthetic --output reports/synthetic --figures figures --allow-synthetic
.venv/Scripts/python.exe -m ipykernel install --prefix .venv --name python3
.venv/Scripts/jupyter-nbconvert.exe --execute --to notebook --inplace notebooks/analysis_report.ipynb
```

macOS/Linux에서는 `.venv/Scripts/python.exe`를 `.venv/bin/python`, 마지막 명령을 `.venv/bin/jupyter-nbconvert`로 바꾼다. 실행 노트북은 루트와 `notebooks/` 어느 작업 디렉터리에서도 루트를 찾는다. 수치 Markdown을 다시 작성하려면 분석 후 `python scripts/build_notebook.py`를 실행하고 노트북을 다시 실행한다.

실제 입력은 `products.csv`, `transactions.csv`, `images/` 또는 `images.npy`와 `keys.csv`, `manifest.json`이 필요하다. manifest는 `kind: real`, 출처 URL, 이용권, 금액 단위를 기록한다. ID를 문자열로 읽어 선행 0을 보존한다. 이미지 키는 상품과 일대일 대응하고 NPY 순서는 keys.csv 행 순서다. 파일 이미지는 Matplotlib `imread`, 배열은 `np.load(allow_pickle=False)`로 읽는다. 회색/RGBA는 RGB로 통일하며 알파는 흰 배경에 합성하고 NumPy 최근접 인덱싱으로 32×32에 맞춘다. 이미지 통계는 전체 `(N,H,W,C)` 배열에 축 `(1,2,3)`으로 한번에 계산한다.

H&M은 [공식 배포 페이지](https://www.kaggle.com/competitions/h-and-m-personalized-fashion-recommendations/data)에서 규칙에 동의하고 사용할 수 있는 원본을 준비해야 한다. [공식 규칙](https://www.kaggle.com/competitions/h-and-m-personalized-fashion-recommendations/rules)은 비상업·학술 이용과 원자료 공유 제한을 명시한다. 파일을 Git에 포함하지 않았다. 대안 Visuelle 2.0도 [제작 연구실](https://humaticslab.github.io/forecasting/visuelle)에서 신청 양식 제출 후 다운로드 링크를 제공한다. 접근 시험 및 다른 후보의 한계는 [DATA_ACCESS.md](reports/DATA_ACCESS.md)에 기록했다.

```powershell
# 권한 있는 H&M 원본을 local/hm-original/에 준비한 후
.venv/Scripts/python.exe -m src.prepare hm --source local/hm-original --output data/hm --customers 200 --seed 42
.venv/Scripts/python.exe -m src.run --data-dir data/hm --output reports/real --figures figures/real
```

변환기는 고객 ID의 seed 42 해시로 고객을 선정한 뒤 전체 거래를 다시 읽는다. 고객의 기간을 자르는 거래행 표본은 쓰지 않는다. 공식 H&M은 주문 ID가 없어서 구매일 수를 F의 대리 지표로 쓰며 같은 날 재주문은 구별하지 못한다. H&M 가격을 원화/달러로 추정하지 않고 원본 정규화 단위를 유지한다. 중복 거래행은 같은 상품을 여러 번 산 것일 수 있어 보존한다. 일반 입력도 주문라인 ID가 없어 자동 중복 삭제하지 않는다.

`src/pipeline.py`의 `DataAnalyzer`가 원본과 처리본을 분리한다. 잘못된 날짜·고객/상품키·매출 결측은 `rejected`에 격리하고 수를 기록한다. 상품 키 중복/미결합은 오류다. 상품 가격 결측만 그룹 중앙값, 전체 결측 그룹은 전역 중앙값으로 보완한다. 전역도 결측이면 중단한다. 고객과 매출은 대치하지 않는다. 음수 매출은 환불로 순액 M에 반영하고, R/F는 양수 구매 기준이다. 구매 없이 환불만 남는 고객은 R/F를 조작하지 않고 별도 금액·고객 수로 보고한다. 따라서 그 경우 전체 원장과 RFM 합계 차이를 이 금액으로 대조해야 한다.

R은 기준일−마지막 양수 구매일(일), F는 고유 주문 수, M은 기준일까지의 순구매액이다. 기준일 이후 거래를 먼저 제외한다. 평균 순위 백분위에 `ceil(5×pct)`를 적용해 동점을 같은 점수로 만들고 R만 방향을 뒤집는다. VIP→New→At risk→Loyal→Other 우선순위로 하나만 부여한다. 실제 자료의 빈 그룹은 임의 고객 분할로 채우지 않고 원분포를 재검토해야 한다.

합성 실행 기간은 2024-05-10~2025-01-01이다. 1,560 거래행/초기 결합 13열, 120 상품, 200 고객을 처리했다. 가격 결측 4건을 대치했고 IQR 이상치 1건은 그림용 복사본만 제한했다. 1.0/1.5/3.0 배수 모두 이상치 1건이며 원장 232,113.00은 보존됐다. 가격 평균 59.608, 중앙값 52.000, 표준편차 90.385 가상 단위다. 상품 단위 가격-밝기 상관 0.113507, 가격-이름 길이 −0.085342이며 거래 가중 가격-밝기는 0.108505다.

| 합성 그룹 | 고객 수 | 평균 R(일) | 평균 F(주문) | 평균 M(가상 단위) | 매출 비중 |
|---|---:|---:|---:|---:|---:|
| VIP | 40 | 0 | 20 | 4688.200 | 80.7917% |
| New | 40 | 1 | 1 | 51.125 | 0.8810% |
| At risk | 80 | 133 | 3 | 176.200 | 6.0729% |
| Loyal | 40 | 35 | 12 | 711.100 | 12.2544% |

합계 200명, 순액 232,113.00 대조가 통과했다. 원표는 [segments.csv](reports/synthetic/segments.csv), 전체 수치는 [summary.json](reports/synthetic/summary.json), 분석 설명은 [analysis.md](reports/synthetic/analysis.md)에 있다. 이 fixture의 4그룹을 실제 4그룹 검증으로 집계하면 안 된다.

실데이터에서 확인할 가설 3가지는 아래와 같다. 수치 근거는 합성 예시이며 기대 효과는 미측정이다.

1. VIP 40명이 가상 매출 80.79%를 차지한다([인원 그림](figures/segment_customers.png)). 대상은 실제 자료에서 확인된 VIP, 행동은 일괄 할인보다 재고·서비스 우선 지원, 기대 효과는 유지율/기여이익 개선이다. 실제 마진·이탈·서비스비용 자료와 대조군이 필요하며 증가한 비용이 효과보다 크면 반증된다.
2. At risk 80명의 평균 R이 133일이다([세그먼트 원표](reports/synthetic/segments.csv)). 실제 휴면 고객에 재방문 메시지를 무작위로 시험하고 할인 후 기여이익을 비교한다. 기대 효과는 재구매 증가이며 연락 동의·발송·비교군 자료가 필요하다. 자연 재구매 대비 차이가 없거나 수신거부 증가 시 철회한다.
3. 가상 가격-밝기 상관이 0.113507로 약하다([산점도](figures/feature_scatter.png)). 실제 상품의 촬영 배경을 통제한 후 이미지 특성과 가격 관계를 재평가한다. 기대 효과는 품질관리 판단의 혼동 감소이며 동일 상품 촬영 조건·카테고리가 필요하다. 조건을 통제해도 관계가 사라지면 가격 예측 근거로 쓰지 않는다.

여섯 그림은 [가격 히스토그램](figures/price_histogram.png), [전후 박스플롯](figures/before_after_boxplot.png), [고객 막대](figures/segment_customers.png), [상관 히트맵](figures/correlation_heatmap.png), [산점도](figures/feature_scatter.png), [월별 순매출](figures/monthly_revenue.png)이다. 모두 합성 표시·축 이름·단위를 확인했다. 2025년 1월은 1일까지만 포함되어 완전한 월과 직접 비교하면 안 된다.

[실행 노트북](notebooks/analysis_report.ipynb)은 새 커널에서 전 셀을 실행했다. [테스트 로그](reports/unittest.log)의 25개 검사에는 0/1 이미지, 정수 픽셀 1/255, 그룹 전체 결측, IQR 경계, 다중 상품 주문, 당일 재주문, 과거 기준일, 환불, 동점, 카드널리티 오류, 변환기의 고객 전체 이력이 포함된다. 누락 가격·잘못된 입력은 격리된 fixture 테스트이며 실제 장애 이력으로 꾸미지 않았다.

현재 구현과 합성 경로는 재현 가능하지만 실제 사진 통계·실데이터 4그룹·실제 인사이트 및 실데이터 노트북은 미검증이다. 추가로 MIT Amazon 구매 이력과 ASIN 이미지 연결을 조사했으나 전체 원장 배포 API와 이미지 URL이 HTTP403, 제작자 공개 예제는 228행이었다. 제한을 우회하지 않았고 [추가 접근 증빙](reports/amazon_access_probe.json)과 정확한 ASIN/parent_asin 구분을 [접근 보고서](reports/DATA_ACCESS.md)에 남겼다. 원격 origin은 설정되지 않았고 push는 하지 않았다. 보너스 엣지/유지율/Plotly는 수행하지 않았다. 개인 평가 17문항은 `local/EVALUATION.md`에만 있으며 제출 대상에서 제외했다.
