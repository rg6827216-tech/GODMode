"""Local web server for the boot menu."""

from __future__ import annotations

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from .actions import boot_system, current_partition
from .bootdev import BootDeviceError, default_autoboot_path
from .config import ConfigError, MenuConfig

WEB_ROOT = Path(__file__).resolve().parent / "web"
CONTENT_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "application/javascript; charset=utf-8",
    ".json": "application/json; charset=utf-8",
    ".svg": "image/svg+xml",
    ".ico": "image/x-icon",
}


def serve(
    config: MenuConfig,
    *,
    host: str,
    port: int,
    dry_run: bool,
    autoboot_path: Path | None,
) -> None:
    path = autoboot_path or default_autoboot_path()

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802
            parsed = urlparse(self.path)
            if parsed.path == "/api/state":
                self._send_json(200, _state(config, path, dry_run))
                return
            self._send_static(parsed.path)

        def do_POST(self) -> None:  # noqa: N802
            parsed = urlparse(self.path)
            if parsed.path != "/api/boot":
                self._send_json(404, {"error": "Not found"})
                return
            length = int(self.headers.get("Content-Length", "0") or "0")
            try:
                payload = json.loads(self.rfile.read(length) or b"{}")
            except json.JSONDecodeError:
                self._send_json(400, {"error": "Request body must be JSON"})
                return
            if payload.get("confirm") is not True:
                self._send_json(400, {"error": "Confirm the operating system before booting"})
                return
            system_id = payload.get("id")
            if not isinstance(system_id, str):
                self._send_json(400, {"error": "Missing system id"})
                return
            try:
                result = boot_system(
                    config,
                    system_id,
                    dry_run=dry_run,
                    autoboot_path=path if dry_run or autoboot_path else None,
                    reboot=not dry_run,
                )
            except (ConfigError, BootDeviceError, OSError) as exc:
                self._send_json(400, {"error": str(exc)})
                return
            self._send_json(
                200,
                {
                    "ok": True,
                    "dry_run": result.dry_run,
                    "name": result.system.name,
                    "partition": result.partition,
                    "autoboot_path": result.autoboot_path,
                    "autoboot_text": result.autoboot_text,
                    "reboot_command": "sudo " + " ".join(result.reboot_command),
                    "rebooted": result.rebooted,
                },
            )

        def log_message(self, format: str, *args) -> None:  # noqa: A003
            return

        def _send_json(self, status: int, payload: dict) -> None:
            body = json.dumps(payload).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def _send_static(self, request_path: str) -> None:
            relative = "index.html" if request_path in {"", "/"} else request_path.lstrip("/")
            target = (WEB_ROOT / relative).resolve()
            if WEB_ROOT not in target.parents and target != WEB_ROOT:
                self._send_json(403, {"error": "Forbidden"})
                return
            if not target.is_file():
                self._send_json(404, {"error": "Not found"})
                return
            data = target.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", CONTENT_TYPES.get(target.suffix, "application/octet-stream"))
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

    httpd = ThreadingHTTPServer((host, port), Handler)
    print(f"Boot menu at http://{host}:{port}", flush=True)
    httpd.serve_forever()


def _state(config: MenuConfig, autoboot_path: Path, dry_run: bool) -> dict:
    partition = current_partition(autoboot_path)
    current = config.system_for_partition(partition) if partition else None
    return {
        "title": config.title,
        "dry_run": dry_run,
        "countdown_seconds": config.countdown_seconds,
        "default_id": config.default_id,
        "menu_partition": config.menu_partition,
        "current_partition": partition,
        "current_name": current.name if current else None,
        "systems": [
            {
                "id": entry.id,
                "name": entry.name,
                "boot_partition": entry.boot_partition,
                "description": entry.description,
            }
            for entry in config.systems
        ],
    }
