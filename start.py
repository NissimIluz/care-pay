#!/usr/bin/env python3
"""Start CarePay locally on Windows or macOS after a git download.

Creates .env from .env.example when this machine has none, points that new
file at a local SQLite file, then starts the API and the UI.
An existing .env is never overwritten. Features that need extra values, such as
the assistant, stay off until those values are filled in.
"""
from __future__ import annotations

import argparse
import os
import shutil
import signal
import socket
import subprocess
import sys
import time
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent
LOCAL_DATABASE_URL = "sqlite:///data/carepay.db"
# Keep this sentence identical to ASSISTANT_NOTICE in
# backend/app/services/optional_features.py.
ASSISTANT_NOTICE = (
    "The assistant is off until OPENAI_API_KEY is set in .env. "
    "The rest of CarePay works without it. Save .env and restart."
)
API_PORT = 5000
WEB_PORT = 5173


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Start CarePay locally.")
    parser.add_argument("--no-browser", action="store_true", help="Do not open the UI.")
    options = parser.parse_args(argv)

    if sys.version_info < (3, 12):
        print(f"Python 3.12 or newer is required. This interpreter is {sys.version.split()[0]}.")
        return 1
    if not _node_is_new_enough():
        print("Node.js 20 or newer is required. Install it and run this again.")
        return 1

    created = ensure_env(ROOT) == "created"
    values = read_env(ROOT / ".env")
    apply_env(values)
    database_url = values.get("DATABASE_URL", LOCAL_DATABASE_URL)

    if created:
        print("Created .env from .env.example. The database is a local SQLite file.")
    else:
        print("Using the existing .env. It was not changed.")
    if is_bundled_local_database(database_url):
        print("Database: local SQLite file (data/carepay.db).")
    else:
        print("Database: using the address in .env.")
    if not values.get("OPENAI_API_KEY", "").strip():
        print(ASSISTANT_NOTICE)

    try:
        python = ensure_backend()
        ensure_frontend()
        migrate(python)
        return serve(python, open_browser=not options.no_browser)
    except SystemExit as exc:
        if exc.code not in (None, 0):
            print(exc.code if isinstance(exc.code, str) else "CarePay did not start.")
            return int(exc.code) if isinstance(exc.code, int) else 1
        return 0


def ensure_env(root: Path) -> str:
    """Copy .env.example when .env is absent and force the local database URL.

    Returns "created" or "existing". An existing file is left as the operator saved it.
    """
    target = root / ".env"
    if target.exists():
        return "existing"
    example = root / ".env.example"
    if not example.is_file():
        raise SystemExit(".env.example is missing, so a default .env cannot be created.")
    text = use_local_database(example.read_text(encoding="utf-8"))
    target.write_text(text, encoding="utf-8", newline="\n")
    return "created"


def use_local_database(text: str) -> str:
    lines = text.splitlines(keepends=True)
    found = False
    rewritten: list[str] = []
    for line in lines:
        body = line.strip()
        if body.startswith("DATABASE_URL=") and not body.startswith("#"):
            ending = "\r\n" if line.endswith("\r\n") else "\n" if line.endswith("\n") else ""
            rewritten.append(f"DATABASE_URL={LOCAL_DATABASE_URL}{ending}")
            found = True
        else:
            rewritten.append(line)
    if not found:
        if rewritten and not rewritten[-1].endswith(("\n", "\r\n")):
            rewritten[-1] = rewritten[-1] + "\n"
        rewritten.append(f"DATABASE_URL={LOCAL_DATABASE_URL}\n")
    return "".join(rewritten)


def read_env(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    if not path.is_file():
        return values
    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, value = stripped.split("=", 1)
        values[key.strip()] = value.strip().strip('"').strip("'")
    return values


def apply_env(values: dict[str, str]) -> None:
    for key, value in values.items():
        os.environ.setdefault(key, value)


def is_bundled_local_database(url: str) -> bool:
    return _normalize_database_url(url) == _normalize_database_url(LOCAL_DATABASE_URL)


def _normalize_database_url(url: str) -> str:
    normalized = url.strip()
    for prefix in ("postgresql+psycopg://", "postgresql+psycopg2://"):
        if normalized.startswith(prefix):
            normalized = "postgresql://" + normalized[len(prefix) :]
    return normalized


def ensure_backend() -> Path:
    python = venv_python()
    if not python.is_file():
        print("Creating the Python environment...")
        checked([sys.executable, "-m", "venv", str(ROOT / "backend" / ".venv")], cwd=ROOT, fail="Could not create the Python environment.")
        python = venv_python()
    if not python.is_file():
        raise SystemExit("Could not create the Python environment.")
    stamp = ROOT / "backend" / ".venv" / ".carepay-deps"
    pyproject = ROOT / "backend" / "pyproject.toml"
    if not stamp.is_file() or stamp.stat().st_mtime < pyproject.stat().st_mtime:
        print("Installing backend dependencies...")
        checked([str(python), "-m", "pip", "install", "-e", "."], cwd=ROOT / "backend", fail="Backend dependencies failed to install.")
        stamp.write_text("ok\n", encoding="utf-8")
    return python


def ensure_frontend() -> None:
    modules = ROOT / "web" / "node_modules"
    lock = ROOT / "web" / "package-lock.json"
    if modules.is_dir() and modules.stat().st_mtime >= lock.stat().st_mtime:
        return
    print("Installing frontend dependencies...")
    command = ["npm", "ci"] if lock.is_file() else ["npm", "install"]
    checked(command, cwd=ROOT / "web", fail="Frontend dependencies failed to install.")


def migrate(python: Path) -> None:
    print("Applying database migrations...")
    result = run([str(python), "-m", "flask", "--app", "app", "db", "upgrade"], cwd=ROOT / "backend", check=False)
    if result.returncode != 0:
        raise SystemExit("Database migrations failed. See the message above.")


def serve(python: Path, *, open_browser: bool) -> int:
    env = os.environ.copy()
    processes: list[tuple[str, subprocess.Popen[str]]] = []
    try:
        processes.append((
            "API",
            spawn(
                [
                    str(python),
                    "-m",
                    "flask",
                    "--app",
                    "app",
                    "run",
                    "--debug",
                    "--host",
                    "127.0.0.1",
                    "--port",
                    str(API_PORT),
                ],
                cwd=ROOT / "backend",
                env=env,
            ),
        ))
        processes.append((
            "UI",
            spawn(
                ["npm", "run", "dev", "--", "--host", "localhost", "--port", str(WEB_PORT), "--strictPort"],
                cwd=ROOT / "web",
                env=env,
            ),
        ))
        if not _wait_until_ready(processes):
            return 1
        print()
        print("CarePay is running.")
        print(f"  App: http://localhost:{WEB_PORT}")
        print(f"  API: http://localhost:{API_PORT}")
        print("Press Ctrl+C to stop.")
        if open_browser:
            webbrowser.open(f"http://localhost:{WEB_PORT}")
        while True:
            for name, proc in processes:
                code = proc.poll()
                if code is not None:
                    print(f"{name} stopped ({code}).")
                    return code or 1
            time.sleep(0.5)
    except KeyboardInterrupt:
        print("\nStopping CarePay.")
        return 0
    finally:
        for _, proc in processes:
            _stop(proc)


def venv_python() -> Path:
    folder = "Scripts" if os.name == "nt" else "bin"
    name = "python.exe" if os.name == "nt" else "python"
    return ROOT / "backend" / ".venv" / folder / name


def run(cmd: list[str], **kwargs) -> subprocess.CompletedProcess[str]:
    kwargs.setdefault("text", True)
    check = kwargs.pop("check", False)
    if os.name == "nt":
        return subprocess.run(subprocess.list2cmdline(cmd), check=check, shell=True, **kwargs)
    return subprocess.run(cmd, check=check, **kwargs)


def checked(cmd: list[str], *, cwd: Path, fail: str) -> None:
    result = run(cmd, cwd=cwd, check=False)
    if result.returncode != 0:
        raise SystemExit(fail)


def _node_is_new_enough() -> bool:
    if shutil.which("node") is None or shutil.which("npm") is None:
        return False
    result = run(["node", "--version"], capture_output=True, check=False)
    text = (result.stdout or "").strip().lstrip("v")
    try:
        major = int(text.split(".", 1)[0])
    except ValueError:
        return False
    return major >= 20


def spawn(cmd: list[str], *, cwd: Path, env: dict[str, str]) -> subprocess.Popen[str]:
    if os.name == "nt":
        return subprocess.Popen(
            subprocess.list2cmdline(cmd),
            cwd=cwd,
            env=env,
            shell=True,
            stdin=subprocess.DEVNULL,
            creationflags=subprocess.CREATE_NEW_PROCESS_GROUP,
        )
    return subprocess.Popen(
        cmd,
        cwd=cwd,
        env=env,
        stdin=subprocess.DEVNULL,
        start_new_session=True,
    )


def _wait_until_ready(processes: list[tuple[str, subprocess.Popen[str]]]) -> bool:
    pending = {API_PORT: "API", WEB_PORT: "UI"}
    deadline = time.time() + 120
    while pending and time.time() < deadline:
        for name, proc in processes:
            if proc.poll() is not None:
                print(f"{name} stopped before it was ready.")
                return False
        for port in list(pending):
            try:
                with socket.create_connection(("localhost", port), timeout=1):
                    pending.pop(port)
            except OSError:
                pass
        if pending:
            time.sleep(0.4)
    if pending:
        print("Timed out waiting for " + " and ".join(pending.values()) + ".")
        return False
    return True


def _stop(proc: subprocess.Popen[str]) -> None:
    if proc.poll() is not None:
        return
    if os.name == "nt":
        subprocess.run(
            ["taskkill", "/F", "/T", "/PID", str(proc.pid)],
            capture_output=True,
            text=True,
            check=False,
        )
        return
    try:
        os.killpg(proc.pid, signal.SIGTERM)
    except ProcessLookupError:
        return
    try:
        proc.wait(timeout=8)
    except subprocess.TimeoutExpired:
        os.killpg(proc.pid, signal.SIGKILL)


if __name__ == "__main__":
    sys.exit(main())
