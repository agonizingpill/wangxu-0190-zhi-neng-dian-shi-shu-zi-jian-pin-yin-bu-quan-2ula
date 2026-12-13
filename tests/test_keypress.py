from tests import StoreCase
from runtime.commands import run, query


class BusinessCases(StoreCase):
    def test_keypress_outcome(self):
        self.before(3)
        result = run(self.path, 'keypress', {'session': 'S', 'viewer': 'M', 'stroke': '74'})
        for column, expected in {'buffer': '74'}.items():
            self.assertEqual(expected, result[column])
        self.assertEqual(result, query(self.path, 'prefixes', 'S'))

    def test_prefixes_filter(self):
        self.before(4)
        items = query(self.path, 'prefixes', criteria={'session': 'S'})
        self.assertEqual(1, items['total'])
        self.assertEqual('S', items['items'][0]['session'])

    def test_keypress_idempotent_retry(self):
        self.before(3)
        body = {'session': 'S', 'viewer': 'M', 'stroke': '74'}
        result = run(self.path, 'keypress', body, token='retry')
        snapshot = self.state()
        self.assertEqual(result, run(self.path, 'keypress', body, token='retry'))
        self.assertEqual(snapshot, self.state())

    def test_keypress_stale_write(self):
        self.before(4)
        self.denied('keypress', {'session': 'S', 'viewer': 'M', 'stroke': '74'}, 'outdated', expected=0)

    def test_prefixes_history(self):
        self.before(len(self.flow))
        latest = query(self.path, 'prefixes', 'S')
        versions = query(self.path, 'prefixes', 'S', history=True)
        self.assertEqual(latest, versions[-1]['snapshot'])
        self.assertEqual(list(range(1, latest['rev']+1)), [v['rev'] for v in versions])

    def test_missing_session(self):
        self.before(3)
        body = {'session': 'S', 'viewer': 'M', 'stroke': '74'}
        del body['session']
        self.denied('keypress', body, 'missing')

    def test_no_previous_prefix_after_3(self):
        self.before(3)
        self.denied('keypress', {'session': 'S', 'viewer': 'M', 'stroke': 'back'}, 'no_previous_prefix')
