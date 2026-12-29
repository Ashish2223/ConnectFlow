// Exercise the actual renderer with a minimal document adapter and a live local API.
// Run on an isolated seeded server. This changes the sandbox database.
import {readFileSync} from 'node:fs';
import {runInNewContext} from 'node:vm';
import assert from 'node:assert/strict';
const url=process.env.TEST_URL||'http://127.0.0.1:8765';
const nodes=new Map(),events={};
function get(id){
  if(!nodes.has(id))nodes.set(id,{innerHTML:'',dataset:{},showModal(){this.open=true},close(){this.open=false}});
  return nodes.get(id);
}
const context={
  document:{getElementById:get,addEventListener:(name,fn)=>events[name]=fn},
  fetch:(path,init)=>fetch(url+path,init),window:{addEventListener(){}},
  location:{hash:'#runs',origin:url},innerWidth:1200,clearTimeout,setTimeout:()=>1,
  console,crypto:globalThis.crypto,
};
const code=readFileSync('web/app.js','utf8');
const run=expr=>runInNewContext(expr,context);
await run(code);
assert.match(get('detail').innerHTML,/Mira Shah/);
assert.match(get('detail').innerHTML,/Approve & run/);
run("query='kabir';listRuns()");
assert.match(get('detail').innerHTML,/on time/);
run("query='';filter='failed';listRuns()");
assert.match(get('detail').innerHTML,/Retry failed step/);
await run("api('runs/'+current+'/retry',{}).then(refresh)");
run("filter='';query='neil';listRuns();tab='Activity log';detail()");
assert.match(get('detail').innerHTML,/Operator resumed run/);
run('showFlows()');
assert.match(get('main').innerHTML,/Delivery recovery/);
run('builder()');
assert.match(get('main').innerHTML,/Generate proposal/);
run('showConnectors()');
assert.match(get('main').innerHTML,/Incoming webhook/);
run('showOutbox()');
assert.match(get('main').innerHTML,/logistics/);
await run(`api('runs',{event_id:'js-ui-test',order_id:'CF-1042',message:'<img src=x onerror=alert(1)>'}).then(refresh)`);
run("query='js-ui-test';tab='Overview';listRuns()");
assert.doesNotMatch(get('detail').innerHTML,/<img/);
assert.match(get('detail').innerHTML,/&lt;img/);
console.log('Renderer and API checks passed.');
