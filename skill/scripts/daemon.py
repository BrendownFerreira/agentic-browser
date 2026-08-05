#!/usr/bin/env python3
"""Background Playwright daemon for Agentic Browser.

Listens on a localhost TCP port and accepts one JSON command per line.
Keeps a single browser context alive so coding agents can drive pages freely.

Playwright's sync API is greenlet-bound: all browser work runs on this process's
main thread (single-threaded accept/read/handle loop).
"""

from __future__ import annotations

import argparse
import json
import os
import re
import socket
import time
import traceback
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

HOME = Path.home() / ".agentic-browser"
SESSIONS = HOME / "sessions"
VERSION = "0.1.0"


def session_dir(name: str) -> Path:
    d = SESSIONS / name
    d.mkdir(parents=True, exist_ok=True)
    (d / "screenshots").mkdir(exist_ok=True)
    (d / "reports").mkdir(exist_ok=True)
    return d


def write_json(path: Path, data: Any) -> None:
    path.write_text(json.dumps(data, indent=2, default=str), encoding="utf-8")


def read_json(path: Path, default: Any = None) -> Any:
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


class BrowserDaemon:
    def __init__(self, session: str, headed: bool = False, storage: Path | None = None):
        self.session = session
        self.headed = headed
        self.storage_path = storage or (session_dir(session) / "storage.json")
        self.dir = session_dir(session)

        self._playwright = None
        self.browser = None
        self.context = None
        self.page = None

        self.console_logs: list[dict] = []
        self.requests: list[dict] = []
        self._refs: dict[str, Any] = {}
        self._started_at = datetime.now(timezone.utc).isoformat()

    def start(self, url: str | None = None) -> dict:
        from playwright.sync_api import sync_playwright

        self._playwright = sync_playwright().start()
        self.browser = self._playwright.chromium.launch(
            headless=not self.headed,
            args=["--disable-dev-shm-usage"],
        )

        ctx_kwargs: dict[str, Any] = {
            "viewport": {"width": 1280, "height": 720},
            "ignore_https_errors": True,
        }
        if self.storage_path.exists():
            ctx_kwargs["storage_state"] = str(self.storage_path)

        self.context = self.browser.new_context(**ctx_kwargs)
        self.page = self.context.new_page()
        self._wire_page(self.page)

        if url:
            self.page.goto(url, wait_until="domcontentloaded", timeout=60000)

        return self._page_info()

    def stop(self) -> dict:
        try:
            self._save_storage()
        except Exception:
            pass
        try:
            if self.context:
                self.context.close()
            if self.browser:
                self.browser.close()
            if self._playwright:
                self._playwright.stop()
        except Exception:
            pass
        self.context = self.browser = self.page = self._playwright = None
        return {"stopped": True, "session": self.session, "version": VERSION}

    def _wire_page(self, page) -> None:
        def on_console(msg):
            try:
                self.console_logs.append(
                    {
                        "type": msg.type,
                        "text": msg.text,
                        "location": str(msg.location) if msg.location else None,
                        "ts": time.time(),
                    }
                )
                if len(self.console_logs) > 500:
                    self.console_logs = self.console_logs[-400:]
            except Exception:
                pass

        def on_request(req):
            try:
                self.requests.append(
                    {
                        "method": req.method,
                        "url": req.url,
                        "resource_type": req.resource_type,
                        "ts": time.time(),
                    }
                )
                if len(self.requests) > 500:
                    self.requests = self.requests[-400:]
            except Exception:
                pass

        def on_response(res):
            try:
                for r in reversed(self.requests[-50:]):
                    if r.get("url") == res.url and "status" not in r:
                        r["status"] = res.status
                        break
            except Exception:
                pass

        page.on("console", on_console)
        page.on("request", on_request)
        page.on("response", on_response)

    def _save_storage(self) -> Path | None:
        if not self.context:
            return None
        self.storage_path.parent.mkdir(parents=True, exist_ok=True)
        self.context.storage_state(path=str(self.storage_path))
        return self.storage_path

    def _page_info(self) -> dict:
        if not self.page:
            return {"ready": False, "version": VERSION}
        try:
            return {
                "ready": True,
                "url": self.page.url,
                "title": self.page.title(),
                "headed": self.headed,
                "session": self.session,
                "viewport": self.page.viewport_size,
                "started_at": self._started_at,
                "version": VERSION,
            }
        except Exception as e:
            return {"ready": False, "error": str(e), "version": VERSION}

    def _build_refs(self) -> list[dict]:
        assert self.page
        selectors = [
            "a[href]",
            "button",
            "input",
            "textarea",
            "select",
            "[role='button']",
            "[role='link']",
            "[role='textbox']",
            "[role='checkbox']",
            "[role='radio']",
            "[role='menuitem']",
            "[role='tab']",
            "[contenteditable='true']",
            "summary",
            "[onclick]",
        ]
        handles = self.page.query_selector_all(", ".join(selectors))
        self._refs.clear()
        items: list[dict] = []

        for h in handles:
            try:
                box = h.bounding_box()
                if not box or box["width"] < 1 or box["height"] < 1:
                    continue
                if not h.is_visible():
                    continue
                tag = (h.evaluate("el => el.tagName") or "").lower()
                role = h.get_attribute("role") or tag
                name = (
                    h.get_attribute("aria-label")
                    or h.get_attribute("placeholder")
                    or h.get_attribute("name")
                    or h.get_attribute("title")
                    or (h.inner_text() or "").strip()
                    or h.get_attribute("value")
                    or ""
                )
                name = " ".join(name.split())[:80]
                input_type = h.get_attribute("type") or ""
                href = h.get_attribute("href") or ""
                ref = f"e{len(items) + 1}"
                self._refs[ref] = h
                items.append(
                    {
                        "ref": ref,
                        "role": role,
                        "name": name,
                        "tag": tag,
                        "type": input_type,
                        "href": href[:120] if href else "",
                        "box": {
                            "x": round(box["x"]),
                            "y": round(box["y"]),
                            "w": round(box["width"]),
                            "h": round(box["height"]),
                        },
                    }
                )
                if len(items) >= 120:
                    break
            except Exception:
                continue
        return items

    def _resolve(self, target: str):
        assert self.page
        target = (target or "").strip()
        if not target:
            raise ValueError("empty selector/ref")
        if target in self._refs:
            return self._refs[target]
        if target.startswith("role="):
            m = re.match(r"role=([^\s\[]+)(?:\[name=(.+)\])?", target)
            if m:
                role, name = m.group(1), m.group(2)
                loc = (
                    self.page.get_by_role(role, name=name)
                    if name
                    else self.page.get_by_role(role)
                )
                return loc.first
        if target.startswith("text=") or target.startswith("text:"):
            t = target.split("=", 1)[-1] if "=" in target else target.split(":", 1)[-1]
            return self.page.get_by_text(t, exact=False).first
        return self.page.locator(target).first

    def handle(self, cmd: str, args: dict | None = None) -> dict:
        return self._handle(cmd, args or {})

    def _handle(self, cmd: str, args: dict) -> dict:
        cmd = (cmd or "").lower().strip()

        if cmd in ("ping", "status", "info"):
            info = self._page_info()
            info["console_count"] = len(self.console_logs)
            info["request_count"] = len(self.requests)
            info["ref_count"] = len(self._refs)
            return info

        if cmd == "stop":
            return self.stop()

        if cmd == "goto":
            self.page.goto(
                args["url"],
                wait_until=args.get("wait_until", "domcontentloaded"),
                timeout=args.get("timeout", 60000),
            )
            return self._page_info()

        if cmd == "back":
            self.page.go_back(wait_until="domcontentloaded")
            return self._page_info()

        if cmd == "forward":
            self.page.go_forward(wait_until="domcontentloaded")
            return self._page_info()

        if cmd == "reload":
            self.page.reload(wait_until="domcontentloaded")
            return self._page_info()

        if cmd == "click":
            el = self._resolve(args["target"])
            el.click(timeout=args.get("timeout", 15000))
            self.page.wait_for_timeout(args.get("settle", 200))
            return self._page_info()

        if cmd == "dblclick":
            self._resolve(args["target"]).dblclick(timeout=args.get("timeout", 15000))
            return self._page_info()

        if cmd == "fill":
            self._resolve(args["target"]).fill(
                args.get("text", ""), timeout=args.get("timeout", 15000)
            )
            return {"filled": True, **self._page_info()}

        if cmd == "type":
            text = args.get("text", "")
            if args.get("target"):
                self._resolve(args["target"]).click()
            self.page.keyboard.type(text, delay=args.get("delay", 30))
            return {"typed": text, **self._page_info()}

        if cmd == "press":
            key = args["key"]
            if args.get("target"):
                self._resolve(args["target"]).press(key)
            else:
                self.page.keyboard.press(key)
            return {"pressed": key, **self._page_info()}

        if cmd == "hover":
            self._resolve(args["target"]).hover(timeout=args.get("timeout", 15000))
            return self._page_info()

        if cmd == "check":
            self._resolve(args["target"]).check()
            return self._page_info()

        if cmd == "uncheck":
            self._resolve(args["target"]).uncheck()
            return self._page_info()

        if cmd == "select":
            self._resolve(args["target"]).select_option(args["value"])
            return self._page_info()

        if cmd == "wait":
            if "ms" in args:
                self.page.wait_for_timeout(int(args["ms"]))
            elif "selector" in args or "target" in args:
                t = args.get("selector") or args.get("target")
                self.page.locator(t).first.wait_for(
                    state=args.get("state", "visible"),
                    timeout=args.get("timeout", 30000),
                )
            elif "text" in args:
                self.page.get_by_text(args["text"]).first.wait_for(
                    timeout=args.get("timeout", 30000)
                )
            elif "url" in args:
                self.page.wait_for_url(args["url"], timeout=args.get("timeout", 30000))
            return self._page_info()

        if cmd == "snapshot":
            items = self._build_refs()
            lines = [
                f"URL: {self.page.url}",
                f"Title: {self.page.title()}",
                f"Interactive elements: {len(items)}",
                "---",
            ]
            for it in items:
                extra = ""
                if it.get("type"):
                    extra += f" type={it['type']}"
                if it.get("href"):
                    extra += f" href={it['href']}"
                lines.append(f"{it['ref']}  {it['role']:<12}  {it['name']!r}{extra}")

            text = "\n".join(lines)
            out_path = self.dir / "last_snapshot.txt"
            out_path.write_text(text, encoding="utf-8")
            result: dict[str, Any] = {
                **self._page_info(),
                "snapshot": text,
                "path": str(out_path),
                "element_count": len(items),
            }
            if args.get("raw"):
                result["elements"] = items
            return result

        if cmd == "screenshot":
            path = args.get("path")
            if not path:
                ts = datetime.now().strftime("%Y%m%d-%H%M%S")
                path = str(self.dir / "screenshots" / f"shot-{ts}.png")
            Path(path).parent.mkdir(parents=True, exist_ok=True)
            self.page.screenshot(path=path, full_page=bool(args.get("full_page", False)))
            return {"path": path, **self._page_info()}

        if cmd == "console":
            level = args.get("level")
            logs = self.console_logs
            if level:
                allow = {
                    "error": {"error"},
                    "warning": {"error", "warning"},
                    "info": {"error", "warning", "info", "log"},
                    "debug": {"error", "warning", "info", "log", "debug"},
                }.get(level, {level})
                logs = [l for l in logs if l.get("type") in allow]
            data = list(logs)
            if args.get("clear"):
                self.console_logs.clear()
            return {"logs": data, "count": len(data)}

        if cmd == "network":
            data = list(self.requests)
            if args.get("clear"):
                self.requests.clear()
            if args.get("failed_only"):
                data = [r for r in data if r.get("status", 0) >= 400]
            limit = int(args.get("limit", 100))
            return {"requests": data[-limit:], "count": len(data)}

        if cmd == "eval":
            js = args["js"]
            try:
                result = self.page.evaluate(js)
            except Exception:
                result = self.page.evaluate(f"({js})")
            return {"result": result, **self._page_info()}

        if cmd == "content":
            html = self.page.content()
            max_chars = int(args.get("max", 50000))
            return {
                "html": html[:max_chars],
                "truncated": len(html) > max_chars,
                "length": len(html),
                **self._page_info(),
            }

        if cmd == "text":
            body = self.page.inner_text("body")
            max_chars = int(args.get("max", 30000))
            return {
                "text": body[:max_chars],
                "truncated": len(body) > max_chars,
                "length": len(body),
                **self._page_info(),
            }

        if cmd == "cookies":
            action = args.get("action", "list")
            if action == "list":
                cookies = self.context.cookies()
                return {"cookies": cookies, "count": len(cookies)}
            if action == "save":
                self._save_storage()
                cookies = self.context.cookies()
                return {"saved": str(self.storage_path), "count": len(cookies)}
            if action == "clear":
                self.context.clear_cookies()
                return {"cleared": True}
            if action == "load":
                path = Path(args.get("path") or self.storage_path)
                if not path.exists():
                    raise FileNotFoundError(f"no storage at {path}")
                url = self.page.url
                self.context.close()
                self.context = self.browser.new_context(
                    storage_state=str(path),
                    viewport={"width": 1280, "height": 720},
                    ignore_https_errors=True,
                )
                self.page = self.context.new_page()
                self._wire_page(self.page)
                if url and url != "about:blank":
                    self.page.goto(url, wait_until="domcontentloaded")
                return {"loaded": str(path), **self._page_info()}
            raise ValueError(f"unknown cookies action: {action}")

        if cmd == "state":
            action = args.get("action", "save")
            path = Path(args.get("path") or self.storage_path)
            if action == "save":
                self.context.storage_state(path=str(path))
                return {"saved": str(path)}
            if action == "load":
                return self._handle("cookies", {"action": "load", "path": str(path)})
            raise ValueError(f"unknown state action: {action}")

        if cmd == "resize":
            self.page.set_viewport_size(
                {"width": int(args["width"]), "height": int(args["height"])}
            )
            return self._page_info()

        if cmd == "new_tab":
            self.page = self.context.new_page()
            self._wire_page(self.page)
            if args.get("url"):
                self.page.goto(args["url"], wait_until="domcontentloaded")
            return self._page_info()

        if cmd == "tabs":
            pages = self.context.pages
            return {
                "tabs": [
                    {
                        "index": i,
                        "url": p.url,
                        "title": p.title(),
                        "active": p == self.page,
                    }
                    for i, p in enumerate(pages)
                ]
            }

        if cmd == "tab":
            self.page = self.context.pages[int(args["index"])]
            return self._page_info()

        if cmd == "set_headed":
            want = bool(args.get("headed", True))
            if want == self.headed and self.browser:
                return {**self._page_info(), "note": "already in requested mode"}
            url = self.page.url if self.page else None
            self._save_storage()
            try:
                if self.context:
                    self.context.close()
                if self.browser:
                    self.browser.close()
            except Exception:
                pass
            self.headed = want
            self.browser = self._playwright.chromium.launch(
                headless=not self.headed,
                args=["--disable-dev-shm-usage"],
            )
            storage = str(self.storage_path) if self.storage_path.exists() else None
            self.context = self.browser.new_context(
                storage_state=storage,
                viewport={"width": 1280, "height": 720},
                ignore_https_errors=True,
            )
            self.page = self.context.new_page()
            self._wire_page(self.page)
            if url and url != "about:blank":
                self.page.goto(url, wait_until="domcontentloaded")
            return {**self._page_info(), "restarted": True}

        if cmd == "user_ready":
            ready_file = self.dir / "user_ready.flag"
            ready_file.write_text("ok", encoding="utf-8")
            self._save_storage()
            return {"signaled": True, "storage": str(self.storage_path)}

        if cmd == "wait_user":
            if not self.headed:
                self._handle("set_headed", {"headed": True})
            if args.get("url"):
                self.page.goto(args["url"], wait_until="domcontentloaded")
            ready_file = self.dir / "user_ready.flag"
            if ready_file.exists():
                ready_file.unlink()
            timeout = float(args.get("timeout", 300))
            deadline = time.time() + timeout
            while time.time() < deadline:
                if ready_file.exists():
                    ready_file.unlink(missing_ok=True)
                    self._save_storage()
                    if args.get("return_headless", True):
                        self._handle("set_headed", {"headed": False})
                    return {
                        "user_done": True,
                        "storage": str(self.storage_path),
                        **self._page_info(),
                    }
                time.sleep(0.4)
            raise TimeoutError(f"user did not signal ready within {timeout}s")

        raise ValueError(f"unknown command: {cmd}")


def serve(session: str, port: int, headed: bool, url: str | None) -> None:
    d = session_dir(session)
    meta_path = d / "daemon.json"
    pid_path = d / "daemon.pid"
    err_path = d / "daemon_error.json"
    if err_path.exists():
        err_path.unlink(missing_ok=True)

    daemon = BrowserDaemon(session=session, headed=headed)
    try:
        start_info = daemon.start(url=url)
    except Exception as e:
        write_json(
            err_path,
            {"error": str(e), "traceback": traceback.format_exc()},
        )
        raise

    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    sock.bind(("127.0.0.1", port))
    sock.listen(16)
    sock.settimeout(0.5)

    write_json(
        meta_path,
        {
            "pid": os.getpid(),
            "port": port,
            "session": session,
            "headed": headed,
            "started_at": daemon._started_at,
            "start_info": start_info,
            "version": VERSION,
        },
    )
    pid_path.write_text(str(os.getpid()), encoding="utf-8")

    clients: list[tuple[socket.socket, bytearray]] = []
    running = True

    def close_conn(conn: socket.socket) -> None:
        try:
            conn.close()
        except Exception:
            pass

    def process_line(conn: socket.socket, line: bytes) -> bool:
        nonlocal running
        line = line.strip()
        if not line:
            return True
        try:
            req = json.loads(line.decode("utf-8"))
        except Exception as e:
            try:
                conn.sendall(
                    (json.dumps({"ok": False, "error": f"bad json: {e}"}) + "\n").encode()
                )
            except Exception:
                pass
            return True

        cmd = req.get("cmd", "")
        args = req.get("args") or {}
        req_id = req.get("id")
        try:
            data = daemon.handle(cmd, args)
            resp = {"ok": True, "id": req_id, "data": data}
            if cmd == "stop":
                running = False
        except Exception as e:
            resp = {
                "ok": False,
                "id": req_id,
                "error": str(e),
                "traceback": traceback.format_exc(),
            }
        try:
            conn.sendall((json.dumps(resp, default=str) + "\n").encode("utf-8"))
        except Exception:
            pass
        return running

    try:
        while running:
            try:
                conn, _ = sock.accept()
                conn.settimeout(0.0)
                clients.append((conn, bytearray()))
            except socket.timeout:
                pass
            except BlockingIOError:
                pass

            still: list[tuple[socket.socket, bytearray]] = []
            for conn, buf in clients:
                try:
                    chunk = conn.recv(65536)
                    if not chunk:
                        close_conn(conn)
                        continue
                    buf.extend(chunk)
                    while b"\n" in buf:
                        idx = buf.index(b"\n")
                        line = bytes(buf[:idx])
                        del buf[: idx + 1]
                        if not process_line(conn, line):
                            running = False
                            break
                    still.append((conn, buf))
                except BlockingIOError:
                    still.append((conn, buf))
                except (ConnectionResetError, ConnectionAbortedError, OSError):
                    close_conn(conn)
                if not running:
                    break
            clients = still
            if not running:
                break
            time.sleep(0.01)
    finally:
        for conn, _ in clients:
            close_conn(conn)
        try:
            if daemon.browser:
                daemon.stop()
        except Exception:
            pass
        try:
            sock.close()
        except Exception:
            pass
        for p in (meta_path, pid_path):
            try:
                p.unlink(missing_ok=True)
            except Exception:
                pass


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Agentic Browser daemon")
    p.add_argument("--session", default="default")
    p.add_argument("--port", type=int, required=True)
    p.add_argument("--headed", action="store_true")
    p.add_argument("--url", default=None)
    args = p.parse_args(argv)
    serve(args.session, args.port, args.headed, args.url)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
