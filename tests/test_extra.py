import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx
from fastapi.testclient import TestClient
from app import create_app
from planner import suggest


class ExtraTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.client = TestClient(create_app(self.folder),base_url='http://localhost')
        self.addCleanup(self.client.close)

    def test_files_and_schema(self):
        for url in ['/', '/web/style.css', '/web/app.js','/web/logo.svg', '/openapi.json', '/health']:
            response = self.client.get(url)
            self.assertEqual(response.status_code,200,url)
            self.assertIn('frame-ancestors',response.headers['content-security-policy'])
        self.assertEqual(self.client.get('/data/workflow.db').status_code,404)

    def test_restart(self):
        first=self.client.post('/api/v1/runs/7/approve',json={}).json()
        with TestClient(create_app(self.folder),base_url='http://localhost') as again:
            self.assertEqual(again.get('/api/v1/runs/7').json(),first)
            self.assertEqual(len(again.get('/api/v1/state').json()['runs']),7)
            self.assertEqual(again.get('/api/v1/runs/99').status_code,404)

    def test_content_type_and_body_limit(self):
        path='/api/v1/runs'
        self.assertEqual(self.client.post(path,content='x').status_code,415)
        self.assertEqual(self.client.post(path,json={'text':'a'*17000}).status_code,413)

    def test_ai_request_and_invalid_model_output(self):
        with patch.dict('os.environ',{'CONNECTFLOW_OPENAI_API_KEY':'dummy'}), patch('planner.httpx.post') as post:
            def mocked(text):
                return httpx.Response(200,request=httpx.Request('POST','https://example.org'),
                                      json={'choices':[{'message':{'content':text}}]})
            post.return_value=mocked('{"steps":["notify","ticket"],"condition":"delayed"}')
            self.assertEqual(suggest('ticket then alert')['steps'],['ticket','notify'])
            post.return_value=mocked('{"steps":["delete"],"condition":"all"}')
            self.assertEqual(suggest('Create a ticket')['steps'],['ticket'])

    def test_duplicate_steps_rejected(self):
        result=self.client.post('/api/v1/workflows',json={'name':'Duplicates',
            'steps':['ticket','ticket'],'condition':'all'})
        self.assertEqual(result.status_code,422)
