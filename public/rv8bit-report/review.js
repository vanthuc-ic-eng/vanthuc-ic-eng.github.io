'use strict';
(() => {
const $=s=>document.querySelector(s), $$=s=>Array.from(document.querySelectorAll(s));
const shell=$('#shell'), sidebar=$('#sidebar'), toc=$('#toc'), toggle=$('#toggle-sidebar');
const get=(k,d)=>{try{return localStorage.getItem(k)||d}catch{return d}};
const put=(k,v)=>{try{localStorage.setItem(k,v)}catch{}};
const mobile=()=>window.matchMedia('(max-width:780px)').matches;
function collapsed(v,save=true){shell.classList.toggle('collapsed',v);toggle.setAttribute('aria-expanded',String(!v));if(save&&!mobile())put('rv8-study-sidebar',v?'closed':'open');}
collapsed(mobile()||get('rv8-study-sidebar','open')==='closed',false);
toggle.addEventListener('click',()=>collapsed(!shell.classList.contains('collapsed')));$('#close-sidebar').addEventListener('click',()=>collapsed(true));
const size=$('#figure-size');size.value=get('rv8-study-figure-size','standard');if(!['compact','standard','large'].includes(size.value))size.value='standard';document.body.dataset.figureSize=size.value;size.addEventListener('change',()=>{document.body.dataset.figureSize=size.value;put('rv8-study-figure-size',size.value)});$('#print').addEventListener('click',()=>window.print());
const groups=[],links=new Map(),targets=[];
function node(tag,cl,txt){const n=document.createElement(tag);if(cl)n.className=cl;if(txt)n.textContent=txt;return n;}
function link(id,name,cl){const a=node('a',cl,name);a.href='#'+id;links.set(id,a);a.addEventListener('click',()=>{if(mobile())collapsed(true,false)});return a;}
function openGroup(g,v){g.open=v;if(g.sub){g.sub.hidden=!v;g.btn.setAttribute('aria-expanded',String(v));g.btn.textContent=v?'▾':'▸';}}
function createGroup(section,name){const root=node('div','toc-group'),row=node('div','toc-row');const children=[...section.querySelectorAll('h3[id]')];const btn=node('button','',children.length?'▸':'');btn.type='button';btn.setAttribute('aria-label','Toggle '+name);if(!children.length){btn.disabled=true;btn.style.visibility='hidden'}row.append(btn,link(section.id,name,''));root.append(row);const g={root,btn,section,name,children,open:false,sub:null};targets.push(section);if(children.length){g.sub=node('div','toc-children');g.sub.id='toc-'+section.id;btn.setAttribute('aria-controls',g.sub.id);children.forEach(h=>{g.sub.append(link(h.id,h.textContent,'toc-child'));targets.push(h);});root.append(g.sub);btn.addEventListener('click',()=>openGroup(g,!g.open));openGroup(g,false);}toc.append(root);groups.push(g);return g;}
createGroup($('#overview'),'Overview');$$('main .chapter').forEach(s=>createGroup(s,s.querySelector('h2').textContent));
$('#expand-all').addEventListener('click',()=>groups.forEach(g=>openGroup(g,true)));$('#collapse-all').addEventListener('click',()=>groups.forEach(g=>openGroup(g,false)));
const search=$('#toc-search'),empty=node('p','toc-empty','No matching section.');empty.hidden=true;toc.append(empty);let savedOpen=null;
search.addEventListener('input',()=>{const q=search.value.trim().toLowerCase();if(q&&!savedOpen)savedOpen=groups.map(g=>g.open);let count=0;groups.forEach((g,i)=>{const parent=g.name.toLowerCase().includes(q);const matches=g.children.filter(h=>h.textContent.toLowerCase().includes(q));g.root.hidden=!!q&&!parent&&!matches.length;if(!g.root.hidden)count++;g.children.forEach(h=>links.get(h.id).hidden=!!q&&!parent&&!matches.includes(h));if(q)openGroup(g,true);else if(savedOpen)openGroup(g,savedOpen[i]);});if(!q)savedOpen=null;empty.hidden=count>0;});
let lastActive='',queued=false;function update(){queued=false;const top=parseFloat(getComputedStyle(document.documentElement).getPropertyValue('--top'))||70;let active=targets[0];for(const t of targets){if(t.getBoundingClientRect().top<=top+90)active=t;else break}if(active.id===lastActive)return;links.get(lastActive)?.classList.remove('active');links.get(lastActive)?.removeAttribute('aria-current');const a=links.get(active.id);a?.classList.add('active');a?.setAttribute('aria-current','location');const g=groups.find(g=>g.section===active||g.children.includes(active));if(g&&g.children.includes(active)&&!search.value)openGroup(g,true);lastActive=active.id;}
window.addEventListener('scroll',()=>{if(!queued){queued=true;requestAnimationFrame(update)}},{passive:true});window.addEventListener('resize',()=>{if(mobile())collapsed(true,false);update()});window.addEventListener('hashchange',()=>{const t=document.getElementById(decodeURIComponent(location.hash.slice(1)));const g=groups.find(g=>g.section===t||g.children.includes(t));if(g)openGroup(g,true);requestAnimationFrame(update)});update();if(location.hash){const t=document.getElementById(decodeURIComponent(location.hash.slice(1)));const g=groups.find(g=>g.section===t||g.children.includes(t));if(g)openGroup(g,true);}
// Native dialog with actual image dimensions, independent zoom and pan.
const dialog=$('#viewer'),stage=$('#viewer-stage'),im=$('#viewer-image'),title=$('#viewer-title'),value=$('#zoom-value');const buttons=$$('.image-open');let current=0,zoom=1,fit=1,dx=0,dy=0,drag=null,openedBy=null,loadSerial=0;
function limitPan(){const x=Math.max(0,(im.naturalWidth*zoom-stage.clientWidth)/2),y=Math.max(0,(im.naturalHeight*zoom-stage.clientHeight)/2);dx=Math.max(-x,Math.min(x,dx));dy=Math.max(-y,Math.min(y,dy));}
function render(){if(!im.naturalWidth)return;limitPan();im.style.width=(im.naturalWidth*zoom)+'px';im.style.height=(im.naturalHeight*zoom)+'px';im.style.transform=`translate(calc(-50% + ${dx}px),calc(-50% + ${dy}px))`;value.textContent=Math.round(zoom*100)+'%';$('#zoom-out').disabled=zoom<=Math.min(fit*.5,.05);$('#zoom-in').disabled=zoom>=8;}
function calculateFit(){if(!im.naturalWidth)return;fit=Math.min((stage.clientWidth-24)/im.naturalWidth,(stage.clientHeight-24)/im.naturalHeight,1);fit=Math.max(.005,fit);}
function reset(){calculateFit();zoom=fit;dx=dy=0;render();}
function setZoom(next,px=stage.clientWidth/2,py=stage.clientHeight/2){if(!im.naturalWidth)return;const old=zoom;zoom=Math.min(8,Math.max(Math.min(fit*.5,.05),next));const x=px-stage.clientWidth/2,y=py-stage.clientHeight/2;dx=x-(x-dx)*zoom/old;dy=y-(y-dy)*zoom/old;render();}
function load(i){current=(i+buttons.length)%buttons.length;const b=buttons[current];title.textContent=b.dataset.title+'  ·  '+(current+1)+' / '+buttons.length;im.alt=b.dataset.title;const serial=++loadSerial;im.onload=()=>{if(serial===loadSerial)reset()};im.onerror=()=>{title.textContent='Image unavailable: '+b.dataset.title};im.src=b.dataset.image;if(im.complete&&im.naturalWidth)reset();}
buttons.forEach((b,i)=>b.addEventListener('click',()=>{openedBy=b;if(!dialog.open){dialog.showModal();document.body.classList.add('modal-open');}load(i)}));
$('#zoom-in').addEventListener('click',()=>setZoom(zoom*1.3));$('#zoom-out').addEventListener('click',()=>setZoom(zoom/1.3));$('#fit-img').addEventListener('click',reset);$('#actual-img').addEventListener('click',()=>{dx=dy=0;zoom=1;render()});$('#prev-img').addEventListener('click',()=>load(current-1));$('#next-img').addEventListener('click',()=>load(current+1));$('#close-viewer').addEventListener('click',()=>dialog.close());dialog.addEventListener('close',()=>{document.body.classList.remove('modal-open');openedBy?.focus({preventScroll:true})});
stage.addEventListener('wheel',e=>{e.preventDefault();const r=stage.getBoundingClientRect();setZoom(zoom*Math.exp(-e.deltaY*.0016),e.clientX-r.left,e.clientY-r.top)},{passive:false});stage.addEventListener('pointerdown',e=>{if(e.button!==0)return;drag={x:e.clientX,y:e.clientY,dx,dy,id:e.pointerId};stage.setPointerCapture(e.pointerId);stage.classList.add('dragging')});stage.addEventListener('pointermove',e=>{if(!drag||e.pointerId!==drag.id)return;dx=drag.dx+e.clientX-drag.x;dy=drag.dy+e.clientY-drag.y;render()});for(const evt of ['pointerup','pointercancel','lostpointercapture'])stage.addEventListener(evt,()=>{drag=null;stage.classList.remove('dragging')});stage.addEventListener('dblclick',()=>setZoom(zoom*1.5));dialog.addEventListener('keydown',e=>{if(e.key==='ArrowRight'){e.preventDefault();load(current+1)}else if(e.key==='ArrowLeft'){e.preventDefault();load(current-1)}else if(e.key==='+'||e.key==='=')setZoom(zoom*1.3);else if(e.key==='-')setZoom(zoom/1.3);else if(e.key==='0')reset()});window.addEventListener('resize',()=>{if(dialog.open)reset()});
})();

// One shared text viewer for linked original reports and logs.
(() => {
 const box=document.getElementById('rv8-source-dialog');
 const title=document.getElementById('rv8-source-title');
 const content=document.getElementById('rv8-source-content');
 const close=document.getElementById('rv8-source-close');
 let opener=null, serial=0;
 document.addEventListener('click',async event => {
  const link=event.target.closest('a.rv8-source');
  if(!link)return;
  event.preventDefault();
  opener=link; const request=++serial;
  title.textContent=decodeURIComponent(link.href.split('/').pop());
  content.textContent='Loading…'; box.showModal();
  try { const response=await fetch(link.href); if(!response.ok)throw new Error('HTTP '+response.status);
   const data=await response.text(); if(request===serial)content.textContent=data;
  } catch (_) { if(request===serial)content.textContent='Source file unavailable.'; }
 });
 close.addEventListener('click',()=>box.close());
 box.addEventListener('close',()=>{serial++;opener?.focus({preventScroll:true})});
})();
