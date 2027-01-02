// The relay's sign-in page in a real Chrome, by the keyboard as a person does it, with nothing outside this computer reachable.
//   node signin.mjs URL STEPS   STEPS: [{"login": "x", "password": "y"} or {"pair": "code"}, ...], each typed and Allow pressed.
// Prints what the page said after each, or where it went.
import {spawn} from 'node:child_process'; import {mkdtempSync,rmSync} from 'node:fs'; import {tmpdir} from 'node:os'; import path from 'node:path';
const [url, steps] = [process.argv[2], JSON.parse(process.argv[3])], home = mkdtempSync(path.join(process.env.SIGNIN_TMP || tmpdir(), 'signin-'));
const chrome = spawn('google-chrome', ['--headless=new', '--password-store=basic', '--use-mock-keychain', '--disable-gpu', '--no-first-run', '--remote-debugging-port=0',
  '--host-resolver-rules=MAP * ~NOTFOUND , EXCLUDE 127.0.0.1', `--user-data-dir=${home}`,
  ...(process.env.TY_TESTS_SEALED === '1' ? ['--no-sandbox'] : []), 'about:blank']);     // the tests' own seal holds it, and Chrome's cannot start inside that
let heard = ''; chrome.stderr.on('data', d => heard += d);
const away = code => { rmSync(home, {recursive: true, force: true, maxRetries: 5}); process.exit(code) };
let gone = code => { console.error(`Chrome ended (${code}): ${heard}`); away(1) };
chrome.on('exit', code => gone(code)); const over = code => { gone = () => away(code); chrome.kill() };
setTimeout(() => { console.error('too slow'); over(1) }, 40000);
const base = await new Promise(ok => chrome.stderr.on('data', d => { const m = /ws:\/\/([^/]+)\//.exec(d); if (m) ok(m[1]) }));
const tab = (await (await fetch(`http://${base}/json/list`)).json()).find(t => t.type === 'page'), ws = new WebSocket(tab.webSocketDebuggerUrl);
await new Promise(ok => ws.onopen = ok);
let n = 0, went = null, loaded = () => {}; const waiting = {};
ws.onmessage = m => { const d = JSON.parse(m.data);
  if (waiting[d.id]) { waiting[d.id](d.result); delete waiting[d.id] }
  if (d.method === 'Page.loadEventFired') loaded();
  if (d.method === 'Network.requestWillBeSent' && !d.params.request.url.startsWith(new URL(url).origin) && d.params.type === 'Document') { went = d.params.request.url; loaded() } };
const ask = (method, params = {}) => new Promise(ok => { waiting[++n] = ok; ws.send(JSON.stringify({id: n, method, params})) });
const page = async js => (await ask('Runtime.evaluate', {expression: js, returnByValue: true})).result.value;
const then = async act => { const done = new Promise(ok => loaded = ok); await act(); await done };
const press = async (key, code) => { for (const type of ['keyDown', 'keyUp']) await ask('Input.dispatchKeyEvent', {type, key, code: key, windowsVirtualKeyCode: code, ...(key === 'Enter' && type === 'keyDown' ? {text: '\r'} : {})}) };
await ask('Page.enable'); await ask('Network.enable'); await then(() => ask('Page.navigate', {url}));
const said = [];
for (const step of steps) {
  if (step.password && !await page(`document.querySelector('details').open`)) { await page(`document.querySelector('summary').focus()`); await press('Enter', 13) }
  for (const [box, words] of Object.entries(step)) { await page(`document.getElementById('${box}').select()`); await page(`document.getElementById('${box}').focus()`); await ask('Input.insertText', {text: words}) }
  await then(async () => { await page(`document.querySelector('button[value=allow]').focus()`); await press('Enter', 13) });
  if (went) { said.push({went}); break }
  said.push(await page(`({said: document.querySelector('[role=alert]').textContent, open: document.querySelector('details').open, login: document.getElementById('login').value, password: document.getElementById('password').value})`));
}
console.log(JSON.stringify(said)); over(0);
