from tests import StoreCase
from runtime.commands import run, query


class BusinessCases(StoreCase):
    def test_complete_outcome(self):
        self.before(4)
        result = run(self.path, 'complete', {'hint': 'Q', 'session': 'S', 'tick': 1})
        for column, expected in {'picks': ['A', 'B']}.items():
            self.assertEqual(expected, result[column])
        self.assertEqual(result, query(self.path, 'hints', 'Q'))

    def test_hints_filter(self):
        self.before(5)
        items = query(self.path, 'hints', criteria={'hint': 'Q'})
        self.assertEqual(1, items['total'])
        self.assertEqual('Q', items['items'][0]['hint'])

    def test_complete_idempotent_retry(self):
        self.before(4)
        body = {'hint': 'Q', 'session': 'S', 'tick': 1}
        result = run(self.path, 'complete', body, token='retry')
        snapshot = self.state()
        self.assertEqual(result, run(self.path, 'complete', body, token='retry'))
        self.assertEqual(snapshot, self.state())

    def test_complete_stale_write(self):
        self.before(5)
        self.denied('complete', {'hint': 'Q', 'session': 'S', 'tick': 1}, 'outdated', expected=0)

    def test_hints_history(self):
        self.before(len(self.flow))
        latest = query(self.path, 'hints', 'Q')
        versions = query(self.path, 'hints', 'Q', history=True)
        self.assertEqual(latest, versions[-1]['snapshot'])
        self.assertEqual(list(range(1, latest['rev']+1)), [v['rev'] for v in versions])

    def test_missing_hint(self):
        self.before(4)
        body = {'hint': 'Q', 'session': 'S', 'tick': 1}
        del body['hint']
        self.denied('complete', body, 'missing')

    def test_time_rewind_after_7(self):
        self.before(7)
        self.denied('complete', {'hint': 'U', 'session': 'S', 'tick': 1}, 'time_rewind')
