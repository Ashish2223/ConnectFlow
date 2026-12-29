"""Single-host workflow journal with durable approvals and resumable actions."""
import json
import sqlite3
import time
from contextlib import contextmanager, closing
from datetime import datetime, timezone
from pathlib import Path

from fastapi import HTTPException
from connectors import Sandbox

DEFAULTS = [
    dict(name='Delivery recovery',condition='delayed',steps=['ticket','notify','draft']),
    dict(name='Order follow-up',condition='all',steps=['ticket','draft']),
    dict(name='Logistics alert',condition='delayed',steps=['notify'])
]
LABELS = {'ticket':'Support ticket','notify':'Logistics alert','draft':'Reply draft'}


def log(run: dict, message: str):
    run['log'].append({'time':datetime.now(timezone.utc).isoformat(timespec='milliseconds'),'message':message})


def products(event: dict, order: dict) -> dict:
    key = event['order_id']
    summary = f"{key} · {order['product']} · {order['state']}"
    estimate = order['eta']
    sorry = 'Sorry for the delay. ' if order['state']=='Delayed' else ''
    return {'ticket':f"{summary}\n{event['message']}",
            'notify':f"#logistics · Please check {key}. {order['state']}. Current estimate is {estimate}.",
            'draft':f"Hi {order['name'].split()[0]}, {sorry}Your {order['product'].lower()} is expected on {estimate}. We’ll keep you updated about order {key}."}


class Engine:
    def __init__(self, folder: Path, seed: bool):
        folder.mkdir(parents=True, exist_ok=True)
        self.path = folder/'workflow.db'
        self.sandbox = Sandbox(folder/'sandbox.db')
        with self.transaction() as db:
            db.execute("CREATE TABLE IF NOT EXISTS workflows(id INTEGER PRIMARY KEY, data TEXT)")
            db.execute("CREATE TABLE IF NOT EXISTS runs(id INTEGER PRIMARY KEY, event TEXT UNIQUE, data TEXT)")
            fresh = not db.execute('SELECT 1 FROM workflows').fetchone()
            if fresh:
                db.executemany('INSERT INTO workflows(data) VALUES (?)',[(json.dumps(w),) for w in DEFAULTS])
        if seed and fresh:
            self.examples()

    @contextmanager
    def transaction(self):
        # Serialize transitions, including approval. Local connectors only in this lock.
        with closing(sqlite3.connect(self.path,timeout=10)) as db, db:
            db.execute('BEGIN IMMEDIATE')
            yield db

    def add(self, workflow):
        with self.transaction() as db:
            key = db.execute("INSERT INTO workflows(data) VALUES (?)",(json.dumps(workflow),)).lastrowid
            return workflow | {'id':key}

    def state(self):
        with self.transaction() as db:
            flows = [json.loads(x) | {'id':k} for k,x in db.execute('SELECT id,data FROM workflows ORDER BY id')]
            runs = [json.loads(x[0]) for x in db.execute('SELECT data FROM runs ORDER BY id DESC LIMIT 200')]
            return dict(workflows=flows,runs=runs,deliveries=self.sandbox.deliveries())

    def submit(self, event: dict):
        with self.transaction() as db:
            row = db.execute('SELECT data FROM runs WHERE event=?',(event['event_id'],)).fetchone()
            if row:
                existing = json.loads(row[0])
                if existing['event'] != event:
                    raise HTTPException(409,'Event ID already used for a different complaint.')
                return existing
            row = db.execute('SELECT data FROM workflows WHERE id=?',(event['workflow_id'],)).fetchone()
            if not row:
                raise HTTPException(404,'Unknown workflow')
            flow = json.loads(row[0])
            order = self.sandbox.call('GET','/orders/'+event['order_id'])
            key = db.execute('INSERT INTO runs(event) VALUES (?)',(event['event_id'],)).lastrowid
            run = dict(id=key,event=event,order=order,workflow=flow,log=[],status='review',
                       receipts={},outputs=products(event,order))
            log(run,'Complaint received')
            log(run,'Order lookup · '+order['state'])
            if flow['condition']=='delayed' and order['state']!='Delayed':
                run['status']='skipped'
                log(run,'Condition did not match · no actions taken')
            else:
                log(run,'Waiting for operator approval')
            self.save(db,run)
            return run

    @staticmethod
    def save(db, run):
        db.execute('UPDATE runs SET data=? WHERE id=?',(json.dumps(run),run['id']))

    def transition(self, key, action):
        with self.transaction() as db:
            row = db.execute('SELECT data FROM runs WHERE id=?',(key,)).fetchone()
            if not row:
                raise HTTPException(404,'Run not found')
            run = json.loads(row[0])
            expected = 'failed' if action=='retry' else 'review'
            if run['status']!=expected:
                raise HTTPException(409,'Run state has changed. Refresh the queue.')
            if action=='decline':
                run['status']='declined'
                log(run,'Operator declined · no actions taken')
            else:
                log(run,'Operator approved' if action=='approve' else 'Operator resumed run')
                self.execute(run,action=='retry')
            self.save(db,run)
            return run

    def execute(self, run, resumed):
        for step in run['workflow']['steps']:
            if step in run['receipts']:
                continue
            fault = 'none' if resumed else run['event']['fault']
            for attempt in range(1,4):
                simulated = 'none'
                if fault=='timeout' and attempt==1 and not run['receipts']:
                    simulated = 'timeout'
                if fault=='outage' and step=='notify':
                    simulated = 'outage'
                try:
                    result = self.sandbox.call('POST','/deliveries',json={
                        'run':run['id'],'step':step,'body':run['outputs'][step],'fault':simulated})
                    run['receipts'][step] = result['receipt']
                    log(run,LABELS[step]+' saved · '+result['receipt'])
                    break
                except HTTPException as exc:
                    log(run,f"{LABELS[step]} · HTTP {exc.status_code} · {exc.detail}")
                    if attempt==3 or exc.status_code<500:
                        run['status']='failed'
                        log(run,'Paused · retry available')
                        return
                    log(run,f'Automatic retry {attempt} of 2')
                    time.sleep(0.05 * 2**(attempt-1))
        run['status']='done'
        log(run,'Workflow completed')

    def examples(self):
        samples = [
            (1048,'Can you check when the charger will arrive?',2,'none',True),
            (1043,'Could you check the tracking status?',1,'none',False),
            (1047,'I need the backpack before my trip.',3,'none',True),
            (1046,'My parcel is two days late. Please follow up.',1,'outage',True),
            (1045,'My laptop stand is still missing.',1,'timeout',True),
            (1044,'Can someone check the revised arrival date?',2,'none',False),
            (1042,'My headphones were supposed to arrive yesterday. The tracking page hasn’t changed. Can you check with the courier?',1,'none',False)]
        for num,msg,flow,fault,execute in samples:
            run = self.submit(dict(order_id=f'CF-{num}',message=msg,workflow_id=flow,
                                   fault=fault,event_id=f'sample-{num}'))
            if execute:
                self.transition(run['id'],'approve')
