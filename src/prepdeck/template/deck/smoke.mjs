// Run the deck checks (checks.js) in a headless DOM (jsdom).
//   node smoke.mjs <deck>/index.html
// Run it from a folder where jsdom resolves (it uses createRequire(process.cwd())). Exits 1 on any failure.
import fs from 'node:fs';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {createRequire} from 'node:module';
const require=createRequire(path.join(process.cwd(),'x.js'));
const {JSDOM,VirtualConsole}=require('jsdom');
const [,,file]=process.argv;
if(!file){console.log('usage: node smoke.mjs <index.html>');process.exit(2)}
const here=path.dirname(fileURLToPath(import.meta.url));
const checksSrc=fs.readFileSync(path.join(here,'checks.js'),'utf8');
let errors=0;
const vc=new VirtualConsole();
vc.on('jsdomError',e=>{if(/Not implemented: (navigation|HTMLMediaElement)/.test(String(e&&e.message)))return;errors++;console.log('FAIL page error: '+String(e&&e.message||e).slice(0,300))});
vc.on('error',(...a)=>{errors++;console.log('FAIL console error: '+a.map(String).join(' ').slice(0,300))});
const html=fs.readFileSync(file,'utf8');
const dom=new JSDOM(html,{runScripts:'dangerously',pretendToBeVisual:true,url:'http://127.0.0.1/index.html',virtualConsole:vc,
  beforeParse(w){
    w.HTMLCanvasElement.prototype.getContext=()=>null;
    w.scrollTo=()=>{};w.Element.prototype.scrollIntoView=function(){};
    w.matchMedia=q=>({matches:false,media:q,addEventListener(){},removeEventListener(){},addListener(){},removeListener(){}});
    w.URL.createObjectURL=()=>'blob:presenter';
  }});
const w=dom.window;
await new Promise(r=>setTimeout(r,300));
w.eval(checksSrc);
const results=await w.runChecks(w,{source:html});
let fails=0;
for(const r of results){console.log((r.ok?'PASS ':'FAIL ')+r.name+(r.detail?' — '+r.detail:''));if(!r.ok)fails++}
await new Promise(r=>setTimeout(r,100));
w.close();
fails+=errors;
console.log(fails?`\n${fails} check(s) failed`:'\nAll checks passed');process.exit(fails?1:0);
