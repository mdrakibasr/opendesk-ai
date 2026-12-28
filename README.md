# OpenDesk AI

![OpenDesk AI Banner](assets/banner.png)

**Open-Source User-Authorized AI Desktop Automation Agent for Windows**

## Screenshots

![Main Interface](assets/screenshot_01.png)

## Features
- Natural Language Task Planner with Auditable Step-by-Step Execution Logs
- Mandatory Explicit Confirmation Gate for Destructive or Sensitive Operations
- Instant Pause, Resume & Emergency Stop Safety Controls
- Local Desktop Screenshot Capture & Reusable Automation Skills
- Multi-Provider Architecture (Ollama, LM Studio, OpenAI, Anthropic, Google Gemini)

## Architecture
```mermaid
flowchart LR
    UI[Desktop WebView / Browser UI] --> API[FastAPI Local Engine 127.0.0.1:8201]
    API --> Core[Core Processing & Storage Layer]
    Core --> Disk[Local Files / SQLite / Exports]
```

## Quick Start (Windows)
```bash
git clone https://github.com/mdrakibasr/opendesk-ai.git
cd opendesk-ai
pip install -r requirements.txt
python app.py
```
Or double-click `Launch_opendesk-ai.bat` to open as a standalone Windows desktop window.

## Testing
```bash
python tests/test_app.py
```

## Known Limitations
- Destructive operations, credential access, and terminal execution are disabled or gated behind explicit user approval by default.
- Ships with zero hidden surveillance or unauthorized remote control.

## Security & Privacy
- Binds strictly to `127.0.0.1` (local loopback only).
- See [SECURITY.md](SECURITY.md) for reporting guidelines.

## License
MIT License — see [LICENSE](LICENSE).
