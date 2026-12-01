/* 今日桌签。保留原书桌、收件格和相机，通过已存在的入口走到详情。 */
(() => {
  'use strict';
  const $ = (s, r = document) => r.querySelector(s);
  const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const time = x => x ? new Date(x).toLocaleString('zh-CN', {timeZone:'Asia/Shanghai',month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',hour12:false}) : '暂无核对记录';
  const expired = x => x.stale || !x.checkedAt || Date.now() - x.checkedAt > 1800000;
  const page = document.createElement('main'); page.id = 'morningPage'; page.setAttribute('aria-label', '今日桌签');
  page.innerHTML = `<div class="morning-paper">
    <div class="journal-binding" aria-hidden="true"><i></i><i></i><i></i><i></i><i></i><i></i></div>
    <header class="morning-heading"><div class="journal-title"><p class="morning-eyebrow">元子的书桌 <span> / </span> DAILY JOURNAL</p><h1>今日桌签<span> ✳</span></h1><p class="morning-subtitle">把要紧的事放在眼前，留一点空白给自己。</p></div><div class="journal-date"><div id="morningDate"></div><span class="journal-date-mark" aria-hidden="true">one day at a time</span></div></header>
    <div class="journal-toolbar"><span class="journal-greeting">今天，先从这里开始。</span><div class="morning-heading-actions"><small id="morningReadAt">正在读取本机纸卡…</small><button id="morningRefresh" class="morning-primary">↻ 刷到最新</button><button id="morningDesk">回到书桌 ↗</button></div></div>
    <nav class="morning-mobile-index" aria-label="桌签目录"><button data-jump=".morning-today">今天 <b id="morningTodayTotal">—</b></button><button data-jump="#morningWaiting">等我 <b id="morningWaitingTotal">—</b></button><button data-jump=".morning-yesterday">昨天 <b id="morningYesterdayTotal">—</b></button></nav>
    <div id="morningProgress" role="status" aria-live="polite" hidden></div>
    <div id="morningWarning" class="morning-warning" role="status" hidden></div>
    <div class="morning-layout"><div class="morning-main">
      <section class="morning-section morning-today"><div class="morning-section-heading"><h2><span>01</span> 先看这三件</h2><button data-action="board">完整事项板 ↗</button></div><p class="morning-caption" id="todayTime">正在核对清单…</p><div id="morningToday" class="morning-today-list"><div class="morning-loading">正在把今天的纸卡摆好…</div></div></section>
      <section class="morning-section morning-waiting-section"><div class="morning-section-heading"><h2><span>02</span> 等我拍板 <b id="morningWaitingCount">—</b></h2><button data-action="inbox">打开收件格 ↗</button></div><p class="morning-caption" id="waitingTime">正在核对收件时间…</p><div id="morningWaiting" class="morning-waiting-list"></div></section>
      <section class="morning-section morning-lines-section"><div class="morning-section-heading"><h2><span>03</span> 按主线展开</h2><small id="linesTime"></small></div><div id="morningLines" class="morning-lines"></div></section>
    </div><aside class="morning-aside">
      <section class="morning-calendar"><div class="journal-tape" aria-hidden="true"></div><h2>截止之前</h2><small id="deadlineTime"></small><div id="morningDeadlines"></div></section>
      <section class="morning-yesterday"><div class="morning-section-heading"><h2>昨天留下了什么</h2><span aria-hidden="true">◉</span></div><p id="yesterdayTime" class="morning-caption"></p><div id="morningYesterday"></div><button data-action="summary" class="morning-summary-button">打开照相机 ↗</button></section>
      <section class="morning-section morning-study"><div class="morning-section-heading"><h2>学习书架</h2></div><p class="morning-caption">查看已登记的 GitHub 项目与学习结果。</p><button data-action="github" class="morning-summary-button">打开学习书架 ↗</button></section>\n      <section class="morning-schedule"><div class="morning-section-heading"><h2>早间刷新</h2><button id="morningSchedule" role="switch" aria-checked="false" aria-label="开启早间自动刷新" disabled><i></i></button></div><p id="scheduleDescription">正在核对本机任务…</p><small id="scheduleTime"></small><p id="scheduleMessage" role="status"></p></section>
    </aside></div>
    <footer class="morning-footer"><span>一张桌签，一天的起点。<i aria-hidden="true"> / </i></span><div id="morningFreshness" aria-label="各来源核对时间"></div><button id="morningMoreSources" aria-expanded="false">展开数据时间 ▾</button></footer>
  </div>`;
  document.body.append(page);
  const home = document.createElement('button'); home.id = 'morningHome'; home.setAttribute('aria-label','台历 · 今日桌签');
  const todayValue=()=>new Intl.DateTimeFormat('sv-SE',{timeZone:'Asia/Shanghai'}).format(new Date());
  home.innerHTML='<span>'+new Date().toLocaleDateString('en-US',{month:'short',timeZone:'Asia/Shanghai'})+'</span><b>'+Number(todayValue().slice(8))+'</b>';
  $('.fusion-tools').prepend(home);
  let data, loadTicket = 0, selectedDay, journal, monthValue, monthTicket=0, latestJob, poll, refreshBusy = false, ticket = 0, returning = null;
  const returnFrom = selector => { returning = document.querySelector(selector); };
  const observer = new MutationObserver(() => { if (returning?.hidden) { returning = null; show(); } });
  document.querySelectorAll('.fusion-backdrop, #waitingInbox').forEach(el => observer.observe(el,{attributes:true,attributeFilter:['hidden']}));
  $('#nearBoard').addEventListener('click',()=>{if(!page.hidden){returnFrom('.fusion-backdrop');hide();}},true);
  $('#arrangeDesk').addEventListener('click',()=>{if(!page.hidden)hide();},true);
  const show = () => { page.hidden = false; document.body.classList.add('morning-open'); $('#viewport').inert = true; home.setAttribute('aria-pressed','true'); };
  const hide = () => { page.hidden = true; document.body.classList.remove('morning-open'); $('#viewport').inert = false; home.setAttribute('aria-pressed','false'); };
  home.onclick = () => { show(); navigate(todayValue()); $('#morningDesk').focus(); };
  const calendar=$('[data-obj="calendar"]');calendar.setAttribute('aria-label','台历 · 今日桌签');
  calendar.addEventListener('mouseenter',()=>{$('#label').textContent='台历 · 今日桌签';});
  const openCalendar=e=>{e.preventDefault();e.stopImmediatePropagation();if(document.body.classList.contains('arranging'))return;show();navigate(todayValue());$('#morningDesk').focus();};
  calendar.addEventListener('click',openCalendar,true);
  calendar.addEventListener('keydown',e=>{if(e.key==='Enter'||e.key===' ')openCalendar(e);},true);
  $('#morningDesk').onclick = () => { hide(); (matchMedia('(max-width:760px)').matches?home:calendar).focus(); };
  async function api(path, body) {
    const response = await fetch(path, {cache:'no-store',signal:AbortSignal.timeout(20000), ...(body === undefined ? {} : {method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)})});
    if(!response.headers.get('content-type')?.includes('application/json')) throw Error('书桌服务未就绪，请稍后重试');
    const value = await response.json(); if (!response.ok) throw Error(value.error || '书桌服务暂不可用'); return value;
  }
  function paint() {
    if (!data) return;
    const date = new Date(data.date + 'T12:00:00+08:00'), old = data.freshness.filter(expired), boardOld = old.some(x => x.id === 'space');
    $('.morning-eyebrow').textContent=data.demo?'离线虚构样例 / DAILY JOURNAL':'本机登记数据 / DAILY JOURNAL';
    $('#morningDate').innerHTML = `<span>${date.toLocaleDateString('zh-CN',{month:'long',timeZone:'Asia/Shanghai'})} · ${date.toLocaleDateString('zh-CN',{weekday:'long',timeZone:'Asia/Shanghai'})}</span><strong>${date.getUTCDate()}</strong><small>${data.date.slice(0,4)} / 今天的台历</small>`;
    $('#morningReadAt').textContent = '本页读取 ' + time(data.readAt);
    $('#morningWarning').hidden = !old.length;
    $('#morningWarning').innerHTML = old.length ? `<b>有 ${old.length} 路数据待核对</b><span>${old.map(x => esc(x.label)).join('、')}。纸卡保留原时间，刷新失败也会在这里说明。</span>` : '';
    $('#todayTime').textContent = `${boardOld ? '旧快照 · 先核对再安排' : '按源清单日期排序 · 三件候选'} / ${time(data.boardCheckedAt)}`;
    $('#morningToday').innerHTML = data.today.map((c,i) => `<button class="morning-task" data-action="${c.card?'card':'board'}" data-id="${esc(c.card||'')}"><span class="morning-number">0${i+1}</span><div><small>${c.date === data.date ? '今天的清单' : esc((c.date||'未标日期')+' 留下的事')} ${c.carried?'· 延续':''}</small><h3>${esc(c.title)}</h3><p>${esc((c.next||'打开原事项，核对下一步。').replace(/https?:\/\/\S+/g,'[材料链接见原事项]'))}</p></div><span class="morning-arrow" aria-hidden="true">↗</span></button>`).join('') || '<p class="morning-empty">还没有今天的清单。打开事项板，从主线里挑一件放到手边。</p>';
    $('#morningWaitingCount').textContent = data.waitingCount;
    $('#morningTodayTotal').textContent=data.today.length;$('#morningWaitingTotal').textContent=data.waitingCount;$('#morningYesterdayTotal').textContent=data.yesterday.count;
    const mail = data.freshness.find(x=>x.id==='inbox');
    $('#waitingTime').textContent = `${expired(mail)?'待核对旧源':'已核对'} / 读取 ${time(mail.checkedAt)}${mail.sourceBuiltAt?' · 原清单 '+time(mail.sourceBuiltAt):''}`;
    $('#morningWaiting').innerHTML = data.waiting.map(c => `<button class="morning-waiting" data-action="inbox" data-id="${esc(c.id)}"><span class="morning-tag">${esc(c.kind)}</span><div><h3>${esc(c.title)}</h3><p>${esc(c.text)}</p><small>起于 ${esc(c.since||'未标日期')}${c.canStamp?' · 可盖章':''}</small></div><span aria-hidden="true">↗</span></button>`).join('') || '<p class="morning-empty">暂无未盖章的等待项。已有评价仍在收件格里。</p>';
    $('#linesTime').textContent = time(data.boardCheckedAt);
    $('#morningLines').innerHTML = data.projects.map(p=>`<button data-action="project" data-id="${esc(p.id)}"><span>${esc(p.title)}</span><strong>${p.total}<small> 件</small></strong><small>${p.waiting} 等我 · ${p.doing} 在做</small></button>`).join('') || '<p class="morning-empty">暂无主线纸卡。</p>';
    $('#deadlineTime').textContent = `${expired(mail)?'旧源待核对':'原清单已读取'} · ${time(mail.checkedAt)}`;
    const upcoming=data.deadlines.filter(c=>c.days>=0), past=data.deadlines.filter(c=>c.days<0), shown=(upcoming.length?upcoming:past).slice(0,2);
    $('#morningDeadlines').innerHTML = shown.map(c=>`<button class="morning-deadline ${c.days<=3?'urgent':''}" data-action="inbox" data-id="${esc(c.id)}"><b>${c.days<0?'已过 '+(-c.days)+' 天':c.days===0?'今天截止':c.days+' 天后'}</b><span>${esc(c.title)}</span><small>${c.due}${c.count>1?' · '+c.count+' 项等待':''}</small></button>`).join('')+(data.deadlines.length>shown.length?`<button class="morning-deadline-more" data-action="inbox">${upcoming.length&&past.length?past.length+' 个已过截止日待核对':'还有 '+(data.deadlines.length-shown.length)+' 个截止日'} ↗</button>`:'') || '<p class="morning-empty">原清单没有明确截止日。<br>日期未标，不等于没有截止。</p>';
    const y = data.yesterday, summary = y.summary;
    const indexes=data.freshness.filter(x=>['codex','claude','cohub'].includes(x.id));
    $('#yesterdayTime').textContent = `${y.date} / 索引核对 ${time(Math.min(...indexes.map(x=>x.checkedAt||0)))}${indexes.some(expired)?' · 有旧索引':''}`;
    $('#morningYesterday').innerHTML = `<p class="morning-yesterday-count"><b>${y.count}</b> 张纸卡有更新记录</p>${y.cards.map(c=>`<button class="morning-yesterday-item" data-action="card" data-id="${esc(c.id)}"><small>${esc(c.sourceLabel)}</small><span>${esc(c.title)}</span></button>`).join('')}<p class="morning-summary-state ${summary.state==='failed'?'failed':''}">${esc(summary.state==='done'?'已登记昨日总结，可从照相机查看':summary.state==='running'?'昨日总结正在生成，可打开相机查看':summary.state==='failed'?'昨日总结未生成（'+time(summary.finishedAt)+'）：'+summary.error:'昨日总结尚未生成')}</p><small class="morning-caption">索引有缺口时不代表全天完整；核对时间见下方。</small>`;
    paintSchedule(); paintFreshness();
  }
  function paintSchedule() {
    if(selectedDay!==todayValue() || !data?.schedule)return;
    const schedule = data.schedule, button = $('#morningSchedule');
    button.disabled = schedule.available === false; button.setAttribute('aria-checked',String(schedule.enabled)); button.setAttribute('aria-label',schedule.enabled?'暂停早间自动刷新':'开启早间自动刷新');
    $('#scheduleDescription').textContent = schedule.available === false ? '未接入自动刷新，请使用手动更新。' : `${schedule.enabled?'已开启':'已暂停'} · 每天 ${schedule.time} / 登录后`;
    $('#scheduleTime').textContent = `${schedule.loaded?'本机服务已加载':'本机服务未加载，自动刷新不可用'} · 最近运行 ${time(schedule.last.finishedAt)}${schedule.last.ok===false?' · 部分失败':''} / 状态核对 ${time(data.readAt)}`;
  }
  function paintFreshness() {
    if (!data) return;
    $('#morningFreshness').innerHTML = data.freshness.map(x=>`<span class="morning-source ${expired(x)?'old':''}" title="${esc(x.error||'')}"><i></i><b>${esc(x.label)}</b><small>${expired(x)?'待核对':'已核对'} · ${time(x.checkedAt)}${x.sourceBuiltAt?' / 原清单 '+time(x.sourceBuiltAt):''}${x.error?' · '+esc(x.error):''}</small></span>`).join('');
  }
  const nav=document.createElement('nav');nav.className='jd-nav';nav.setAttribute('aria-label','手账翻页');
  nav.innerHTML='<button id="jdPrev" disabled></button><button id="jdToday">今天</button><button id="jdNext" disabled></button><button id="jdPast" disabled aria-expanded="false" aria-controls="jdMonth">往日 ▦</button>';
  const month=document.createElement('section');month.id='jdMonth';month.className='jd-month';month.hidden=true;month.setAttribute('aria-label','往日月历');
  const archive=document.createElement('div');archive.className='jd-archive';archive.hidden=true;
  $('#morningWarning').before(archive);
  const back=document.createElement('div');back.className='jd-backfill';back.hidden=true;$('.morning-layout').before(back);
  $('.journal-date').append(month);
  const mobile=matchMedia('(max-width:760px)');
  function placeNav(){if(mobile.matches){$('.journal-toolbar').after(nav);$('.morning-paper').append(month);}else{$('.journal-date').append(nav,month);}}
  mobile.addEventListener('change',placeNav);placeNav();
  function hashDay(){return new URLSearchParams(location.hash.slice(1)).get('day') || todayValue();}
  function navigate(day){if(!day)return;closeMonth();if(location.hash!=='#day='+day)location.hash='day='+day;else load();}
  window.addEventListener('hashchange',()=>load());
  $('#jdPrev').onclick=()=>navigate(journal?.prev);$('#jdNext').onclick=()=>navigate(journal?.next);$('#jdToday').onclick=()=>navigate(todayValue());
  function closeMonth(){monthTicket++;month.hidden=true;$('#jdPast').setAttribute('aria-expanded','false');}
  $('#jdPast').onclick=()=>{if(!month.hidden){closeMonth();return;}month.hidden=false;$('#jdPast').setAttribute('aria-expanded','true');loadMonth(selectedDay.slice(0,7));};
  document.addEventListener('click',e=>{if(!month.hidden&&!e.composedPath().includes(month)&&!e.target.closest('#jdPast'))closeMonth();});
  const shortDay=day=>day?(day.slice(0,7)===selectedDay.slice(0,7)?Number(day.slice(8))+' 日':Number(day.slice(5,7))+'/'+Number(day.slice(8))):'';
  function paintNav(){
    $('#jdPast').disabled=false;
    $('#jdPrev').textContent=journal.prev?'‹ '+shortDay(journal.prev):'‹';$('#jdPrev').disabled=!journal.prev;$('#jdPrev').setAttribute('aria-label',journal.prev?'上一个有记录的日子 '+journal.prev:'没有更早的一页');
    $('#jdNext').textContent=journal.next?shortDay(journal.next)+' ›':'›';$('#jdNext').disabled=!journal.next;$('#jdNext').setAttribute('aria-label',journal.next?'下一个有记录的日子 '+journal.next:'没有更新的一页');
    if(selectedDay===todayValue())$('#jdToday').setAttribute('aria-current','date');else $('#jdToday').removeAttribute('aria-current');
  }
  async function loadMonth(value){
    const t=++monthTicket;monthValue=value;month.innerHTML='<p role="status">正在翻开月历…</p>';
    try{
      const result=await api('./api/desk/journal/month?month='+value);if(t!==monthTicket)return;
      const first=new Date(value+'-01T12:00:00+08:00'),pad=(first.getUTCDay()+6)%7,total=new Date(Number(value.slice(0,4)),Number(value.slice(5)),0).getDate();
      const records=new Map(result.days.map(x=>[x.date,x.kind]));
      let grid=['一','二','三','四','五','六','日'].map(x=>'<b>'+x+'</b>').join('')+'<span></span>'.repeat(pad);
      for(let d=1;d<=total;d++){
        const day=value+'-'+String(d).padStart(2,'0'),kind=records.get(day),available=!!kind;
        grid+=`<button type="button" data-day="${day}" class="${kind==='page'?'full':kind==='backfill'?'back':''} ${day===todayValue()?'today':''} ${day===selectedDay?'sel':''}" ${available?'':'disabled'} aria-label="${day} ${kind==='page'?'当天手账':kind==='backfill'?'补记':'没有记录'}" ${day===selectedDay?'aria-current="date"':''}>${d}</button>`;
      }
      month.innerHTML=`<header><button data-month-step="-1" aria-label="上一月" ${value<=result.first.slice(0,7)?'disabled':''}>‹</button><span>${value.slice(0,4)} · ${first.toLocaleDateString('zh-CN',{month:'long',timeZone:'Asia/Shanghai'})}</span><button data-month-step="1" aria-label="下一月" ${value>=todayValue().slice(0,7)?'disabled':''}>›</button></header><div class="jd-grid">${grid}</div><div class="jd-legend"><span><i></i>当天手账</span><span><i class="o"></i>补记（会话总结）</span></div>`;
    }catch(e){if(t===monthTicket)month.textContent=e.message;}
  }
  month.addEventListener('click',e=>{const day=e.target.closest('[data-day]');if(day&&!day.disabled){navigate(day.dataset.day);$('#jdPast').focus();}const step=e.target.closest('[data-month-step]');if(step&&!step.disabled){const d=new Date(monthValue+'-01T12:00:00Z');d.setUTCMonth(d.getUTCMonth()+Number(step.dataset.monthStep));loadMonth(d.toISOString().slice(0,7));}});
  function paintBackfill(){
    const sessions=journal.sessions || [],automatic=s=>/定时|自动/.test(s.trigger);
    const groups=[['用户主动 / 明确派工',sessions.filter(s=>!automatic(s))],['定时 / 自动',sessions.filter(automatic)]];
    const safeLink=url=>{try{const u=new URL(url);return u.origin===location.origin&&!u.username&&!u.password;}catch{return false;}};
    back.innerHTML=`<section><div class="morning-section-heading"><h2>那天做了什么</h2></div>${groups.map(([title,rows])=>`<h3>${title}</h3>${rows.map(s=>`<article class="jd-session">${safeLink(s.url)?`<a href="${esc(s.url)}" target="_blank" rel="noopener">${esc(s.title)} ↗</a>`:`<span>${esc(s.title)}</span>`}<small>${esc(s.platform || '平台未标')} · ${esc(s.trigger || '触发未标')}</small>${s.url&&!safeLink(s.url)?`<code>${esc(s.url)}</code>`:''}</article>`).join('') || '<p class="morning-caption">没有这一组的会话记录。</p>'}`).join('')}</section><aside><div class="jd-count"><strong>${sessions.length}</strong><span>段会话</span></div><p>补记：这天还没有桌签存档，内容来自会话总结（${esc((journal.folders || []).join('、'))}，共 ${journal.sourceCount || 0} 份）。</p></aside>`;
  }
  function paintPage(){
    const current=selectedDay===todayValue(),isBack=journal.kind==='backfill'&&!current,isEmpty=journal.kind==='empty'&&!current;
    if(!isBack&&!isEmpty)paint();
    page.dataset.kind=current?'today':journal.kind;page.setAttribute('aria-label',current?'今日桌签':'往日手账');
    $('.morning-heading h1').innerHTML=(current?'今日桌签':'往日手账')+'<span> ✳</span>';
    $('.journal-greeting').textContent=current?'今天，先从这里开始。':`这是 ${Number(selectedDay.slice(5,7))} 月 ${Number(selectedDay.slice(8))} 日的那一页。`;
    const d=new Date(selectedDay+'T12:00:00+08:00');
    $('#morningDate').innerHTML=`<span>${d.toLocaleDateString('zh-CN',{month:'long',weekday:'long',timeZone:'Asia/Shanghai'})}</span><strong>${Number(selectedDay.slice(8))}</strong><small>${selectedDay.slice(0,4)} / ${current?'今天':'那天'}的台历</small>`;
    $('#morningRefresh').hidden=!current;$('.morning-schedule').hidden=!current;
    if(latestJob)paintProgress(latestJob);else $('#morningProgress').hidden=true;
    $('.morning-layout').hidden=isBack||isEmpty;$('.morning-mobile-index').hidden=isBack||isEmpty;$('.morning-footer').hidden=isBack||isEmpty;
    if(isBack||isEmpty){$('#morningWarning').hidden=true;$('#morningReadAt').textContent='只读会话总结 · 没有当天桌签存档';}
    back.hidden=!(isBack||isEmpty);if(isBack)paintBackfill();if(isEmpty)back.innerHTML='<p>这一天没有手账存档或会话补记。可从往日月历选择有记录的日子。</p>';
    archive.hidden=current||isBack||isEmpty;
    archive.innerHTML=`<b>${Number(selectedDay.slice(5,7))} 月 ${Number(selectedDay.slice(8))} 日的手账</b><span>定格于 ${time(journal.frozenAt)} · 是当时的快照；点进去看的是现在的状态</span><button>回到今天 →</button>`;
    archive.querySelector('button').onclick=()=>navigate(todayValue());
    if(current&&data.journalError){$('#morningWarning').hidden=false;$('#morningWarning').textContent=data.journalError;}
    paintNav();
  }
  async function load() {
    const day=hashDay(),t=++loadTicket;
    try {
      const current=day===todayValue();
      const payload=current?await api('./api/desk/morning'):null;
      const record=await api('./api/desk/journal/day?date='+encodeURIComponent(day));
      if(t!==loadTicket)return;selectedDay=day;journal=record;data=current?payload:record.payload;paintPage();
    }
    catch(e) { if(t!==loadTicket)return;$('#morningWarning').hidden=false; $('#morningWarning').textContent=e.message+'。上次纸卡留在原处，数据尚未核对。'; $('#morningReadAt').textContent='读取失败 · '+time(Date.now()); }
  }
  function paintProgress(job) {
    latestJob=job;
    const running = job.state === 'running'; refreshBusy = running;
    $('#morningRefresh').disabled = running; $('#morningRefresh').textContent = running ? '↻ 正在逐步更新…' : '↻ 刷到最新';
    const root = $('#morningProgress'); root.hidden = job.state === 'idle' || selectedDay!==todayValue();
    const labels={pending:'待更新',running:'读取中…',done:'已更新',failed:'未成功'};
    root.innerHTML = `<strong>${running?'刷新进行中，可先继续看纸卡':job.state==='done'?'本轮刷新已完成':'部分来源未更新，旧纸卡已保留'}</strong><div>${job.steps.map(s=>`<span class="morning-step ${s.state}"><b>${esc(s.label)}</b> ${labels[s.state]}${s.error?'<small>'+esc(s.error)+'</small>':''}</span>`).join('')}</div>`;
  }
  async function track() {
    clearTimeout(poll);
    try {
      const job = await api('./api/desk/morning/refresh'); paintProgress(job);
      if (job.state === 'running') poll=setTimeout(track,1500);
      else if(job.state!=='idle' && hashDay()===todayValue()) { await load(); window.DeskBoard.reload(); }
    } catch(e) {
      refreshBusy=false; $('#morningRefresh').disabled=false; $('#morningRefresh').textContent='重新核对进度';
      $('#morningProgress').hidden=false; $('#morningProgress').textContent='连接中断；刷新可能仍在后台运行。点击重新核对进度。';
    }
  }
  $('#morningRefresh').onclick = async () => {
    if(refreshBusy) return;
    const current=++ticket; refreshBusy=true; $('#morningRefresh').disabled=true; $('#morningRefresh').textContent='正在启动刷新…';
    $('#morningProgress').hidden=false; $('#morningProgress').textContent='已收到，正在准备读取三个来源…';
    try { const job=await api('./api/desk/morning/refresh',{}); if(current===ticket){paintProgress(job); track();} }
    catch(e) { refreshBusy=false; $('#morningRefresh').disabled=false; $('#morningRefresh').textContent='↻ 刷到最新'; $('#morningProgress').textContent=e.message+'，请重试。'; }
  };
  $('#morningSchedule').onclick = async () => {
    const button=$('#morningSchedule'),enabled=!(button.getAttribute('aria-checked')==='true'); button.disabled=true; $('#scheduleMessage').textContent='正在保存…';
    try { const result=await api('./api/desk/morning/schedule',{enabled}); data.schedule={...data.schedule,...result}; paintSchedule(); $('#scheduleMessage').textContent=enabled?'已开启，下次早间任务生效。':'已暂停后续早间刷新；本轮已启动的任务继续。'; }
    catch(e){$('#scheduleMessage').textContent=e.message;button.disabled=false;}
  };
  $('#morningMoreSources').onclick=()=>{const on=$('#morningMoreSources').getAttribute('aria-expanded')!=='true';$('.morning-footer').classList.toggle('expanded',on);$('#morningMoreSources').setAttribute('aria-expanded',String(on));$('#morningMoreSources').textContent=on?'收起数据时间 ▴':'展开数据时间 ▾';};
  page.addEventListener('click', e=>{
    const jump=e.target.closest('[data-jump]');
    if(jump){const target=$(jump.dataset.jump,page);target?.scrollIntoView({block:'start',behavior:matchMedia('(prefers-reduced-motion: reduce)').matches?'instant':'smooth'});return;}
    const button=e.target.closest('[data-action]');if(!button)return;
    const selectors={board:'.fusion-backdrop',card:'.sheet-backdrop',project:'.fusion-backdrop',inbox:'#waitingInbox',summary:'#yesterdaySummary',github:'#githubStudy'};
    returnFrom(selectors[button.dataset.action]);
    hide(); const id=button.dataset.id;
    if(button.dataset.action==='board')window.DeskBoard.open();
    if(button.dataset.action==='card')window.DeskBoard.card(id);
    if(button.dataset.action==='project')window.DeskBoard.project(id);
    if(button.dataset.action==='inbox')window.DeskInbox.open(id);
    if(button.dataset.action==='github')window.DeskGithub.open();
    if(button.dataset.action==='summary')document.querySelector('[data-obj="camera"]').click();
  });
  // 快照计时无需网络；重回窗口才重读本机。普通开页不自动调用模型或云刷新。
  setInterval(()=>{if(!page.hidden&&data&&selectedDay===todayValue()){paintFreshness();const old=data.freshness.filter(expired);if(old.length){$('#morningWarning').hidden=false;$('#morningWarning').textContent=old.length+' 路数据待核对：'+old.map(x=>x.label).join('、')+'。请刷到最新后安排。';}}},60000);
  window.addEventListener('focus',()=>{if(!page.hidden)load();});
  document.addEventListener('keydown',e=>{
    if(page.hidden)return;
    if(e.key==='Escape'){e.preventDefault();if(!month.hidden){closeMonth();$('#jdPast').focus();}else{hide();(mobile.matches?home:calendar).focus();}return;}
    if(e.altKey||e.ctrlKey||e.metaKey||e.shiftKey||e.target.closest('input,textarea,select,[contenteditable="true"]')||!month.hidden)return;
    if(e.key==='ArrowLeft'||e.key==='ArrowRight'){e.preventDefault();navigate(e.key==='ArrowLeft'?journal?.prev:journal?.next);}
  });
  show(); load(); track();
})();
