"""Validate Groq proposals against mocked responses."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx
from fastapi.testclient import TestClient
from app import create_app
from app import create_app as original
from groq_planner import ENDPOINT


class PlannerChecks(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.data = Path(tmp.name)
        url = 'http://127.0.0.1:8765'
        self.old = TestClient(original(self.data),base_url=url)
        self.client = TestClient(create_app(self.data,groq_key='test-secret'),base_url=url)
        self.addCleanup(self.old.close)
        self.addCleanup(self.client.close)
        mock = patch('groq_planner.httpx.post')
        self.post = mock.start()
        self.addCleanup(mock.stop)
        self.prompt = 'If a parcel is late, open a case and draft a reply. Do not alert logistics.'

    def preview(self, status=200, **overrides):
        model = dict(supported=True, condition='delayed',ticket=True, notify=False,draft=True)
        content = json.dumps(model | overrides)
        self.post.return_value = httpx.Response(status,request=httpx.Request('POST',ENDPOINT),
            json={'choices':[{'message':{'content':content}}]})
        return self.client.post('/api/v1/preview',json={'prompt':self.prompt})

    def test_proposal(self):
        plan = self.preview().json()
        self.assertEqual(plan['steps'],['ticket','draft'])
        self.assertIn('Groq AI',plan['source'])
        self.assertEqual(self.post.call_args.args[0],ENDPOINT)
        payload = self.post.call_args.kwargs['json']
        self.assertNotIn('Mira Shah',str(payload))
        self.assertTrue(payload['response_format']['json_schema']['strict'])
        self.assertEqual(payload['messages'][-1]['content'],self.prompt)

    def test_preserves_history_and_rollback(self):
        before = self.old.get('/api/v1/state').json()
        after = self.client.get('/api/v1/state').json()
        self.assertEqual(before['runs'],after['runs'])
        self.assertEqual(before['deliveries'],after['deliveries'])
        plan = self.preview().json()
        self.client.post('/api/v1/workflows',json=plan | {'name':'AI test'}).raise_for_status()
        self.assertEqual(self.old.get('/api/v1/state').json()['workflows'][-1]['name'],'AI test')

    def test_ui(self):
        self.assertIn('Groq AI planner',self.client.get('/web/app.js').text)
        self.assertNotIn('test-secret',self.client.get('/api/v1/state').text)
        self.post.assert_not_called()

    def test_refusal(self):
        self.assertEqual(self.preview(supported=False).status_code,422)
        self.assertEqual(self.preview(extra='execute').status_code,502)

    def test_no_fallback(self):
        for status in (403,429,500):
            response = self.preview(status)
            self.assertEqual(response.status_code,status if status!=500 else 502)
            self.assertNotIn('test-secret',response.text)
            self.assertNotIn('steps',response.json())

    def test_network_error(self):
        self.post.side_effect = httpx.ReadTimeout('timeout')
        self.assertEqual(self.preview().status_code,502)

    def test_local_limit(self):
        for _ in range(8):
            self.assertEqual(self.preview().status_code,200)
        self.assertEqual(self.preview().status_code,429)
        self.assertEqual(self.post.call_count,8)


if __name__ == '__main__':
    unittest.main()
