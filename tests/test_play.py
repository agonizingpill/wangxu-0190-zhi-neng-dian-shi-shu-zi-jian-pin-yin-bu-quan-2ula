from tests import StoreCase
from runtime.commands import run, query


class BusinessCases(StoreCase):
    def test_play_outcome(self):
        self.before(5)
        result = run(self.path, 'play', {'event': 'E', 'hint': 'Q', 'show': 'B', 'completion': 90, 'tick': 1})
        for column, expected in {'personalize': True}.items():
            self.assertEqual(expected, result[column])
        self.assertEqual(result, query(self.path, 'plays', 'E'))

    def test_plays_filter(self):
        self.before(6)
        items = query(self.path, 'plays', criteria={'event': 'E'})
        self.assertEqual(1, items['total'])
        self.assertEqual('E', items['items'][0]['event'])

    def test_play_idempotent_retry(self):
        self.before(5)
        body = {'event': 'E', 'hint': 'Q', 'show': 'B', 'completion': 90, 'tick': 1}
        result = run(self.path, 'play', body, token='retry')
        snapshot = self.state()
        self.assertEqual(result, run(self.path, 'play', body, token='retry'))
        self.assertEqual(snapshot, self.state())

    def test_play_stale_write(self):
        self.before(6)
        self.denied('play', {'event': 'E', 'hint': 'Q', 'show': 'B', 'completion': 90, 'tick': 1}, 'outdated', expected=0)

    def test_plays_history(self):
        self.before(len(self.flow))
        latest = query(self.path, 'plays', 'E')
        versions = query(self.path, 'plays', 'E', history=True)
        self.assertEqual(latest, versions[-1]['snapshot'])
        self.assertEqual(list(range(1, latest['rev']+1)), [v['rev'] for v in versions])

    def test_missing_event(self):
        self.before(5)
        body = {'event': 'E', 'hint': 'Q', 'show': 'B', 'completion': 90, 'tick': 1}
        del body['event']
        self.denied('play', body, 'missing')

    def test_hint_consumed_after_6(self):
        self.before(6)
        self.denied('play', {'event': 'E2', 'hint': 'Q', 'show': 'A', 'completion': 100, 'tick': 2}, 'hint_consumed')

    def test_not_suggested_after_10(self):
        self.before(10)
        self.denied('play', {'event': 'E2', 'hint': 'V', 'show': 'B', 'completion': 100, 'tick': 2}, 'not_suggested')

    def test_catalog_changed_after_8(self):
        self.before(8)
        self.denied('play', {'event': 'E2', 'hint': 'U', 'show': 'B', 'completion': 100, 'tick': 2}, 'catalog_changed')

    def test_prefix_changed_after_11(self):
        self.before(11)
        self.denied('play', {'event': 'E3', 'hint': 'V', 'show': 'A', 'completion': 100, 'tick': 3}, 'prefix_changed')
