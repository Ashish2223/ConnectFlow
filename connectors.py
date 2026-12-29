"""A separate sandbox API and database simulate three external systems."""
import asyncio
import sqlite3
from contextlib import closing
from pathlib import Path
from typing import Literal

import httpx
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

ORDERS = {
    'CF-1042': ('Mira Shah','Wireless headphones','Delayed','3 Jan'),
    'CF-1043': ('Kabir Singh','Desk lamp','In transit','2 Jan'),
    'CF-1044': ('Rohan Mehta','USB-C hub','Delayed','4 Jan'),
    'CF-1045': ('Isha Rao','Laptop stand','Delayed','2 Jan'),
    'CF-1046': ('Neil Das','Mechanical keyboard','Delayed','5 Jan'),
    'CF-1047': ('Sara Joshi','Travel backpack','Delayed','4 Jan'),
    'CF-1048': ('Aarav Patil','Portable charger','Delayed','3 Jan'),
}


class Delivery(BaseModel):
    run: int
    step: Literal['ticket','notify','draft']
    body: str = Field(max_length=1800)
    fault: Literal['none','timeout','outage'] = 'none'


class Sandbox:
    def __init__(self, path: Path):
        self.path = path
        self.api = FastAPI()
        with closing(sqlite3.connect(path)) as db:
            db.execute("""CREATE TABLE IF NOT EXISTS inbox(
                id INTEGER PRIMARY KEY,run INTEGER,step TEXT,body TEXT,
                UNIQUE(run,step))""")

        @self.api.get('/orders/{key}')
        async def lookup(key: str):
            if key not in ORDERS:
                raise HTTPException(404,'Order not in sandbox')
            return dict(zip(('name','product','state','eta'),ORDERS[key]))

        @self.api.post('/deliveries')
        async def deliver(item: Delivery):
            if item.fault == 'outage':
                raise HTTPException(503,'Connector offline')
            with closing(sqlite3.connect(path)) as db, db:
                db.execute('INSERT OR IGNORE INTO inbox(run,step,body) VALUES (?,?,?)',
                           (item.run,item.step,item.body))
                number, body = db.execute('SELECT id,body FROM inbox WHERE run=? AND step=?',
                                          (item.run,item.step)).fetchone()
                if body != item.body:
                    raise HTTPException(409,'Conflicting payload')
            if item.fault == 'timeout':
                raise HTTPException(504,'Acknowledgement lost after commit')
            return {'receipt':f'RC-{number:04d}'}

    async def _call(self, method: str, path: str, **kwargs):
        transport = httpx.ASGITransport(app=self.api)
        async with httpx.AsyncClient(transport=transport,base_url="http://sandbox") as client:
            response = await client.request(method,path,**kwargs)
            if response.is_error:
                raise HTTPException(response.status_code,response.json()['detail'])
            return response.json()

    def call(self, method, path, **kwargs):
        return asyncio.run(self._call(method,path,**kwargs))

    def deliveries(self):
        with closing(sqlite3.connect(self.path)) as db:
            db.row_factory = sqlite3.Row
            return [dict(row) for row in db.execute('SELECT * FROM inbox ORDER BY id DESC LIMIT 600')]
