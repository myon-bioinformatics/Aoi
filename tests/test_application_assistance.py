"""Synthetic inputs only, exact JPY ranges and public-source comparison."""
from copy import deepcopy
from pathlib import Path
import sys
import unittest

from aoi_paths import parse_toon, load_cli_args

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'research'))
from application_assistance import assess
from application_source_watch import fingerprint, compare_sources


def rule():
    text = (ROOT/'research/application_assistance.md').read_text(encoding='utf-8')
    return parse_toon(text.split('```toon\n',1)[1].split('\n```',1)[0])


def expense(paid=120000, benefit=0, eligible=True, status='confirmed'):
    return {'eligible':eligible,'paid_yen':paid,'reimbursement_yen':benefit,'reimbursement_status':status}


def answer(income=2000000, groups=None, **more):
    return {'tax_year':2026,'method':'ordinary','total_income_yen':income,
            'expense_groups':[expense()] if groups is None else groups,**more}


def g(receipt):
    row=receipt['worksheet']['G']; return row['minimum_yen'],row['maximum_yen']


class ApplicationAssistanceTests(unittest.TestCase):
    def test_official_threshold_and_cap(self):
        for income,paid,want in [(1500000,120000,45000),(2000000,120000,20000),
                                  (4000000,100000,0),(4000000,99999,0),(-50000,120000,120000),
                                  (0,5000000,2000000),(3000000,5000000,2000000)]:
            with self.subTest(income=income,paid=paid):
                out=assess(rule(),answer(income,[expense(paid)]))
                self.assertEqual(g(out),(want,want));self.assertEqual(out['status'],'calculated')
                self.assertEqual(out['applicability'],'positive-under-assumptions' if want else 'zero-under-assumptions')

    def test_excess_benefit_does_not_spill(self):
        out=assess(rule(),answer(1500000,[expense(90000,100000),expense(120000,0)]))
        self.assertEqual(g(out),(45000,45000));self.assertEqual(out['worksheet']['B']['min'],90000)
        self.assertEqual(out['worksheet']['C']['min'],120000)

    def test_range_bounds_and_unknown_income(self):
        for i,p,b,want in [({'min':1500000,'max':2000000},120000,0,(20000,45000)),
                          (1500000,{'min':100000,'max':120000},{'min':0,'max':20000},(5000,45000)),
                          (None,120000,0,(20000,120000))]:
            with self.subTest(income=i,paid=p,benefit=b):
                out=assess(rule(),answer(i,[expense(p,b)]));self.assertEqual(g(out),want)
                self.assertEqual(out['status'],'estimate')
        self.assertIn('total_income_yen',assess(rule(),answer(None))['missing'])
        self.assertEqual(assess(rule(),answer(None,[expense(None)]))['next_question']['path'],'expense_groups[0].paid_yen')

    def test_questionable_and_estimated_benefits(self):
        out=assess(rule(),answer(1500000,[expense(120000,None,status='unknown'),expense(100000,0)]))
        self.assertEqual(g(out),(25000,145000));self.assertIn('expense_groups[0].reimbursement_yen',out['missing'])
        out=assess(rule(),answer(1500000,[expense(120000,20000,status='estimated')]))
        self.assertEqual(g(out),(25000,25000));self.assertEqual(out['status'],'estimate')
        self.assertIn('benefit-estimated-recheck-when-final',out['notes'])

    def test_eligibility_and_conditional_calculation(self):
        out=assess(rule(),answer(1500000,[expense(120000,0,eligible=None)]));self.assertEqual(g(out),(0,45000))
        self.assertEqual(out['applicability'],'depends-on-range')
        out=assess(rule(),answer(1500000,[expense(120000,0,eligible=False)]));self.assertEqual(g(out),(0,0))
        out=assess(rule(),answer(1500000,method=None,tax_year=None));self.assertEqual(g(out),(45000,45000))
        self.assertEqual(out['status'],'estimate');self.assertIn('method',out['missing']);self.assertIn('tax_year',out['missing'])
        out=assess(rule(),answer(1500000,[expense(None)]));self.assertEqual(out['worksheet'],{});self.assertEqual(out['status'],'needs-information')

    def test_fractional_yen_does_not_guess_rounding(self):
        out=assess(rule(),answer(1500001));self.assertEqual(g(out),(44999,45000));self.assertEqual(out['worksheet']['G']['min'],'899999/20')
        self.assertIn('fractional-yen-confirm-official-rounding',out['notes'])

    def test_other_year_method_or_stale_rule_does_not_calculate(self):
        for a in [answer(tax_year=2025),answer(method='self-medication')]:
            self.assertEqual(assess(rule(),a)['status'],'unsupported');self.assertFalse(assess(rule(),a)['worksheet'])
        for state in ('changed','unavailable'):
            r=rule();r['source_state']=state;self.assertEqual(assess(r,answer())['status'],'source-needs-review')

    def test_invalid_or_private_identifiers_refused(self):
        cases=[answer(-1,[expense(-1)]),answer(groups=[expense(100,-1)]),answer(income=True),answer(income={'min':2,'max':1}),
               answer(groups=[expense(120000,0,eligible=1)]),answer(groups=[expense(100,0,status='nonsense')]),answer(name='not-needed')]
        for a in cases:
            with self.subTest(a=a):
                with self.assertRaises(ValueError):assess(rule(),a)

    def test_toon_roundtrip(self):
        codec=load_cli_args().load_vendored('application_assistance_test_toon',ROOT/'vendor/json_structure.py')
        for value in (rule(),assess(rule(),answer())):
            self.assertEqual(codec.parse_toon(codec.dump_toon(value)),value)
        self.assertEqual(len(rule()['inputs']),8);self.assertEqual([r['id'] for r in rule()['outputs']],list('ABCDEFG'))

    def test_source_watcher_ignores_outside_but_not_relevant_change(self):
        html=b'<body><div id="contents"><p>Rule X</p><a href="/form">Form</a><script>1</script></div><p>foot</p></body>'
        digest=fingerprint(html,'contents')
        r=rule();r['sources']=[{'id':'example','region':'contents','sha256':digest}]
        def status(s):return compare_sources(r,{'example':s})['status']
        self.assertEqual(status(html.replace(b'foot',b'footer changed').replace(b'script>1',b'script>2').replace(b'Rule X',b'Rule  X')),'unchanged')
        for changed in (html.replace(b'Rule X',b'Rule Y'),html.replace(b'/form',b'/new-form'),None,b'<body>unavailable</body>'):
            self.assertEqual(status(changed),'needs-review')
        self.assertEqual(compare_sources(r,{})['sources'][0]['status'],'unavailable')
