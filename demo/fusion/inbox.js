/* 预览版收件格只读已登记卡片。 */
(() => {
  'use strict';
  const root=document.createElement('div');root.id='waitingInbox';root.className='fusion-backdrop summary-backdrop';root.hidden=true;
  root.innerHTML='<section class="summary-sheet" role="dialog" aria-modal="true" aria-labelledby="inboxTitle"><header><h2 id="inboxTitle">等我 · 已登记纸卡</h2><button id="inboxClose">放回 ×</button></header><p>只读展示，不盖章、不回流，也不代你发布。</p><div id="inboxCards"></div><p id="inboxNotice" role="status"></p></section>';
  document.body.append(root);let focus;
  const close=()=>{root.hidden=true;document.querySelector('#viewport').inert=false;focus?.focus();};
  root.querySelector('#inboxClose').onclick=close;
  root.addEventListener('click',e=>{if(e.target===root)close();});
  root.addEventListener('keydown',e=>{if(e.key==='Escape'){e.stopImmediatePropagation();close();}if(e.key==='Tab'){e.preventDefault();root.querySelector('#inboxClose').focus();}});
  async function open(id){
    focus=document.activeElement;root.hidden=false;document.querySelector('#viewport').inert=true;root.querySelector('#inboxClose').focus();
    try{const r=await fetch('./api/desk/inbox',{cache:'no-store',signal:AbortSignal.timeout(20000)});if(!r.ok)throw Error('收件格暂不可读');const data=await r.json();const target=root.querySelector('#inboxCards');target.replaceChildren();for(const c of data.cards){const a=document.createElement('article'),h=document.createElement('h3'),p=document.createElement('p');h.textContent=c.title;p.textContent=c.text;a.className='github-result';a.append(h,p);if(c.id===id)a.style.outline='2px solid currentColor';target.append(a);}root.querySelector('#inboxNotice').textContent=data.demo?'离线虚构样例':data.sourceStale?'原清单时间缺失或已旧，请先核对来源。':'已读取登记卡片';}
    catch(e){root.querySelector('#inboxNotice').textContent=e.message;}
  }
  window.DeskInbox={open};
})();
