"""Tests 1-5 of 30: the before/after comparison script.

What is tested: results/comparison/compare_before_after.py, which turns two
benchmark summaries (a "before" run and an "after" run) into percentage
changes. These tests make sure it calculates changes correctly and refuses
comparisons that would be misleading.

Run:  python -m pytest -v tests
(The other 25 tests are in tests/test_project.py.)
"""
import copy, importlib.util, json, pathlib, unittest
ROOT=pathlib.Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('compare',ROOT/'results/comparison/compare_before_after.py'); m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
class ComparisonTests(unittest.TestCase):
    def fixture(self):
        # A small fake benchmark summary: 3 runs at 90/100/110 TPS, 8 clients, one query Q1 at 10 ms.
        return {'label':'test','workload_mode':'custom_orders','parameters':{'clients':8},'runs_completed':3,'aggregate_metrics':{'tps_mean':100,'temp_bytes_mean':0},'custom_query_summary':{'Q1':{'mean_exec_ms':10}},'per_run':[{'pgbench':{'tps':v}} for v in (90,100,110)]}

    def test_delta_and_missing(self):
        """Test 1. Percentage change is correct (100 -> 125 TPS = +25%), the spread
        across runs is reported (SD 10), a change from 0 has no % (not divide-by-zero),
        and a query missing from the "after" run is flagged as missing, not crashed on."""
        b=self.fixture();a=copy.deepcopy(b);a['aggregate_metrics']['tps_mean']=125;a['aggregate_metrics']['temp_bytes_mean']=100;a['custom_query_summary']={}
        r=m.build_comparison(b,a);self.assertEqual(r['aggregate_comparison'][0]['delta_pct'],25);self.assertEqual(r['aggregate_comparison'][0]['before_stddev'],10);self.assertIsNone(r['aggregate_comparison'][-1]['delta_pct']);self.assertEqual(r['query_comparison'][0]['status'],'missing');self.assertIsNone(r['query_comparison'][0]['after_ms'])

    def test_incompatible(self):
        """Test 2. Refuses to compare runs made with different settings
        (8 vs 10 clients), because the difference would not be caused by the fix."""
        b=self.fixture();a=copy.deepcopy(b);a['parameters']['clients']=10
        with self.assertRaises(ValueError):m.build_comparison(b,a)

    def test_too_few(self):
        """Test 3. Refuses to compare when a side has fewer than 3 runs,
        the minimum the project's measurement protocol requires."""
        b=self.fixture();a=copy.deepcopy(b);a['runs_completed']=2
        with self.assertRaises(ValueError):m.build_comparison(b,a)

    def test_equal(self):
        """Test 4. Identical before/after results are reported as 'unchanged'."""
        b=self.fixture();r=m.build_comparison(b,copy.deepcopy(b));self.assertEqual(r['aggregate_comparison'][0]['status'],'unchanged')

    def test_context(self):
        """Test 5. Metrics whose direction is not simply good or bad (e.g. buffer
        blocks) are labelled 'context-dependent' instead of improved/worse."""
        self.assertEqual(m.metric_row('blocks','blocks','context',10,20)['status'],'context-dependent')
if __name__=='__main__':unittest.main()
