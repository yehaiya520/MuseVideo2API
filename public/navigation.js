/* Management UI adapted from Muse2API 1.6.20.
MIT License

Copyright (c) 2026 MUSE2API Authors

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
*/
'use strict';
/* Management components adapted from Muse2API 1.6.20 (MIT). */
const LANG='zh',t=v=>v;
let authOK=true;
$('dBase').textContent=location.origin+'/v1';
async function api(path,opts){
  const d=await window.mvAPI(path,opts);
  if(d.media&&Array.isArray(d.media))for(let m of d.media){
    m.url='/v1/media/'+encodeURIComponent(m.name);
    if(m.thumbnail_url)m.thumbnail_url=new URL(m.thumbnail_url,location.origin).pathname
  }
  if(Array.isArray(d.tasks))for(let a of d.tasks){
    if(a.result?.url){
      try{
        const url=new URL(a.result.url,location.origin);
        a.result.url=url.pathname.startsWith('/v1/media/')?url.pathname:''
      }catch{a.result.url=''}
    }
  }
  return d
}
function takeMedia(name){
 const a=_allMedia.find(a=>a.name===name);
 if(a){goTab('studio');window.mvReuse(a)}
}
function esc(s){
  return String(s == null ? '' : s).replace(/[&<>"']/g, c =>
    ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
}
function fmtTime(ts){
  if (!ts) return '—';
  const d = new Date(ts * 1000);
  const p = n => String(n).padStart(2,'0');
  return `${d.getFullYear()}-${p(d.getMonth()+1)}-${p(d.getDate())} ${p(d.getHours())}:${p(d.getMinutes())}:${p(d.getSeconds())}`;
}
function ago(ts){
  if (!ts) return '从未';
  const s = Math.max(0, Math.floor(Date.now()/1000) - ts);
  if (s < 60) return s + ' 秒前';
  if (s < 3600) return Math.floor(s/60) + ' 分钟前';
  if (s < 86400) return Math.floor(s/3600) + ' 小时前';
  return Math.floor(s/86400) + ' 天前';
}
function cp(el){
  const t = el.parentElement.innerText.replace(/^(复制|Copy)\n?/, '');
  navigator.clipboard.writeText(t).then(() => toast('已复制', 'ok'));
}

/* ================= 页签 ================= */
function setCookieOpt(opt){
  document.querySelectorAll('.subtab[data-copt]').forEach(b => {
    const on = b.dataset.copt === opt;
    b.classList.toggle('active', on);
    b.setAttribute('aria-selected', on ? 'true' : 'false');
  });
  document.querySelectorAll('.copt-panel[data-copt-panel]').forEach(p => {
    p.classList.toggle('active', p.dataset.coptPanel === opt);
  });
  document.querySelectorAll('.copt-meta[data-copt-meta]').forEach(m => {
    m.classList.toggle('active', m.dataset.coptMeta === opt);
  });
  if (opt === 'cli' && $('inBase')) $('cmdText').textContent = buildCmd($('inBase').value);
}
let realKey = '';
let keyShown = false;

async function loadApikey(){
  try{
    const d = await api('/admin/apikey');
    realKey = d.api_key || '';
    $('inBase').value = d.base_url || (location.origin + '/v1');
    renderKey();
    fillExtFields(d.base_url);
    $('cmdText').textContent = buildCmd(d.base_url);
  }catch(e){
    $('inBase').value = location.origin + '/v1';
    fillExtFields(location.origin);
    $('cmdText').textContent = '（暂时无法获取密钥，请检查连接）';
  }
}

function maskKey(k){
  if (!k) return '';
  return k.length <= 14 ? '••••••••' : k.slice(0, 8) + '••••••••••••••' + k.slice(-4);
}
function renderKey(){
  $('inKey').value = keyShown ? realKey : maskKey(realKey);
  $('keyEye').textContent = keyShown ? '隐藏' : '显示';
}
function toggleKey(){ keyShown = !keyShown; renderKey(); }

function buildCmd(baseUrl){
  const root = (baseUrl || location.origin).replace(/\/v1\/?$/, '').replace(/\/+$/, '');
  return `python get_muse_cookie.py --base ${root} --key ${realKey || '你的API_KEY'} --label muse-01`;
}

async function writeClipboard(text){
  try{
    await navigator.clipboard.writeText(text);
    return true;
  }catch{
    const focused = document.activeElement;
    const ta = document.createElement('textarea');
    ta.value = text;
    ta.readOnly = true;
    ta.style.cssText = 'position:fixed;left:0;top:0;opacity:0;pointer-events:none';
    document.body.append(ta);
    try{
      ta.focus({preventScroll:true});
      ta.select();
      return document.execCommand('copy');
    }catch{
      return false;
    }finally{
      ta.remove();
      focused?.focus({preventScroll:true});
    }
  }
}
async function copyText(v){
  if (!v) return toast('没有可复制的内容', 'warn');
  if (await writeClipboard(v)) toast('已复制到剪贴板', 'ok');
  else toast('复制失败，请手动选中复制', 'warn');
}
async function copyEl(id){ await copyText($(id).value); }
async function copyKey(){ await copyText(realKey); }
async function copyCmd(){ await copyText($('cmdText').textContent); }
async function copyExKey(){ await copyText($('exKey').value); }

/* 扩展方案：把 BASE URL / API Key 填进页面上的复制框 */
function fillExtFields(baseUrl){
  const root = (baseUrl || location.origin)
    .replace(/\/v1\/?$/i, '').replace(/\/+$/, '');
  if ($('exBase')) $('exBase').value = root;
  if ($('exKey')) $('exKey').value = realKey || '';
}
async function loadExtFiles(){
  const el = $('extFiles');
  if (!el) return;
  el.textContent = '读取中…';
  try{
    const d = await api('/admin/extension/files');
    const files = d.files || [];
    el.innerHTML = files.length
      ? `包含 ${files.length} 个文件：` + files.map(f => `<code>${esc(f)}</code>`).join('、')
      : '（扩展目录为空，请检查部署）';
  }catch(e){
    el.textContent = '读取失败：' + e.message;
  }
}

async function rotateKey(){
  if (!confirm('重新生成 API Key？\n\n旧 Key 会立即失效，已经接入的下游项目必须同步更新，否则会报 401。')) return;
  try{
    const d = await api('/admin/apikey/rotate', {method:'POST'});
    realKey = d.api_key;
    localStorage.setItem('muse2api_key',realKey);
    fillExtFields($('inBase').value);
    keyShown = true; renderKey();
    $('cmdText').textContent = buildCmd($('inBase').value);
    toast('已生成新 Key 并立即生效，本页已自动更新', 'ok');
  }catch(e){ toast('生成失败：' + e.message, 'bad'); }
}

/* ================= 额度显示 ================= */
function fmtCooldownLeft(sec){
  const s = Math.max(0, Number(sec) || 0);
  if (s < 60) return '<1m';
  const h = Math.floor(s / 3600);
  const m = Math.ceil((s % 3600) / 60);
  return h > 0 ? `${h}h${m}m` : `${m}m`;
}
function videoUsageLine(a){
  if (a.video_24h_count == null) return '';
  const cnt = Number(a.video_24h_count || 0);
  const cls = cnt >= 30 ? 'color:var(--bad)' : cnt >= 20 ? 'color:var(--warn)' : 'color:var(--muted)';
  const nextStr = a.video_next_slot_at ? `\n最早一条将于 ${fmtTime(a.video_next_slot_at)} 滚出24h窗口` : '';
  return `<div class="mono" style="font-size:11px;margin-top:2px;${cls}" title="近24小时滚动视频完成数${nextStr}">24h视频: ${cnt}条</div>`;
}
function quotaBadge(a){
  const q = a.quota;
  const vline = videoUsageLine(a);
  if (!q || !q.found){
    return '<span class="badge mute" title="还没查过。点「操作」里的「额度」实时查询">未查</span>' + vline;
  }
  const pct = (q.weekly_used_pct != null) ? q.weekly_used_pct : null;
  const cls = pct == null ? 'info' : pct < 50 ? 'ok' : pct < 80 ? 'warn' : 'bad';
  const plan = (q.plan || '').replace(/\s*plan\s*$/i, '') || '—';
  let title = `计划：${q.plan || '?'}`;
  if (q.weekly_reset) title += `\n周限额重置：${q.weekly_reset}`;
  if (pct != null) title += `\n周用量：已用 ${pct}%`;
  if (q.extra_left) title += `\n额外代币：剩 ${q.extra_left}（已用 ${q.extra_used_pct ?? '?'}%）`;
  if (q.checked_at) title += `\n查询时间：${fmtTime(q.checked_at)}`;
  if (q.checked_at && Date.now()/1000 - q.checked_at > 3600) title += '\n额度数据已超过 1 小时，需重新查询';
  const main = pct != null ? `${plan} · 已用 ${pct}%` : plan;
  const age = q.checked_at ? `<div class="mono" style="font-size:10px;color:var(--muted);margin-top:2px">查询 ${ago(q.checked_at)}</div>` : '';
  const sub = (q.extra_left ? `<div class="mono" style="font-size:11px;color:var(--muted);margin-top:2px">+${esc(q.extra_left)}</div>` : '') + age;
  return `<span class="badge ${cls}" title="${esc(title)}">${esc(main)}</span>${sub}${vline}`;
}

async function queryQuota(aid, btn){
  if (btn){ btn.disabled = true; btn.textContent = '查询中…'; }
  try{
    const q = await api(`/admin/accounts/${aid}/quota`, {method:'POST'});
    if (q.found){
      const extra = q.extra_left ? `，额外剩 ${q.extra_left}` : '';
      toast(`额度：${q.plan || '?'}，周用量已用 ${q.weekly_used_pct ?? '?'}%${extra}`, 'ok');
    }else{
      toast('设置面板里没有读到额度数据（可能是页面结构变了）', 'warn');
    }
    loadPool();
  }catch(e){
    toast('额度查询失败：' + e.message, 'bad');
    if (btn){ btn.disabled = false; btn.textContent = '额度'; }
  }
}

/* ================= 有效期显示 ================= */
function expiryBadge(a){
  const ts = a && a.expires_at;
  if (!ts) return '<span class="badge mute" title="未记录有效期">未知</span>';
  const nowSec = Math.floor(Date.now() / 1000);
  const est = a.expires_estimated
    ? '（按 hatch_vml 约 2 天寿命推算，未取到精确 expires）'
    : '（VM 租约 / 登录会话实测最早到期时间）';
  let tip = `当前租约到期：${fmtTime(ts)}${est}`;
  if (a.sess_expires_at) tip += `\n登录会话 (hatch_sess)：${fmtTime(a.sess_expires_at)}`;
  if (a.onetap_expires_at) tip += `\n免密续签令牌 (One-Tap)：${fmtTime(a.onetap_expires_at)}`;
  else if (a.one_tap_ready) tip += `\n免密续签令牌 (One-Tap)：已就绪`;
  const left = ts - nowSec;
  if (left <= 0) return `<span class="badge bad" title="${esc(tip)}">已过期</span>`;
  const days = left / 86400;
  const txt = days >= 1
    ? `剩 ${days >= 10 ? Math.round(days) : days.toFixed(1)} 天`
    : `剩 ${Math.max(1, Math.floor(left / 3600))} 小时`;
  const cls = days < 1 ? 'bad' : (days < 1.5 && !a.one_tap_ready) ? 'warn' : 'ok';
  let sub = '';
  if (a.sess_expires_at){
    const sDays = Math.max(0, Math.round((a.sess_expires_at - nowSec) / 86400));
    const ot = a.one_tap_ready ? ' · 免密✓' : '';
    sub = `<div class="mono" style="font-size:10px;color:var(--muted);margin-top:2px">会话 ${sDays}d${ot}</div>`;
  }
  return `<span class="badge ${cls}" title="${esc(tip)}">${txt}</span>${sub}`;
}

/* ================= 账号池 ================= */
let accounts = [];
let receiving='',connectionText='',manualOwner=false,targetOwner='';
window.mvPoolConnection=(id,state,manual)=>{
  if(receiving===id&&connectionText===state&&manualOwner===manual)return;
  receiving=id;connectionText=state;manualOwner=manual;
  drawConnection()
};
function drawConnection(){
  const id=targetOwner||receiving,entry=accounts.find(a=>a.id===id);
  const state=targetOwner?'正在切换':connectionText||'等待连接';
  const active=!!id&&state==='已连接';
  const label=entry?'账号 '+String(entry.position).padStart(2,'0')+' · '+(mvOwners.alias(entry)||'未设置别名'):id||'尚未连接';
  $('poolCaption').textContent=targetOwner?'正在连接目标账号':manualOwner?'当前连接账号 · 临时指定':'当前连接账号';
  $('poolOwner').textContent=label;$('poolOwner').title=label;
  $('poolCode').hidden=!entry;$('poolCode').textContent=id;
  $('poolSignal').textContent=state;
  $('poolConnection').classList.toggle('is-live',active);
  $('poolConnection').title=targetOwner?'核验成功后切换账号':manualOwner?'额度用尽后自动换号':'接收当前账号的 Muse 消息';
  for(const b of $('poolBody').querySelectorAll('[data-switch]')){
    const self=b.dataset.switch===receiving;
    const current=self&&connectionText==='已连接';
    b.closest('tr').classList.toggle('mv-current',current);
    b.disabled=!!targetOwner||current||b.dataset.off==='1';
    b.textContent=targetOwner===b.dataset.switch?'切换中…':current?'当前连接':self?'重新连接':'切换账号';
    b.title=b.dataset.off==='1'?'请先启用账号':current?'正在接收 Muse 消息':'临时使用此账号，额度用尽后自动换号'
  }
}
$('poolBody').addEventListener('click',async e=>{
  const b=e.target.closest('[data-switch]');
  if(!b||b.disabled||targetOwner)return;
  targetOwner=b.dataset.switch;drawConnection();
  try{await window.mvSwitchAccount(targetOwner);toast('已切换至 '+mvOwners.text(targetOwner))}
  catch(err){toast(err.message||'切换失败，请检查账号。')}
  finally{targetOwner='';drawConnection()}
});


function proxyStatus(account){
  if (!account.proxy) return '';
  const status = account.proxy_status;
  const label = !status?.checked_at ? '代理未测试'
    : status.proxy_reachable === true ? '代理已连通'
    : status.proxy_reachable === false ? '代理未通过' : '代理未确认';
  const title = status?.checked_at ? fmtTime(status.checked_at) : '';
  return '<div class="proxy-summary" title="' + esc(title) + '">' + esc(t(label)) + '</div>';
}

let accountViewRequest=0;
window.addEventListener('mv-pool-changed',()=>{
  if(tabName==='pool')loadPool();
  if(tabName==='tasks')mvOwners.refresh(true)
});
window.addEventListener('mv-owners-updated',()=>{if(tabName==='tasks')renderTasks()});
async function loadPool(){
  const request=++accountViewRequest;
  try{
    const d = await api('/admin/accounts');
    if(request!==accountViewRequest)return;
    accounts = (d.accounts || []).map((a,i)=>({...a,position:i+1})).filter(a=>/^[a-zA-Z0-9_-]+$/.test(a.id));
    drawConnection();
    $('mvOnline').textContent='账号池 · '+accounts.filter(a=>a.enabled!==false).length+' 个启用账号';
    const st = d.stats || {};
    $('sTotal').textContent = st.total ?? accounts.length;
    $('sOk').textContent    = st.healthy ?? 0;
    $('sBad').textContent   = st.error ?? 0;
    $('sDis').textContent   = st.disabled ?? 0;
    $('poolCount').textContent = accounts.length;
    $('pAcc').className = 'pill ' + (accounts.length ? 'on' : 'off');
    $('pAcc').innerHTML = `<span class="led"></span>账号 <b>${accounts.length}</b>`;

    // 快过期 / 已过期提醒。hatch_vml 只有约 2 天寿命，且不会因为使用而延长，
    // 所以这里是刚需提醒，不是锦上添花。
    const now = Math.floor(Date.now() / 1000);
    const soon = accounts.filter(a => a.enabled && a.expires_at &&
                                      a.expires_at - now < 12 * 3600);
    const bar = $('expWarn');
    if (soon.length){
      const dead = soon.filter(a => a.expires_at <= now).length;
      const names = soon.slice(0, 4).map(a => esc(mvOwners.text(a.id))).join('、') +
                    (soon.length > 4 ? ` 等 ${soon.length} 个` : '');
      $('expWarnText').innerHTML = dead
        ? `⚠️ <b>${dead} 个账号已过期</b>，${soon.length - dead ? `另有 ${soon.length - dead} 个即将过期（${names}）` : names}。` +
          `请先测试会话，必要时重新登录。`
        : `⏳ <b>${names}</b> 的有效期不足 12 小时。工作区租约即将到期，` +
          `请检查保活状态。`;
      bar.style.display = '';
    }else{
      bar.style.display = 'none';
    }

    if (!accounts.length){
      $('poolBody').innerHTML = '<tr><td colspan="11" class="empty">还没有账号。点击上方「添加账号」开始导入</td></tr>';
      return;
    }
    const search=$('findAccount').value.trim().toLowerCase(),state=$('accountState').value;
    const rows=accounts.filter(a=>(!search||[a.position,a.label,a.id,a.note].join(' ').toLowerCase().includes(search))&&(!state||state===(!a.enabled?'off':a.ok===true?'good':a.ok===false?'bad':'unchecked')));
    $('poolCount').textContent=rows.length;
    if(!rows.length){$('poolBody').innerHTML='<tr><td colspan="11" class="empty">未找到匹配的账号</td></tr>';return}
    $('poolBody').innerHTML = rows.map(a => {
      const ok = a.ok;
      const badge = !a.enabled ? '<span class="badge mute">已禁用</span>'
                  : ok === true  ? '<span class="badge ok">● 可用</span>'
                  : ok === false ? '<span class="badge bad">● 异常</span>'
                  : '<span class="badge warn">○ 未检测</span>';
      const cool = (a.enabled && a.video_cooldown_left > 0)
                  ? ` <span class="badge warn" title="视频自动冷却至 ${fmtTime(a.video_cooldown_until)}（期间自动跳过该号发视频，图片/对话不受影响）\n原因：${esc(a.video_cooldown_reason || '')}">⏳ 冷却 ${fmtCooldownLeft(a.video_cooldown_left)}</span>`
                  : '';
      const miss = a.essential_ok ? '' : ' <span class="badge bad" title="缺少核心 cookie，无法生成">缺核心</span>';
      return `<tr>
        <td class="mono mv-position">${a.position}</td>
        <td><b class="mv-pool-alias">${esc(mvOwners.alias(a)||'未设置别名')}</b><div class="mono ellip proxy-summary" title="${esc(a.proxy?.server || '默认网络')}">${esc(a.proxy?.server || '默认网络')}</div>${proxyStatus(a)}</td>
        <td class="mono">${esc(a.id)}<button type="button" class="mv-switch" data-switch="${a.id}" data-off="${a.enabled?'0':'1'}">切换账号</button></td>
        <td>${badge}${cool}${miss}</td>
        <td>${expiryBadge(a)}</td>
        <td>${quotaBadge(a)}</td>
        <td><label class="switch" title="${a.enabled ? '点击禁用' : '点击启用'}"><input type="checkbox" ${a.enabled ? 'checked' : ''} onchange="toggleAcc('${a.id}', this.checked)"><span class="slider"></span></label></td>
        <td class="mono">${a.cookie_count}</td>
        <td class="mono" title="${a.last_used ? fmtTime(a.last_used) : ''}">${ago(a.last_used)}</td>
        <td class="mono ellip" title="${esc(a.note||'')}"><div class="note-ellip" title="${esc(a.note||'')}">${esc(a.note || '—')}</div></td>
        <td><div class="acts">
          <button class="ghost mini act-btn" onclick="testAcc('${a.id}')"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polygon points="6 4 20 12 6 20 6 4"/></svg><span>测试</span></button>
          <button class="ghost mini act-btn" onclick="keepaliveOne('${a.id}')" title="静默刷新会话令牌与有效期"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2"/></svg><span>保活</span></button>
          <button class="ghost mini act-btn" onclick="queryQuota('${a.id}', this)"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><line x1="18" y1="20" x2="18" y2="10"/><line x1="12" y1="20" x2="12" y2="4"/><line x1="6" y1="20" x2="6" y2="14"/></svg><span>额度</span></button>
          <div class="more-wrap">
            <button class="ghost mini more-trigger" type="button" aria-label="更多操作" aria-expanded="false" onclick="toggleRowMenu(event, this)">···</button>
            <div class="more-menu" role="menu">
              <button type="button" role="menuitem" onclick="closeRowMenus();openProxy('${a.id}')">代理</button>
              <button type="button" role="menuitem" onclick="closeRowMenus();renameAcc('${a.id}',accounts.find(x=>x.id==='${a.id}').label)">改名</button>
              <button type="button" role="menuitem" onclick="closeRowMenus();updateCookies('${a.id}')">更新Cookie</button>${a.video_cooldown_left > 0 ? `
              <button type="button" role="menuitem" onclick="closeRowMenus();clearCooldown('${a.id}')">解除视频冷却</button>` : ''}
              <div class="menu-sep"></div>
              <button type="button" role="menuitem" class="danger-item" onclick="closeRowMenus();delAcc('${a.id}',accounts.find(x=>x.id==='${a.id}').label)">删除</button>
            </div>
          </div>
        </div></td>
      </tr>`;
    }).join('');
    drawConnection();
  }catch(e){
    $('poolBody').innerHTML = authOK === false
      ? '<tr><td colspan="11" class="empty">🔑 请重新打开 MuseVideo2API</td></tr>'
      : `<tr><td colspan="11" class="empty">加载失败：${esc(e.message)}</td></tr>`;
  }
}

async function clearCooldown(aid){
  try{
    await api(`/admin/accounts/${aid}/clear-cooldown`, {method:'POST'});
    toast('已解除该账号的视频冷却', 'ok');
    loadPool();
  }catch(e){
    toast('解除冷却失败：' + e.message, 'bad');
  }
}
function closeRowMenus(){
  document.querySelectorAll('.more-menu.open').forEach(m => m.classList.remove('open'));
  document.querySelectorAll('.more-trigger[aria-expanded="true"]').forEach(b => b.setAttribute('aria-expanded', 'false'));
}
function toggleRowMenu(ev, btn){
  ev.stopPropagation();
  const menu = btn.nextElementSibling;
  const wasOpen = menu.classList.contains('open');
  closeRowMenus();
  if (wasOpen) return;
  menu.classList.add('open');
  btn.setAttribute('aria-expanded', 'true');
  const r = btn.getBoundingClientRect();
  const mw = menu.offsetWidth || 142;
  const mh = menu.offsetHeight || 160;
  let left = r.right - mw;
  if (left < 8) left = 8;
  let top = r.bottom + 6;
  if (top + mh > window.innerHeight - 8) top = Math.max(8, r.top - mh - 6);
  menu.style.left = left + 'px';
  menu.style.top = top + 'px';
}
document.addEventListener('click', closeRowMenus);
document.addEventListener('keydown', e => { if (e.key === 'Escape') closeRowMenus(); });
window.addEventListener('scroll', closeRowMenus, true);

async function addAccount(fromManual){
  const labelEl = $(fromManual ? 'mLabel' : 'newLabel');
  const ckEl    = $(fromManual ? 'mCookie' : 'newCookie');
  const label = labelEl.value.trim();
  const raw = ckEl.value.trim();
  if (!raw) return toast('请先粘贴 Cookie', 'warn');
  const lines = raw.split('\n').map(s => s.trim()).filter(Boolean);
  const body = (lines.length > 1) ? {batch: raw} : {label: label, cookie_header: raw};
  try{
    const r = await api('/admin/accounts', {method:'POST', body: JSON.stringify(body)});
    if (r.warning) toast(r.warning, 'warn');
    else toast(`成功导入 ${r.count} 个账号`, 'ok');
    ckEl.value = ''; labelEl.value = ''; $('pendingCount').textContent='待导入 0 个账号';goTab('pool');
    loadPool();
  }catch(e){
    // 请求失败后立即重新读取后端，避免页面继续显示旧的账号数量。
    await loadPool();
    toast('导入失败：' + e.message, 'bad');
  }
}

async function testAcc(id){
  toast('正在真实打开 muse.ai 校验会话…');
  try{
    const r = await api(`/admin/accounts/${id}/test`, {method:'POST'});
    const quotaStatus = r.quota_error ? `；额度读取失败：${r.quota_error}` : r.quota ? `；额度已刷新：${r.quota.weekly_used_pct ?? '?'}%` : '';
    toast((r.ok ? '✓ ' : '✗ ') + r.message + quotaStatus, r.ok && !r.quota_error ? 'ok' : 'warn');
    loadPool();
  }catch(e){ toast('测试失败：' + e.message, 'bad'); }
}

let proxyAccountId = null;
let proxyBusy = false;
function updateProxyMode(){
  const enabled = $('proxyMode').value === 'proxy';
  $('proxyFields').hidden = !enabled;
  for (const id of ['proxyServer', 'proxyUsername', 'proxyPassword']) $(id).disabled = !enabled || proxyBusy;
  $('proxyServer').required = enabled;
  $('proxyMode').disabled = proxyBusy;
  $('proxySave').disabled = proxyBusy;
  const saved = accounts.find(a => a.id === proxyAccountId)?.proxy;
  $('proxyRemove').disabled = proxyBusy || !saved;
  $('proxyTest').disabled = proxyBusy || !enabled || !$('proxyServer').value.trim();
}
function proxyHasChanges(){
  const saved = accounts.find(a => a.id === proxyAccountId)?.proxy;
  if ($('proxyMode').value !== (saved ? 'proxy' : 'default')) return true;
  return !!saved && ($('proxyServer').value.trim() !== saved.server
    || $('proxyUsername').value !== (saved.username || '') || !!$('proxyPassword').value);
}
function openProxy(id){
  const account = accounts.find(a => a.id === id);
  if (!account) return;
  proxyAccountId = id;
  proxyBusy = false;
  $('proxyForm').reset();
  $('proxyMode').value = account.proxy ? 'proxy' : 'default';
  $('proxyServer').value = account.proxy?.server || '';
  $('proxyUsername').value = account.proxy?.username || '';
  $('proxyError').textContent = '';
  $('proxyResult').textContent = '';
  updateProxyMode();
  $('proxyDialog').showModal();
  $(account.proxy ? 'proxyServer' : 'proxyMode').focus();
}
$('proxyDialog').addEventListener('close', () => {
  $('proxyForm').reset();
  proxyAccountId = null;
  proxyBusy = false;
});
$('proxyMode').addEventListener('change', updateProxyMode);
$('proxyForm').addEventListener('input', () => {
  $('proxyResult').textContent = '';
  $('proxyError').textContent = '';
  updateProxyMode();
});
async function saveProxy(remove){
  const id = proxyAccountId;
  if (!id || proxyBusy) return;
  let proxy = null;
  if (!remove && $('proxyMode').value === 'proxy'){
    proxy = {server: $('proxyServer').value.trim(), username: $('proxyUsername').value};
    if ($('proxyPassword').value) proxy.password = $('proxyPassword').value;
  }
  proxyBusy = true;
  updateProxyMode();
  $('proxyError').textContent = '';
  $('proxyResult').textContent = '';
  try{
    await api('/admin/accounts/' + encodeURIComponent(id), {method:'PATCH', body:JSON.stringify({proxy})});
    if (proxyAccountId === id) $('proxyDialog').close();
    toast(proxy ? '代理已保存，下次请求生效' : '代理已移除，恢复默认网络', 'ok');
    await loadPool();
  }catch(e){
    if (proxyAccountId === id) $('proxyError').textContent = e.message;
  }finally{
    if (proxyAccountId === id) { proxyBusy = false; updateProxyMode(); }
  }
}
async function testProxy(){
  const id = proxyAccountId;
  if (!id || proxyBusy) return;
  $('proxyError').textContent = '';
  if (!$('proxyServer').value.trim()) {
    $('proxyError').textContent = '请输入代理链接';
    return;
  }
  const proxy = {server: $('proxyServer').value.trim(), username: $('proxyUsername').value};
  if ($('proxyPassword').value) proxy.password = $('proxyPassword').value;
  proxyBusy = true;
  updateProxyMode();
  $('proxyResult').textContent = '正在通过当前输入的代理检测出口与 Muse 会话…';
  try{
    const r = await api('/admin/accounts/' + encodeURIComponent(id) + '/proxy/test', {method:'POST', body:JSON.stringify({proxy})});
    const label = value => value === true ? '已确认' : value === false ? '未通过' : '未确认';
    const lines = ['代理连通：' + label(r.proxy_reachable)];
    if (r.exit_ip) lines.push('出口 IP：' + r.exit_ip);
    if ('session_ok' in r) lines.push('Muse 会话：' + label(r.session_ok));
    if (r.workspace_status) lines.push('工作区状态：' + r.workspace_status);
    if (r.message) lines.push(r.message);
    if (proxyAccountId === id) {
      $('proxyResult').textContent = lines.join('\n');
      $('proxyResult').style.color = r.ok ? 'var(--ok)' : 'var(--warn)';
    }
    await loadPool();
  }catch(e){
    if (proxyAccountId === id) {
      $('proxyResult').textContent = '';
      $('proxyError').textContent = e.message;
    }
  }finally{
    if (proxyAccountId === id) { proxyBusy = false; updateProxyMode(); }
  }
}
$('proxyForm').addEventListener('submit', event => { event.preventDefault(); saveProxy(false); });
$('proxyRemove').addEventListener('click', () => saveProxy(true));
$('proxyTest').addEventListener('click', testProxy);

async function keepaliveOne(id){
  toast('正在为该账号执行会话静默续期…');
  try{
    const r = await api(`/admin/accounts/${id}/keepalive`, {method:'POST'});
    toast(r.ok ? `✓ 账号保活成功，新到期时间已更新` : `✗ 保活失败: ${r.error||'未知错误'}`, r.ok ? 'ok' : 'bad');
    loadPool();
  }catch(e){ toast('保活失败：' + e.message, 'bad'); }
}

async function keepaliveAll(){
  const btn = $('btnKeepaliveAll');
  if (btn) { btn.disabled = true; btn.innerText = '保活执行中…'; }
  toast('正在唤醒无头浏览器，为账号池执行静默续期与保活…', 'warn');
  try{
    const r = await api('/admin/accounts/keepalive?force=true', {method:'POST'});
    if (r.status === 'busy') {
      toast('保活任务正在后台运行中，请稍候查看', 'warn');
    } else {
      toast(`✓ 成功保活 ${r.refreshed_count || 0} 个账号，跳过 ${r.skipped_count || 0} 个`, 'ok');
    }
    loadPool();
  }catch(e){ toast('保活执行失败：' + e.message, 'bad'); }
  finally{
    if (btn) { btn.disabled = false; btn.innerText = '全部保活'; }
  }
}

async function toggleAcc(id, enabled){
  try{
    await api(`/admin/accounts/${id}`, {method:'PATCH', body: JSON.stringify({enabled})});
    toast(enabled ? '已启用' : '已禁用', 'ok'); loadPool();
  }catch(e){ toast('操作失败：' + e.message, 'bad'); }
}

async function renameAcc(id, old){
  const label = prompt('账号别名（留空可清除）', old===id?'':old);
  if (label === null) return;
  try{
    await api(`/admin/accounts/${id}`, {method:'PATCH', body: JSON.stringify({label: label.trim()||id})});
    toast('账号别名已更新', 'ok'); loadPool();
  }catch(e){ toast('改名失败：' + e.message, 'bad'); }
}

async function updateCookies(id){
  const v = prompt('粘贴该账号最新的 Cookie 字符串：');
  if (!v || !v.trim()) return;
  try{
    const r = await api(`/admin/accounts/${id}/cookies`, {method:'POST', body: JSON.stringify({cookie_header: v.trim()})});
    toast(`Cookie 已更新（${r.cookie_count} 条）`, 'ok'); loadPool();
  }catch(e){ toast('更新失败：' + e.message, 'bad'); }
}

async function delAcc(id, label){
  if (!confirm(`确定删除「${mvOwners.text(id)}」？此操作不可撤销。`)) return;
  try{
    await api(`/admin/accounts/${id}`, {method:'DELETE'});
    toast('已删除', 'ok'); loadPool();
  }catch(e){ toast('删除失败：' + e.message, 'bad'); }
}

/* ================= 任务记录 ================= */
let allTasks = [];
let taskPage = 1;
let taskPageSize = 20;
let taskSortDesc = true;

function taskPromptCell(item){
  if (typeof item.prompt !== 'string' || !item.prompt.trim()) return '<span class="task-no-prompt">—</span>';
  const text = esc(item.prompt);
  return `<div class="task-prompt">
    <span class="ellip" title="${text}">${text}</span>
    <button type="button" class="task-copy" data-copy-id="${esc(item.id)}" title="复制提示词" aria-label="复制提示词">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
        <g><rect x="8" y="8" width="13" height="13" rx="3"/><path d="M15.5 5V4.5A2 2 0 0 0 13.5 2.5h-8a3 3 0 0 0-3 3v8a2 2 0 0 0 2 2H5"/></g>
        <path d="m4.5 12.5 5 5 10-11"/>
      </svg>
    </button>
  </div>`;
}

// The table refreshes in the background. Match feedback and focus by task, never by row number.
let copiedTaskId = null, taskCopyTimer;
function updateCopyButtons(focusId){
  for (const button of $('taskBody').querySelectorAll('.task-copy')){
    const copied = button.dataset.copyId === copiedTaskId;
    button.classList.toggle('copied', copied);
    button.title = copied ? '已复制' : '复制提示词';
    if (button.dataset.copyId === focusId) button.focus({preventScroll:true});
  }
}
$('taskBody').addEventListener('click', async event=>{
  const button = event.target.closest('.task-copy');
  if (!button) return;
  const id = button.dataset.copyId;
  const text = allTasks.find(item=>String(item.id)===id)?.prompt;
  if (!text) return;
  const ok = await writeClipboard(text);
  clearTimeout(taskCopyTimer);
  copiedTaskId = ok ? id : null;
  updateCopyButtons();
  if (!ok){
    const prompt = button.previousElementSibling;
    if (prompt.isConnected) window.getSelection()?.selectAllChildren(prompt);
    return toast('复制失败，请手动复制提示词', 'warn');
  }
  toast('提示词已复制', 'ok');
  taskCopyTimer = setTimeout(()=>{ copiedTaskId=null; updateCopyButtons(); },1800);
});

function updateTaskStats(ts){
  let done = 0, run = 0, queue = 0, fail = 0;
  for (const item of ts){
    const s = mvTaskState(item.status);
    if (s === 'completed') done++;
    else if (s === 'processing') run++;
    else if (s === 'queued') queue++;
    else if (s === 'failed') fail++;
  }
  if ($('tTotal')) $('tTotal').textContent = ts.length;
  if ($('tDone'))  $('tDone').textContent  = done;
  if ($('tRun'))   $('tRun').textContent   = run;
  if ($('tQueue')) $('tQueue').textContent = queue;
  if ($('tFail'))  $('tFail').textContent  = fail;
}

function getFilteredTasks(){
  const q = ($('taskSearch')?.value || '').trim().toLowerCase();
  const st = $('taskStatusFilter')?.value || '';
  const kind = $('taskKindFilter')?.value || '';
  const dFrom = $('taskDateFrom')?.value || '';
  const dTo = $('taskDateTo')?.value || '';
  const fromTs = dFrom ? new Date(dFrom + 'T00:00:00').getTime() / 1000 : 0;
  const toTs = dTo ? new Date(dTo + 'T23:59:59').getTime() / 1000 : 0;

  const hasFilter = !!(q || st || kind || dFrom || dTo);
  if ($('taskFilterReset')) $('taskFilterReset').style.display = hasFilter ? '' : 'none';

  const list = allTasks.filter(item => {
    if (st && mvTaskState(item.status) !== st) return false;
    if (kind && (item.kind || '') !== kind) return false;
    if (fromTs && (item.created_at || 0) < fromTs) return false;
    if (toTs && (item.created_at || 0) > toTs) return false;
    if (q){
      const hay = `${item.id || ''} ${item.prompt || ''} ${item.account ? mvOwners.text(item.account) : ''} ${item.error || ''}`.toLowerCase();
      if (!hay.includes(q)) return false;
    }
    return true;
  });

  list.sort((a, b) => {
    const da = a.created_at || 0, db = b.created_at || 0;
    return taskSortDesc ? (db - da) : (da - db);
  });
  return { list, hasFilter };
}

function renderTasks(){
  const { list, hasFilter } = getFilteredTasks();
  const total = list.length;
  const pages = Math.max(1, Math.ceil(total / taskPageSize));
  if (taskPage > pages) taskPage = pages;
  const start = (taskPage - 1) * taskPageSize;
  const slice = list.slice(start, start + taskPageSize);

  if ($('taskSortArrow')) $('taskSortArrow').textContent = taskSortDesc ? '↓' : '↑';
  if ($('taskPagerInfo')){
    $('taskPagerInfo').textContent = hasFilter
      ? (LANG === 'en' ? `Showing ${total} of ${allTasks.length} tasks` : `筛选出 ${total} / ${allTasks.length} 条任务`)
      : (LANG === 'en' ? `${total} tasks total` : `共 ${total} 条任务`);
  }

  // Render pagination buttons
  if ($('taskPagerBtns')){
    const btns = [];
    btns.push(`<button type="button" class="pg-btn" ${taskPage <= 1 ? 'disabled' : ''} onclick="goTaskPage(${taskPage - 1})" aria-label="上一页">‹</button>`);
    const winStart = Math.max(1, Math.min(taskPage - 2, pages - 4));
    const winEnd = Math.min(pages, winStart + 4);
    if (winStart > 1) btns.push(`<button type="button" class="pg-btn" onclick="goTaskPage(1)">1</button>${winStart > 2 ? '<span class="pg-dots">…</span>' : ''}`);
    for (let p = winStart; p <= winEnd; p++){
      btns.push(`<button type="button" class="pg-btn ${p === taskPage ? 'active' : ''}" onclick="goTaskPage(${p})">${p}</button>`);
    }
    if (winEnd < pages) btns.push(`${winEnd < pages - 1 ? '<span class="pg-dots">…</span>' : ''}<button type="button" class="pg-btn" onclick="goTaskPage(${pages})">${pages}</button>`);
    btns.push(`<button type="button" class="pg-btn" ${taskPage >= pages ? 'disabled' : ''} onclick="goTaskPage(${taskPage + 1})" aria-label="下一页">›</button>`);
    $('taskPagerBtns').innerHTML = btns.join('');
  }

  if (!allTasks.length){
    $('taskBody').innerHTML = '<tr><td colspan="8" class="empty">暂无任务记录</td></tr>';
    return;
  }
  if (!slice.length){
    $('taskBody').innerHTML = '<tr><td colspan="8" class="empty">没有符合筛选条件的任务</td></tr>';
    return;
  }

  const focusId = document.activeElement?.dataset.copyId;
  $('taskBody').innerHTML = slice.map(item => {
    const norm = mvTaskState(item.status);
    const cls = norm === 'completed' ? 'ok' : norm === 'failed' ? 'bad'
              : norm === 'processing' ? 'info' : 'warn';
    const accountText = item.account ? mvOwners.text(item.account) : '';
    let out = '—';
    if (item.result && item.result.url){
      out = `<a class="task-res-link" href="${esc(item.result.url)}" target="_blank">查看结果 ↗</a>${item.result.bytes ? ` <span class="mono">${fmtBytes(item.result.bytes)}</span>` : ''}`;
    } else if (item.error){
      out = `<span style="color:var(--bad)">${esc(item.error).slice(0,120)}</span>`;
    }
    const kindBadge = item.kind === 'chat' ? '<span class="badge">对话</span>' : item.kind === 'video'
      ? '<span class="badge info">视频</span>'
      : '<span class="badge purple">图片</span>';
    return `<tr>
      <td class="mono"><b style="color:var(--text)">${esc(item.id)}</b>${item.account ? `<br><small>${esc(accountText)} · #${item.attempt || 1}</small>` : ''}</td>
      <td>${kindBadge}</td>
      <td>${taskPromptCell(item)}</td>
      <td><span class="badge ${cls}">${esc(norm==='processing'?mvStage(item)[0]:({queued:'排队中',failed:'失败',completed:'已完成',cancelled:'已取消'}[norm]||item.status))}</span></td>
      <td class="mono">${taskDuration(item)}</td>
      <td class="mono">${fmtTime(item.created_at)}</td>
      <td>${out}</td>
      <td>${['completed','failed','cancelled'].includes(norm)?`<button class="danger mini icon-btn" data-task-id="${esc(item.id)}" onclick="delTask(this.dataset.taskId)" title="删除" aria-label="删除"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polyline points="3 6 5 6 21 6"/><path d="M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6"/><path d="M10 11v6"/><path d="M14 11v6"/><path d="M9 6V4a1 1 0 0 1 1-1h4a1 1 0 0 1 1 1v2"/></svg></button>`:'—'}</td>
    </tr>`;
  }).join('');
  updateCopyButtons(focusId);
}

function onTaskFilterChange(){ taskPage = 1; renderTasks(); }
function resetTaskFilters(){
  if ($('taskSearch')) $('taskSearch').value = '';
  if ($('taskStatusFilter')) $('taskStatusFilter').value = '';
  if ($('taskKindFilter')) $('taskKindFilter').value = '';
  if ($('taskDateFrom')) $('taskDateFrom').value = '';
  if ($('taskDateTo')) $('taskDateTo').value = '';
  taskPage = 1;
  renderTasks();
}
function toggleTaskSort(){ taskSortDesc = !taskSortDesc; taskPage = 1; renderTasks(); }
function goTaskPage(p){ taskPage = Math.max(1, p); renderTasks(); }
function onTaskPageSizeChange(){
  taskPageSize = Number($('taskPageSize')?.value) || 20;
  taskPage = 1;
  renderTasks();
}

async function loadTasks(){
  mvOwners.refresh();
  try{
    const d = await api('/admin/tasks?limit=200');
    allTasks = d.tasks || [];
    $('taskCount').textContent = allTasks.length;
    updateTaskStats(allTasks);
    renderTasks();
  }catch(e){
    $('taskBody').innerHTML = `<tr><td colspan="8" class="empty">加载失败：${esc(e.message)}</td></tr>`;
  }
}
async function delTask(id){
  const item = allTasks.find(t=>String(t.id)===id);
  if(!item || !['completed','failed','cancelled'].includes(mvTaskState(item.status)))return;
  if(!confirm('仅删除此条记录，保留媒体文件？'))return;
  try{ await api('/admin/tasks/' + encodeURIComponent(id), {method:'DELETE'}); loadTasks(); }
  catch(e){ toast('删除失败：' + e.message, 'bad'); }
}
async function clearTasks(){
  if(allTasks.some(t=>mvActive(t.status)||mvTaskState(t.status)==='unknown'))return toast('仍有未结束或状态未知的任务，请稍后清理。');
  if (!confirm('确定清空全部任务记录？（已生成的媒体文件不会被删除）')) return;
  try{
    const r = await api('/admin/tasks/clear', {method:'POST', body: JSON.stringify({keep: 0})});
    toast(`已清空 ${r.removed} 条记录`, 'ok'); loadTasks();
  }catch(e){ toast('清空失败：' + e.message, 'bad'); }
}
/* ================= 媒体库 ================= */
let _allMedia = [];
let _selectedMedia = new Set();
let _mediaKind = '';
let _mediaPage = 1;
let _mediaPageSize = 24;

function releaseMediaPlayer(){
  const video = $('mediaPlayer').querySelector('video');
  if (video){
    video.pause();
    video.removeAttribute('src');
    video.load();
  }
  $('mediaPlayer').replaceChildren();
}

function closeMediaPreview(){
  releaseMediaPlayer();
  if ($('mediaDialog').open) $('mediaDialog').close();
}

$('mediaDialog').addEventListener('close', releaseMediaPlayer);
$('mediaDialog').addEventListener('click', e => {
  if (e.target === $('mediaDialog')) closeMediaPreview();
});

function openMediaPreview(name){
  const media = _allMedia.find(m => m.name === name && m.kind === 'video');
  if (!media) return;
  releaseMediaPlayer();
  $('mediaPreviewTitle').textContent = name;
  const video = document.createElement('video');
  video.controls = true;
  video.playsInline = true;
  video.preload = 'none';
  // The original video URL is assigned only after an explicit click.
  video.src = media.url;
  $('mediaPlayer').appendChild(video);
  if (!$('mediaDialog').open) $('mediaDialog').showModal();
  video.play().catch(() => {}); // Controls remain available if autoplay is blocked.
}

$('mediaGrid').addEventListener('click', e => {
  const trigger = e.target.closest('[data-play-video]');
  if (!trigger || e.ctrlKey || e.metaKey || e.shiftKey || e.altKey) return;
  e.preventDefault();
  openMediaPreview(trigger.closest('.tile').dataset.name);
});

function getFilteredMedia(){
  if (!_mediaKind) return _allMedia;
  return _allMedia.filter(m => m.kind === _mediaKind);
}

function updateMediaSelectionUI(){
  const count = _selectedMedia.size;
  const list = getFilteredMedia();
  const allSelected = list.length > 0 && list.every(m => _selectedMedia.has(m.name));
  const btnSelAll = $('btnSelectAllMedia');
  const btnDel = $('btnDelSelectedMedia');
  const countEl = $('selMediaCount');

  if (countEl) countEl.textContent = count;
  if (btnDel) {
    btnDel.style.display = count > 0 ? 'inline-flex' : 'none';
    const delTip = LANG === 'en' ? `Delete selected (${count})` : `删除选中 (${count})`;
    btnDel.title = delTip;
    btnDel.setAttribute('aria-label', delTip);
  }
  if (btnSelAll) {
    btnSelAll.classList.toggle('is-active', allSelected);
    const tip = allSelected
      ? (LANG === 'en' ? 'Deselect all' : '取消全选')
      : (LANG === 'en' ? 'Select all' : '全选');
    btnSelAll.title = tip;
    btnSelAll.setAttribute('aria-label', tip);
  }

  document.querySelectorAll('.tile[data-name]').forEach(el => {
    const name = el.getAttribute('data-name');
    const chk = el.querySelector('.tile-check');
    const isSel = _selectedMedia.has(name);
    if (chk) chk.checked = isSel;
    if (isSel) el.classList.add('selected');
    else el.classList.remove('selected');
  });
}

function toggleMediaSelect(name){
  if (_selectedMedia.has(name)) {
    _selectedMedia.delete(name);
  } else {
    _selectedMedia.add(name);
  }
  updateMediaSelectionUI();
}

function toggleSelectAllMedia(){
  const list = getFilteredMedia();
  if (!list.length) return;
  const allSelected = list.every(m => _selectedMedia.has(m.name));
  if (allSelected) {
    list.forEach(m => _selectedMedia.delete(m.name));
  } else {
    list.forEach(m => _selectedMedia.add(m.name));
  }
  updateMediaSelectionUI();
}

function setMediaKind(kind){
  _mediaKind = kind;
  _mediaPage = 1;
  document.querySelectorAll('.media-seg .seg-btn').forEach(b => {
    b.classList.toggle('active', b.dataset.mkind === kind);
  });
  renderMedia();
}

function goMediaPage(p){ _mediaPage = Math.max(1, p); renderMedia(); }
function onMediaPageSizeChange(){
  _mediaPageSize = Number($('mediaPageSize')?.value) || 24;
  _mediaPage = 1;
  renderMedia();
}

function renderMedia(){
  const list = getFilteredMedia();
  const total = list.length;
  const pages = Math.max(1, Math.ceil(total / _mediaPageSize));
  if (_mediaPage > pages) _mediaPage = pages;
  const start = (_mediaPage - 1) * _mediaPageSize;
  const slice = list.slice(start, start + _mediaPageSize);

  if ($('mediaPagerInfo')){
    $('mediaPagerInfo').textContent = _mediaKind
      ? (LANG === 'en' ? `Showing ${total} of ${_allMedia.length} files` : `筛选出 ${total} / ${_allMedia.length} 个文件`)
      : (LANG === 'en' ? `${total} files total` : `共 ${total} 个文件`);
  }

  if ($('mediaPagerBtns')){
    const btns = [];
    btns.push(`<button type="button" class="pg-btn" ${_mediaPage <= 1 ? 'disabled' : ''} onclick="goMediaPage(${_mediaPage - 1})" aria-label="上一页">‹</button>`);
    const winStart = Math.max(1, Math.min(_mediaPage - 2, pages - 4));
    const winEnd = Math.min(pages, winStart + 4);
    if (winStart > 1) btns.push(`<button type="button" class="pg-btn" onclick="goMediaPage(1)">1</button>${winStart > 2 ? '<span class="pg-dots">…</span>' : ''}`);
    for (let p = winStart; p <= winEnd; p++){
      btns.push(`<button type="button" class="pg-btn ${p === _mediaPage ? 'active' : ''}" onclick="goMediaPage(${p})">${p}</button>`);
    }
    if (winEnd < pages) btns.push(`${winEnd < pages - 1 ? '<span class="pg-dots">…</span>' : ''}<button type="button" class="pg-btn" onclick="goMediaPage(${pages})">${pages}</button>`);
    btns.push(`<button type="button" class="pg-btn" ${_mediaPage >= pages ? 'disabled' : ''} onclick="goMediaPage(${_mediaPage + 1})" aria-label="下一页">›</button>`);
    $('mediaPagerBtns').innerHTML = btns.join('');
  }

  if (!_allMedia.length){
    $('mediaGrid').innerHTML = '<div class="empty">还没有生成任何媒体文件</div>';
    updateMediaSelectionUI();
    return;
  }
  if (!slice.length){
    $('mediaGrid').innerHTML = '<div class="empty">该分类下暂无媒体文件</div>';
    updateMediaSelectionUI();
    return;
  }

  $('mediaGrid').innerHTML = slice.map(m => {
    const isSel = _selectedMedia.has(m.name);
    const kindLabel = m.kind === 'video' ? '视频' : '图片';
    const openTip = m.kind === 'video' ? '播放视频' : '打开';
    return `
    <div class="tile ${isSel ? 'selected' : ''}" data-name="${esc(m.name)}">
      <label class="check-tag" title="勾选以批量操作" onclick="event.stopPropagation()">
        <input type="checkbox" class="tile-check" ${isSel ? 'checked' : ''} onchange="toggleMediaSelect(this.closest('.tile').dataset.name)">
      </label>
      <span class="tile-kind ${m.kind === 'video' ? 'is-vid' : 'is-img'}">${kindLabel}</span>
      ${m.kind === 'video'
        ? `<button type="button" class="thumb" data-play-video aria-label="播放视频" title="播放视频">
            ${m.thumbnail_url ? `<img src="${esc(m.thumbnail_url)}" loading="lazy" decoding="async" alt="" onerror="this.hidden=true">` : ''}
            <span class="play-icon" aria-hidden="true">▶</span>
          </button>`
        : `<div class="thumb"><img src="${esc(m.url)}" loading="lazy" alt=""></div>`}
      <div class="meta">
        <div class="nm" title="${esc(m.name)}">${esc(m.name)}</div>
        <div style="margin-top:3px">${fmtBytes(m.bytes)} · ${fmtTime(m.mtime)}</div>
        <div class="ac">
          <a class="tile-ic-btn info" href="${esc(m.url)}" target="_blank" ${m.kind === 'video' ? 'data-play-video' : ''} title="${openTip}" aria-label="${openTip}">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"/><polyline points="15 3 21 3 21 9"/><line x1="10" y1="14" x2="21" y2="3"/></svg>
          </a>
          <a class="tile-ic-btn" href="${esc(m.url)}" download title="下载" aria-label="下载">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="7 10 12 15 17 10"/><line x1="12" y1="15" x2="12" y2="3"/></svg>
          </a>
          <button class="tile-ic-btn" title="用作参考" onclick="takeMedia(this.closest('.tile').dataset.name)">＋</button>
          <button type="button" class="tile-ic-btn danger"  onclick="delSingleMedia(this.closest('.tile').dataset.name)" title="删除" aria-label="删除">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polyline points="3 6 5 6 21 6"/><path d="M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6"/><path d="M10 11v6"/><path d="M14 11v6"/><path d="M9 6V4a1 1 0 0 1 1-1h4a1 1 0 0 1 1 1v2"/></svg>
          </button>
        </div>
      </div>
    </div>`;
  }).join('');
  updateMediaSelectionUI();
}

async function delSingleMedia(name){
  if (!confirm(`确定要删除媒体文件「${name}」？此操作无法撤销。`)) return;
  try{
    const r = await api('/admin/media/delete', {
      method: 'POST',
      body: JSON.stringify({ names: [name] })
    });
    if (r.removed > 0) {
      toast('删除成功', 'ok');
      _selectedMedia.delete(name);
      loadMedia();
    } else {
      toast('文件不存在或已被删除', 'warn');
      loadMedia();
    }
  }catch(e){
    toast('删除失败：' + e.message, 'bad');
  }
}

async function delSelectedMedia(){
  const count = _selectedMedia.size;
  if (!count) return toast('请先选择要删除的媒体文件', 'warn');
  if (!confirm(`确定要永久删除选中的 ${count} 个媒体文件？此操作无法撤销。`)) return;

  const names = Array.from(_selectedMedia);
  const btn = $('btnDelSelectedMedia');
  if (btn) btn.disabled = true;

  try{
    const r = await api('/admin/media/delete', {
      method: 'POST',
      body: JSON.stringify({ names })
    });
    toast(`已成功删除 ${r.removed || 0} 个文件`, 'ok');
    _selectedMedia.clear();
    loadMedia();
  }catch(e){
    toast('批量删除失败：' + e.message, 'bad');
  }finally{
    if (btn) btn.disabled = false;
  }
}

let mediaRequest=0;
window.addEventListener('mv-chat-image',()=>{
  if(tabName==='media')loadMedia(true)
});
async function loadMedia(background=false){
  const request=++mediaRequest;
  if(!background)closeMediaPreview();
  try{
    const d = await api('/admin/media');
    if(request!==mediaRequest)return;
    const ms = d.media || [];
    _allMedia = ms;
    const validNames = new Set(ms.map(m => m.name));
    for (const name of Array.from(_selectedMedia)) {
      if (!validNames.has(name)) _selectedMedia.delete(name);
    }
    $('mediaCount').textContent = ms.length;
    $('sMedia').textContent = ms.length;
    renderMedia();
  }catch(e){ if(background||request!==mediaRequest)return; $('mediaGrid').innerHTML = `<div class="empty">加载失败：${esc(e.message)}</div>`; }
}
let generationQueueLoaded = false;
function renderGenerationQueue(settings, config) {
  if (!settings) return;
  if (!generationQueueLoaded) { $('generationQueueTimeout').value = settings.queue_timeout; generationQueueLoaded = true; }
  $('generationQueueSummary').textContent = LANG === 'en'
    ? `Execution budget: video ${config.video_timeout}s · image ${config.image_timeout}s`
    : `实际生成时限：视频 ${config.video_timeout} 秒 · 图片 ${config.image_timeout} 秒`;
}
async function saveGenerationQueue() {
  if (!$('generationQueueForm').reportValidity()) return;
  const button=$('generationQueueSave');button.disabled=true;
  try { await api('/admin/generation-queue',{method:'PUT',body:JSON.stringify({queue_timeout:Number($('generationQueueTimeout').value)})}); generationQueueLoaded=false;await loadStatus();toast('排队设置已保存','ok'); }
  catch(e){toast(e.message,'bad');}finally{button.disabled=false;}
}
function taskDuration(task) {
  if (task.total_elapsed == null && task.queue_elapsed == null) return task.elapsed ? `${task.elapsed}s` : '—';
  const total = task.total_elapsed ?? Math.max(0, Date.now()/1000 - task.created_at);
  const queue = task.status === 'queued' ? total : task.queue_elapsed || 0;
  const generation = task.elapsed ?? (task.status === 'processing' ? Math.max(0, total - queue) : 0);
  return `${LANG === 'en' ? 'Queue' : '排队'} ${queue.toFixed(1)}s<br>${LANG === 'en' ? 'Generate' : '生成'} ${generation.toFixed(1)}s<br>${LANG === 'en' ? 'Total' : '总计'} ${total.toFixed(1)}s`;
}


/* ================= 总览刷新 ================= */
async function loadStatus(){
  try{
    const d = await api('/admin/status');
    renderGenerationQueue(d.generation_queue, d.config);
    $('pSvc').className = 'pill on';
    $('pSvc').innerHTML = '<span class="led"></span>服务 <b>正常</b>';
    $('pBr').className = 'pill ' + (d.browser_running ? 'on' : 'off');
    $('pBr').innerHTML = `<span class="led"></span>浏览器 <b>${d.browser_running ? '运行中' : '空闲'}</b>`;
    $('sMedia').textContent = d.media_count ?? 0;
    if (d.base_url){ $('dBase').textContent = d.base_url; $('inBase').value = d.base_url; }
  }catch(e){
    if (authOK === false){
      $('pSvc').className = 'pill';
      $('pSvc').innerHTML = '<span class="led"></span>服务 <b>待登录</b>';
    } else {
      $('pSvc').className = 'pill off';
      $('pSvc').innerHTML = '<span class="led"></span>服务 <b>' + esc(e.message).slice(0,28) + '</b>';
    }
  }
}


/* Navigation and preferences */
let tabName='studio',updating=false;
const tabs=$('mainTabs'),msg=$('updateMsg');
function note(text){msg.textContent=text;msg.hidden=!text}
function goTab(name){
 const studio=name==='studio';
 const target=studio?$('studioMain'):$('tab-'+name);
 if(!target)return;
 closeMediaPreview();closeRowMenus();
 navOpen(false);
 for(const b of tabs.children){
   if(b.dataset.t===name)b.setAttribute('aria-current','page');else b.removeAttribute('aria-current')
 }
 document.title='MuseVideo2API · '+tabs.querySelector('[data-t="'+name+'"]').title;
 tabName=name;$('studioMain').hidden=!studio;$('operations').hidden=studio;
 for(const b of tabs.children)b.classList.toggle('current',b.dataset.t===name);
 document.querySelectorAll('#operations .tab').forEach(t=>{t.hidden=t!==target;t.classList.toggle('active',t===target)});
 if(studio){window.mvRecent();window.mvStatus()}else{$('mvView').querySelector('video')?.pause();loadStatus()}
 if(name==='cookie'){lastAccounts=null;watchAccounts()}
 if(name==='pool'){loadPool();window.mvStartReceiver?.()}
 if(name==='tasks')loadTasks()
 if(name==='media')loadMedia()
 if(name==='cookie'||name==='settings'){keyShown=false;renderKey();loadApikey()}
 else{realKey='';keyShown=false;$('inKey').value='';$('exKey').value='';$('cmdText').textContent=''}
 if(name==='docs')schema();
 window.mvConversation?.(name==='chat');
 scrollTo(0,0)
}
const glyphs={
 studio:"M3 5h12v14H3z M15 10l6-4v12l-6-4 M7 9h4",
 chat:"M5 4h14a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H9l-6 4V6a2 2 0 0 1 2-2M8 9h8M8 13h5",
 tasks:"M8 3h9l3 3v14H4V3h4 M8 9h8 M8 13h8 M8 17h4",
 media:"M3 4h18v16H3z M3 17l6-6 5 5 3-3 4 4 M15 9h1",
 pool:"M3 20v-2a5 5 0 0 1 5-5h3a5 5 0 0 1 5 5v2M13 7a3.5 3.5 0 1 1-7 0 3.5 3.5 0 1 1 7 0M16 4a3 3 0 0 1 0 6 M18 14q4 1 3 6",
 cookie:"M4 16v4h16v-4M12 15V3M7 8l5-5 5 5",
 docs:"M3 5q5-2 9 1 4-3 9-1v15q-5-2-9 1-4-3-9-1zM12 6v15",
 settings:"M3 6h5m4 0h9M3 12h10m4 0h4M3 18h4m4 0h10M12 6a2 2 0 1 1-4 0 2 2 0 0 1 4 0M17 12a2 2 0 1 1-4 0 2 2 0 0 1 4 0M11 18a2 2 0 1 1-4 0 2 2 0 0 1 4 0"
};
for(const b of tabs.children){
 const name=b.dataset.t;
 b.title=b.textContent;b.setAttribute('aria-label',b.title);
 b.innerHTML='<svg viewBox="0 0 24 24" width="19" height="19" fill="none" stroke="currentColor" stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="'+glyphs[name]+'"/></svg><span>'+b.title+'</span>';
}
function navOpen(on){
 document.body.classList.toggle('navOpen',on);
 $('navToggle').setAttribute('aria-expanded',String(on));$('navShade').hidden=!on;
}
$('navToggle').onclick=()=>navOpen(!document.body.classList.contains('navOpen'));
$('navShade').onclick=()=>navOpen(false);
document.addEventListener('keydown',e=>{if(e.key==='Escape')navOpen(false)});
window.matchMedia('(max-width:850px)').addEventListener('change',()=>navOpen(false));
tabs.onclick=e=>{const b=e.target.closest('button[data-t]');if(b){navOpen(false);goTab(b.dataset.t)}};
$('mvLive').onclick=()=>{goTab('studio');$('mvScreen').scrollIntoView({block:'center'})};

$('mvOnline').onclick=()=>goTab('pool');
new ResizeObserver(()=>document.documentElement.style.setProperty('--barHeight',document.querySelector('body>header').offsetHeight+'px')).observe(document.querySelector('body>header'));
setInterval(()=>{
 if(document.hidden||tabName==='studio'||updating)return;
 if(tabName==='pool'&&!$('proxyDialog').open&&!document.querySelector('.more-trigger[aria-expanded=true]'))loadPool()
 if(tabName==='tasks')loadTasks()
 loadStatus()
},8000);
async function schema(){
 try{
  const r=await fetch('/openapi.json',{cache:'no-store'});if(!r.ok)throw Error('未提供 OpenAPI 接口说明');
  const doc=await r.json(),paths=doc.paths;
  const operations=Object.entries(paths).flatMap(([k,v])=>Object.keys(v).filter(m=>['get','put','post','patch','delete','head'].includes(m)).map(m=>m.toUpperCase()+'  '+k));
  const required=['POST  /v1/videos','GET  /v1/videos/{task_id}','POST  /v1/images/tasks','GET  /admin/accounts','GET  /admin/media','GET  /admin/tasks','GET  /admin/status','POST  /v1/chat/completions'];
  const missing=required.filter(x=>!operations.includes(x));
  $('schemaState').textContent='服务器提供 '+operations.length+' 个操作 · '+(missing.length?'缺少 '+missing.join('、'):'主要接口齐全');
  $('schemaList').textContent=operations.join('\n');
  return missing
 }catch(e){$('schemaState').textContent=e.message;return ['OpenAPI']}
}
$('findAccount').oninput=()=>{clearTimeout(window.findTimer);window.findTimer=setTimeout(loadPool,160)};
$('accountState').onchange=loadPool;
$('startImport').onclick=()=>goTab('cookie');
$('emptyImport').onclick=()=>{$('newCookie').value=$('newLabel').value='';$('newCookie').oninput()};
$('newCookie').oninput=()=>{$('pendingCount').textContent='待导入 '+$('newCookie').value.split(/\n/).filter(v=>v.trim()).length+' 个账号'};
$('importBtn').onclick=async()=>{
 const val=$('newCookie').value.trim();
 if(!val)return toast('请填写自己的 Muse 登录凭证');
 if(!val.includes('hatch_sess'))return toast('未找到必要的会话字段，请检查输入或使用扩展导入');
 $('importBtn').disabled=true;
 try{await addAccount(false);window.mvStatus()}finally{$('importBtn').disabled=false}
};
const prefs=mvPreferences();
$('prefTime').value=prefs.timeMode?prefs.time:'';$('prefMode').value=prefs.mode||'ref';$('prefKind').value=prefs.kind||'video';$('prefRatio').value=prefs.aspectRatio||'auto';
$('savePref').onclick=()=>{
 if(!$('prefTime').reportValidity())return;
 localStorage.setItem('mv.preferences',JSON.stringify({timeMode:true,time:+$('prefTime').value,mode:$('prefMode').value,kind:$('prefKind').value,aspectRatio:$('prefRatio').value}));
 window.applyPrefs();toast('已保存并应用创作偏好')
};
async function checkTools(){
 try{
 const r=await (await fetch('/studio-id',{cache:'no-store'})).json();
 $('mvVersion').textContent='MuseVideo2API '+r.studio;
 $('ffState').textContent=r.delivery!=='v2'?'送达检测兼容模式 · 请检查生成服务版本':r.ffmpeg?'媒体工具就绪':'媒体工具准备中，基础创作可用'
 }catch{}
}
checkTools();setInterval(()=>{if(tabName==='settings')checkTools()},12000);

let lastAccounts=null,checkingAccounts=false;
async function watchAccounts(){
 if(tabName!=='cookie'||checkingAccounts||document.hidden)return;
 checkingAccounts=true;
 try{
   const d=await api('/admin/accounts');
   const ids=d.accounts.map(a=>a.id);
   const added=lastAccounts&&ids.filter(id=>!lastAccounts.includes(id)).length;
   $('receive').textContent='已连接 · 共 '+ids.length+' 个账号';
   if(added){
     $('receiveText').textContent='刚刚新增 '+added+' 个账号，可在账号池测试会话。';
     window.mvStatus();toast('已同步新增账号');
   }else if(lastAccounts===null)$('receiveText').textContent='正在等待导入，每 4 秒自动刷新。';
   lastAccounts=ids;
 }catch(e){$('receive').textContent=e.message}
 finally{checkingAccounts=false}
}
setInterval(watchAccounts,4000);
window.addEventListener('focus',watchAccounts);
$('copyExtensions').onclick=()=>copyText(navigator.userAgent.includes('Edg/')?'edge://extensions/':'chrome://extensions/');
window.mvAPI('/studio-extension-path').then(d=>{
 if(d.path){$('copyFolder').hidden=false;$('copyFolder').onclick=()=>copyText(d.path)}
}).catch(()=>{});
