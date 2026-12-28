"""Vectorized product features, immutable sales ledger, tie-safe RFM."""
from pathlib import Path
import ast
import numpy as np
import pandas as pd
from matplotlib.image import imread


def normalize_image(array, size=(32, 32)):
    a = np.asarray(array)
    if a.dtype.kind not in 'uif' or not np.isfinite(a).all():
        raise ValueError('image must contain finite numeric pixels')
    if a.ndim == 2:
        a = np.repeat(a[..., None], 3, axis=2)
    if a.ndim != 3 or a.shape[2] not in (1, 3, 4) or min(a.shape[:2]) == 0:
        raise ValueError('image must be nonempty HWC/grayscale')
    if a.shape[2] == 1:
        a = np.repeat(a, 3, axis=2)
    integer_pixels = a.dtype.kind in 'ui'
    a = a.astype(float)
    if a.min() < 0 or a.max() > 255:
        raise ValueError('pixel range must be [0,1] or [0,255]')
    if integer_pixels or a.max() > 1:
        a /= 255.
    if a.shape[2] == 4:
        a = a[..., :3] * a[..., 3:] + (1 - a[..., 3:])
    rows = np.linspace(0, a.shape[0]-1, size[0]).astype(int)
    cols = np.linspace(0, a.shape[1]-1, size[1]).astype(int)
    return a[rows[:, None], cols[None, :], :]


def parse_array(text):
    """Safe nested-list format, never eval or object-array loading."""
    return np.asarray(ast.literal_eval(text), dtype=float)


def image_statistics(batch):
    a = np.asarray(batch, dtype=float)
    if a.ndim != 4 or not np.isfinite(a).all():
        raise ValueError('expected finite (N,H,W,C)')
    return a.mean(axis=(1, 2, 3)), a.std(axis=(1, 2, 3))


def rank_score(series, reverse=False):
    # Average ranks ensure equal observations receive identical scores.
    percentile = series.rank(method='average', pct=True, ascending=not reverse)
    return np.ceil(percentile * 5).clip(1, 5).astype(int)


def assign_segments(rfm):
    conditions = [
        (rfm[['R_score', 'F_score', 'M_score']] >= 4).all(axis=1),
        (rfm.R_score >= 4) & (rfm.F == 1),
        rfm.R_score <= 2,
        rfm.F_score >= 3,
    ]
    return np.select(conditions, ['VIP', 'New', 'At risk', 'Loyal'], default='Other')


class DataAnalyzer:
    def __init__(self, data_dir='data'):
        self.data_dir = Path(data_dir)
        self.quality = {}

    def load_data(self):
        p = pd.read_csv(self.data_dir/'products.csv', dtype={'product_id': 'string', 'image_key': 'string'})
        t = pd.read_csv(self.data_dir/'transactions.csv', dtype={'customer_id': 'string', 'product_id': 'string', 'order_id': 'string'})
        required_p = {'product_id', 'product_name', 'category', 'image_key'}
        required_t = {'customer_id', 'product_id', 'order_date'}
        if not required_p.issubset(p) or not required_t.issubset(t):
            raise ValueError('missing required product/transaction columns')
        if p.product_id.isna().any() or p.product_id.duplicated().any():
            raise ValueError('product_id must be nonnull and unique (many-to-one contract)')
        if p.image_key.dropna().duplicated().any():
            raise ValueError('each image_key must map to one product')
        self.raw_products, self.raw_transactions = p.copy(deep=True), t.copy(deep=True)
        dates = pd.to_datetime(t.order_date, errors='coerce', format='ISO8601')
        if 'amount' not in t:
            if not {'price', 'qty'}.issubset(t):
                raise ValueError('transactions require amount or price and qty')
            t['amount'] = pd.to_numeric(t.price, errors='coerce') * pd.to_numeric(t.qty, errors='coerce')
        t['amount'] = pd.to_numeric(t.amount, errors='coerce')
        invalid = t.customer_id.isna() | t.product_id.isna() | dates.isna() | ~np.isfinite(t.amount)
        self.quality = {'raw_rows': len(t), 'invalid_date_rows': int(dates.isna().sum()),
                        'rejected_rows': int(invalid.sum()), 'duplicate_rows_preserved': int(t.duplicated().sum()),
                        'negative_amount_rows': int((t.amount < 0).sum())}
        self.rejected = t.loc[invalid].copy()
        t = t.loc[~invalid].copy()
        t['order_date'] = dates.loc[~invalid]
        if t.empty:
            raise ValueError('no valid transactions')
        # Price is a product-level feature. Original transaction amounts never use imputation.
        if 'price' not in p:
            source = pd.to_numeric(t['price'], errors='coerce') if 'price' in t else t.amount
            prices = source.groupby(t.product_id).median()
            p['price'] = p.product_id.map(prices)
        else:
            p['price'] = pd.to_numeric(p.price, errors='coerce')
        if 'price' in t:
            t = t.rename(columns={'price': 'transaction_price'})
        joined = t.merge(p, on='product_id', how='left', validate='many_to_one', indicator=True)
        unmatched = joined._merge != 'both'
        self.quality['unmatched_product_rows'] = int(unmatched.sum())
        if unmatched.any():
            raise ValueError(f'{unmatched.sum()} transactions have no matching product')
        joined = joined.drop(columns='_merge')
        if len(joined) != len(t) or not np.isclose(joined.amount.sum(), t.amount.sum()):
            raise AssertionError('join changed ledger rows or amount')
        self.products, self.transactions, self.data = p, t, joined
        self.quality.update(valid_rows=len(t), joined_columns=len(joined.columns),
                            ledger_amount=float(t.amount.sum()), unique_customers=int(t.customer_id.nunique()))
        return self.data

    def handle_missing_values(self, strategy='group_median', group_col='category', column='price'):
        if strategy != 'group_median' or column in ('customer_id', 'amount'):
            raise ValueError('only group_median on a non-ledger numeric feature is allowed')
        values = pd.to_numeric(self.products[column], errors='coerce').replace([np.inf, -np.inf], np.nan)
        if values.dropna().empty:
            raise ValueError('global median is missing')
        global_median = values.median()
        if not np.isfinite(global_median):
            raise ValueError('global median is missing')
        medians = self.products.assign(**{column: values}).groupby(group_col, dropna=False)[column].transform('median')
        self.quality['imputed_'+column] = int(values.isna().sum())
        self.products[column] = values.fillna(medians).fillna(global_median)
        self.data[column] = self.data.product_id.map(self.products.set_index('product_id')[column])
        return self.data

    def add_features(self):
        array_file = self.data_dir/'images.npy'
        if array_file.exists():
            arrays = np.load(array_file, allow_pickle=False)
            keys = pd.read_csv(self.data_dir/'keys.csv', dtype={'image_key': 'string'})
            if len(keys) != len(arrays) or keys.image_key.isna().any() or keys.image_key.duplicated().any():
                raise ValueError('image key/array cardinality mismatch or duplicate')
            # Loop is confined to image normalization/I/O, not per-image statistics.
            batch = np.stack([normalize_image(a) for a in arrays])
            available = keys.image_key
        else:
            found = []
            arrays = []
            for key in self.products.image_key.dropna().unique():
                path = (self.data_dir/'images'/key).resolve()
                if not path.is_relative_to((self.data_dir/'images').resolve()):
                    raise ValueError('image path escapes images directory')
                if path.is_file():
                    arrays.append(normalize_image(imread(path)))
                    found.append(key)
            available = pd.Series(found, dtype='string')
            batch = np.stack(arrays) if arrays else np.empty((0, 32, 32, 3))
        means, stds = image_statistics(batch)
        mapping = pd.DataFrame({'image_key': available, 'image_mean': means, 'image_std': stds}).set_index('image_key')
        for column in ['image_mean', 'image_std']:
            self.products[column] = self.products.image_key.map(mapping[column])
            self.data[column] = self.data.product_id.map(self.products.set_index('product_id')[column])
        self.products['name_length'] = self.products.product_name.str.len()
        self.data['name_length'] = self.data.product_name.str.len()
        self.quality['missing_product_images'] = int(self.products.image_mean.isna().sum())
        return self.data

    def detect_outliers(self, column, threshold=1.5, *, level='products'):
        if not np.isfinite(threshold) or threshold < 0:
            raise ValueError('threshold must be finite and nonnegative')
        if level not in ('products', 'transactions'):
            raise ValueError('choose products or transactions')
        values = (self.products if level == 'products' else self.transactions)[column]
        q1, q3 = values.quantile([.25, .75])
        iqr = q3-q1
        self.outlier_bounds = (float(q1-threshold*iqr), float(q3+threshold*iqr))
        return (values < self.outlier_bounds[0]) | (values > self.outlier_bounds[1])

    def calculate_rfm(self, customer_col='customer_id', date_col='order_date', amount_col='amount', as_of=None):
        t = self.transactions.copy(deep=True)
        # The cutoff and recency metric are defined in calendar days.
        t[date_col] = t[date_col].dt.normalize()
        reference = pd.Timestamp(as_of).normalize() if as_of is not None else t[date_col].max()
        t = t.loc[t[date_col] <= reference]
        if t.empty:
            raise ValueError('no transactions on or before as_of')
        purchases = t.loc[t[amount_col] > 0]
        if purchases.empty:
            raise ValueError('no positive purchases for R/F')
        if 'order_id' in purchases and purchases.order_id.notna().all():
            frequency = purchases.groupby(customer_col).order_id.nunique()
            frequency_basis = 'unique order_id among positive purchases'
        else:
            frequency = purchases.assign(_day=purchases[date_col].dt.normalize()).groupby(customer_col)._day.nunique()
            frequency_basis = 'unique purchase dates proxy; same-day reorders cannot be distinguished'
        totals = t.groupby(customer_col)[amount_col].sum()
        last = purchases.groupby(customer_col)[date_col].max()
        # Refund-only accounts lack a last purchase in this window. Keep amounts in a separate ledger.
        orphan = totals.index.difference(last.index)
        rfm = pd.DataFrame({'R': (reference-last).dt.days, 'F': frequency, 'M': totals.reindex(last.index)})
        rfm['R_score'] = rank_score(rfm.R, reverse=True)
        rfm['F_score'] = rank_score(rfm.F)
        rfm['M_score'] = rank_score(rfm.M)
        rfm['segment'] = assign_segments(rfm)
        segments = rfm.groupby('segment').agg(customers=('M','size'), mean_R=('R','mean'), mean_F=('F','mean'),
                                            mean_M=('M','mean'), revenue=('M','sum'))
        segments['revenue_share'] = segments.revenue / rfm.M.sum() if rfm.M.sum() else np.nan
        reconciled = segments.revenue.sum() + totals.loc[orphan].sum()
        if (segments.customers.sum() + len(orphan) != t[customer_col].nunique() or
                not np.isclose(reconciled, t[amount_col].sum(), rtol=1e-12, atol=1e-8)):
            raise AssertionError('segment reconciliation failed')
        self.quality.update(as_of=str(reference), frequency_basis=frequency_basis,
                            refund_only_customers=len(orphan), refund_only_amount=float(totals.loc[orphan].sum()),
                            rfm_amount=float(rfm.M.sum()), rfm_customers=len(rfm), segment_count=len(segments))
        self.rfm, self.segments = rfm, segments
        return rfm

    def summarize_products(self, columns=('price', 'image_mean', 'image_std', 'name_length')):
        """Return product-level descriptive statistics and pairwise Pearson correlations.

        Each product version contributes once, regardless of the number of orders.
        The image mean estimate is deliberately excluded from the default columns.
        """
        frame = self.products.loc[:, list(columns)]
        return frame.describe(percentiles=[.25, .5, .75]), frame.corr(method='pearson')
