const http = require('http');
const WebSocket = require('ws');
const ORIGIN = 'http://localhost:8080';

function getJSON(url) {
  return new Promise((resolve, reject) => {
    http.get(url, (res) => { let d = ''; res.on('data', (c) => (d += c)); res.on('end', () => resolve(JSON.parse(d))); }).on('error', reject);
  });
}
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

class Tab {
  constructor(ws) {
    this.ws = ws; this.id = 0; this.pending = new Map(); this.sessionId = null;
    this.errors = []; this.csp = []; this.consoleErrors = [];
    ws.on('message', (raw) => {
      const msg = JSON.parse(raw.toString());
      if (msg.method === 'Runtime.exceptionThrown') this.errors.push(msg.params.exceptionDetails.exception?.description || msg.params.exceptionDetails.text);
      if (msg.method === 'Runtime.consoleAPICalled' && msg.params.type === 'error') this.consoleErrors.push(msg.params.args.map((a) => a.value || a.description || '').join(' '));
      if (msg.method === 'Log.entryAdded' && /content security policy/i.test(msg.params.entry.text || '')) this.csp.push(msg.params.entry.text);
      if (msg.id && this.pending.has(msg.id)) { const { resolve, reject } = this.pending.get(msg.id); this.pending.delete(msg.id); msg.error ? reject(new Error(JSON.stringify(msg.error))) : resolve(msg.result); }
    });
  }
  send(method, params = {}, sessionId = this.sessionId) {
    const id = ++this.id; const payload = { id, method, params };
    if (sessionId) payload.sessionId = sessionId;
    return new Promise((resolve, reject) => { this.pending.set(id, { resolve, reject }); this.ws.send(JSON.stringify(payload)); });
  }
}
async function evalJs(tab, expression) {
  const r = await tab.send('Runtime.evaluate', { expression, returnByValue: true, awaitPromise: true, userGesture: true });
  if (r.exceptionDetails) throw new Error(JSON.stringify(r.exceptionDetails));
  return r.result.value;
}
async function waitFor(tab, expression, timeout = 15000) {
  const deadline = Date.now() + timeout;
  while (Date.now() < deadline) { try { if (await evalJs(tab, expression)) return true; } catch {} await sleep(200); }
  throw new Error('timeout: ' + expression);
}
async function newTab(ws, url) {
  const { targetId } = await ws.send('Target.createTarget', { url: 'about:blank' });
  const { sessionId } = await ws.send('Target.attachToTarget', { targetId, flatten: true });
  const tab = new Tab(ws.ws); tab.sessionId = sessionId; tab.targetId = targetId;
  await tab.send('Page.enable'); await tab.send('Runtime.enable'); await tab.send('Log.enable');
  await tab.send('Page.navigate', { url });
  return tab;
}

(async () => {
  const version = await getJSON('http://127.0.0.1:9222/json/version');
  const socket = new WebSocket(version.webSocketDebuggerUrl.replace('127.0.0.1', 'localhost'));
  const browser = new Tab(socket);
  await new Promise((r, j) => { socket.on('open', r); socket.on('error', j); });

  const home = await newTab(browser, ORIGIN + '/');
  await waitFor(home, '!!document.querySelector("[data-testid=secure-links-btn]")');
  const homeButton = await evalJs(home, '!!document.querySelector("[data-testid=secure-links-btn]")');
  await evalJs(home, 'document.querySelector("[data-testid=secure-links-btn]").click()');
  await waitFor(home, '!!document.querySelector("[data-testid=link-url-input]")');
  await sleep(500);

  await evalJs(home, `(() => {
    const input = document.querySelector('[data-testid=link-url-input]');
    const setter = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set;
    setter.call(input, 'https://example.com/room/abc#room-secret');
    input.dispatchEvent(new Event('input', { bubbles: true }));
    const sel = document.querySelector('[data-testid=link-ttl-select]');
    sel.value = '60';
    sel.dispatchEvent(new Event('change', { bubbles: true }));
    return true;
  })()`);
  await evalJs(home, 'document.querySelector("[data-testid=link-create-btn]").click()');
  await waitFor(home, '!!document.querySelector("[data-testid=link-ai-label]")');
  const created = await evalJs(home, `(() => {
    const short = document.querySelector('[data-testid=link-short-url]')?.value || '';
    const stored = JSON.parse(localStorage.getItem('rantchit_secure_links') || '[]');
    return {
      shortUrl: short.replace(/\\/s\\/.*$/, '/s/[redacted]'),
      noFragment: !short.includes('#'),
      aiLabel: document.querySelector('[data-testid=link-ai-label]')?.textContent || '',
      disclosure: document.querySelector('[data-testid=link-ai-disclosure]')?.textContent || '',
      stored: stored.length,
    };
  })()`);

  await evalJs(home, `(() => {
    const input = document.querySelector('[data-testid=link-url-input]');
    const setter = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set;
    setter.call(input, 'https://verify-account.xyz/login?secure=1');
    input.dispatchEvent(new Event('input', { bubbles: true }));
    document.querySelector('[data-testid=link-create-btn]').click();
    return true;
  })()`);
  await waitFor(home, 'document.querySelectorAll("[data-testid=link-list] > div").length >= 2');
  const suspicious = await evalJs(home, `(() => {
    const stored = JSON.parse(localStorage.getItem('rantchit_secure_links') || '[]');
    return { code: stored.find(e => e.targetUrl.includes('verify-account'))?.code || '' };
  })()`);
  await evalJs(home, `document.querySelector('[data-testid="link-list-open-${suspicious.code}"]').click()`);
  await sleep(2500);
  const gate = await evalJs(home, `({ url: location.href, text: (document.body.innerText || '').slice(0, 300), hasDisclosure: /AI-generated/i.test(document.body.innerText || ''), hasConfirm: /I verified this URL/i.test(document.body.innerText || '') })`);
  await evalJs(home, `document.getElementById('confirm-link-btn')?.click()`);
  await sleep(2500);
  const afterConfirm = await evalJs(home, `({ url: location.href, host: location.hostname })`);

  const listTab = await newTab(browser, ORIGIN + '/links');
  await waitFor(listTab, '!!document.querySelector("[data-testid=link-list]")');
  const firstCode = created.shortUrl.split('/').pop();
  await evalJs(listTab, `document.querySelector('[data-testid="link-list-revoke-${firstCode}"]')?.click()`);
  await sleep(800);
  const afterRevoke = await evalJs(listTab, `JSON.parse(localStorage.getItem('rantchit_secure_links') || '[]').length`);

  console.log(JSON.stringify({ homeButton, created, suspiciousCodePresent: !!suspicious.code, gate, afterConfirm, remainingLinks: afterRevoke, cspViolations: home.csp, consoleErrors: home.consoleErrors, errors: home.errors }, null, 2));
  socket.close(); process.exit(0);
})().catch((e) => { console.error(e); process.exit(1); });
