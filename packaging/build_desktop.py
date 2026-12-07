"""Build the downloadable CarePay app for this operating system.

Requires the web production build (`npm run build` in web/) and PyInstaller.
Windows produces packaging/dist/CarePay-Windows.exe.
macOS produces packaging/dist/CarePay-macOS.zip.
"""
from __future__ import annotations

import os
import stat
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "packaging" / "dist"
WORK = ROOT / "packaging" / "build"


def main() -> int:
    index = ROOT / "web" / "dist" / "index.html"
    if not index.is_file():
        print("Build the screen first: npm run build in web/.")
        return 1
    sep = ";" if os.name == "nt" else ":"
    DIST.mkdir(parents=True, exist_ok=True)
    command = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--onefile",
        "--console",
        "--name",
        "CarePay",
        "--distpath",
        str(DIST),
        "--workpath",
        str(WORK),
        "--specpath",
        str(WORK),
        "--paths",
        str(ROOT / "backend"),
        "--add-data",
        f"{ROOT / 'web' / 'dist'}{sep}web",
        "--add-data",
        f"{ROOT / 'backend' / 'migrations'}{sep}migrations",
        "--collect-submodules",
        "app",
        "--collect-data",
        "app",
        "--hidden-import",
        "alembic",
        "--hidden-import",
        "logging.config",
        "--hidden-import",
        "logging.handlers",
        "--hidden-import",
        "sqlalchemy.dialects.sqlite",
        "--hidden-import",
        "greenlet",
        str(ROOT / "packaging" / "carepay_desktop.py"),
    ]
    subprocess.run(command, cwd=ROOT, check=True)
    binary = DIST / ("CarePay.exe" if os.name == "nt" else "CarePay")
    if not binary.is_file():
        print(f"PyInstaller did not write {binary}.")
        return 1
    if sys.platform == "darwin":
        subprocess.run(["codesign", "--force", "--sign", "-", str(binary)], check=False)
        _zip_mac(binary)
        binary.unlink()
    elif os.name == "nt":
        target = DIST / "CarePay-Windows.exe"
        if target.exists():
            target.unlink()
        binary.replace(target)
        print(target)
    else:
        print(binary)
    return 0


def _zip_mac(binary: Path) -> None:
    archive = DIST / "CarePay-macOS.zip"
    command = "\n".join(
        [
            "#!/bin/bash",
            'cd "$(dirname "$0")"',
            "chmod +x ./CarePay",
            "exec ./CarePay",
            "",
        ]
    )
    if archive.exists():
        archive.unlink()
    with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED) as bundle:
        _write(bundle, "CarePay", binary.read_bytes(), 0o755)
        _write(bundle, "Start CarePay.command", command.encode("utf-8"), 0o755)
    print(archive)


def _write(bundle: zipfile.ZipFile, name: str, payload: bytes, mode: int) -> None:
    info = zipfile.ZipInfo(name)
    info.external_attr = (stat.S_IFREG | mode) << 16
    info.create_system = 3
    bundle.writestr(info, payload)


if __name__ == "__main__":
    sys.exit(main())
