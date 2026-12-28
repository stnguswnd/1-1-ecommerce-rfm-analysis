"""Build an isolated USD-only internet sales sample from Microsoft's AdventureWorksDW."""
import argparse
import csv
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
from urllib.request import urlopen

import pandas as pd


REV = '7f0630c531f83af7b78e371e55401c71b2c0de9c'
BASE = (f'https://raw.githubusercontent.com/microsoft/sql-server-samples/{REV}/'
        'samples/databases/adventure-works/data-warehouse-install-script/')
HASHES = {
    'DimProduct': '8e06a201098caef67bf6e38a93042738329d9fba5dac0f3dedb3dffbdac5c4f5',
    'DimProductCategory': '1caaa9b3d7fcc7f238b1216115a502caaad5b9ca9ca035df098db515393c069d',
    'DimProductSubcategory': '4496a2e75fc0279f80acb8b68a8a4e68f88b24271973f4a457e30e1a96cc1f90',
    'DimCurrency': '9ff911e2d0447204806722e736d74e9686faad7c68b9fe896446ed83264239f6',
    'FactInternetSales': '0f87171a41f56a40d7f5f6261286e3dde83c88178fff5d55a36636e6150ed3be',
}
# DimProduct ProductKey=1 is the "No Image Available" GIF in this release.
PLACEHOLDER = 'f304005422457a5967287ad82c2e64909093ef5f2fc7e1e41a2d465213e0b969'


def read_table(cache, name, columns):
    """Column indices follow Microsoft's instawdbdw.sql. Verify even cached input."""
    path = cache / (name + '.csv')
    if path.exists():
        raw = path.read_bytes()
    else:
        with urlopen(BASE + path.name, timeout=60) as response:
            raw = response.read()
    if hashlib.sha256(raw).hexdigest() != HASHES[name]:
        raise ValueError(f'{name} failed SHA-256 verification')
    if not path.exists():
        path.write_bytes(raw)
    frame = pd.read_csv(path, sep='|', header=None, quoting=csv.QUOTE_NONE,
                        usecols=list(columns), dtype='string')
    return frame.rename(columns=columns)


def usd_customers(sales, usd_key):
    """Select all rows of customers who only used USD, never truncate an order history."""
    other = sales.currency_key.ne(usd_key).fillna(True)
    return sales.loc[~sales.customer_id.isin(sales.loc[other, 'customer_id'])].copy()


def prepare(cache, output):
    cache, output = Path(cache), Path(output)
    if output.exists() and any(output.iterdir()):
        raise FileExistsError('choose an empty output directory to preserve existing data')
    cache.mkdir(parents=True, exist_ok=True)
    currencies = read_table(cache, 'DimCurrency', {0:'key', 1:'code'})
    categories = read_table(cache, 'DimProductCategory', {0:'category_key', 2:'category'})
    sub = read_table(cache, 'DimProductSubcategory', {0:'subcategory_key', 2:'subcategory', 5:'category_key'})
    products = read_table(cache, 'DimProduct', {
        0:'product_id', 1:'sku', 2:'subcategory_key', 5:'product_name', 13:'price',
        23:'photo', 33:'version_start'})
    sales = read_table(cache, 'FactInternetSales', {
        0:'product_id', 4:'customer_id', 6:'currency_key', 8:'order_id', 9:'line_id',
        11:'qty', 12:'price', 18:'amount', 23:'order_date'})
    t = usd_customers(sales, currencies.loc[currencies.code == 'USD', 'key'].item())
    if t.duplicated(['order_id', 'line_id']).any() or t.isna().any().any():
        raise ValueError('missing field or duplicate sales line')
    t = t.drop(columns='currency_key').assign(currency='USD')
    p = products.loc[products.product_id.isin(t.product_id)].copy()
    p = p.merge(sub, on='subcategory_key', how='left', validate='many_to_one')
    p = p.merge(categories, on='category_key', how='left', validate='many_to_one')
    if (p.product_id.duplicated().any() or not p.product_id.str.isdecimal().all()
            or set(p.product_id) != set(t.product_id) or p.category.isna().any()):
        raise ValueError('invalid product keys or category mapping')
    images = output / 'images'
    images.mkdir(parents=True, exist_ok=True)
    photos = set()
    p['image_key'] = pd.Series(pd.NA, index=p.index, dtype='string')
    for index, encoded in p.photo.dropna().items():
        data = bytes.fromhex(encoded)
        digest = hashlib.sha256(data).hexdigest()
        if digest == PLACEHOLDER:
            continue
        photos.add(digest)
        name = p.at[index, 'product_id'] + '.gif'
        (images/name).write_bytes(data)
        p.at[index, 'image_key'] = name
    p.drop(columns=['photo', 'subcategory_key', 'category_key']).to_csv(output/'products.csv', index=False)
    t.to_csv(output/'transactions.csv', index=False)
    manifest = dict(kind='public_sample', source='Microsoft AdventureWorksDW', url=BASE,
                    license=f'https://github.com/microsoft/sql-server-samples/blob/{REV}/license.txt',
                    sha256=HASHES, prepared_utc=datetime.now(timezone.utc).isoformat(), unit='USD',
                    selection='All purchase histories exclusively in USD. No random sampling.',
                    source_rows=len(sales), selected_rows=len(t), customers=t.customer_id.nunique(),
                    products=len(p), unique_skus=p.sku.nunique(), unique_photos=len(photos),
                    missing_images=int(p.image_key.isna().sum()), placeholder_sha256=PLACEHOLDER)
    (output/'manifest.json').write_text(json.dumps(manifest, indent=2)+'\n', encoding='utf8')
    return manifest


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cache', default='local/adventureworks')
    parser.add_argument('--output', default='data/aw')
    args = parser.parse_args()
    print(json.dumps(prepare(args.cache, args.output), indent=2))
