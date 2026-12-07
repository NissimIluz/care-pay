"""Open the packaged CarePay app in the browser.

The downloadable Windows and Mac builds run this file. It keeps the SQLite database in a
per-user folder, applies migrations, serves the built UI, and opens the browser.
Close the window to stop the app.
"""
from __future__ import annotations

import os
import socket
import sys
import threading
import time
import traceback
import webbrowser
from pathlib import Path


def repo_root() -> Path:
    return Path(__file__).resolve().parents[1]


def bundle_root() -> Path:
    if getattr(sys, "frozen", False):
        return Path(getattr(sys, "_MEIPASS"))
    return repo_root()


def data_directory() -> Path:
    override = os.environ.get("CAREPAY_DATA_DIR", "").strip()
    if override:
        return Path(override)
    if sys.platform == "win32":
        base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
        return Path(base) / "CarePay"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "CarePay"
    return Path.home() / ".local" / "share" / "CarePay"


def web_dist() -> Path:
    if getattr(sys, "frozen", False):
        return bundle_root() / "web"
    return repo_root() / "web" / "dist"


def migrations_dir() -> Path:
    if getattr(sys, "frozen", False):
        return bundle_root() / "migrations"
    return repo_root() / "backend" / "migrations"


def configure_process() -> None:
    """Point this process at the per-user database before the Flask app is imported."""
    data = data_directory()
    data.mkdir(parents=True, exist_ok=True)
    env_file = data / ".env"
    if env_file.is_file():
        from dotenv import load_dotenv

        load_dotenv(env_file, override=False)
    database = (data / "carepay.db").resolve()
    os.environ["DATABASE_URL"] = "sqlite:///" + database.as_posix()
    os.environ["LOG_FILE"] = str((data / "logs" / "carepay.log").resolve())
    os.environ["CAREPAY_WEB_DIST"] = str(web_dist())
    os.environ["CAREPAY_MIGRATIONS"] = str(migrations_dir())
    os.environ["CAREPAY_SERVE_UI"] = "1"
    os.environ["CAREPAY_DATA_DIR"] = str(data)


def pick_port(start: int = 5000) -> int:
    for port in range(start, start + 30):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            try:
                sock.bind(("127.0.0.1", port))
            except OSError:
                continue
            return port
    raise RuntimeError("No free local port was found.")


def _open_when_ready(port: int) -> None:
    url = f"http://127.0.0.1:{port}/"
    for _ in range(80):
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.2):
                webbrowser.open(url)
                return
        except OSError:
            time.sleep(0.1)


def main() -> int:
    try:
        configure_process()
        ui = Path(os.environ["CAREPAY_WEB_DIST"])
        if not (ui / "index.html").is_file():
            print("The CarePay screen files are missing from this package.")
            _pause_if_frozen()
            return 1
        if not getattr(sys, "frozen", False):
            sys.path.insert(0, str(repo_root() / "backend"))
        from app import create_app
        from flask_migrate import upgrade

        app = create_app()
        with app.app_context():
            upgrade(directory=os.environ["CAREPAY_MIGRATIONS"])
        port = pick_port()
        url = f"http://127.0.0.1:{port}/"
        print("CarePay is running.")
        print(f"  App: {url}")
        print(f"  Database: {os.environ['DATABASE_URL'].removeprefix('sqlite:///')}")
        print("Close this window to stop.")
        threading.Thread(target=_open_when_ready, args=(port,), daemon=True).start()
        app.run(host="127.0.0.1", port=port, debug=False, use_reloader=False, threaded=True)
        return 0
    except KeyboardInterrupt:
        print("\nStopping CarePay.")
        return 0
    except Exception:
        traceback.print_exc()
        _pause_if_frozen()
        return 1


def _pause_if_frozen() -> None:
    if getattr(sys, "frozen", False) and os.name == "nt":
        try:
            input("Press Enter to close.")
        except EOFError:
            pass


if __name__ == "__main__":
    sys.exit(main())
