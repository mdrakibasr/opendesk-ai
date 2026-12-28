import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi.testclient import TestClient
from app import app


def test_opendesk() -> None:
    client = TestClient(app)
    s = client.get("/api/state")
    assert s.status_code == 200 and len(s.json()["skills"]) == 4

    # Normal authorized task
    ok = client.post("/api/execute", data={"instruction": "Generate daily task brief", "confirmed": "false"})
    assert ok.status_code == 200 and ok.json()["status"] == "EXECUTED"

    # Destructive task MUST require explicit confirmation
    gate = client.post("/api/execute", data={"instruction": "Delete temporary files", "confirmed": "false"})
    assert gate.status_code == 200 and gate.json()["requires_confirmation"] is True

    # Emergency stop blocks execution
    client.post("/api/control", data={"action": "emergency_stop"})
    blk = client.post("/api/execute", data={"instruction": "List files", "confirmed": "false"})
    assert blk.status_code == 423
    client.post("/api/control", data={"action": "resume"})
    print("OPENDESK AI TESTS PASSED")


if __name__ == "__main__":
    test_opendesk()
