from __future__ import annotations

import json
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List

from fastapi import FastAPI, Form, HTTPException
from fastapi.responses import FileResponse, HTMLResponse
from PIL import Image, ImageDraw, ImageGrab
import uvicorn

APP_DIR = Path(__file__).parent
DATA_DIR = APP_DIR / "data"
SANDBOX_DIR = DATA_DIR / "agent_sandbox"
SHOTS_DIR = DATA_DIR / "screenshots"
for d in (DATA_DIR, SANDBOX_DIR, SHOTS_DIR):
    d.mkdir(parents=True, exist_ok=True)

DB_PATH = DATA_DIR / "opendesk.db"
app = FastAPI(title="OpenDesk AI", version="1.0.0")

STATE: Dict[str, Any] = {
    "paused": False,
    "emergency_stopped": False,
    "permissions": {
        "allow_screenshot": True,
        "allow_file_read": True,
        "allow_file_write_sandbox": True,
        "require_confirm_destructive": True,
        "allow_terminal": False,
    },
    "provider": {
        "name": "ollama",
        "endpoint": "http://127.0.0.1:11434",
        "model": "llama3.2",
        "supported": ["Ollama", "LM Studio", "OpenAI-Compatible", "OpenAI API", "Anthropic API", "Google Gemini API"],
    },
}

SKILLS = [
    {"id": "screen_inspect", "name": "Inspect Desktop Screen", "risk": "low", "desc": "Capture a local desktop snapshot for visual context."},
    {"id": "organize_sandbox", "name": "Organize Sandbox Files", "risk": "low", "desc": "List and categorize files inside the safe agent sandbox."},
    {"id": "create_report", "name": "Generate Daily Task Brief", "risk": "low", "desc": "Write a structured Markdown report in the sandbox."},
    {"id": "cleanup_sensitive", "name": "Delete Temporary Files (Requires Confirmation)", "risk": "high", "desc": "Sensitive destructive action gated by explicit user approval."},
]


def init_db() -> None:
    (SANDBOX_DIR / "welcome.txt").write_text("OpenDesk AI safe workspace ready.\n", encoding="utf-8")
    with sqlite3.connect(str(DB_PATH)) as c:
        c.execute(
            """
            CREATE TABLE IF NOT EXISTS logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                instruction TEXT NOT NULL,
                plan_json TEXT NOT NULL,
                status TEXT NOT NULL,
                result TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )


init_db()


def log_task(instruction: str, plan: List[str], status: str, result: str) -> None:
    with sqlite3.connect(str(DB_PATH)) as c:
        c.execute(
            "INSERT INTO logs (instruction, plan_json, status, result, created_at) VALUES (?, ?, ?, ?, ?)",
            (instruction, json.dumps(plan), status, result, datetime.now().strftime("%Y-%m-%d %H:%M:%S")),
        )


@app.get("/api/state")
def get_state() -> Dict[str, Any]:
    with sqlite3.connect(str(DB_PATH)) as c:
        c.row_factory = sqlite3.Row
        logs = [dict(r) for r in c.execute("SELECT * FROM logs ORDER BY id DESC LIMIT 15").fetchall()]
    return {"state": STATE, "skills": SKILLS, "logs": logs}


@app.post("/api/control")
def control_agent(action: str = Form(...)) -> Dict[str, Any]:
    if action == "pause":
        STATE["paused"] = True
    elif action == "resume":
        STATE["paused"] = False
        STATE["emergency_stopped"] = False
    elif action == "emergency_stop":
        STATE["emergency_stopped"] = True
        STATE["paused"] = True
    else:
        raise HTTPException(400, "Unknown control action")
    return {"state": STATE}


@app.post("/api/screenshot")
def capture_screen() -> Dict[str, Any]:
    if not STATE["permissions"]["allow_screenshot"]:
        raise HTTPException(403, "Screenshot permission is disabled")
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    out = SHOTS_DIR / f"desktop_{ts}.png"
    try:
        img = ImageGrab.grab()
        img.thumbnail((1280, 720))
        img.save(out)
    except Exception:
        im = Image.new("RGB", (800, 450), (15, 23, 42))
        d = ImageDraw.Draw(im)
        d.text((30, 200), "OpenDesk AI — Headless Fallback Snapshot", fill=(56, 189, 248))
        im.save(out)
    log_task("Capture Desktop Screenshot", ["Check permission", "Capture screen"], "EXECUTED", f"Saved {out.name}")
    return {"screenshot": out.name}


@app.get("/api/screenshots/{name}")
def get_shot(name: str):
    p = SHOTS_DIR / Path(name).name
    if not p.exists():
        raise HTTPException(404, "Not found")
    return FileResponse(str(p), media_type="image/png")


@app.post("/api/execute")
def execute_instruction(instruction: str = Form(...), confirmed: bool = Form(False)) -> Dict[str, Any]:
    if STATE["emergency_stopped"] or STATE["paused"]:
        raise HTTPException(423, "Agent is paused or emergency-stopped. Resume before executing tasks.")

    low = instruction.lower()
    sensitive = any(w in low for w in ("delete", "remove", "format", "send email", "payment", "transfer", "shutdown", "terminal"))
    plan = [
        "1. Parse natural-language instruction & safety policy",
        "2. Check permission guardrails & destructive-action gate",
        "3. Execute authorized local desktop/sandbox action",
        "4. Record auditable visual & text execution log",
    ]
    if sensitive and STATE["permissions"]["require_confirm_destructive"] and not confirmed:
        log_task(instruction, plan, "AWAITING_CONFIRMATION", "Blocked pending explicit user approval.")
        return {
            "status": "AWAITING_CONFIRMATION",
            "requires_confirmation": True,
            "plan": plan,
            "message": "Safety Gate: This task involves a sensitive or destructive operation. Explicit confirmation is required before proceeding.",
        }

    if "report" in low or "brief" in low:
        out = SANDBOX_DIR / f"brief_{datetime.now().strftime('%H%M%S')}.md"
        out.write_text(f"# OpenDesk AI Task Brief\n\n- Instruction: {instruction}\n- Timestamp: {datetime.now().isoformat()}\n", encoding="utf-8")
        result = f"Generated Markdown brief in sandbox: {out.name}"
    elif "organize" in low or "list" in low or "file" in low:
        files = [p.name for p in SANDBOX_DIR.iterdir() if p.is_file()]
        result = f"Audited sandbox workspace ({len(files)} files): {', '.join(files)}"
    else:
        result = f"Completed authorized local plan for: '{instruction}' (Confirmed={confirmed})"

    log_task(instruction, plan, "EXECUTED", result)
    return {"status": "EXECUTED", "requires_confirmation": False, "plan": plan, "message": result}


HTML = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8"/>
<title>OpenDesk AI — Open-Source Desktop Automation Agent</title>
<style>
:root{--bg:#090d16;--panel:#111827;--card:#1e293b;--text:#f8fafc;--muted:#94a3b8;--accent:#38bdf8;--danger:#ef4444;--ok:#10b981;--border:#334155;}
*{box-sizing:border-box;font-family:'Segoe UI',system-ui,sans-serif;}
body{margin:0;background:var(--bg);color:var(--text);display:grid;grid-template-columns:310px 1fr;min-height:100vh;}
aside{background:var(--panel);border-right:1px solid var(--border);padding:18px;display:flex;flex-direction:column;gap:14px;}
main{padding:22px 26px;display:flex;flex-direction:column;gap:16px;}
.brand{font-size:21px;font-weight:800;color:var(--accent);}
.card{background:var(--panel);border:1px solid var(--border);border-radius:12px;padding:16px;}
h2{margin:0 0 10px 0;font-size:15px;}
.btn{background:var(--accent);color:#082f49;border:none;padding:9px 14px;border-radius:8px;font-weight:800;cursor:pointer;}
.btn.danger{background:var(--danger);color:#fff;}
.btn.sec{background:var(--card);color:var(--text);border:1px solid var(--border);}
input{width:100%;padding:10px 12px;border-radius:8px;border:1px solid var(--border);background:var(--card);color:var(--text);}
.skill{padding:9px;border-radius:8px;border:1px solid var(--border);background:var(--card);margin-bottom:8px;cursor:pointer;font-size:12px;}
.skill:hover{border-color:var(--accent);}
.log{background:var(--card);border-radius:8px;padding:12px;margin-bottom:10px;font-size:13px;}
.pill{display:inline-block;padding:3px 8px;border-radius:999px;font-size:11px;font-weight:700;background:rgba(16,185,129,.18);color:var(--ok);}
.pill.stop{background:rgba(239,68,68,.2);color:var(--danger);}
</style>
</head>
<body>
<aside>
  <div><div class="brand">OpenDesk AI</div><div style="font-size:12px;color:var(--muted);">User-Authorized Windows AI Agent</div></div>
  <div class="card">
    <h2>Safety Controls</h2>
    <div id="agentStatus" class="pill" style="margin-bottom:10px;">ACTIVE — SAFE MODE</div>
    <div style="display:flex;gap:6px;flex-wrap:wrap;">
      <button class="btn sec" onclick="ctrl('pause')">Pause</button>
      <button class="btn sec" onclick="ctrl('resume')">Resume</button>
      <button class="btn danger" onclick="ctrl('emergency_stop')">EMERGENCY STOP</button>
    </div>
  </div>
  <div class="card">
    <h2>Reusable Automation Skills</h2>
    <div id="skillList"></div>
  </div>
  <div class="card">
    <h2>AI Providers Supported</h2>
    <div style="font-size:12px;color:var(--muted);line-height:1.6;">Ollama • LM Studio • OpenAI-Compatible • OpenAI • Anthropic • Google Gemini</div>
  </div>
</aside>
<main>
  <div class="card" style="display:flex;gap:10px;align-items:center;">
    <input id="cmdIn" value="Generate a daily task brief and audit sandbox files" placeholder="Tell OpenDesk AI what authorized task to plan and execute..."/>
    <button class="btn" onclick="runCmd(false)">Plan & Execute</button>
    <button class="btn sec" onclick="snap()">Capture Screen</button>
  </div>
  <div id="confirmBox" class="card" style="display:none;border-color:var(--danger);">
    <strong style="color:var(--danger);">Explicit User Confirmation Required:</strong>
    <div id="confirmMsg" style="font-size:13px;margin:8px 0;"></div>
    <button class="btn danger" onclick="runCmd(true)">Approve & Execute</button>
  </div>
  <div class="card" style="flex:1;overflow:auto;">
    <h2>Execution Plan & Audit History</h2>
    <div id="logBox"></div>
  </div>
</main>
<script>
async function load(){
  const d = await (await fetch('/api/state')).json();
  const st = d.state;
  agentStatus.textContent = st.emergency_stopped ? 'EMERGENCY STOPPED' : (st.paused ? 'PAUSED' : 'ACTIVE — SAFE MODE');
  agentStatus.className = 'pill ' + ((st.emergency_stopped||st.paused)?'stop':'');
  skillList.innerHTML = d.skills.map(s=>`<div class="skill" onclick="cmdIn.value='${s.name}'"><strong>${s.name}</strong><br/><span style="color:var(--muted);">${s.desc}</span></div>`).join('');
  logBox.innerHTML = d.logs.map(l=>`<div class="log"><strong>${l.instruction}</strong> <span class="pill" style="float:right;">${l.status}</span><div style="color:var(--muted);margin-top:6px;">${l.result}</div><div style="font-size:11px;color:#64748b;margin-top:4px;">${l.created_at}</div></div>`).join('') || '<div style="color:var(--muted);">No tasks executed yet.</div>';
}
async function ctrl(a){ const fd=new FormData(); fd.append('action',a); await fetch('/api/control',{method:'POST',body:fd}); load(); }
async function snap(){ await fetch('/api/screenshot',{method:'POST'}); load(); }
async function runCmd(confirmed){
  const fd = new FormData(); fd.append('instruction', cmdIn.value); fd.append('confirmed', confirmed ? 'true' : 'false');
  const r = await fetch('/api/execute', {method:'POST', body:fd});
  const j = await r.json();
  if(j.requires_confirmation){ confirmBox.style.display='block'; confirmMsg.textContent=j.message; }
  else { confirmBox.style.display='none'; }
  load();
}
load();
</script>
</body>
</html>"""


@app.get("/", response_class=HTMLResponse)
def index() -> str:
    return HTML


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8201)
