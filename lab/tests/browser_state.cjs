// JavaScript integration with simulated DOM/storage, not browser E2E.
const assert=require('assert'),fs=require('fs'),vm=require('vm'),crypto=require('crypto').webcrypto;
const src=fs.readFileSync('index.html','utf8').split('<script>')[1].split('</script>')[0];
const storage=new Map();
function boot(){
 const nodes=new Map();
 function element(){return {textContent:'',children:[],checked:false,disabled:false,style:{},classList:{toggle(){}},append(...items){this.children.push(...items)},replaceChildren(){this.children=[]},click(){this.onclick?.()}}}
 const document={getElementById(id){if(!nodes.has(id))nodes.set(id,element());return nodes.get(id)},createElement:element};
 const sandbox={document,localStorage:{getItem:k=>storage.get(k)??null,setItem:(k,v)=>storage.set(k,v)},window:{addEventListener(){},confirm:()=>true},crypto,TextEncoder,Blob,URL:{createObjectURL:()=>'',revokeObjectURL(){}},setTimeout:()=>{}};
 const ctx=vm.createContext(sandbox);vm.runInContext(src,ctx);return {el:document.getElementById.bind(document),evaluate:q=>vm.runInContext(q,ctx)}
}
let first=boot();
first.el('bad').click();assert(first.el('post').disabled);
first.el('demo').click();assert(!first.el('download').disabled);
assert(first.el('post').disabled);
first.el('confirm').checked=true;first.el('confirm').onchange();first.el('post').click();
assert.equal(first.el('ledgerCount').textContent,'5 筆');
let second=boot();
assert.equal(second.el('ledgerCount').textContent,'5 筆');assert.equal(second.el('postedCount').textContent,3);
assert(second.el('log').textContent.includes('模擬入帳'));
second.el('demo').click();assert(second.el('download').disabled);
const record=JSON.parse(storage.get('AlaAkita-WMS-ERP-v1.1'));
assert.equal(record.ledger.length,5);assert.equal(record.logs.filter(x=>x.event==='模擬入帳').length,1);
storage.clear();
storage.set('AlaAkita-WMS-ERP-v1',JSON.stringify(record.ledger));
const migrated=boot();assert.equal(migrated.el('ledgerCount').textContent,'5 筆');migrated.el('demo').click();assert(migrated.el('post').disabled);
storage.clear();
const quota=boot();quota.el('demo').click();quota.el('confirm').checked=true;quota.el('confirm').onchange();
quota.evaluate("localStorage.setItem=()=>{throw Error('quota')}");
quota.el('post').click();assert.equal(quota.el('ledgerCount').textContent,'2 筆');assert(quota.el('post').disabled);
console.log('PASS: simulated DOM/storage integration; HOLD, approval, post/reload, audit, migration, quota failure.');
storage.clear();
const filters=boot();filters.el('demo').click();
assert.equal(filters.el('filterCount').textContent,'顯示 5 / 5 筆（篩選不影響核准與下載）');
filters.el('statusFilter').value='READY';filters.el('statusFilter').onchange();
assert.equal(filters.el('rows').children.length,3);
filters.el('queryFilter').value='TX-004';filters.el('queryFilter').oninput();
assert.equal(filters.el('rows').children.length,1);
assert(!filters.el('download').disabled);
filters.el('clearFilter').click();assert.equal(filters.el('rows').children.length,5);
filters.el('bad').click();filters.el('statusFilter').value='READY';filters.el('statusFilter').onchange();assert(filters.el('download').disabled);
console.log('PASS: result filter, search, clear, filtering never bypasses HOLD.');
