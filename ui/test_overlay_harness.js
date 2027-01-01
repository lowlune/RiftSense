'use strict';

const fs = require('fs');
const path = require('path');
const vm = require('vm');

let failures = 0;

function assert(cond, msg) {
  if (cond) {
    console.log('ok - ' + msg);
  } else {
    failures++;
    console.error('FAIL - ' + msg);
  }
}

const html = fs.readFileSync(path.join(__dirname, 'overlay.html'), 'utf8');
const match = html.match(/<script[^>]*>([\s\S]*?)<\/script>/i);
if (!match) {
  console.error('FAIL - overlay.html has no inline script');
  process.exit(1);
}

function makeEl(id) {
  const classes = new Set();
  const style = {
    setProperty(name, value) { this[name] = String(value); },
    removeProperty(name) { delete this[name]; },
  };
  return {
    id,
    innerHTML: '',
    textContent: '',
    title: '',
    className: '',
    disabled: false,
    dataset: {},
    style,
    children: [],
    classList: {
      add() { for (const c of arguments) classes.add(c); },
      remove() { for (const c of arguments) classes.delete(c); },
      toggle(c, force) {
        const on = force === undefined ? !classes.has(c) : !!force;
        if (on) classes.add(c); else classes.delete(c);
        return on;
      },
      contains(c) { return classes.has(c); },
    },
    setAttribute(k, v) { this[k] = String(v); },
    getAttribute(k) { return this[k] == null ? null : String(this[k]); },
    listeners: {},
    addEventListener(type, fn) { this.listeners[type] = fn; },
    setPointerCapture() {},
    appendChild(c) { this.children.push(c); return c; },
  };
}

const IDS = ['clock', 'conn', 'sources', 'donow', 'donowText', 'death', 'deathText',
  'deathDetail', 'nextrec', 'nextText', 'ovlTop', 'connCard', 'diagCard', 'coachNotice', 'overlay-root',
  'objDragon', 'dragonVal', 'dragonState', 'objBaron', 'baronVal', 'baronState'];

function loadOverlay(search, initialStorage, screen) {
  const els = {};
  const storage = Object.assign({}, initialStorage || {});
  for (const id of IDS) els[id] = makeEl(id);
  els.donow.style.display = 'none';
  els.death.style.display = 'none';
  els.nextrec.style.display = 'none';
  const body = makeEl('body');
  let clockMs = 1000;
  const pending = new Promise(() => {});
  const sandbox = {
    console,
    performance: { now: () => clockMs },
    setTimeout: () => 0,
    clearTimeout: () => {},
    setInterval: () => 0,
    clearInterval: () => {},
    localStorage: {
      getItem: key => Object.prototype.hasOwnProperty.call(storage, key) ? storage[key] : null,
      setItem: (key, value) => { storage[key] = String(value); },
      removeItem: key => { delete storage[key]; },
    },
    URLSearchParams,
    location: { search: search || '' },
    AbortController: undefined,
    document: {
      body,
      documentElement: makeEl('html'),
      getElementById: id => els[id] || null,
      querySelector: () => null,
      createElement: tag => makeEl(tag),
      addEventListener() {},
    },
    fetch: () => pending,
  };
  sandbox.window = sandbox;
  [sandbox.innerWidth, sandbox.innerHeight] = screen || [2560, 1440];
  vm.createContext(sandbox);
  vm.runInContext(match[1], sandbox, { filename: 'overlay.html' });
  return {
    T: sandbox.window.__riftOverlay,
    els,
    body,
    storage,
    window: sandbox.window,
    advance(ms) { clockMs += ms; },
  };
}

const main = loadOverlay('?bg=transparent&scale=2&poll=3000');
const T = main.T;
const els = main.els;
assert(T && typeof T === 'object', 'overlay test hook exposed');

if (T) {
  assert(T.config.bg === 'transparent', 'query param bg=transparent applied');
  assert(T.config.scale === 2, 'query param scale=2 applied');
  assert(T.config.poll === 3000, 'query param poll=3000 applied');
  assert(T.config.preset === 'default', 'default preset applied');
  assert(T.config.actionFontSize === 19, 'default advice font size is readable');
  assert(main.body.style['--action-font-size'] === '19px', 'advice font size is applied independently');
  assert(T.config.clockScale === 2 && T.config.actionScale === 2 && T.config.timerScale === 2, 'global scale feeds independent scales');
  assert(T.esc('<img src=x onerror=alert(1)>') === '&lt;img src=x onerror=alert(1)&gt;', 'esc encodes tags');
  assert(T.esc('"x" & \'y\'') === '&quot;x&quot; &amp; &#39;y&#39;', 'esc encodes quotes and ampersand');
  assert(T.tidy('\u00d4\u00c7\u00f6') === '\u2014', 'tidy repairs mojibake');
  assert(T.fmt('nope') === '--:--', 'fmt rejects non-numeric text');
  assert(T.fmt(-5) === '--:--', 'fmt rejects negative values');
  assert(T.fmt(65) === '1:05', 'fmt formats 65s as 1:05');
  assert(T.fmt('125.9') === '2:05', 'fmt floors numeric strings');

  T.applyGame({ status: 'live', inGame: true, time: 125, dragonKills: [{ t: 60, type: 'Fire' }], baronKills: [{ t: 400 }] });
  assert(T.src.game === 'ok' && T.inGame === true, 'applyGame marks live source ok');
  assert(/^\d{1,2}:\d{2}$/.test(els.clock.textContent), 'game clock rendered');
  assert(/^\d{1,2}:\d{2}$/.test(els.dragonVal.textContent), 'dragon timer rendered');
  assert(/^\d{1,2}:\d{2}$/.test(els.baronVal.textContent), 'baron timer rendered');
  assert(els.conn.textContent === 'live', 'connection shows live');

  T.applyCoach({ text: 'THREAT: care\nDO NOW: <b>collapse mid</b>', age: 1, status: 'ok' });
  assert(els.donow.style.display === 'flex', 'DO NOW shown');
  assert(els.donowText.innerHTML.indexOf('&lt;b&gt;collapse mid&lt;/b&gt;') >= 0, 'DO NOW escaped');
  assert(els.donowText.innerHTML.indexOf('<b>') < 0, 'DO NOW contains no raw tags');

  T.applyCoach({ text: 'THREAT: only a threat', age: 1, status: 'ok' });
  assert(els.donow.style.display === 'none', 'DO NOW hidden when absent');

  T.applyDeath({ text: 'PENDING|12:34|<img src=x onerror=alert(1)>', age: 2, status: 'ok' });
  assert(els.death.style.display === 'flex', 'pending death shown');
  assert(els.deathText.innerHTML.indexOf('12:34') >= 0, 'pending death clock shown');
  assert(els.deathText.innerHTML.indexOf('<img') < 0, 'pending killer neutralized');
  assert(els.deathText.innerHTML.toLowerCase().indexOf('onerror') < 0, 'pending killer name not rendered');

  T.applyDeath({ text: '===DEATH===\nDIED: 07:20 to Faker\nWHY: overextended', age: 3, status: 'ok' });
  assert(els.deathText.innerHTML.indexOf('07:20') >= 0, 'report death clock shown');
  assert(els.deathText.innerHTML.indexOf('Faker') < 0, 'report killer name not rendered');

  T.applyDeath({ text: 'DEATH REPORT', age: 2, status: 'ok', structured: { doNow: 'reset and ward', died: '09:01 to Zed', killedByChampion: true } });
  assert(els.deathText.innerHTML.indexOf('09:01') >= 0, 'structured death clock shown');
  assert(els.deathText.innerHTML.indexOf('Zed') < 0, 'structured killer name not rendered');
  assert(els.donow.style.display === 'flex' && els.donowText.innerHTML.indexOf('reset and ward') >= 0, 'death DO NOW fallback shown');

  T.applyDeath({ text: 'PENDING|40:00|x', age: 999, status: 'ok' });
  assert(els.death.style.display === 'none', 'expired death hidden');

  T.applyGame({ status: 'no_game', inGame: false });
  assert(els.conn.textContent === 'no game', 'connection shows no game');
  assert(els.clock.textContent === '--:--', 'clock blank with no game');

  T.applyGame({ status: 'live', inGame: true, time: 'not-a-number', dragonKills: 'bad', baronKills: [{ t: 'nope' }] });
  assert(els.clock.textContent === '--:--', 'invalid game time rejected');
  assert(els.dragonVal.textContent === '--:--', 'invalid dragon kills rejected');
  assert(els.baronVal.textContent === '--:--', 'invalid baron kills rejected');

  T.applyGame({ status: 'live', inGame: true, time: 42, dragonKills: [], baronKills: [] });
  assert(els.sources.textContent.indexOf('game ok') >= 0, 'source health line includes game');
  assert(els.sources.textContent.indexOf('timeline') >= 0, 'source health line includes timeline');
  assert(els.sources.textContent.indexOf('action') >= 0, 'source health line includes action endpoint');

  assert(T.parsePreset('corner') === 'corner', 'parsePreset corner');
  assert(T.parsePreset('STRIP') === 'strip', 'parsePreset is case-insensitive');
  assert(T.parsePreset('second-monitor') === 'second-monitor', 'parsePreset second-monitor');
  assert(T.parsePreset('secondmonitor') === 'second-monitor', 'parsePreset alias secondmonitor');
  assert(T.parsePreset('bogus') === 'default', 'parsePreset rejects unknown names');
  assert(T.parsePreset(null) === 'default', 'parsePreset handles missing value');

  assert(T.privacyText('Faker#EUW is here', false).indexOf('Faker#EUW') >= 0, 'normal privacy keeps Name#TAG');
  assert(T.privacyText('word '.repeat(200), false).length > 400, 'normal advice is not silently truncated');
}

const strip = loadOverlay('?preset=strip&clockScale=1.5&privacy=strict&bg=chroma&scale=1&poll=5000');
assert(strip.T.config.preset === 'strip', 'preset=strip parsed');
assert(strip.T.config.clockScale === 1.5, 'clockScale override parsed');
assert(strip.T.config.actionScale === 0.7, 'preset supplies default action scale');
assert(strip.T.config.timerScale === 0.7, 'preset supplies default timer scale');
assert(strip.T.config.privacy === 'strict', 'privacy=strict parsed');
assert(strip.body.className.indexOf('preset-strip') >= 0, 'body gets preset class');
assert(strip.body.className.indexOf('privacy-strict') >= 0, 'body gets privacy class');
assert(strip.body.className.indexOf('bg-chroma') >= 0, 'preset load keeps bg mode');

const corner = loadOverlay('?preset=corner');
assert(corner.T.config.preset === 'corner', 'preset=corner parsed');
assert(corner.T.config.clockScale === 0.8 && corner.T.config.actionScale === 0.85, 'corner preset independent scales');

const savedPrefs = loadOverlay('', {
  'leaguehelper.overlay.preferences.v1': JSON.stringify({
    opacity: 70, actionFontSize: 23, preset: 'strip', hideWhenIdle: true
  })
});
assert(savedPrefs.T.config.preset === 'strip', 'saved layout preset overrides default URL preset');
assert(savedPrefs.T.config.opacity === 70, 'saved overlay opacity is restored');
assert(savedPrefs.T.config.actionFontSize === 23, 'saved advice font size is restored');
assert(savedPrefs.body.style['--action-font-size'] === '23px', 'saved advice font size is applied');
assert(savedPrefs.T.config.hideWhenIdle === true, 'hide-when-idle preference is restored');
assert(savedPrefs.body.classList.contains('hide-no-game'), 'overlay content hides outside a game when enabled');
assert(savedPrefs.body.classList.contains('idle'), 'overlay starts in compact idle state');
savedPrefs.T.applyGame({ status: 'live', inGame: true, time: 25 });
assert(!savedPrefs.body.classList.contains('hide-no-game'), 'overlay content appears when a live game starts');
assert(!savedPrefs.body.classList.contains('idle'), 'overlay leaves compact idle state during a game');
savedPrefs.T.applyGame({ status: 'no_game', inGame: false });
assert(savedPrefs.body.classList.contains('hide-no-game'), 'overlay content hides again after the game');
assert(savedPrefs.body.classList.contains('idle'), 'overlay returns to compact idle state after the game');

const second = loadOverlay('?preset=second-monitor');
assert(second.T.config.preset === 'second-monitor', 'preset=second-monitor parsed');
assert(second.T.config.clockScale === 1.2, 'second-monitor preset scales up the clock');

const priv = strip.T;
assert(priv.privacyText('dive Faker#EUW now', true).indexOf('[name]') >= 0, 'strict privacy inserts name marker');
assert(priv.privacyText('dive Faker#EUW now', true).indexOf('Faker') < 0, 'strict privacy strips Name#TAG');
assert(priv.privacyText('server #EUW down', true).indexOf('[tag]') >= 0, 'strict privacy strips bare #TAG');
assert(priv.privacyText('word '.repeat(200), true).length <= 120, 'strict text capped at 120');
assert(priv.privacyText('a\u0000b\u0007c', true) === 'a b c', 'control characters removed');

priv.applyGame({ status: 'live', inGame: true, time: 100, sessionId: 's1' });
priv.applyCoach({ text: 'DO NOW: dive Faker#EUW now <script>alert(1)</script>', age: 1, status: 'ok' });
assert(strip.els.donow.style.display === 'flex', 'strict coach action shown');
assert(strip.els.donowText.innerHTML.indexOf('Faker#EUW') < 0, 'strict strips Name#TAG from rendered action');
assert(strip.els.donowText.innerHTML.indexOf('[name]') >= 0, 'strict rendered action keeps marker');
assert(strip.els.donowText.innerHTML.indexOf('<script>') < 0, 'strict still escapes markup');

const ttl = loadOverlay('?bg=dark');
const TT = ttl.T;
const TE = ttl.els;
TT.applyGame({ status: 'live', inGame: true, time: 300, sessionId: 's1' });
TT.applyCoach({ text: 'DO NOW: old coach call', age: 300, status: 'ok' });
assert(TE.donow.style.display === 'none', 'aged coach action hidden by TTL');
TT.applyCoach({ text: 'DO NOW: fresh coach call', age: 1, status: 'ok' });
assert(TE.donow.style.display === 'flex' && TE.donowText.innerHTML.indexOf('fresh coach call') >= 0, 'fresh coach action shown');
TT.applyDeath({ text: '===DEATH===\nDIED: 05:00', age: 1, status: 'ok', structured: { died: '05:00', doNow: 'death priority action' } });
assert(TE.donowText.innerHTML.indexOf('death priority action') >= 0, 'fresh death beats coach in local fallback');
assert(TE.death.style.display === 'flex', 'fresh death headline shown');
ttl.advance(61000);
TT.tick();
assert(TE.death.style.display === 'none', 'death hidden after 60s TTL');
assert(TE.donowText.innerHTML.indexOf('fresh coach call') >= 0, 'coach action returns after death expires');
ttl.advance(40000);
TT.tick();
assert(TE.donow.style.display === 'none', 'coach hidden after 90s TTL');

const api = loadOverlay('');
const AT = api.T;
const AE = api.els;
AT.applyGame({ status: 'live', inGame: true, time: 100, sessionId: 's1' });
AT.applyCoach({ text: 'DO NOW: local coach', age: 1, status: 'ok' });
assert(AE.donow.style.display === 'flex', 'local coach fallback shown before action endpoint');
AT.applyAction({ ok: true, action: null });
assert(AE.donow.style.display === 'none', 'authoritative empty action hides local fallback');
AT.applyAction({ ok: true, action: { kind: 'objective', text: 'objective window', priority: 2, ageSec: 1, sessionId: 's1' } });
assert(AE.donowText.innerHTML.indexOf('objective window') >= 0, 'api objective action shown');
AT.applyAction({ ok: true, action: { kind: 'coach', text: 'api coach', priority: 1, ageSec: 300, sessionId: 's1' } });
assert(AE.donow.style.display === 'none', 'expired api action hidden without local fallback');
AT.applyAction({ ok: true, action: { kind: 'coach', text: 'api coach', priority: 1, ageSec: 1, sessionId: 'other' } });
assert(AE.donow.style.display === 'none', 'session-mismatched api action hidden');
AT.applyAction({ ok: true, action: { kind: 'death', text: '<b>urgent</b>', priority: 3, ageSec: 1, sessionId: 's1' } });
assert(AE.donowText.innerHTML.indexOf('&lt;b&gt;urgent&lt;/b&gt;') >= 0 && AE.donowText.innerHTML.indexOf('<b>') < 0, 'api action text escaped');
const past = Math.floor(Date.now() / 1000) - 10;
AT.applyAction({ ok: true, action: { kind: 'coach', text: 'expired by expiresAt', priority: 1, ageSec: 1, expiresAt: past, sessionId: 's1' } });
assert(AE.donow.style.display === 'none', 'expiresAt in the past hides action');
const future = Math.floor(Date.now() / 1000) + 3600;
AT.applyAction({ ok: true, action: { kind: 'coach', text: 'valid by expiresAt', priority: 1, ageSec: 1, expiresAt: future, sessionId: 's1' } });
assert(AE.donow.style.display === 'flex', 'future expiresAt keeps action');
AT.applyAction({ ok: false });
assert(AE.donow.style.display === 'flex' && AE.donowText.innerHTML.indexOf('local coach') >= 0, 'rejected action envelope falls back to local coach');

const ses = loadOverlay('');
const ST = ses.T;
const SE = ses.els;
ST.applyGame({ status: 'live', inGame: true, time: 100, sessionId: 's1' });
ST.applyCoach({ text: 'DO NOW: s1 call', age: 1, status: 'ok' });
ST.applyDeath({ text: '===DEATH===\nDIED: 01:40', age: 1, status: 'ok', structured: { died: '01:40', doNow: 's1 death call' } });
assert(SE.donow.style.display === 'flex' && SE.death.style.display === 'flex', 's1 action and death visible');
const before = ST.refreshCount;
ST.applyGame({ status: 'live', inGame: true, time: 120, sessionId: 's2' });
assert(ST.gameSession === 's2', 'game session tracked');
assert(SE.donow.style.display === 'none' && SE.death.style.display === 'none', 'session change clears action and death');
assert(ST.refreshCount > before, 'session change triggers immediate refresh');
ST.applyCoach({ text: 'DO NOW: s2 call', age: 1, status: 'ok' });
assert(SE.donowText.innerHTML.indexOf('s2 call') >= 0, 'new session coach shown');
ST.applyDeath({ text: '===DEATH===\nDIED: 02:00', age: 1, status: 'ok', sessionId: 's1', structured: { died: '02:00', doNow: 'stale death call' } });
assert(SE.death.style.display === 'none', 'death from an older session hidden');
assert(SE.donow.style.display === 'flex', 'session-mismatched death does not displace current action');
const mid = ST.refreshCount;
ST.applyGame({ status: 'no_game', inGame: false });
assert(SE.donow.style.display === 'none', 'game end clears action');
assert(ST.refreshCount > mid, 'game end triggers immediate refresh');
ST.applyGame({ status: 'live', inGame: true, time: 10, sessionId: 's3' });
assert(ST.refreshCount > mid + 1, 'game start triggers immediate refresh');

const stale = loadOverlay('');
const XT = stale.T;
const XE = stale.els;
XT.applyGame({ status: 'live', inGame: true, time: 250, dragonKills: [{ t: 0, type: 'Fire' }], baronKills: [{ t: 0 }] });
assert(XE.objDragon.classList.contains('soon'), 'dragon soon class while clock fresh');
assert(XE.dragonState.textContent === 'SOON', 'dragon soon text state present');
stale.advance(7000);
XT.tick();
assert(XE.clock.classList.contains('stale'), 'clock marked stale after fresh window');
assert(!XE.objDragon.classList.contains('soon') && !XE.objDragon.classList.contains('up'), 'no up/soon color while clock stale');
assert(XE.objDragon.classList.contains('stale'), 'dragon timer marked stale');
assert(XE.dragonState.textContent === 'STALE', 'dragon timer text state stale');
assert(XT.connInfo().text === 'stale', 'connection reports stale');
XT.applyGame({ status: 'live', inGame: true, time: 251, dragonKills: [{ t: 0, type: 'Fire' }], baronKills: [{ t: 0 }] });
assert(!XE.objDragon.classList.contains('stale') && XE.dragonState.textContent === 'SOON', 'fresh game data restores timer state');
XT.applyGame({ status: 'live', inGame: true, time: 320, dragonKills: [{ t: 0, type: 'Fire' }], baronKills: [{ t: 0 }] });
assert(XE.dragonVal.textContent === 'UP' && XE.dragonState.textContent === 'UP', 'dragon up shown with text state');
assert(XE.objDragon.classList.contains('up') && !XE.objDragon.classList.contains('soon'), 'dragon up class only when up');


// ALT: same freshness, session and status gates as the coach DO NOW fallback.
const COACH = 'DO NOW: take dragon\nALT: invade <b>top side</b>';
function altOverlay() {
  const o = loadOverlay('');
  o.T.applyGame({ status: 'live', inGame: true, time: 168, sessionId: 's1' });
  o.altShown = () => o.els.nextrec.style.display === 'flex';
  return o;
}
const coachAction = { ok: true, action: { kind: 'coach', text: 'take dragon', priority: 1, ageSec: 1, sessionId: 's1' } };
const fresh = { text: COACH, age: 1, status: 'ok', sessionId: 's1', worker: { status: 'ok' } };

let alt = altOverlay();
alt.T.applyCoach(fresh);
assert(alt.altShown(), 'ALT shown by local fallback before /api/action has answered');
assert(alt.els.nextText.innerHTML.indexOf('&lt;b&gt;top side') >= 0, 'ALT text escaped');
alt.T.applyAction(coachAction);
assert(alt.altShown(), 'ALT shown beside the selected coach action');
alt.T.applyAction({ ok: true, action: null });
assert(!alt.altShown(), 'ALT hidden when /api/action answers with no action');
alt.T.applyAction({ ok: false });
assert(alt.altShown(), 'ALT fallback returns when the action response is rejected');
alt.T.applyAction({ ok: true, action: { kind: 'alert', text: 'dragon soon', priority: 2, ageSec: 1, sessionId: 's1' } });
assert(!alt.altShown(), 'ALT hidden when a non-coach action is selected');
alt.T.applyAction(coachAction);
alt.advance(91000);
alt.T.applyAction(coachAction);
assert(!alt.altShown(), 'ALT expires after the 90s coach TTL');

alt = altOverlay();
alt.T.applyCoach(Object.assign({}, fresh, { age: 900 }));
assert(!alt.altShown(), 'stale ALT hidden');
alt.T.applyCoach(Object.assign({}, fresh, { sourceAgeSec: 900 }));
assert(!alt.altShown(), 'ALT hidden when its game observation is stale');
alt.T.applyCoach(Object.assign({}, fresh, { sessionId: 'other' }));
assert(!alt.altShown(), 'wrong-session ALT hidden');
alt.T.applyCoach(Object.assign({}, fresh, { status: 'error' }));
assert(!alt.altShown(), 'ALT hidden when the coach file failed to read');
for (const status of ['failed', 'disconnected', 'starting', 'no_game']) {
  alt.T.applyCoach(Object.assign({}, fresh, { worker: { status } }));
  assert(!alt.altShown() && alt.els.donow.style.display === 'none', 'coach worker status ' + status + ' hides ALT and local DO NOW');
}
alt.T.applyCoach(fresh);
assert(alt.altShown(), 'ALT returns with a fresh successful result');

const report = { text: '===DEATH===\nDIED: 02:40', age: 1, status: 'ok', sessionId: 's1',
  structured: { died: '02:40', facts: ['collapsed on'], now: 'buy', next: 'farm', doNow: 'reset first' } };
alt.T.applyDeath(report);
assert(!alt.altShown(), 'ALT hidden while a death report is active');
assert(alt.els.death.classList.contains('do-now-shown'), 'death card does not repeat the DO NOW already shown');
alt.T.applyAction(coachAction);
assert(!alt.altShown(), 'ALT stays hidden during death even if coach advice is selected');
assert(!alt.els.death.classList.contains('do-now-shown') && alt.els.deathDetail.innerHTML.indexOf('reset first') >= 0,
  'death DO NOW kept in the card when it is not the action on screen');
alt.advance(61000);
alt.T.applyCoach(fresh);
alt.T.applyAction(coachAction);
assert(alt.altShown(), 'ALT returns after the death report expires');

// Free placement: every element has its own rectangle on the whole display.
const LAYOUT = 'leaguehelper.overlay.layout.v2';
const IDS8 = ['ovlTop', 'connCard', 'objDragon', 'objBaron', 'donow', 'nextrec', 'death', 'diagCard'];
const inside = (r, w, h) => r.x >= 0 && r.y >= 0 && r.x + r.w <= w && r.y + r.h <= h;
const overlaps = (a, b) => a.x < b.x + b.w && b.x < a.x + a.w && a.y < b.y + b.h && b.y < a.y + a.h;
for (const [w, h] of [[2560, 1440], [2048, 1152], [3840, 2160], [1920, 1080]]) {
  for (const preset of ['corner', 'default', 'strip', 'second-monitor']) {
    const o = loadOverlay('?preset=' + preset, null, [w, h]);
    const rects = IDS8.map(id => o.T.currentRect(id));
    assert(rects.every(r => inside(r, w, h)), preset + ' starts on screen at ' + w + 'x' + h);
    assert(!rects.some((a, i) => rects.some((b, k) => k > i && overlaps(a, b))), preset + ' cards do not overlap at ' + w + 'x' + h);
  }
}
const layout = loadOverlay('', { [LAYOUT]: JSON.stringify({
  ovlTop: { x: 2300, y: 1300, w: 200, h: 80 }, donow: { x: 30, y: 900, w: 700, h: 400 }, death: { x: 'bad' } }) });
assert(layout.els.ovlTop.style.transform === 'translate3d(2300px,1300px,0)', 'clock restores a position beyond the old 1400x1000 limit');
assert(layout.els.donow.style['--w'] === '700px' && layout.els.donow.style['--h'] === '400px', 'coaching card restores its own size');
assert(layout.T.currentRect('death').w > 0, 'a damaged saved rectangle falls back to the default');
const smaller = loadOverlay('', layout.storage, [1920, 1080]);
assert(inside(smaller.T.currentRect('ovlTop'), 1920, 1080), 'saved layout is pulled back onto a smaller display');

for (const id of IDS8) {
  const dirs = layout.els[id].children.map(c => c.dataset.dir).sort().join();
  assert(dirs === 'e,n,ne,nw,s,se,sw,w', id + ' has all eight resize handles');
}
const box = { x: 500, y: 500, w: 300, h: 200 }, view = { w: 2560, h: 1440 }, min = [100, 50];
const sized = {
  n: [500, 490, 300, 210], s: [500, 500, 300, 190], e: [500, 500, 320, 200], w: [520, 500, 280, 200],
  nw: [520, 490, 280, 210], ne: [500, 490, 320, 210], sw: [520, 500, 280, 190], se: [500, 500, 320, 190] };
for (const dir of Object.keys(sized)) {
  const r = layout.T.resizeRect(box, dir, 20, -10, min, view);
  assert([r.x, r.y, r.w, r.h].join() === sized[dir].join(), 'handle ' + dir + ' moves only its own edges');
}
const tiny = layout.T.resizeRect(box, 'nw', 9999, 9999, min, view);
assert(tiny.w === 100 && tiny.h === 50 && tiny.x + tiny.w === 800 && tiny.y + tiny.h === 700, 'minimum size keeps the opposite corner fixed');
const huge = layout.T.resizeRect(box, 'se', 9999, 9999, min, view);
assert(huge.x + huge.w === 2560 && huge.y + huge.h === 1440, 'cards can grow to the 2K screen edge');

// Real pointer events.
const ptr = (x, y, target) => ({ button: 0, pointerId: 1, clientX: x, clientY: y, target, preventDefault() {} });
function gesture(o, id, target, dx, dy) {
  const on = o.els[id].listeners;
  on.pointerdown(ptr(100, 100, target)); on.pointermove(ptr(100 + dx, 100 + dy, target)); on.pointerup(ptr(0, 0, target));
}
const before2 = layout.T.currentRect('donow'), other = JSON.stringify(layout.T.currentRect('nextrec'));
gesture(layout, 'donow', layout.els.donow, 1500, -300);
assert(JSON.stringify(layout.T.currentRect('donow')) === JSON.stringify(before2), 'locked cards ignore the pointer');
layout.window.__leagueHelperSetEditMode(true);
gesture(layout, 'donow', layout.els.donow, 1500, -300);
assert(layout.T.currentRect('donow').x === 1530 && layout.T.currentRect('donow').y === 600, 'card drags across the 2K screen');
const east = layout.els.donow.children.find(c => c.dataset.dir === 'e');
gesture(layout, 'donow', east, 60, 500);
assert(layout.T.currentRect('donow').w === 760 && layout.T.currentRect('donow').h === 400, 'edge handle resizes one side');
assert(JSON.stringify(layout.T.currentRect('nextrec')) === other, 'other cards do not move');
assert(loadOverlay('', layout.storage).T.currentRect('donow').x === 1530, 'layout persists');
layout.window.__leagueHelperResetLayout();
assert(!(LAYOUT in layout.storage) && layout.T.currentRect('donow').x !== 1530, 'reset restores default positions');
const font = loadOverlay('', { 'leaguehelper.overlay.preferences.v1': JSON.stringify({ actionFontSize: 27 }) });
font.window.__leagueHelperResetLayout();
assert(font.body.style['--action-font-size'] === '19px', 'reset restores the 19px text size');

// Game state, coach health and advice age are separate facts.
const sep = loadOverlay('');
const live = { status: 'live', inGame: true, time: 168, sessionId: 's1' };
sep.T.applyGame(live);
sep.T.applyCoach({ text: 'OUT OF GAME', age: 900, status: 'ok', sessionId: null, availability: 'not_reporting',
  notice: 'Game is live, but the coach has not reported yet. Check AutoCoach.', worker: { status: 'no_game' } });
assert(sep.T.connInfo().text === 'live' && sep.els.clock.textContent === '2:48', 'a silent coach does not make a 2:48 game look idle');
assert(/has not reported/.test(sep.els.coachNotice.textContent) && sep.els.diagCard.style.display === 'flex', 'a silent coach is reported during the game');
sep.T.applyCoach({ text: 'DO NOW: hold', age: 1, status: 'ok', sessionId: 's1', availability: 'fresh', notice: '', worker: { status: 'ok' } });
assert(sep.els.diagCard.style.display === 'none' && sep.els.donow.style.display === 'flex', 'fresh advice shows without a notice');
sep.T.applyGame({ status: 'api_error', inGame: false, error: 'timeout' });
assert(sep.T.inGame && sep.els.donow.style.display === 'flex', 'one failed live poll keeps the game and its advice');
assert(sep.T.connInfo().text === 'live client error', 'the failed poll itself is still visible');
sep.advance(61000);
sep.T.applyGame({ status: 'api_error', inGame: false, error: 'timeout' });
assert(!sep.T.inGame, 'a long live-client failure ends the grace period');
sep.T.setDebug(true);
assert(sep.els.diagCard.style.display === 'flex', 'debug mode keeps troubleshooting visible');
sep.T.setDebug(false);
assert(sep.els.diagCard.style.display === 'none', 'troubleshooting hides when debug mode is off');

// Edit mode outside a game.
const edit = loadOverlay('', { 'leaguehelper.overlay.preferences.v1': JSON.stringify({ hideWhenIdle: true }) });
edit.T.applyGame({ status: 'no_game', inGame: false });
assert(edit.els.donow.style.display === 'none' && edit.body.classList.contains('hide-no-game'), 'idle overlay hidden with no sample');
edit.window.__leagueHelperSetEditMode(true);
assert(edit.els.donowText.innerHTML.indexOf('SAMPLE') === 0 && edit.els.donow.style.display === 'flex', 'edit mode shows a labelled sample card');
assert(!edit.body.classList.contains('hide-no-game'), 'edit mode overrides hide-when-idle');
edit.T.applyGame({ status: 'live', inGame: true, time: 30, sessionId: 's1' });
assert(edit.els.donow.style.display === 'none', 'sample never shown during a live game');
edit.T.applyGame({ status: 'no_game', inGame: false });
edit.window.__leagueHelperSetEditMode(false);
assert(edit.els.donow.style.display === 'none' && edit.body.classList.contains('hide-no-game'), 'leaving edit mode removes the sample and hides again');

// Slider value is the real size in every preset.
for (const preset of ['default', 'corner', 'strip', 'second-monitor']) {
  const p = loadOverlay('?preset=' + preset);
  assert(p.body.style['--action-font-size'] === '19px' && p.body.style['--advice-scale'] === '1', preset + ' preset keeps advice at 19px');
}
assert(loadOverlay('?scale=2').body.style['--advice-scale'] === '2', 'explicit URL scale still enlarges advice');

if (failures) {
  console.error(failures + ' assertion(s) failed');
  process.exit(1);
}
console.log('overlay harness: all assertions passed');
