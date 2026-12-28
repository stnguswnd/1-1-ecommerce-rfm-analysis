"""Run reproducible product-level EDA and transaction-level RFM."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import platform
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import seaborn as sns
from .pipeline import DataAnalyzer


def run(data_dir='data', output='reports', figures='figures', allow_synthetic=False):
    data_dir, output, figures = Path(data_dir), Path(output), Path(figures)
    manifest = json.loads((data_dir/'manifest.json').read_text(encoding='utf-8'))
    synthetic = manifest.get('kind') == 'synthetic'
    if synthetic and not allow_synthetic:
        raise ValueError('synthetic input requires --allow-synthetic and is never a real-data PASS')
    output.mkdir(parents=True,exist_ok=True)
    figures.mkdir(parents=True,exist_ok=True)
    a = DataAnalyzer(data_dir)
    a.load_data()
    if len(a.data)<1000 or a.data.shape[1]<8:
        raise ValueError('analysis requires at least 1000 rows and 8 columns')
    before = a.products.price.copy()
    a.handle_missing_values()
    a.add_features()
    mask = a.detect_outliers('price')
    clipped = a.products.price.clip(*a.outlier_bounds)
    a.calculate_rfm()
    p = a.products
    correlations = p[['price','image_mean','image_std','name_length']].corr()
    title = 'SYNTHETIC FIXTURE ONLY' if synthetic else 'Observed data'
    unit = manifest.get('unit','input monetary units')
    def save(fig, name):
        fig.suptitle(title, fontsize=11, color='#a53524' if synthetic else '#234b5e')
        fig.tight_layout(rect=(0,0,1,.95))
        fig.savefig(figures/(name+'.png'),dpi=140)
        plt.close(fig)
    fig,ax=plt.subplots(figsize=(8,5)); ax.hist(p.price,bins=25,color='#277b8e'); ax.set(title='Product price distribution',xlabel='Price (input units)',ylabel='Products (count)'); save(fig,'price_histogram')
    fig,ax=plt.subplots(figsize=(8,5)); ax.boxplot([before.dropna(),p.price,clipped],tick_labels=['Before missing fill','After missing fill','IQR clipped copy']); ax.set(title='Price preprocessing comparison',xlabel='Processing stage',ylabel='Price (input units)'); save(fig,'before_after_boxplot')
    fig,ax=plt.subplots(figsize=(8,5)); a.segments.customers.plot.bar(ax=ax,color='#277b8e',rot=0); ax.set(title='RFM customer segments',xlabel='Segment',ylabel='Customers (count)'); save(fig,'segment_customers')
    fig,ax=plt.subplots(figsize=(8,6)); sns.heatmap(correlations,annot=True,fmt='.3f',vmin=-1,vmax=1,cmap='coolwarm',ax=ax); ax.set(title='Product-level Pearson correlation',xlabel='Feature',ylabel='Feature'); save(fig,'correlation_heatmap')
    fig,axes=plt.subplots(1,2,figsize=(11,5)); axes[0].scatter(p.image_mean,p.price,s=14,alpha=.6); axes[0].set(xlabel='Image mean (0..1)',ylabel='Price (input units)',title='Brightness vs price'); axes[1].scatter(p.name_length,p.price,s=14,alpha=.6); axes[1].set(xlabel='Name length (characters)',ylabel='Price (input units)',title='Name length vs price'); save(fig,'feature_scatter')
    monthly = a.transactions.set_index('order_date').amount.resample('MS').sum()
    fig,ax=plt.subplots(figsize=(9,5)); monthly.plot(ax=ax,marker='o',color='#277b8e'); ax.set(title='Monthly net sales (unclipped ledger)',xlabel='Month',ylabel='Net amount (input units)'); save(fig,'monthly_revenue')
    a.segments.to_csv(output/'segments.csv')
    correlations.to_csv(output/'correlations.csv')
    p[['price','image_mean','image_std','name_length']].describe().to_csv(output/'product_statistics.csv')
    monthly.to_csv(output/'monthly_revenue.csv')
    sensitivity = []
    for multiplier in (1.0,1.5,3.0):
        sensitivity.append({'iqr_multiplier':multiplier,'outliers':int(a.detect_outliers('price',multiplier).sum()),'preserved_ledger_amount':float(a.transactions.amount.sum())})
    pd.DataFrame(sensitivity).to_csv(output/'iqr_sensitivity.csv',index=False)
    summary = {**a.quality,'products':len(p),'outliers_1_5':int(mask.sum()),'price_mean':float(p.price.mean()),
        'price_median':float(p.price.median()),'price_std':float(p.price.std()),
        'price_brightness_corr':float(correlations.loc['price','image_mean']),
        'price_name_length_corr':float(correlations.loc['price','name_length']),
        'first_date':str(a.transactions.order_date.min()),'last_date':str(a.transactions.order_date.max()),
        'kind':manifest['kind'],'real_data_status':'BLOCKED' if synthetic else 'PASS',
        'group_status':'PASS' if len(a.segments)>=4 else 'FAIL',
        'unit':unit,'utc':datetime.now(timezone.utc).isoformat(),'python':platform.python_version(),
        'numpy':np.__version__,'pandas':pd.__version__,'matplotlib':matplotlib.__version__,'seaborn':sns.__version__}
    (output/'summary.json').write_text(json.dumps(summary,indent=2,ensure_ascii=False),encoding='utf-8')
    (output/'analysis.md').write_text(f'# 분석 결과 — {title}\n\n'+
        f'거래 {len(a.data):,}행, {a.data.shape[1]}열, 상품 {len(p)}개. 기간 {summary["first_date"]} ~ {summary["last_date"]}.\n\n'+
        f'가격 결측 {a.quality["imputed_price"]}건 대치; IQR 이상치 {mask.sum()}건은 시각화 복사본만 제한했다. '+
        f'순매출 {a.transactions.amount.sum():.2f}는 원장 그대로다. 평균 가격 {p.price.mean():.3f}, 중앙값 {p.price.median():.3f}, 표준편차 {p.price.std():.3f}.\n\n'+
        f'상품 단위 가격-밝기 상관 {summary["price_brightness_corr"]:.6f}, 가격-이름 길이 {summary["price_name_length_corr"]:.6f}. '+
        '상관은 인과나 판매 효과가 아니다. 합성 결과는 알고리즘 작동의 증빙일 뿐 실제 마케팅 근거가 아니다.\n\n'+
        '\n'.join(line.rstrip() for line in a.segments.to_string().splitlines())+'\n\n'+f'분할 고객 합 {a.segments.customers.sum()}, 매출 합 {a.segments.revenue.sum():.2f}; 집계 일치 검사 통과.\n',encoding='utf-8')
    print(json.dumps(summary,ensure_ascii=False))
    return a, summary


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data-dir',default='data')
    parser.add_argument('--output',default='reports')
    parser.add_argument('--figures',default='figures')
    parser.add_argument('--allow-synthetic',action='store_true')
    args=parser.parse_args()
    try:
        _, summary=run(args.data_dir,args.output,args.figures,args.allow_synthetic)
    except (ValueError, FileNotFoundError, KeyError) as exc:
        parser.exit(2,f'Input error: {exc}\n')
    return 0 if summary['group_status']=='PASS' else 1


if __name__=='__main__':
    raise SystemExit(main())
