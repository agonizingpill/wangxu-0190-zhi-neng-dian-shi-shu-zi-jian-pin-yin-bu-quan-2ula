from tests import StoreCase
from runtime.commands import run, query


class BusinessCases(StoreCase):
    def test_configure_outcome(self):
        self.before(2)
        result = run(self.path, 'configure', {'viewer': 'M', 'age': 9, 'history': True, 'hidden': []})
        for column, expected in {'age': 9}.items():
            self.assertEqual(expected, result[column])
        self.assertEqual(result, query(self.path, 'viewers', 'M'))

    def test_viewers_filter(self):
        self.before(3)
        items = query(self.path, 'viewers', criteria={'viewer': 'M'})
        self.assertEqual(1, items['total'])
        self.assertEqual('M', items['items'][0]['viewer'])

    def test_configure_idempotent_retry(self):
        self.before(2)
        body = {'viewer': 'M', 'age': 9, 'history': True, 'hidden': []}
        result = run(self.path, 'configure', body, token='retry')
        snapshot = self.state()
        self.assertEqual(result, run(self.path, 'configure', body, token='retry'))
        self.assertEqual(snapshot, self.state())

    def test_configure_stale_write(self):
        self.before(3)
        self.denied('configure', {'viewer': 'M', 'age': 9, 'history': True, 'hidden': []}, 'outdated', expected=0)

    def test_viewers_history(self):
        self.before(len(self.flow))
        latest = query(self.path, 'viewers', 'M')
        versions = query(self.path, 'viewers', 'M', history=True)
        self.assertEqual(latest, versions[-1]['snapshot'])
        self.assertEqual(list(range(1, latest['rev']+1)), [v['rev'] for v in versions])

    def test_missing_viewer(self):
        self.before(2)
        body = {'viewer': 'M', 'age': 9, 'history': True, 'hidden': []}
        del body['viewer']
        self.denied('configure', body, 'missing')

    def test_unknown_hidden_after_2(self):
        self.before(2)
        self.denied('configure', {'viewer': 'M', 'age': 9, 'history': True, 'hidden': ['Z']}, 'unknown_hidden')
