"""ConnectFlow local operator console. Bind only to the loopback interface."""
import os
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware

from connectors import ORDERS
from groq_planner import GroqPlanner
from engine import Engine
from planner import Plan, suggest
from publish import endpoint, publish

ROOT = Path(__file__).resolve().parent
PREFIX = '/api/v1'


class Input(BaseModel):
    model_config = ConfigDict(extra='forbid',str_strip_whitespace=True)


class Complaint(Input):
    event_id: str = Field(pattern=r'^[a-zA-Z0-9_.-]{1,80}$')
    order_id: str = Field(pattern=r'^CF-[0-9]{4}$')
    message: str = Field(min_length=3,max_length=800)
    workflow_id: int = Field(default=1,gt=0)
    fault: Literal['none','timeout','outage'] = 'none'


class Confirmation(Input):
    confirm: Literal[True]


class Prompt(Input):
    prompt: str = Field(min_length=3,max_length=500)


class Workflow(Plan):
    name: str = Field(min_length=2,max_length=55)
    source: str = Field(default='Manual',max_length=80)


def create_app(folder: Path | None = None, seed: bool = True, *, groq_key: str = ""):
    groq = GroqPlanner(groq_key) if groq_key else None
    app = FastAPI(title='ConnectFlow',version='1.0',docs_url=None,redoc_url=None)
    engine = Engine(folder or ROOT/'data', seed)
    app.add_middleware(TrustedHostMiddleware,allowed_hosts=['localhost','127.0.0.1'])

    @app.middleware('http')
    async def local_only(request: Request, call_next):
        if request.method=='POST':
            if request.headers.get('origin') not in (None, 'http://'+request.headers.get('host','')):
                return JSONResponse({'detail':'Foreign origin rejected'},403)
            if request.headers.get('content-type','').split(';')[0]!='application/json':
                return JSONResponse({'detail':'Expected JSON body'},415)
            if not request.headers.get('content-length','').isdigit() or int(request.headers['content-length'])>16000:
                return JSONResponse({'detail':'Send JSON up to 16 KB with Content-Length'},413)
        result = await call_next(request)
        result.headers['Cache-Control']='no-store'
        result.headers['X-Content-Type-Options']='nosniff'
        result.headers['Content-Security-Policy']=("default-src 'self'; object-src 'none'; base-uri 'none'; "
                                                   "frame-ancestors 'none'; form-action 'self'")
        return result

    @app.get('/',include_in_schema=False)
    def index():
        return FileResponse(ROOT/'web/index.html')

    @app.get('/health')
    def health():
        return {'status':'ok','app':'ConnectFlow'}

    @app.get(PREFIX+'/state')
    def dashboard():
        return engine.state() | {'orders':ORDERS,'ai':bool(groq or os.getenv('CONNECTFLOW_OPENAI_API_KEY')), 'groq':bool(groq), 'slack':bool(endpoint())}

    @app.post(PREFIX+'/slack/{key}')
    def export_alert(key: int, confirmation: Confirmation):
        return publish(engine, key)

    @app.post(PREFIX+'/preview')
    def preview(user: Prompt):
        return groq.suggest(user.prompt) if groq else suggest(user.prompt)

    @app.post(PREFIX+'/workflows',status_code=201)
    def workflow(plan: Workflow):
        return engine.add(plan.model_dump(exclude={'source'}))

    @app.post(PREFIX+'/runs')
    def intake(event: Complaint):
        return engine.submit(event.model_dump())

    @app.post(PREFIX+'/runs/{key}/{action}')
    def decision(key: int, action: Literal['approve','decline','retry'], body: Input):
        return engine.transition(key,action)

    @app.get(PREFIX+'/runs/{key}')
    def run_detail(key: int):
        with engine.transaction() as db:
            row = db.execute('SELECT data FROM runs WHERE id=?',(key,)).fetchone()
            if not row:
                raise HTTPException(404,'Run not found')
            import json
            return json.loads(row[0])

    app.mount('/web',StaticFiles(directory=ROOT/'web'))
    return app
