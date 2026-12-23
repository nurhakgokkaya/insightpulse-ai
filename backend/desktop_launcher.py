"""Desktop launcher for InsightPulse AI standalone Windows executable."""

import os
from pathlib import Path
import socket
import threading
import time
import urllib.error
import urllib.request
import webbrowser


def default_db_path() -> Path:
    """Return a writable per-user SQLite database location."""
    local_app_data = os.environ.get("LOCALAPPDATA")
    if local_app_data:
        base_dir = Path(local_app_data) / "InsightPulseAI"
    else:
        base_dir = Path.home() / ".insightpulse_ai"
    base_dir.mkdir(parents=True, exist_ok=True)
    return base_dir / "insightpulse.db"


def pick_free_port(preferred: int = 8000, max_tries: int = 25) -> int:
    """Honor INSIGHTPULSE_PORT or locate an open localhost port."""
    env_port = os.environ.get("INSIGHTPULSE_PORT", "").strip()
    if env_port.isdigit():
        return int(env_port)

    for candidate in range(preferred, preferred + max_tries):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            try:
                sock.bind(("127.0.0.1", candidate))
                return candidate
            except OSError:
                continue

    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _open_browser_when_ready(url: str, timeout_seconds: float = 20.0) -> None:
    health_url = f"{url}/api/health"
    deadline = time.monotonic() + timeout_seconds
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(health_url, timeout=1.5) as resp:
                if resp.status == 200:
                    webbrowser.open(url)
                    return
        except (urllib.error.URLError, OSError):
            time.sleep(0.25)


def main() -> None:
    db_path = default_db_path()
    os.environ.setdefault("DATABASE_URL", f"sqlite:///{db_path.as_posix()}")

    import uvicorn
    from app.main import app

    port = pick_free_port(preferred=8000)
    url = f"http://127.0.0.1:{port}"

    print("=" * 60)
    print("  InsightPulse AI — Desktop Edition")
    print(f"  URL      : {url}")
    print(f"  Database : {os.environ['DATABASE_URL']}")
    print("  Kapatmak icin bu pencereyi kapatin veya Ctrl+C tuslayin.")
    print("  Close this window or press Ctrl+C to exit.")
    print("=" * 60, flush=True)

    if os.environ.get("INSIGHTPULSE_NO_BROWSER") != "1":
        threading.Thread(target=_open_browser_when_ready, args=(url,), daemon=True).start()

    uvicorn.run(app, host="127.0.0.1", port=port, log_level="warning")


if __name__ == "__main__":
    main()
