import json,tempfile,unittest
from pathlib import Path
from unittest.mock import patch,MagicMock
from evaluation_ui import normalize,aggregate
from experiment_metrics import usage_fields,estimate_cost,redact

@patch('visitor_workspace.is_temporary',new=lambda:False)
class LayoutMetrics(unittest.TestCase):
    def test_real_results(self):
        rows=json.loads(Path('evaluation_results.json').read_text(encoding='utf-8'))
        self.assertEqual(len(rows),252)
        df=normalize(rows); summary=aggregate(df)
        self.assertEqual(len(summary),3)
        self.assertTrue(summary['召回率（%）'].between(0,100).all())
        subset=df[(df['mode']=='vector')&(df['size']==200)&(df['k']==2)]
        self.assertEqual(len(subset),21)
    def test_missing_usage(self):
        self.assertTrue(all(v is None for v in usage_fields({}).values()))
        fields=usage_fields({'prompt_tokens':100,'completion_tokens':30,'completion_tokens_details':{'reasoning_tokens':12},'prompt_cache_hit_tokens':40})
        self.assertEqual(fields['reasoning_tokens'],12)
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'price.json'
            self.assertIsNone(estimate_cost('test',fields,p)['estimated_cost'])
            p.write_text(json.dumps({'test':{'verified':True,'source':'https://example.com','currency':'USD','valid_from':'2020-01-01','valid_until':'2099-01-01','input_cached_per_million':1,'input_uncached_per_million':2,'output_per_million':3}}))
            self.assertAlmostEqual(estimate_cost('test',fields,p)['estimated_cost'],0.00025)
    def test_export_redaction(self):
        with patch.dict('os.environ',{'DEEPSEEK_API_KEY':'test-secret'}):
            self.assertNotIn('test-secret',json.dumps(redact({'question':'test-secret'})))
    def test_four_pages(self):
        import streamlit as st
        st.cache_resource.clear()
        self.addCleanup(st.cache_resource.clear)
        from streamlit.testing.v1 import AppTest
        store=MagicMock(); store.c.get.return_value={'metadatas':[]}
        with patch.dict('os.environ',{'KNOWLEDGEPILOT_PRIVATE_MODE':'false','KP_DEVELOPER':'true'}),patch('core.Store',return_value=store),patch('knowledge.Catalog') as fixture:
            fixture.return_value.bases.return_value=[dict(id='a',name='测试库',status='ready')]
            fixture.return_value.scope.return_value.catalog.base.return_value={'name':'测试库'}
            app=AppTest.from_file('app.py').run(timeout=30)
            for page in ['检索调试','失败案例','评测记录','评测实验']:
                app.sidebar.radio[0].set_value(page).run()
                self.assertEqual(len(app.exception),0,page)
            self.assertEqual(len(app.dataframe),1)

if __name__=='__main__': unittest.main()
