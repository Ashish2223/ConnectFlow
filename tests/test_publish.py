import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx
from fastapi.testclient import TestClient
from app import create_app


class PublishTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.client = TestClient(create_app(Path(temp.name)), base_url="http://localhost")
        self.addCleanup(self.client.close)
        self.env = patch.dict(os.environ, {'CONNECTFLOW_SLACK_URL':'https://hooks.slack.com/services/T/B/test'})
        self.env.start()
        self.addCleanup(self.env.stop)
        self.url = '/api/v1/slack/'

    def test_no_automatic_post(self):
        with patch('httpx.post') as mock:
            self.client.post('/api/v1/runs/7/approve',json={})
            mock.assert_not_called()

    def test_no_unapproved_send(self):
        with patch('httpx.post') as mock:
            self.assertEqual(self.client.post(self.url+'7',json={'confirm':True}).status_code,409)
            self.assertEqual(self.client.post(self.url+'3',json={}).status_code,422)
            mock.assert_not_called()

    def test_no_duplicates(self):
        with patch('httpx.post',return_value=httpx.Response(200,text='ok')) as mock:
            self.assertEqual(self.client.post(self.url+'3',json={'confirm':True}).status_code,200)
            self.assertEqual(self.client.post(self.url+'3',json={'confirm':True}).status_code,409)
            self.assertEqual(mock.call_count,1)
            self.assertNotIn('Sara', mock.call_args.kwargs['json']['text'])

    def test_uncertain(self):
        with patch('httpx.post',side_effect=httpx.ConnectTimeout('unavailable')) as mock:
            self.assertEqual(self.client.post(self.url+'3',json={'confirm':True}).status_code,502)
            self.assertEqual(self.client.post(self.url+'3',json={'confirm':True}).status_code,409)
            self.assertEqual(mock.call_count,1)

    def test_invalid_endpoint(self):
        os.environ['CONNECTFLOW_SLACK_URL']='https://invalid.example/services/T/B/test'
        with patch('httpx.post') as mock:
            self.assertEqual(self.client.post(self.url+'3',json={'confirm':True}).status_code,503)
            mock.assert_not_called()
