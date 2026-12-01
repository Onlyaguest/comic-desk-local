/* 学习书架：收藏、检查上游；保留本地文件。 */
(() => {
  'use strict';
  const panel=document.createElement('div'); panel.id='githubStudy'; panel.className='fusion-backdrop summary-backdrop'; panel.hidden=true;
  panel.innerHTML=`<section class="summary-sheet github-sheet" role="dialog" aria-modal="true" aria-labelledby="githubTitle">
    <header><div><small>书桌 / GitHub Study</small><h2 id="githubTitle">把好项目放上学习书架。</h2></div><button id="githubClose" aria-label="关闭学习书架">合上 ×</button></header>
    <p class="summary-scope">贴一个 GitHub 仓库链接，收藏到本机学习目录，并补 README 学习入口和总索引。</p>
    <form id="githubCollectForm"><label class="skill-label" for="githubUrl">GitHub 仓库链接</label><div class="skill-row"><input id="githubUrl" class="skill-input" type="url" required placeholder="https://github.com/作者/仓库" maxlength="250" autocomplete="off"><button id="githubCollect" type="submit">收藏工具未接入</button></div></form>
    <hr><label class="skill-label" for="githubRepo">看看收藏的项目有什么变化</label><div class="skill-row"><select id="githubRepo" class="skill-input" aria-label="选择学习项目"><option value="">全部收藏</option></select><button id="githubCheck">检查更新</button></div>
    <p id="githubStatus" role="status" aria-live="polite">正在读取书架…</p><div id="githubResults"></div><p id="githubNotice" role="status"></p>
    <p class="summary-boundary">检查只读取上游提交和改动范围，保留本地文件。不会运行项目代码；周一自动化和 Cohub 卡池沿用原流程，不在此触发。</p>
  </section>`;
  document.body.append(panel);
  const spine=document.querySelector('[data-obj="studybook"]');
  function labelSpine(){
    const label=document.querySelector('#label'),stage=document.querySelector('#stage');
    const r=spine.getBoundingClientRect(),sr=stage.getBoundingClientRect(),scale=sr.width/1600;
    label.textContent='学习书架 · GitHub Study';label.classList.add('show');
    label.style.left=Math.max(label.offsetWidth/2+12,(r.left+r.width/2-sr.left)/scale)+'px';
    label.style.top=(r.top-sr.top)/scale+'px';
  }
  spine.addEventListener('mouseenter',labelSpine);spine.addEventListener('focus',labelSpine);
  spine.addEventListener('mouseleave',()=>document.querySelector('#label').classList.remove('show'));
  spine.addEventListener('blur',()=>document.querySelector('#label').classList.remove('show'));
  let pulling=false;
  function pull(e){
    e.preventDefault();e.stopImmediatePropagation();
    if(document.body.classList.contains('arranging')||pulling)return;
    pulling=true;spine.focus();spine.classList.add('pulling');
    setTimeout(()=>{spine.classList.remove('pulling');pulling=false;open();document.querySelector('#label').classList.remove('show');},matchMedia('(prefers-reduced-motion:reduce)').matches?0:160);
  }
  spine.addEventListener('click',pull,true);
  spine.addEventListener('keydown',e=>{if(e.key==='Enter'||e.key===' ')pull(e);},true);
  const $=s=>panel.querySelector(s);let state,busy=false,timer,focus,ticket=0;
  const el=(tag,text)=>{const n=document.createElement(tag);n.textContent=text;return n;};
  function paint(job){
    state=job;const running=job.state==='running';
    $('.summary-scope').textContent='查看显式登记的学习项目；本预览不克隆仓库，也不联网检查更新。';
    $('.summary-boundary').textContent=job.notice || '只读本机登记结果。';
    for(const id of ['#githubCollect','#githubCheck','#githubUrl','#githubRepo'])$(id).disabled=job.canRun !== true || running || busy;
    $('.summary-sheet').setAttribute('aria-busy',String(running || busy));
    if(job.repos){const chosen=$('#githubRepo').value;$('#githubRepo').replaceChildren(new Option('全部收藏（'+job.repos.length+' 个）',''),...job.repos.map(r=>new Option(r.name,r.name)));$('#githubRepo').value=chosen;}
    $('#githubStatus').textContent=running?(job.progress?.stage || '正在启动')+(job.progress?.total?' · '+job.progress.completed+'/'+job.progress.total:'')+'。可以合上，稍后再看。':job.state==='failed'?job.error:job.state==='done'?job.summary+' · '+new Date(job.checkedAt).toLocaleString('zh-CN'):'选一个项目检查，或收藏新的仓库。';
    $('#githubResults').replaceChildren();
    for(const row of job.rows || []){
      const card=el('article','');card.className='github-result';card.append(el('h3',row.name),el('p',row.error || row.summary));
      if(row.old)card.append(el('small',row.old+' → '+row.new+' · '+row.upstream+(row.dirty?' · 有本地学习改动，已保留':'')));
      if(row.commits?.length){const ul=el('ul','');for(const c of row.commits)ul.append(el('li',c));card.append(ul);}
      if(row.areas?.length){const d=el('details','');d.append(el('summary','改动范围'),el('pre',row.areas.join('\n')));card.append(d);}
      if(row.path)card.append(el('code',row.path));
      if(row.note)card.append(el('p',row.note));$('#githubResults').append(card);
    }
  }
  async function api(path,body){const r=await fetch('./api/desk/skills/github/'+path,{cache:'no-store',signal:AbortSignal.timeout(20000),...(body===undefined?{}:{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)})});const v=await r.json();if(!r.ok)throw Error(v.error || '本机服务暂不可用');return v;}
  function later(){clearTimeout(timer);if(!panel.hidden&&state?.state==='running')timer=setTimeout(check,2000);}
  async function check(){const t=++ticket;try{const v=await api('status');if(panel.hidden||t!==ticket)return;paint(v);later();}catch(e){$('#githubNotice').textContent=e.message;}}
  async function run(body){if(busy)return;busy=true;paint(state || {state:'idle'});$('#githubNotice').textContent='正在提交…';try{const v=await api('run',body);if(!panel.hidden){paint(v);$('#githubNotice').textContent='';later();}}catch(e){$('#githubNotice').textContent=e.message;}finally{busy=false;if(!panel.hidden)paint(state || {state:'idle'});}}
  function inert(on){for(const id of ['#viewport','#hud','#ticker']){const e=document.querySelector(id);if(e)e.inert=on;}}
  function open(){if(!panel.hidden)return;focus=document.activeElement;panel.hidden=false;inert(true);$('#githubClose').focus();check();}
  function close(){ticket++;clearTimeout(timer);panel.hidden=true;inert(false);focus?.focus();}
  $('#githubClose').onclick=close;$('#githubCheck').onclick=()=>run({action:'check',repo:$('#githubRepo').value});
  $('#githubCollectForm').onsubmit=e=>{e.preventDefault();run({action:'collect',url:$('#githubUrl').value.trim()});};
  panel.addEventListener('click',e=>{if(e.target===panel)close();});
  document.addEventListener('keydown',e=>{if(panel.hidden)return;if(e.key==='Escape'){e.preventDefault();e.stopImmediatePropagation();close();}if(e.key==='Tab'){const c=[...panel.querySelectorAll('button:not(:disabled),input:not(:disabled),select:not(:disabled),summary')];const a=c[0],z=c.at(-1);if(e.shiftKey&&document.activeElement===a){e.preventDefault();z.focus();}else if(!e.shiftKey&&document.activeElement===z){e.preventDefault();a.focus();}}},true);
  window.DeskGithub={open};
})();
