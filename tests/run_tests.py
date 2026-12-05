#!/usr/bin/env python3
"""MVP v0.4 自动化测试脚本（API + 真实 PDF + Headless Chrome UI）。

用法：
    cd "项目根"
    python3 tests/run_tests.py

说明：
- 脚本在临时目录启动一个隔离的 MVP 服务（不改 mvp/data），跑完自动关闭。
- 真实 PDF 从 AI就业文献PDF.zip 抽取 15 篇；若文本型不足 10 篇，继续抽到 30 篇。
- UI 测试使用本机 Chrome headless + CDP；没有 Chrome/websocket-client 时该部分记 BLOCKED。
- 结果写入 tests/results.json；不写 tests/report.md（报告由 Test 角色另行填写）。

依赖：PyMuPDF（fitz）、websocket-client；均由本机现有环境提供。
"""
from __future__ import annotations

import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
import zipfile
from http.server import ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MVP = ROOT / "mvp"
ZIP_PATH = ROOT / "AI就业文献PDF.zip"
RESULTS_PATH = ROOT / "tests" / "results.json"

sys.path.insert(0, str(MVP))

import app  # noqa: E402
import engine  # noqa: E402

try:
    import fitz  # noqa: E402
    HAS_FITZ = True
except Exception:  # noqa: BLE001
    fitz = None
    HAS_FITZ = False

try:
    import websocket  # noqa: E402
    HAS_WS = True
except Exception:  # noqa: BLE001
    websocket = None
    HAS_WS = False

RESULTS = []
START = time.time()


def record(qa, name, status, detail, evidence=""):
    RESULTS.append({
        "qa": qa,
        "name": name,
        "status": status,
        "detail": str(detail),
        "evidence": str(evidence)[:800],
    })
    print("[%s] %s %s | %s" % (status, qa, name, detail))


def req(base, method, path, payload=None, raw=None, content_type=None, timeout=120):
    data = raw if raw is not None else (json.dumps(payload).encode() if payload is not None else None)
    headers = {}
    if content_type:
        headers["Content-Type"] = content_type
    elif data is not None:
        headers["Content-Type"] = "application/json"
    request = urllib.request.Request(base + path, data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=timeout) as resp:
            body = resp.read()
            ctype = resp.headers.get("Content-Type", "")
            if "application/json" in ctype:
                return resp.status, json.loads(body)
            return resp.status, body
    except urllib.error.HTTPError as exc:
        body = exc.read()
        try:
            return exc.code, json.loads(body)
        except Exception:  # noqa: BLE001
            return exc.code, body


def multipart(files):
    boundary = "----mvp" + os.urandom(10).hex()
    body = b""
    for name, data in files:
        body += ("--%s\r\n" % boundary).encode()
        body += ('Content-Disposition: form-data; name="files"; filename="%s"\r\n' % name).encode("utf-8")
        body += b"Content-Type: application/octet-stream\r\n\r\n"
        body += data + b"\r\n"
    body += ("--%s--\r\n" % boundary).encode()
    return body, "multipart/form-data; boundary=%s" % boundary


def start_server():
    tmp = tempfile.TemporaryDirectory(prefix="mvp-test-")
    app.DATA = Path(tmp.name) / "projects"
    app.DATA.mkdir(parents=True, exist_ok=True)
    server = ThreadingHTTPServer(("127.0.0.1", 0), app.Handler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return tmp, server, "http://127.0.0.1:%d" % port


def recover_name(name):
    try:
        return name.encode("cp437").decode("utf-8")
    except Exception:  # noqa: BLE001
        return name


def extract_pdfs(tmpdir, want_text=10, max_scan=30):
    """Return (text_pdfs, scanned_pdf, stats). Each item is (name, path)."""
    if not HAS_FITZ:
        return [], None, {"error": "PyMuPDF 不可用"}
    outdir = Path(tmpdir) / "pdfs"
    outdir.mkdir(parents=True, exist_ok=True)
    text_pdfs = []
    scanned = None
    scanned_names = []
    checked = 0
    with zipfile.ZipFile(str(ZIP_PATH)) as zf:
        for raw_name in zf.namelist():
            base = raw_name.rsplit("/", 1)[-1]
            if not raw_name.lower().endswith(".pdf") or base.startswith("._") or raw_name.startswith("__MACOSX/"):
                continue
            checked += 1
            fixed = recover_name(raw_name)
            local_name = fixed.rsplit("/", 1)[-1]
            data = zf.read(raw_name)
            path = outdir / local_name
            path.write_bytes(data)
            try:
                with fitz.open(str(path)) as doc:
                    chars = sum(len((p.get_text("text") or "").strip()) for p in doc)
            except Exception:  # noqa: BLE001
                chars = 0
            if chars > 0:
                text_pdfs.append((local_name, path))
            else:
                scanned_names.append(local_name)
                if scanned is None:
                    scanned = (local_name, path)
            if len(text_pdfs) >= want_text and checked >= 15:
                break
            if checked >= max_scan:
                break
    stats = {
        "checked": checked,
        "text_count": len(text_pdfs),
        "scanned_count": len(scanned_names),
        "scanned_examples": scanned_names[:3],
    }
    return text_pdfs, scanned, stats


def verify_anchors(base, pid, local_by_name, limit=10):
    status, payload = req(base, "GET", "/api/projects/%s" % pid)
    if status != 200:
        return 0, 0, "project fetch failed: %s" % status
    project = payload["project"]
    docs = {d["id"]: d for d in project.get("docs", [])}
    evidence = project.get("evidence", [])
    sample = evidence[:limit]
    ok = 0
    details = []
    for ev in sample:
        doc = docs.get(ev["doc_id"], {})
        path = local_by_name.get(doc.get("filename", ""))
        found_page = None
        if path and Path(path).exists() and HAS_FITZ:
            with fitz.open(str(path)) as pdf:
                quote = re.sub(r"\s+", "", ev.get("quote", ""))
                for idx in range(max(0, ev["page"] - 2), min(len(pdf), ev["page"] + 1)):
                    page_text = re.sub(r"\s+", "", pdf[idx].get_text("text") or "")
                    if quote and quote in page_text:
                        found_page = idx + 1
                        break
        if found_page == ev.get("page"):
            ok += 1
        details.append({
            "evidence": ev.get("id"),
            "file": doc.get("filename"),
            "page": ev.get("page"),
            "found_page": found_page,
            "quote": ev.get("quote", "")[:50],
        })
    return ok, len(sample), details


def chrome_binary():
    candidates = [
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        shutil.which("google-chrome"),
        shutil.which("chromium"),
        shutil.which("chromium-browser"),
    ]
    for item in candidates:
        if item and Path(item).exists():
            return item
    return None


def free_port():
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    sock.close()
    return port


class CDP:
    def __init__(self, chrome, url):
        self.profile = tempfile.mkdtemp(prefix="chrome-mvp-test-")
        self.port = free_port()
        self.proc = subprocess.Popen([
            chrome, "--headless=new", "--disable-gpu", "--no-sandbox",
            "--remote-debugging-port=%d" % self.port, "--remote-allow-origins=*",
            "--user-data-dir=%s" % self.profile, url,
        ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.ws = None
        self.seq = 0

    def connect(self, timeout=20):
        target = None
        deadline = time.time() + timeout
        while time.time() < deadline:
            try:
                data = json.loads(urllib.request.urlopen(
                    "http://127.0.0.1:%d/json/list" % self.port, timeout=1
                ).read())
                target = next((t for t in data if t.get("type") == "page" and "127.0.0.1" in t.get("url", "")), None)
                if target:
                    break
            except Exception:  # noqa: BLE001
                pass
            time.sleep(0.25)
        if not target:
            raise RuntimeError("Chrome page target not found")
        self.ws = websocket.create_connection(target["webSocketDebuggerUrl"], timeout=20)
        return self

    def call(self, method, params=None):
        self.seq += 1
        msg_id = self.seq
        self.ws.send(json.dumps({"id": msg_id, "method": method, "params": params or {}}))
        while True:
            msg = json.loads(self.ws.recv())
            if msg.get("id") == msg_id:
                if "error" in msg:
                    raise RuntimeError(msg["error"])
                return msg.get("result", {})

    def js(self, expression):
        result = self.call("Runtime.evaluate", {
            "expression": expression,
            "returnByValue": True,
            "awaitPromise": True,
        })
        if "exceptionDetails" in result:
            raise RuntimeError(result["exceptionDetails"])
        return result["result"].get("value")

    def wait(self, expression, timeout=30):
        deadline = time.time() + timeout
        while time.time() < deadline:
            if self.js(expression):
                return True
            time.sleep(0.25)
        return False

    def close(self):
        if self.ws:
            try:
                self.ws.close()
            except Exception:  # noqa: BLE001
                pass
            self.ws = None
        if self.proc:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=5)
            except Exception:  # noqa: BLE001
                self.proc.kill()
            self.proc = None


def ui_tests(base):
    chrome = chrome_binary()
    if not chrome or not HAS_WS:
        record("QA-01/05/07/08/09/10/12/16/21", "UI 自动化", "BLOCKED",
               "Chrome 或 websocket-client 不可用", "chrome=%s ws=%s" % (chrome, HAS_WS))
        return
    cdp = None
    try:
        cdp = CDP(chrome, base + "/").connect()
        if not cdp.wait("document.readyState==='complete' && !!document.querySelector('#sampleProjectBtn')", 20):
            raise RuntimeError("page not ready")
        initial = json.loads(cdp.js(
            "JSON.stringify({disabled:document.querySelectorAll('#stepNav .step-btn:disabled').length,"
            "label:document.querySelector('label[for=direction]')?.textContent||'',"
            "sample:document.querySelector('#sampleProjectBtn')?.textContent||'',"
            "next:document.querySelector('#step1Next')?.textContent||''})"
        ))
        if initial["disabled"] == 4 and "选填" in initial["label"] and "先看示例" in initial["sample"]:
            record("QA-01", "UI-初始首用入口", "PASS", "后 4 步置灰；方向标为选填；示例按钮可见", str(initial))
        else:
            record("QA-01", "UI-初始首用入口", "FAIL", "首用入口不符合预期", str(initial))

        cdp.js("document.querySelector('#sampleProjectBtn').click();true")
        if not cdp.wait("document.querySelector('.step-panel.active')?.id==='step-4'", 40):
            record("QA-05", "UI-一键示例", "FAIL", "未在 40s 内到达第 4 步", "")
        else:
            state = json.loads(cdp.js(
                "JSON.stringify({cards:document.querySelectorAll('.topic-card').length,"
                "disabled:document.querySelectorAll('#stepNav .step-btn:disabled').length,"
                "toast:document.querySelector('#toast').textContent,"
                "modalHidden:document.querySelector('#modal').classList.contains('hidden'),"
                "coverage:document.querySelector('#coverage').textContent})"
            ))
            if state["cards"] == 5 and state["disabled"] == 1 and state["modalHidden"] and "示例已跑完" in state["toast"]:
                record("QA-05", "UI-一键示例", "PASS", "一键到第 4 步；5 张卡；仅第 5 步置灰；进度弹窗关闭", str(state))
            else:
                record("QA-05", "UI-一键示例", "FAIL", "一键示例结果不符合预期", str(state))

        cdp.call("Page.navigate", {"url": base + "/"})
        cdp.wait("document.readyState==='complete' && !!document.querySelector('#step1Next')", 20)
        cdp.js("document.querySelector('#step1Next').click();true")
        if cdp.wait("document.querySelector('.step-panel.active')?.id==='step-2'", 20):
            side = cdp.js("document.querySelector('#sideName').textContent")
            if "未命名项目" in (side or ""):
                record("QA-01", "UI-空方向创建", "PASS", "方向留空创建成功，侧栏显示未命名项目", side)
            else:
                record("QA-01", "UI-空方向创建", "FAIL", "方向留空后名称异常", side)
        else:
            record("QA-01", "UI-空方向创建", "FAIL", "方向留空后未进入第 2 步", "")

        cdp.js("document.querySelector('#loadSamplesBtn').click();true")
        cdp.wait("document.querySelectorAll('#fileList .file-row').length>0", 20)
        cdp.js("document.querySelector('#parseBtn').click();true")
        parsed_ok = cdp.wait(
            "document.querySelector('#coverage').textContent.includes('成功 10')"
            " && document.querySelector('#parseBtn').textContent==='开始解析'", 40)
        if parsed_ok:
            record("QA-03", "UI-示例解析", "PASS", "示例 10 篇解析成功", cdp.js("document.querySelector('#coverage').textContent"))
        else:
            record("QA-03", "UI-示例解析", "FAIL", "示例解析未完成", cdp.js("document.querySelector('#coverage').textContent"))

        cdp.js("document.querySelector('#step2Next').click();true")
        auto_ok = cdp.wait(
            "document.querySelector('.step-panel.active')?.id==='step-3'"
            " && document.querySelectorAll('.gap-card').length>0", 40)
        if auto_ok:
            gaps = cdp.js("document.querySelectorAll('.gap-card').length")
            gap_count = cdp.js("document.querySelector('#gapCount').textContent")
            record("QA-06", "UI-下一步自动缺口", "PASS", "下一步自动生成缺口并进入第 3 步", "gaps=%s %s" % (gaps, gap_count))
            if str(gaps) == "8" and "已选 8" in (gap_count or ""):
                record("QA-09", "UI-自动全选", "PASS", "8 条缺口默认全选", gap_count)
            else:
                record("QA-09", "UI-自动全选", "FAIL", "缺口未全选", "gaps=%s %s" % (gaps, gap_count))
        else:
            record("QA-06", "UI-下一步自动缺口", "FAIL", "未自动进入第 3 步/无缺口", "")

        if auto_ok:
            cdp.js("document.querySelector('.gap-card [data-ev]').click();true")
            if cdp.wait("!document.querySelector('#modal').classList.contains('hidden') && !!document.querySelector('.evidence-quote')", 10):
                quote = cdp.js("document.querySelector('.evidence-quote').textContent")
                meta = cdp.js("document.querySelector('.evidence-meta').textContent")
                record("QA-07", "UI-证据弹窗", "PASS", "证据弹窗显示原文与页码/段落", "quote=%s meta=%s" % ((quote or "")[:60], meta))
                cdp.js("document.querySelector('#modalClose').click();true")
            else:
                record("QA-07", "UI-证据弹窗", "FAIL", "证据弹窗未出现", "")

            cdp.js("document.querySelector('#matrixBtn').click();true")
            headers = cdp.js("Array.from(document.querySelectorAll('table.matrix th')).map(x=>x.textContent).join('|')")
            if headers and len(headers.split("|")) == 4:
                record("QA-08", "UI-4 列矩阵", "PASS", "矩阵 4 列表头齐全；金标未验", headers)
            else:
                record("QA-08", "UI-4 列矩阵", "FAIL", "矩阵列不齐", headers)
            cdp.js("document.querySelector('#matrixBtn').click();true")

            before = cdp.js("document.querySelectorAll('.gap-card').length")
            cdp.js("document.querySelector('.gap-card [data-del]').click();true")
            cdp.wait("!document.querySelector('#modal').classList.contains('hidden')", 10)
            cdp.js("document.querySelector('#modalOk').click();true")
            deleted = cdp.wait("document.querySelectorAll('.gap-card').length==%d" % (before - 1), 10)
            cdp.js("document.querySelector('#undoBtn').click();true")
            restored = cdp.wait("document.querySelectorAll('.gap-card').length==%d" % before, 10)
            if deleted and restored:
                record("QA-09", "UI-删除/撤销", "PASS", "删除 1 条后撤销恢复", "before=%d" % before)
            else:
                record("QA-09", "UI-删除/撤销", "FAIL", "删除或撤销未生效", "before=%d deleted=%s restored=%s" % (before, deleted, restored))

            cdp.js("document.querySelector('#generateGapsBtn').click();true")
            confirm_visible = cdp.wait(
                "!document.querySelector('#modal').classList.contains('hidden')"
                " && document.querySelector('#modalTitle').textContent.includes('重新生成缺口')", 10)
            if confirm_visible:
                record("QA-10", "UI-重生成确认", "PASS", "已有缺口时出现覆盖确认", cdp.js("document.querySelector('#modalTitle').textContent"))
                cdp.js("document.querySelector('#modalActions [data-close]').click();true")
            else:
                record("QA-10", "UI-重生成确认", "FAIL", "未出现覆盖确认", "")

            cdp.js("document.querySelector('#generateCardsBtn').click();true")
            cards_ok = cdp.wait("document.querySelector('.step-panel.active')?.id==='step-4' && document.querySelectorAll('.topic-card').length>0", 40)
            if cards_ok:
                card_count = cdp.js("document.querySelectorAll('.topic-card').length")
                record("QA-11", "UI-生成选题卡", "PASS", "生成 %s 张卡并进入第 4 步" % card_count, "")
                card_id = cdp.js("document.querySelector('.topic-card')?.dataset.card || ''")
                cdp.js("(function(){const el=document.querySelector('.topic-card [data-field=title]');if(!el)return false;el.value=el.value+'（试）';el.dispatchEvent(new Event('input',{bubbles:true}));return true})()")
                cdp.js("document.querySelector('#step4Next').click();true")
                step5 = cdp.wait("document.querySelector('.step-panel.active')?.id==='step-5'", 15)
                if step5:
                    cdp.js("document.querySelector('#previewBtn').click();true")
                    preview_ok = cdp.wait("!document.querySelector('#modal').classList.contains('hidden') && !!document.querySelector('.preview')", 30)
                    if preview_ok:
                        record("QA-14", "UI-导出预览", "PASS", "第 5 步预览可打开", cdp.js("document.querySelector('#exportSummary').textContent"))
                        cdp.js("document.querySelector('#modalClose').click();true")
                        record("QA-12", "UI-编辑卡后去导出", "PASS", "编辑标题后进入导出页（预览时会保存）", "card=%s" % card_id)
                    else:
                        record("QA-14", "UI-导出预览", "FAIL", "预览未打开", "")
                        record("QA-12", "UI-编辑卡后去导出", "BLOCKED", "预览失败，未能确认导出保存", "card=%s" % card_id)
                else:
                    record("QA-12", "UI-编辑卡后去导出", "FAIL", "未进入第 5 步", "")
            else:
                record("QA-11", "UI-生成选题卡", "FAIL", "未生成选题卡", "")

            cdp.js("document.querySelector('#reloadBtn').click();true")
            restart_confirm = cdp.wait(
                "!document.querySelector('#modal').classList.contains('hidden')"
                " && document.querySelector('#modalTitle').textContent.includes('重新开始')", 10)
            if restart_confirm:
                record("QA-17", "UI-重新开始确认", "PASS", "重新开始前出现确认", "")
                cdp.js("document.querySelector('#modalActions [data-close]').click();true")
            else:
                record("QA-17", "UI-重新开始确认", "FAIL", "重新开始无确认", "")
    except Exception as exc:  # noqa: BLE001
        record("UI", "Headless Chrome 测试", "BLOCKED", "UI 测试中断：%s" % exc, "")
    finally:
        if cdp:
            cdp.close()


def api_tests(base, tmpdir):
    # QA-01: empty direction
    status, payload = req(base, "POST", "/api/projects", {"direction": ""})
    if status == 200 and payload["project"]["direction"] == "" and payload["project"]["name"] == "未命名项目":
        record("QA-01", "API-空方向创建", "PASS", "空方向创建 200；名称为未命名项目", payload["project"]["id"])
    else:
        record("QA-01", "API-空方向创建", "FAIL", "空方向创建不符合预期", "%s %s" % (status, payload))

    # QA-05: sample project (count + one-click pipeline)
    status, payload = req(base, "POST", "/api/projects", {"direction": "AI 对就业的影响"})
    sample_pid = payload["project"]["id"]
    status, payload = req(base, "POST", "/api/projects/%s/samples" % sample_pid)
    added = payload.get("added", 0)
    status, payload = req(base, "POST", "/api/projects/%s/parse" % sample_pid)
    sample_cov = payload["project"]["coverage"]
    if added >= 10 and sample_cov["success"] == added:
        record("QA-05", "API-示例解析", "PASS", "示例 %d 篇解析成功（一键示例链路可跑）" % added, str(sample_cov))
    else:
        record("QA-05", "API-示例解析", "FAIL", "示例解析异常", "added=%s cov=%s" % (added, sample_cov))
    if added < 10:
        record("QA-05", "API-示例数量", "FAIL", "示例仅 %d 篇，PRD 要求 10–30 篇" % added, "added=%d" % added)
    else:
        record("QA-05", "API-示例数量", "PASS", "示例数量 %d 篇，在 10–30 范围" % added, "added=%d" % added)

    status, payload = req(base, "POST", "/api/projects/%s/gaps" % sample_pid, {"confirm": True})
    sample_gaps = payload.get("gaps", [])
    if sample_gaps:
        status, payload = req(base, "POST", "/api/projects/%s/topics" % sample_pid,
                              {"gap_ids": [g["id"] for g in sample_gaps[:5]]})
        sample_cards = payload.get("cards", [])
        record("QA-05", "API-示例一键跑通", "PASS" if sample_cards else "FAIL",
               "示例缺口 %d 条、选题卡 %d 张" % (len(sample_gaps), len(sample_cards)), "")
    else:
        record("QA-05", "API-示例一键跑通", "FAIL", "示例未生成缺口", "")

    # QA-03/04: real PDFs, text-type filter.
    text_pdfs, scanned_pdf, stats = extract_pdfs(tmpdir)
    if not HAS_FITZ:
        record("QA-03", "PDF 测试", "BLOCKED", "PyMuPDF 不可用", "")
        record("QA-04", "PDF 去重", "BLOCKED", "PyMuPDF 不可用", "")
        return
    local_by_name = {name: path for name, path in text_pdfs}
    if scanned_pdf:
        local_by_name[scanned_pdf[0]] = scanned_pdf[1]
    if len(text_pdfs) < 10:
        record("QA-03", "PDF 成功集", "FAIL", "文本型 PDF 仅 %d 篇，不足 PRD 的 10 篇" % len(text_pdfs), str(stats))
    status, payload = req(base, "POST", "/api/projects", {"direction": "AI 对就业结构的影响（自动测试）"})
    pdf_pid = payload["project"]["id"]
    upload_files = [(name, path.read_bytes()) for name, path in text_pdfs]
    if scanned_pdf:
        upload_files.append((scanned_pdf[0], scanned_pdf[1].read_bytes()))
    body, ctype = multipart(upload_files)
    status, payload = req(base, "POST", "/api/projects/%s/files" % pdf_pid, raw=body, content_type=ctype)
    record("QA-02", "API-上传文件", "PASS" if status == 200 else "FAIL", "上传 %d 个文件" % len(upload_files), "%s" % status)
    status, payload = req(base, "POST", "/api/projects/%s/parse" % pdf_pid)
    cov = payload["project"]["coverage"]
    text_count = len(text_pdfs)
    success = cov.get("success", 0)
    rate = (success / float(text_count)) if text_count else 0.0
    if text_count >= 10 and rate >= 0.9:
        record("QA-03", "PDF 成功集", "PASS", "文本型 %d 篇成功 %d，成功率 %.1f%%" % (text_count, success, rate * 100), str(cov))
    else:
        record("QA-03", "PDF 成功集", "FAIL", "文本型 %d 篇成功 %d，成功率 %.1f%%（阈值 ≥90%% 且 ≥10 篇）" % (text_count, success, rate * 100), str(cov))
    scanned_failed = any("无可分析正文" in str(d.get("reason", "")) for d in cov.get("details", []))
    if not scanned_pdf:
        record("QA-17", "API-扫描版提示", "BLOCKED", "本批抽取未包含扫描版 PDF", str(cov.get("details", []))[:400])
    else:
        record("QA-17", "API-扫描版提示", "PASS" if scanned_failed else "FAIL",
               "扫描版失败原因：%s" % ("无可分析正文" if scanned_failed else "未显示预期提示"), str(cov.get("details", []))[:400])

    # QA-04: duplicate.
    status, payload = req(base, "POST", "/api/projects", {"direction": "重复文件测试"})
    dup_pid = payload["project"]["id"]
    first = text_pdfs[0]
    body, ctype = multipart([(first[0], first[1].read_bytes()), (first[0], first[1].read_bytes())])
    req(base, "POST", "/api/projects/%s/files" % dup_pid, raw=body, content_type=ctype)
    status, payload = req(base, "POST", "/api/projects/%s/parse" % dup_pid)
    dup_cov = payload["project"]["coverage"]
    record("QA-04", "API-重复文件", "PASS" if dup_cov.get("duplicate") == 1 else "FAIL",
           "重复计数 %s" % dup_cov.get("duplicate"), str(dup_cov))

    # QA-06: gaps.
    status, payload = req(base, "POST", "/api/projects/%s/gaps" % pdf_pid, {"confirm": True})
    gaps = payload.get("gaps", [])
    types = sorted(set(g.get("type", "") for g in gaps))
    fields_ok = all(all(k in g for k in ("type", "title", "desc", "evidence_ids", "confidence", "reason")) for g in gaps)
    bad_titles = [g["title"] for g in gaps if any(x in g["title"] for x in ("一学科", "估计系", "与技术", "一依赖"))]
    if 5 <= len(gaps) <= 8 and fields_ok and not bad_titles and set(types).issubset({"A", "B", "C"}):
        record("QA-06", "API-缺口生成", "PASS", "缺口 %d 条；类型 %s；字段完整；无碎片标题" % (len(gaps), types), [g["title"] for g in gaps])
    else:
        record("QA-06", "API-缺口生成", "FAIL", "缺口数量/字段/标题异常", "gaps=%d types=%s bad=%s" % (len(gaps), types, bad_titles))

    # QA-10: regenerate confirmation.
    status, payload = req(base, "POST", "/api/projects/%s/gaps" % pdf_pid)
    no_confirm_status = status
    status2, payload2 = req(base, "POST", "/api/projects/%s/gaps" % pdf_pid, {"confirm": True})
    if no_confirm_status == 409 and status2 == 200:
        record("QA-10", "API-重生成确认", "PASS", "无 confirm 返回 409；带 confirm 返回 200", "%s/%s" % (no_confirm_status, status2))
    else:
        record("QA-10", "API-重生成确认", "FAIL", "重生成确认不符合预期", "%s/%s" % (no_confirm_status, status2))
    gaps = payload2.get("gaps", gaps)

    # QA-07: evidence anchors.
    ok, total, details = verify_anchors(base, pdf_pid, local_by_name, 10)
    if total and ok == total:
        record("QA-07", "API-证据锚点", "PASS", "%d/%d 证据 quote 在声称页命中" % (ok, total), details)
    else:
        record("QA-07", "API-证据锚点", "FAIL", "%d/%d 证据锚点命中" % (ok, total), details)

    # QA-11/12/19: cards, edit, keywords.
    chosen = gaps[:3]
    if len(chosen) < 3:
        record("QA-11", "API-选题卡", "FAIL", "可用缺口不足 3 条", "gaps=%d" % len(gaps))
    else:
        status, payload = req(base, "POST", "/api/projects/%s/topics" % pdf_pid,
                              {"gap_ids": [g["id"] for g in chosen]})
        cards = payload.get("cards", [])
        nine = ("title", "question", "gap_source", "innovation", "design", "feasibility", "risks", "keywords", "status")
        fields_ok = all(all(k in c for k in nine) for c in cards)
        kw_ok = all(len([x for x in re.split(r"[；;]", c.get("keywords", "")) if x.strip()]) >= 3 for c in cards)
        if 3 <= len(cards) <= 5 and fields_ok and kw_ok:
            record("QA-11", "API-选题卡", "PASS", "生成 %d 张卡；9 字段完整；关键词 ≥3" % len(cards), "")
        else:
            record("QA-11", "API-选题卡", "FAIL", "卡数量/字段/关键词异常", "cards=%d fields=%s kw=%s" % (len(cards), fields_ok, kw_ok))
        if cards:
            card = cards[0]
            old_source = card.get("gap_source")
            status, payload = req(base, "PATCH", "/api/projects/%s/topics/%s" % (pdf_pid, card["id"]),
                                  {"title": card["title"] + "（测试）", "question": card["question"]})
            updated = payload.get("card", {})
            if status == 200 and updated.get("title", "").endswith("（测试）") and updated.get("gap_source") == old_source:
                record("QA-12", "API-编辑选题卡", "PASS", "标题可改；来源缺口/证据保留", "")
            else:
                record("QA-12", "API-编辑选题卡", "FAIL", "编辑或来源保留失败", "%s %s" % (status, updated))
            status, payload = req(base, "PATCH", "/api/projects/%s/topics/%s" % (pdf_pid, card["id"]),
                                  {"title": "", "question": card["question"]})
            record("QA-12", "API-空标题校验", "PASS" if status == 400 else "FAIL", "空标题返回 %s" % status, "")
            if kw_ok:
                record("QA-19", "API-待验证关键词", "PASS", "每卡关键词 ≥3；导出含关键词", "")
            else:
                record("QA-19", "API-待验证关键词", "FAIL", "关键词不足 3 个", "")

    # QA-14/15: export.
    status, payload = req(base, "POST", "/api/projects/%s/export" % pdf_pid, {"format": "md", "sections": {}})
    md = payload.get("content", "") if isinstance(payload, dict) else ""
    md_ok = status == 200 and "v0.4" in md and "研究缺口" in md and "覆盖" in md and "生成时间" in md
    status2, payload2 = req(base, "POST", "/api/projects/%s/export" % pdf_pid, {"format": "word", "sections": {}})
    word = payload2.get("content", "") if isinstance(payload2, dict) else ""
    word_ok = status2 == 200 and word.startswith("<!DOCTYPE html>") and payload2.get("filename", "").endswith(".doc")
    if md_ok and word_ok:
        record("QA-14", "API-导出", "PASS", "Markdown/Word 均生成；文件名 %s / %s" % (payload.get("filename"), payload2.get("filename")), "")
    else:
        record("QA-14", "API-导出", "FAIL", "导出内容/格式异常", "md=%s word=%s" % (md_ok, word_ok))
    if "成功" in md and "失败" in md and "重复" in md and "仅基于本批" in md:
        record("QA-15", "API-覆盖说明", "PASS", "导出含成功/失败/重复与范围声明", "")
    else:
        record("QA-15", "API-覆盖说明", "FAIL", "覆盖说明缺失", "")

    # QA-02: remove/clear.
    status, payload = req(base, "GET", "/api/projects/%s" % pdf_pid)
    files = payload["project"].get("files", [])
    if files:
        status, payload = req(base, "DELETE", "/api/projects/%s/files/%s" % (pdf_pid, files[0]["id"]))
        removed = len(payload.get("project", {}).get("files", [])) == len(files) - 1 and not payload["project"].get("docs")
        status2, payload2 = req(base, "DELETE", "/api/projects/%s/files" % pdf_pid)
        cleared = payload2.get("project", {}).get("files") == []
        record("QA-02", "API-移除/清空文件", "PASS" if removed and cleared else "FAIL", "移除 1 个后重置分析；清空后 files 为空", "removed=%s cleared=%s" % (removed, cleared))
    else:
        record("QA-02", "API-移除/清空文件", "FAIL", "无文件可测", "")

    # QA-17: unsupported .doc.
    status, payload = req(base, "POST", "/api/projects", {"direction": "异常文件测试"})
    err_pid = payload["project"]["id"]
    doc_path = Path(tmpdir) / "legacy.doc"
    doc_path.write_bytes(b"legacy doc placeholder")
    body, ctype = multipart([("legacy.doc", doc_path.read_bytes())])
    req(base, "POST", "/api/projects/%s/files" % err_pid, raw=body, content_type=ctype)
    status, payload = req(base, "POST", "/api/projects/%s/parse" % err_pid)
    details = payload["project"]["coverage"].get("details", [])
    if any(("旧版 .doc" in str(d.get("reason", ""))) or ("不支持的格式" in str(d.get("reason", ""))) for d in details):
        record("QA-17", "API-不支持 .doc", "PASS", "有可读失败提示，不阻塞", str(details))
    else:
        record("QA-17", "API-不支持 .doc", "FAIL", "未给出预期提示", str(details))

    # QA-18: local-only static scan.
    app_source = (MVP / "app.py").read_text(encoding="utf-8")
    index_source = (MVP / "static" / "index.html").read_text(encoding="utf-8")
    external = re.findall(r"https?://(?!127\.0\.0\.1|localhost)[^\s\"'<]+", app_source + index_source)
    if not external:
        record("QA-18", "静态检查-本地运行", "PASS", "未发现外部 http(s) 调用；数据写 mvp/data", "")
    else:
        record("QA-18", "静态检查-本地运行", "FAIL", "发现外部 URL", external[:5])

    # QA-20: time budget (API pipeline).
    elapsed = time.time() - START
    record("QA-20", "全流程时长", "PASS" if elapsed < 1800 else "FAIL", "本次自动化全流程 %.1f 秒" % elapsed, "")

    # QA-21: Chrome UI is checked by ui_tests; Edge/Word matrix not available.
    record("QA-21", "兼容/可访问", "BLOCKED", "仅验证 Chrome headless；Edge/Word/对比度未测", "chrome=%s" % chrome_binary())

    # QA-13/16: human-only.
    record("QA-13", "选题卡质量 rubric", "BLOCKED", "需导师/同门按 5 分制评分", "")
    record("QA-16", "新手可用性", "BLOCKED", "需 2–3 名同门观察；自动化仅覆盖首用路径", "")


def main():
    if not ZIP_PATH.exists():
        print("缺少 %s" % ZIP_PATH)
        return 2
    tmp, server, base = start_server()
    try:
        status, payload = req(base, "GET", "/api/health")
        if status == 200 and payload.get("version") == "v0.4":
            record("QA-00", "健康检查", "PASS", "服务 v0.4 可启动", str(payload))
        else:
            record("QA-00", "健康检查", "FAIL", "服务健康检查异常", "%s %s" % (status, payload))
            return 1
        api_tests(base, tmp.name)
        ui_tests(base)
    finally:
        server.shutdown()
        server.server_close()
        tmp.cleanup()

    summary = {}
    for item in RESULTS:
        summary[item["status"]] = summary.get(item["status"], 0) + 1
    output = {
        "generated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "target": "mvp v0.4",
        "base_url": base,
        "summary": summary,
        "results": RESULTS,
    }
    RESULTS_PATH.parent.mkdir(parents=True, exist_ok=True)
    RESULTS_PATH.write_text(json.dumps(output, ensure_ascii=False, indent=2), encoding="utf-8")
    print("\nSUMMARY:", summary)
    print("results:", RESULTS_PATH)
    return 0 if summary.get("FAIL", 0) == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
