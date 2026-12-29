// Browser-only demo adapter. Runs and receipts live only in this page.
const snapshot = __SEED__;
function reject(reason){throw new Error(reason)}
function record(run,message){run.log.push({time:new Date().toISOString(),message})}
async function api(path, body){
  if(path==='state') return snapshot;
  if(path==='preview'){
    const text=body.prompt.toLowerCase();
    const steps=[];
    if(/ticket|case|helpdesk/.test(text))steps.push('ticket');
    if(/notify|alert|ping|slack|inform|notification/.test(text))steps.push('notify');
    if(/reply|respond|response|draft/.test(text))steps.push('draft');
    if(!steps.length||/\b(no|never|not|delete|cancel|refund|without|except|skip|don.t)\b/.test(text))
      reject('Try “For delayed orders, create a ticket and notify logistics.”');
    return {steps,condition:/delay|late|overdue/.test(text)?'delayed':'all',source:'Local rules'};
  }
  if(path==='workflows'){
    if(body.name.trim().length<2)reject('Please enter a name.');
    snapshot.workflows.push({...body,id:snapshot.workflows.length+1});
    return;
  }
  if(path==='runs'){
    if(body.message.trim().length<3)reject('Please enter a complaint.');
    const workflow=snapshot.workflows.find(w=>w.id===(body.workflow_id||1));
    const [name,product,state,eta]=snapshot.orders[body.order_id];
    const run={event:body,workflow,id:snapshot.runs[0].id+1,order:{name,product,state,eta},receipts:{},log:[],
      status:workflow.condition==='delayed'&&state!=='Delayed'?'skipped':'review',
      outputs:{ticket:body.order_id+' · '+product+' · '+state+'\n'+body.message,
        notify:'#logistics · Please check '+body.order_id+'. '+state+'. Current estimate is '+eta+'.',
        draft:'Hi '+name.split(' ')[0]+', your '+product.toLowerCase()+' is expected on '+eta+'.'}};
    record(run,'Complaint received');record(run,'Order lookup · '+state);
    record(run,run.status==='review'?'Waiting for operator approval':'Condition did not match · no actions taken');
    snapshot.runs.unshift(run);
    return run;
  }
  const [,id,action]=path.split('/');
  const run=snapshot.runs.find(r=>r.id===Number(id));
  if(!run||run.status!==(action==='retry'?'failed':'review'))reject('Action unavailable.');
  if(action==='decline'){run.status='declined';record(run,'Operator declined');return run}
  record(run,action==='retry'?'Operator resumed run':'Operator approved');
  for(const step of run.workflow.steps){
    if(run.receipts[step])continue;
    if(step==='notify'&&run.event.fault==='outage'&&action!=='retry'){
      record(run,'Simulated HTTP 503 · automatic retries exhausted');
      record(run,'Paused · retry available');run.status='failed';return run;
    }
    const receipt=snapshot.deliveries.length+1;
    snapshot.deliveries.unshift({id:receipt,step,run:run.id,body:run.outputs[step]});
    if(run.event.fault==='timeout'&&!Object.keys(run.receipts).length)
      record(run,'Simulated lost confirmation · automatic retry reused the receipt');
    run.receipts[step]='RC-'+String(receipt).padStart(4,'0');
    record(run,actions[step]+' · '+run.receipts[step]);
  }
  run.status='done';record(run,'Workflow completed');return run;
}
