"""Build an optional standalone, in-memory UI demo using synthetic records."""
import base64
import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from connectors import ORDERS
from engine import Engine


def build(destination: Path):
    with TemporaryDirectory() as tmp:
        state = Engine(Path(tmp), seed=True).state() | dict(orders=ORDERS, ai=False, slack=False)
    def read(name):
        return Path(name).read_text(encoding='utf-8')
    page = read('web/index.html')
    icon = 'data:image/svg+xml;base64,' + base64.b64encode(Path('web/logo.svg').read_bytes()).decode()
    page = page.replace('/web/logo.svg',icon).replace('Local sandbox','Offline demo')
    page = page.replace('<link rel="stylesheet" href="/web/style.css">','<style>'+read('web/style.css')+'</style>')
    page = page.replace('<script defer src="/web/app.js"></script>','')
    script = read('web/app.js')
    local = read('docs/demo.js').replace('__SEED__',json.dumps(state).replace('<',r'\u003c'))
    script = script[:script.index('async function api(')]+local+script[script.index('function toast('):]
    script = script.replace('crypto.randomUUID()',"'demo-'+Date.now()")
    script = script.replace('Review customer requests and follow every action across your systems.',
                            'Offline simulation · Refresh the page to restore sample data.')
    script = script.replace('Run start-connected.bat to enable Groq planning.', 'AI planning is available in the Python edition.')
    script = script[:script.index('function showConnectors()')]+"""
function showConnectors(){
  $('main').innerHTML=heading('Integrations','The offline demo uses in-memory data.')+
    '<section class="panel card"><h2>Offline simulation</h2><p>Order lookup, support tickets, team alerts and reply drafts are simulated locally. Refresh to restore the seven sample runs. No requests are sent.</p><p>The Python edition includes a webhook API, persistent storage, optional AI planning and manual Slack export.</p></section>';
}
""" + script[script.index('function showOutbox()'):]
    assert 'fetch(' not in script and '</script>' not in script
    page = page.replace('</body>','<script>'+script+'</script></body>')
    destination.write_text(page,encoding='utf-8')


if __name__=='__main__':
    build(Path(sys.argv[1] if len(sys.argv)>1 else 'ConnectFlow-Demo.html'))
