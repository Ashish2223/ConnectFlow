'use strict';
const $ = id => document.getElementById(id);
const esc = x => String(x).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const paths = {
 runs:'M3 4h18v16H3z M3 9h18 M9 9v11',
 workflows:'M3 3h6v6H3z M15 15h6v6h-6z M9 6h7a2 2 0 0 1 2 2v7 M14 11l4 4 4-4',
 connectors:'M8 4v5m8-5v5M5 9h14v2a7 7 0 0 1-14 0z M12 18v4',
 inbox:'M4 4h16l2 11v5H2v-5z M2 15h6l2 2h4l2-2h6',
 clock:'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0 M12 6v6l4 2',
 check:'M5 12l5 5L20 7',
 done:'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0 M8 12l3 3 5-6',
 failed:'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0 M12 7v6m0 4v.1',
 repeat:'M20 7v5h-5 M20 12a8 8 0 1 0-2 6',
 plus:'M12 5v14M5 12h14',x:'M6 6l12 12M6 18L18 6',
 search:'M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0 M15 15l6 6',
 box:'M12 2l9 5v10l-9 5-9-5V7z M3 7l9 5 9-5M12 12v10M7.5 4.5l9 5',
 ticket:'M3 5h18v5a2 2 0 0 0 0 4v5H3v-5a2 2 0 0 0 0-4z M15 8v1m0 3v1m0 3v.1',
 notify:'M6 10a6 6 0 0 1 12 0c0 4 2 5 2 7H4c0-2 2-3 2-7 M10 20q2 2 4 0',
 draft:'M3 5h18v14H3z M3 6l9 7 9-7',
 down:'M6 9l6 6 6-6',
 shield:'M12 2l9 4v6q-1 7-9 10-8-3-9-10V6z M8 12l3 3 5-6',
 download:'M12 3v12m-5-5 5 5 5-5M4 16v5h16v-5',
 star:'M10 4l2.5 7L19 13l-6.5 2L10 22l-2.5-7L1 13l6.5-2zM19 2v6M16 5h6',
};
const icon = key => '<svg aria-hidden="true" viewBox="0 0 24 24"><path d="'+paths[key]+'"/></svg>';
const names={runs:'Runs',workflows:'Workflows',connectors:'Integrations',inbox:'Outbox'};
const actions={ticket:'Create support ticket',notify:'Notify logistics',draft:'Draft customer reply'};
const short={ticket:'Ticket',notify:'Alert',draft:'Draft'};
const statuses={review:'In review',done:'Completed',failed:'Failed',skipped:'Skipped',declined:'Declined'};
const time = str => new Date(str).toLocaleTimeString([], {hour:'2-digit',minute:'2-digit',second:'2-digit'});
const badge = status => '<span class="badge '+status+'">'+statuses[status]+'</span>';
const glyph = (key,cl='') => '<span class="glyph '+cl+'">'+icon(key)+'</span>';
const heading = (title,desc,btn='')=>'<div class="title"><div><h1>'+title+'</h1><p>'+desc+'</p></div>'+btn+'</div>';
const button = (action,text,key='',cl='',id='')=>'<button type="button" class="'+cl+'" data-act="'+action+'" data-id="'+id+'">'+(key?icon(key):'')+text+'</button>';
const empty = msg=>'<p class="empty">'+msg+'</p>';
let state, page='runs', current=0, tab='Overview', query='', filter='', toastTimer, busy=false;
let draftSource='Manual';

async function api(path,body) {
  const res=await fetch('/api/v1/'+path,body===undefined?{}:{
    method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)
  });
  const data=await res.json();
  if(!res.ok) throw Error(typeof data.detail==='string'?data.detail:'Check the required fields and try again.');
  return data;
}
function toast(msg){
  $('toast').textContent=msg;
  $('toast').hidden=false;
  clearTimeout(toastTimer);
  toastTimer=setTimeout(()=>$('toast').hidden=true,4100);
}
function showError(error){
  if($('modal').open) $('dialog-error').textContent=error.message;
  else toast(error.message);
}
function render(){
  page=Object.hasOwn(names,location.hash.slice(1))?location.hash.slice(1):'runs';
  $('nav').innerHTML=Object.entries(names).map(([key,title])=>
    '<a href="#'+key+'" '+(key===page?'class="active" aria-current="page"':'')+'>'+icon(key)+title+'</a>').join('');
  ({runs:showRuns,workflows:showFlows,connectors:showConnectors,inbox:showOutbox})[page]();
}
async function refresh(){
  state=await api('state');
  render();
}
function showRuns(){
  const counts=[['Recent runs','runs',''],['Awaiting review','clock','review'],['Completed','done','done'],['Failed','failed','failed']];
  $('main').innerHTML=heading('Workflow runs','Review customer requests and follow every action across your systems.',
    button('new','New run','plus','primary'))+
    '<div class="stats">'+counts.map(([title,key,status])=>
      '<div class="stat">'+glyph(key,status)+'<div><small>'+title+'</small><b>'+
      state.runs.filter(r=>!status||r.status===status).length+'</b></div></div>').join('')+'</div>'+
    '<div class="split"><section class="panel queue"><div class="qhead"><div class="row"><h2>Run queue</h2>'+
    '<button class="iconbtn" data-act="refresh" aria-label="Refresh queue" title="Refresh queue">'+icon('repeat')+'</button></div>'+
    '<div class="tools"><div class="search">'+icon('search')+'<input type="search" id="search" aria-label="Search runs" placeholder="Search runs" value="'+esc(query)+'"></div>'+
    '<select id="filter" aria-label="Filter by status"><option value="">All states</option>'+
    Object.entries(statuses).map(([key,title])=>'<option value="'+key+'">'+title+'</option>').join('')+
    '</select></div></div><div id="list"></div></section><section class="panel" id="detail"></section></div>';
  $('filter').value=filter;
  $('search').oninput=e=>{query=e.target.value;listRuns()};
  $('filter').onchange=e=>{filter=e.target.value;listRuns()};
  listRuns();
}
function listRuns(){
  const found=state.runs.filter(r=>(!filter||r.status===filter)&&
    [r.id,r.event.order_id,r.event.message,r.order.name,r.workflow.name,r.event.event_id].join(' ').toLowerCase().includes(query.toLowerCase().trim()));
  if(!found.some(r=>r.id===current)){current=found[0]?.id||0;tab='Overview'}
  $('list').innerHTML=found.map(r=>'<button data-act="select" data-id="'+r.id+'" class="entry '+(current===r.id?'selected':'')+'" aria-pressed="'+(current===r.id)+'">'+
    '<span class="row"><b>'+esc(r.order.name)+'</b>'+badge(r.status)+'</span>'+
    '<span class="row"><small>'+esc(r.workflow.name)+'</small><small>'+esc(r.event.order_id)+'</small></span></button>').join('')||empty('No matching runs.');
  detail();
}
function detail(){
  const r=state.runs.find(r=>r.id===current);
  if(!r){$('detail').innerHTML=empty('Try another filter or start a new run.');return}
  const o=r.order, e=r.event, steps=r.workflow.steps, waiting=r.status==='review';
  const nodes=[['inbox','Intake','ok'],['box','Order','ok'],['shield','Approval',waiting?'current':
    ['declined','skipped'].includes(r.status)?'':'ok'],...steps.map((key,i)=>[key,short[key],
    r.receipts[key]?'ok':r.status==='failed'&&i===Object.keys(r.receipts).length?'broken':''])];
  const overview='<div class="case"><div class="group"><span class="initial">'+esc(o.name.split(' ').map(x=>x[0]).join(''))+
    '</span><div><h3>'+esc(o.name)+'</h3><p>'+esc(e.message)+'</p></div></div><div class="tools">'+
    '<span>'+icon('box')+esc(o.product)+'</span><span>'+icon('clock')+esc(o.state)+' · ETA '+esc(o.eta)+'</span></div></div>'+
    '<div class="row section"><h3>Workflow progress</h3><small>'+Object.keys(r.receipts).length+' of '+steps.length+' actions</small></div>'+
    '<div class="steps">'+nodes.map(([k,title,cl])=>'<div class="node '+cl+'">'+glyph(k)+title+'</div>').join('')+'</div>'+
    (r.status==='skipped'?'<p>The order is on time. This workflow only handles delayed orders.</p>':
    '<h3 class="section">'+(waiting?'Proposed actions':r.status==='declined'?'Declined actions':'Action details')+'</h3><div class="out">'+
    steps.map(key=>'<details><summary>'+icon(key)+actions[key]+'<small>'+(r.receipts[key]||'Preview')+'</small>'+icon('down')+'</summary><p>'+esc(r.outputs[key])+'</p></details>').join('')+'</div>');
  const logs='<div class="logs">'+r.log.map(entry=>'<div class="row">'+icon('clock')+'<small>'+time(entry.time)+'</small><span>'+esc(entry.message)+'</span></div>').join('')+'</div>';
  let footer=button('openOutbox','View outbox','inbox');
  let text='Saved to the local sandbox';
  if(state.slack && r.status==='done' && r.receipts.notify){
    if(!r.slack)footer+=button('slack','Export to Slack','notify','',r.id);
    else text='Slack export · '+esc(r.slack);
  }
  if(waiting){
    footer=button('decline','Decline')+button('approve','Approve & run','check','primary');
    text='Sandbox only · No messages leave this app';
  }else if(r.status==='failed'){
    footer=button('retry','Retry failed step','repeat','primary');
    text='Simulated outage · Retry resumes at the first unfinished step';
  }else if(!Object.keys(r.receipts).length){
    text='No actions executed';footer=button('new','New run','plus');
  }
  $('detail').innerHTML='<div class="detailhead"><div class="row"><h2>'+esc(r.workflow.name)+'</h2>'+badge(r.status)+'</div>'+
    '<p>Run #'+String(r.id).padStart(4,'0')+' &nbsp; / &nbsp; Order '+esc(e.order_id)+'</p><div class="tabs">'+
    ['Overview','Activity log','Event data'].map(t=>button('tab',t,'',t===tab?'active':'',t)).join('')+'</div></div>'+
    '<div class="body">'+(tab==='Overview'?overview:tab==='Activity log'?logs:'<pre>'+esc(JSON.stringify(r,null,2))+'</pre>')+'</div>'+
    '<div class="foot"><span class="hint">'+icon('shield')+text+'</span><div class="group">'+footer+'</div></div>';
}
function showFlows(){
  $('main').innerHTML=heading('Workflows','Choose a saved workflow or describe a new one.',button('builder','Build workflow','plus','primary'))+
    '<section class="cards">'+state.workflows.map(w=>'<article class="panel card"><div class="row">'+glyph('workflows')+'<small>Workflow #'+w.id+'</small></div>'+
    '<h2>'+esc(w.name)+'</h2><p>'+(w.condition==='all'?'All orders':'Delayed orders only')+' · Approval required</p>'+
    w.steps.map(k=>'<div class="hint">'+icon(k)+actions[k]+'</div>').join('')+
    button('new','Start run','plus','primary',w.id)+'</article>').join('')+'</section>';
}
function builder(){
  draftSource='Manual';
  $('main').innerHTML=heading('Build workflow','Start with a request, then review the exact rules before saving.',button('cancel','Cancel'))+
    '<div class="builder"><section class="panel card"><form id="prompt">'+
    '<div class="group">'+glyph('star')+'<h3>'+(state.groq?'Groq AI planner':state.ai?'OpenAI planner':'Local rule planner')+'</h3></div>'+
    '<label>Describe the workflow<textarea name="prompt" rows="5" required minlength="3" maxlength="500">'+(state.groq?'If a parcel misses its promised arrival date, open a support case and prepare a customer response. Do not alert logistics.':'When a delivery is delayed, create a ticket, notify logistics and draft a customer reply.')+'</textarea></label>'+
    '<small>'+(state.groq?'Generate sends only your instruction and the planning rules to Groq. Use fictional information. Check the proposal before saving.':state.ai?'OpenAI receives this instruction. Use fictional data. Local rules are the fallback.':
    'Offline mode recognizes “delayed”, “ticket”, “notify” and “draft”. Review the result for unsupported conditions. Run start-connected.bat to enable Groq planning.')+'</small>'+
    '<button class="primary">'+icon('star')+'Generate proposal</button></form></section>'+
    '<section class="panel card"><form id="save"><div class="row"><h3>Review & save</h3><small id="source">Manual</small></div>'+
    '<label>Workflow name<input name="name" required minlength="2" maxlength="55" placeholder="e.g. Priority delivery"></label>'+
    '<label>Run for<select name="condition"><option value="delayed">Delayed orders only</option><option value="all">All orders</option></select></label>'+
    '<fieldset><legend>Actions after approval</legend>'+Object.entries(actions).map(([k,t])=>'<label><input type="checkbox" name="steps" value="'+k+'">'+t+'</label>').join('')+
    '</fieldset><button class="primary">Save workflow</button></form></section></div>';
}
function showConnectors(){
  const items=[['box','Order service','Look up status, product and estimated arrival for seven sample orders.'],
    ['ticket','Help desk','Create a support ticket with the complaint and order details.'],
    ['notify','Logistics channel','Record an alert for the simulated logistics team.'],
    ['draft','Reply drafts','Save a customer reply without sending email.'],
    ['connectors','Slack export',state.slack?'Manual export available after a completed logistics alert.':'Disabled. Configure CONNECTFLOW_SLACK_URL to enable manual export.'],
    ['star','Workflow planner',state.groq?'Groq AI planning is configured. Only the instruction and planning rules are submitted.':state.ai?'OpenAI planning enabled.':'Keyword rules are active. No cloud credentials required.']];
  const sample={event_id:'shop-101',order_id:'CF-1042',message:'My parcel is late. Please check.',workflow_id:1};
  $('main').innerHTML=heading('Integrations','A local webhook connects your tools to isolated sandbox services.')+
    '<div class="panel card"><div class="row"><h3>Incoming webhook</h3><a href="/openapi.json" target="_blank" rel="noopener">API schema ↗</a></div>'+
    '<p>POST JSON from a local client. Replaying the same event ID and body returns the original run. Refresh the queue after sending.</p>'+
    '<pre>'+esc(location.origin+'/api/v1/runs\n\n'+JSON.stringify(sample,null,2))+'</pre></div><br><div class="cards">'+
    items.map(([k,t,d])=>'<article class="panel card"><div class="row">'+glyph(k)+'<small>'+(k==='connectors'?'Optional':k==='star'?(state.ai?'Cloud configured':'Local rules'):'Simulated API')+'</small></div><h2>'+t+'</h2><p>'+d+'</p></article>').join('')+'</div>';
}
function showOutbox(){
  $('main').innerHTML=heading('Outbox','Sandbox receipts only. Check the activity log for any separate Slack export.',button('download','Export JSON','download'))+
    '<div class="panel table"><table><thead><tr><th>Receipt</th><th>Run</th><th>Action</th><th>Saved content</th></tr></thead><tbody>'+
    state.deliveries.map(d=>'<tr><td>RC-'+String(d.id).padStart(4,'0')+'</td><td>'+button('jump','#'+d.run,'','',d.run)+'</td><td>'+short[d.step]+'</td><td>'+esc(d.body)+'</td></tr>').join('')+
    '</tbody></table>'+(state.deliveries.length?'':empty('No actions yet.'))+'</div>';
}
function newRun(id){
  $('modal').innerHTML='<div class="row"><h2>New run</h2>'+button('close','Close','x','iconbtn')+'</div>'+
    '<form id="create"><label>Workflow<select name="workflow_id">'+state.workflows.map(w=>'<option value="'+w.id+'" '+(w.id===Number(id)?'selected':'')+'>'+esc(w.name)+'</option>').join('')+'</select></label>'+
    '<label>Sample order<select name="order_id">'+Object.entries(state.orders).map(([key,o])=>'<option value="'+key+'">'+key+' · '+esc(o[0])+' · '+esc(o[2])+'</option>').join('')+'</select></label>'+
    '<label>Complaint<textarea name="message" rows="3" required minlength="3" maxlength="800">My order hasn’t arrived. Can you check the delivery date?</textarea></label>'+
    '<label>Simulate a failure<select name="fault"><option value="none">None</option><option value="timeout">Lost confirmation · automatic retry</option><option value="outage">Logistics outage · manual recovery</option></select></label>'+
    '<small>Use fictional data. Actions require approval. Orders outside the workflow condition will be skipped.</small>'+
    '<div id="dialog-error" role="alert" class="error"></div><button class="primary">Create run</button></form>';
  const f=$('create');
  f.dataset.event=crypto.randomUUID();
  f.elements.workflow_id.onchange=()=>{
    const notify=state.workflows.find(w=>w.id===Number(f.elements.workflow_id.value)).steps.includes('notify');
    f.elements.fault.options[2].disabled=!notify;
    if(!notify&&f.elements.fault.value==='outage')f.elements.fault.value='none';
  };
  f.elements.workflow_id.onchange();
  $('modal').showModal();
}
function jump(id){
  current=Number(id);filter=query='';tab='Overview';
  if(page==='runs')render();else location.hash='runs';
}
async function guard(btn,fn){
  if(busy)return;
  busy=true;btn.disabled=true;
  try{await fn()}catch(error){showError(error)}finally{busy=false;btn.disabled=false}
}
document.addEventListener('click',event=>{
  const btn=event.target.closest('[data-act]');
  if(!btn)return;
  const {act,id}=btn.dataset;
  if(busy)return;
  switch(act){
    case 'slack':{
      const run=state.runs.find(r=>r.id===Number(id));
      if(confirm('Send this real message to the Slack channel configured on this computer?\n\n'+run.outputs.notify)){
        guard(btn,async()=>{
          try {await api('slack/'+id,{confirm:true});toast('Alert exported to Slack')}
          finally {await refresh()}
        });
      }
      break;
    }
    case 'select':
      current=Number(id);tab='Overview';listRuns();
      if(innerWidth<=820)$('detail').scrollIntoView({block:'start'});
      break;
    case 'tab':tab=id;detail();break;
    case 'new':newRun(id);break;
    case 'close':$('modal').close();break;
    case 'builder':builder();break;
    case 'cancel':render();break;
    case 'jump':jump(id);break;
    case 'openOutbox':location.hash='inbox';break;
    case 'refresh':guard(btn,refresh);break;
    case 'download':{
      const a=document.createElement('a');
      a.href=URL.createObjectURL(new Blob([JSON.stringify(state.deliveries,null,2)],{type:'application/json'}));
      a.download='connectflow-outbox.json';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),2000);break;
    }
    case 'approve':case 'decline':case 'retry':
      guard(btn,async()=>{
        const result=await api('runs/'+current+'/'+act,{});
        filter='';tab='Activity log';
        await refresh();
        toast('Run #'+result.id+' · '+statuses[result.status]);
      });
  }
});
document.addEventListener('submit',event=>{
  event.preventDefault();
  const form=event.target, fields=new FormData(form), data=Object.fromEntries(fields);
  guard(form.querySelector('button'),async()=>{
    if(form.id==='create'){
      const run=await api('runs',{...data,event_id:form.dataset.event,workflow_id:Number(data.workflow_id)});
      $('modal').close();
      state=await api('state');jump(run.id);
      toast(run.status==='skipped'?'Order did not match the workflow condition.':'Ready for review');
    }else if(form.id==='prompt'){
      const target=$('save');
      if(!target)return;
      target.querySelectorAll('input[type=checkbox]').forEach(el=>el.checked=false);
      draftSource='Manual';
      $('source').textContent='Generating…';
      let p;
      try {p=await api('preview',data)}
      catch(error){
        if($('save')===target)$('source').textContent='No proposal';
        throw error;
      }
      if($('save')!==target)return;
      $('save').elements.condition.value=p.condition;
      $('save').querySelectorAll('input[type=checkbox]').forEach(el=>el.checked=p.steps.includes(el.value));
      draftSource=p.source;$('source').textContent=p.source;
      toast('Proposal ready. Check the condition and actions.');
    }else if(form.id==='save'){
      const steps=fields.getAll('steps');
      if(!steps.length)throw Error('Select at least one action.');
      await api('workflows',{...data,steps,source:draftSource});
      await refresh();toast('Workflow saved');
    }
  });
});
window.addEventListener('hashchange',()=>{if(state)render()});
refresh().catch(err=>{$('main').textContent='Unable to load ConnectFlow. '+err.message});
