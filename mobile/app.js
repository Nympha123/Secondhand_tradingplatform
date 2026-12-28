'use strict';
/* 校园易物 移动版/网页版：单页 H5，复用同一套后端 action（经 HTTP /api/<action>） */
const WEB_VERSION = '1.4.61';
const CATEGORY_COLORS = {
  '教材书籍': ['#ECEFEB', '#181B1D'], '数码电子': ['#ECEFEB', '#181B1D'], '生活用品': ['#ECEFEB', '#181B1D'],
  '运动器材': ['#ECEFEB', '#181B1D'], '服饰鞋包': ['#ECEFEB', '#181B1D'], '乐器文娱': ['#ECEFEB', '#181B1D'],
  '其他': ['#ECEFEB', '#181B1D']
};
const CATEGORY_MARKS = { '教材书籍': '书', '数码电子': '数', '生活用品': '生', '运动器材': '运', '服饰鞋包': '衣', '乐器文娱': '乐', '其他': '物' };
const CATS = ['全部', '教材书籍', '数码电子', '生活用品', '运动器材', '服饰鞋包', '乐器文娱', '其他'];
const CONDS = ['全新', '九成新', '八成新', '七成新', '有使用痕迹'];

function initialApiBase() {
  const saved = localStorage.getItem('ct_api') || '';
  const embedded = (typeof window !== 'undefined' && window.__CT_API_BASE__) || '';
  const stale = ['http://10.0.2.2:8765', 'http://10.17.52.69:8765'];
  // 局域网测试 APK 内置了服务器地址；旧版本遗留的错误默认值直接忽略
  if (embedded && (!saved || stale.includes(saved.replace(/\/+$/, '')))) return embedded;
  return saved || embedded || (new URLSearchParams(location.search).get('api') || '');
}

const S = {
  token: localStorage.getItem('ct_token') || '',
  user: JSON.parse(localStorage.getItem('ct_user') || 'null'),
  apiBase: initialApiBase(),
  authTab: 'login',
  tab: 'home',
  keyword: '', semantic: false, category: '全部', condition: '', min_price: '', max_price: '', sort: 'new',
  products: [], homeSub: '', detail: null, detailId: 0, detailMsgs: [], unread: 0,
  pubImage: '', pubThumb: '', pubPreview: '', pubEstimate: null, pubTrend: null,
  inbox: [], stats: null, sentiment: null,
  latestManifest: null, updateNotified: false, mine: [], mineStatus: 'all',
  assistantMsgs: [], assistantProduct: null, assistantBusy: false,
  trades: [], tradeMode: 'buy', tradeBusy: false,
};

const $ = (sel, root = document) => root.querySelector(sel);
const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));
function esc(s) { return String(s == null ? '' : s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c])); }
function toast(msg, ms = 1800) {
  const t = $('#toast'); t.textContent = msg; t.className = 'toast-box'; t.hidden = false;
  clearTimeout(toast._t); toast._t = setTimeout(() => { t.hidden = true; }, ms);
}
function apiBase() {
  if (S.apiBase) return S.apiBase.replace(/\/+$/, '');
  if (location.protocol === 'http:' || location.protocol === 'https:') return location.origin;
  return 'http://10.0.2.2:8765';
}
async function api(action, data = {}, auth = true, timeoutMs = 0) {
  const controller = timeoutMs ? new AbortController() : null;
  const timer = controller ? setTimeout(() => controller.abort(), timeoutMs) : null;
  let res;
  try {
    res = await fetch(apiBase() + '/api/' + action, {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ token: auth ? S.token : null, data }),
      signal: controller ? controller.signal : undefined,
    });
  } catch (e) {
    if (e && e.name === 'AbortError') {
      throw new Error('连接服务器超时，请检查服务器地址、同一 Wi-Fi 和服务器是否启动');
    }
    throw new Error('连接不上服务器，请检查服务器地址（如 http://电脑IP:8765）以及是否同一 Wi-Fi');
  } finally {
    if (timer) clearTimeout(timer);
  }
  let j = null;
  try { j = await res.json(); } catch (e) { throw new Error('服务器返回格式错误'); }
  if (!j || !j.ok) { const err = new Error((j && j.error && j.error.message) || '请求失败'); err.code = j && j.error && j.error.code; throw err; }
  return j.data;
}
function saveAuth() {
  localStorage.setItem('ct_token', S.token || '');
  localStorage.setItem('ct_user', JSON.stringify(S.user || null));
}

/* ============================ 登录 ============================ */
function renderLogin() {
  $('#tabbar').hidden = true;
  const reg = S.authTab === 'register';
  $('#view').innerHTML = `
  <div class="login-page">
    <div class="brand-hero">
      <div class="logo">易</div><h1>校园易物</h1><p>Campus Trade · 校园二手交易平台</p>
    </div>
    <div class="card">
      <div class="tabs"><button id="tabLogin" class="${reg ? '' : 'active'}">登录</button><button id="tabReg" class="${reg ? 'active' : ''}">注册</button></div>
      <label class="field">服务器地址<input id="srv" placeholder="http://192.168.x.x:8765" value="${esc(apiBase())}"></label>
      ${reg ? '' : '<label class="field">数字 ID<input id="luser" placeholder="请输入数字 ID" autocomplete="username"></label>'}
      ${reg ? '<label class="field">昵称<input id="lnick" placeholder="昵称"></label>' : ''}
      <label class="field">密码<input id="lpass" type="password" placeholder="密码" autocomplete="current-password"></label>
      <div class="error" id="lerr"></div>
      <button class="btn primary block" id="doLogin">${reg ? '注册并登录' : '登 录'}</button>
      <button class="btn block ghost" id="guestBtn" style="margin-top:8px">游客</button>
      <p class="hint" style="margin-top:10px">手机请填电脑的局域网 IP（如 http://192.168.1.5:8765）。</p>
    </div>
    <div class="card" style="margin-top:12px">
      <div class="dl-title">下载客户端</div>
      <div class="dl-links" id="dlLinks"><span class="hint">正在获取最新版本…</span></div>
      <p class="hint" style="margin-top:8px">网页版、Android APK、Windows 安装包功能一致；本地版保留在安装包与项目目录中，云端不可用时仍可离线演示。</p>
    </div>
  </div>`;
  renderDownloadLinks();
  if (!S.latestManifest) loadManifest().then(renderDownloadLinks);
  $('#tabLogin').onclick = () => { S.authTab = 'login'; renderLogin(); };
  $('#tabReg').onclick = () => { S.authTab = 'register'; renderLogin(); };
  $('#doLogin').onclick = doLogin;
  $('#lpass').onkeydown = e => { if (e.key === 'Enter') doLogin(); };
  $('#guestBtn').onclick = () => { S.guest = true; S.token = ''; S.user = null; enterApp(); };
}
async function doLogin() {
  const srv = $('#srv').value.trim(); const p = $('#lpass').value;
  const reg = S.authTab === 'register';
  const errEl = $('#lerr'); errEl.textContent = '';
  if (!p) { errEl.textContent = reg ? '请输入密码' : '请输入数字 ID 和密码'; return; }
  if (!reg && !$('#luser').value.trim()) { errEl.textContent = '请输入数字 ID 和密码'; return; }
  if (srv) { S.apiBase = srv.replace(/\/+$/, ''); localStorage.setItem('ct_api', S.apiBase); }
  const btn = $('#doLogin'); btn.disabled = true; btn.textContent = '请稍候…';
  try {
    let loginId = '';
    if (reg) {
      const nick = ($('#lnick') && $('#lnick').value.trim()) || '';
      if (!nick) { errEl.textContent = '请输入昵称'; btn.disabled = false; btn.textContent = '注册并登录'; return; }
      if (p.length < 6) { errEl.textContent = '密码至少 6 位'; btn.disabled = false; btn.textContent = '注册并登录'; return; }
      const created = await api('auth.register', { password: p, nickname: nick }, false, 8000);
      loginId = created.user.username; // 系统自动分配的数字 ID
    } else {
      loginId = $('#luser').value.trim();
    }
    const d = await api('auth.login', { username: loginId, password: p }, false, 8000);
    S.token = d.token; S.user = d.user; S.guest = false; saveAuth();
    enterApp();
    if (reg) toast('注册成功，你的数字 ID：' + loginId, 5000);
  } catch (e) { errEl.textContent = e.message || '登录失败'; btn.disabled = false; btn.textContent = reg ? '注册并登录' : '登 录'; }
}

/* ============================ 框架 / 导航 ============================ */
function enterApp() {
  $('#tabbar').hidden = false;
  bindTabbar();
  S.tab = 'home';
  if (!S.guest) refreshUnread();
  setTab('home');
  loadManifest().then(() => checkForUpdates());
  if (enterApp._timer) clearInterval(enterApp._timer);
  if (!S.guest) enterApp._timer = setInterval(refreshUnread, 15000);
}
let tabsBound = false;
function bindTabbar() {
  if (tabsBound) return; tabsBound = true;
  $$('#tabbar button').forEach(b => b.addEventListener('click', () => {
    if (!S.token && !S.guest) return;
    setTab(b.dataset.tab);
  }));
}
function setTab(tab) {
  S.tab = tab;
  $$('#tabbar button').forEach(b => b.classList.toggle('active', b.dataset.tab === tab));
  window.scrollTo(0, 0);
  if (S.guest && (tab === 'favorites' || tab === 'publish' || tab === 'messages')) { renderGuestGate(tab); return; }
  if (S.guest && tab === 'me') { renderGuestMe(); return; }
  if (tab === 'home') renderHome();
  else if (tab === 'favorites') renderFavorites();
  else if (tab === 'publish') renderPublish();
  else if (tab === 'messages') renderMessages();
  else if (tab === 'me') renderMe();
  else if (tab === 'detail') renderDetail();
  else if (tab === 'mine') renderMine();
  else if (tab === 'trades') renderTrades();
  else if (tab === 'assistant') renderAssistant();
  else if (tab === 'settings') renderSettings();
}
function updateBadge() {
  const b = $('#badge'); if (!b) return;
  b.hidden = !S.unread; b.textContent = S.unread > 99 ? '99+' : S.unread;
}
async function refreshUnread() {
  if (!S.token) return;
  try { const d = await api('message.unread'); S.unread = d.count || 0; updateBadge(); } catch (e) { /* 忽略轮询失败 */ }
}

/* ============================ 版本检测 / 下载中心 ============================ */
async function loadManifest(force) {
  if (S.latestManifest && !force) return S.latestManifest;
  try {
    const r = await fetch('releases/latest.json?ts=' + Date.now(), { cache: 'no-store' });
    if (!r.ok) return null;
    S.latestManifest = await r.json();
  } catch (e) { /* 离线 / file:// 内置页拿不到清单：静默，不影响本地功能 */ }
  return S.latestManifest;
}
function openExternal(url) {
  if (!url) return;
  if (window.AndroidBridge && window.AndroidBridge.openUrl) { window.AndroidBridge.openUrl(url); return; }
  window.open(url, '_blank');
}
function renderDownloadLinks() {
  const boxes = $$('.dl-links'); if (!boxes.length) return;
  const m = S.latestManifest;
  if (!m) { boxes.forEach(box => { box.innerHTML = '<span class="hint">暂未取到下载清单，请稍后刷新</span>'; }); return; }
  const win = m.windows || {}, apk = m.android || {};
  const html = `
    <a class="dl-btn" href="${esc(apk.url || '#')}" target="_blank" rel="noopener">🤖 Android APK <small>v${esc(apk.version || '')}${apk.size ? ' · ' + Math.round(apk.size / 1024) + ' KB' : ''}</small></a>
    <a class="dl-btn" href="${esc(win.url || '#')}" target="_blank" rel="noopener">🪟 Windows EXE <small>v${esc(win.version || '')}${win.size ? ' · ' + (win.size / 1048576).toFixed(1) + ' MB' : ''}</small></a>
    <div class="hint">最新版：v${esc(m.version || '')} · ${esc(m.released_at || '')}。本地版保留在安装包/项目目录，云端不可用时可退回本地运行。</div>`;
  boxes.forEach(box => { box.innerHTML = html; });
}
function compareVersion(a, b) {
  const x = String(a).split('.').map(n => parseInt(n, 10) || 0);
  const y = String(b).split('.').map(n => parseInt(n, 10) || 0);
  for (let i = 0; i < Math.max(x.length, y.length); i++) if ((x[i] || 0) !== (y[i] || 0)) return (x[i] || 0) - (y[i] || 0);
  return 0;
}
async function checkForUpdates(silent) {
  if (silent === undefined) silent = true;
  const m = await loadManifest(true);
  if (!m) { if (!silent) toast('暂时无法获取更新清单（不影响使用）'); return; }
  if (window.AndroidBridge && window.AndroidBridge.getVersionCode) {
    const cur = parseInt(window.AndroidBridge.getVersionCode(), 10) || 0;
    const target = parseInt((m.android || {}).version_code || 0, 10) || 0;
    if (target > cur) showUpdateNotice(m, 'apk');
    else if (!silent) toast('当前已是最新版本 v' + ((m.android || {}).version || ''));
  } else {
    const target = (m.web || {}).version || m.version || '0.0.0';
    if (compareVersion(target, WEB_VERSION) > 0) showUpdateNotice(m, 'web');
    else if (!silent) toast('当前已是最新版本 v' + WEB_VERSION);
  }
}
function showUpdateNotice(m, kind) {
  if (S.updateNotified) return; S.updateNotified = true;
  const info = kind === 'apk' ? (m.android || {}) : { version: (m.web || {}).version || m.version, url: (m.web || {}).url || m.web_url || '' };
  const old = document.getElementById('updateNotice'); if (old) old.remove();
  const div = document.createElement('div');
  div.id = 'updateNotice'; div.className = 'update-notice';
  const notes = (m.notes || []).map(n => '· ' + esc(n)).join('<br>');
  div.innerHTML = `<div class="un-body"><b>发现新版本 v${esc(info.version || '')}</b>
    <div class="hint" style="margin:4px 0">${notes}</div>
    <div class="un-btns"><a class="btn primary small" href="${esc(info.url || '#')}" target="_blank" rel="noopener">立即更新</a>
    <button class="btn small" id="unLater">稍后再说</button></div></div>`;
  document.body.appendChild(div);
  const later = document.getElementById('unLater'); if (later) later.onclick = () => div.remove();
}

/* ============================ 首页 ============================ */
function cardHtml(p) {
  const col = CATEGORY_COLORS[p.category] || CATEGORY_COLORS['其他'];
  const cover = p.thumb ? `<img src="data:image/jpeg;base64,${p.thumb}" alt="">`
    : `<div class="mark" style="color:${col[1]}">${CATEGORY_MARKS[p.category] || '物'}</div>`;
  const statusTag = p.status === 'sold' ? '<span class="status-tag sold">售空</span>'
    : p.status === 'reserved' ? '<span class="status-tag reserved">已预订</span>'
      : '<span class="status-tag on">在售</span>';
  return `<div class="pcard" data-id="${p.id}">
    <div class="pcover" style="background:${col[0]}">${cover}
      <button class="heart ${p.favorited ? 'on' : ''}" data-fav="${p.id}">♥</button></div>
    <div class="pbody"><div class="ptitle">${statusTag}${esc(p.title)}</div>
      <div class="pprice">¥ ${p.price}</div>
      <div class="pmeta"><span>${esc(p.seller_nickname || '')}</span><span>${p.views || 0} 浏览 · ${p.message_count || 0} 留言</span></div></div>
  </div>`;
}
function gridHtml(items) {
  if (!items || !items.length) return '<div class="state-box">这里还什么都没有<br><span class="hint">换个分类或关键词试试</span></div>';
  return items.map(cardHtml).join('');
}
function bindCards(root) {
  root.addEventListener('click', ev => {
    const fav = ev.target.closest('[data-fav]');
    if (fav) { ev.stopPropagation(); toggleFavorite(parseInt(fav.dataset.fav, 10)); return; }
    const card = ev.target.closest('.pcard');
    if (card) openDetail(parseInt(card.dataset.id, 10));
  });
}
function renderHome() {
  $('#view').innerHTML = `
  <div class="searchbar"><input id="q" placeholder="搜索教材、数码、生活用品…" value="${esc(S.keyword)}"><button class="btn primary" id="btnSearch">搜索</button></div>
  <div class="ai-row"><button class="pill" id="btnAI">✦ AI 语义搜索</button>
     <button class="btn small ghost" id="btnReset">重置</button><span class="hint" id="homeSub"></span></div>
  <div class="cats" id="chips">${CATS.map(c => `<button class="cat ${c === S.category ? 'active' : ''}" data-cat="${esc(c)}">${esc(c)}</button>`).join('')}</div>
  <div class="filters">
    <select id="cond"><option value="">全部成色</option>${CONDS.map(c => `<option value="${esc(c)}" ${c === S.condition ? 'selected' : ''}>${esc(c)}</option>`).join('')}</select>
    <input id="pmin" inputmode="numeric" placeholder="最低价" value="${esc(S.min_price)}">
    <span class="hint">—</span>
    <input id="pmax" inputmode="numeric" placeholder="最高价" value="${esc(S.max_price)}">
    <button class="btn primary" id="applyFilter">筛选</button>
  </div>
  <div class="filters" style="margin-top:6px"><select id="sortSel" style="width:auto;flex:1">
    <option value="new" ${S.sort === 'new' ? 'selected' : ''}>排序：最新发布</option>
    <option value="price_asc" ${S.sort === 'price_asc' ? 'selected' : ''}>价格从低到高</option>
    <option value="price_desc" ${S.sort === 'price_desc' ? 'selected' : ''}>价格从高到低</option>
    <option value="views_desc" ${S.sort === 'views_desc' ? 'selected' : ''}>浏览最多</option>
  </select></div>
  <div class="sub" id="homeSub2"></div>
  <div class="grid" id="grid"></div>`;
  bindCards($('#grid'));
  $('#btnSearch').onclick = () => { S.keyword = $('#q').value.trim(); S.semantic = false; loadHome(); };
  $('#q').onkeydown = e => { if (e.key === 'Enter') { S.keyword = $('#q').value.trim(); S.semantic = false; loadHome(); } };
  $('#btnAI').onclick = () => { S.keyword = $('#q').value.trim(); if (!S.keyword) { toast('先用一句话描述你想找的东西'); return; } S.semantic = true; loadHome(); };
  $('#btnReset').onclick = () => { S.keyword = ''; S.semantic = false; S.category = '全部'; S.condition = ''; S.min_price = ''; S.max_price = ''; renderHome(); };
  $$('#chips .cat').forEach(b => b.onclick = () => { S.category = b.dataset.cat; S.semantic = false; loadHome(true); });
  $('#applyFilter').onclick = () => {
    S.condition = $('#cond').value; S.min_price = $('#pmin').value.trim(); S.max_price = $('#pmax').value.trim(); S.semantic = false; loadHome(true);
  };
  $('#sortSel').onchange = e => { S.sort = e.target.value; S.semantic = false; loadHome(); };
  loadHome();
}
async function loadHome(refreshChips) {
  const grid = $('#grid'); if (!grid) return;
  grid.innerHTML = '<div class="state-box">加载中…</div>';
  try {
    let items = []; let sub = '';
    if (S.semantic) {
      const d = await api('search.semantic', { query: S.keyword }, true).catch(async e => { if (e.code === 'AUTH_REQUIRED') return api('search.semantic', { query: S.keyword }, false); throw e; });
      items = d.items || [];
      const it = d.intent || {}; const bits = ['「' + (it.keywords || S.keyword) + '」'];
      if (it.category) bits.push(it.category); if (it.condition) bits.push(it.condition);
      if (it.min_price != null) bits.push('≥¥' + it.min_price); if (it.max_price != null) bits.push('≤¥' + it.max_price);
      sub = `${items.length} 条 · ${d.source === 'ai' ? 'AI 重排' : '关键词匹配'} · 理解为：${bits.join(' ')}`;
    } else {
      const params = { category: S.category, keyword: S.keyword, condition: S.condition, min_price: S.min_price || null, max_price: S.max_price || null, sort: S.sort };
      const d = await api('product.list', params, !!S.token);
      items = d.items || [];
      sub = (S.keyword || S.category !== '全部' || S.condition || S.min_price || S.max_price) ? `${d.total} 件商品` : `在售 ${d.total} 件`;
    }
    const s2 = $('#homeSub2'); if (s2) s2.textContent = sub;
    const g = $('#grid'); if (g) g.innerHTML = gridHtml(items);
    S.products = items;
    if (refreshChips) { $$('#chips .cat').forEach(b => b.classList.toggle('active', b.dataset.cat === S.category)); }
  } catch (e) {
    const g = $('#grid'); if (g) g.innerHTML = `<div class="state-box">加载失败：${esc(e.message)}</div>`;
  }
}
async function toggleFavorite(id) {
  try {
    const d = await api('favorite.toggle', { product_id: id });
    toast(d.favorited ? '已收藏' : '已取消收藏');
    const p = S.products.find(x => x.id === id); if (p) p.favorited = d.favorited;
    if (S.tab === 'home') { const g = $('#grid'); if (g) g.innerHTML = gridHtml(S.products); }
    else if (S.tab === 'favorites') renderFavorites(); else if (S.tab === 'detail') { S.detail.favorited = d.favorited; renderDetail(); }
    refreshUnread();
  } catch (e) { toast(e.message); }
}

/* ============================ 详情 ============================ */
async function openDetail(id) {
  try {
    const d = await api('product.get', { product_id: id });
    S.detail = d.product; S.detailId = id;
    if (S.guest) { S.detailMsgs = []; }
    else { const m = await api('message.list', { product_id: id }); S.detailMsgs = m.items || []; }
    S.tab = 'detail'; renderDetail(); if (!S.guest) refreshUnread();
  } catch (e) { toast(e.message); }
}
function renderDetail() {
  const p = S.detail; if (!p) return;
  const col = CATEGORY_COLORS[p.category] || CATEGORY_COLORS['其他'];
  const cover = p.image ? `<img src="data:image/jpeg;base64,${p.image}" alt="">`
    : `<span class="mark" style="color:${col[1]}">${CATEGORY_MARKS[p.category] || '物'}</span>`;
  const nextMap = { on_sale: ['reserved', '标记已预订'], reserved: ['sold', '标记已售出'], sold: ['on_sale', '重新上架'] };
  const nxt = nextMap[p.status] || nextMap.on_sale;
  const canBuy = !S.guest && !p.is_owner && p.status === 'on_sale';
  const msgs = S.guest ? '<div class="hint">👀 游客模式：登录后可查看留言并咨询卖家</div>'
    : S.detailMsgs.length ? S.detailMsgs.map(m => `
    <div class="msg ${m.mine ? 'mine' : 'other'}">${m.mine ? '' : `<div class="who">${esc(m.from_nickname)}</div>`}
      <div>${esc(m.content)}</div>
      <div class="meta">${esc((m.created_at || '').slice(5, 16))}</div></div>`).join('')
    : '<div class="hint">' + (p.is_owner ? '还没有买家留言，有人咨询后可以在这里回复' : '还没有留言，来问问成色、配件或价格吧') + '</div>';
  $('#view').innerHTML = `
  <div class="topbar"><button class="back" id="backBtn">‹</button><div class="page-title" style="margin:0">商品详情</div></div>
  <div class="detail-cover" style="background:${col[0]}">${cover}</div>
  <div class="detail-head"><h2 class="detail-title">${esc(p.title)}</h2></div>
  <div style="margin-top:6px"><span class="price">¥ ${p.price}</span></div>
  <div class="hint" style="margin-top:2px">${p.views} 次浏览</div>
  <div class="detail-actions">
    ${canBuy ? '<button class="btn primary" id="buyBtn">立即购买</button>' : ''}
    <button class="btn small ghost" id="favBtn">${p.favorited ? '♥ 已收藏' : '♡ 收藏'}</button>
  </div>
  <div class="box"><h3>卖家 · ${esc(p.seller ? p.seller.nickname : '')}</h3><div class="hint">建议在图书馆、食堂等人多处当面交易，验货后再付款。</div>
    ${S.guest ? '' : '<button class="btn small ghost" id="aiBtn" style="margin-top:6px">🤖 问问 AI 客服</button>'}</div>
  <div class="box"><h3>商品描述</h3><div class="desc">${esc(p.description || '卖家没有填写描述。')}</div></div>
  ${p.is_owner ? `<div class="status-row"><button class="btn small" id="statusBtn">${nxt[1]}</button><button class="btn small danger" id="delBtn">下架商品</button></div>` : ''}
  <div class="box"><h3>留言咨询 <span class="hint">${S.detailMsgs.length} 条</span></h3><div class="msglist" id="msglist">${msgs}</div>
  ${S.guest ? '<div class="hint" style="margin-top:8px">登录后可收藏、留言咨询卖家。</div><button class="btn small primary" id="loginFromDetail" style="margin-top:6px">去登录 / 注册</button>' : `<div class="input-row"><input id="msgInput" placeholder="${p.is_owner ? '回复买家的留言…' : '问问成色、配件、能不能便宜…'}" ${p.is_owner && !S.detailMsgs.length ? 'disabled' : ''}>
      <button class="btn primary" id="sendBtn" ${p.is_owner && !S.detailMsgs.length ? 'disabled' : ''}>发送</button></div>`}</div>`;
  $('#backBtn').onclick = () => setTab('home');
  $('#favBtn').onclick = () => { if (S.guest) toast('游客模式仅可浏览，登录后可收藏'); else toggleFavorite(p.id); };
  if ($('#buyBtn')) $('#buyBtn').onclick = () => buyNow(p);
  if ($('#aiBtn')) $('#aiBtn').onclick = () => openAssistant(p);
  if ($('#loginFromDetail')) $('#loginFromDetail').onclick = exitGuest;
  const ml = $('#msglist'); if (ml) ml.scrollTop = ml.scrollHeight;
  if ($('#sendBtn')) $('#sendBtn').onclick = sendMessage;
  if ($('#msgInput')) $('#msgInput').onkeydown = e => { if (e.key === 'Enter') sendMessage(); };
  if (p.is_owner) {
    $('#statusBtn').onclick = async () => {
      if (nxt[0] === 'sold') { await sellWithBuyer(p); return; }
      try { const d = await api('product.set_status', { product_id: p.id, status: nxt[0] }); toast('状态已改为：' + d.status_text); openDetail(p.id); } catch (e) { toast(e.message); }
    };
    $('#delBtn').onclick = async () => {
      if (!confirm('确定下架「' + p.title + '」吗？')) return;
      try { await api('product.delete', { product_id: p.id }); toast('已下架'); setTab('home'); } catch (e) { toast(e.message); }
    };
  }
}
async function buyNow(p) {
  try {
    const me = await api('auth.me');
    const coins = Number(me.stats && me.stats.coins) || 0;
    const price = Number(p.price) || 0;
    if (coins < price) { toast('硬币不足：需要 ' + price + '，当前 ' + coins + ' 硬币'); return; }
    if (!confirm('确认购买「' + p.title + '」？\n将用硬币支付 ' + price + '（当前 ' + coins + ' 硬币，支付后 ' + (coins - price) + ' 硬币）')) return;
    await api('trade.buy', { product_id: p.id });
    toast('支付成功，交易已记录到交易历史');
    await openDetail(p.id);
  } catch (e) { toast(e.message); }
}
async function sellWithBuyer(p) {
  try {
    const d = await api('trade.candidates', { product_id: p.id });
    const items = d.items || [];
    const hint = items.length
      ? items.map(x => `${x.id}  ${x.nickname} @${x.username}（留言 ${x.message_count} · 收藏 ${x.favorite_count}）`).join('\n')
      : '暂无留言/收藏用户，请直接输入买家数字 ID';
    const val = prompt('选择成交买家：输入买家数字 ID\n' + hint, items.length ? String(items[0].id) : '');
    if (val === null) return;
    const buyerId = parseInt(val.trim(), 10);
    if (!buyerId) { toast('请输入买家数字 ID'); return; }
    await api('trade.create', { product_id: p.id, buyer_id: buyerId });
    toast('已成交，交易记录已生成');
    await openDetail(p.id);
  } catch (e) { toast(e.message); }
}
async function sendMessage() {
  const inp = $('#msgInput'); if (!inp) return; const content = inp.value.trim(); if (!content) return;
  inp.disabled = true; $('#sendBtn').disabled = true;
  try {
    const d = await api('message.send', { product_id: S.detailId, content });
    inp.value = ''; toast('已发送');
    await openDetail(S.detailId);
  } catch (e) { toast(e.message); inp.disabled = false; $('#sendBtn').disabled = false; }
}

/* ============================ AI 客服 ============================ */
function openAssistant(product) {
  S.assistantProduct = product || null;
  S.assistantBack = product ? 'detail' : 'me';
  const hello = (product && product.title) ? `你好，我是校园易物的 AI 助手。关于「${product.title}」或交易流程，有什么想问的？`
    : '你好，我是校园易物的 AI 助手。交易流程、商品情况、售后规则都可以问我～';
  S.assistantMsgs = [{ mine: false, name: 'AI 助手', text: hello }];
  S.assistantBusy = false;
  S.tab = 'assistant';
  renderAssistant();
}
function renderAssistant() {
  const p = S.assistantProduct;
  const quick = ['怎么当面交易？', '价格能便宜吗？', '可以退货吗？'];
  const bubbles = S.assistantMsgs.map(m => `<div class="msg ${m.mine ? 'mine' : 'other'}">${m.mine ? '' : `<div class="who">${esc(m.name || 'AI 助手')}</div>`}<div>${esc(m.text).replace(/\n/g, '<br>')}</div></div>`).join('');
  $('#view').innerHTML = `
  <div class="topbar"><button class="back" id="backBtn">‹</button><div class="page-title" style="margin:0">AI 客服</div><span class="hint" style="margin-left:auto">大模型 / 本地知识库兜底</span></div>
  <div class="box"><div class="hint" style="margin-bottom:8px">${p ? '当前商品：' + esc(p.title) : '交易流程与规则咨询'}</div>
    <div class="msglist" id="chatList" style="max-height:none">${bubbles}</div>
    <div class="chips" style="margin-top:10px">${quick.map(q => `<button class="chip" data-q="${esc(q)}">${esc(q)}</button>`).join('')}</div>
    <div class="input-row"><input id="aiInput" placeholder="${S.assistantBusy ? 'AI 正在思考…' : '输入你的问题…'}" ${S.assistantBusy ? 'disabled' : ''}><button class="btn primary" id="aiSend" ${S.assistantBusy ? 'disabled' : ''}>发送</button></div>
    ${p ? '<button class="btn small ghost" id="toSeller" style="margin-top:8px">去给卖家留言提问 →</button>' : ''}</div>`;
  $('#backBtn').onclick = () => { if (S.assistantBack === 'detail' && S.detail && S.detail.id === (p && p.id)) setTab('detail'); else setTab('me'); };
  $('#aiSend').onclick = () => { const v = $('#aiInput').value; $('#aiInput').value = ''; sendAssistant(v); };
  $('#aiInput').onkeydown = e => { if (e.key === 'Enter') { const v = e.target.value; e.target.value = ''; sendAssistant(v); } };
  $$('#view [data-q]').forEach(b => b.onclick = () => sendAssistant(b.dataset.q));
  if ($('#toSeller')) $('#toSeller').onclick = () => { if (p) openDetail(p.id); };
  const cl = $('#chatList'); if (cl) cl.scrollTop = cl.scrollHeight;
}
async function sendAssistant(question) {
  const q = (question || '').trim(); if (!q || S.assistantBusy) return;
  const history = S.assistantMsgs.slice(-12).map(m => ({ role: m.mine ? 'user' : 'assistant', content: m.text }));
  S.assistantMsgs.push({ mine: true, text: q }); S.assistantBusy = true; renderAssistant();
  try {
    const payload = { question: q, history };
    if (S.assistantProduct && S.assistantProduct.id) payload.product_id = S.assistantProduct.id;
    const d = await api('ai.chat', payload);
    S.assistantMsgs.push({ mine: false, name: 'AI 助手', text: d.answer || '' });
  } catch (e) {
    S.assistantMsgs.push({ mine: false, name: 'AI 助手', text: '（请求失败）' + e.message });
  }
  S.assistantBusy = false; renderAssistant();
}

/* ============================ 收藏 ============================ */
async function renderFavorites() {
  $('#view').innerHTML = '<div class="page-title">我的收藏 </div><div id="favgrid"><div class="state-box">加载中…</div></div>';
  try {
    const d = await api('favorite.list');
    const items = d.items || [];
    $('#favgrid').innerHTML = items.length ? `<div class="grid">${items.map(cardHtml).join('')}</div>`
      : '<div class="state-box">还没有收藏任何商品<br><span class="hint">在商品卡片上点 ♥ 就能收藏</span></div>';
    bindCards($('#favgrid'));
  } catch (e) { $('#favgrid').innerHTML = `<div class="state-box">${esc(e.message)}</div>`; }
}

/* ============================ 发布 + 估价 + 价格走势 ============================ */
function renderPublish() {
  S.pubImage = ''; S.pubThumb = ''; S.pubPreview = ''; S.pubEstimate = null; S.pubTrend = null;
  $('#view').innerHTML = `
  <div class="page-title">发布二手商品</div>
  <div class="card">
    <label class="field">商品名称<input id="pt" maxlength="40" placeholder="例如：索尼 WH-1000XM4 头戴降噪耳机"></label>
    <div style="display:flex;gap:8px">
      <label class="field" style="flex:1">分类<select id="pcat">${CATS.slice(1).map(c => `<option>${esc(c)}</option>`).join('')}</select></label>
      <label class="field" style="flex:1">成色<select id="pcond">${CONDS.map(c => `<option ${c === '九成新' ? 'selected' : ''}>${esc(c)}</option>`).join('')}</select></label>
    </div>
    <label class="field">价格（元）<input id="pprice" type="number" inputmode="decimal" min="0" step="1" value=""></label>
    <label class="field">标签（逗号分隔，选填）<input id="ptags" placeholder="耳机,降噪,索尼"></label>
    <div style="display:flex;gap:8px;align-items:center">
      <label class="btn small ghost" style="display:inline-block">选择图片…<input id="pfile" type="file" accept="image/*" style="display:none"></label>
      <span class="hint" id="pimgHint">图片可选</span>
    </div>
    <div id="pprevBox"></div>
    <div class="status-row">
      <button class="btn small" id="pEstBtn">AI 估价</button>
      <button class="btn small" id="pTrendBtn">价格走势</button>
    </div>
    <div id="pEstBox"></div>
    <div id="pTrendBox"></div>
    <label class="field" style="margin-top:10px">商品描述
      <textarea id="pdesc" placeholder="介绍成色、使用时长、配件、交易方式……"></textarea></label>
    <div style="display:flex;gap:8px">
      <button class="btn small" id="pDescBtn">AI 生成描述</button>
      <span class="hint" id="pDescHint" style="align-self:center"></span>
    </div>
    <div class="error" id="perr"></div>
    <button class="btn primary block" id="pSubmit" style="margin-top:6px">发 布</button>
  </div>`;
  $('#pfile').onchange = async ev => {
    const f = ev.target.files[0]; if (!f) return;
    try {
      const r = await compressImage(f);
      S.pubImage = r.full; S.pubThumb = r.thumb; S.pubPreview = r.preview;
      $('#pprevBox').innerHTML = `<img class="preview" src="${r.preview}">`;
      $('#pimgHint').textContent = '已选择图片，将随商品一起上传';
    } catch (e) { $('#perr').textContent = '图片读取失败'; }
  };
  $('#pDescBtn').onclick = async () => {
    const title = $('#pt').value.trim(); if (!title) { $('#perr').textContent = '请先填写商品名称'; return; }
    const b = $('#pDescBtn'); b.disabled = true; b.textContent = '生成中…';
    try {
      const d = await api('ai.describe', { title, category: $('#pcat').value, condition: $('#pcond').value, price: parseFloat($('#pprice').value) || 0 });
      $('#pdesc').value = d.description; $('#pDescHint').textContent = d.source === 'ai' ? 'AI 生成' : '本地模板';
    } catch (e) { $('#pDescHint').textContent = e.message; }
    b.disabled = false; b.textContent = 'AI 生成描述';
  };
  $('#pEstBtn').onclick = async () => {
    const title = $('#pt').value.trim(); if (!title) { $('#perr').textContent = '请先填写商品名称'; return; }
    const b = $('#pEstBtn'); b.disabled = true; b.textContent = '估价中…';
    try {
      const d = await api('ai.estimate', { title, category: $('#pcat').value, condition: $('#pcond').value, description: $('#pdesc').value });
      S.pubEstimate = d;
      $('#pEstBox').innerHTML = `<div class="est-box"><div class="est-price">¥ ${d.low} – ¥ ${d.high}</div>
        <div>${esc(d.reason || '')}</div><div class="hint">来源：${d.source === 'ai' ? 'AI 模型' : '本地参考（同分类在售价）'}</div>
        <button class="btn small primary" id="useEst" style="margin-top:6px">采用建议价 ¥ ${Math.round((d.low + d.high) / 2)}</button></div>`;
      $('#useEst').onclick = () => { $('#pprice').value = Math.round((d.low + d.high) / 2); toast('已采用建议价'); };
    } catch (e) { $('#perr').textContent = e.message; }
    b.disabled = false; b.textContent = 'AI 估价';
  };
  $('#pTrendBtn').onclick = async () => {
    const title = $('#pt').value.trim(); if (!title) { $('#perr').textContent = '请先填写商品名称'; return; }
    const b = $('#pTrendBtn'); b.disabled = true; b.textContent = '分析中…';
    try {
      const d = await api('ai.price_trend', { title, category: $('#pcat').value, condition: $('#pcond').value, description: $('#pdesc').value });
      S.pubTrend = d;
      $('#pTrendBox').innerHTML = `<div class="est-box"><div><b>新品市场价 ¥${d.new_price}</b> · 本商品估价 ¥${d.low} – ¥${d.high}</div>
        <canvas id="trendCanvas"></canvas>
        <div class="hint">${esc(d.note || '')}（来源：${d.source === 'ai' ? 'AI 模型' : '本地规则估算'}）</div></div>`;
      drawTrend($('#trendCanvas'), d.points || []);
    } catch (e) { $('#perr').textContent = e.message; }
    b.disabled = false; b.textContent = '价格走势';
  };
  $('#pSubmit').onclick = async () => {
    const title = $('#pt').value.trim(); if (title.length < 2) { $('#perr').textContent = '商品名称至少 2 个字'; return; }
    const price = parseFloat($('#pprice').value); if (!(price > 0)) { $('#perr').textContent = '请填写价格'; return; }
    const payload = { title, description: $('#pdesc').value.trim(), price, category: $('#pcat').value, condition: $('#pcond').value, tags: $('#ptags').value.trim() };
    if (S.pubImage) { payload.image_b64 = S.pubImage; payload.thumb_b64 = S.pubThumb; }
    const b = $('#pSubmit'); b.disabled = true; b.textContent = '发布中…';
    try { await api('product.publish', payload); toast('发布成功，已上架'); S.tab = 'home'; setTab('home'); }
    catch (e) { $('#perr').textContent = e.message; b.disabled = false; b.textContent = '发 布'; }
  };
  if (refreshPublishExtras._est) {} /* noop */
}
function compressImage(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => {
      const img = new Image();
      img.onload = () => {
        const max = 1000; let w = img.width, h = img.height;
        if (w > max || h > max) { const r = Math.min(max / w, max / h); w = Math.round(w * r); h = Math.round(h * r); }
        const c = document.createElement('canvas'); c.width = w; c.height = h;
        const g = c.getContext('2d'); g.fillStyle = '#fff'; g.fillRect(0, 0, w, h); g.drawImage(img, 0, 0, w, h);
        const full = c.toDataURL('image/jpeg', 0.82).split(',')[1];
        const tw = Math.min(300, w), th = Math.round(h * tw / w);
        const c2 = document.createElement('canvas'); c2.width = tw; c2.height = th;
        const g2 = c2.getContext('2d'); g2.fillStyle = '#fff'; g2.fillRect(0, 0, tw, th); g2.drawImage(img, 0, 0, tw, th);
        const thumb = c2.toDataURL('image/jpeg', 0.78).split(',')[1];
        resolve({ full, thumb, preview: 'data:image/jpeg;base64,' + thumb });
      };
      img.onerror = reject; img.src = reader.result;
    };
    reader.onerror = reject; reader.readAsDataURL(file);
  });
}
function drawTrend(canvas, points) {
  if (!canvas || !points || !points.length) return;
  const dpr = window.devicePixelRatio || 1;
  const w = canvas.clientWidth || 340, h = 220;
  canvas.width = Math.round(w * dpr); canvas.height = Math.round(h * dpr);
  const ctx = canvas.getContext('2d'); ctx.scale(dpr, dpr);
  ctx.clearRect(0, 0, w, h);
  const left = 46, right = 14, top = 26, bottom = 24, pw = w - left - right, ph = h - top - bottom;
  const vals = points.flatMap(p => [p.new, p.used]);
  let vmax = Math.max.apply(null, vals) * 1.12, vmin = Math.min.apply(null, vals) * 0.85;
  if (vmax <= vmin) vmax = vmin + 1;
  ctx.font = '11px sans-serif'; ctx.textAlign = 'right'; ctx.textBaseline = 'middle';
  for (let i = 0; i < 5; i++) {
    const y = top + ph * i / 4;
    ctx.strokeStyle = '#edeff5'; ctx.beginPath(); ctx.moveTo(left, y); ctx.lineTo(left + pw, y); ctx.stroke();
    ctx.fillStyle = '#7a8194'; ctx.fillText(Math.round(vmax - (vmax - vmin) * i / 4), left - 6, y);
  }
  const n = points.length;
  const xs = i => left + pw * i / Math.max(1, n - 1);
  const ys = v => top + ph * (1 - (v - vmin) / (vmax - vmin));
  ctx.textAlign = 'center';
  points.forEach((p, i) => { ctx.fillStyle = '#7a8194'; ctx.fillText(p.month, xs(i), top + ph + 14); });
  [['new', '#1570ef', '新品市场价'], ['used', '#f79009', '本商品估价']].forEach(([key, color, label]) => {
    ctx.strokeStyle = color; ctx.fillStyle = color; ctx.lineWidth = 2;
    ctx.beginPath(); points.forEach((p, i) => { const x = xs(i), y = ys(p[key]); i ? ctx.lineTo(x, y) : ctx.moveTo(x, y); }); ctx.stroke();
    points.forEach((p, i) => { ctx.beginPath(); ctx.arc(xs(i), ys(p[key]), 3, 0, Math.PI * 2); ctx.fill(); });
  });
  ctx.textAlign = 'left'; ctx.font = '11px sans-serif';
  ctx.fillStyle = '#1570ef'; ctx.fillText('● 新品市场价', left, 12);
  ctx.fillStyle = '#f79009'; ctx.fillText('● 本商品估价', left + 96, 12);
}

/* ============================ 消息 ============================ */
async function renderMessages() {
  $('#view').innerHTML = '<div class="page-title">我的消息 <small id="mSub"></small></div><div id="inbox"><div class="state-box">加载中…</div></div>';
  try {
    const d = await api('message.inbox');
    S.inbox = d.items || [];
    $('#mSub').textContent = d.unread ? `${S.inbox.length} 个会话 · ${d.unread} 条未读` : `${S.inbox.length} 个会话`;
    $('#inbox').innerHTML = S.inbox.length ? S.inbox.map(c => `
      <div class="mrow" data-id="${c.product_id}">
        <div class="mtxt"><div class="mtitle">${esc(c.title)}</div>
          <div class="mlast">${c.last_is_mine ? '我：' : esc(c.last_from) + '：'}${esc(c.last_content || '')}</div></div>
        <div style="text-align:right"><div class="mtime">${esc((c.last_time || '').slice(5, 16))}</div>
          ${c.unread ? `<span class="unread-dot">${c.unread} 未读</span>` : '<span class="hint">已读</span>'}</div>
      </div>`).join('') : '<div class="state-box">还没有消息<br><span class="hint">在商品详情页给卖家留个言，对方回复后会出现在这里</span></div>';
    $$('#inbox .mrow').forEach(r => r.onclick = () => openDetail(parseInt(r.dataset.id, 10)));
    S.unread = d.unread || 0; updateBadge();
  } catch (e) { $('#inbox').innerHTML = `<div class="state-box">${esc(e.message)}</div>`; }
}

/* ============================ 游客模式 ============================ */
function exitGuest() {
  S.guest = false; S.token = ''; S.user = null; S.tab = 'home'; S.latestManifest = null;
  renderLogin();
}
function renderGuestGate(tab) {
  const titles = { favorites: '我的收藏', publish: '发布商品', messages: '我的消息' };
  $('#view').innerHTML = `<div class="page-title">${titles[tab] || '需要登录'}</div>
    <div class="box"><div class="state-box">👀 游客模式仅支持浏览商品与智能搜索<br><span class="hint">登录后可以使用收藏、发布、留言与 AI 客服</span></div>
      <button class="btn primary block" id="gateLogin">去登录 / 注册</button>
      <button class="btn block ghost" id="gateBack" style="margin-top:8px">继续逛逛</button></div>`;
  $('#gateLogin').onclick = exitGuest;
  $('#gateBack').onclick = () => setTab('home');
}
function renderGuestMe() {
  $('#view').innerHTML = `<div class="page-title">我的 <small>游客模式</small></div>
    <div class="card"><div style="display:flex;gap:12px;align-items:center"><div class="avatar">游</div>
      <div><div style="font-size:18px;font-weight:700">游客</div><div class="hint">仅可浏览商品、筛选、智能搜索与查看详情</div></div></div>
      <div class="hint" style="margin-top:8px">登录后可使用：收藏、发布、留言咨询、我的发布、交易历史、AI 客服。</div>
      <button class="btn primary block" id="guestLogin" style="margin-top:10px">登录 / 注册</button></div>
    <div class="box"><h3>下载客户端</h3><div class="dl-links"><span class="hint">正在获取最新版本…</span></div></div>`;
  $('#guestLogin').onclick = exitGuest;
  if (!S.latestManifest) loadManifest().then(renderDownloadLinks); else renderDownloadLinks();
}

/* ============================ 我的 ============================ */
async function renderMe() {
  if (S.guest) { renderGuestMe(); return; }
  $('#view').innerHTML = '<div class="page-title">我的</div><div id="mebox"><div class="state-box">加载中…</div></div>';
  try {
    const me = await api('auth.me');
    S.stats = me.stats || {}; S.user = me.user || S.user; saveAuth();
    const u = me.user || {};
    const initial = esc((u.nickname || u.username || '?').slice(0, 1));
    const avatar = u.avatar ? `<img src="data:image/jpeg;base64,${u.avatar}" alt="">` : initial;
    const stats = [
      ['发布', me.stats.products], ['收藏', me.stats.favorites], ['收到留言', me.stats.messages],
      ['信誉', me.stats.credit], ['硬币', me.stats.coins],
    ];
    $('#mebox').innerHTML = `
      <div class="card">
        <div class="user-head">
          <div class="avatar" id="avatarWrap" title="点击更换头像">${avatar}</div>
          <input type="file" id="avatarFile" accept="image/*" style="display:none">
          <div><div style="font-size:18px;font-weight:700">${esc(u.nickname)}</div>
            <div class="hint">@${esc(u.username)} · 注册于 ${esc((u.created_at || '').slice(0, 10))}</div>
            <div class="hint">点击头像可更换</div></div>
        </div>
        <div class="stats">${stats.map(([k, v]) => `<div><b${k === '硬币' ? ' style="color:#9A6A00"' : ''}>${v == null ? '—' : v}</b><span>${k}</span></div>`).join('')}</div>
      </div>
      <div class="box"><h3>更多功能</h3>
        <div class="chips">
          <button class="chip action" id="toMine">📦 我的发布</button>
          <button class="chip action" id="toTrades">🧾 交易历史</button>
          <button class="chip action" id="toAssistant">🤖 AI 客服</button>
          <button class="chip action" id="toSettings">⚙️ 设置 / 修改密码</button>
          <button class="chip action" id="checkUpdateBtn">🔄 检查更新</button>
        </div>
        <div class="hint" id="versionHint" style="margin-top:6px">${(window.AndroidBridge && window.AndroidBridge.getVersionName) ? 'Android 客户端 v' + esc(window.AndroidBridge.getVersionName()) : '网页版 v' + WEB_VERSION}</div>
      </div>
      <div class="box"><h3>下载客户端</h3><div class="dl-links" id="dlLinks2"><span class="hint">正在获取最新版本…</span></div></div>
      <div class="box"><h3>服务器</h3><div class="hint">${esc(apiBase())}</div>
        <button class="btn small danger" id="logoutBtn" style="margin-top:8px">退出登录</button></div>`;
    $('#avatarWrap').onclick = () => $('#avatarFile').click();
    $('#avatarFile').onchange = async ev => {
      const f = ev.target.files[0]; if (!f) return;
      try {
        const b64 = await compressAvatar(f);
        const d = await api('auth.set_avatar', { avatar: b64 });
        S.user.avatar = d.avatar; saveAuth(); toast('头像已更新'); await renderMe();
      } catch (e) { toast(e.message || '头像上传失败'); }
    };
    $('#logoutBtn').onclick = async () => {
      try { await api('auth.logout'); } catch (e) {}
      S.token = ''; S.user = null; saveAuth(); S.tab = 'home'; S.latestManifest = null; renderLogin();
    };
    $('#toMine').onclick = () => { S.mine = []; S.tab = 'mine'; renderMine(); };
    $('#toTrades').onclick = () => { S.tradeMode = 'buy'; setTab('trades'); };
    $('#toAssistant').onclick = () => openAssistant(null);
    $('#toSettings').onclick = () => { S.tab = 'settings'; renderSettings(); };
    $('#checkUpdateBtn').onclick = () => checkForUpdates(false);
    if (!S.latestManifest) loadManifest().then(renderDownloadLinks); else renderDownloadLinks();
  } catch (e) { $('#mebox').innerHTML = `<div class="state-box">${esc(e.message)}</div>`; }
}

/* ============================ 交易历史 / 五星评分 ============================ */
async function renderTrades() {
  $('#view').innerHTML = `
    <div class="topbar"><button class="back" id="backBtn">‹</button><div class="page-title" style="margin:0">交易历史</div></div>
    <div class="tabs trade-tabs">
      <button id="tradeBuy" class="${S.tradeMode === 'buy' ? 'active' : ''}">我买到的</button>
      <button id="tradeSell" class="${S.tradeMode === 'sell' ? 'active' : ''}">我卖出的</button>
    </div>
    <div class="hint" style="margin-bottom:8px">交易完成后可以给本次交易打 1–5 星，评分会计入对方的信誉值。</div>
    <div id="tradeList"><div class="state-box">加载中…</div></div>`;
  $('#backBtn').onclick = () => setTab('me');
  $('#tradeBuy').onclick = () => { S.tradeMode = 'buy'; drawTrades(); };
  $('#tradeSell').onclick = () => { S.tradeMode = 'sell'; drawTrades(); };
  try {
    const d = await api('trade.list');
    S.trades = d.items || [];
    const hasBuy = S.trades.some(t => t.my_role === 'buyer');
    const hasSell = S.trades.some(t => t.my_role === 'seller');
    if (S.tradeMode === 'buy' && !hasBuy && hasSell) S.tradeMode = 'sell';
    else if (S.tradeMode === 'sell' && !hasSell && hasBuy) S.tradeMode = 'buy';
    drawTrades();
  } catch (e) { $('#tradeList').innerHTML = `<div class="state-box">${esc(e.message)}</div>`; }
}
function tradeStarsHtml(t) {
  const mine = Number(t.my_rating) || 0;
  return [1, 2, 3, 4, 5].map(s => `<button class="star ${s <= mine ? 'on' : ''}" data-id="${t.id}" data-score="${s}"${mine ? ' disabled' : ''}>★</button>`).join('');
}
function tradeCardHtml(t) {
  const mine = Number(t.my_rating) || 0;
  const other = Number(t.other_rating) || 0;
  const isBuyer = t.my_role === 'buyer';
  const friend = t.counterpart || {};
  return `<div class="box trade-card">
    <div class="trade-head">
      ${t.thumb ? `<img class="trade-thumb" src="data:image/jpeg;base64,${t.thumb}" alt="">` : ''}
      <div class="trade-info">
        <div class="trade-title">${esc(t.title)} <span class="chip ${isBuyer ? 'green' : 'orange'}">${isBuyer ? '买入' : '卖出'}</span></div>
        <div class="trade-meta">¥ ${t.price} · ${esc((t.created_at || '').slice(5, 16))}</div>
        <div class="trade-meta">${isBuyer ? '卖家' : '买家'}：${esc(friend.nickname || '用户')} @${esc(friend.username || '')}</div>
      </div>
    </div>
    <div class="trade-rate">
      <span class="trade-meta">我的评分</span>
      <span class="stars">${tradeStarsHtml(t)}</span>
      ${mine ? `<span class="hint">已评 ${mine} 星</span>` : '<span class="hint">点击星星打分</span>'}
      <span class="hint" style="margin-left:auto">对方评分：${other ? other + ' 星' : '尚未评分'}</span>
    </div>
  </div>`;
}
function drawTrades() {
  const buyBtn = $('#tradeBuy'), sellBtn = $('#tradeSell');
  if (buyBtn) buyBtn.classList.toggle('active', S.tradeMode === 'buy');
  if (sellBtn) sellBtn.classList.toggle('active', S.tradeMode === 'sell');
  const want = S.tradeMode === 'buy' ? 'buyer' : 'seller';
  const items = S.trades.filter(t => t.my_role === want);
  const box = $('#tradeList'); if (!box) return;
  box.innerHTML = items.length ? items.map(tradeCardHtml).join('')
    : `<div class="state-box">还没有${S.tradeMode === 'buy' ? '买入' : '卖出'}记录<br><span class="hint">卖家标记已售出/买家立即购买后会生成交易历史</span></div>`;
  $$('#tradeList .star').forEach(b => {
    if (b.disabled) return;
    b.onclick = () => rateTrade(parseInt(b.dataset.id, 10), parseInt(b.dataset.score, 10));
  });
}
async function rateTrade(id, score) {
  if (S.tradeBusy) return;
  S.tradeBusy = true;
  try {
    await api('trade.rate', { transaction_id: id, rating: score });
    toast('评分成功');
    await renderTrades();
  } catch (e) { toast(e.message); }
  S.tradeBusy = false;
}
function compressAvatar(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => {
      const img = new Image();
      img.onload = () => {
        const side = Math.min(img.width, img.height);
        const c = document.createElement('canvas');
        c.width = 256; c.height = 256;
        const g = c.getContext('2d');
        g.fillStyle = '#fff'; g.fillRect(0, 0, 256, 256);
        g.drawImage(img, (img.width - side) / 2, (img.height - side) / 2, side, side, 0, 0, 256, 256);
        resolve(c.toDataURL('image/jpeg', 0.88).split(',')[1]);
      };
      img.onerror = reject; img.src = reader.result;
    };
    reader.onerror = reject; reader.readAsDataURL(file);
  });
}

/* ============================ 我的发布 / 设置 ============================ */
async function renderMine() {
  $('#view').innerHTML = `
    <div class="topbar"><button class="back" id="backBtn">‹</button><div class="page-title" style="margin:0">我的发布</div></div>
    <div class="filters" style="margin-bottom:8px"><select id="mineStatus" style="width:auto">
      <option value="all">全部状态</option><option value="on_sale">在售</option>
      <option value="reserved">已预订</option><option value="sold">已售出</option></select>
      <span class="hint" id="mineCount"></span></div>
    <div id="mineList"><div class="state-box">加载中…</div></div>`;
  $('#backBtn').onclick = () => setTab('me');
  $('#mineStatus').value = S.mineStatus || 'all';
  $('#mineStatus').onchange = e => { S.mineStatus = e.target.value; drawMine(); };
  try { const d = await api('product.mine'); S.mine = d.items || []; drawMine(); }
  catch (e) { $('#mineList').innerHTML = `<div class="state-box">${esc(e.message)}</div>`; }
}
function drawMine() {
  const box = $('#mineList'); if (!box) return;
  const txt = { on_sale: '在售', reserved: '已预订', sold: '已售出' };
  const cls = { on_sale: 'green', reserved: 'orange', sold: 'gray' };
  const items = (S.mine || []).filter(p => S.mineStatus === 'all' || p.status === S.mineStatus);
  $('#mineCount').textContent = items.length + ' 件';
  box.innerHTML = items.length ? items.map(p => `
    <div class="mrow mine-row" data-id="${p.id}"><div class="mtxt">
      <div class="mtitle">${esc(p.title)}</div>
      <div class="mlast">¥ ${p.price} · ${esc(p.condition)} · ${p.views || 0} 浏览</div></div>
      <span class="chip ${cls[p.status] || 'gray'}">${txt[p.status] || '已下架'}</span></div>`).join('')
    : '<div class="state-box">还没有发布商品<br><span class="hint">点底部「＋ 发布」开始吧</span></div>';
  $$('#mineList .mine-row').forEach(r => r.onclick = () => openDetail(parseInt(r.dataset.id, 10)));
}
async function renderSettings() {
  $('#view').innerHTML = `<div class="topbar"><button class="back" id="backBtn">‹</button><div class="page-title" style="margin:0">设置</div></div>
    <div id="setBox"><div class="state-box">加载中…</div></div>`;
  $('#backBtn').onclick = () => setTab('me');
  try {
    const d = await api('settings.get'); const ai = d.ai || {}; const admin = !!ai.is_admin; const dis = admin ? '' : 'disabled';
    $('#setBox').innerHTML = `
      <div class="box"><h3>修改密码</h3>
        <label class="field">原密码<input id="oldPwd" type="password" autocomplete="current-password"></label>
        <label class="field">新密码<input id="newPwd" type="password" autocomplete="new-password"></label>
        <label class="field">确认新密码<input id="newPwd2" type="password" autocomplete="new-password"></label>
        <div class="error" id="pwdErr"></div>
        <button class="btn small primary" id="pwdBtn">保存密码</button>
      </div>
      <div class="box"><h3>AI 接口设置 ${admin ? '' : '（仅管理员可改）'}</h3>
        <div class="hint" style="margin-bottom:6px">当前：${ai.enabled ? '已开启' : '未开启'} · ${ai.has_key ? '已配置 Key ' + esc(ai.key_hint || '') : '未配置 Key（使用本地兜底）'}</div>
        <label class="field">接口地址<input id="setBase" value="${esc(ai.base_url || '')}" ${dis}></label>
        <label class="field">模型<input id="setModel" value="${esc(ai.model || '')}" ${dis}></label>
        <label class="field">API Key（留空不修改）<input id="setKey" type="password" placeholder="${ai.has_key ? '已保存，留空不修改' : '填这里，保存后仅存于服务器'}" ${dis}></label>
        <label class="field" style="display:flex;gap:8px;align-items:center"><input type="checkbox" id="setEnabled" style="width:auto" ${ai.enabled ? 'checked' : ''} ${dis}> 启用大模型（关闭后全部走本地兜底）</label>
        <div class="error" id="aiErr"></div>
        <button class="btn small primary" id="aiSave" ${dis}>保存 AI 设置</button>
        <div class="hint" id="aiMsg" style="margin-top:4px"></div>
      </div>`;
    $('#pwdBtn').onclick = async () => {
      const oldp = $('#oldPwd').value, np = $('#newPwd').value, np2 = $('#newPwd2').value;
      if (!oldp || !np) { $('#pwdErr').textContent = '请填写原密码和新密码'; return; }
      if (np !== np2) { $('#pwdErr').textContent = '两次输入的新密码不一致'; return; }
      try { await api('auth.change_password', { old_password: oldp, new_password: np });
        $('#pwdErr').textContent = ''; $('#oldPwd').value = ''; $('#newPwd').value = ''; $('#newPwd2').value = ''; toast('密码已更新'); }
      catch (e) { $('#pwdErr').textContent = e.message; }
    };
    $('#aiSave').onclick = async () => {
      if (!admin) return;
      const payload = { enabled: $('#setEnabled').checked, base_url: $('#setBase').value.trim(), model: $('#setModel').value.trim(), timeout: ai.timeout || 40 };
      const key = $('#setKey').value.trim(); if (key) payload.api_key = key;
      try { await api('settings.save', payload); toast('AI 设置已保存并热加载'); renderSettings(); }
      catch (e) { $('#aiErr').textContent = e.message; }
    };
  } catch (e) { $('#setBox').innerHTML = `<div class="state-box">${esc(e.message)}</div>`; }
}

/* ============================ 启动 ============================ */
bindTabbar();
if (S.token && S.user) enterApp(); else renderLogin();
