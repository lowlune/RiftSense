import os
import sqlite3
import tempfile
import threading
import unittest

from ui import timeline


class TimelineTestCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        timeline.configure(os.path.join(self.tmp.name, 'timeline.db'))
        timeline.init_db()

    def tearDown(self):
        self.tmp.cleanup()

    def test_schema_created(self):
        con = sqlite3.connect(timeline.DB_PATH)
        try:
            names = {r[0] for r in con.execute(
                "SELECT name FROM sqlite_master WHERE type='table'")}
        finally:
            con.close()
        self.assertIn('games', names)
        self.assertIn('events', names)
        self.assertIn('advice', names)
        self.assertIn('advice_explanations', names)
        self.assertIn('inference', names)

    def test_record_and_recent_ordering(self):
        timeline.ensure_game('ses-1', champ='Nunu & Willump', mode='CLASSIC', map_number=11)
        timeline.record_event('death', 'died at 5:00', {'killer': 'Zed'}, t_game=300, session_id='ses-1')
        timeline.record_event('item', 'BotRK complete', t_game=420, session_id='ses-1')
        timeline.record_advice('coach', 'take dragon', t_game=430, session_id='ses-1')
        data = timeline.recent(10)
        self.assertTrue(data['ok'])
        self.assertEqual([e['kind'] for e in data['events']], ['death', 'item'])
        self.assertEqual(len(data['advice']), 1)
        self.assertEqual(data['advice'][0]['text'], 'take dragon')

    def test_decision_metadata_and_saved_explanations_round_trip(self):
        timeline.ensure_game('ses-explain', champ='Neeko')
        timeline.record_advice(
            'coach', 'Secure Herald now', t_game=900, session_id='ses-explain',
            meta={'decisionContext': {'schemaVersion': 1, 'gameTime': 900},
                  'decision': {'selected': 'Herald', 'confidence': 'medium'}})
        advice = timeline.recent(10)['advice'][0]
        saved = timeline.record_explanation(
            advice['id'], 'Why Herald instead of Dragon?', 'Herald was the recorded choice.',
            model='gemini-test')
        self.assertTrue(saved['ok'])
        detail = timeline.advice_detail(advice['id'])
        self.assertIn('decisionContext', detail['meta'])
        self.assertEqual(detail['meta']['decision']['selected'], 'Herald')
        self.assertEqual(detail['explanations'][0]['question'], 'Why Herald instead of Dragon?')
        self.assertEqual(detail['explanations'][0]['answer'], 'Herald was the recorded choice.')
        recent = timeline.recent(10)
        self.assertTrue(recent['history'][0]['hasDecisionContext'])
        self.assertEqual(recent['history'][0]['explanationCount'], 1)

    def test_history_includes_advice_after_game_closes(self):
        timeline.ensure_game('closed-history', champ='Neeko')
        timeline.record_advice('coach', 'Old match recommendation', t_game=1200,
                               session_id='closed-history',
                               meta={'decisionContext': {'schemaVersion': 1}})
        timeline.end_game('closed-history')
        recent = timeline.recent(10)
        self.assertIsNone(recent['game'])
        self.assertEqual(recent['history'][0]['text'], 'Old match recommendation')
        self.assertTrue(recent['history'][0]['hasDecisionContext'])

    def test_v2_database_migrates_without_losing_advice(self):
        path = os.path.join(self.tmp.name, 'legacy-v2.db')
        timeline.configure(path)
        con = sqlite3.connect(path)
        try:
            con.executescript(
                'CREATE TABLE games (id INTEGER PRIMARY KEY AUTOINCREMENT, session_id TEXT, '
                'started_at INTEGER, ended_at INTEGER, champ TEXT, mode TEXT, map INTEGER);'
                'CREATE TABLE advice (id INTEGER PRIMARY KEY AUTOINCREMENT, game_id INTEGER, '
                't_game REAL, at_ts INTEGER, kind TEXT, text TEXT, session_id TEXT, meta_json TEXT);'
                'CREATE TABLE inference (id INTEGER PRIMARY KEY AUTOINCREMENT, game_id INTEGER, '
                'request_id TEXT, started_at INTEGER, finished_at INTEGER, status TEXT, '
                'tokens_in INTEGER, tokens_out INTEGER, cost REAL);'
            )
            con.execute('INSERT INTO games (session_id, started_at, champ) VALUES (?,?,?)',
                        ('legacy-session', 1000, 'Neeko'))
            con.execute('INSERT INTO advice (game_id, t_game, at_ts, kind, text, session_id, meta_json) '
                        'VALUES (?,?,?,?,?,?,?)',
                        (1, 900.0, 1000, 'coach', 'Legacy recommendation',
                         'legacy-session', None))
            con.execute('PRAGMA user_version = 2')
            con.commit()
        finally:
            con.close()
        timeline.init_db()
        detail = timeline.advice_detail(1)
        self.assertEqual(detail['text'], 'Legacy recommendation')
        self.assertEqual(detail['meta'], {})
        con = sqlite3.connect(path)
        try:
            self.assertEqual(con.execute('PRAGMA user_version').fetchone()[0], 3)
            columns = {row[1] for row in con.execute('PRAGMA table_info(inference)')}
            self.assertIn('reason', columns)
        finally:
            con.close()

    def test_game_lifecycle_switches_session(self):
        first = timeline.ensure_game('ses-1', champ='Nunu & Willump')
        second = timeline.ensure_game('ses-2', champ='Warwick', force_new=True)
        self.assertNotEqual(first['id'], second['id'])
        current = timeline.current()
        self.assertEqual(current['game']['champ'], 'Warwick')
        timeline.end_game('ses-2')
        self.assertIsNone(timeline.current()['game'])

    def test_inference_budget_counts_and_updates(self):
        timeline.ensure_game('ses-9')
        timeline.record_inference('req-1', 'started', session_id='ses-9')
        timeline.record_inference('req-1', 'ok', session_id='ses-9', tokens_in=10, tokens_out=5)
        timeline.record_inference('req-2', 'failed', session_id='ses-9')
        budget = timeline.current()['inference']
        self.assertEqual(budget['used'], 2)
        self.assertEqual(budget['remaining'], budget['limit'] - 2)

    def test_concurrent_read_while_writing(self):
        timeline.ensure_game('ses-c')
        errors = []

        def writer():
            try:
                for i in range(40):
                    timeline.record_event('heartbeat', 'beat %d' % i, t_game=i, session_id='ses-c')
            except Exception as exc:  # pragma: no cover
                errors.append(exc)

        thread = threading.Thread(target=writer)
        thread.start()
        for _ in range(20):
            timeline.recent(5)
        thread.join()
        self.assertEqual(errors, [])
        self.assertEqual(len(timeline.recent(100)['events']), 40)

    def test_malformed_input_is_sanitized(self):
        timeline.ensure_game('ses-bad')
        result = timeline.record_event('not-a-kind', 'x' * 5000, object(), t_game='nope', session_id='ses-bad')
        self.assertTrue(result['ok'])
        self.assertEqual(result['kind'], 'status')
        advice = timeline.record_advice('not-a-kind', 'y' * 9000, session_id='ses-bad')
        self.assertEqual(advice['kind'], 'note')
        data = timeline.recent(5)
        self.assertLessEqual(len(data['events'][0]['label']), 300)
        self.assertLessEqual(len(data['advice'][0]['text']), timeline.MAX_TEXT)
        self.assertIsNone(data['events'][0]['t_game'])


if __name__ == '__main__':
    unittest.main()
