import itertools
import unittest
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "tools"))
from github_quota_admission import assess


def observation(scope='USER', identity='account-a', resource='core', **overrides):
    return dict(scope=scope, identity=identity, resource=resource, limit=100,
                remaining=30, reset=1300, observed_at=990, reserve=10,
                evidence='RESPONSE_HEADERS', cooldown_until=None) | overrides


def req(id='a', credential_class='PAT', scope_identity='account-a', resource='core', estimated_requests=10):
    return dict(id=id, credential_class=credential_class, scope_identity=scope_identity,
                resource=resource, estimated_requests=estimated_requests)


def run(obs=None, queue=None, outstanding=None, **kw):
    return assess(**(dict(now=1000, max_age=60, observations=[observation()] if obs is None else obs,
                          queue=[req()] if queue is None else queue, outstanding=outstanding or [],
                          outstanding_complete=True, unresolved_rate_failure=False) | kw))


def decisions(*a, **k):
    return [x['decision'] for x in run(*a, **k)['decisions']]


class QuotaTests(unittest.TestCase):
    def test_recorded_tessera_rate_failure_remains_blocked(self):
        import json
        root = pathlib.Path(__file__).resolve().parents[1]
        report = json.loads((root / 'docs/audits/github-quota-53197844762.json').read_bytes())
        self.assertEqual(report['source']['status'], 403)
        self.assertEqual(assess(**report['input']), report['result'])
        self.assertEqual(report['result']['decisions'][0]['decision'], 'WAIT_RATE_RECONCILIATION')
        self.assertFalse(report['result']['retry_authorized'])

    def test_shared_user_classes_single_budget(self):
        self.assertEqual(decisions(queue=[req('a'), req('b','OAUTH_USER'),req('c','APP_USER')]),
                         ['ESTIMATE_FITS','ESTIMATE_FITS','WAIT_BUDGET'])

    def test_actions_repo_scope(self):
        obs=[observation('ACTIONS_REPOSITORY','1'), observation('ACTIONS_REPOSITORY','2')]
        q=[req('a','GITHUB_TOKEN','1',estimated_requests=20),req('b','GITHUB_TOKEN','1'),req('c','GITHUB_TOKEN','2')]
        self.assertEqual(decisions(obs,q),['ESTIMATE_FITS','WAIT_BUDGET','ESTIMATE_FITS'])

    def test_independent_category_and_installation(self):
        obs=[observation(remaining=0),observation(resource='search'),observation('APP_INSTALLATION','install-a')]
        q=[req('a'),req('b',resource='search'),req('c','APP_INSTALLATION_TOKEN','install-a')]
        self.assertEqual(decisions(obs,q),['WAIT_BUDGET','ESTIMATE_FITS','ESTIMATE_FITS'])

    def test_anonymous_same_origin(self):
        obs=[observation('ANONYMOUS_ORIGIN','origin-a',limit=60,remaining=15,reserve=5)]
        q=[req('a','ANONYMOUS','origin-a'),req('b','ANONYMOUS','origin-a')]
        self.assertEqual(decisions(obs,q),['ESTIMATE_FITS','WAIT_BUDGET'])

    def test_outstanding_reserved_before_queue(self):
        self.assertEqual(decisions(outstanding=[req('held',estimated_requests=11)]),['WAIT_BUDGET'])

    def test_unknown_scope_not_budget(self):
        self.assertEqual(decisions(queue=[req('a','UNKNOWN',None)]),['WAIT_SCOPE'])

    def test_unknown_outstanding_conservative(self):
        self.assertEqual(decisions(outstanding=[req('held','UNKNOWN',None)]),['WAIT_OUTSTANDING_RECONCILIATION'])
        self.assertEqual(decisions(outstanding=[req('held',scope_identity='other')]),['WAIT_OUTSTANDING_RECONCILIATION'])
        self.assertEqual(decisions(outstanding_complete=False),['WAIT_OUTSTANDING_RECONCILIATION'])

    def test_stale_reset_periodic_no_refill(self):
        for obs in (observation(observed_at=939), observation(reset=1000),observation(evidence='PERIODIC_OVERVIEW')):
            with self.subTest(obs=obs):
                self.assertEqual(decisions([obs]),['WAIT_FRESH_RESPONSE'])

    def test_cooldown(self):
        self.assertEqual(decisions([observation(cooldown_until=1001)]),['WAIT_COOLDOWN'])
        self.assertEqual(decisions([observation(cooldown_until=1000,observed_at=939)]),['WAIT_FRESH_RESPONSE'])
        self.assertEqual(decisions([observation(cooldown_until=995,observed_at=990)]),['WAIT_FRESH_RESPONSE'])
        self.assertEqual(decisions([observation(cooldown_until=995,observed_at=996)]),['ESTIMATE_FITS'])

    def test_unresolved_rate_failure_blocks_all_declared_scopes(self):
        obs=[observation(),observation('ACTIONS_REPOSITORY','1')]
        q=[req('a'),req('b','GITHUB_TOKEN','1')]
        self.assertEqual(decisions(obs,q,unresolved_rate_failure=True),
                         ['WAIT_RATE_RECONCILIATION']*2)
        with self.assertRaisesRegex(ValueError,'QUOTA_FAILURE_STATE'):
            run(unresolved_rate_failure=1)

    def test_missing_observation(self):
        self.assertEqual(decisions([]),['WAIT_OBSERVATION'])

    def test_exact_reserve_and_no_overcharge_on_defer(self):
        self.assertEqual(decisions(queue=[req('a',estimated_requests=21),req('b',estimated_requests=20),req('c')]),
                         ['WAIT_BUDGET','ESTIMATE_FITS','WAIT_BUDGET'])

    def test_exhaustive_small_budget_oracle(self):
        cases = 0
        for rem, reserve, held, first, second in itertools.product(
                range(5), range(3), range(4), range(1, 5), range(1, 5)):
            # Independent serial arithmetic oracle, including over-reserved inputs.
            spendable = max(0, rem - reserve - held)
            expected = []
            for count in (first, second):
                fits = count <= spendable
                expected.append('ESTIMATE_FITS' if fits else 'WAIT_BUDGET')
                if fits:
                    spendable -= count
            actual = decisions([observation(remaining=rem, reserve=reserve)],
                [req('a',estimated_requests=first), req('b','OAUTH_USER',estimated_requests=second)],
                [req('held',estimated_requests=held)] if held else [])
            self.assertEqual(actual, expected, (rem, reserve, held, first, second))
            cases += 1
        self.assertEqual(cases, 960)

    def test_duplicate_budget_refused(self):
        with self.assertRaisesRegex(ValueError,'QUOTA_DUPLICATE_OBSERVATION'):
            run([observation(),observation(remaining=80)])

    def test_invalid_inputs(self):
        for obs in (observation(remaining=True),observation(remaining=101), observation(reserve=101),
                    observation(observed_at=1001),observation(reset=990),observation(identity='UPPER'),
                    observation(resource='graphql'), observation('ACTIONS_REPOSITORY','01')):
            with self.subTest(obs=obs), self.assertRaises(ValueError):
                run([obs])
        for row in (req(estimated_requests=0),req(credential_class='unknown'),req(credential_class='UNKNOWN'),req(resource='graphql')):
            with self.subTest(row=row), self.assertRaises(ValueError):
                run(queue=[row])

    def test_duplicate_request(self):
        with self.assertRaisesRegex(ValueError,'QUOTA_DUPLICATE_REQUEST'):
            run(outstanding=[req()])

    def test_no_authority_no_raw_scope(self):
        out=run()
        for k in ('reservation_acquired','execution_authorized','retry_authorized'):
            self.assertIs(out[k],False)
        self.assertNotIn('account-a',str(out))
        self.assertEqual(out['secondary_limit'],'NOT_VERIFIED')
        self.assertEqual(out['runner_budget'],'NOT_EVALUATED')

if __name__=='__main__': unittest.main()
