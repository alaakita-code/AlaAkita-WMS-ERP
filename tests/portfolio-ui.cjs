// Standard Node.js test of the page's script using a minimal DOM substitute.
// Does not validate visual layout or real browser clipboard/download APIs.
const fs=require('node:fs'), path=require('node:path'), vm=require('node:vm'), assert=require('node:assert/strict');
const html=fs.readFileSync(path.join(__dirname,'../public/index.html'),'utf8');
class El {
 constructor(){this.children=[];this.attrs={};this.handler={};this.dataset={};this.textContent='';}
 replaceChildren(){this.children=[]}
 append(x){this.children.push(x)}
 setAttribute(k,v){this.attrs[k]=v}
 addEventListener(k,v){this.handler[k]=v}
 click(){return this.handler.click?.()}
}
const ids=Object.fromEntries(['cases','count','toast','copy','cmd','download'].map(k=>[k,new El()]));
ids.cmd.textContent='cd lab\npython -X utf8 verify.py';
const filters=['all','HTTP','FAULT_INJECTION','PRECHECK'].map(f=>{const e=new El();e.dataset.filter=f;return e});
let blob,clipboard,clicked=false,selected=false;
const doc={getElementById:k=>ids[k],querySelectorAll:()=>filters,createElement:t=>{const e=new El();if(t==='a')e.click=()=>clicked=true;return e},createRange:()=>({selectNodeContents:()=>{}})};
const ctx={document:doc,navigator:{clipboard:{writeText:async t=>clipboard=t}},getSelection:()=>({removeAllRanges(){},addRange(){selected=true}}),Blob,URL:{createObjectURL:b=>{blob=b;return 'blob:test'},revokeObjectURL(){}},setTimeout:()=>1,clearTimeout(){}};
vm.runInNewContext(html.match(/<script>([\s\S]*?)<\/script>/)[1],ctx);
(async()=>{
 assert.equal(ids.cases.children.length,16);
 for(const [f,n] of [['HTTP',10],['FAULT_INJECTION',5],['PRECHECK',1],['all',16]]){const b=filters.find(b=>b.dataset.filter===f);b.click();assert.equal(ids.cases.children.length,n);assert.equal(b.attrs['aria-pressed'],'true');assert.equal(filters.filter(e=>e.attrs['aria-pressed']==='true').length,1)}
 filters[3].click();ids.download.click();assert(clicked);const csv=await blob.text();assert.equal(csv.trim().split(/\r?\n/).length,17);
 const expected=fs.readFileSync(path.join(__dirname,'../evidence/windows-scenarios.csv'),'utf8').trim().split(/\r?\n/).slice(1).map(x=>x.split(',')[0].replaceAll('"',''));
 assert.deepEqual(csv.trim().split(/\r?\n/).slice(1).map(x=>x.split(',')[0].replaceAll('"','')),expected);
 await ids.copy.click();assert.equal(clipboard,ids.cmd.textContent);assert.equal(ids.toast.textContent,'指令已複製');
 ctx.navigator.clipboard.writeText=async()=>{throw Error('blocked')};await ids.copy.click();assert(selected);assert.equal(ids.toast.textContent,'已選取指令，請複製');
 console.log('PASS: 16/10/5/1 filters, full 16-row CSV + expected IDs, copy + fallback (DOM substitute)');
})().catch(e=>{console.error(e);process.exitCode=1});
