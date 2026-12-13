from tests import StoreCase
from runtime.commands import run, query


class BusinessCases(StoreCase):
    def test_index_show_outcome(self):
        self.before(0)
        result = run(self.path, 'index_show', {'show': 'A', 'title': '山河', 'syllables': ['shan', 'he'], 'age': 0, 'online': True})
        for column, expected in {'initials': '74'}.items():
            self.assertEqual(expected, result[column])
        self.assertEqual(result, query(self.path, 'shows', 'A'))

    def test_shows_filter(self):
        self.before(1)
        items = query(self.path, 'shows', criteria={'show': 'A'})
        self.assertEqual(1, items['total'])
        self.assertEqual('A', items['items'][0]['show'])

    def test_index_show_idempotent_retry(self):
        self.before(0)
        body = {'show': 'A', 'title': '山河', 'syllables': ['shan', 'he'], 'age': 0, 'online': True}
        result = run(self.path, 'index_show', body, token='retry')
        snapshot = self.state()
        self.assertEqual(result, run(self.path, 'index_show', body, token='retry'))
        self.assertEqual(snapshot, self.state())

    def test_index_show_stale_write(self):
        self.before(1)
        self.denied('index_show', {'show': 'A', 'title': '山河', 'syllables': ['shan', 'he'], 'age': 0, 'online': True}, 'outdated', expected=0)

    def test_shows_history(self):
        self.before(len(self.flow))
        latest = query(self.path, 'shows', 'A')
        versions = query(self.path, 'shows', 'A', history=True)
        self.assertEqual(latest, versions[-1]['snapshot'])
        self.assertEqual(list(range(1, latest['rev']+1)), [v['rev'] for v in versions])

    def test_missing_show(self):
        self.before(0)
        body = {'show': 'A', 'title': '山河', 'syllables': ['shan', 'he'], 'age': 0, 'online': True}
        del body['show']
        self.denied('index_show', body, 'missing')

    def test_title_reused_after_1(self):
        self.before(1)
        self.denied('index_show', {'show': 'A', 'title': '深海', 'syllables': ['shen', 'hai'], 'age': 0, 'online': True}, 'title_reused')
