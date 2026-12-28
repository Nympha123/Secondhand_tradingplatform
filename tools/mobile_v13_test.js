// V1.3 H5 新功能本地检查：下载中心 / AI 客服 / 我的发布 / 设置 / 排序 / 更新提示（headless Edge + CDP）
const { spawn } = require('child_process');
const path = require('path');
const ROOT = path.join(__dirname, '..');
const EDGE = 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe';
const PORT = 9335;
const BASE = process.env.MOBILE_BASE || 'http://127.0.0.1:8765/';
const sleep = ms => new Promise(r => setTimeout(r, ms));
let passed = 0, failed = 0;
const check = (name, ok, detail = '') => { console.log(`  [${ok ? 'PASS' : 'FAIL'}] ${name}${ok ? '' : '  ' + detail}`); ok ? passed++ : failed++; };

(async () => {
  const prof = path.join(ROOT, '.test-tmp', 'edge-v13-' + Date.now());
  const proc = spawn(EDGE, ['--headless=new', '--remote-debugging-port=' + PORT, '--disable-gpu', '--no-first-run', '--no-default-browser-check', '--user-data-dir=' + prof, 'about:blank'], { stdio: 'ignore' });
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
    const waitFor = async (expr, timeout = 20000) => { const end = Date.now() + timeout; while (Date.now() < end) { try { if (await ev(expr)) return true; } catch (e) { } await sleep(250); } return false; };
    await send('Page.enable'); await send('Runtime.enable');
    await send('Emulation.setDeviceMetricsOverride', { width: 390, height: 844, deviceScaleFactor: 2, mobile: true });
    await send('Page.navigate', { url: BASE });
    await sleep(1500);
    check('登录页加载下载中心（APK + EXE）', await waitFor("!!document.querySelector('#dlLinks .dl-btn') && document.querySelectorAll('#dlLinks .dl-btn').length===2"));
    const loginLinks = await ev("Array.from(document.querySelectorAll('#dlLinks .dl-btn')).map(a=>a.getAttribute('href')+'|'+a.innerText).join('\\n')");
    check('下载链接指向 releases 目录', loginLinks.includes('/releases/CampusTradeMobile-1.4.15.apk') && loginLinks.includes('/releases/CampusTrade-1.4.15-Windows.exe'), loginLinks);

    await ev("document.getElementById('luser').value='100001';document.getElementById('lpass').value='123456';document.getElementById('doLogin').click();1");
    check('登录后首页加载', await waitFor("document.querySelectorAll('#grid .pcard').length>0", 12000));

    // 排序：价格从低到高
    await ev("(function(){const s=document.getElementById('sortSel'); s.value='price_asc'; s.dispatchEvent(new Event('change')); return 1})()");
    await sleep(700);
    const prices = await ev("S.products.map(p=>p.price)");
    check('价格从低到高排序生效', prices.length > 1 && prices.every((v, i) => i === 0 || prices[i - 1] <= v), JSON.stringify(prices.slice(0, 5)));

    // 我的页面 → 下载中心 / 检查更新
    await ev("document.querySelector('#tabbar button[data-tab=\"me\"]').click();1");
    check('“我的”页加载', await waitFor("!!document.getElementById('toMine')"));
    check('登录后的“我的”页有 APK/EXE 下载', await waitFor("document.querySelectorAll('#dlLinks2 .dl-btn').length===2"));
    check('我的页显示网页版本号', (await ev("document.getElementById('versionHint').innerText")).includes('1.4.15'));
    await ev("document.getElementById('checkUpdateBtn').click();1"); await sleep(900);
    check('检查更新：已是最新版本', (await ev("document.getElementById('toast').innerText")).includes('已是最新版本'));

    // 我的发布
    await ev("document.getElementById('toMine').click();1");
    check('我的发布列表渲染', await waitFor("document.querySelectorAll('#mineList .mine-row').length>0"));
    const mineN = await ev("document.querySelectorAll('#mineList .mine-row').length");
    check('我的发布有数据', mineN > 0, 'rows=' + mineN);
    await ev("document.getElementById('backBtn').click();1"); await sleep(300);

    // 设置 / 修改密码 / AI 配置
    await ev("document.getElementById('toSettings').click();1");
    check('设置页（修改密码 + AI 配置）加载', await waitFor("!!document.getElementById('pwdBtn') && !!document.getElementById('aiSave')"));
    const stext = await ev("document.body.innerText");
    check('管理员可编辑 AI 设置', await ev("!document.getElementById('aiSave').disabled") && stext.includes('AI 接口设置'));
    await ev("document.getElementById('backBtn').click();1"); await sleep(300);

    // AI 客服
    await ev("document.getElementById('toAssistant').click();1");
    check('AI 客服页面打开', await waitFor("!!document.getElementById('aiInput')"));
    check('AI 客服有快捷问题', (await ev("document.querySelectorAll('#view [data-q]').length")) >= 3);
    await ev("document.querySelector('#view [data-q]').click();1");
    check('AI 客服返回回答', await waitFor("document.querySelectorAll('#chatList .msg').length>=3", 30000));
    const chatLast = await ev("document.querySelector('#chatList .msg:last-child').innerText");
    check('客服回答非空', chatLast.length > 5, chatLast.slice(0, 80));

    // 返回首页，退出登录
    await ev("document.getElementById('backBtn').click();1"); await sleep(500);
    await ev("document.querySelector('#tabbar button[data-tab=\"me\"]').click();1"); await sleep(800);
    await ev("document.getElementById('logoutBtn').click();1"); await sleep(500);
    check('退出登录回到登录页', await ev("!!document.getElementById('doLogin')"));
  } catch (e) { console.error('ERROR', e); failed++; }
  finally { try { if (ws) ws.close(); } catch (e) { } try { proc.kill(); } catch (e) { } }
  console.log(`\n结果：${passed} 通过 / ${failed} 失败`);
  process.exit(failed ? 1 : 0);
})();
