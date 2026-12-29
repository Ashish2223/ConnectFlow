"""Optional, operator-initiated Slack export for an already approved alert."""
import json
import os
import re

import httpx
from fastapi import HTTPException

from engine import Engine, log


def endpoint() -> str:
    url = os.getenv("CONNECTFLOW_SLACK_URL", "")
    if re.fullmatch(r"https://hooks\.slack\.com/services/[\w-]+/[\w-]+/[\w-]+", url):
        return url
    return ""


def publish(engine: Engine, key: int) -> dict:
    url = endpoint()
    if not url:
        raise HTTPException(503, "Slack export is not configured.")
    # Commit a reservation before making a non-idempotent external request.
    with engine.transaction() as db:
        row = db.execute("SELECT data FROM runs WHERE id=?", (key,)).fetchone()
        if not row:
            raise HTTPException(404, "Run not found")
        run = json.loads(row[0])
        if run["status"] != "done" or "notify" not in run["receipts"] or run.get("slack"):
            raise HTTPException(409, "Only unsent, completed alerts can be exported.")
        run["slack"] = "reserved"
        log(run, "Operator confirmed Slack export")
        engine.save(db, run)

    try:
        response = httpx.post(url, json={"text": run["outputs"]["notify"]},
                              timeout=8, trust_env=False, follow_redirects=False)
        sent = response.status_code == 200 and response.text.strip() == "ok"
    except httpx.HTTPError:
        sent = False
    with engine.transaction() as db:
        run["slack"] = "sent" if sent else "unconfirmed"
        log(run, "Slack export · " + run["slack"])
        engine.save(db, run)
    if not sent:
        raise HTTPException(502, "Delivery unconfirmed. Check Slack before taking further action.")
    return {"status": "sent"}
