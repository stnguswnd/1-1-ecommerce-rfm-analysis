"""Build a notebook with measured fixture values; execution uses a fresh kernel."""
import json
from pathlib import Path
import nbformat as nb

root=Path(__file__).resolve().parents[1]
summary=json.loads((root/'reports/synthetic/summary.json').read_text(encoding='utf-8'))
cells=[]
def md(text): cells.append(nb.v4.new_markdown_cell(text))
def code(text): cells.append(nb.v4.new_code_cell(text))
md('# 상품 분석 및 RFM 재현 보고서\n\n**SYNTHETIC FIXTURE ONLY — 실데이터 검증 BLOCKED.**\n\n'
   'H&M은 로그인·규칙 동의가 필요하고, Visuelle 2.0은 신청 양식 제출 후 링크가 제공된다. '
   '아래는 알고리즘 검증용으로 직접 생성한 가상 거래와 패턴 이미지다. 실측 상품 사진·매출·마케팅 효과가 아니다. '
   '실데이터 확보 기록은 `reports/DATA_ACCESS.md`를 참고한다.')
code("from pathlib import Path\nimport sys\nROOT = Path.cwd() if (Path.cwd()/'src').exists() else Path.cwd().parent\nif str(ROOT) not in sys.path: sys.path.insert(0, str(ROOT))\nimport numpy as np\nimport pandas as pd\nfrom IPython.display import display, Image\nfrom src.pipeline import DataAnalyzer\nfrom src.prepare import synthetic_fixture\ndata = synthetic_fixture(ROOT/'data/synthetic')\na = DataAnalyzer(data)\na.load_data()\na.data.info()\ndisplay(a.data.describe(include='all'))\ndisplay(a.data.head())")
md(f'입력 점검: 가상 거래 {summary["valid_rows"]:,}행, 초기 결합 {summary["joined_columns"]}열, 고객 {summary["unique_customers"]}명이다. 상품 many-to-one 결합에서 원장 금액이 늘어나지 않았으므로 카디널리티 검사를 통과했다.')
code("original_amount = a.transactions.amount.sum()\nbefore = a.products.price.copy()\na.handle_missing_values()\nmask = a.detect_outliers('price')\nclipped = a.products.price.clip(*a.outlier_bounds)\nprint({'missing_before':int(before.isna().sum()),'missing_after':int(a.products.price.isna().sum()),'outliers':int(mask.sum()),'bounds':a.outlier_bounds,'ledger':original_amount})\nassert original_amount == a.transactions.amount.sum()")
md(f'결측·이상치: 가격 결측 {summary["imputed_price"]}건을 그룹 중앙값으로 대치하고 이상치 {summary["outliers_1_5"]}건은 그림용 복사본에서만 제한했다. 원장 {summary["ledger_amount"]:,.2f} 가상 단위는 유지되어 RFM 왜곡을 방지한다.')
code("a.add_features()\ndisplay(a.products[['product_id','image_key','image_mean','image_std','name_length']].head())\nprint('missing images:',a.quality['missing_product_images'])")
md(f'이미지·텍스트: {summary["products"]}개 가상 상품의 패턴 이미지에서 평균/표준편차를 벡터화했고 누락은 {summary["missing_product_images"]}개다. 픽셀 평균은 밝기 대리 지표이며 선명도·품질을 뜻하지 않는다.')
code("display(a.products[['price','image_mean','image_std','name_length']].describe())")
md(f'기술통계: 가격 평균 {summary["price_mean"]:.3f}, 중앙값 {summary["price_median"]:.3f}, 표준편차 {summary["price_std"]:.3f} 가상 단위다. 극단값 하나 때문에 평균이 중앙값보다 높아 중앙값도 함께 본다.')
code("product_corr=a.products[['price','image_mean','image_std','name_length']].corr()\ndisplay(product_corr)\nprint('product price-brightness',product_corr.loc['price','image_mean'])\nprint('product price-name length',product_corr.loc['price','name_length'])\nprint('transaction-weighted brightness-price',a.data[['price','image_mean']].corr().iloc[0,1])")
md(f'상관: 상품 단위 가격-밝기 {summary["price_brightness_corr"]:.6f}, 가격-이름 길이 {summary["price_name_length_corr"]:.6f}다. 거래행의 인기 상품 반복 가중과 구분하며, 합성 생성 규칙의 결과에서 실제 인과를 추론하지 않는다.')
code("rfm=a.calculate_rfm()\ndisplay(rfm.head())\ndisplay(a.segments)\nassert a.segments.customers.sum()==a.transactions.customer_id.nunique()\nassert np.isclose(a.segments.revenue.sum(),original_amount)\nprint({'customers':len(rfm),'groups':len(a.segments),'total':rfm.M.sum()})")
md(f'RFM: 고객 {summary["rfm_customers"]}명, 비어 있지 않은 {summary["segment_count"]}개 그룹이며 매출 합은 {summary["rfm_amount"]:,.2f} 가상 단위다. 우선순위로 한 고객에 한 그룹을 부여했다. 효과 검증은 실제 데이터와 무작위 대조 실험을 기다려야 한다.')
code("for name in ['price_histogram','before_after_boxplot','segment_customers','correlation_heatmap','feature_scatter','monthly_revenue']:\n    display(Image(filename=str(ROOT/'figures'/f'{name}.png'))) ")
md('그림 6종은 모두 합성 표시, 축 이름 및 단위를 포함한다. 월별 매출은 거래 단위 원장 합, 가격·이미지 상관은 상품당 1행 기준이다. 외부 제출 전에 실제 데이터로 같은 절차를 다시 실행해야 한다.')
book=nb.v4.new_notebook(cells=cells,metadata={'kernelspec':{'display_name':'Python 3','language':'python','name':'python3'}})
(root/'notebooks').mkdir(exist_ok=True)
nb.write(book,root/'notebooks/analysis_report.ipynb')
