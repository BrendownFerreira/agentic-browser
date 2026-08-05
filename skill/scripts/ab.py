#!/usr/bin/env python3
"""Agentic Browser CLI — sandboxed Chromium control for coding agents (no MCP).

Primary entry: agentic-browser / ab  (after install)
Dev entry:     python skill/scripts/ab.py <command>
"""

from __future__ import annotations

import argparse
import json
import os
import socket
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

VERSION = "0.1.0"
HOME = Path.home() / ".agentic-browser"
SESSIONS = HOME / "sessions"
SCRIPT_DIR = Path(__file__).resolve().parent
DAEMON_PY = SCRIPT_DIR / "daemon.py"
SKILL_ROOT = SCRIPT_DIR.parent  # skill/


def session_dir(name: str) -> Path:
    d = SESSIONS / name
    d.mkdir(parents=True, exist_ok=True)
    (d / "screenshots").mkdir(exist_ok=True)
    (d / "reports").mkdir(exist_ok=True)
    return d


def meta_path(session: str) -> Path:
    return session_dir(session) / "daemon.json"


def load_meta(session: str) -> dict | None:
    p = meta_path(session)
    if not p.exists():
        return None
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return None


def is_port_open(port: int, host: str = "127.0.0.1") -> bool:
    try:
        with socket.create_connection((host, port), timeout=0.4):
            return True
    except OSError:
        return False


def find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def rpc(session: str, cmd: str, args: dict | None = None, timeout: float = 120) -> dict:
    meta = load_meta(session)
    if not meta or not is_port_open(int(meta["port"])):
        raise RuntimeError(
            f"No running browser session '{session}'. Start with: agentic-browser start [url]"
        )
    port = int(meta["port"])
    payload = json.dumps({"id": 1, "cmd": cmd, "args": args or {}}, default=str) + "\n"
    with socket.create_connection(("127.0.0.1", port), timeout=10) as sock:
        sock.settimeout(timeout)
        sock.sendall(payload.encode("utf-8"))
        buf = b""
        while b"\n" not in buf:
            chunk = sock.recv(65536)
            if not chunk:
                break
            buf += chunk
    if not buf:
        raise RuntimeError("empty response from daemon")
    resp = json.loads(buf.split(b"\n", 1)[0].decode("utf-8"))
    if not resp.get("ok"):
        err = resp.get("error") or "unknown error"
        if resp.get("traceback") and os.environ.get("AB_DEBUG"):
            err = f"{err}\n{resp['traceback']}"
        raise RuntimeError(err)
    return resp.get("data") or {}


def start_daemon(session: str, headed: bool, url: str | None) -> dict:
    meta = load_meta(session)
    if meta and is_port_open(int(meta["port"])):
        data = rpc(session, "status")
        if url:
            data = rpc(session, "goto", {"url": url})
        data["reused"] = True
        return data

    port = find_free_port()
    cmd = [sys.executable, str(DAEMON_PY), "--session", session, "--port", str(port)]
    if headed:
        cmd.append("--headed")
    if url:
        cmd.extend(["--url", url])

    kwargs: dict[str, Any] = {
        "stdout": subprocess.DEVNULL,
        "stderr": subprocess.DEVNULL,
        "stdin": subprocess.DEVNULL,
    }
    if os.name == "nt":
        flags = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
        flags |= getattr(subprocess, "CREATE_NO_WINDOW", 0)
        kwargs["creationflags"] = flags
        subprocess.Popen(cmd, **kwargs)
    else:
        kwargs["start_new_session"] = True
        subprocess.Popen(cmd, **kwargs)

    deadline = time.time() + 45
    err_path = session_dir(session) / "daemon_error.json"
    while time.time() < deadline:
        if err_path.exists():
            try:
                err = json.loads(err_path.read_text(encoding="utf-8"))
            except Exception:
                err = {"error": "daemon failed"}
            raise RuntimeError(f"daemon failed to start: {err.get('error')}")
        meta = load_meta(session)
        if meta and is_port_open(int(meta["port"])):
            time.sleep(0.15)
            return rpc(session, "status")
        time.sleep(0.2)
    raise RuntimeError(
        "daemon did not become ready in time. Run: agentic-browser setup"
    )


def emit(data: Any, as_json: bool) -> None:
    if as_json:
        print(json.dumps(data, indent=2, default=str, ensure_ascii=False))
        return
    if not isinstance(data, dict):
        print(data)
        return
    if "snapshot" in data and isinstance(data["snapshot"], str):
        print(data["snapshot"])
        if data.get("path"):
            print(f"\n[saved] {data['path']}")
        return
    if "report_path" in data and "markdown" in data:
        print(data["markdown"])
        print(f"\n[report] {data['report_path']}")
        if data.get("screenshot"):
            print(f"[screenshot] {data['screenshot']}")
        return
    if "logs" in data:
        for log in data["logs"]:
            print(f"[{log.get('type')}] {log.get('text')}")
        print(f"({data.get('count', len(data['logs']))} messages)")
        return
    if "requests" in data:
        for r in data["requests"]:
            print(f"{r.get('method')} {r.get('status', '-')} {r.get('url')}")
        print(f"({data.get('count', len(data['requests']))} requests)")
        return
    if "text" in data and "html" not in data:
        print(data["text"])
        if data.get("truncated"):
            print(f"\n[truncated length={data.get('length')}]")
        return
    if "html" in data:
        print(data["html"])
        return
    if "result" in data and "url" in data:
        print(json.dumps(data["result"], indent=2, default=str, ensure_ascii=False))
        return
    if data.get("path") and data.get("url") is not None:
        print(f"url: {data.get('url')}")
        print(f"title: {data.get('title')}")
        print(f"screenshot: {data['path']}")
        return
    print(json.dumps(data, indent=2, default=str, ensure_ascii=False))


def cmd_setup() -> int:
    print(f"Agentic Browser v{VERSION}")
    print("Installing Python dependency: playwright ...")
    subprocess.check_call([sys.executable, "-m", "pip", "install", "-q", "playwright>=1.49.0"])
    print("Installing Chromium for Playwright ...")
    subprocess.check_call([sys.executable, "-m", "playwright", "install", "chromium"])
    HOME.mkdir(parents=True, exist_ok=True)
    print(f"OK — ready. Session data: {HOME}")
    return 0


def cmd_doctor(as_json: bool) -> int:
    checks: list[dict[str, Any]] = []

    def add(name: str, ok: bool, detail: str = "") -> None:
        checks.append({"name": name, "ok": ok, "detail": detail})

    add("python", sys.version_info >= (3, 10), sys.version.split()[0])
    try:
        import playwright  # noqa: F401

        add("playwright_package", True, "importable")
    except Exception as e:
        add("playwright_package", False, str(e))

    chromium_ok = False
    try:
        from playwright.sync_api import sync_playwright

        with sync_playwright() as p:
            b = p.chromium.launch(headless=True)
            b.close()
        chromium_ok = True
        add("chromium", True, "launches")
    except Exception as e:
        add("chromium", False, str(e))

    add("skill_scripts", DAEMON_PY.exists() and (SCRIPT_DIR / "ab.py").exists(), str(SCRIPT_DIR))
    add("home_dir", True, str(HOME))

    report = {
        "version": VERSION,
        "ok": all(c["ok"] for c in checks),
        "checks": checks,
        "skill_root": str(SKILL_ROOT),
    }
    if as_json:
        print(json.dumps(report, indent=2))
    else:
        print(f"Agentic Browser doctor v{VERSION}")
        for c in checks:
            mark = "PASS" if c["ok"] else "FAIL"
            print(f"  [{mark}] {c['name']}: {c['detail']}")
        print("OK" if report["ok"] else "FAILED — run: agentic-browser setup")
    return 0 if report["ok"] and chromium_ok else 1


def cmd_qa(session: str, url: str, as_json: bool, keep: bool, out: str | None) -> int:
    """One-shot visual QA: open URL, snapshot, screenshot, console, network, report, stop."""
    started = False
    try:
        start_daemon(session, headed=False, url=url)
        started = True
        rpc(session, "wait", {"ms": 400})
        info = rpc(session, "status")
        snap = rpc(session, "snapshot")
        shot = rpc(session, "screenshot", {"full_page": True})
        console = rpc(session, "console", {"level": "error"})
        network = rpc(session, "network", {"failed_only": True, "limit": 50})
        text = rpc(session, "text", {"max": 4000})

        errors = console.get("logs") or []
        failed = network.get("requests") or []
        status = "PASS" if not errors and not failed else "WARN"
        if not info.get("ready"):
            status = "FAIL"

        ts = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
        lines = [
            f"# Agentic Browser QA Report",
            "",
            f"- **Status:** {status}",
            f"- **URL:** {info.get('url', url)}",
            f"- **Title:** {info.get('title', '')}",
            f"- **Session:** {session}",
            f"- **When:** {ts}",
            f"- **Version:** {VERSION}",
            "",
            "## Screenshot",
            f"`{shot.get('path')}`",
            "",
            "## Interactive elements",
            f"Count: {snap.get('element_count', 'n/a')}",
            "```",
            (snap.get("snapshot") or "")[:4000],
            "```",
            "",
            "## Console errors",
        ]
        if errors:
            for e in errors:
                lines.append(f"- **{e.get('type')}:** {e.get('text')}")
        else:
            lines.append("_None_")
        lines += ["", "## Failed network requests"]
        if failed:
            for r in failed:
                lines.append(
                    f"- `{r.get('method')}` {r.get('status')} {r.get('url')}"
                )
        else:
            lines.append("_None_")
        lines += [
            "",
            "## Visible text (excerpt)",
            "```",
            (text.get("text") or "")[:2000],
            "```",
            "",
            "---",
            "_Generated by [Agentic Browser](https://github.com/BrendownFerreira/agentic-browser) — skill-local sandboxed Chromium for coding agents._",
        ]
        md = "\n".join(lines)

        report_path = Path(out) if out else (
            session_dir(session) / "reports" / f"qa-{datetime.now().strftime('%Y%m%d-%H%M%S')}.md"
        )
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(md, encoding="utf-8")

        payload = {
            "status": status,
            "url": info.get("url", url),
            "title": info.get("title"),
            "screenshot": shot.get("path"),
            "report_path": str(report_path),
            "console_errors": len(errors),
            "failed_requests": len(failed),
            "element_count": snap.get("element_count"),
            "markdown": md,
            "version": VERSION,
        }
        emit(payload, as_json)
        return 0 if status != "FAIL" else 1
    finally:
        if started and not keep:
            try:
                rpc(session, "stop")
            except Exception:
                pass


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="agentic-browser",
        description="Agentic Browser — sandboxed Chromium for coding agents (no MCP)",
    )
    p.add_argument("-s", "--session", default="default", help="session name")
    p.add_argument("--json", action="store_true", help="JSON output")
    p.add_argument("-V", "--version", action="version", version=f"%(prog)s {VERSION}")
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("setup", help="install playwright + chromium")
    sub.add_parser("doctor", help="verify install health")
    sub.add_parser("version", help="print version")

    sp = sub.add_parser("start", help="start background browser (headless by default)")
    sp.add_argument("url", nargs="?", default=None)
    sp.add_argument("--headed", action="store_true")

    sub.add_parser("stop", help="stop browser and save storage/cookies")
    sub.add_parser("status", help="session status")
    sub.add_parser("info", help="alias for status")

    g = sub.add_parser("goto")
    g.add_argument("url")
    sub.add_parser("back")
    sub.add_parser("forward")
    sub.add_parser("reload")

    c = sub.add_parser("click")
    c.add_argument("target")
    d = sub.add_parser("dblclick")
    d.add_argument("target")
    f = sub.add_parser("fill")
    f.add_argument("target")
    f.add_argument("text")
    t = sub.add_parser("type")
    t.add_argument("text")
    t.add_argument("--target", default=None)
    pr = sub.add_parser("press")
    pr.add_argument("key")
    pr.add_argument("--target", default=None)
    h = sub.add_parser("hover")
    h.add_argument("target")
    ch = sub.add_parser("check")
    ch.add_argument("target")
    uch = sub.add_parser("uncheck")
    uch.add_argument("target")
    sel = sub.add_parser("select")
    sel.add_argument("target")
    sel.add_argument("value")

    sn = sub.add_parser("snapshot")
    sn.add_argument("--raw", action="store_true")
    sc = sub.add_parser("screenshot")
    sc.add_argument("--path", default=None)
    sc.add_argument("--full", action="store_true")
    co = sub.add_parser("console")
    co.add_argument("--level", default=None, choices=["error", "warning", "info", "debug"])
    co.add_argument("--clear", action="store_true")
    net = sub.add_parser("network")
    net.add_argument("--failed", action="store_true")
    net.add_argument("--clear", action="store_true")
    net.add_argument("--limit", type=int, default=100)
    ev = sub.add_parser("eval")
    ev.add_argument("js")
    sub.add_parser("text")
    ct = sub.add_parser("content")
    ct.add_argument("--max", type=int, default=50000)

    w = sub.add_parser("wait")
    w.add_argument("--ms", type=int, default=None)
    w.add_argument("--selector", default=None)
    w.add_argument("--text", default=None)
    w.add_argument("--url", default=None)
    w.add_argument("--timeout", type=int, default=30000)

    ck = sub.add_parser("cookies")
    ck.add_argument(
        "action", choices=["list", "save", "load", "clear"], nargs="?", default="list"
    )
    ck.add_argument("--path", default=None)
    st = sub.add_parser("state")
    st.add_argument("action", choices=["save", "load"])
    st.add_argument("--path", default=None)

    au = sub.add_parser("auth", help="headed window for manual login; saves cookies")
    au.add_argument("url", nargs="?", default=None)
    au.add_argument("--timeout", type=int, default=300)
    au.add_argument("--keep-headed", action="store_true")
    sub.add_parser("auth-ready", help="signal auth complete (non-interactive)")

    hd = sub.add_parser("headed")
    hd.add_argument("mode", choices=["on", "off"])

    sub.add_parser("tabs")
    tb = sub.add_parser("tab")
    tb.add_argument("index", type=int)
    nt = sub.add_parser("new-tab")
    nt.add_argument("url", nargs="?", default=None)

    rs = sub.add_parser("resize")
    rs.add_argument("width", type=int)
    rs.add_argument("height", type=int)

    qa = sub.add_parser(
        "qa",
        help="one-shot visual QA report (start → snapshot → screenshot → console → network → stop)",
    )
    qa.add_argument("url")
    qa.add_argument("--out", default=None, help="report markdown path")
    qa.add_argument("--keep", action="store_true", help="do not stop browser after QA")

    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    session = args.session
    as_json = args.json

    try:
        if args.cmd == "setup":
            return cmd_setup()
        if args.cmd == "doctor":
            return cmd_doctor(as_json)
        if args.cmd == "version":
            print(VERSION)
            return 0
        if args.cmd == "qa":
            return cmd_qa(session, args.url, as_json, args.keep, args.out)

        if args.cmd == "start":
            emit(start_daemon(session, headed=args.headed, url=args.url), as_json)
            return 0
        if args.cmd == "stop":
            try:
                data = rpc(session, "stop")
            except RuntimeError as e:
                data = {"stopped": True, "note": str(e)}
            meta = load_meta(session)
            if meta and not is_port_open(int(meta.get("port") or 0)):
                meta_path(session).unlink(missing_ok=True)
            emit(data, as_json)
            return 0
        if args.cmd in ("status", "info"):
            emit(rpc(session, "status"), as_json)
            return 0
        if args.cmd == "goto":
            emit(rpc(session, "goto", {"url": args.url}), as_json)
            return 0
        if args.cmd in ("back", "forward", "reload"):
            emit(rpc(session, args.cmd), as_json)
            return 0
        if args.cmd == "click":
            emit(rpc(session, "click", {"target": args.target}), as_json)
            return 0
        if args.cmd == "dblclick":
            emit(rpc(session, "dblclick", {"target": args.target}), as_json)
            return 0
        if args.cmd == "fill":
            emit(rpc(session, "fill", {"target": args.target, "text": args.text}), as_json)
            return 0
        if args.cmd == "type":
            emit(rpc(session, "type", {"text": args.text, "target": args.target}), as_json)
            return 0
        if args.cmd == "press":
            emit(rpc(session, "press", {"key": args.key, "target": args.target}), as_json)
            return 0
        if args.cmd == "hover":
            emit(rpc(session, "hover", {"target": args.target}), as_json)
            return 0
        if args.cmd == "check":
            emit(rpc(session, "check", {"target": args.target}), as_json)
            return 0
        if args.cmd == "uncheck":
            emit(rpc(session, "uncheck", {"target": args.target}), as_json)
            return 0
        if args.cmd == "select":
            emit(rpc(session, "select", {"target": args.target, "value": args.value}), as_json)
            return 0
        if args.cmd == "snapshot":
            emit(rpc(session, "snapshot", {"raw": args.raw}), as_json)
            return 0
        if args.cmd == "screenshot":
            emit(rpc(session, "screenshot", {"path": args.path, "full_page": args.full}), as_json)
            return 0
        if args.cmd == "console":
            emit(rpc(session, "console", {"level": args.level, "clear": args.clear}), as_json)
            return 0
        if args.cmd == "network":
            emit(
                rpc(
                    session,
                    "network",
                    {"failed_only": args.failed, "clear": args.clear, "limit": args.limit},
                ),
                as_json,
            )
            return 0
        if args.cmd == "eval":
            emit(rpc(session, "eval", {"js": args.js}), as_json)
            return 0
        if args.cmd == "text":
            emit(rpc(session, "text"), as_json)
            return 0
        if args.cmd == "content":
            emit(rpc(session, "content", {"max": args.max}), as_json)
            return 0
        if args.cmd == "wait":
            a: dict[str, Any] = {"timeout": args.timeout}
            if args.ms is not None:
                a["ms"] = args.ms
            if args.selector:
                a["selector"] = args.selector
            if args.text:
                a["text"] = args.text
            if args.url:
                a["url"] = args.url
            emit(rpc(session, "wait", a), as_json)
            return 0
        if args.cmd == "cookies":
            emit(
                rpc(session, "cookies", {"action": args.action or "list", "path": args.path}),
                as_json,
            )
            return 0
        if args.cmd == "state":
            emit(rpc(session, "state", {"action": args.action, "path": args.path}), as_json)
            return 0
        if args.cmd == "auth":
            print(
                "Opening headed browser for manual authentication...\n"
                "1) Complete login / CAPTCHA / 2FA in the window\n"
                "2) Return here and press ENTER\n"
                "Cookies are saved; browser returns headless unless --keep-headed.\n"
            )
            meta = load_meta(session)
            if not meta or not is_port_open(int(meta["port"])):
                start_daemon(session, headed=True, url=args.url)
            else:
                rpc(session, "set_headed", {"headed": True})
                if args.url:
                    rpc(session, "goto", {"url": args.url})
            try:
                input("Press ENTER when authentication is done... ")
            except EOFError:
                print(
                    f"No stdin. Waiting for: agentic-browser -s {session} auth-ready\n"
                    f"(timeout {args.timeout}s)"
                )
                ready = session_dir(session) / "user_ready.flag"
                deadline = time.time() + args.timeout
                while time.time() < deadline:
                    if ready.exists():
                        ready.unlink(missing_ok=True)
                        break
                    time.sleep(0.5)
                else:
                    raise RuntimeError("auth timed out waiting for user")
            data = rpc(session, "state", {"action": "save"})
            if not args.keep_headed:
                data = rpc(session, "set_headed", {"headed": False})
                data["returned_headless"] = True
            data["auth_saved"] = True
            emit(data, as_json)
            return 0
        if args.cmd == "auth-ready":
            emit(rpc(session, "user_ready"), as_json)
            return 0
        if args.cmd == "headed":
            emit(rpc(session, "set_headed", {"headed": args.mode == "on"}), as_json)
            return 0
        if args.cmd == "tabs":
            emit(rpc(session, "tabs"), as_json)
            return 0
        if args.cmd == "tab":
            emit(rpc(session, "tab", {"index": args.index}), as_json)
            return 0
        if args.cmd == "new-tab":
            emit(rpc(session, "new_tab", {"url": args.url}), as_json)
            return 0
        if args.cmd == "resize":
            emit(rpc(session, "resize", {"width": args.width, "height": args.height}), as_json)
            return 0

        parser.error(f"unknown command {args.cmd}")
        return 2
    except BrokenPipeError:
        return 0
    except Exception as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
