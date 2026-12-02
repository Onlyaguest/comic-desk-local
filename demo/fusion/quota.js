// 额度小标：装了 CodexBar 时，顶栏显示各家 AI 这一档额度还剩多少、多久重置。
// 开页读一次，点「更新会话索引」或小标里的「再读一次」时再读；不轮询、不记账号。没装 CodexBar 就什么都不显示。
(() => {
  'use strict';
  const esc = x => String(x ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const tools = document.querySelector('.fusion-tools');
  if (!tools) return;
  const wrap = document.createElement('div'); wrap.className = 'desk-quota'; wrap.hidden = true;
  wrap.innerHTML = '<button type="button" aria-expanded="false" aria-controls="deskQuotaList"></button><div id="deskQuotaList" class="quota-panel" hidden></div>';
  const status = tools.querySelector('.agent-status');
  status ? status.after(wrap) : tools.prepend(wrap);
  const btn = wrap.querySelector('button'), panel = wrap.querySelector('.quota-panel');
  const close = () => { panel.hidden = true; btn.setAttribute('aria-expanded', 'false'); };
  btn.onclick = () => { const open = panel.hidden; panel.hidden = !open; btn.setAttribute('aria-expanded', String(open)); };
  document.addEventListener('keydown', e => { if (e.key === 'Escape') close(); });
  document.addEventListener('click', e => { if (!wrap.contains(e.target)) close(); });

  const until = iso => {
    const t = Date.parse(iso || ''); if (!t) return '';
    const m = Math.round((t - Date.now()) / 60000); if (m <= 0) return '';
    if (m < 60) return m + ' 分钟后重置';
    if (m < 1440) return Math.floor(m / 60) + ' 小时' + (m % 60 ? ' ' + (m % 60) + ' 分' : '') + '后重置';
    const d = new Date(t); return `${d.getMonth() + 1} 月 ${d.getDate()} 日 ${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')} 重置`;
  };
  const level = left => left <= 10 ? 'low' : left <= 30 ? 'mid' : 'ok';
  const first = x => x.windows && x.windows[0];

  let loading = false;
  async function load() {
    if (loading) return; loading = true;
    let d;
    try { const r = await fetch('./api/desk/quota', {cache: 'no-store'}); d = await r.json(); } catch { d = null; }
    loading = false;
    if (!d || !d.ok || !d.installed) { wrap.hidden = true; close(); return; }  // 没装 CodexBar：不显示、不报错
    const items = d.items || [];
    wrap.hidden = false;
    const chips = items.filter(first).map(x => `${x.name} ${first(x).left}%`);
    const low = items.some(x => first(x) && first(x).left <= 10);
    btn.textContent = '⛽ ' + (chips.length ? chips.slice(0, 3).join(' · ') + (chips.length > 3 ? ' …' : '') : '额度读不到');
    btn.title = (d.demo ? '样例数据 · ' : '') + '各家这一档额度还剩多少（来自 CodexBar，开页时读一次）';
    btn.classList.toggle('low', low); btn.classList.toggle('none', !chips.length);
    const rows = items.map(x => {
      if (!x.windows.length && x.credits == null) return `<li class="bad"><b>${esc(x.name)}</b><small>读不到：${esc(x.error)}</small></li>`;
      const bars = x.windows.map(w => `<div class="quota-win"><span>${esc(w.label)}</span><i class="${level(w.left)}"><em style="width:${w.left}%"></em></i><b>剩 ${w.left}%</b><small>${esc(until(w.resetsAt))}</small></div>`).join('');
      const credit = x.credits != null ? `<div class="quota-win"><span>余额</span><b>${esc(x.credits)}</b></div>` : '';
      return `<li><b>${esc(x.name)}</b>${bars}${credit}</li>`;
    }).join('');
    const foot = d.demo ? '样例数据，不对应真实账号。装了 <a href="https://github.com/steipete/CodexBar" target="_blank" rel="noopener">CodexBar</a> 并接真实会话后显示你自己的。'
      : `来自 CodexBar · ${d.readable} 家读到${d.unreadable ? `、${d.unreadable} 家读不到` : ''}${d.error ? ' · ' + esc(d.error) : ''}。只在开页和手动刷新时读，不记账号。`;
    panel.innerHTML = `<ul>${rows || '<li class="bad"><small>CodexBar 没开任何一家</small></li>'}</ul><p>${foot}</p><button type="button" class="again">再读一次</button>`;
    panel.querySelector('.again').onclick = () => { btn.textContent = '⛽ 读取中…'; load(); };
  }
  document.addEventListener('click', e => { if (e.target.closest('#refreshIndex')) setTimeout(load, 1500); });
  load();
})();
