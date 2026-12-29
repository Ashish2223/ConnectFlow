import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from app import create_app
from planner import parse_rules, suggest


class FlowTests(unittest.TestCase):
    def setUp(self):
        env = patch.dict("os.environ", {"CONNECTFLOW_OPENAI_API_KEY": ""})
        env.start()
        self.addCleanup(env.stop)
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.app = create_app(Path(self.temp.name), seed=False)
        self.http = TestClient(self.app, base_url="http://127.0.0.1:8765")
        self.addCleanup(self.http.close)
        self.event = dict(event_id="shop-173", order_id="CF-1042",
                          message="My parcel was due yesterday. Where is it?")
        self.path = "/api/v1/runs"

    def submit(self, **changes):
        return self.http.post(self.path, json=self.event | changes)

    def act(self, run, action):
        return self.http.post(f"{self.path}/{run['id']}/{action}", json={})

    def state(self):
        return self.http.get("/api/v1/state").json()

    def test_approval(self):
        r = self.submit().json()
        self.assertEqual(r['status'], 'review')
        self.assertEqual(self.state()['deliveries'], [])
        self.assertEqual(self.act(r,'approve').json()['status'], 'done')
        self.assertEqual(len(self.state()['deliveries']), 3)
        self.assertEqual(self.act(r,'approve').status_code,409)

    def test_decline(self):
        r = self.submit().json()
        self.assertEqual(self.act(r,'decline').json()['status'],'declined')
        self.assertEqual(self.act(r,'retry').status_code,409)
        self.assertFalse(self.state()['deliveries'])

    def test_duplicate_inbound(self):
        with ThreadPoolExecutor(max_workers=4) as pool:
            ids = list(pool.map(lambda _: self.submit().json()['id'],range(4)))
        self.assertEqual(len(set(ids)),1)
        self.assertEqual(self.submit(message='A different request').status_code,409)

    def test_concurrent_approval(self):
        r = self.submit().json()
        with ThreadPoolExecutor(max_workers=2) as pool:
            codes = list(pool.map(lambda _: self.act(r,'approve').status_code,range(2)))
        self.assertEqual(sorted(codes),[200,409])
        self.assertEqual(len(self.state()['deliveries']),3)

    def test_lost_ack(self):
        r = self.submit(fault='timeout').json()
        approved = self.act(r,'approve').json()
        self.assertEqual(approved['status'],'done')
        self.assertIn('retry',str(approved['log']).lower())
        self.assertEqual(len(self.state()['deliveries']),3)

    def test_outage(self):
        r = self.submit(fault='outage').json()
        self.assertEqual(self.act(r,'approve').json()['status'],'failed')
        self.assertEqual(len(self.state()['deliveries']),1)
        self.assertEqual(self.act(r,'retry').json()['status'],'done')
        self.assertEqual(len(self.state()['deliveries']),3)

    def test_invalid_order_and_message(self):
        self.assertEqual(self.submit(order_id='CF-9999').status_code,404)
        self.assertEqual(self.submit(message=' ').status_code,422)
        self.assertEqual(self.submit(event_id='bad/slash').status_code,422)

    def test_workflow(self):
        p = self.http.post('/api/v1/preview',json={'prompt':'For all orders create a ticket and draft a reply.'}).json()
        self.assertEqual(p['steps'],['ticket','draft'])
        saved = self.http.post('/api/v1/workflows',json=p | {'name':'Order help'})
        self.assertEqual(saved.status_code,201)
        r = self.submit(workflow_id=saved.json()['id']).json()
        self.act(r,'approve')
        self.assertEqual(len(self.state()['deliveries']),2)

    def test_delayed_filter(self):
        r=self.submit(order_id="CF-1043").json()
        self.assertEqual(r['status'],'skipped')
        self.assertEqual(self.act(r,'approve').status_code,409)

    def test_bad_plan(self):
        self.assertEqual(self.http.post('/api/v1/preview',json={'prompt':'Refund all orders'}).status_code,422)
        self.assertEqual(self.http.post('/api/v1/workflows',json={'name':'oops','steps':['shell'],'condition':'all'}).status_code,422)

    def test_origin(self):
        self.assertEqual(self.http.post(self.path,json=self.event,headers={'Origin':'https://example.org'}).status_code,403)

    def test_planner(self):
        self.assertEqual(parse_rules('When an order is late, notify logistics')['condition'],'delayed')
        with patch.dict('os.environ',{'CONNECTFLOW_OPENAI_API_KEY':'dummy'}), patch('planner.cloud',side_effect=TimeoutError):
            self.assertEqual(suggest('Create a ticket')['steps'],['ticket'])
