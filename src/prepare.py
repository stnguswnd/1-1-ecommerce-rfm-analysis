"""Synthetic fixtures and a streaming converter for locally authorized H&M data."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import numpy as np
import pandas as pd


def synthetic_fixture(destination):
    """Deterministic test patterns and fictional customers, never real observations."""
    root = Path(destination)
    root.mkdir(parents=True, exist_ok=True)
    pids = [f'{i:05d}' for i in range(120)]
    p = pd.DataFrame({'product_id': pids, 'product_name': ['Fixture '+'x'*(i%23+1) for i in range(120)],
                      'category': ['Group'+str(i%4) for i in range(120)], 'image_key': pids,
                      'price': 10 + (np.arange(120)*7)%91, 'registered_date': '2024-01-01',
                      'source': 'SYNTHETIC TEST ONLY'})
    p.loc[119, 'price'] = 1000
    products = p.copy()
    p.loc[[1, 2, 5, 10], 'price'] = np.nan
    rows = []
    for customer in range(200):
        kind = customer % 5
        orders = [20, 1, 4, 12, 2][kind]
        recency = [customer%5, customer%3, 180+customer%50, 20+customer%30, 50+customer%20][kind]
        for order in range(orders):
            product = (customer*7+order*3)%120
            date = pd.Timestamp('2025-01-01') - pd.Timedelta(days=recency+(orders-1-order)*3)
            qty = 4 if kind == 0 else 1
            rows.append({'customer_id': f'{customer:05d}', 'product_id': pids[product],
                         'order_date': str(date.date()), 'order_id': f'{customer:05d}-{order:03d}',
                         'amount': float(products.loc[product,'price']*qty), 'qty': qty, 'channel':'fixture'})
    t = pd.DataFrame(rows)
    p.to_csv(root/'products.csv', index=False)
    t.to_csv(root/'transactions.csv', index=False)
    keys = pd.DataFrame({'image_key': pids})
    keys.to_csv(root/'keys.csv', index=False)
    n, yy, xx, cc = np.ogrid[:120, :16, :16, :3]
    patterns = ((n*13 + yy*7 + xx*11 + cc*41)%256).astype(np.uint8)
    np.save(root/'images.npy', patterns, allow_pickle=False)
    (root/'manifest.json').write_text(json.dumps({'kind':'synthetic', 'source':'src.prepare.synthetic_fixture',
        'seed':'deterministic formula, no random seed', 'rows':len(t), 'products':len(p),
        'unit':'fictional currency units', 'limitations':'not product photographs; not real sales'},indent=2),encoding='utf-8')
    return root


def convert_hm(source, destination, customer_count=200, seed=42):
    """Two-pass hash sample over customers; every row of selected customers retained."""
    source, dest = Path(source), Path(destination)
    if customer_count < 1:
        raise ValueError('customers must be positive')
    if (dest/'products.csv').exists() or (dest/'transactions.csv').exists():
        raise FileExistsError('choose a new output directory to preserve prepared data')
    dest.mkdir(parents=True, exist_ok=True)
    filename = source/'transactions_train.csv'
    candidates = set()
    for chunk in pd.read_csv(filename, dtype={'customer_id':'string','article_id':'string'}, chunksize=200000):
        candidates.update(chunk.customer_id.dropna().unique())
    def key(value):
        return hashlib.sha256(f'{seed}:{value}'.encode()).digest()
    chosen = set(sorted(candidates, key=key)[:customer_count])
    pieces = []
    for chunk in pd.read_csv(filename, dtype={'customer_id':'string','article_id':'string'}, chunksize=200000):
        pieces.append(chunk.loc[chunk.customer_id.isin(chosen)])
    t = pd.concat(pieces, ignore_index=True).rename(columns={'article_id':'product_id', 't_dat':'order_date'})
    t['product_id'] = t.product_id.str.zfill(10)
    t['amount'] = t.price
    t['qty'] = 1
    p = pd.read_csv(source/'articles.csv', dtype={'article_id':'string'}).rename(columns={
        'article_id':'product_id','prod_name':'product_name','product_type_name':'category'})
    p['product_id'] = p.product_id.str.zfill(10)
    p = p.loc[p.product_id.isin(t.product_id)].copy()
    p['image_key'] = p.product_id.str[:3]+'/'+p.product_id+'.jpg'
    p['price'] = p.product_id.map(t.groupby('product_id').price.median())
    p.to_csv(dest/'products.csv', index=False)
    t.to_csv(dest/'transactions.csv', index=False)
    missing = 0
    for image_key in p.image_key:
        image = source/'images'/image_key
        if image.is_file():
            target = dest/'images'/image_key
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(image,target)
        else:
            missing += 1
    (dest/'manifest.json').write_text(json.dumps({'kind':'real','source':'authorized local H&M official files',
        'url':'https://www.kaggle.com/competitions/h-and-m-personalized-fashion-recommendations/data',
        'license':'competition rules; non-commercial/academic; original files not redistributed',
        'customers':len(chosen),'seed':seed,'sampling':'hash-ranked customers, complete original observation period',
        'missing_images':missing,'unit':'original H&M normalized price units, not an inferred currency',
        'frequency':'unique purchase-day proxy (no order_id in official schema)'},indent=2),encoding='utf-8')
    return dest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    demo = sub.add_parser('fixture')
    demo.add_argument('--output', default='data/synthetic')
    hm = sub.add_parser('hm')
    hm.add_argument('--source', required=True)
    hm.add_argument('--output', default='data/hm')
    hm.add_argument('--customers', type=int, default=200)
    hm.add_argument('--seed', type=int, default=42)
    args = parser.parse_args()
    result = synthetic_fixture(args.output) if args.command == 'fixture' else convert_hm(args.source,args.output,args.customers,args.seed)
    print(result)


if __name__ == '__main__':
    main()
