import json
from pathlib import Path
import tempfile
import unittest
import numpy as np
import pandas as pd
from pandas.testing import assert_frame_equal
from src.pipeline import DataAnalyzer, normalize_image, image_statistics, rank_score, assign_segments, parse_array
from src.prepare import synthetic_fixture, convert_hm
from src.adventureworks import usd_customers, prepare, read_table
from src.run import run


class PipelineTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.root=synthetic_fixture(Path(self.temp.name)/'fixture')
        self.a=DataAnalyzer(self.root)
        self.a.load_data()

    def tearDown(self):
        self.temp.cleanup()

    def test_join_cardinality_and_leading_zero(self):
        self.assertEqual(len(self.a.data),len(self.a.transactions))
        self.assertAlmostEqual(self.a.data.amount.sum(),self.a.transactions.amount.sum())
        self.assertEqual(self.a.products.product_id.iloc[0],'00000')

    def test_duplicate_product_detected(self):
        p=pd.read_csv(self.root/'products.csv')
        pd.concat([p,p.iloc[[0]]]).to_csv(self.root/'products.csv',index=False)
        with self.assertRaisesRegex(ValueError,'unique'):
            DataAnalyzer(self.root).load_data()

    def test_unmatched_product_detected(self):
        t=pd.read_csv(self.root/'transactions.csv',dtype={'product_id':str})
        t.loc[0,'product_id']='unknown'
        t.to_csv(self.root/'transactions.csv',index=False)
        with self.assertRaisesRegex(ValueError,'no matching'):
            DataAnalyzer(self.root).load_data()

    def test_invalid_dates_customer_and_amount_quarantined(self):
        t=pd.read_csv(self.root/'transactions.csv',dtype=str)
        t.loc[0,'order_date']='bad'; t.loc[1,'customer_id']=None; t.loc[2,'amount']='NaN'
        t.to_csv(self.root/'transactions.csv',index=False)
        a=DataAnalyzer(self.root); a.load_data()
        self.assertEqual(a.quality['rejected_rows'],3)
        self.assertEqual(a.quality['invalid_date_rows'],1)

    def test_raw_data_unchanged_and_idempotent(self):
        originals=(self.a.raw_products.copy(),self.a.raw_transactions.copy())
        self.a.handle_missing_values(); self.a.add_features(); first=self.a.data.copy()
        self.a.handle_missing_values(); self.a.add_features()
        assert_frame_equal(first,self.a.data)
        assert_frame_equal(originals[0],self.a.raw_products)
        assert_frame_equal(originals[1],self.a.raw_transactions)

    def test_all_missing_group_global_fallback(self):
        self.a.products.loc[self.a.products.category=='Group0','price']=np.nan
        global_median=self.a.products.price.median()
        self.a.handle_missing_values()
        self.assertTrue((self.a.products.loc[self.a.products.category=='Group0','price']==global_median).all())

    def test_all_missing_global_rejected(self):
        self.a.products['price']=np.nan
        with self.assertRaisesRegex(ValueError,'global median'):
            self.a.handle_missing_values()

    def test_ledger_cannot_be_imputed(self):
        with self.assertRaises(ValueError):
            self.a.handle_missing_values(column='amount')

    def test_iqr_exact_boundaries(self):
        self.a.products=pd.DataFrame({'price':[-21,-20,10,10,20,30,30,60,61]})
        mask=self.a.detect_outliers('price')
        self.assertEqual(self.a.outlier_bounds,(-20.,60.))
        self.assertEqual(list(self.a.products.loc[mask,'price']),[-21,61])

    def test_zero_iqr(self):
        self.a.products=pd.DataFrame({'price':[4,4,4,4,4,8]})
        self.assertEqual(self.a.detect_outliers('price').sum(),1)

    def test_order_frequency_same_day_and_multi_item(self):
        self.a.transactions=pd.DataFrame({'customer_id':['001']*4,'order_id':['a','a','b','c'],
            'order_date':pd.to_datetime(['2025-01-01']*3+['2025-01-02']), 'amount':[10.,20.,30.,40.]})
        r=self.a.calculate_rfm(as_of='2025-01-01')
        self.assertEqual(r.loc['001','F'],2); self.assertEqual(r.loc['001','R'],0); self.assertEqual(r.loc['001','M'],60)

    def test_refund_net_amount_not_purchase_frequency(self):
        self.a.transactions=pd.DataFrame({'customer_id':['001']*3,'order_id':['a','b','refund'],
            'order_date':pd.to_datetime(['2025-01-01','2025-01-02','2025-01-03']),'amount':[10.,20.,-5.]})
        r=self.a.calculate_rfm()
        self.assertEqual(r.loc['001','M'],25); self.assertEqual(r.loc['001','F'],2); self.assertEqual(r.loc['001','R'],1)

    def test_frequency_proxy_same_day(self):
        self.a.transactions=self.a.transactions.drop(columns='order_id')
        self.a.calculate_rfm()
        self.assertIn('proxy',self.a.quality['frequency_basis'])

    def test_tie_score_and_reverse_r(self):
        values=pd.Series([1,1,3,7,7])
        normal=rank_score(values); reverse=rank_score(values,reverse=True)
        self.assertEqual(normal[0],normal[1]); self.assertEqual(normal[3],normal[4])
        self.assertGreater(reverse[0],reverse[3])

    def test_vip_priority_and_single_assignment(self):
        r=pd.DataFrame({'R_score':[5,5,1,3,3],'F_score':[5,1,5,4,1],'M_score':[5,1,5,3,1],'F':[8,1,6,4,2]})
        self.assertEqual(list(assign_segments(r)),['VIP','New','At risk','Loyal','Other'])

    def test_segments_reconcile_and_four_groups(self):
        r=self.a.calculate_rfm()
        self.assertGreaterEqual(len(self.a.segments),4)
        self.assertEqual(self.a.segments.customers.sum(),self.a.transactions.customer_id.nunique())
        self.assertAlmostEqual(self.a.segments.revenue.sum(),self.a.transactions.amount.sum())
        self.assertEqual(len(r),len(r.index.unique()))

    def test_synthetic_guard(self):
        with self.assertRaisesRegex(ValueError,'synthetic'):
            run(self.root,Path(self.temp.name)/'reports',Path(self.temp.name)/'figures')

    def test_missing_image_is_reported(self):
        p=pd.read_csv(self.root/'products.csv',dtype=str); p.loc[0,'image_key']='absent'
        p.to_csv(self.root/'products.csv',index=False)
        a=DataAnalyzer(self.root); a.load_data(); a.add_features()
        self.assertEqual(a.quality['missing_product_images'],1)

    def test_image_key_cardinality_rejected(self):
        keys=pd.read_csv(self.root/'keys.csv',dtype=str); keys.loc[1,'image_key']=keys.loc[0,'image_key']
        keys.to_csv(self.root/'keys.csv',index=False)
        with self.assertRaises(ValueError):
            self.a.add_features()

    def test_hm_converter_preserves_complete_customer_histories(self):
        source=Path(self.temp.name)/'hm'; source.mkdir()
        pd.DataFrame({'article_id':['001','002'],'prod_name':['A','B'],'product_type_name':['shirt','skirt']}).to_csv(source/'articles.csv',index=False)
        t=pd.DataFrame({'customer_id':['a','b','a','c','a','b'],'article_id':['001']*6,
                        't_dat':['2020-01-01','2020-02-01','2020-03-01','2020-04-01','2020-05-01','2020-06-01'],
                        'price':[.1,.2,.3,.4,.5,.6]})
        t.to_csv(source/'transactions_train.csv',index=False)
        dest=convert_hm(source,Path(self.temp.name)/'converted',customer_count=2,seed=42)
        converted=pd.read_csv(dest/'transactions.csv',dtype={'product_id':str})
        for customer in converted.customer_id.unique():
            self.assertEqual(len(converted.loc[converted.customer_id==customer]),len(t.loc[t.customer_id==customer]))
        self.assertTrue(converted.product_id.str.startswith('0').all())
        self.assertEqual(converted.customer_id.nunique(),2)
        with self.assertRaises(FileExistsError): convert_hm(source,dest,2,42)

    def test_sample_currency_selection_keeps_entire_histories(self):
        t=pd.DataFrame({'customer_id':list('aabbcc'), 'currency_key':['100','100','100','6','100',None]})
        self.assertEqual(usd_customers(t,'100').customer_id.tolist(),['a','a'])

    def test_sample_cache_mismatch_and_output_collision(self):
        (self.root/'DimProduct.csv').write_bytes(b'unexpected')
        with self.assertRaisesRegex(ValueError,'SHA-256'):
            read_table(self.root,'DimProduct',{0:'product_id'})
        with self.assertRaises(FileExistsError):
            prepare(self.root,self.root)

    def test_image_estimate_does_not_overwrite_measurement(self):
        self.a.add_features()
        p=self.a.products
        p.loc[0,'image_mean']=np.nan
        p['image_mean_estimate']=p.image_mean
        self.a.handle_missing_values(column='image_mean_estimate')
        self.assertTrue(pd.isna(p.loc[0,'image_mean']))
        self.assertEqual(p.loc[0,'image_mean_estimate'],p.loc[p.category=='Group0','image_mean'].median())

    def test_calendar_day_cutoff_and_refund_only_account(self):
        self.a.transactions=pd.DataFrame({'customer_id':['a','b','b','c'],'order_id':['x','y','z',None],
            'order_date':pd.to_datetime(['2025-01-01 23:30','2025-01-02 01:20','2025-01-02 10:20','2025-01-02 12:00']),
            'amount':[11,13,17,-3]})
        r=self.a.calculate_rfm(as_of='2025-01-02')
        self.assertEqual(r.loc['a','R'],1)
        self.assertEqual(r.loc['b','F'],2)
        self.assertEqual(self.a.quality['refund_only_amount'],-3)
        self.assertEqual(self.a.quality['rfm_amount'],41)

    def test_line_iqr_and_invalid_threshold(self):
        self.a.transactions=pd.DataFrame({'amount':[2,2,2,2,100]})
        self.assertEqual(self.a.detect_outliers('amount',level='transactions').sum(),1)
        self.assertEqual(self.a.transactions.amount.sum(),108)
        with self.assertRaises(ValueError): self.a.detect_outliers('price',np.nan)

    def test_unavailable_photos_cannot_pass(self):
        (self.root/'images.npy').unlink()
        with self.assertRaisesRegex(ValueError, 'photos'):
            run(self.root,self.root/'results',self.root/'figures',allow_synthetic=True)

    def test_product_summary_excludes_sales_weights_and_imputed_photos(self):
        self.a.handle_missing_values()
        self.a.add_features()
        p = self.a.products
        p.loc[0, 'image_mean'] = np.nan
        p['image_mean_estimate'] = p.image_mean.fillna(0)
        stats, corr = self.a.summarize_products()
        self.assertEqual(stats.loc['count','price'], len(p))
        self.assertEqual(stats.loc['count','image_mean'], len(p)-1)
        self.assertEqual(stats.loc['50%','price'], p.price.median())
        self.assertNotIn('image_mean_estimate', corr)
        self.assertAlmostEqual(corr.loc['price','image_mean'], p.price.corr(p.image_mean))


class ImageTests(unittest.TestCase):
    def test_zero_one_mean_std(self):
        means,stds=image_statistics(np.stack([np.zeros((3,4,3)),np.ones((3,4,3))]))
        np.testing.assert_array_equal(means,[0,1]); np.testing.assert_array_equal(stds,[0,0])

    def test_permutation_does_not_measure_sharpness(self):
        a=np.arange(48).reshape(1,4,4,3)/48
        b=a.flatten()[::-1].reshape(a.shape)
        np.testing.assert_allclose(image_statistics(a),image_statistics(b))

    def test_uint8_one_is_not_full_white(self):
        np.testing.assert_allclose(normalize_image(np.ones((2,3),dtype=np.uint8)),1/255)

    def test_grayscale_rgba_and_resize(self):
        self.assertEqual(normalize_image(np.ones((2,4))).shape,(32,32,3))
        rgba=np.zeros((3,2,4)); rgba[...,0]=1; rgba[...,3]=.5
        np.testing.assert_allclose(normalize_image(rgba)[0,0],[1,.5,.5])

    def test_invalid_image_and_safe_parser(self):
        for a in (np.array([1,2]),np.array([[[np.nan]]]),np.zeros((2,2,2))):
            with self.assertRaises(ValueError): normalize_image(a)
        np.testing.assert_array_equal(parse_array('[[0,1],[1,0]]'),[[0,1],[1,0]])
        with self.assertRaises((ValueError,SyntaxError)):
            parse_array('__import__("os").getcwd()')


if __name__=='__main__': unittest.main()
