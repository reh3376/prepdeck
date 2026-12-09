// Run the prep book checks (checks.js) in a headless DOM (jsdom).
//   node smoke.mjs <book>/index.html [http://127.0.0.1:PORT/index.html]
// Run it from a folder where jsdom resolves (it uses createRequire(process.cwd())).
// Without a URL the page is loaded as if from http://127.0.0.1/index.html with no server, so notes use browser storage.
// With a URL (serve.py running), jsdom fetches the page from it and notes go through api/notes into <book>/notes.
// Exits 1 on any failed check, page error or console error.
import fs from 'node:fs';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {createRequire} from 'node:module';
const require=createRequire(path.join(process.cwd(),'x.js'));
const {JSDOM,VirtualConsole}=require('jsdom');
const [,,file,url]=process.argv;
if(!file){console.log('usage: node smoke.mjs <index.html> [url]');process.exit(2)}
const here=path.dirname(fileURLToPath(import.meta.url));
const checksSrc=fs.readFileSync(path.join(here,'checks.js'),'utf8');
const base=url||'http://127.0.0.1/index.html';
let errors=0;
const vc=new VirtualConsole();
vc.on('jsdomError',e=>{errors++;console.log('FAIL page error: '+String(e&&e.message||e).slice(0,300))});
vc.on('error',(...a)=>{errors++;console.log('FAIL console error: '+a.map(String).join(' ').slice(0,300))});
const html=url?await (await fetch(url,{cache:'no-store'})).text():fs.readFileSync(file,'utf8');
function stub(w){
  w.HTMLCanvasElement.prototype.getContext=()=>null;
  w.scrollTo=()=>{};w.scroll=()=>{};w.Element.prototype.scrollIntoView=function(){};
  w.ResizeObserver=class{observe(){}unobserve(){}disconnect(){}};
  w.matchMedia=q=>({matches:false,media:q,addEventListener(){},removeEventListener(){},addListener(){},removeListener(){}});
  // CSS Custom Highlight API: a registry and a set-like Highlight, as in browsers
  w.CSS=w.CSS||{};w.CSS.highlights=new Map();w.Highlight=class Highlight extends Set{constructor(...r){super(r)}};
  if(url)w.fetch=(u,o)=>fetch(new URL(String(u),w.location.href),o);
}
const make=(href,seed)=>new JSDOM(html,{runScripts:'dangerously',pretendToBeVisual:true,url:href,virtualConsole:vc,
  beforeParse(w){stub(w);if(seed)for(const [k,v] of Object.entries(seed))w.localStorage.setItem(k,v)}});
const wait=ms=>new Promise(r=>setTimeout(r,ms));
const notesDir=path.join(path.dirname(path.resolve(file)),'notes');
const listNotes=()=>fs.existsSync(notesDir)?fs.readdirSync(notesDir).filter(n=>n.endsWith('.md')&&n!=='README.md').sort():[];
const notesBefore=listNotes();
const dom=make(base);const w=dom.window;
const extra=[];
// A reload: a fresh page at the same origin, seeded with this page's localStorage (jsdom keeps storage per window).
async function reload(o={}){
  const seed={};for(let i=0;i<w.localStorage.length;i++){const k=w.localStorage.key(i);seed[k]=w.localStorage.getItem(k)}
  for(const k of o.drop||[])delete seed[k];
  const d2=make(base.split('#')[0]+'#'+(o.hash||'home'),seed);extra.push(d2);await wait(url?700:300);return d2.window;
}
await wait(url?700:300);
w.eval(checksSrc);
const results=await w.runChecks(w,{served:!!url,reload,source:html});
let fails=0;
for(const r of results){console.log((r.ok?'PASS ':'FAIL ')+r.name+(r.detail?' — '+r.detail:''));if(!r.ok)fails++}
await wait(100);
for(const d of extra)d.window.close();dom.window.close();
if(url){const left=listNotes().filter(n=>!notesBefore.includes(n));if(left.length){fails++;console.log('FAIL notes/ still holds test notes: '+left.join(', '))}else console.log('PASS notes/ holds no test notes')}
fails+=errors;
console.log(fails?`\n${fails} check(s) failed`:'\nAll checks passed');process.exit(fails?1:0);
