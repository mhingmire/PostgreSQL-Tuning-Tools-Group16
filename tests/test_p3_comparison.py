import copy, importlib.util, json, pathlib, unittest
ROOT=pathlib.Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('compare',ROOT/'results/comparison/compare_before_after.py'); m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
class ComparisonTests(unittest.TestCase):
    def fixture(self):
        return {'label':'test','workload_mode':'custom_orders','parameters':{'clients':8},'runs_completed':3,'aggregate_metrics':{'tps_mean':100,'temp_bytes_mean':0},'custom_query_summary':{'Q1':{'mean_exec_ms':10}},'per_run':[{'pgbench':{'tps':v}} for v in (90,100,110)]}
    def test_delta_and_missing(self):
        b=self.fixture();a=copy.deepcopy(b);a['aggregate_metrics']['tps_mean']=125;a['aggregate_metrics']['temp_bytes_mean']=100;a['custom_query_summary']={}
        r=m.build_comparison(b,a);self.assertEqual(r['aggregate_comparison'][0]['delta_pct'],25);self.assertEqual(r['aggregate_comparison'][0]['before_stddev'],10);self.assertIsNone(r['aggregate_comparison'][-1]['delta_pct']);self.assertEqual(r['query_comparison'][0]['status'],'missing');self.assertIsNone(r['query_comparison'][0]['after_ms'])
    def test_incompatible(self):
        b=self.fixture();a=copy.deepcopy(b);a['parameters']['clients']=10
        with self.assertRaises(ValueError):m.build_comparison(b,a)
    def test_too_few(self):
        b=self.fixture();a=copy.deepcopy(b);a['runs_completed']=2
        with self.assertRaises(ValueError):m.build_comparison(b,a)
    def test_equal(self):
        b=self.fixture();r=m.build_comparison(b,copy.deepcopy(b));self.assertEqual(r['aggregate_comparison'][0]['status'],'unchanged')
    def test_context(self):
        self.assertEqual(m.metric_row('blocks','blocks','context',10,20)['status'],'context-dependent')
if __name__=='__main__':unittest.main()
