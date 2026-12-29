"""Validate combined provider setup without contacting either service."""
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import httpx
from fastapi.testclient import TestClient
from app import create_app
from run import read_connections


class ConnectedTests(unittest.TestCase):
    @patch.dict(os.environ, {}, clear=False)
    @patch('run.sys.stdin.isatty',return_value=True)
    def test_combined(self, _):
        hook='https://hooks.slack.com/services/T/B/mock'
        with patch('getpass.getpass',side_effect=[hook,'gsk_example']):
            key=read_connections()
        with tempfile.TemporaryDirectory() as path, patch('httpx.post') as post:
            app=create_app(Path(path),groq_key=key)
            with TestClient(app,base_url='http://localhost') as client:
                data=client.get('/api/v1/state').json()
                self.assertTrue(data['groq'] and data['slack'])
                self.assertNotIn(hook,str(data))
                self.assertNotIn(key,str(data))
                client.post('/api/v1/runs/7/approve',json={}).raise_for_status()
                post.assert_not_called()
                post.return_value=httpx.Response(200,text='ok')
                client.post('/api/v1/slack/7',json={'confirm':True}).raise_for_status()
                self.assertEqual(post.call_count,1)
                self.assertEqual(post.call_args.args[0],hook)

    @patch.dict(os.environ, {}, clear=False)
    @patch('run.sys.stdin.isatty',return_value=True)
    def test_skip_both(self, _):
        with patch('getpass.getpass',side_effect=['','']):
            self.assertEqual(read_connections(),'')
            self.assertNotIn('CONNECTFLOW_SLACK_URL',os.environ)
