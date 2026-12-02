'use strict';
const assert = require('node:assert/strict');
const vm = require('node:vm');
const fs = require('node:fs');
const source = JSON.parse(fs.readFileSync(0, 'utf8')).main;
function between(from, to) {
  const a = source.indexOf(from), b = source.indexOf(to, a + from.length);
  assert.ok(a >= 0 && b > a, 'bundle anchors: ' + from);
  return source.slice(a, b);
}
function block(from) {
  const a = source.indexOf(from), start = source.indexOf('{', a);
  assert.ok(a >= 0 && start >= 0, 'callback anchor: ' + from);
  let depth = 0;
  for (let i = start; i < source.length; i++) {
    if (source[i] === '{') depth++;
    if (source[i] === '}' && --depth === 0) return source.slice(start, i + 1);
  }
  throw Error('unclosed callback');
}
const confirmation = between('function resolveDesktopQuitPrompt(', '//#endregion');
const cleanup = between('\tconst finishQuit = ', '\tmainWindow = createMainWindow();');
const closeBody = block('window.on("close", (event) =>');
const trayOptions = block('tray = new DesktopTray({');
const tick = () => new Promise(resolve => setImmediate(resolve));
function deferred() { let resolve; const promise = new Promise(r => { resolve = r; }); return {promise, resolve}; }
function harness(inspection, {delayCleanup = false, rejectCleanup = false, tray = false} = {}) {
  const calls = [], prompts = [], handlers = {};
  const decision = deferred(), stopped = deferred();
  const disposable = name => ({dispose() { calls.push(name); }});
  const app = {
    on(name, fn) { handlers[name] = fn; },
    quit() {
      let prevented = false;
      handlers['before-quit']({preventDefault() { prevented = true; }});
      calls.push(prevented ? 'quit-prevented' : 'quit-allowed');
    },
    relaunch() { calls.push('relaunch'); }
  };
  const window = {isDestroyed: () => false, hide() { calls.push('hide'); }};
  const messages = Object.fromEntries(['aboutProduct', 'quitTitle', 'quit', 'cancel', 'quitActiveTasks', 'quitScheduledTasks', 'quitActiveAndScheduledTasks'].map(x => [x, x]));
  const c = {app, console: {error() { calls.push('error'); }, warn() { calls.push('warn'); }},
    quitting: false, restartAfterQuit: false, quitCleanupComplete: false, shuttingDown: false,
    shellInstallerOwnsQuit: false, sessionEnding: false, skipQuitConfirmation: false,
    enteredWorkspace: true, recovery: {active: false},
    backgroundNotice: undefined, tray: tray ? disposable('tray') : undefined,
    welcomeWindow: undefined, mainWindow: window,
    updateJournal: {action() { calls.push('journal'); }},
    updateSchedule: disposable('schedule'), updateDialog: {...disposable('dialog'), isOpen: false, focus() { calls.push('dialog-focus'); }},
    mandatoryUI: undefined, mandatoryPolicy: undefined, policyAuth: undefined,
    operationJournal: {async drain(ms) { assert.equal(ms, 500); calls.push('drain'); }},
    platformView: {async dispose() { calls.push('platform'); }},
    async disposeFileDrag() { calls.push('drag'); },
    async stopOperationReports() { calls.push('reports'); },
    stopAccount() { calls.push('account'); },
    backend: {async close() { calls.push('backend'); if (delayCleanup) await stopped.promise; if (rejectCleanup) throw Error('cleanup fixture'); }},
    async showWelcome() { calls.push('welcome'); }, reportFatal() { calls.push('fatal'); },
    process: {platform: 'linux'}, window,
    hideMainWindow() { calls.push('hidden-to-tray'); },
    focusPrimaryWindow() {}, trayIconPath: 'fixture.png',
    currentDesktopLocale: () => ({messages})
  };
  vm.createContext(c);
  vm.runInContext(confirmation + '\nglobalThis.quitConfirmation = new DesktopQuitConfirmation({inspect: () => globalThis.inspect(), locale: () => currentDesktopLocale(), show: globalThis.show, focus: globalThis.focus});', Object.assign(c, {
    inspect() { calls.push('inspect'); return inspection === 'unknown' ? Promise.reject(Error('host unavailable')) : inspection === undefined ? undefined : Promise.resolve(inspection); },
    show(options) { prompts.push(options); return decision.promise; },
    focus() { calls.push('focus'); }
  }));
  vm.runInContext(cleanup + '\nglobalThis.closeWindow = (event) => ' + closeBody + ';\nglobalThis.trayOptions = ' + trayOptions + ';', c);
  return {c, calls, prompts, decide: response => decision.resolve({response}), release: () => stopped.resolve()};
}
(async () => {
  let cases = 0;
  for (const [inspection, prompt] of [[{activeTasks:true, scheduledTasks:false}, 'quitActiveTasks'], [{activeTasks:false, scheduledTasks:true}, 'quitScheduledTasks'], [{activeTasks:true, scheduledTasks:true}, 'quitActiveAndScheduledTasks'], ['unknown', 'quitActiveTasks']]) {
    const h = harness(inspection);
    h.c.trayOptions.restart(); h.c.trayOptions.restart(); h.c.app.quit();
    await tick();
    assert.equal(h.prompts.length, 1, 'reentry shares one dialog');
    assert.equal(h.prompts[0].detail, prompt);
    assert.equal(h.calls.filter(x => x === 'inspect').length, 1);
    assert.equal(h.calls.includes('relaunch'), false, 'no relaunch before decision');
    h.decide(1); await tick();
    assert.equal(h.c.restartAfterQuit, false, 'cancel clears restart intent');
    assert.equal(h.c.quitting, false); assert.equal(h.calls.includes('backend'), false);
    assert.equal(h.calls.includes('hide'), false); assert.equal(h.calls.includes('quit-allowed'), false);
    assert.equal(h.calls.filter(x => x === 'relaunch').length, 0, 'cancel relaunch count'); cases++;
  }
  for (const inspection of [undefined, {activeTasks:false, scheduledTasks:false}, {activeTasks:true, scheduledTasks:true}]) {
    const h = harness(inspection, {delayCleanup: true});
    h.c.trayOptions.restart(); await tick();
    if (h.prompts.length) { h.decide(0); await tick(); }
    assert.equal(h.c.quitting, true); assert.equal(h.calls.includes('relaunch'), false);
    h.c.app.quit(); assert.equal(h.calls.includes('quit-allowed'), false, 'cleanup reentry waits');
    h.release(); await tick();
    assert.equal(h.calls.filter(x => x === 'backend').length, 1);
    assert.equal(h.calls.filter(x => x === 'relaunch').length, 1);
    assert.ok(h.calls.indexOf('drain') < h.calls.indexOf('relaunch'));
    assert.ok(h.calls.indexOf('relaunch') < h.calls.indexOf('quit-allowed'));
    for (const name of ['schedule','dialog','platform','drag','reports','account']) assert.equal(h.calls.filter(x => x === name).length, 1, name);
    cases++;
  }
  for (const approve of [false, true]) {
    const h = harness({activeTasks:true, scheduledTasks:false});
    let prevented = false; h.c.closeWindow({preventDefault() {prevented = true;}});
    assert.ok(prevented); await tick(); assert.equal(h.prompts.length, 1);
    assert.equal(h.c.quitting, false, 'no-tray close does not pre-set quitting');
    h.decide(approve ? 0 : 1); await tick();
    assert.equal(h.calls.includes('backend'), approve);
    assert.equal(h.calls.includes('quit-allowed'), approve);
    assert.equal(h.calls.includes('relaunch'), false); cases++;
  }
  { const h = harness(undefined, {tray:true}); h.c.closeWindow({preventDefault(){}}); assert.deepEqual(h.calls, ['hidden-to-tray']); cases++; }
  { const h = harness(undefined, {rejectCleanup:true}); h.c.trayOptions.restart(); await tick(); assert.ok(h.calls.includes('error')); assert.ok(h.calls.includes('drain')); assert.equal(h.calls.filter(x=>x==='relaunch').length,1); cases++; }
  { const h = harness(undefined); h.c.sessionEnding = true; h.c.app.quit(); await tick(); assert.equal(h.calls.includes('inspect'),false); assert.equal(h.calls.includes('relaunch'),false); assert.ok(h.calls.includes('quit-allowed')); cases++; }
  { const h = harness({activeTasks:true, scheduledTasks:true}); h.c.trayOptions.restart(); await tick(); h.decide(1); await tick(); h.c.quitConfirmation.confirm = () => Promise.resolve(true); h.c.app.quit(); await tick(); assert.equal(h.calls.includes('relaunch'),false,'ordinary quit after cancelled restart'); assert.ok(h.calls.includes('backend')); cases++; }
  console.log('quit lifecycle runtime: ' + cases + ' scenarios passed');
})().catch(error => { console.error(error); process.exitCode = 1; });
