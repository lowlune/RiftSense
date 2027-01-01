'use strict';
// Runs the dashboard's diagnostic helpers from index.html in isolation.
const fs = require('fs');
const path = require('path');
const vm = require('vm');

const html = fs.readFileSync(path.join(__dirname, 'index.html'), 'utf8').replace(/\r\n/g, '\n');
let failures = 0;
function assert(cond, msg) {
  if (cond) console.log('ok - ' + msg);
  else { failures++; console.error('FAIL - ' + msg); }
}
function source(name) {
  const m = html.match(new RegExp('\\nfunction ' + name + '\\([^\\n]*\\n(?:[\\s\\S]*?\\n)?\\}'));
  if (!m) throw new Error('index.html has no function ' + name);
  return m[0];
}
const box = {
  state: {}, gameStatus: 'live', stale: false, coachWorker: null, panelInfo: new Map(),
  num: v => (typeof v === 'number' && isFinite(v) ? v : null),
  isObj: v => v !== null && typeof v === 'object' && !Array.isArray(v),
};
box.isStale = () => box.stale;
vm.createContext(box);
for (const fn of ['noGameDetail', 'safeDiag', 'coachIdleMessage', 'gameLiveNow', 'coachContradictsGame', 'pregameCoachText']) {
  vm.runInContext(source(fn), box);
}

const LIVE = 'Game is live, but the coach has not reported yet. Check AutoCoach.';
const idle = { text: 'OUT OF GAME' };
box.state = { inGame: true, time: 168 };
assert(box.coachContradictsGame(idle), 'live 2:48 clock with OUT OF GAME is a contradiction');
assert(box.coachIdleMessage(true, null) === LIVE, 'contradiction message');
assert(box.coachIdleMessage(true, { error: 'quota exhausted' }).indexOf('quota exhausted') > 0, 'worker error is not masked');
assert(!box.coachContradictsGame({ text: 'ABSTAIN: wave state' }), 'abstention is not replaced');
assert(!box.coachContradictsGame({ text: 'DO NOW: recall' }), 'real advice is not replaced');
assert(!box.coachContradictsGame({ text: '' }), 'missing text is not called a contradiction');
box.stale = true;
assert(!box.coachContradictsGame(idle), 'stale game data is not treated as live');
box.stale = false;
box.state = { inGame: false };
assert(!box.coachContradictsGame(idle), 'no contradiction outside a game');
assert(box.coachIdleMessage(false).indexOf('not in a game') > 0, 'idle message outside a game');
box.state = { inGame: true, time: 168 };
assert(box.coachIdleMessage(false).indexOf('not in a game') < 0, 'delayed game data is not reported as no game');

assert(/not reachable/.test(box.noGameDetail('client_unreachable')), 'client_unreachable is not called reachable');
assert(/reachable, no active game/.test(box.noGameDetail('no_active_game')), 'no_active_game reported as reachable');

assert(box.safeDiag('missing session columns: cost,agent') === 'missing session columns: cost,agent', 'schema_error reason kept intact');
assert(box.safeDiag('cannot open C:\\Users\\someone\\x.db').indexOf('someone') < 0, 'local path removed');
assert(box.safeDiag('bad key AIza' + 'x'.repeat(35)).indexOf('AIza') < 0, 'API key removed');
assert(box.safeDiag('token ' + 'a1'.repeat(20)).indexOf('a1a1') < 0, 'long token removed');

box.coachWorker = { status: 'failed', error: 'timeout' };
assert(box.pregameCoachText().text.indexOf('timeout') > 0 && !box.pregameCoachText().ok, 'pre-game shows a coach failure');
box.coachWorker = null;
box.panelInfo.set('coach', { st: 'missing', detail: '' });
assert(/AutoCoach/.test(box.pregameCoachText().text), 'pre-game reports missing coach output');

if (failures) { console.error(failures + ' assertion(s) failed'); process.exit(1); }
console.log('index harness: all assertions passed');
