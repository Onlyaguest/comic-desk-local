/* 增量照相机：调用原 summary skill，填写 Roam 才写入。 */
(() => {
  'use strict';
  const camera = document.querySelector('[data-obj="camera"]');
  if (!camera) return;
  const panel = document.createElement('div');
  panel.id = 'yesterdaySummary'; panel.className = 'fusion-backdrop summary-backdrop'; panel.hidden = true;
  panel.innerHTML = `<section class="summary-sheet" role="dialog" aria-modal="true" aria-labelledby="summaryTitle">
    <header><div><small>书桌照相机 / 会话总结</small><h2 id="summaryTitle">从上次，接着记到现在。</h2></div><button id="summaryClose" aria-label="关闭会话总结">合上 ×</button></header>
    <p class="summary-scope">Cohub · Codex · WorkBuddy · Mirasim 三台。用户主动与定时自动分开；只总结新窗口。</p>
    <p id="summaryCursor">正在核对上次截止点…</p>
    <label class="skill-label" for="summaryParent">Roam 块（选填）</label><input id="summaryParent" class="skill-input" placeholder="((九位uid)) 或 Roam 块地址" maxlength="300" autocomplete="off">
    <label class="summary-scope"><input type="checkbox" id="summaryRemote"> 只读补齐三台与 Cohub 最新会话（不勾选使用本机快照）</label>\n    <p class="summary-scope">分发预览不附带执行工具；可读取自己显式登记的 MD，不会写入外部笔记。</p>
    <p id="summaryStatus" role="status" aria-live="polite">正在读取进度…</p><ul id="summaryGaps" class="skill-gaps"></ul>
    <p class="summary-path" hidden>MD 保存位置：<code id="summaryPath"></code></p>
    <div class="summary-actions"><button id="summaryRun">总结到现在</button><a id="summaryOpen" target="_blank" rel="noopener" hidden>打开 MD ↗</a><a id="summaryDownload" hidden>下载 MD</a></div>
    <p id="summaryNotice" role="status"></p>
    <p class="summary-boundary">打开面板不调用模型。运行后可以合上，重开继续看进度；有来源缺口时保留原截止点，不把未收全的时间跳过去。</p>
  </section>`;
  document.body.append(panel);
  camera.setAttribute('aria-label','打开增量会话总结'); camera.title='从上次接着总结到现在';
  const $ = s => panel.querySelector(s);
  let previousFocus, timer, busy=false, state, ticket=0;
  const time = value => value ? new Date(value).toLocaleString('zh-CN',{hour12:false}) : '未知';
  function paint(job) {
    state=job; const running=job.state==='running';
    $('#summaryCursor').textContent='上次已总结到：'+time(job.cursor?.end || job.start)+'（北京时间）';
    $('#summaryStatus').dataset.state=job.state;
    const windowText=job.start ? time(job.start)+' → '+time(job.end)+'。' : '';
    $('#summaryStatus').textContent = running ? (job.progress?.stage || '正在启动')+(job.progress?.sessions?' · '+(job.progress.completed || 0)+'/'+job.progress.sessions:'')+'。可以合上，稍后回来查看。'
      : job.state==='done' ? '已登记 MD 可查看和下载；本次没有生成新总结，也未推进截止点。'
      : job.state==='failed' ? job.error : '尚未登记总结；请按说明导入自己的 MD。';
    $('#summaryGaps').replaceChildren();
    for(const g of job.sourceGaps || []) {const li=document.createElement('li');li.textContent=(g.label || g.name)+'：'+(g.status?.includes('--no-refresh')?'本轮沿用已有快照，未刷新最新会话':g.status)+(g.latest?'，快照到 '+g.latest:'');$('#summaryGaps').append(li);}
    $('.summary-sheet').setAttribute('aria-busy',String(running || busy));
    $('#summaryParent').disabled=true; $('#summaryRemote').disabled=true;
    $('.summary-path').hidden=!job.path; $('#summaryPath').textContent=job.path || '';
    $('#summaryRun').disabled=job.canRun !== true || running || busy;
    $('.summary-scope').textContent='查看显式登记的本机总结。普通浏览不扫描会话、不调用模型。';
    $('.summary-boundary').textContent=job.notice || '只读本机登记总结。';
    $('#summaryParent').parentElement.querySelector('.skill-label').hidden=true;
    $('#summaryParent').hidden=true; $('#summaryRemote').closest('label').hidden=true;
    $('#summaryRun').textContent=job.canRun!==true?'总结工具未接入':running?'正在总结…':job.state==='failed'?'重试本次窗口':job.state==='done' && !job.cursorAdvanced?'重试缺口窗口':'总结到现在';
    for(const id of ['#summaryOpen','#summaryDownload']) {
      const link=$(id);link.hidden=!job.fileUrl;
      if(job.fileUrl)link.href=job.fileUrl+(id==='#summaryDownload'?'&download=1':'');
    }
  }
  async function api(path,body) {
    const r=await fetch('./api/desk/skills/summary/'+path,{cache:'no-store',signal:AbortSignal.timeout(20000),...(body===undefined?{}:{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)})});
    const v=await r.json();if(!r.ok)throw Error(v.error || '本机服务暂不可用');return v;
  }
  function later(){clearTimeout(timer);if(!panel.hidden && state?.state==='running')timer=setTimeout(check,2500);}
  async function check(){const t=++ticket;try{const v=await api('status');if(panel.hidden || t!==ticket)return;paint(v);$('#summaryNotice').textContent='';later();}catch(e){if(!panel.hidden)$('#summaryNotice').textContent=e.message;}}
  async function run(){
    if(busy)return;busy=true;paint(state || {state:'idle'});
    $('#summaryNotice').textContent='正在提交总结任务…';
    try{const v=await api('run',{parent:$('#summaryParent').value.trim(),readRemote:$('#summaryRemote').checked,retry:state?.state==='failed' || (state?.state==='done' && !state?.cursorAdvanced)});if(!panel.hidden){paint(v);$('#summaryNotice').textContent='';later();}}
    catch(e){$('#summaryNotice').textContent=e.message;}finally{busy=false;if(!panel.hidden)paint(state || {state:'idle'});}
  }
  function inert(on){for(const id of ['#viewport','#hud','#ticker']){const e=document.querySelector(id);if(e)e.inert=on;}}
  function open(){if(!panel.hidden)return;previousFocus=document.activeElement;panel.hidden=false;inert(true);$('#summaryClose').focus();check();}
  function close(){ticket++;clearTimeout(timer);panel.hidden=true;inert(false);previousFocus?.focus();}
  camera.addEventListener('click',e=>{e.preventDefault();e.stopImmediatePropagation();open();},true);
  camera.addEventListener('keydown',e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();e.stopImmediatePropagation();open();}},true);
  $('#summaryClose').onclick=close;$('#summaryRun').onclick=run;
  panel.addEventListener('click',e=>{if(e.target===panel)close();});
  document.addEventListener('keydown',e=>{if(panel.hidden)return;if(e.key==='Escape'){e.preventDefault();e.stopImmediatePropagation();close();}if(e.key==='Tab'){const items=[...panel.querySelectorAll('button:not(:disabled),input:not(:disabled),a[href]')].filter(e=>!e.hidden);const first=items[0],last=items.at(-1);if(e.shiftKey&&document.activeElement===first){e.preventDefault();last.focus();}else if(!e.shiftKey&&document.activeElement===last){e.preventDefault();first.focus();}}},true);
})();