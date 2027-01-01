"""Tests for the shared action selector's dismiss/next filters."""

import unittest

try:
    from ui import server
except ImportError:  # unittest discover -s ui
    import server


class ActionSelectionDismissTests(unittest.TestCase):
    def setUp(self):
        self.candidates = [
            {'kind': 'objective', 'text': 'Objective option', 'observedAt': 100.0,
             'sessionId': 's1', 'source': 'timeline'},
            {'kind': 'alert', 'text': 'Tactical option', 'observedAt': 100.5,
             'sessionId': 's1', 'source': 'alert'},
            {'kind': 'coach', 'text': 'Coach option', 'observedAt': 101.0,
             'sessionId': 's1', 'source': 'coach'},
        ]

    def test_selected_action_has_stable_identity(self):
        action, expired = server.select_action(self.candidates, now=102.0)
        self.assertFalse(expired)
        self.assertEqual(action['kind'], 'alert')
        self.assertEqual(action['id'], 'alert|s1|100500')

    def test_next_skips_only_the_current_action(self):
        current, _ = server.select_action(self.candidates, now=102.0)
        following, expired = server.select_action(
            self.candidates, now=102.0, excluded_ids=[current['id']])
        self.assertFalse(expired)
        self.assertEqual(following['kind'], 'objective')

    def test_dismiss_hides_current_and_older_candidates(self):
        current, _ = server.select_action(self.candidates, now=102.0)
        following, expired = server.select_action(
            self.candidates, now=102.0, after_ms=int(current['observedAt'] * 1000))
        self.assertFalse(expired)
        self.assertEqual(following['kind'], 'coach')

    def test_excluding_all_candidates_returns_no_action(self):
        ids = [
            '%s|%s|%d' % (item['kind'], item['sessionId'], int(item['observedAt'] * 1000))
            for item in self.candidates
        ]
        action, expired = server.select_action(
            self.candidates, now=102.0, excluded_ids=ids)
        self.assertIsNone(action)
        self.assertFalse(expired)

    def test_invalid_after_filter_is_ignored(self):
        action, _ = server.select_action(self.candidates, now=102.0, after_ms='invalid')
        self.assertEqual(action['kind'], 'alert')


if __name__ == '__main__':
    unittest.main()
