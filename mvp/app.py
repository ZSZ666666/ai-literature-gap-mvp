"""Local MVP server: upload -> parse -> evidence -> gaps -> topic cards -> export.

Run:  cd mvp && python3 app.py        (default http://0.0.0.0:8000)
      PORT=8010 python3 app.py
      HOST=127.0.0.1 python3 app.py   (local-only binding)
No external API. Data stays in mvp/data/projects/<id>/.
"""
from __future__ import annotations

import json
import mimetypes
import os
import re
import shutil
import threading
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import quote, unquote, urlparse

import engine

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data" / "projects"
STATIC = ROOT / "static"
SAMPLES = ROOT / "samples"
DATA.mkdir(parents=True, exist_ok=True)
LOCK = threading.Lock()
MAX_FILE = 50 * 1024 * 1024


def now():
    return time.strftime("%Y-%m-%d %H:%M:%S")


def new_id():
    return uuid.uuid4().hex[:12]


def project_dir(pid: str) -> Path:
    return DATA / pid


def project_path(pid: str) -> Path:
    return project_dir(pid) / "project.json"


def load_project(pid: str):
    path = project_path(pid)
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def save_project(project):
    pdir = project_dir(project["id"])
    (pdir / "files").mkdir(parents=True, exist_ok=True)
    (pdir / "exports").mkdir(parents=True, exist_ok=True)
    project_path(project["id"]).write_text(
        json.dumps(project, ensure_ascii=False, indent=2), encoding="utf-8"
    )


def reset_analysis(project):
    """Drop parse/evidence/gap/card state after the file set changes."""
    project["docs"] = []
    project["evidence"] = []
    project["gaps"] = []
    project["selected_gap_ids"] = []
    project["cards"] = []
    project["coverage"] = {"success": 0, "failed": 0, "duplicate": 0, "skipped": 0, "details": []}
    project["matrix"] = []
    project["exported_at"] = ""


def delete_stored_file(project, rec):
    """Delete the stored copy only if it sits under this project's files/ dir."""
    try:
        root = (project_dir(project["id"]) / "files").resolve()
        target = Path(rec.get("path", "")).resolve()
        if str(target).startswith(str(root) + os.sep) and target.is_file():
            target.unlink()
    except OSError:
        pass


def public_project(project):
    """Strip internal paths/blocks from the API response."""
    out = dict(project)
    docs = []
    for d in project.get("docs", []):
        item = {k: v for k, v in d.items() if k not in ("blocks", "path")}
        docs.append(item)
    out["docs"] = docs
    return out


def safe_name(name: str) -> str:
    name = (name or "file").replace("\\", "/").split("/")[-1]
    name = re.sub(r"[\\/:*?\"<>|]+", "_", name).strip() or "file"
    return name[:120]


def make_project(payload):
    pid = new_id()
    p = {
        "id": pid,
        "name": payload.get("name") or payload.get("direction") or "未命名项目",
        "direction": (payload.get("direction") or "").strip(),
        "discipline": (payload.get("discipline") or "").strip(),
        "language": payload.get("language") or "中英混合（英文略多）",
        "doc_type": payload.get("doc_type") or "期刊论文",
        "created_at": now(),
        "version": "v0.4",
        "files": [],
        "docs": [],
        "evidence": [],
        "gaps": [],
        "selected_gap_ids": [],
        "cards": [],
        "coverage": {"success": 0, "failed": 0, "duplicate": 0, "skipped": 0, "details": []},
        "matrix": [],
        "exported_at": "",
    }
    save_project(p)
    return p


def add_file_record(project, filename: str, data: bytes, fmt: str):
    fdir = project_dir(project["id"]) / "files"
    fdir.mkdir(parents=True, exist_ok=True)
    fid = "f" + uuid.uuid4().hex[:10]
    stored = "%s_%s" % (fid, safe_name(filename))
    path = fdir / stored
    path.write_bytes(data)
    rec = {
        "id": fid,
        "filename": safe_name(filename),
        "path": str(path),
        "size": len(data),
        "format": fmt,
    }
    project["files"].append(rec)
    return rec


def add_samples(project):
    if not SAMPLES.exists():
        return []
    added = []
    for path in sorted(SAMPLES.glob("*.txt")):
        data = path.read_bytes()
        rec = add_file_record(project, path.name, data, "txt")
        added.append(rec)
    save_project(project)
    return added


class Handler(BaseHTTPRequestHandler):
    server_version = "GapMVP/0.4"

    def log_message(self, fmt, *args):  # quieter logs
        if os.environ.get("MVP_VERBOSE"):
            super().log_message(fmt, *args)

    # ---------- helpers ----------
    def send_json(self, obj, status=200):
        data = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def error(self, msg, status=400):
        self.send_json({"ok": False, "error": str(msg)}, status)

    def read_json(self):
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length else b"{}"
        if not raw:
            return {}
        return json.loads(raw.decode("utf-8"))

    def read_multipart(self):
        """Parse multipart/form-data from the request body (stdlib only).

        Replaces the removed cgi.FieldStorage (gone in Python 3.13).
        Returns [(filename, bytes), ...] for file parts only.
        """
        ctype = self.headers.get("Content-Type") or ""
        m = re.search(r'boundary=(?:"([^"]+)"|([^;,\s]+))', ctype, re.IGNORECASE)
        if not m or "multipart/form-data" not in ctype.lower():
            return []
        boundary = (m.group(1) or m.group(2)).encode("utf-8")
        length = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(length) if length else b""
        files = []
        delim = b"--" + boundary
        for part in body.split(delim):
            part = part.strip(b"\r\n")
            if not part or part == b"--":
                continue
            head, _, payload = part.partition(b"\r\n\r\n")
            if not _:
                continue
            head = head.decode("utf-8", "replace")
            fm = re.search(r'filename="([^"]*)"', head)
            if not fm or not fm.group(1):
                continue
            filename = unquote(fm.group(1))
            files.append((safe_name(filename), payload))
        return files

    def serve_file(self, path: Path, download_name=None):
        if not path.exists() or not path.is_file():
            self.error("文件不存在", 404)
            return
        ctype = mimetypes.guess_type(str(path))[0] or "application/octet-stream"
        data = path.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        if download_name:
            ascii_name = re.sub(r"[^A-Za-z0-9._-]", "_", download_name)[:100] or "download"
            self.send_header(
                "Content-Disposition",
                "attachment; filename=\"%s\"; filename*=UTF-8''%s"
                % (ascii_name, quote(download_name, safe="")),
            )
        self.end_headers()
        self.wfile.write(data)

    # ---------- GET ----------
    def do_GET(self):
        path = urlparse(self.path).path
        if path == "/api/health":
            self.send_json({"ok": True, "version": "v0.4", "time": now()})
            return
        m = re.match(r"^/api/projects/([^/]+)$", path)
        if m:
            p = load_project(m.group(1))
            if not p:
                self.error("项目不存在", 404)
                return
            self.send_json({"ok": True, "project": public_project(p)})
            return
        m = re.match(r"^/api/projects/([^/]+)/evidence/([^/]+)$", path)
        if m:
            p = load_project(m.group(1))
            if not p:
                self.error("项目不存在", 404)
                return
            e = next((x for x in p.get("evidence", []) if x["id"] == m.group(2)), None)
            if not e:
                self.error("证据不存在", 404)
                return
            doc = next((d for d in p.get("docs", []) if d["id"] == e["doc_id"]), None)
            out = dict(e)
            out["doc_filename"] = doc["filename"] if doc else e["doc_id"]
            self.send_json({"ok": True, "evidence": out})
            return
        m = re.match(r"^/api/projects/([^/]+)/download/(.+)$", path)
        if m:
            p = load_project(m.group(1))
            if not p:
                self.error("项目不存在", 404)
                return
            name = safe_name(unquote(m.group(2)))
            target = project_dir(m.group(1)) / "exports" / name
            self.serve_file(target, name)
            return
        # static
        if path in ("/", "/index.html"):
            self.serve_file(STATIC / "index.html")
            return
        if path.startswith("/static/"):
            rel = path[len("/static/"):]
            target = (STATIC / rel).resolve()
            if not str(target).startswith(str(STATIC.resolve())):
                self.error("非法路径", 400)
                return
            self.serve_file(target)
            return
        self.error("Not found", 404)

    # ---------- POST ----------
    def do_POST(self):
        path = urlparse(self.path).path
        try:
            if path == "/api/projects":
                payload = self.read_json()
                p = make_project(payload)
                self.send_json({"ok": True, "project": public_project(p)})
                return
            m = re.match(r"^/api/projects/([^/]+)/samples$", path)
            if m:
                p = load_project(m.group(1))
                if not p:
                    self.error("项目不存在", 404)
                    return
                added = add_samples(p)
                self.send_json({"ok": True, "added": len(added), "project": public_project(p)})
                return
            m = re.match(r"^/api/projects/([^/]+)/files$", path)
            if m:
                p = load_project(m.group(1))
                if not p:
                    self.error("项目不存在", 404)
                    return
                files = self.read_multipart()
                if not files:
                    self.error("没有收到文件")
                    return
                added = 0
                for filename, data in files:
                    if len(data) > MAX_FILE:
                        self.error("文件超过 50MB：%s" % filename)
                        return
                    fmt = Path(filename).suffix.lower().lstrip(".")
                    add_file_record(p, filename, data, fmt)
                    added += 1
                save_project(p)
                self.send_json({"ok": True, "added": added, "project": public_project(p)})
                return
            m = re.match(r"^/api/projects/([^/]+)/parse$", path)
            if m:
                p = load_project(m.group(1))
                if not p:
                    self.error("项目不存在", 404)
                    return
                if not p.get("files"):
                    self.error("请先上传文献或载入示例文献")
                    return
                docs, evidence, coverage = engine.parse_files(p["files"])
                p["docs"] = docs
                p["evidence"] = evidence
                p["coverage"] = coverage
                p["matrix"] = engine.build_matrix(
                    [d for d in docs if d.get("status") == "parsed"], evidence
                )
                p["gaps"] = []
                p["selected_gap_ids"] = []
                p["cards"] = []
                p["exported_at"] = ""
                save_project(p)
                self.send_json({"ok": True, "project": public_project(p)})
                return
            m = re.match(r"^/api/projects/([^/]+)/gaps$", path)
            if m:
                p = load_project(m.group(1))
                if not p:
                    self.error("项目不存在", 404)
                    return
                if not p.get("evidence"):
                    self.error("没有可用证据，请先解析出文本型文献")
                    return
                payload = self.read_json()
                if p.get("gaps") and not payload.get("confirm"):
                    self.error("已存在缺口；重新生成会覆盖当前缺口并清空选题卡，请确认", 409)
                    return
                p["gaps"] = engine.find_gaps(p["evidence"], p.get("docs", []))
                p["selected_gap_ids"] = []
                p["cards"] = []
                p["exported_at"] = ""
                save_project(p)
                self.send_json({"ok": True, "gaps": p["gaps"], "project": public_project(p)})
                return
            m = re.match(r"^/api/projects/([^/]+)/topics$", path)
            if m:
                p = load_project(m.group(1))
                if not p:
                    self.error("项目不存在", 404)
                    return
                payload = self.read_json()
                ids = payload.get("gap_ids") or []
                selected = [g for g in p.get("gaps", []) if g["id"] in ids]
                if not selected:
                    self.error("请至少选择 1 条缺口")
                    return
                p["cards"] = engine.build_cards(selected, p.get("evidence", []))
                save_project(p)
                self.send_json({"ok": True, "cards": p["cards"], "project": public_project(p)})
                return
            m = re.match(r"^/api/projects/([^/]+)/export$", path)
            if m:
                p = load_project(m.group(1))
                if not p:
                    self.error("项目不存在", 404)
                    return
                payload = self.read_json()
                fmt = payload.get("format", "md")
                sections = payload.get("sections") or {}
                p["exported_at"] = now()
                if fmt == "word":
                    content = engine.build_word_html(p, sections)
                    ext = "doc"
                else:
                    content = engine.build_markdown(p, sections)
                    ext = "md"
                base = re.sub(r"[\\/:*?\"<>|]+", "_", p.get("direction") or "文献分析")[:40]
                name = "%s_缺口与选题_%s_v0.4.%s" % (
                    base, time.strftime("%Y%m%d"), ext
                )
                outdir = project_dir(p["id"]) / "exports"
                outdir.mkdir(parents=True, exist_ok=True)
                (outdir / name).write_text(content, encoding="utf-8")
                save_project(p)
                self.send_json({
                    "ok": True,
                    "filename": name,
                    "url": "/api/projects/%s/download/%s" % (p["id"], quote(name, safe="")),
                    "content": content,
                })
                return
            self.error("Not found", 404)
        except json.JSONDecodeError:
            self.error("请求 JSON 格式错误")
        except Exception as exc:  # noqa: BLE001 - return actionable error
            self.error("服务器错误：%s" % exc, 500)

    # ---------- PATCH ----------
    def do_PATCH(self):
        path = urlparse(self.path).path
        m = re.match(r"^/api/projects/([^/]+)/gaps$", path)
        if m:
            p = load_project(m.group(1))
            if not p:
                self.error("项目不存在", 404)
                return
            try:
                payload = self.read_json()
            except json.JSONDecodeError:
                self.error("请求 JSON 格式错误")
                return
            if isinstance(payload.get("gaps"), list):
                p["gaps"] = payload["gaps"]
            if isinstance(payload.get("selected_gap_ids"), list):
                p["selected_gap_ids"] = payload["selected_gap_ids"]
            save_project(p)
            self.send_json({"ok": True, "project": public_project(p)})
            return
        m = re.match(r"^/api/projects/([^/]+)/topics/([^/]+)$", path)
        if not m:
            self.error("Not found", 404)
            return
        p = load_project(m.group(1))
        if not p:
            self.error("项目不存在", 404)
            return
        card = next((c for c in p.get("cards", []) if c["id"] == m.group(2)), None)
        if not card:
            self.error("选题卡不存在", 404)
            return
        try:
            payload = self.read_json()
        except json.JSONDecodeError:
            self.error("请求 JSON 格式错误")
            return
        for key in ("title", "question", "innovation", "design", "feasibility", "risks", "keywords"):
            if key in payload:
                card[key] = str(payload[key])
        if not card.get("title", "").strip() or not card.get("question", "").strip():
            self.error("题目和研究问题不能为空")
            return
        card["status"] = "已保存"
        save_project(p)
        self.send_json({"ok": True, "card": card})


    # ---------- DELETE ----------
    def do_DELETE(self):
        path = urlparse(self.path).path
        try:
            m = re.match(r"^/api/projects/([^/]+)/files/([^/]+)$", path)
            if m:
                p = load_project(m.group(1))
                if not p:
                    self.error("项目不存在", 404)
                    return
                rec = next((f for f in p.get("files", []) if f["id"] == m.group(2)), None)
                if not rec:
                    self.error("文件不存在", 404)
                    return
                delete_stored_file(p, rec)
                p["files"] = [f for f in p["files"] if f["id"] != rec["id"]]
                reset_analysis(p)
                save_project(p)
                self.send_json({"ok": True, "project": public_project(p)})
                return
            m = re.match(r"^/api/projects/([^/]+)/files$", path)
            if m:
                p = load_project(m.group(1))
                if not p:
                    self.error("项目不存在", 404)
                    return
                for rec in list(p.get("files", [])):
                    delete_stored_file(p, rec)
                p["files"] = []
                reset_analysis(p)
                save_project(p)
                self.send_json({"ok": True, "project": public_project(p)})
                return
            self.error("Not found", 404)
        except Exception as exc:  # noqa: BLE001 - return actionable error
            self.error("服务器错误：%s" % exc, 500)


class Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True


def main():
    port = int(os.environ.get("PORT", "8000"))
    host = os.environ.get("HOST", "0.0.0.0")
    server = Server((host, port), Handler)
    print("MVP running at http://%s:%d" % (host, port), flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
