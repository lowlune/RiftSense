"""Tests for the stream-safe overlay (ui/overlay.html) and its server route.

The inline scripts of ui/index.html and ui/overlay.html must parse under
``node --check``. A small DOM-stub harness (test_overlay_harness.js) drives
the overlay render helpers and checks action priority/TTL selection, stale
clock handling, preset parsing, privacy stripping, escaping, numeric
validation and graceful degradation. Everything is skipped when node is
unavailable.
"""

import os
import re
import shutil
import subprocess
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
OVERLAY = os.path.join(HERE, 'overlay.html')
INDEX = os.path.join(HERE, 'index.html')
SERVER = os.path.join(HERE, 'server.py')
HARNESS = os.path.join(HERE, 'test_overlay_harness.js')
INDEX_HARNESS = os.path.join(HERE, 'test_index_harness.js')
NODE = shutil.which('node')

SCRIPT_RE = re.compile(r'<script(?:\s[^>]*)?>(.*?)</script>', re.S | re.I)


def inline_scripts(path):
    with open(path, 'r', encoding='utf-8') as f:
        return SCRIPT_RE.findall(f.read())


class OverlayMarkupTest(unittest.TestCase):
    def setUp(self):
        with open(OVERLAY, 'r', encoding='utf-8') as f:
            self.html = f.read()
        self.lower = self.html.lower()

    def test_no_private_panels(self):
        for needle in ('/api/cost', 'costtotal', 'summoner', 'identity', 'api/plan', 'api/purchase'):
            self.assertNotIn(needle, self.lower, 'overlay must not reference %s' % needle)

    def test_polls_required_endpoints(self):
        for endpoint in ('/api/game', '/api/coach', '/api/death', '/api/timeline/current'):
            self.assertIn(endpoint, self.html)

    def test_shows_required_panels(self):
        for marker in ('id="clock"', 'id="conn"', 'id="donow"', 'id="death"',
                       'id="dragonVal"', 'id="baronVal"'):
            self.assertIn(marker, self.html)

    def test_supports_background_and_scale_params(self):
        self.assertIn('params.get', self.html)
        self.assertIn('bg-transparent', self.lower)
        self.assertIn('scale', self.lower)

    def test_consumes_action_endpoint(self):
        self.assertIn('/api/action', self.html)
        self.assertIn('applyAction', self.html)
        self.assertIn('actionState', self.html)

    def test_action_priority_and_ttl_rules(self):
        self.assertIn('KIND_PRIORITY', self.html)
        self.assertIn('KIND_TTL_MS', self.html)
        self.assertRegex(self.html, r"death:\s*3,\s*objective:\s*2,\s*coach:\s*1")
        self.assertRegex(self.html, r"death:\s*60000,\s*objective:\s*90000,\s*coach:\s*90000")

    def test_session_and_refresh_transitions(self):
        self.assertIn('sessionMatches', self.html)
        self.assertIn('clearTransient', self.html)
        self.assertIn('triggerImmediateRefresh', self.html)

    def test_presets_and_independent_scales(self):
        self.assertIn('preset=', self.lower)
        for name in ('corner', 'strip', 'second-monitor'):
            self.assertIn(name, self.lower)
        for marker in ('--clock-scale', '--action-scale', '--timer-scale',
                       'clockScale', 'actionScale', 'timerScale'):
            self.assertIn(marker, self.html)

    def test_root_is_full_viewport_transparent_and_click_through(self):
        self.assertRegex(self.html, r'html, body \{[^}]*background: transparent')
        root = re.search(r'#overlay-root \{([^}]*)\}', self.html).group(1)
        for rule in ('width: 100vw', 'height: 100vh', 'background: transparent', 'pointer-events: none'):
            self.assertIn(rule, root)
        self.assertNotIn('max-width: 100%', self.html)
        self.assertNotIn('class="wrap"', self.html)

    def test_cards_use_smoked_obsidian_glass(self):
        self.assertIn('--panel: rgba(8, 10, 15, 0.76)', self.html)
        self.assertIn('--border: rgba(255, 255, 255, 0.08)', self.html)
        self.assertRegex(self.html, r'\.ovl \{[^}]*border-radius: 12px')

    def test_resize_handles_are_edit_mode_only_with_matching_cursors(self):
        self.assertIn('.rz { display: none; }', self.html)
        for edges, cursor in (('n', 'ns'), ('e', 'ew'), ('nw', 'nwse'), ('se', 'nwse'), ('ne', 'nesw'), ('sw', 'nesw')):
            self.assertRegex(self.html, r'\.rz-%s[ ,][^}]*\{[^}]*cursor: %s-resize' % (edges, cursor))
        self.assertNotRegex(self.html, r'<input[^>]*type="range"[^>]*(?:[Ww]idth|[Hh]eight)')

    def test_privacy_strict_mode(self):
        self.assertIn('privacy', self.lower)
        self.assertIn('strict', self.lower)
        self.assertIn('TAG_RE', self.html)
        self.assertIn('STRICT_TEXT_MAX', self.html)

    def test_objective_state_text_not_color_only(self):
        self.assertIn('id="dragonState"', self.html)
        self.assertIn('id="baronState"', self.html)
        self.assertIn("'SOON'", self.html)
        self.assertIn("'STALE'", self.html)

    def test_a11y_semantics(self):
        self.assertIn('role="status"', self.html)
        self.assertIn('aria-live="polite"', self.html)
        self.assertIn('<h1', self.lower)
        self.assertIn('<h2', self.lower)
        self.assertIn('aria-label', self.lower)

    def test_overlay_editor_exposes_recovery_and_customization_controls(self):
        for needle in (
            'overlayOpacity',
            'overlayActionFontSize',
            'actionFontSize',
            'overlayPreset',
            'overlayHideIdle',
            'overlayEditorDone',
            'overlayNextDisplay',
            'hide-no-game',
            'leaguehelper.overlay.preferences.v1',
            'leaguehelper.overlay.layout.v2',
        ):
            self.assertIn(needle, self.html, 'overlay editor must include %s' % needle)

    def test_server_routes_overlay(self):
        with open(SERVER, 'r', encoding='utf-8') as f:
            src = f.read()
        self.assertIn("'/overlay'", src)
        self.assertIn("'/overlay.html'", src)
        self.assertIn("'overlay.html'", src)

    def test_advice_text_is_not_silently_truncated_or_ellipsized(self):
        self.assertNotIn('TEXT_MAX = 400', self.html)
        self.assertNotIn('text-overflow: ellipsis', self.html)
        self.assertIn('overflow-y: auto', self.html)
        self.assertIn('max-height: var(--h)', self.html)

    def test_every_element_is_a_separate_card(self):
        for name in ('ovlTop', 'connCard', 'objDragon', 'objBaron', 'donow', 'nextrec', 'death', 'diagCard'):
            self.assertRegex(self.html, r'<(?:div|article) class="ovl[^"]*" id="%s"' % name)

    def test_advice_font_size_is_not_scaled_by_presets(self):
        self.assertNotIn('var(--action-font-size) * var(--action-scale)', self.html)
        self.assertIn('calc(var(--action-font-size) * var(--advice-scale))', self.html)
        self.assertNotIn('clamp(', self.html.split('</style>')[0])


class DuplicateIdTest(unittest.TestCase):
    def test_pages_have_unique_dom_ids(self):
        for name in ('index.html', 'overlay.html', 'tactics.html'):
            with open(os.path.join(HERE, name), 'r', encoding='utf-8') as f:
                markup = SCRIPT_RE.sub('', f.read())
            ids = re.findall(r'\sid="([^"]+)"', markup)
            self.assertTrue(ids)
            self.assertEqual(sorted({i for i in ids if ids.count(i) > 1}), [], name)


class TacticsPageTest(unittest.TestCase):
    def setUp(self):
        with open(os.path.join(HERE, 'tactics.html'), 'r', encoding='utf-8') as f:
            self.html = f.read()

    def test_uses_dashboard_palette_without_gold(self):
        for token in ('#080A0F', '#0F131C', '#14B8A6'):
            self.assertIn(token, self.html)
        self.assertNotIn('--gold', self.html)
        self.assertNotIn('#d5b875', self.html.lower())

    def test_keeps_controls_api_calls_and_validation_label(self):
        for name in ('champ', 'role', 'packMeta', 'brief', 'triage', 'experimental', 'pressure',
                     'modeStatus', 'scoutNotes', 'saveScout', 'clearScout', 'scoutStatus'):
            self.assertIn('id="%s"' % name, self.html)
        for needle in ('/api/packs', '/api/pack?champ=', '/api/coach-modes', '/api/token',
                       'NOT PATCH VALIDATED'):
            self.assertIn(needle, self.html)


class IndexControlsTest(unittest.TestCase):
    def setUp(self):
        with open(INDEX, 'r', encoding='utf-8') as f:
            self.html = f.read()

    def test_overlay_link(self):
        self.assertIn('href="/overlay"', self.html)
        self.assertIn('id="overlayBtn"', self.html)

    def test_overlay_settings_explain_preview_and_desktop_shortcuts(self):
        self.assertIn('open overlay preview', self.html)
        self.assertIn('Ctrl+Shift+F10', self.html)
        self.assertIn('Ctrl+Shift+F11', self.html)

    def test_installer_managed_update_state_points_to_system_tray(self):
        self.assertIn("'managed_install'", self.html)
        self.assertIn('Use tray menu', self.html)
        self.assertIn('system-tray menu to check for updates', self.html)
        self.assertIn('autoCheckRow.hidden = managed', self.html)

    def test_coaching_history_explains_only_saved_decision_context(self):
        for marker in ('Coaching History', 'adviceExplainPanel', 'data-advice-id',
                       '/api/advice/detail?id=', '/api/advice/explain', 'decisionContext',
                       'Historical evidence unavailable for this recommendation.'):
            self.assertIn(marker, self.html)

    def test_active_advice_can_be_dismissed_or_advanced(self):
        for marker in ('actionDismiss', 'actionNext', 'dismissedActionIds',
                       'afterMs=', 'exclude='):
            self.assertIn(marker, self.html)

    def test_advice_history_shows_full_text_in_a_scrollable_item(self):
        self.assertIn('max-height: 96px; overflow-y: auto', self.html)
        self.assertNotIn('highlight(h.text.slice(0, 240))', self.html)

    def test_dashboard_does_not_cut_advice_at_400_characters(self):
        self.assertIn(".trim().slice(0, 2000)", self.html)
        self.assertNotIn(".trim().slice(0, 400)", self.html)
        self.assertIn('overflow-wrap: anywhere', self.html)

    def test_pregame_panel_links_to_existing_pages_without_new_tabs(self):
        self.assertIn('id="pregamePanel"', self.html)
        self.assertIn('id="pregamePlanBtn"', self.html)
        self.assertEqual(re.findall(r'class="mode-tab"[^>]*>([^<]+)<', self.html), ['Live', 'Review', 'Setup'])

    def test_headings_do_not_use_gold(self):
        self.assertNotIn('--gold-dim', self.html)

    def test_voice_controls(self):
        for marker in ('id="voiceBtn"', 'id="voiceState"', 'speechSynthesis',
                       'SpeechSynthesisUtterance', 'TTS_MIN_INTERVAL_MS'):
            self.assertIn(marker, self.html)

    def test_voice_priority_order(self):
        self.assertRegex(self.html, r"TTS_PRIORITY\s*=\s*\{\s*coach:\s*1,\s*objective:\s*2,\s*death:\s*3\s*\}")


@unittest.skipUnless(NODE, 'node is required for script checks')
class ScriptParseTest(unittest.TestCase):
    def test_inline_scripts_parse(self):
        for path in (OVERLAY, INDEX):
            scripts = inline_scripts(path)
            self.assertTrue(scripts, 'no inline script found in %s' % path)
            for i, code in enumerate(scripts):
                handle = tempfile.NamedTemporaryFile('w', suffix='.js', delete=False, encoding='utf-8')
                try:
                    handle.write(code)
                    handle.close()
                    proc = subprocess.run([NODE, '--check', handle.name],
                                          capture_output=True, text=True)
                finally:
                    os.unlink(handle.name)
                self.assertEqual(proc.returncode, 0,
                                 'node --check failed for %s script %d:\n%s' % (path, i, proc.stderr))

    def test_overlay_harness(self):
        proc = subprocess.run([NODE, HARNESS], capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0,
                         'overlay harness failed:\n%s\n%s' % (proc.stdout, proc.stderr))

    def test_index_harness(self):
        proc = subprocess.run([NODE, INDEX_HARNESS], capture_output=True, text=True, encoding='utf-8')
        self.assertEqual(proc.returncode, 0,
                         'index harness failed:\n%s\n%s' % (proc.stdout, proc.stderr))


if __name__ == '__main__':
    unittest.main()
