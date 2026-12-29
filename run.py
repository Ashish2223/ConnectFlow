import argparse
import getpass
import warnings
import os
import sys
from publish import endpoint
import threading
import time
import webbrowser

import httpx
import uvicorn

from app import create_app


def launch_browser(url):
    for _ in range(30):
        time.sleep(0.3)
        try:
            if httpx.get(url+'/health',trust_env=False,timeout=1).json().get('app')=='ConnectFlow':
                webbrowser.open(url)
                return
        except (httpx.HTTPError,ValueError,AttributeError):
            pass


def read_connections():
    if not sys.stdin.isatty():
        sys.exit("Please use an interactive terminal.")
    print("Optional connections. Press Enter to skip either one. Input is hidden.")
    with warnings.catch_warnings():
        warnings.simplefilter("error", getpass.GetPassWarning)
        webhook = getpass.getpass("Slack incoming webhook URL: ").strip()
        key = getpass.getpass("Groq API key: ").strip()
    os.environ.pop("CONNECTFLOW_OPENAI_API_KEY", None)
    os.environ.pop("CONNECTFLOW_SLACK_URL", None)
    if webhook:
        os.environ["CONNECTFLOW_SLACK_URL"] = webhook
        if not endpoint() or not webhook.isascii():
            sys.exit("Expected a Slack incoming webhook URL. Please restart.")
    if key and (not key.startswith("gsk_") or not key.isascii() or not key.isprintable() or " " in key):
        sys.exit("Invalid Groq key format. Please restart.")
    return key


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--port',type=int,default=8765)
    parser.add_argument('--no-browser',action='store_true')
    parser.add_argument('--connected',action='store_true')
    args = parser.parse_args()
    app = create_app(groq_key=read_connections() if args.connected else '')
    url = f'http://127.0.0.1:{args.port}'
    print(f'ConnectFlow is starting at {url}. Press Ctrl+C to stop.')
    if not args.no_browser and not args.connected and not os.getenv('CONNECTFLOW_SLACK_URL') and not os.getenv('CONNECTFLOW_OPENAI_API_KEY'):
        threading.Thread(target=launch_browser,args=(url,),daemon=True).start()
    uvicorn.run(app,host='127.0.0.1',port=args.port,proxy_headers=False,access_log=False)
