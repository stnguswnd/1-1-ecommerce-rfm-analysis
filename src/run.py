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
    sample = manifest.get('kind') == 'public_sample'
    if manifest.get('kind') not in ('real','public_sample','synthetic'):
        raise ValueError('manifest kind must identify real data, public sample or synthetic fixture')
    if not synthetic and not all(manifest.get(k) for k in ('source','url','license','unit')):
        raise ValueError('source, url, license and unit are required')
    if synthetic and not allow_synthetic:
        raise ValueError('synthetic input requires --allow-synthetic and is never a real-data PASS')
    output.mkdir(parents=True,exist_ok=True)
    figures.mkdir(parents=True,exist_ok=True)
    a = DataAnalyzer(data_dir)
    a.load_data()
    if len(a.data)<1000 or a.data.shape[1]<8:
        raise ValueError('analysis requires at least 1000 rows and 8 columns')
    a.handle_missing_values()
    a.add_features()
    p = a.products
    if p.image_mean.count() < 2:
        raise ValueError('need at least two product photos for image correlation')
    # Never present a category estimate as an observed photo statistic.
    if a.quality['missing_product_images']:
        p['image_mean_estimate'] = p.image_mean
        a.handle_missing_values(column='image_mean_estimate')
        a.quality['estimated_price_brightness_corr'] = float(p.price.corr(p.image_mean_estimate))
    mask = a.detect_outliers('price')
    price_bounds = a.outlier_bounds
    line_mask = a.detect_outliers('amount', level='transactions')
    line_bounds = a.outlier_bounds
    amounts = a.transactions.amount
    clipped = amounts.clip(*line_bounds)
    a.calculate_rfm()
    statistics, correlations = a.summarize_products()
    if not np.isfinite(correlations.loc['price',['image_mean','name_length']]).all():
        raise ValueError('need two defined product correlations')
    title = 'SYNTHETIC FIXTURE ONLY' if synthetic else (
        f'{manifest["source"]} | Public sample' if sample else 'Observed data')
    unit = manifest.get('unit','input monetary units')
    label = 'USD' if unit == 'USD' else 'input units'
    def save(fig, name):
        fig.suptitle(title, fontsize=11, color='#a53524' if synthetic else '#234b5e')
        fig.tight_layout(rect=(0,0,1,.95))
        fig.savefig(figures/(name+'.png'),dpi=140)
        plt.close(fig)
    fig,ax=plt.subplots(figsize=(8,5)); ax.hist(p.price,bins=25,color='#277b8e'); ax.set(title='Product price distribution',xlabel=f'Price ({label})',ylabel='Products (count)'); save(fig,'price_histogram')
    fig,ax=plt.subplots(figsize=(8,5))
    ax.boxplot([amounts,clipped],tick_labels=['Original ledger','IQR clipped copy'],
               flierprops={'markersize':3,'alpha':.3})
    if amounts.min() > 0:
        ax.set_yscale('log')
    ax.set(title='Sales per order line before and after clipping',xlabel='Processing stage',ylabel=f'Line amount ({label})')
    save(fig,'before_after_boxplot')
    fig,ax=plt.subplots(figsize=(8,5)); a.segments.customers.plot.bar(ax=ax,color='#277b8e',rot=0); ax.set(title='RFM customer segments',xlabel='Segment',ylabel='Customers (count)'); save(fig,'segment_customers')
    fig,ax=plt.subplots(figsize=(8,6)); sns.heatmap(correlations,annot=True,fmt='.3f',vmin=-1,vmax=1,cmap='coolwarm',ax=ax); ax.set(title='Product-level Pearson correlation',xlabel='Feature',ylabel='Feature'); save(fig,'correlation_heatmap')
    fig,axes=plt.subplots(1,2,figsize=(11,5))
    for category,group in p.groupby('category',dropna=False):
        axes[0].scatter(group.image_mean,group.price,s=22,alpha=.7,label=str(category))
        axes[1].scatter(group.name_length,group.price,s=22,alpha=.7)
    if p.category.nunique() <= 6:
        axes[0].legend(loc='upper left')
    axes[0].set(xlabel='Image mean (0..1)',ylabel=f'Price ({label})',title='Observed brightness vs price')
    axes[1].set(xlabel='Name length (characters)',ylabel=f'Price ({label})',title='Name length vs price')
    save(fig,'feature_scatter')
    monthly = a.transactions.set_index('order_date').amount.resample('MS').sum()
    fig,ax=plt.subplots(figsize=(9,5))
    ax.plot(monthly.index,monthly.values,marker='o',color='#277b8e')
    ax.set(title='Monthly net sales (unclipped ledger)',xlabel='Month',ylabel=f'Net amount ({label})')
    partial = monthly.index[(monthly.index < a.transactions.order_date.min().normalize()) |
                            (monthly.index + pd.offsets.MonthEnd(0) > a.transactions.order_date.max().normalize())]
    if len(partial):
        ax.scatter(partial, monthly.loc[partial],color='#ba5322',label='Partial month',zorder=3)
        ax.legend()
    fig.autofmt_xdate()
    ax.yaxis.set_major_formatter('{x:,.0f}')
    save(fig,'monthly_revenue')
    a.segments.to_csv(output/'segments.csv')
    correlations.to_csv(output/'correlations.csv')
    statistics.to_csv(output/'product_statistics.csv')
    monthly.to_csv(output/'monthly_revenue.csv')
    sensitivity = []
    for multiplier in (1.0,1.5,3.0):
        sensitivity.append({'iqr_multiplier':multiplier,'outliers':int(a.detect_outliers('price',multiplier).sum()),
                            'line_outliers':int(a.detect_outliers('amount',multiplier,level='transactions').sum()),
                            'preserved_ledger_amount':float(a.transactions.amount.sum())})
    pd.DataFrame(sensitivity).to_csv(output/'iqr_sensitivity.csv',index=False)
    summary = {**a.quality,'products':len(p),'outliers_1_5':int(mask.sum()),'price_mean':float(p.price.mean()),
        'price_median':float(p.price.median()),'price_std':float(p.price.std()),
        'price_brightness_corr':float(correlations.loc['price','image_mean']),
        'price_name_length_corr':float(correlations.loc['price','name_length']),
        'first_date':str(a.transactions.order_date.min()),'last_date':str(a.transactions.order_date.max()),
        'price_bounds':price_bounds, 'line_bounds':line_bounds, 'line_outliers_1_5':int(line_mask.sum()),
        'price_q1':float(p.price.quantile(.25)), 'price_q3':float(p.price.quantile(.75)),
        'orders':int(a.transactions.order_id.nunique()) if 'order_id' in a.transactions else None,
        'kind':manifest['kind'],'source':manifest['source'],
        'real_data_status':'BLOCKED' if synthetic else ('PUBLIC_SAMPLE' if sample else 'OBSERVED'),
        'group_status':'PASS' if len(a.segments)>=4 else 'FAIL',
        'unit':unit,'utc':datetime.now(timezone.utc).isoformat(),'python':platform.python_version(),
        'numpy':np.__version__,'pandas':pd.__version__,'matplotlib':matplotlib.__version__,'seaborn':sns.__version__}
    if sample:
        (output/'source.json').write_text(json.dumps(manifest,indent=2)+'\n', encoding='utf8')
    (output/'summary.json').write_text(json.dumps(summary,indent=2,ensure_ascii=False,allow_nan=False)+'\n',encoding='utf-8')
    (output/'analysis.md').write_text(f'# 분석 결과 — {title}\n\n'+
        f'거래 {len(a.data):,}행, {a.data.shape[1]}열, 상품 {len(p)}개. 기간 {summary["first_date"]} ~ {summary["last_date"]}.\n\n'+
        f'가격 결측 {a.quality["imputed_price"]}건, 사진 누락 {a.quality["missing_product_images"]}건이다. 사진 누락은 대분류 중앙값으로 보완한 별도 열에서만 추정한다. '+
        f'상품 가격 이상치 {mask.sum()}건, 거래 행 금액 이상치 {line_mask.sum()}건 중 후자만 시각화 복사본에서 제한했다. '+
        f'순매출 {a.transactions.amount.sum():,.4f} {unit}는 원장 그대로다. 평균 가격 {p.price.mean():.3f}, 중앙값 {p.price.median():.3f}, 표준편차 {p.price.std():.3f}, Q1과 Q3는 {summary["price_q1"]:.3f}, {summary["price_q3"]:.3f}다.\n\n'+
        f'상품 단위 가격-밝기 상관 {summary["price_brightness_corr"]:.6f}, 가격-이름 길이 {summary["price_name_length_corr"]:.6f}. '+
        '카테고리 구성과 누락률을 고려해 해석해야 한다. 캠페인의 효과는 별도 검증이 필요하다.\n\n```text\n'+
        '\n'.join(line.rstrip() for line in a.segments.to_string().splitlines())+'\n```\n\n'+f'고객 합 {a.segments.customers.sum()}, 세그먼트 매출 합 {a.segments.revenue.sum():,.4f} {unit}. 구매 없는 계정 {a.quality["refund_only_customers"]}명의 금액을 포함해 원장 대조를 통과했다.\n',encoding='utf-8')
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
