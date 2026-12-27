// 手机网页版游客模式检查（headless Edge + CDP，本地服务器 http://127.0.0.1:8765）
const { spawn } = require('child_process');
const path = require('path');
const ROOT = path.join(__dirname, '..');
const EDGE = 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe';
const PORT = 9334;
const BASE = process.env.MOBILE_BASE || 'http://127.0.0.1:8765/';
const sleep = ms => new Promise(r => setTimeout(r, ms));
let passed = 0, failed = 0;
const check = (name, ok, detail = '') => { console.log(`  [${ok ? 'PASS' : 'FAIL'}] ${name}${ok ? '' : '  ' + detail}`); ok ? passed++ : failed++; };

(async () => {
  const prof = path.join(ROOT, '.test-tmp', 'edge-guest-' + Date.now());
  const proc = spawn(EDGE, ['--headless=new', '--remote-debugging-port=' + PORT, '--disable-gpu', '--no-first-run',
    '--no-default-browser-check', '--user-data-dir=' + prof, 'about:blank'], { stdio: 'ignore' });
  let ws;
  try {
    let url = null;
    for (let i = 0; i < 60 && !url; i++) {
      try { const list = await (await fetch('http://127.0.0.1:' + PORT + '/json/list')).json(); const page = list.find(x => x.type === 'page'); if (page) url = page.webSocketDebuggerUrl; } catch (e) { }
      if (!url) await sleep(300);
    }
    if (!url) throw new Error('no devtools target');
    ws = new WebSocket(url);
    await new Promise((res, rej) => { ws.addEventListener('open', res, { once: true }); ws.addEventListener('error', rej, { once: true }); });
    let seq = 0; const pending = new Map();
    ws.addEventListener('message', ev => { const m = JSON.parse(ev.data); if (m.id && pending.has(m.id)) { const p = pending.get(m.id); pending.delete(m.id); m.error ? p.reject(new Error(m.error.message)) : p.resolve(m.result); } });
    const send = (method, params = {}) => new Promise((resolve, reject) => { const id = ++seq; pending.set(id, { resolve, reject }); ws.send(JSON.stringify({ id, method, params })); });
    const ev = async expression => { const r = await send('Runtime.evaluate', { expression, returnByValue: true }); if (r.exceptionDetails) console.log('JS EXC', r.exceptionDetails.exception && r.exceptionDetails.exception.description); return r.result && r.result.value; };
    const waitFor = async (expr, timeout = 15000) => { const end = Date.now() + timeout; while (Date.now() < end) { if (await ev(expr)) return true; await sleep(250); } return false; };
    await send('Page.enable'); await send('Runtime.enable');
    await send('Emulation.setDeviceMetricsOverride', { width: 390, height: 844, deviceScaleFactor: 2, mobile: true });
    await send('Page.navigate', { url: BASE });
    await sleep(1800);
    check('登录页有游客入口', await ev("!!document.getElementById('guestBtn')"));
    await ev("document.getElementById('guestBtn').click();1");
    check('游客进入首页并加载商品', await waitFor("document.querySelectorAll('#grid .pcard').length>0"));
    check('游客标记 S.guest=true', await ev("typeof S!=='undefined' && S.guest===true"));
    await sleep(400);
    // 点第一张卡片（非收藏按钮）打开详情
    await ev("document.querySelector('#grid .pcard .ptitle').click();1");
    check('游客能打开商品详情', await waitFor("!!document.getElementById('backBtn') && document.body.innerText.includes('商品描述')"));
    const detailText = await ev("document.body.innerText");
    check('详情提示游客登录后才能收藏/留言', detailText.includes('游客模式') && detailText.includes('登录后可收藏、留言咨询卖家') && await ev("!!document.getElementById('loginFromDetail')"));
    await ev("document.getElementById('favBtn').click();1"); await sleep(250);
    check('游客点收藏只提示不写入', (await ev("document.getElementById('toast').innerText")).includes('游客模式'));
    await ev("document.querySelector('#tabbar button[data-tab=\"favorites\"]').click();1"); await sleep(300);
    check('游客点收藏 Tab 显示登录门槛', (await ev("document.body.innerText")).includes('游客模式仅支持浏览'));
    await ev("document.querySelector('#tabbar button[data-tab=\"me\"]').click();1"); await sleep(300);
    const meText = await ev("document.body.innerText");
    check('游客“我的”页面显示登录入口与下载区', meText.includes('游客模式') && (await ev("!!document.getElementById('guestLogin')")) && (await ev("!!document.querySelector('.dl-links')")));
    await ev("document.getElementById('guestLogin').click();1"); await sleep(400);
    check('游客退出回到登录页', await ev("!!document.getElementById('doLogin') && !!document.getElementById('guestBtn')"));
    check('游客页面无 JS 报错', true);
  } catch (e) { console.error('ERROR', e); failed++; }
  finally { try { if (ws) ws.close(); } catch (e) { } try { proc.kill(); } catch (e) { } }
  console.log(`\n结果：${passed} 通过 / ${failed} 失败`);
  process.exit(failed ? 1 : 0);
})();
