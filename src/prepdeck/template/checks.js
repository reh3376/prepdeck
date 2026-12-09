/* Prep book checks (the cases a DOM can check).
   runChecks(win, opts) drives the page through `win` with real KeyboardEvent/MouseEvent dispatches and DOM reads,
   and returns [{ok, name, detail}]. It runs unchanged in jsdom (smoke.mjs) and in a real browser (page.evaluate).
   opts.served: the page is served by serve.py, so notes must reach api/notes.
   opts.reload (optional, harness-provided): async ({drop:[storage keys]}) => a freshly loaded window of the same page.
   Without it, a reload is a same-origin iframe of the page; from file:// there is none and reload checks say so.
   It cleans up after itself: every note it made is deleted through the page's two-click delete, ticks are cleared,
   the theme and storage keys it touched are put back. */
async function runChecks(win, opts){
  opts=opts||{};
  const doc=win.document,$=id=>doc.getElementById(id),out=[],sleep=ms=>new Promise(r=>win.setTimeout(r,ms));
  const ok=(c,name,detail)=>{out.push({ok:!!c,name:name,detail:c?'':String(detail===undefined?'':detail).slice(0,400)});return !!c};
  const note=(name,detail)=>out.push({ok:true,name:name,detail:detail||''});
  const errs=[];const onErr=e=>errs.push(String(e&&(e.message||e.reason)||e));
  win.addEventListener('error',onErr);win.addEventListener('unhandledrejection',onErr);
  let C={};try{C=JSON.parse($('book-config').textContent)||{}}catch(e){ok(false,'config block parses',e)}
  const arr=v=>Array.isArray(v)?v:[];
  const BRAND=(typeof C.brand==='string'&&C.brand.trim())||'Prep book';
  const KEY=/^[a-z0-9-]{3,40}$/.test(C.storageKey||'')?C.storageKey:'prep-book';
  const SHARE=C.share===true,FUN=!SHARE&&C.fun!=='none';
  const ASKT=(typeof C.askTitle==='string'&&C.askTitle.trim())||'Questions to ask them';
  const EXPT=(typeof C.exportTitle==='string'&&C.exportTitle.trim())||BRAND+' notes';
  const pairs=(v,d)=>{const a=arr(v).filter(x=>Array.isArray(x)&&x.length>=2);return a.length?a.map(x=>[String(x[0]),String(x[1])]):d};
  const TYPES=pairs(C.noteTypes,[['question','Question'],['answer','Answer heard'],['action','Action'],['decision','Decision'],['risk','Risk']]);
  const SPEAK=pairs(C.speakers,[['me','Me'],['other','Other']]);
  const COLS=arr(C.columns),COLNAME={};COLS.forEach(c=>{COLNAME[c.id]=c.title});COLNAME.ref=C.refTitle||'Reference';
  const MAPS=arr(C.maps).filter(m=>m&&$('m-'+m.id));
  const D=SHARE?[]:arr(C.drill),A=SHARE?[]:arr(C.ask);
  const isStory=s=>s.classList.contains('story')||s.dataset.col==='story';
  const secs=[...doc.querySelectorAll('article.sec')].filter(s=>!isStory(s));
  const STORIES=SHARE?[]:[...doc.querySelectorAll('article.sec')].filter(isStory);
  const dets=[...doc.querySelectorAll('article.det')].filter(d=>MAPS.some(m=>m.id===d.dataset.tab));
  const ORDER=[...COLS.map(c=>c.id),'ref'].flatMap(c=>secs.filter(s=>s.dataset.col===c));
  const isPv=s=>s.classList.contains('pv'),title=s=>s.dataset.title,detTitle=d=>d.querySelector('h2').textContent;
  /* glossary as the page reads it (GLO-01): trimmed, deduplicated, needs full or definition */
  const GL=(()=>{const seen=new Set(),o=[];for(const g of arr(C.glossary)){if(!g||typeof g.term!=='string')continue;const t=g.term.trim(),f=typeof g.full==='string'?g.full.trim():'',d=typeof g.definition==='string'?g.definition.trim():'';if(!t||(!f&&!d)||seen.has(t))continue;seen.add(t);o.push({term:t,full:f,def:d})}return o})();
  const fire=(t,type,o)=>t.dispatchEvent(new win.MouseEvent(type,Object.assign({bubbles:true,cancelable:true,view:win},o||{})));
  const key=(k,t,o)=>(t||doc.body).dispatchEvent(new win.KeyboardEvent('keydown',Object.assign({key:k,bubbles:true,cancelable:true},o||{})));
  const go=async h=>{win.location.hash=h;await sleep(80)};
  const shown=el=>{for(let e=el;e&&e.nodeType===1;e=e.parentElement){if(e.hidden)return false;const cs=win.getComputedStyle(e);if(cs.display==='none'||cs.visibility==='hidden')return false}return !!el};
  const hasLayout=()=>doc.body.getBoundingClientRect().width>0;
  const waitFor=async(fn,ms)=>{const end=Date.now()+(ms||3000);for(;;){let v;try{v=await fn()}catch(e){v=null}if(v)return v;if(Date.now()>end)return v;await sleep(50)}};
  const scrimOpen=()=>$('scrim').classList.contains('open');
  const drawerShown=()=>!!$('drawer')&&!$('drawer').hidden;
  const toastIs=t=>$('toast').textContent===t;
  const sq=s=>String(s).replace(/\s+/g,'');
  const normQuote=t=>{const l=String(t).split(/\r?\n/).map(x=>x.replace(/\s+/g,' ').trim()).filter(Boolean).join('\n');return l.length>500?l.slice(0,500)+'…':l};
  const pad2=n=>String(n).padStart(2,'0'),ymd=d=>`${d.getFullYear()}-${pad2(d.getMonth()+1)}-${pad2(d.getDate())}`;
  const local=w=>{try{return JSON.parse((w||win).localStorage.getItem(KEY+'-notes')||'[]')}catch(e){return []}};
  const files=async()=>{const r=await win.fetch('api/notes',{cache:'no-store'});return (await r.json()).notes||[]};
  const fileOf=async id=>(await files()).find(f=>f.name.endsWith('_'+id+'.md'));
  const persisted=async(id,pred,ms)=>waitFor(async()=>{if(opts.served){const f=await fileOf(id);return f&&(!pred||pred(f.text))?f:null}const o=local().find(x=>x.id===id);return o&&(!pred||pred(o))?o:null},ms||4000);
  const curId=d=>{const li=(d||doc).querySelector('#nlist li.cur');return li?li.dataset.id:''};
  const liOf=(id,d)=>(d||doc).querySelector(`#nlist li[data-id="${id}"]`);
  const typeInto=(el,v,w)=>{el.value=v;el.dispatchEvent(new (w||win).Event('input',{bubbles:true}))};
  async function selectIn(rootEl,skip){ /* select up to ~70 characters of the first long text node; returns the selected text */
    const tw=doc.createTreeWalker(rootEl,4);let n;let k=0;
    while((n=tw.nextNode())){if(n.data.trim().length<25||n.parentElement.closest('.guard'))continue;if(k++<(skip||0))continue;break}
    if(!n)return '';const s=n.data.search(/\S/);let e=Math.min(n.data.length,s+70);const sp=n.data.lastIndexOf(' ',e);if(sp>s+20)e=sp;
    const r=doc.createRange();r.setStart(n,s);r.setEnd(n,e);const sel=win.getSelection();sel.removeAllRanges();sel.addRange(r);return r.toString();
  }
  const clearSel=()=>{try{win.getSelection().removeAllRanges()}catch(e){}};
  async function withClipboard(fn){
    const nav=win.navigator,had=Object.getOwnPropertyDescriptor(nav,'clipboard');let text=null;
    try{Object.defineProperty(nav,'clipboard',{value:{writeText:t=>{text=t;return Promise.resolve()}},configurable:true})}catch(e){return {skipped:true}}
    try{await fn()}finally{if(had)Object.defineProperty(nav,'clipboard',had);else delete nav.clipboard}
    return {text};
  }
  const frames=[];
  async function reloadPage(o){
    o=o||{};const drop=o.clearNotes?[KEY+'-notes']:[],hash=o.hash||'home';
    if(typeof opts.reload==='function')return await opts.reload({drop,hash});
    if(win.location.protocol==='file:')return null;
    if(o.clearNotes)win.localStorage.removeItem(KEY+'-notes');
    const f=doc.createElement('iframe');f.style.cssText='position:fixed;left:-10000px;top:0;width:1200px;height:800px;border:0';f.setAttribute('aria-hidden','true');
    const loaded=new Promise(r=>{f.addEventListener('load',r,{once:true});win.setTimeout(r,10000)});
    f.src=win.location.href.split('#')[0]+'#'+hash;doc.body.appendChild(f);await loaded;
    let w2=null;try{w2=f.contentWindow;if(!w2.document.getElementById('book-config'))w2=null}catch(e){w2=null}
    if(!w2){f.remove();return null}
    frames.push(f);await sleep(opts.served?900:400);return w2;
  }
  const closeReload=w2=>{const f=frames.find(x=>x.contentWindow===w2);if(f)f.remove();else{try{w2.close()}catch(e){}}};
  async function T(name,fn){try{await fn()}catch(e){ok(false,name+' threw',e&&e.stack||e)}}
  /* ---------- start from a known state ---------- */
  const init={theme:win.localStorage.getItem(KEY+'-theme'),ask:win.localStorage.getItem(KEY+'-ask'),notes:win.localStorage.getItem(KEY+'-notes'),rootTheme:doc.documentElement.dataset.theme};
  if(drawerShown())key('Escape');if(doc.body.classList.contains('presenting'))key('p');await sleep(50);await go('home');clearSel();

  /* T-01 home */
  await T('T-01',async()=>{
    ok(shown($('v-home')),'T-01 home view shows');
    ok($('htitle').textContent===((typeof C.title==='string'&&C.title.trim())||BRAND+' · prep book'),'T-01 HOME-01 home title',$('htitle').textContent);
    ok(doc.title===BRAND+' prep book','T-01 RT-05 home document title is "<brand> prep book"',doc.title);
    ok($('hlede').textContent===(C.event||''),'T-01 HOME-01 event line from config');
    const cols=[...doc.querySelectorAll('#cols > .col')],expCols=SHARE?COLS.filter(c=>secs.some(s=>s.dataset.col===c.id)):COLS;
    ok(cols.length===expCols.length&&cols.every((c,i)=>c.querySelector('h2').textContent===expCols[i].title),'T-01 HOME-03 one board column per config column, in order',cols.length);
    ok(expCols.every((c,i)=>{const want=secs.filter(s=>s.dataset.col===c.id).map(s=>'#'+s.id),got=[...cols[i].querySelectorAll('a.card')].map(a=>a.getAttribute('href'));return want.join()===got.join()}),'T-01 HOME-05 cards follow source order within each column');
    ok(doc.querySelectorAll('#cols .card.pv, #refg .card.pv').length===secs.filter(isPv).length,'T-01 HOME-03 private sections show as amber-edged cards');
    const refs=secs.filter(s=>s.dataset.col==='ref');
    ok(refs.length?shown($('refg'))&&$('refg').children.length===refs.length&&$('reft').textContent===(C.refTitle||'Reference'):!shown($('refw')),'T-01 HOME-04 reference group holds the reference sections');
    ok(doc.querySelectorAll('#quick a.card[href^="#map-"]').length===MAPS.length&&(!MAPS.length||!!doc.querySelector('#quick [data-present]')),'T-01 HOME-02 a quick card per map and Start presenting');
    if(D.length){const c=doc.querySelector('#quick a.card[href="#drill"] .k');ok(c&&c.textContent===D.length+(D.length===1?' card':' cards'),'T-01 HOME-02 drill card counts the cards',c&&c.textContent)}
    ok(!!doc.querySelector('#quick a.card[href="#ask"]')===!!A.length,'T-01 HOME-02 ask card present when there are questions');
    ok(!!doc.querySelector('#quick [data-notes]')===!SHARE,'T-01 HOME-02 notepad card '+(SHARE?'absent in a share copy':'present'));
    ok(!!doc.querySelector('#quick a.card[href="#fun"]')===FUN,'T-01 HOME-02 fun card follows config fun');
    {const g=doc.querySelector('#quick a.card[href="#glossary"]');ok(GL.length?!!g&&g.querySelector('.k').textContent===GL.length+(GL.length===1?' term':' terms')&&g.querySelector('b').textContent==='Glossary':!g,'T-01 GLO-04 glossary quick card '+(GL.length?'counts the terms':'absent with no terms'),g&&g.textContent)}
    ok(!C.build||$('stamp').textContent.includes(C.build)&&shown($('stamp')),'T-01 BLD-02 sidebar shows the build stamp');
    const ls=[...doc.querySelectorAll('#slinks a')];ok(ls.every(a=>a.target==='_blank'&&a.rel==='noreferrer'),'T-01 sidebar links open in a new tab with rel=noreferrer');
    ok(/^data:image\/svg\+xml/.test((doc.querySelector('link[rel=icon]')||{}).getAttribute?doc.querySelector('link[rel=icon]').getAttribute('href'):''),'T-01 IMP-06 favicon is an inline SVG data URI');
    ok(!!doc.querySelector('aside')&&!!doc.querySelector('main')&&!!doc.querySelector('nav')&&$('modal').getAttribute('role')==='dialog'&&$('modal').getAttribute('aria-modal')==='true'&&$('toast').getAttribute('aria-live')==='polite','T-01 A11Y-01/03 landmarks, dialog role and live toast');
    ok(doc.querySelectorAll('script[type="application/json"]#book-config').length===1,'T-01 exactly one book-config block');
  });
  /* T-02 sections */
  if(ORDER.length)await T('T-02',async()=>{
    const s0=ORDER[0],s1=ORDER[1],last=ORDER[ORDER.length-1];
    await go(s0.id);
    ok(scrimOpen()&&$('mtitle').textContent===title(s0),'T-02 MOD-01 a section opens by hash in the dialog',$('mtitle').textContent);
    ok($('meb').textContent===COLNAME[s0.dataset.col]+(isPv(s0)?' · private':''),'T-02 MOD-02 eyebrow names the column',$('meb').textContent);
    ok($('msum').textContent===(s0.dataset.sum||'')&&!$('msum').hidden,'T-02 MOD-01 summary shows');
    ok(doc.activeElement===$('modal'),'T-02 MOD-01 dialog is focused on open');
    ok(doc.body.style.overflow==='hidden','T-02 MOD-05 page behind does not scroll');
    ok($('mprev').hidden,'T-02 MOD-04 first card has no Previous');
    if(s1){ok($('mnext').textContent.includes(title(s1)),'T-02 MOD-01 Next names its target',$('mnext').textContent);
      key('ArrowRight');await sleep(80);ok(win.location.hash==='#'+s1.id&&$('mtitle').textContent===title(s1),'T-02 MOD-06 → steps to the next card in board order');
      key('ArrowLeft');await sleep(80);ok(win.location.hash==='#'+s0.id,'T-02 MOD-06 ← steps back')}
    key('Escape');await sleep(80);ok(!scrimOpen()&&win.location.hash==='#home'&&shown($('v-home')),'T-02 RT-03 Esc closes to Home',win.location.hash);
    const a=doc.querySelector(`#cols a.card[href="#${s0.id}"], #refg a.card[href="#${s0.id}"]`);a.click();await sleep(80);
    ok(scrimOpen()&&$('mtitle').textContent===title(s0),'T-02 a card click opens the section');
    fire($('scrim'),'click');await sleep(80);ok(!scrimOpen(),'T-02 MOD-05 a click on the scrim closes');
    await go(last.id);ok($('mnext').hidden,'T-02 MOD-04 last card in board order has no Next');$('close').click();await sleep(80);ok(!scrimOpen(),'T-02 MOD-05 Close button closes');
    const pv=secs.find(isPv);if(pv){await go(pv.id);ok($('modal').classList.contains('pv')&&/ · private$/.test($('meb').textContent),'T-02 MOD-03 private section has the amber dialog');key('Escape');await sleep(60)}
    await go('book');await go(s0.id);ok(scrimOpen()&&shown($('v-book')),'T-02 BOOK-03 a section opens over the book view');key('Escape');await sleep(80);ok(win.location.hash==='#book','T-02 BOOK-03 closing returns to the book view',win.location.hash);
    await go('home');
  });
  /* T-03 parts */
  if(MAPS.length)await T('T-03',async()=>{
    const m=MAPS[0],parts=dets.filter(d=>d.dataset.tab===m.id&&d.id!=='sources');
    if(!parts.length)return note('T-03 first map has no parts');
    await go(parts[0].id);
    ok(scrimOpen()&&shown($('m-'+m.id))&&$('mtitle').textContent===detTitle(parts[0]),'T-03 RT-02 a part hash shows its map with the part open');
    ok($('meb').textContent===`${m.label} map · ${parts[0].dataset.eb||''}`,'T-03 MOD-02 part eyebrow is "<map> map · <eyebrow>"',$('meb').textContent);
    ok($('msum').hidden,'T-03 MOD-01 parts have no summary line');
    let path=[parts[0].id];for(let i=1;i<parts.length;i++){key('ArrowRight');await sleep(70);path.push(win.location.hash.slice(1))}
    ok(path.join()===parts.map(p=>p.id).join()&&$('mnext').hidden,'T-03 MOD-04 Next steps through the map\'s own parts in source order, then stops',path.join());
    key('Escape');await sleep(80);ok(win.location.hash==='#map-'+m.id&&!scrimOpen(),'T-03 RT-03 closing a part returns to its map');
    if($('sources')){await go('sources');ok(scrimOpen()&&$('mprev').hidden&&$('mnext').hidden,'T-03 MOD-04 sources has no neighbours');
      ok(shown($('m-'+MAPS[MAPS.length-1].id)),'T-03 Appendix A #sources shows the last map');key('Escape');await sleep(80)}
  });
  /* T-04 maps */
  if(MAPS.length)await T('T-04',async()=>{
    for(const m of MAPS){const tab=doc.querySelector(`#mtabs a[data-m="${m.id}"]`);tab.click();await sleep(80);
      ok(win.location.hash==='#map-'+m.id&&shown($('m-'+m.id))&&MAPS.every(o=>o===m||!shown($('m-'+o.id)))&&tab.classList.contains('on'),'T-04 MAP-01 tab shows map '+m.id);
      ok(doc.title===m.label+' map','T-04 RT-05 map title "'+m.label+' map"',doc.title);
      ok(!!doc.querySelector(`.side nav a.on[data-v="map-${m.id}"]`),'T-04 NAV-03 sidebar highlights map '+m.id)}
    const m=MAPS[0];await go('map-'+m.id);
    key('ArrowRight');await sleep(80);ok(win.location.hash==='#map-'+m.id,'T-04 K-6 ←/→ do nothing on a map with no card open');
    const src=doc.querySelector(`#m-${m.id} .foot a[href="#sources"]`);
    if(src){src.click();await sleep(80);ok(scrimOpen()&&win.location.hash==='#sources','T-04 MAP-02 footer "All sources" opens the sources part');key('Escape');await sleep(80)}
    if(MAPS[1]){await go('map-'+m.id);const nx=doc.querySelector(`#m-${m.id} .foot a[href="#map-${MAPS[1].id}"]`);ok(!!nx,'T-04 MAP-02 footer links to the next map');if(nx){nx.click();await sleep(80);ok(shown($('m-'+MAPS[1].id)),'T-04 MAP-02 footer Next opens the next map')}}
    ok(!doc.querySelector(`#m-${MAPS[MAPS.length-1].id} .foot a[href^="#map-"]`),'T-04 MAP-02 the last map has no Next link');
    for(const mv of doc.querySelectorAll('.mapv .build')){const n=+mv.style.getPropertyValue('--n');ok(!n||mv.querySelectorAll(':scope > a.card').length===n,'T-04 MAP-03 sequence row has --n cards')}
  });
  /* T-05 present mode */
  if(MAPS.length)await T('T-05',async()=>{
    await go('home');key('p');await sleep(120);
    const pm=(/^#map-(.+)$/.exec(win.location.hash)||[])[1],PM=MAPS.find(m=>m.id===pm),here='#map-'+pm;
    ok(doc.body.classList.contains('presenting')&&!!PM&&shown($('m-'+pm)),'T-05 PRE-01/02 P presents the current map',win.location.hash);
    ok(/^Presenting/.test($('toast').textContent),'T-05 PRE-01 a toast confirms presenting');
    ok(!shown(doc.querySelector('aside.side'))&&!shown(doc.querySelector('.fabs')),'T-05 PRE-03 sidebar and floating buttons are hidden');
    ok(shown(doc.querySelector('.mbar .brand'))&&doc.querySelector('.mbar .brand').textContent===BRAND&&$('pbtn').textContent==='Exit presenting','T-05 MAP-01 present bar shows the brand and Exit presenting');
    const pv=secs.find(isPv)||ORDER[0];
    if(pv){await go(pv.id);ok(!scrimOpen()&&win.location.hash===here&&toastIs('Exit presenting (P) to open the rest of the book'),'T-05 PRE-04 a section hash is refused with the toast',win.location.hash+' | '+$('toast').textContent)}
    let refused=true;for(const h of ['drill','ask','book','home','fun','stories','glossary']){await go(h);if(win.location.hash!==here||!shown($('v-maps'))){refused=false;ok(false,'T-05 PRE-04 #'+h+' refused while presenting',win.location.hash);break}}
    ok(refused,'T-05 PRV-01 home, drill, ask, book, fun, stories and glossary refused while presenting');
    const part=dets.find(d=>d.dataset.tab===MAPS[0].id);if(part){await go(part.id);ok(scrimOpen()&&$('mtitle').textContent===detTitle(part),'T-05 PRE-04 parts still open while presenting');key('Escape');await sleep(80)}
    key('/');await sleep(30);ok(doc.activeElement!==$('q'),'T-05 PRE-03 / does nothing while presenting');
    key('p');await sleep(80);ok(!doc.body.classList.contains('presenting')&&toastIs('Back to the prep book'),'T-05 PRE-01 P again exits with a toast');
    if(ORDER.length){await go(ORDER[0].id);key('p');await sleep(120);ok(!scrimOpen(),'T-05 PRE-02 entering present mode closes an open section');key('p');await sleep(60)}
    if(part){await go(part.id);key('p');await sleep(120);ok(scrimOpen()&&$('mtitle').textContent===detTitle(part),'T-05 PRE-02 entering present mode keeps an open part');key('p');await sleep(60);key('Escape');await sleep(60)}
    await go('home');
  });
  /* T-06 notepad while presenting */
  if(MAPS.length&&!SHARE)await T('T-06',async()=>{
    key('p');await sleep(100);key('n');await sleep(120);
    ok(drawerShown()&&!$('nwarn').hidden&&/You are presenting/.test($('nwarn').textContent),'T-06 PRE-05 N while presenting opens the notepad with the warning');
    key('Escape');await sleep(80);ok(!drawerShown()||!$('drawer').classList.contains('open'),'T-06 Esc closes it');
    key('p');await sleep(80);key('n');await sleep(100);ok($('nwarn').hidden,'T-06 warning hidden when not presenting');
    $('pbtn').click();await sleep(120);ok(doc.body.classList.contains('presenting')&&!$('drawer').classList.contains('open'),'T-06 PRE-02 entering present mode closes the notepad');
    $('pbtn').click();await sleep(80);await go('home');
  });
  /* T-07 search */
  await T('T-07',async()=>{
    const q=$('q'),res=$('res'),find=v=>{typeInto(q,v);return [...res.querySelectorAll('a[data-h]')]};
    key('/');ok(doc.activeElement===q,'T-07 SRCH-01 / focuses the jump box');
    const s=ORDER.find(x=>x.dataset.title.length>3);
    if(s){let r=find(s.dataset.title);ok(res.classList.contains('open')&&r.length&&r[0].dataset.h===s.id,'T-07 SRCH-03 a whole title ranks its section first',r.map(a=>a.dataset.h).join());
      ok(r[0].querySelector('span').textContent===COLNAME[s.dataset.col]+(isPv(s)?' · private':''),'T-07 SRCH-02 result shows its group',r[0].querySelector('span').textContent);
      const bw=(s.textContent.match(/[A-Za-z]{6,}/g)||[]).find(w=>!s.dataset.title.toLowerCase().includes(w.toLowerCase()));
      if(bw){r=find(s.dataset.title.split(/\s+/)[0]+'  '+bw.toUpperCase());ok(r.some(a=>a.dataset.h===s.id),'T-07 SRCH-03 every word must match, case-insensitive, full text included')}}
    let r=find('e');ok(r.length<=9&&r.length>0,'T-07 SRCH-03 at most 9 results',r.length);
    if(r.length>1){key('ArrowDown',q);ok(r[1].classList.contains('hl')&&!r[0].classList.contains('hl'),'T-07 SRCH-04 ↓ moves the highlight');key('ArrowUp',q);ok(r[0].classList.contains('hl'),'T-07 SRCH-04 ↑ moves it back')}
    find('zzqqxxnomatch');ok(/No match/.test(res.textContent)&&/Try fewer words/.test(res.textContent),'T-07 SRCH-03 no match message');
    find('e');key('Escape',q);ok(q.value===''&&!res.classList.contains('open'),'T-07 SRCH-04 Esc clears the box');
    if(D.length){r=find(D[0].question);ok(!r.some(a=>a.firstChild.textContent===D[0].question),'T-07 SRCH-02 drill questions are not indexed')}
    const d0=dets[0];if(d0){r=find(detTitle(d0));ok(r.some(a=>a.dataset.h===d0.id&&a.querySelector('span').textContent==='Presentation · '+MAPS.find(m=>m.id===d0.dataset.tab).label+' map'),'T-07 SRCH-02 parts are indexed under Presentation · <map> map')}
    if(STORIES.length){r=find(STORIES[0].dataset.title);ok(r.some(a=>a.dataset.h===STORIES[0].id&&a.querySelector('span').textContent==='Story bank'),'T-07 stories are indexed under Story bank')}
    for(const [h,w] of [['drill','question drill'],['ask',ASKT],['book','one page'],['fun','koi'],['stories','story bank'],['glossary','glossary']]){r=find(w);const want=h==='drill'?D.length:h==='ask'?A.length:h==='fun'?FUN:h==='stories'?STORIES.length:h==='glossary'?GL.length:1;ok(r.some(a=>a.dataset.h===h)===!!want,'T-07 SRCH-02 fixed entry #'+h+(want?' present':' absent'))}
    if(MAPS.length){r=find(MAPS[0].label+' map');ok(r.some(a=>a.dataset.h==='map-'+MAPS[0].id),'T-07 SRCH-02 each map has a fixed entry')}
    r=find('notepad');const ne=r.find(a=>a.dataset.h==='notes');
    if(SHARE)ok(!ne,'T-07 share copy has no Notepad entry');
    else{ok(!!ne,'T-07 SRCH-02 Notepad entry');if(ne){ne.click();await sleep(120);ok(drawerShown(),'T-07 SRCH-04 the Notepad entry opens the notepad');key('Escape');await sleep(80)}}
    if(s){find(s.dataset.title);key('Enter',q);await sleep(100);ok(win.location.hash==='#'+s.id&&scrimOpen(),'T-07 SRCH-04 Enter opens the highlighted result');key('Escape');await sleep(80)}
    if(s){find(s.dataset.title);res.querySelector('a[data-h]').click();await sleep(100);ok(win.location.hash==='#'+s.id,'T-07 SRCH-04 clicking a result opens it');key('Escape');await sleep(80)}
    find('e');fire(doc.querySelector('main'),'click');ok(!res.classList.contains('open'),'T-07 SRCH-04 clicking elsewhere closes the list');typeInto(q,'');q.blur();
    await go('home');
  });
  /* T-08 drill */
  if(D.length)await T('T-08',async()=>{
    await go('drill');ok(shown($('v-drill'))&&doc.title==='Question drill','T-08 RT-05 drill view and title');
    const cats=[...new Set(D.map(d=>d.category))],chips=[...$('dcats').querySelectorAll('button')].map(b=>b.textContent);
    ok(chips.join('|')===['All',...cats].join('|'),'T-08 DRL-01 chips are All plus each category in source order',chips.join('|'));
    const cat=cats.find(c=>D.filter(d=>d.category===c).length>1)||cats[0],inCat=D.filter(d=>d.category===cat);
    $('dcats').querySelector(`button[data-c="${cat}"]`).click();await sleep(30);
    ok($('dpos').textContent===`1 of ${inCat.length} · ${cat}`&&$('dq').textContent===inCat[0].question,'T-08 DRL-01/02 a category filters the cards',$('dpos').textContent);
    key(' ');ok(!$('da').hidden,'T-08 DRL-03 Space shows the answer');key(' ');ok($('da').hidden,'T-08 DRL-03 Space hides it');
    ok(await waitFor(()=>/^0:0[1-9]$/.test($('dtime').textContent),2500),'T-08 DRL-02 the timer runs',$('dtime').textContent);
    if(inCat.length>1){key('ArrowRight');await sleep(30);ok($('dq').textContent===inCat[1].question&&$('dtime').textContent==='0:00','T-08 DRL-03 → next card, timer restarts',$('dtime').textContent)}
    $('dcats').querySelector('button[data-c="All"]').click();ok($('dpos').textContent===`1 of ${D.length} · ${D[0].category}`,'T-08 DRL-01 All shows every card');
    await go('home');
  });
  /* T-09 ask */
  if(A.length)await T('T-09',async()=>{
    await go('ask');ok(shown($('v-ask'))&&doc.title===ASKT,'T-09 RT-05 ask view and title',doc.title);
    $('clear').click();const cb=$('a0-0');cb.click();await sleep(30);
    ok(cb.checked&&cb.closest('li').classList.contains('done'),'T-09 ASK-01 ticking marks the question done');
    ok(JSON.parse(win.localStorage.getItem(KEY+'-ask')||'{}')['a0-0']===true,'T-09 ASK-02 the tick is kept as a0-0 in <key>-ask');
    const c1=await withClipboard(async()=>{$('copyopen').click();await sleep(60)});
    if(!c1.skipped){const t=c1.text||'';ok(t.startsWith(A[0].group+'\n')&&!t.includes('- '+A[0].questions[0]+'\n')&&!t.endsWith('- '+A[0].questions[0])&&(A[0].questions.length<2||t.includes('- '+A[0].questions[1])),'T-09/T-13 ASK-03 Copy unanswered omits ticked questions',t.slice(0,120));ok($('copied').textContent==='Copied','T-09 ASK-03 status says Copied')}
    const c2=await withClipboard(async()=>{$('copyall').click();await sleep(60)});if(!c2.skipped)ok((c2.text||'').includes('- '+A[0].questions[0]),'T-09 ASK-03 Copy all includes ticked questions');
    const w2=await reloadPage();
    if(w2){const c=w2.document.getElementById('a0-0');ok(c&&c.checked&&c.closest('li').classList.contains('done'),'T-09 ASK-02 ticks persist across reload');closeReload(w2)}else note('T-09 ASK-02 reload not possible from file://; persistence not checked here');
    $('clear').click();await sleep(30);ok(!cb.checked&&$('copied').textContent==='Ticks cleared','T-09 ASK-03 Clear ticks');
    await go('home');
  });
  /* T-10 book view */
  await T('T-10',async()=>{
    await go('book');ok(shown($('v-book'))&&doc.title==='The book','T-10 RT-05 book view and title');
    const bs=doc.querySelectorAll('#v-book .bs');ok(bs.length===ORDER.length+STORIES.length+dets.length,'T-10 BOOK-01 one block per section, story and part',bs.length+' vs '+(ORDER.length+STORIES.length+dets.length));
    ok(doc.querySelectorAll('#v-book .chap').length===MAPS.length+(STORIES.length?1:0)+(GL.length?1:0),'T-10 BOOK-01 one chapter per map (plus the story bank and the glossary)');
    {const ch=[...doc.querySelectorAll('#v-book .chap')].pop(),gb=$('b-chap-glossary');ok(GL.length?gb===ch&&gb.textContent==='Glossary'&&doc.querySelectorAll('#v-book .gbook dt').length===GL.length:!gb,'T-10 GLO-04 the glossary is '+(GL.length?'the last chapter, one entry per term':'absent with no terms'))}
    ok([...bs].slice(0,ORDER.length).map(b=>b.id).join()===ORDER.map(s=>'b-'+s.id).join(),'T-10 BOOK-01 sections in board order');
    const pv=ORDER.find(isPv);if(pv){const e=$('b-'+pv.id);ok(e.classList.contains('pvb')&&/ · private$/.test(e.querySelector('.eb').textContent),'T-10 BOOK-01 private sections carry the amber " · private" eyebrow')}
    const bl=$('booklist'),links=bl.querySelectorAll('a[data-b]');
    ok(!bl.hidden&&links.length===ORDER.length+(STORIES.length?1:0)+MAPS.length+(GL.length?1:0),'T-10 BOOK-02 the sidebar lists every section and chapter',links.length);
    if(GL.length)ok(links[links.length-1].dataset.b==='b-chap-glossary','T-10 GLO-04 the book list ends with the Glossary chapter');
    const a=links[Math.min(2,links.length-1)];if(a){const t=$(a.dataset.b);let called=null;t.scrollIntoView=o=>{called=o||{}};a.click();await sleep(30);delete t.scrollIntoView;ok(called&&called.behavior==='smooth','T-10 BOOK-02 a sidebar entry scrolls to its section smoothly')}
    await go('home');ok(bl.hidden,'T-10 the book list shows only in the book view');
  });
  /* T-11 theme */
  await T('T-11',async()=>{
    const r=doc.documentElement,tb=$('theme'),before=r.dataset.theme;
    if(init.theme===null)ok(before===(C.defaultTheme==='light'?'light':'dark'),'T-11 THM-01 first visit uses defaultTheme',before);
    ok(tb.textContent===(before==='dark'?'Light':'Dark'),'T-11 THM-01 the button names the other theme');
    tb.click();const after=r.dataset.theme;ok(after!==before&&win.localStorage.getItem(KEY+'-theme')===after&&tb.textContent===(after==='dark'?'Light':'Dark'),'T-11 THM-01 toggle switches and stores the theme');
    const w2=await reloadPage();if(w2){ok(w2.document.documentElement.dataset.theme===after,'T-11 THM-01 theme persists across reload');closeReload(w2)}else note('T-11 reload not possible from file://; persistence not checked here');
    tb.click();ok(r.dataset.theme===before,'T-11 theme restored');
  });
  /* T-12 fun page */
  await T('T-12',async()=>{
    if(!FUN){ok(!$('v-fun')&&!doc.querySelector('.side a[href="#fun"]')&&!doc.querySelector('#quick a[href="#fun"]'),'T-12 FUN-06 fun "none": no page, link or card');await go('fun');ok(shown($('v-home')),'T-12 FUN-06 #fun shows Home');return}
    const raf=win.requestAnimationFrame;let n=0;win.requestAnimationFrame=function(cb){n++;return raf.call(win,cb)};
    try{
      await go('fun');ok(shown($('v-fun'))&&doc.title==='Koi pond','T-12 RT-05 fun view and title "Koi pond"');
      await sleep(300);ok(n>0,'T-12 FUN-05 the pond animates while visible',n);
      ok($('pond').getAttribute('role')==='img'&&!!$('pond').getAttribute('aria-label'),'T-12 A11Y-05 canvas has role=img and a description');
      fire($('pond'),'click',{clientX:120,clientY:120});ok($('fed').textContent==='Koi fed: 1','T-12 FUN-03 a click feeds the koi',$('fed').textContent);
      ok($('fpetals').getAttribute('aria-pressed')==='true','T-12 FUN-04 Petals is on by default');
      for(const id of ['fbreathe','fnight','fpetals','fsound']){const b=$(id),v=b.getAttribute('aria-pressed');b.click();await sleep(30);ok(b.getAttribute('aria-pressed')===(v==='true'?'false':'true'),'T-12 FUN-04 '+b.textContent+' toggles aria-pressed')}
      ok(!$('breath').hidden&&shown($('breath')),'T-12 FUN-04 Breathe shows the ring');
      for(const id of ['fbreathe','fnight','fpetals']){$(id).click()}
      ok($('fsound').getAttribute('aria-pressed')==='true','T-12 FUN-04 Sound is on before leaving');
      await go('home');await sleep(120);const n0=n;await sleep(300);
      ok(n===n0,'T-12 FUN-05 the frame loop stops when the page is left',n-n0);ok($('fsound').getAttribute('aria-pressed')==='false','T-12 FUN-05 leaving stops the sound');
    }finally{win.requestAnimationFrame=raf}
  });
  /* GLO glossary (CONTRACT.md section 6, GLO-09) */
  await T('GLO',async()=>{
    const side=doc.querySelector('.side nav a[href="#glossary"]'),q=$('q'),res=$('res');
    const find=v=>{typeInto(q,v);return [...res.querySelectorAll('a[data-h]')]},clearQ=()=>{typeInto(q,'');q.blur()};
    if(!GL.length){
      ok(!$('v-glossary')&&!side&&!doc.querySelector('#quick a[href="#glossary"]')&&!$('b-chap-glossary')&&!doc.querySelector('abbr.gl'),'GLO-06 no terms: no glossary view, link, quick card, chapter or hover');
      ok(!find('glossary').some(a=>a.dataset.h==='glossary'||/^g-/.test(a.dataset.h)),'GLO-06 no terms: no glossary search entries');clearQ();
      await go('glossary');ok(shown($('v-home')),'GLO-06 no terms: #glossary shows Home');await go('home');return;
    }
    const REFUSE='Exit presenting (P) to open the rest of the book';
    const FULL={};GL.filter(g=>g.full).forEach(g=>{FULL[g.term]=g.full});
    const terms=Object.keys(FULL).sort((a,b)=>b.length-a.length);
    const RE=terms.length?new RegExp('(?<![\\p{L}\\p{N}])('+terms.map(t=>t.replace(/[.*+?^${}()|[\]\\]/g,'\\$&')).join('|')+')(s?)(?![\\p{L}\\p{N}])','u'):null;
    const SKIP='a,abbr,code,pre,script,style,textarea,input,select,kbd,.gbook';
    /* GLO-02 hover */
    const bare=[];
    if(RE)for(const r of doc.querySelectorAll('article.sec, article.det, .mapv, #v-book')){const tw=doc.createTreeWalker(r,4);for(let n=tw.nextNode();n;n=tw.nextNode()){if(n.parentElement.closest(SKIP))continue;const m=RE.exec(n.data);if(m)bare.push(m[0]+' in #'+r.id)}}
    ok(!bare.length,'GLO-02 every whole-word occurrence of a term with a full form is wrapped',bare.slice(0,5).join(', '));
    const titleOk=a=>{const t=a.textContent,b=t in FULL?t:t.endsWith('s')&&t.slice(0,-1) in FULL?t.slice(0,-1):null;return b!==null&&a.title===b+' = '+FULL[b]&&!a.children.length};
    const abs=[...doc.querySelectorAll('abbr.gl')];
    if(terms.length)ok(abs.length>0&&abs.every(titleOk),'GLO-02 each hover reads "<term> = <full form>"',(abs.find(a=>!titleOk(a))||{}).outerHTML);
    const inSec=doc.querySelector('article.sec:not(.story) abbr.gl'),inPart=doc.querySelector('article.det abbr.gl');
    if(inSec)ok(titleOk(inSec),'GLO-09 hover title on a known acronym in a section: '+inSec.title);else note('GLO-09 no glossary acronym in a section of this book');
    if(inPart)ok(titleOk(inPart),'GLO-09 hover title on a known acronym in a part: '+inPart.title);else note('GLO-09 no glossary acronym in a part of this book');
    const plural=abs.find(a=>!(a.textContent in FULL));if(plural)ok(titleOk(plural),'GLO-02 a plural "s" takes the singular title: '+plural.textContent+' → '+plural.title);
    if(inSec)ok(win.getComputedStyle(inSec).cursor==='help','GLO-02 hover terms show the help cursor');
    ok(!doc.querySelector('.side abbr, .res abbr, #drawer abbr, a abbr.gl, code abbr.gl, pre abbr.gl, .gbook abbr'),'GLO-02 never inside links, code, the sidebar, search results, the notepad or glossary entries');
    let src=opts.source||null;
    if(!src&&opts.served){try{const r=await win.fetch(win.location.href.split('#')[0],{cache:'no-store'});if(r.ok)src=await r.text()}catch(e){}}
    if(src){const pd=new win.DOMParser().parseFromString(src,'text/html');const els=[...pd.querySelectorAll('article.sec, article.det, .mapv')];
      const diff=els.filter(e=>{const l=$(e.id);return !l||l.textContent!==e.textContent}).map(e=>e.id);
      ok(els.length&&!diff.length,'GLO-02 wrapping leaves the text of every section, story, part and map unchanged',diff.slice(0,5).join())}
    else note('GLO-02 page source not available here; the text-unchanged check is skipped');
    if(D.length){await go('drill');const c=D.find(d=>d.question===$('dq').textContent);if(c){const tp=doc.createElement('template');tp.innerHTML=c.answer;ok($('da').textContent===tp.content.textContent,'GLO-02 a drill answer keeps its text')}}
    /* GLO-04 sidebar link in The book */
    const h4s=[...doc.querySelectorAll('.side nav h4')],tb=h4s.find(h=>h.textContent==='The book'),after=(a,b)=>!!(a.compareDocumentPosition(b)&4);
    ok(!!side&&!!tb&&after(tb,side)&&!h4s.some(h=>h!==tb&&after(tb,h)&&after(h,side))&&after(doc.querySelector('.side nav a[href="#book"]'),side),'GLO-04 a Glossary link in the sidebar\'s The book group, below Read it as one page');
    typeInto(q,'glossary');ok([...res.querySelectorAll('a[data-h="glossary"]')].some(a=>a.querySelector('span').textContent==='Glossary'),'GLO-04 the view has a search entry in the group Glossary');clearQ();
    /* fake scrolling where there is no layout (jsdom), so the restore can be checked */
    const lay=hasLayout(),dY=Object.getOwnPropertyDescriptor(win,'scrollY'),dTo=Object.getOwnPropertyDescriptor(win,'scrollTo');
    if(!lay){Object.defineProperty(win,'scrollY',{value:0,writable:true,configurable:true});win.scrollTo=(x,y)=>{win.scrollY=+(x&&typeof x==='object'?x.top:y)||0}}
    const sy=()=>win.scrollY||win.pageYOffset||0,maxY=()=>Math.max(0,doc.documentElement.scrollHeight-win.innerHeight),want=y=>lay?Math.min(y,maxY()):y;
    try{
      const s0=ORDER[0];
      if(s0&&side){
        await go('home');win.scrollTo(0,want(240));const y0=sy();await go(s0.id);
        side.click();await sleep(120);
        ok(shown($('v-glossary'))&&!scrimOpen()&&win.location.hash==='#glossary'&&doc.title==='Glossary'&&!!doc.querySelector('.side nav a.on[data-v="glossary"]'),'GLO-03 the sidebar link opens the glossary over an open card',win.location.hash);
        ok($('gback').textContent==='← Jump back to '+title(s0),'GLO-05 the jump-back button names where it came from',$('gback').textContent);
        ok(win.getComputedStyle($('gback').closest('.gbar')).position==='sticky','GLO-05 the jump-back bar is sticky');
        /* GLO-03 the view */
        const ents=[...doc.querySelectorAll('#v-glossary .gent')],names=ents.map(e=>e.querySelector('.gt').textContent);
        const sorted=GL.map(g=>g.term).sort((a,b)=>{const x=a.toLowerCase(),y=b.toLowerCase();return x<y?-1:x>y?1:a<b?-1:a>b?1:0});
        ok($('v-glossary').querySelector('h1').textContent==='Glossary'&&$('glede').textContent.startsWith(GL.length+(GL.length===1?' term':' terms')),'GLO-03 heading "Glossary" and a lede with the count',$('glede').textContent);
        ok(names.join('|')===sorted.join('|'),'GLO-03 one entry per term, in alphabetical order',names.join('|'));
        ok(ents.every(e=>/^g-[a-z0-9-]+$/.test(e.id))&&new Set(ents.map(e=>e.id)).size===ents.length,'GLO-03 entry ids are unique g-<slug>');
        const L=[...new Set(sorted.map(t=>/[A-Za-z]/.test(t[0])?t[0].toUpperCase():'#'))];
        ok([...doc.querySelectorAll('#v-glossary .gletter')].map(h=>h.textContent).join()===L.join(),'GLO-03 entries grouped under letter headings',L.join());
        ok(GL.every(g=>{const e=ents[names.indexOf(g.term)],f=e&&e.querySelector('.gf'),d=e&&e.querySelector('dd');return e&&(g.full?f&&f.textContent===g.full:!f)&&(g.def?d&&d.textContent===g.def:!d)}),'GLO-03 each entry shows its term, full form and definition');
        $('gback').click();await sleep(120);
        ok(win.location.hash==='#'+s0.id&&scrimOpen()&&$('mtitle').textContent===title(s0)&&shown($('v-home'))&&!shown($('v-glossary')),'GLO-05 Jump back reopens the same card',win.location.hash);
        ok(sy()===y0,'GLO-05 Jump back restores the scroll position',sy()+' vs '+y0);
        key('Escape');await sleep(80);
        /* from the book view */
        await go('book');win.scrollTo(0,want(600));const yb=sy();side.click();await sleep(120);
        ok(/^← Jump back to /.test($('gback').textContent),'GLO-05 from the book view the button names its section',$('gback').textContent);
        $('gback').click();await sleep(120);
        ok(win.location.hash==='#book'&&shown($('v-book'))&&sy()===yb,'GLO-05 Jump back returns to the book view at the same place',win.location.hash+' '+sy()+' vs '+yb);
      }
      /* Esc jumps back */
      if(MAPS.length&&side){const m=MAPS[0];await go('map-'+m.id);side.click();await sleep(120);
        ok($('gback').textContent==='← Jump back to '+m.label+' map','GLO-05 the button names the map',$('gback').textContent);
        key('Escape');await sleep(120);ok(win.location.hash==='#map-'+m.id&&shown($('m-'+m.id))&&!shown($('v-glossary')),'GLO-05 Esc on the glossary jumps back',win.location.hash)}
      /* search opens an entry; a second search keeps the original place */
      const entOf=t=>[...doc.querySelectorAll('#v-glossary .gent')].find(e=>e.querySelector('.gt').textContent===t);
      const g1=GL.find(g=>g.full)||GL[0],g2=GL.find(g=>g!==g1),e1=entOf(g1.term),e2=g2&&entOf(g2.term);
      await go('home');let r=find(g1.term);const hit=r.find(a=>a.dataset.h===(e1&&e1.id));
      ok(!!hit&&hit.querySelector('span').textContent==='Glossary','GLO-04 each term has a search entry in the group Glossary',r.map(a=>a.dataset.h).join());
      ok(!res.querySelector('abbr'),'GLO-02 no hover terms in search results');
      if(hit){let called=null;e1.scrollIntoView=o=>{called=o||{}};hit.click();await sleep(120);delete e1.scrollIntoView;
        ok(win.location.hash==='#'+e1.id&&shown($('v-glossary'))&&e1.classList.contains('ghl')&&!!called,'GLO-04 a term from search opens the glossary at its entry, highlighted',win.location.hash);
        ok($('gback').textContent==='← Jump back to Home','GLO-05 the place before the search is kept',$('gback').textContent);
        if(e2){r=find(g2.term);const h2=r.find(a=>a.dataset.h===e2.id);if(h2){h2.click();await sleep(120)}
          ok(win.location.hash==='#'+e2.id&&e2.classList.contains('ghl')&&!e1.classList.contains('ghl')&&$('gback').textContent==='← Jump back to Home','GLO-05 a term opened from search inside the glossary keeps the original place',win.location.hash+' | '+$('gback').textContent)}
        $('gback').click();await sleep(120);ok(win.location.hash==='#home'&&shown($('v-home')),'GLO-05 Jump back goes to the original place',win.location.hash)}
      clearQ();
      /* typed URL: no previous place */
      const w2=await reloadPage({hash:'glossary'});
      if(w2){const b=w2.document.getElementById('gback');ok(!!b&&b.textContent==='← Home'&&!w2.document.getElementById('v-glossary').hidden,'GLO-05 opened by a typed URL, the button reads "← Home"',b&&b.textContent);
        if(b){b.click();await sleep(120);ok(w2.location.hash==='#home','GLO-05 "← Home" goes Home',w2.location.hash)}closeReload(w2)}
      else note('GLO-05 reload not possible from file://; the typed-URL case is not checked here');
      /* GLO-06 present mode */
      if(MAPS.length){await go('map-'+MAPS[0].id);key('p');await sleep(120);const here='#map-'+MAPS[0].id;
        await go('glossary');ok(win.location.hash===here&&!shown($('v-glossary'))&&toastIs(REFUSE),'GLO-06 present mode refuses #glossary',win.location.hash);
        if(e1){await go(e1.id);ok(win.location.hash===here&&!shown($('v-glossary')),'GLO-06 present mode refuses a glossary entry')}
        const pa=doc.querySelector('article.det abbr.gl'),part=pa&&pa.closest('article.det');
        if(part){await go(part.id);ok(scrimOpen()&&!!$('modal').querySelector('abbr.gl'),'GLO-06 hover terms still show on parts in present mode');key('Escape');await sleep(80)}
        key('p');await sleep(80)}
      /* GLO-08 a note started in the glossary */
      if(!SHARE){await go('glossary');key('n');await sleep(150);
        ok($('nctx').textContent==='Opened from: Glossary'&&$('ndone').textContent==='Done · back to the glossary','GLO-08 the notepad names the glossary',$('nctx').textContent);
        typeInto($('nbody'),'GLO-08 glossary note');await sleep(850);const id=curId();
        const f=id&&await persisted(id),get=k=>f?(opts.served?((new RegExp('\\n'+k+': (.*)\\n')).exec(f.text)||[])[1]:f[k]):'';
        const where=opts.served?JSON.parse(get('where')||'""'):get('where'),anchor=get('anchor')||'';
        ok(where==='Glossary'&&get('link')==='glossary'&&/^g-/.test(anchor)&&!!$(anchor)&&$(anchor).classList.contains('gent'),'GLO-08 the note records where: Glossary, link: glossary and the entry at the top',where+' '+get('link')+' '+anchor);
        if(id){const del=()=>liOf(id).querySelector('[data-act=del]');del().click();del().click();await sleep(80);ok(!liOf(id),'GLO-08 the test note is deleted again');
          if(opts.served)ok(!!await waitFor(async()=>!(await fileOf(id)),3000),'GLO-08 its file is gone')}
        key('Escape');await sleep(80)}
    }finally{
      if(!lay){if(dY)Object.defineProperty(win,'scrollY',dY);else delete win.scrollY;if(dTo)Object.defineProperty(win,'scrollTo',dTo);else delete win.scrollTo}
    }
    await go('home');
  });
  /* ---------- notepad and storage ---------- */
  if(SHARE){
    await T('share',async()=>{
      ok(!$('fab')&&!$('drawer'),'share: no notepad and no Notes button');key('n');await sleep(80);ok(!$('drawer'),'share: N does nothing');
      for(const h of ['drill','ask','stories','fun']){await go(h);ok(shown($('v-home')),'share: #'+h+' shows Home')}
      ok(!doc.querySelector('.guard')&&!doc.querySelector('[data-col="story"]'),'share: no guard blocks or stories in the page');
      await go('home');
    });
  }else await T('notes',async()=>{
    const mine=[],texts=[],served=!!opts.served,stat=$('nstat');
    const statOk=()=>served?/^Saved to notes\/ · /.test(stat.textContent):/^Saved in this browser · /.test(stat.textContent);
    ok(served?$('nstoretxt').textContent==='Saving to the notes folder next to index.html (served by serve.py).':('showDirectoryPicker' in win?!$('nconnect').hidden&&/^(Connect notes folder|Reconnect)/.test($('nconnect').textContent):/^This browser can’t write to a folder/.test($('nstoretxt').textContent)),'T-29 STOR-07 the storage box says where notes go',$('nstoretxt').textContent);
    const s=ORDER.find(x=>!isPv(x)&&x.textContent.trim().length>40)||ORDER[0];if(!s)return note('notes: no section to quote from');
    const place=COLNAME[s.dataset.col]+' · '+title(s);
    /* T-20 quote from a selection */
    await go(s.id);let sel=await selectIn($('mct'));
    key('n');await sleep(150);const q1=normQuote(sel);
    ok(drawerShown()&&$('nbody').value===q1.split('\n').map(l=>'> '+l).join('\n')+'\n\n','T-20 NOTE-11/20 a selection starts a fresh note quoting it',JSON.stringify($('nbody').value.slice(0,90)));
    ok($('nctx').textContent==='Opened from: '+place+' · quoting your selection','T-20 NOTE-03 context names the place and the quote',$('nctx').textContent);
    ok($('ndone').textContent==='Done · back to '+title(s),'T-20 NOTE-02 Done names the place',$('ndone').textContent);
    ok(win.getSelection().isCollapsed||!win.getSelection().toString(),'T-20 the captured selection is released');
    await sleep(800);ok(!curId(),'T-20 NOTE-21 a quote-only note is not saved');
    typeInto($('nbody'),$('nbody').value+'T20 note on the card');ok(stat.textContent==='Saving…','T-20 NOTE-30 an edit shows Saving…');
    await sleep(850);const n1=curId();ok(!!n1,'T-20 NOTE-30 saved 700 ms after the last keystroke');if(n1){mine.push(n1);texts.push('T20 note on the card')}
    ok(await waitFor(statOk,3000),'T-20 NOTE-32 status line after save',stat.textContent);
    /* T-23 Esc returns to the card with focus restored */
    key('Escape');await sleep(100);
    ok(!$('drawer').classList.contains('open')&&scrimOpen()&&$('mtitle').textContent===title(s)&&win.location.hash==='#'+s.id,'T-23 NOTE-04 Esc closes the notepad; the card is still open');
    ok(doc.activeElement===$('modal'),'T-23 A11Y-04 focus returns to where it was',doc.activeElement&&(doc.activeElement.id||doc.activeElement.tagName));
    /* T-21 pointer-down on the Notes button keeps the selection */
    sel=await selectIn($('mct'),1)||await selectIn($('mct'));const q2=normQuote(sel);
    fire($('fab'),'pointerdown');clearSel();$('fab').click();await sleep(150);
    ok(drawerShown()&&$('nbody').value.startsWith('> '+q2.split('\n')[0])&&/quoting your selection$/.test($('nctx').textContent),'T-21 NOTE-20/IMP-03 a mouse click on Notes keeps the selection as the quote',$('nbody').value.slice(0,80));
    typeInto($('nbody'),$('nbody').value+'T21 note');await sleep(850);const n2=curId();ok(!!n2&&n2!==n1,'T-21 it is a fresh note');if(n2){mine.push(n2);texts.push('T21 note')}
    /* T-22 chips */
    const tk=TYPES[Math.min(2,TYPES.length-1)][0],sk=SPEAK[0][0],tb=()=>$('ntype').querySelector(`button[data-k="${tk}"]`),sb=k=>$('nwho').querySelector(`button[data-k="${k}"]`);
    ok($('ntype').getAttribute('role')==='group'&&$('ntype').getAttribute('aria-label')==='Note type'&&$('nwho').getAttribute('aria-label')==='Who said it','T-22 A11Y-02 chip groups are labelled');
    ok([...$('ntype').querySelectorAll('button')].map(b=>b.textContent).join('|')===TYPES.map(t=>t[1]).join('|')&&[...$('nwho').querySelectorAll('button')].map(b=>b.textContent).join('|')===SPEAK.map(t=>t[1]).join('|'),'T-22 NOTE-25 chips come from noteTypes and speakers');
    tb().click();ok(tb().getAttribute('aria-pressed')==='true'&&!!await persisted(n2,x=>served?x.includes('\ntype: '+tk+'\n'):x.type===tk),'T-22 NOTE-25 a Type chip sets and saves');
    tb().click();ok(tb().getAttribute('aria-pressed')==='false'&&!!await persisted(n2,x=>served?x.includes('\ntype: ""\n'):x.type===''),'T-22 NOTE-25 a second click clears it');
    tb().click();sb(sk).click();ok(sb(sk).getAttribute('aria-pressed')==='true','T-22 NOTE-25 a Who chip sets');
    if(SPEAK[1]){sb(SPEAK[1][0]).click();ok(sb(SPEAK[1][0]).getAttribute('aria-pressed')==='true'&&sb(sk).getAttribute('aria-pressed')==='false','T-22 NOTE-25 one speaker or none');sb(sk).click()}
    ok(!!await persisted(n2,x=>served?x.includes('\ntype: '+tk+'\n')&&x.includes('\nspeaker: '+sk+'\n'):x.type===tk&&x.speaker===sk),'T-22 NOTE-25 type and speaker saved');
    liOf(n1).querySelector('[data-act=open]').click();await sleep(40);ok(curId()===n1&&tb().getAttribute('aria-pressed')==='false'&&sb(sk).getAttribute('aria-pressed')==='false','T-22 chips show the edited note\'s state (none)');
    liOf(n2).querySelector('[data-act=open]').click();await sleep(40);ok(curId()===n2&&tb().getAttribute('aria-pressed')==='true'&&sb(sk).getAttribute('aria-pressed')==='true','T-22 chips show the edited note\'s state (set)');
    key('Escape');await sleep(80);clearSel();
    /* T-24 fresh if moved */
    const m=MAPS[0];
    if(m){await go('map-'+m.id);key('n');await sleep(120);
      ok($('nbody').value===''&&!curId()&&$('nctx').textContent==='Opened from: '+m.label+' map','T-24 NOTE-10 moving to a map, then N, starts a fresh note',$('nctx').textContent);
      typeInto($('ntin'),'Map note');typeInto($('nbody'),'T24 map note');await sleep(850);const n3=curId();ok(!!n3&&!mine.includes(n3),'T-24 the map note saves');if(n3){mine.push(n3);texts.push('T24 map note')}
      key('Escape');await sleep(80);key('n');await sleep(120);ok(curId()===n3&&$('nbody').value==='T24 map note','T-24 NOTE-10 same place again continues the note');
      key('Escape');await sleep(80);
      /* T-25 presenting */
      key('p');await sleep(120);key('n');await sleep(120);ok(!curId()&&!$('nwarn').hidden,'T-25 NOTE-10 present mode switching on counts as moving');
      typeInto($('nbody'),'T25 presenting note');await sleep(850);const n4=curId();if(n4){mine.push(n4);texts.push('T25 presenting note')}
      ok(!!n4&&!!await persisted(n4,x=>served?x.includes('\npresenting: true\n'):x.presenting===true),'T-25 NOTE-24 a note while presenting saves presenting: true');
      key('Escape');await sleep(80);key('p');await sleep(80)}
    /* T-26 book view note */
    await go('book');const first=doc.querySelector('#v-book .bs');first.scrollIntoView({block:'start'});await sleep(120);
    key('n');await sleep(120);typeInto($('nbody'),'T26 book note');await sleep(850);const n5=curId();if(n5){mine.push(n5);texts.push('T26 book note')}
    const f5=n5&&await persisted(n5);
    const link5=f5?(served?(/\nlink: (.*)\n/.exec(f5.text)||[])[1]:f5.link):'',anchor5=f5?(served?(/\nanchor: (.*)\n/.exec(f5.text)||[])[1]:f5.anchor):'',where5=f5?(served?JSON.parse((/\nwhere: (.*)\n/.exec(f5.text)||[])[1]||'""'):f5.where):'';
    const a5=/^b-/.test(anchor5||'')?$(anchor5):null;
    ok(link5==='book'&&!!a5&&a5.classList.contains('bs')&&where5==='The book · '+a5.querySelector('h2').textContent,'T-26 NOTE-22 a book-view note records link: book, anchor: b-<id> and its section',link5+' '+anchor5+' '+where5);
    if(a5&&hasLayout())ok(a5.getBoundingClientRect().top<=140,'T-26 NOTE-22 the recorded section is within 140 px of the top');
    key('Escape');await sleep(80);await go('home');key('n');await sleep(120);
    if(n5){liOf(n5).querySelector('[data-act=go]').click();await sleep(150);
      ok(win.location.hash==='#book'&&shown($('v-book'))&&!$('drawer').classList.contains('open'),'T-26 NOTE-42 go-to closes the notepad and opens the book view');
      if(a5&&hasLayout()){const t=a5.getBoundingClientRect().top;ok(t>-3&&t<=141,'T-26 NOTE-42 go-to scrolls the section to the top',t)}
      key('n');await sleep(120);ok(curId()===n5,'T-26 NOTE-14 N after go-to continues that note');key('Escape');await sleep(80)}
    /* T-27 go-to highlights the quote */
    await go('home');key('n');await sleep(120);
    liOf(n1).querySelector('[data-act=go]').click();await sleep(200);
    ok(win.location.hash==='#'+s.id&&scrimOpen()&&$('mtitle').textContent===title(s),'T-27 NOTE-42 go-to opens the note\'s card');
    const hl=win.CSS&&win.CSS.highlights&&win.CSS.highlights.get&&win.CSS.highlights.get('note-quote');
    const rg=hl?[...hl][0]:(win.getSelection().rangeCount?win.getSelection().getRangeAt(0):null);
    ok(!!rg&&sq(rg.toString())===sq(q1.replace(/…$/,'')).slice(0,160),'T-27 NOTE-42 the exact quote is highlighted',rg?rg.toString().slice(0,80):'no range');
    ok(!!rg&&$('mct').contains(rg.startContainer),'T-27 NOTE-42 the highlight is inside the open card');
    key('n');await sleep(120);ok(curId()===n1&&$('nbody').value.includes('T20 note on the card'),'T-27 NOTE-14 N afterwards continues that note');
    /* T-28 list and filters */
    await sleep(50);
    const li2=liOf(n2),li4=mine[3]?liOf(mine[3]):null;
    ok(li2&&[...li2.querySelectorAll('.tag')].some(t=>t.textContent===TYPES.find(x=>x[0]===tk)[1]&&(tk==='risk'?t.classList.contains('risk'):t.classList.contains('ty')))&&[...li2.querySelectorAll('.tag')].some(t=>t.textContent===SPEAK[0][1]),'T-28 NOTE-40 tags show type and speaker');
    ok(li2&&!!li2.querySelector('.nq')&&win.getComputedStyle(li2.querySelector('.nq')).fontStyle==='italic','T-28 NOTE-40 the quote shows in italics');
    ok(!li4||[...li4.querySelectorAll('.tag.pres')].some(t=>t.textContent==='While presenting'),'T-28 NOTE-40 "While presenting" tag');
    ok(liOf(n1).querySelector('.nopen b').textContent==='T20 note on the card'&&/ · from /.test(liOf(n1).querySelector('.nm2').textContent),'T-28 NOTE-40 title falls back to the first line of the owner\'s text; place shown');
    ok(liOf(n1).classList.contains('cur'),'T-28 NOTE-40 the note being edited is highlighted');
    const ids=()=>[...doc.querySelectorAll('#nlist li[data-id]')].map(l=>l.dataset.id).filter(i=>mine.includes(i));
    ok(!$('nfilt').hidden,'T-28 NOTE-41 filters show when there are notes');
    $('fType').querySelector(`button[data-f="${tk}"]`).click();ok(ids().join()===n2,'T-28 NOTE-41 Show filter by type',ids().join());
    $('fWho').querySelector(`button[data-w="${sk}"]`).click();ok(ids().join()===n2,'T-28 NOTE-41 type AND who');
    const other=TYPES.find(t=>t[0]!==tk);if(other){$('fType').querySelector(`button[data-f="${other[0]}"]`).click();ok(!ids().length&&$('nlist').textContent.includes('No notes match this filter.'),'T-28 NOTE-41 empty message when nothing matches')}
    $('fType').querySelector('button[data-f=""]').click();$('fWho').querySelector('button[data-w=""]').click();ok(ids().length===mine.length,'T-28 NOTE-41 All shows every note',ids().length+'/'+mine.length);
    /* T-13 copy all and download all */
    const realCopy=$('ncopy');realCopy.click();ok(await waitFor(()=>/^(Copied|Copy was blocked; use Download instead)$/.test($('nsaid').textContent),2500),'T-13 NOTE-44 Copy all reports Copied or that copy was blocked',$('nsaid').textContent);
    const cc=await withClipboard(async()=>{$('ncopy').click();await sleep(60)});
    const U=win.URL,hadC=Object.getOwnPropertyDescriptor(U,'createObjectURL'),hadR=Object.getOwnPropertyDescriptor(U,'revokeObjectURL'),AP=win.HTMLAnchorElement.prototype,oc=AP.click;let blob=null,fname=null;
    U.createObjectURL=b=>{blob=b;return 'blob:checks'};U.revokeObjectURL=()=>{};AP.click=function(){if(this.download){fname=this.download;return}return oc.call(this)};
    try{$('ndl').click();await sleep(50)}finally{if(hadC)Object.defineProperty(U,'createObjectURL',hadC);else delete U.createObjectURL;if(hadR)Object.defineProperty(U,'revokeObjectURL',hadR);else delete U.revokeObjectURL;AP.click=oc}
    const dl=blob?await new Promise(r=>{const fr=new win.FileReader();fr.onload=()=>r(String(fr.result));fr.onerror=()=>r('');fr.readAsText(blob)}):'';
    ok(fname===`${KEY}-notes_${ymd(new Date())}.md`,'T-13 NOTE-44 download file name <key>-notes_<date>.md',fname);
    for(const [lab,t] of [['Download all',dl],['Copy all',cc.skipped?null:cc.text]]){if(t==null)continue;
      const pos=texts.map(x=>t.indexOf(x));
      ok(t.startsWith(`# ${EXPT}\n\n## `),'T-13 NOTE-44 '+lab+' starts with "# '+EXPT+'"',t.slice(0,60));
      ok(pos.every((p,i)=>p>=0&&(i===0||p>pos[i-1])),'T-13 NOTE-44 '+lab+': oldest first',pos.join());
      ok(t.includes('\n## Note\n')&&(!MAPS.length||t.includes('\n## Map note\n'))&&t.includes('\n\n---\n\n'),'T-13 NOTE-44 '+lab+': "## Note" for untitled, the title otherwise, --- between notes');
      ok(!/\ntype: |\nspeaker: |While presenting/.test(t),'T-13 NOTE-44 '+lab+': no type, speaker or presenting (D-11)')}
    key('Escape');await sleep(80);
    /* T-29 every Appendix B field */
    const FIELDS=['id','title','created','updated','tz','where','link','anchor','quote','presenting','type','speaker','book'],ISO=/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}[+-]\d{2}:\d{2}$/,bk=/^[A-Za-z0-9._:-]{1,40}$/.test(C.build||'')?C.build:'';
    const head=t=>{const l=String(t).split('\n');const e=l.indexOf('---',1);const f=[],v={};for(const x of l.slice(1,e)){const i=x.indexOf(':');f.push(x.slice(0,i));v[x.slice(0,i)]=x.slice(i+2)}return{f,v,body:l.slice(e+1).join('\n')}};
    if(served){const f=await fileOf(n2);const h=f?head(f.text):{f:[],v:{}},v=h.v;
      ok(f&&f.text.startsWith('---\n')&&h.f.join()===FIELDS.join(),'T-29 Appendix B header fields, in order',h.f.join());
      ok(v.id===n2&&/^n-[a-z0-9]+-[a-z0-9]{5}$/.test(n2)&&v.title==='""'&&ISO.test(v.created)&&ISO.test(v.updated)&&/^([A-Za-z0-9_+\/-]{1,64}|"")$/.test(v.tz),'T-29 STOR-09 id, title, created, updated, tz',JSON.stringify(v).slice(0,200));
      ok(JSON.parse(v.where||'null')===place&&v.link===s.id&&v.anchor==='""'&&JSON.parse(v.quote||'""')===q2&&v.presenting==='false'&&v.type===tk&&v.speaker===sk&&v.book===(bk||'""'),'T-29 NOTE-20..26 where, link, anchor, quote, presenting, type, speaker, book',JSON.stringify(v).slice(0,300));
      ok(f&&f.name===`${v.created.slice(0,10)}_${v.created.slice(11,13)}${v.created.slice(14,16)}_${n2}.md`,'T-29 STOR-09 file name from the local creation time',f&&f.name);
      ok(h.body.startsWith('\n> '),'T-29 blank line, then the note text starting with the quote')}
    else{const o=local().find(x=>x.id===n2)||{};
      ok(FIELDS.every(k=>k in o),'T-29 browser copy carries every Appendix B field',Object.keys(o).join());
      ok(o.where===place&&o.link===s.id&&o.anchor===''&&o.quote===q2&&o.presenting===false&&o.type===tk&&o.speaker===sk&&o.book===bk&&typeof o.created==='number'&&/^([A-Za-z0-9_+\/-]{1,64})?$/.test(o.tz),'T-29 browser copy values',JSON.stringify(o).slice(0,300))}
    /* T-30 reload: notes come back */
    const w2=await reloadPage({clearNotes:served});
    if(w2){const got=await waitFor(()=>mine.every(id=>w2.document.querySelector(`#nlist li[data-id="${id}"]`)),4000);
      ok(got,'T-30 STOR-01/03 after reload'+(served?' with the browser copy cleared':'')+', every note is back'+(served?' from the server':''));
      ok(!served||JSON.parse(w2.localStorage.getItem(KEY+'-notes')||'[]').filter(x=>mine.includes(x.id)).length===mine.length,'T-30 STOR-02 the browser copy is rebuilt');closeReload(w2)}
    else note('T-30 reload not possible from file://; not checked here');
    /* T-31 old-format note */
    const oid='n-oldfmt-t31aa',oname='2026-01-02_0304_'+oid+'.md';
    if(served){const r=await win.fetch('api/notes/'+oname,{method:'PUT',headers:{'Content-Type':'text/markdown; charset=utf-8'},body:'---\nid: '+oid+'\ntitle: "Old format note"\ncreated: 2026-01-02T03:04:05+00:00\nupdated: 2026-01-02T03:04:05+00:00\nwhere: "Home"\nlink: home\n---\n\nOld body\n'});ok(r.ok,'T-31 old-format file written for the test')}
    else{const a=local();a.push({id:oid,title:'Old format note',body:'Old body',createdAt:Date.parse('2026-01-02T03:04:05Z'),updatedAt:Date.parse('2026-01-02T03:04:05Z'),where:{label:'Home',hash:'home'}});win.localStorage.setItem(KEY+'-notes',JSON.stringify(a))}
    const w3=await reloadPage();
    if(w3){const d3=w3.document;const li=await waitFor(()=>d3.querySelector(`#nlist li[data-id="${oid}"]`),4000);
      ok(!!li&&li.querySelector('.nopen b').textContent==='Old format note','T-31 STOR-10 an old-format note loads');
      d3.body.dispatchEvent(new w3.KeyboardEvent('keydown',{key:'n',bubbles:true,cancelable:true}));await sleep(120);
      d3.querySelector(`#nlist li[data-id="${oid}"] [data-act=open]`).click();await sleep(50);
      ok(d3.getElementById('nbody').value==='Old body','T-31 it opens for editing');
      typeInto(d3.getElementById('nbody'),'Old body, edited',w3);await sleep(900);
      if(served){const f=await waitFor(async()=>{const x=(await files()).find(y=>y.name===oname);return x&&x.text.includes('edited')?x:null},4000);const h=f?head(f.text):{f:[],v:{}};
        ok(h.f.join()===FIELDS.join()&&h.v.anchor==='""'&&h.v.quote==='""'&&h.v.presenting==='false'&&h.v.type==='""'&&h.v.speaker==='""'&&h.v.book===(bk||'""')&&JSON.parse(h.v.where)==='Home','T-31 STOR-10 on its next save it gains every field',f?f.text.slice(0,300):'no file');
        ok((await files()).filter(x=>x.name.includes(oid)).length===1,'T-31 it keeps its file name')}
      else{const o=JSON.parse(w3.localStorage.getItem(KEY+'-notes')||'[]').find(x=>x.id===oid)||{};ok(FIELDS.every(k=>k in o)&&o.where==='Home'&&o.link==='home'&&o.body==='Old body, edited','T-31 STOR-10 on its next save it gains every field',JSON.stringify(o).slice(0,300))}
      const del=()=>d3.querySelector(`#nlist li[data-id="${oid}"] [data-act=del]`);del().click();await sleep(30);del().click();await sleep(100);
      ok(!d3.querySelector(`#nlist li[data-id="${oid}"]`),'T-31 the old-format note is deleted again');
      if(served)ok(!!await waitFor(async()=>!(await files()).some(x=>x.name===oname),3000),'T-31 its file is gone');
      closeReload(w3)}
    else{note('T-31 reload not possible from file://; not checked here');if(!served)win.localStorage.setItem(KEY+'-notes',JSON.stringify(local().filter(x=>x.id!==oid)))}
    /* T-32 two-step delete */
    await go('home');key('n');await sleep(120);
    const dbtn=id=>liOf(id).querySelector('[data-act=del]');
    if(mine.length){dbtn(mine[0]).click();ok(dbtn(mine[0]).textContent==='Confirm delete','T-32 NOTE-43 the first click asks to confirm');await sleep(4200);ok(dbtn(mine[0]).textContent==='Delete','T-32 NOTE-43 the confirmation lapses after 4 s')}
    for(const id of mine){dbtn(id).click();dbtn(id).click();await sleep(60);
      ok(!liOf(id)&&toastIs('Note deleted')&&!local().some(x=>x.id===id),'T-32 NOTE-43 two clicks delete the note from the list and the browser copy');
      if(served)ok(!!await waitFor(async()=>!(await fileOf(id)),3000),'T-32 NOTE-43 its file is gone from notes/')}
    if(!doc.querySelector('#nlist li[data-id]'))ok($('nfilt').hidden&&/No saved notes yet/.test($('nlist').textContent),'T-28 NOTE-41 filters hide when there are no notes');
    key('Escape');await sleep(80);
  });
  /* ---------- clean up ---------- */
  for(const f of frames)f.remove();
  if(drawerShown())key('Escape');if(doc.body.classList.contains('presenting'))key('p');clearSel();
  const put=(k,v)=>{if(v===null)win.localStorage.removeItem(KEY+'-'+k);else win.localStorage.setItem(KEY+'-'+k,v)};
  put('theme',init.theme);doc.documentElement.dataset.theme=init.rootTheme;
  if(init.ask===null||init.ask==='{}')put('ask',init.ask);
  if(init.notes===null&&local().length===0)put('notes',null);
  await go('home');
  win.removeEventListener('error',onErr);win.removeEventListener('unhandledrejection',onErr);
  ok(!errs.length,'no page errors while checking',errs.join(' | '));
  return out;
}
