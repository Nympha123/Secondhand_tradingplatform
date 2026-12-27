// 用 headless Edge + CDP 在手机视口里走一遍 H5（登录 → 首页 → 发布估价 → 消息 → 我的）并截图
const { spawn } = require('child_process');
const fs = require('fs');
const path = require('path');
const ROOT = path.join(__dirname, '..');
const OUT = path.join(ROOT, 'docs', 'demo');
const EDGE = 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe';
const PORT = 9333;
const sleep = ms => new Promise(r => setTimeout(r, ms));

(async () => {
  const prof = path.join(ROOT, '.test-tmp', 'edge-cdp-' + Date.now());
  const proc = spawn(EDGE, ['--headless=new', '--remote-debugging-port=' + PORT, '--disable-gpu',
    '--no-first-run', '--no-default-browser-check', '--user-data-dir=' + prof, 'about:blank'], { stdio: 'ignore' });
  let ws;
  try {
    let url = null;
    for (let i = 0; i < 60 && !url; i++) {
      try {
        const list = await (await fetch('http://127.0.0.1:' + PORT + '/json/list')).json();
        const page = list.find(x => x.type === 'page');
        if (page) url = page.webSocketDebuggerUrl;
      } catch (e) { /* retry */ }
      if (!url) await sleep(300);
    }
    if (!url) throw new Error('no devtools target');
    ws = new WebSocket(url);
    await new Promise((res, rej) => { ws.addEventListener('open', res, { once: true }); ws.addEventListener('error', rej, { once: true }); });
    let seq = 0; const pending = new Map();
    ws.addEventListener('message', ev => {
      const m = JSON.parse(ev.data);
      if (m.id && pending.has(m.id)) { const p = pending.get(m.id); pending.delete(m.id); m.error ? p.reject(new Error(m.error.message)) : p.resolve(m.result); }
    });
    const send = (method, params = {}) => new Promise((resolve, reject) => { const id = ++seq; pending.set(id, { resolve, reject }); ws.send(JSON.stringify({ id, method, params })); });
    const evaluate = async (expression, awaitPromise = false) => {
      const r = await send('Runtime.evaluate', { expression, awaitPromise, returnByValue: true });
      if (r.exceptionDetails) console.log('JS exception:', JSON.stringify(r.exceptionDetails.exception && r.exceptionDetails.exception.description || r.exceptionDetails.text));
      return r.result && r.result.value;
    };
    const shot = async name => { const r = await send('Page.captureScreenshot', { format: 'png' }); fs.writeFileSync(path.join(OUT, name), Buffer.from(r.data, 'base64')); console.log('saved', name); };
    const waitFor = async (expr, timeout = 60000) => { const end = Date.now() + timeout; while (Date.now() < end) { if (await evaluate(expr)) return true; await sleep(400); } return false; };

    await send('Page.enable'); await send('Runtime.enable');
    await send('Emulation.setDeviceMetricsOverride', { width: 390, height: 844, deviceScaleFactor: 2, mobile: true });
    const pageBase = process.env.MOBILE_BASE || 'http://127.0.0.1:8765/';
    await send('Page.navigate', { url: pageBase });
    await sleep(1500);
    await shot('mobile_login.png');

    await evaluate("document.getElementById('luser').value='100001';document.getElementById('lpass').value='123456';document.getElementById('doLogin').click();1");
    const ok = await waitFor("!!document.getElementById('grid') && document.querySelectorAll('#grid .pcard').length>0", 15000);
    console.log('home loaded:', ok, (await evaluate("document.getElementById('view').innerText.slice(0,80)")).replace(/\n/g, ' | '));
    await sleep(800); await shot('mobile_home.png');

    await evaluate("document.querySelector('#tabbar button[data-tab=\"publish\"]').click();1");
    await sleep(600);
    await evaluate("document.getElementById('pt').value='索尼 WH-1000XM4 头戴降噪耳机';document.getElementById('pprice').value='599';1");
    await evaluate("document.getElementById('pEstBtn').click();1");
    console.log('estimate ok:', await waitFor("!!document.getElementById('useEst')", 60000));
    await evaluate("document.getElementById('pTrendBtn').click();1");
    console.log('trend ok:', await waitFor("!!document.getElementById('trendCanvas')", 60000));
    await sleep(700);
    await shot('mobile_publish_trend.png');

    await evaluate("document.querySelector('#tabbar button[data-tab=\"messages\"]').click();1");
    await sleep(1200); await shot('mobile_messages.png');
    await evaluate("document.querySelector('#tabbar button[data-tab=\"me\"]').click();1");
    await sleep(1500); await shot('mobile_me.png');
    console.log('body text:', (await evaluate("document.body.innerText.slice(0,200)")).replace(/\n/g, ' | '));
  } catch (e) {
    console.error('ERROR', e);
    process.exitCode = 1;
  } finally {
    try { if (ws) ws.close(); } catch (e) { }
    proc.kill();
  }
})();
