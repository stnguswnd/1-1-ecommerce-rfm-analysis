"""Rebuild the narrative for the pinned AdventureWorksDW sample, then execute it."""
from pathlib import Path
import nbformat as nb

root = Path(__file__).resolve().parents[1]
cells = []


def md(text):
    cells.append(nb.v4.new_markdown_cell(text.strip()))


def code(text):
    cells.append(nb.v4.new_code_cell(text.strip()))


md("""
# 인터넷 주문에서 단골 찾기

[Microsoft AdventureWorksDW](https://github.com/microsoft/sql-server-samples/tree/7f0630c531f83af7b78e371e55401c71b2c0de9c/samples/databases/adventure-works/data-warehouse-install-script)의 공개 예제를 분석한다.
60,398행 중 모든 인터넷 주문의 통화가 USD인 고객만 남겼다. 고객별 구매 이력이 잘리지 않아 주문 빈도를 비교할 수 있다.
[README](../README.md)의 데이터 준비와 분석 명령을 먼저 실행한다.
""")
code("""
from pathlib import Path
import sys
ROOT = Path.cwd() if (Path.cwd()/'src').exists() else Path.cwd().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
import numpy as np
import pandas as pd
from IPython.display import display, Image
from src.pipeline import DataAnalyzer

def plot(name):
    display(Image(filename=str(ROOT / 'figures' / 'aw' / (name + '.png')), width=760))

a = DataAnalyzer(ROOT/'data/aw')
df = a.load_data()
df.info()
display(df.describe(include='all').T)
display(df.head())
print('Earlier than version start:', (df.order_date < pd.to_datetime(df.version_start)).sum())
assert df.shape == (32152,16) and df.customer_id.nunique() == 11418
assert np.allclose(df.price, df.transaction_price)
""")
md("""
## 1. 결합과 기간

2010-12-29부터 2014-01-28까지 고객 11,418명, 주문 14,354건, 거래 32,152행이다.
16열 중 ProductKey는 이력 버전을 구분한다. SKU 130종이 158개 키를 사용하므로 SKU만으로 결합하면 중복 위험이 있다.
상품 버전 시작일보다 거래가 빠른 13,068행이 있어 시점별 예측에는 이 날짜를 사용하지 않는다.
원본 주문일과 SalesAmount만으로 RFM을 계산한다.
""")
code("""
original = df.amount.sum()
display(a.products.isna().sum())
a.handle_missing_values()
a.add_features()
p = a.products
display(p[['product_id','product_name','image_key','image_mean','image_std','name_length']].head())
display(p.groupby('category').image_mean.agg(['size','count','median']))
p['image_mean_estimate'] = p.image_mean
a.handle_missing_values(column='image_mean_estimate')
print('Missing before / after:', p.image_mean.isna().sum(), p.image_mean_estimate.isna().sum())
assert p.image_mean.count()==123 and p.image_mean_estimate.count()==158
""")
md("""
## 2. 이미지와 결측

158개 키 중 35개에는 동일한 사진 없음 안내가 있었다. 이를 빼고 GIF를 읽어 32×32 RGB로 맞춘 후 NumPy로 높이·너비·채널의 평균과 표준편차를 구했다.
액세서리 22개 중 사진이 6개뿐이다. 대분류 중앙값으로 35건을 보완한 열을 따로 만들어 근거가 약한 추정치가 기본 상관에 들어가지 않도록 했다.
상품명은 공백을 포함한 문자 수를 쓴다.
""")
code("""
display(p[['price','image_mean','image_std','name_length']].describe())
print('Price outliers:', int(a.detect_outliers('price').sum()))
mask = a.detect_outliers('amount', level='transactions')
print('Order line bounds / flagged:', a.outlier_bounds, int(mask.sum()))
display(pd.DataFrame({'raw':df.amount, 'clipped':df.amount.clip(*a.outlier_bounds)}).describe())
assert int(mask.sum()) == 7674 and np.isclose(original, a.transactions.amount.sum())
plot('price_histogram')
plot('before_after_boxplot')
""")
md("""
## 3. 가격 분포와 IQR

상품 가격은 평균 1,142.964, 중앙값 769.490, 표본 표준편차 1,064.908 USD다.
Q1은 82.4925, Q3는 2,154.026775 USD로 중앙 50%의 범위도 넓다. 따라서 대표 가격은 평균과 중앙값을 함께 본다.
상품 단위 이상치는 0건이지만 거래 행 단위는 Q1=7.95, Q3=69.99다.
1.5 IQR 상한 163.05 USD를 넘는 7,674행에는 고가 상품도 섞여 있다.
박스플롯은 로그 축으로 표시하고 비교용 복사본만 제한했다.
""")
code("""
display(p[['price','image_mean','image_std','name_length']].corr())
print('Imputed brightness vs price:', p.image_mean_estimate.corr(p.price))
print('Transaction-weighted brightness vs price:', df.image_mean.corr(df.price))
display(p.groupby('category')[['image_mean','price']].corr())
plot('correlation_heatmap')
plot('feature_scatter')
""")
md("""
## 4. 상품 단위 피어슨 상관

사진이 있는 123개 키에서 밝기와 가격은 0.442132지만 자전거 106개 안에서는 −0.009552다.
상품군 차이가 섞여 있으므로 사진 밝기를 높이면 가격이 오른다고 해석할 수 없다.
거래행 가중 시 0.516269, 중앙값 대치 시 0.527056으로 바뀐다. 고유 사진은 22개라 독립 표본 수도 제한적이다.
상품명 길이와 가격은 158개에서 0.006453으로, 이름 길이만으로 가격대를 가르기 어렵다.
""")
code("""
rfm = a.calculate_rfm()
display(rfm.head())
display(a.segments)
assert len(rfm)==a.segments.customers.sum()==11418 and len(a.segments)==5
assert np.isclose(a.segments.revenue.sum(), original, rtol=1e-12)
display(a.transactions.set_index('order_date').amount.resample('MS').sum().tail())
plot('segment_customers')
plot('monthly_revenue')
""")
md("""
## 5. 고객별 구매 패턴

2014-01-28 기준으로 마지막 구매 후 일수, 고유 주문 수, 순액을 집계하고 평균 순위 백분위로 1~5점을 부여했다. R은 짧을수록 높은 점수다. 5개 그룹의 금액 합은 14,326,476.0186 USD로 원장과 일치한다.

* VIP 860명은 매출의 25.61%를 차지한다. 우선 정비 예약으로 재구매를 유도하고 지원비를 뺀 이익을 비교한다.
* Loyal 900명은 평균 2.10회 구매했다. 자전거 구매 이력을 확인한 뒤 소모품 교체 안내를 시험한다.
* New 3,436명은 관측 기간에 1회만 구매했다. 첫 90일 내 재주문율로 안내의 효과를 살핀다.
* At risk 4,574명은 평균 335일간 구매하지 않았다. 긴 제품 교체 주기를 고려해 상품군별 재방문율을 비교한다.
* Other 1,648명의 평균 금액은 376.37 USD다. 최초 구매 상품을 확인하고 적합한 후속 제안을 정한다.

2013년 11월과 12월 매출은 각각 약 101만, 98만 USD다. 양끝 달은 일부 날짜만 포함해 완전한 월과 비교하지 않는다.
제안의 성과는 실제 사업 데이터와 대조군으로 확인해야 한다.
""")

book = nb.v4.new_notebook(cells=cells, metadata={
    'kernelspec': {'display_name':'Python 3','language':'python','name':'python3'}})
nb.write(book,root/'notebooks/analysis_report.ipynb')
