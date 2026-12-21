#!/usr/bin/env python3
"""서리놀이터 정산서 v29 — 실제 Firestore 검사 구역(shops/seori-test29)
✏️ 개인정산서 인라인 편집 자동 저장 · ⚠️ 비슷한 이름 합치기(사진 photo_items·AI대행발송 ai_send_queue 새 키로 이동·복구) ·
📅 1번 탭 과거 날짜 entries 서버에서 빠짐없이(GC 로 빠진 것도) · 수정·추가·삭제 자동 저장·복구

운영 경로(shops/seori)는 절대 건드리지 않는다 — index.html 임시 복사본에서 매장 경로만
`shops/seori-test29` 로, API 키만 검사용 키로 바꿔 실제 Firestore 에 연결한다.
(임시 복사본에만 읽기 전용 상태 훅 `window.__v29` 를 붙인다 — 저장소 index.html 은 그대로.)

확인하는 것
  S1  shops/seori-test29 시드 — 오늘 entries 8(사라 1·사라언니 3·민정 2·김민정 2) · 어제 5 · regulars · addrdb · photo_items 2 · ai_send_queue 4 · config/auth
  S2  폰 A(정상) — 오늘 8줄 · 2번 탭 카드 4장(사라 1 · 사라언니 3 · 민정 2 · 김민정 2) · 비슷한 이름 경고(사라↔사라언니) ·
      사진(사라 1장 · 사라언니 1장) · AI 상태(사라 ✅ · 사라언니 ⚠️ · 민정 ⚠️ · 김민정 ✅) · 배너 2건
  S3  ★ 폰 A: 순번·금액 인라인 편집 → Firestore entries 즉시 저장 → 폰 B 실시간 반영 → ↩️ 복구 → Firestore 되돌림
  S4  ★ 폰 A: 사라언니 → '사라' 이름 합치기(그룹 키 TODAY|g:t2 → TODAY|g:t1)
      · Firestore entries t2·t3·t4.tiktok='사라'
      · Firestore photo_items 2장의 pk 가 모두 TODAY|g:t1 로 이동(phCloudRekey)
      · Firestore ai_send_queue — q(t2) 삭제 · q(t1) 은 남는 그룹(사라) 상태 유지(✅ 발송완료) · 큐 3건
      · 폰 A 2번 탭: 사라 4건 · 사진 2장 · ✅ 발송완료 · 배너 1건(민정) · 못함 1 · 사라언니 카드 없음
      · 폰 B 실시간 같은 화면 · 1번 탭 원장 4줄 · 3번 탭 고객분류표 3명
      · 폰 A ↩️ 복구 → 사라 1건·사라언니 3건 · photo_items pk 원래대로 · q(t2) 되살아남 · 폰 B 실시간 되돌림
  S5  ★ 폰 C: 1번 탭 달력으로 어제(과거) 선택 → 5줄 · 과거 날짜 배지 · 다음 순번 6 · ui_state.salesDate=어제
      · 로컬에서 어제 entries 를 지워(GC 모사) 다시 골라도 서버에서 5건을 빠짐없이 다시 불러옴([v29] 로그 · '새로 반영')
      · 어제 줄 금액 인라인 수정 → Firestore entries y4.price=20000 · 2번 탭 어제 5건 20,000원 · ↩️ 복구 → 23000
      · 어제 추가 등록(새손님 7,000 · date=어제 · no=6) → Firestore 기록 · ↩️ 복구 → 삭제
      · 어제 줄 삭제(보리) → Firestore 삭제 · ↩️ 복구 → 되살아남
      · 새로고침 뒤에도 어제 5줄 유지 · [오늘로 ↩] → 오늘 8줄
  S6  ★ 운영 shops/seori 요청 0건 · 끝나면 shops/seori-test29 비움

실행:
  LD_LIBRARY_PATH=/workspace/.pwlibs/root/usr/lib/x86_64-linux-gnu:/workspace/.pwlibs/root/usr/lib \
    python3 tests/test_v29_cloud_sync.py
"""
import base64
import datetime
import functools
import http.server
import json
import os
import re
import shutil
import sys
import threading
import time
import traceback
import urllib.error
import urllib.parse
import urllib.request

from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from altkey import alternate_key  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PORT = 8886
TEST_SHOP = "seori-test29"
KEY = "AIzaSyBCHp7YWGhFD3lV7tHjDM5MMXDvDSv_nP4"
PROJECT = "dream-karrot-shop"
COLS = ["entries", "regulars", "addrs", "addrdb", "hiddenCards", "archives", "photo_items", "ai_send_queue", "ai_cs_board", "cs_items"]
CFGS = ["auth", "shopinfo", "prices", "dayclose", "reghidden"]
PREVIEW = os.path.join(ROOT, "_test", "v29_cloud")
LOGS = os.path.join(ROOT, "tests", "logs")
TMP = os.path.join(ROOT, "_test", "v29_cloud_tmp")
results = []
os.makedirs(PREVIEW, exist_ok=True)
os.makedirs(LOGS, exist_ok=True)

KST = datetime.timezone(datetime.timedelta(hours=9))
NOW = datetime.datetime.now(KST)
T = NOW.strftime("%Y-%m-%d")
YDAY = (NOW - datetime.timedelta(days=1)).strftime("%Y-%m-%d")
WD_KO = "일월화수목금토"
PIN_HASH = "3b63292c8999a662b5a4d827c750e05f121959b2327dea15a709b9b9999ae972"  # sha256('seori:1515')
TINY_JPG = ("data:image/jpeg;base64,/9j/4AAQSkZJRgABAQAAAQABAAD/2wBDAAgGBgcGBQgHBwcJCQgKDBQNDAsLDBkSEw8UHRofHh0a"
            "HBwgJC4nICIsIxwcKDcpLDAxNDQ0Hyc5PTgyPC4zNDL/wAALCAABAAEBAREA/8QAFAABAAAAAAAAAAAAAAAAAAAACf/"
            "EABQQAQAAAAAAAAAAAAAAAAAAAAD/2gAIAQEAAD8AKp//2Q==")


def ok(name, cond, detail=""):
    results.append((name, bool(cond), "" if cond else str(detail)[:1500]))
    print(("PASS " if cond else "FAIL ") + name + (("  — " + str(detail)[:600]) if detail and not cond else ""))


def wait_until(fn, timeout=25000, step=250):
    end = time.time() + timeout / 1000
    last = None
    while time.time() < end:
        try:
            v = fn()
            if v:
                return v
            last = v
        except Exception as e:  # noqa: BLE001
            last = e
        time.sleep(step / 1000)
    return None


def b64url(s):
    b = base64.b64encode(s.encode("utf-8")).decode("ascii")
    return b.replace("+", "-").replace("/", "_").rstrip("=")


def ai_doc_id(pk):
    return "q" + b64url(pk)


def addr_doc_id(name):
    return "a" + b64url("n:" + "".join(name.split()).lower())


# ── Firestore REST (검사 구역 전용) ──────────────────────────────────────────
ALT_KEY = alternate_key(ROOT) or KEY
_TOK = {"t": "", "at": 0.0, "rt": ""}
_TOK_FILE = os.path.join(ROOT, "_test", "v28_cloud_token.json")


def _token(force=False):
    if not force and _TOK["t"] and time.time() - _TOK["at"] < 2700:
        return _TOK["t"]
    if not _TOK["rt"]:
        try:
            _TOK["rt"] = json.load(open(_TOK_FILE, encoding="utf-8")).get("refreshToken", "")
        except Exception:  # noqa: BLE001
            pass
    last = None
    if _TOK["rt"]:
        try:
            req = urllib.request.Request(
                "https://securetoken.googleapis.com/v1/token?key=" + ALT_KEY,
                data=urllib.parse.urlencode({"grant_type": "refresh_token", "refresh_token": _TOK["rt"]}).encode(),
                headers={"Content-Type": "application/x-www-form-urlencoded"})
            j = json.loads(urllib.request.urlopen(req, timeout=20).read())
            _TOK["t"] = j["id_token"]; _TOK["rt"] = j.get("refresh_token", _TOK["rt"]); _TOK["at"] = time.time()
            json.dump({"refreshToken": _TOK["rt"]}, open(_TOK_FILE, "w"))
            return _TOK["t"]
        except Exception as e:  # noqa: BLE001
            last = e
    for i in range(6):
        try:
            req = urllib.request.Request(
                "https://identitytoolkit.googleapis.com/v1/accounts:signUp?key=" + ALT_KEY,
                data=json.dumps({"returnSecureToken": True}).encode(),
                headers={"Content-Type": "application/json"})
            j = json.loads(urllib.request.urlopen(req, timeout=20).read())
            _TOK["t"] = j["idToken"]
            _TOK["rt"] = j.get("refreshToken", "")
            _TOK["at"] = time.time()
            if _TOK["rt"]:
                json.dump({"refreshToken": _TOK["rt"]}, open(_TOK_FILE, "w"))
            return _TOK["t"]
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(4 + i * 4)
    raise last


def _req(url, data=None, tok=None, method=None, _retry=True):
    hd = {"Content-Type": "application/json"}
    if tok:
        hd["Authorization"] = "Bearer " + tok
    r = urllib.request.Request(url, data=(json.dumps(data).encode() if data is not None else None),
                               headers=hd, method=method)
    try:
        with urllib.request.urlopen(r, timeout=20) as f:
            body = f.read().decode()
            return f.status, (json.loads(body) if body else {})
    except urllib.error.HTTPError as e:
        txt = e.read().decode()[:400]
        if _retry and e.code in (401, 403) and tok:
            nt = _token(force=True)
            return _req(url, data, nt, method, _retry=False)
        return e.code, txt


def base_url(shop=TEST_SHOP):
    return f"https://firestore.googleapis.com/v1/projects/{PROJECT}/databases/(default)/documents/shops/{shop}"


def fv(v):
    if isinstance(v, bool):
        return {"booleanValue": v}
    if isinstance(v, int):
        return {"integerValue": str(v)}
    if isinstance(v, float):
        return {"doubleValue": v}
    if v is None:
        return {"nullValue": None}
    if isinstance(v, str):
        return {"stringValue": v}
    if isinstance(v, list):
        return {"arrayValue": {"values": [fv(x) for x in v]}}
    if isinstance(v, dict):
        return {"mapValue": {"fields": {k: fv(x) for k, x in v.items() if x is not None}}}
    return {"stringValue": str(v)}


def rest_put(col, doc_id, fields_py, tok=None, shop=TEST_SHOP):
    tok = tok or _token()
    body = {"fields": {k: fv(v) for k, v in fields_py.items()}}
    st, j = _req(base_url(shop) + "/" + col + "/" + urllib.parse.quote(doc_id, safe="") + "?currentDocument.exists=true",
                 data=body, tok=tok, method="PATCH")
    if st == 404:
        st, j = _req(base_url(shop) + "/" + col + "?documentId=" + urllib.parse.quote(doc_id, safe=""),
                     data=body, tok=tok, method="POST")
    return st, j


def rest_delete(col, doc_id, tok=None, shop=TEST_SHOP):
    tok = tok or _token()
    return _req(base_url(shop) + "/" + col + "/" + urllib.parse.quote(doc_id, safe=""), tok=tok, method="DELETE")[0]


# ── Firebase JS SDK 읽기 도우미 ──────────────────────────────────────────────
SDK_INIT_JS = r"""async (conf) => {
  const appMod = await import('https://www.gstatic.com/firebasejs/11.6.1/firebase-app.js');
  const authMod = await import('https://www.gstatic.com/firebasejs/11.6.1/firebase-auth.js');
  const fsMod = await import('https://www.gstatic.com/firebasejs/11.6.1/firebase-firestore.js');
  const app = appMod.getApps().length ? appMod.getApp() : appMod.initializeApp({ apiKey: conf.key, authDomain: conf.project + '.firebaseapp.com', projectId: conf.project });
  const auth = authMod.getAuth(app);
  if (!auth.currentUser) await authMod.signInAnonymously(auth);
  window.__sdk = { fsMod: fsMod, db: fsMod.getFirestore(app) };
  return true;
}"""
SDK_LIST_JS = r"""async ([shop, col]) => {
  const { fsMod, db } = window.__sdk;
  const snap = await fsMod.getDocs(fsMod.collection(db, 'shops', shop, col));
  const out = [];
  snap.forEach(d => out.push({ id: d.id, data: d.data() }));
  return out;
}"""
SDK_GET_JS = r"""async (parts) => {
  const { fsMod, db } = window.__sdk;
  const s = await fsMod.getDoc(fsMod.doc(db, 'shops', ...parts));
  return s.exists() ? s.data() : null;
}"""
SDK_DEL_JS = r"""async (parts) => {
  const { fsMod, db } = window.__sdk;
  await fsMod.deleteDoc(fsMod.doc(db, 'shops', ...parts));
  return true;
}"""

READER = {"page": None}


def sdk_page(b, port):
    ctx = b.new_context(viewport={"width": 400, "height": 400})
    pg = ctx.new_page()
    pg.goto(f"http://127.0.0.1:{port}/manifest.webmanifest", wait_until="load")
    pg.evaluate(SDK_INIT_JS, {"key": ALT_KEY, "project": PROJECT})
    return ctx, pg


def sdk_list(col, shop=TEST_SHOP):
    rows = READER["page"].evaluate(SDK_LIST_JS, [shop, col])
    return [{"id": r["id"], "f": r["data"]} for r in rows]


def sdk_get(col, doc_id, shop=TEST_SHOP):
    d = READER["page"].evaluate(SDK_GET_JS, [shop, col, doc_id])
    return None if d is None else {"id": doc_id, "f": d}


def cleanup_test_shop():
    pg = READER["page"]
    done = False
    if pg is not None:
        try:
            for col in COLS:
                for d in sdk_list(col, TEST_SHOP):
                    pg.evaluate(SDK_DEL_JS, [TEST_SHOP, col, d["id"]])
            for cfg in CFGS:
                pg.evaluate(SDK_DEL_JS, [TEST_SHOP, "config", cfg])
            done = True
        except Exception:  # noqa: BLE001
            done = False
    if not done:
        try:
            tok = _token()
            for col in COLS:
                st, j = _req(base_url() + "/" + col + "?pageSize=300", tok=tok)
                for d in (j.get("documents") or []) if st == 200 else []:
                    rest_delete(col, d["name"].rsplit("/", 1)[-1], tok)
            for cfg in CFGS:
                rest_delete("config", cfg, tok)
        except Exception:  # noqa: BLE001
            pass


def prepare(tmp):
    for f in os.listdir(ROOT):
        src = os.path.join(ROOT, f)
        if os.path.isfile(src) and not f.startswith("."):
            shutil.copy(src, tmp)
    p = os.path.join(tmp, "index.html")
    html = open(p, encoding="utf-8").read()
    assert "var SHOP = ['shops', 'seori'];" in html
    html = html.replace("var SHOP = ['shops', 'seori'];", f"var SHOP = ['shops', '{TEST_SHOP}'];")
    alt = alternate_key(ROOT)
    assert alt, "alternate key 없음"
    html = re.sub(r"apiKey: 'AIza[A-Za-z0-9_\-]+'", f"apiKey: '{alt}'", html, count=1)
    assert "var LS_QUOTA_CHARS = 5242880;" in html
    hook = ("var LS_QUOTA_CHARS = 5242880; window.__v29 = {"
            " salesDate: function(){ return V29_DATE; },"
            " aiqIds: function(){ return Object.keys(AIQ.items).sort(); },"
            " lsDate: function(ds){ var n=0; lsAllKeys().forEach(function(k){ if(k.indexOf(K.entry)===0 && lsEntryDateOf(k)===ds) n++; }); return n; },"
            " dropDate: function(ds){ var n=0; lsAllKeys().forEach(function(k){ if(k.indexOf(K.entry)===0 && lsEntryDateOf(k)===ds){ lsDel(k); n++; } });"
            "   Object.keys(LS_MEM).forEach(function(k){ if(k.indexOf(K.entry)===0 && lsEntryDateOf(k)===ds){ delete LS_MEM[k]; n++; } });"
            "   state = loadState(); renderAll(); return n; },"
            " ensure: function(ds){ return v29EnsureDateEntries(ds); } };" + chr(10))
    html = html.replace("var LS_QUOTA_CHARS = 5242880;", hook)
    open(p, "w", encoding="utf-8").write(html)


def serve(tmp):
    class H(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a, **k):
            pass
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", PORT), functools.partial(H, directory=tmp))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


class Net:
    """검사 폰 하나의 네트워크 감시 — 운영 shops/seori 요청이 하나라도 나가면 기록"""

    def __init__(self, prod):
        self.prod = prod

    def handler(self, route):
        req = route.request
        u, m = req.url, req.method
        try:
            if "firestore.googleapis.com" in u or "identitytoolkit.googleapis.com" in u or "securetoken.googleapis.com" in u:
                if "/shops/seori/" in u or u.rstrip("/").endswith("/shops/seori") or "/shops/seori?" in u:
                    self.prod.append(m + " " + u[:140])
        except Exception:  # noqa: BLE001
            pass
        route.continue_()


SEED_FRESH = r"""
(function(){
  try { if (sessionStorage.getItem('__v29seed')) return; sessionStorage.setItem('__v29seed', '1'); } catch (e) {}
  try { localStorage.clear(); } catch (e) {}
  localStorage.setItem('seori.dayclose.v1.recs', '[]');
})();
"""


def unlock(page, pin="1515", timeout=25000):
    end = time.time() + 1.5
    while time.time() < end:
        try:
            if page.evaluate("() => !document.querySelector('#pinGate') || document.querySelector('#pinGate').hidden"):
                return True
        except Exception:  # noqa: BLE001
            pass
        time.sleep(0.2)
    try:
        for d in pin:
            page.click(f'#keypad .key[data-k="{d}"]')
        page.click("#pinOk")
    except Exception:  # noqa: BLE001
        return False
    okk = wait_until(lambda: page.evaluate("() => document.querySelector('#pinGate').hidden"), timeout)
    page.wait_for_timeout(300)
    return bool(okk)


def open_phone(b, errs, prod, init_js, logs=None):
    ctx = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, locale="ko-KR",
                        timezone_id="Asia/Seoul", service_workers="block",
                        permissions=["clipboard-read", "clipboard-write"])
    ctx.add_init_script(init_js)
    ctx.route("**/*", Net(prod).handler)
    page = ctx.new_page()
    page.on("console", lambda m: (errs.append(m.text + " @ " + str((m.location or {}).get("url", ""))[:200]) if m.type == "error"
                                  else (logs.append(m.text) if logs is not None and m.type in ("info", "warning") else None)))
    page.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
    page.on("response", lambda r: errs.append(f"HTTP {r.status} {r.url[:220]}") if r.status >= 400 else None)
    page.goto(f"http://127.0.0.1:{PORT}/index.html", wait_until="load", timeout=60000)
    page.wait_for_timeout(800)
    return ctx, page


def clean_err(e):
    s = str(e)
    return not any(x in s for x in ("ERR_INTERNET_DISCONNECTED", "Could not reach Cloud Firestore backend",
                                    "Failed to get document", "unavailable", "favicon", "Network request failed",
                                    "ERR_FAILED", "offline", "permission", "not-found", "Failed to fetch",
                                    "ERR_ABORTED", "net::ERR", "Quota", "quota"))


def tab(page, name, wait=600):
    page.click(f".tabbar .tb[data-tab='{name}']")
    page.wait_for_timeout(wait)


def card_names(page):
    return page.evaluate("() => [...document.querySelectorAll('#stmtList .stmt .cust-name')].map(x => (x.textContent || '').trim())")


def card_text(page, key, sel):
    return page.evaluate(
        """([key, sel]) => {
      const c = document.querySelector('#stmtList .stmt[data-key="' + key + '"]');
      const el = c ? c.querySelector(sel) : null;
      return el ? el.textContent.replace(/\\s+/g, ' ').trim() : null;
    }""", [key, sel])


def ui(page):
    return page.evaluate(r"""() => {
      const t = (e) => e ? (e.textContent || '').replace(/\s+/g, ' ').trim() : '';
      const keys = []; for (let i = 0; i < localStorage.length; i++) keys.push(localStorage.key(i));
      return {
        rows: document.querySelectorAll('#todayList .trow.entry').length,
        sum: t(document.getElementById('topSum')),
        rowsSum: [...document.querySelectorAll('#todayList .trow.entry .tc-pr')].reduce((a, e) => a + (Number((e.textContent || '').replace(/[^0-9]/g, '')) || 0), 0),
        count: t(document.getElementById('todayCount')),
        pill: t(document.getElementById('netPillTx')), barHidden: document.getElementById('netBar').hidden,
        stmtDate: (document.getElementById('stmtDate') || {}).value,
        stmtCount: t(document.getElementById('stmtCount')),
        stmtTotal: t(document.getElementById('stmtTotal')),
        barCls: (document.getElementById('kkcalBar1') || {}).className,
        title: t(document.getElementById('kkcalTitle1')),
        h2: t(document.getElementById('todaySecTitle')),
        inpNo: (document.getElementById('inpNo') || {}).value,
        toast: t(document.getElementById('toast')),
        undoBtn: !!document.getElementById('v29UndoBtn'),
        banner: t(document.getElementById('aiBannerTitle')),
        fFail: t(document.getElementById('fFail')),
        custCount: t(document.getElementById('custCount')),
        salesDate: (window.__v29 && window.__v29.salesDate()) || '',
        uiState: (() => { try { return JSON.parse(localStorage.getItem('seori.ui_state.v1') || '{}'); } catch (e) { return {}; } })(),
      };
    }""")


def wait_live(page, timeout=30000):
    return wait_until(lambda: (lambda s: s if s["pill"] == "실시간" and s["barHidden"] else None)(ui(page)), timeout, 300)


def wait_cond(fn, timeout=25000, step=300):
    return wait_until(fn, timeout, step)


# ── 시드 데이터 ──────────────────────────────────────────────────────────────
TODAY_E = [  # (id, no, tiktok, kakao, price, ts)
    ("t1", 6, "사라", "", 5000, "09:00:00"),
    ("t2", 11, "사라언니", "", 5000, "09:01:00"),
    ("t3", 16, "사라언니", "", 8000, "09:02:00"),
    ("t4", 18, "사라언니", "", 8000, "09:03:00"),
    ("t5", 41, "민정", "", 12000, "09:04:00"),
    ("t6", 43, "민정", "", 7000, "09:05:00"),
    ("t7", 44, "김민정", "", 8000, "09:06:00"),
    ("t8", 46, "김민정", "", 8000, "09:07:00"),
]
YDAY_E = [("y1", 1, "별", 11000), ("y2", 2, "초코", 14000), ("y3", 3, "밀크", 17000),
          ("y4", 4, "단비", 23000), ("y5", 5, "보리", 9000)]
YDAY_SUM = sum(x[3] for x in YDAY_E)   # 74,000
PK = {"사라": f"{T}|g:t1", "사라언니": f"{T}|g:t2", "민정": f"{T}|g:t5", "김민정": f"{T}|g:t7"}


def main():
    tmp = TMP
    shutil.rmtree(tmp, ignore_errors=True)
    os.makedirs(tmp)
    prepare(tmp)
    srv = serve(tmp)

    errs = {"A": [], "B": [], "C": []}
    logsA, logsC = [], []
    prod = []
    ctxR = None
    FINISHED = {"v": False}
    try:
        with sync_playwright() as p:
            b = p.chromium.launch(args=["--no-sandbox"])
            ctxR, R = sdk_page(b, PORT)
            READER["page"] = R
            cleanup_test_shop()
            ok("S1-0 검사 전 shops/seori-test29 비움", sum(len(sdk_list(c)) for c in COLS) == 0)

            # ── S1 시드 ──
            now = int(time.time() * 1000)
            sts = []
            sts.append(rest_put("config", "auth", {"pinHash": PIN_HASH, "pinLen": 4, "updatedAt": now, "note": "서리놀이터 정산서 비밀번호"})[0])
            for eid, no, tt, kk, price, hms in TODAY_E:
                sts.append(rest_put("entries", eid, {"id": eid, "no": no, "date": T, "tiktok": tt, "kakao": kk, "price": price,
                                                     "ts": T + "T" + hms, "updatedAt": 1000 + no})[0])
            for eid, no, tt, price in YDAY_E:
                sts.append(rest_put("entries", eid, {"id": eid, "no": no, "date": YDAY, "tiktok": tt, "kakao": "", "price": price,
                                                     "ts": YDAY + "T10:" + ("0" + str(no))[-2:] + ":00", "updatedAt": 800 + no})[0])
            sts.append(rest_put("regulars", "r1", {"id": "r1", "tiktok": "사라언니", "kakao": "", "ts": T + "T08:00:00", "updatedAt": 1})[0])
            sts.append(rest_put("regulars", "r2", {"id": "r2", "tiktok": "김민정", "kakao": "", "ts": T + "T08:01:00", "updatedAt": 1})[0])
            sts.append(rest_put("addrdb", addr_doc_id("사라"), {"id": addr_doc_id("사라"), "name": "사라", "phone": "010-8821-3390",
                                                                 "addr": "인천 연수구 송도과학로 16 12층", "kakao": "", "ts": T + "T09:00:00", "updatedAt": 1})[0])
            sts.append(rest_put("addrdb", addr_doc_id("사라언니"), {"id": addr_doc_id("사라언니"), "name": "사라언니", "phone": "010-5512-6674",
                                                                    "addr": "경기 평택시 목천로 74-24 1층", "kakao": "", "ts": T + "T09:00:00", "updatedAt": 1})[0])
            sts.append(rest_put("photo_items", "ph_sara", {"id": "ph_sara", "pk": PK["사라"], "entryNo": 6, "entryId": "t1", "entryKey": "",
                                                           "name": "사라", "fileName": "정산서_사라_1.jpg", "dataUrl": TINY_JPG, "createdAt": now, "updatedAt": 1})[0])
            sts.append(rest_put("photo_items", "ph_unni", {"id": "ph_unni", "pk": PK["사라언니"], "entryNo": 11, "entryId": "t2", "entryKey": "",
                                                           "name": "사라언니", "fileName": "정산서_사라언니_1.jpg", "dataUrl": TINY_JPG, "createdAt": now + 1, "updatedAt": 1})[0])
            sts.append(rest_put("ai_send_queue", ai_doc_id(PK["사라"]), {"key": PK["사라"], "date": T, "name": "사라", "tiktok": "사라", "kakao": "",
                                                                        "status": "sent", "requestedAt": now - 5000000, "sentAt": now - 4900000, "updatedAt": now - 4900000})[0])
            sts.append(rest_put("ai_send_queue", ai_doc_id(PK["사라언니"]), {"key": PK["사라언니"], "date": T, "name": "사라언니", "tiktok": "사라언니", "kakao": "",
                                                                           "status": "failed", "failReason": "채널 대화방 없음", "cand": [],
                                                                           "requestedAt": now - 4000000, "failedAt": now - 3900000, "updatedAt": now - 3900000})[0])
            sts.append(rest_put("ai_send_queue", ai_doc_id(PK["민정"]), {"key": PK["민정"], "date": T, "name": "민정", "tiktok": "민정", "kakao": "",
                                                                        "status": "failed", "failReason": "채널 대화방 없음", "cand": [],
                                                                        "requestedAt": now - 3000000, "failedAt": now - 2900000, "updatedAt": now - 2900000})[0])
            sts.append(rest_put("ai_send_queue", ai_doc_id(PK["김민정"]), {"key": PK["김민정"], "date": T, "name": "김민정", "tiktok": "김민정", "kakao": "",
                                                                         "status": "sent", "requestedAt": now - 6000000, "sentAt": now - 5900000, "updatedAt": now - 5900000})[0])
            ok("S1 shops/seori-test29 시드 — entries 13(오늘 8·어제 5) · regulars 2 · addrdb 2 · photo_items 2 · ai_send_queue 4 · config/auth",
               all(x in (200, 201) for x in sts) and len(sdk_list("entries")) == 13 and len(sdk_list("photo_items")) == 2
               and len(sdk_list("ai_send_queue")) == 4, sts)

            # ── S2 폰 A ──
            ctxA, A = open_phone(b, errs["A"], prod, SEED_FRESH, logs=logsA)
            ok("S2-0 A 비밀번호 1515 로 열림", unlock(A))
            ok("★ S2-1 A 연결 — 알약 '실시간' · 배너 숨김", bool(wait_live(A)), ui(A))
            ok("★ S2-2 A 오늘 8줄 · 합계 61,000원",
               wait_cond(lambda: (lambda u: u if u["rows"] == 8 and u["sum"] == "61,000원" else None)(ui(A))) is not None, ui(A))
            tab(A, "statement", 900)
            namesA = card_names(A)
            ok("★ S2-3 A 2번 탭 카드 4장 (사라 · 사라언니 · 민정 · 김민정)",
               namesA == ["사라", "사라언니", "민정", "김민정"], namesA)
            ok("★ S2-4 A 카드 건수 — 사라 1건 · 사라언니 3건 · 민정 2건 · 김민정 2건",
               card_text(A, "t1", ".pill-count") == "1건" and card_text(A, "t2", ".pill-count") == "3건"
               and card_text(A, "t5", ".pill-count") == "2건" and card_text(A, "t7", ".pill-count") == "2건",
               [card_text(A, k, ".pill-count") for k in ("t1", "t2", "t5", "t7")])
            ok("★ S2-5 A 비슷한 이름 경고 — 사라↔사라언니(3건) · 사라언니↔사라(1건)",
               ("사라언니" in (card_text(A, "t1", ".v29-simwarn") or "")) and ("3건" in (card_text(A, "t1", ".v29-simwarn") or ""))
               and ("사라" in (card_text(A, "t2", ".v29-simwarn") or "")) and ("1건" in (card_text(A, "t2", ".v29-simwarn") or "")),
               (card_text(A, "t1", ".v29-simwarn"), card_text(A, "t2", ".v29-simwarn")))
            ok("★ S2-6 A 사진 — 사라 카드 📷 사진 1장 · 사라언니 카드 📷 사진 1장 (photo_items 실시간)",
               wait_cond(lambda: ("1" in (card_text(A, "t1", ".pt-lab") or "")) and ("1" in (card_text(A, "t2", ".pt-lab") or ""))) is not None,
               (card_text(A, "t1", ".pt-lab"), card_text(A, "t2", ".pt-lab")))
            wa = ui(A)
            ok("★ S2-7 A AI 상태 — 배지(사라 ✅ · 사라언니 ⚠️ · 민정 ⚠️ · 김민정 ✅) · 배너 2건 · 못함 2",
               ("발송완료" in (card_text(A, "t1", ".v23aistat") or "")) and ("발송못함" in (card_text(A, "t2", ".v23aistat") or ""))
               and ("발송못함" in (card_text(A, "t5", ".v23aistat") or "")) and ("발송완료" in (card_text(A, "t7", ".v23aistat") or ""))
               and "2건" in wa["banner"] and wa["fFail"] == "2",
               ([card_text(A, k, ".v23aistat") for k in ("t1", "t2", "t5", "t7")], wa["banner"], wa["fFail"]))
            A.screenshot(path=os.path.join(PREVIEW, "cloud_390_A_cards.png"))

            # ── 폰 B 미리 열기 (실시간 반영 확인용) ──
            ctxB, B = open_phone(b, errs["B"], prod, SEED_FRESH)
            ok("S2-8 B 비밀번호 1515 로 열림", unlock(B))
            ok("★ S2-9 B 연결 — 알약 '실시간'", bool(wait_live(B)), ui(B))
            tab(B, "statement", 900)
            ok("★ S2-10 B 2번 탭 카드 4장", wait_cond(lambda: card_names(B) == ["사라", "사라언니", "민정", "김민정"]) is not None, card_names(B))

            # ── S3 인라인 편집(순번·금액) → Firestore → B 실시간 → ↩️ 복구 ──
            A.locator('#stmtList .stmt[data-key="t1"] [data-v29edit="price"]').click()
            A.wait_for_timeout(150)
            A.locator('#stmtList .stmt[data-key="t1"] .v29-in-amt').fill("8")
            A.locator('#stmtList .stmt[data-key="t1"] [data-v29act="save"]').click()
            A.wait_for_timeout(500)
            doc = wait_cond(lambda: (lambda d: d if d and d["f"].get("price") == 8000 else None)(sdk_get("entries", "t1")))
            ok("★ S3-1 A 순번 칸 금액 8 → 8,000원 저장 → Firestore entries/t1.price = 8000 · updatedAt 갱신",
               bool(doc) and doc["f"].get("updatedAt", 0) > 1000, doc and doc["f"])
            ok("★ S3-2 A 카드 합계 8,000원 · 최종 입금액 12,000원",
               card_text(A, "t1", ".stmt-total:not(.final) b") == "8,000원" and card_text(A, "t1", ".stmt-total.final b") == "12,000원",
               (card_text(A, "t1", ".stmt-total:not(.final) b"), card_text(A, "t1", ".stmt-total.final b")))
            ok("★ S3-3 B 실시간 반영 — 사라 카드 합계 8,000원 (다른 폰)",
               wait_cond(lambda: card_text(B, "t1", ".stmt-total:not(.final) b") == "8,000원") is not None,
               card_text(B, "t1", ".stmt-total:not(.final) b"))
            A.click("#v29UndoBtn")
            A.wait_for_timeout(500)
            doc2 = wait_cond(lambda: (lambda d: d if d and d["f"].get("price") == 5000 else None)(sdk_get("entries", "t1")))
            ok("★ S3-4 A ↩️ 복구 → Firestore t1.price = 5000 되돌림",
               bool(doc2) and card_text(A, "t1", ".stmt-total:not(.final) b") == "5,000원", doc2 and doc2["f"])
            ok("★ S3-5 B 실시간 5,000원 복귀", wait_cond(lambda: card_text(B, "t1", ".stmt-total:not(.final) b") == "5,000원") is not None,
               card_text(B, "t1", ".stmt-total:not(.final) b"))

            # 순번 편집: 사라 6 → 7
            A.wait_for_timeout(6600)   # 앞 토스트 사라짐
            A.locator('#stmtList .stmt[data-key="t1"] [data-v29edit="no"]').click()
            A.wait_for_timeout(150)
            A.locator('#stmtList .stmt[data-key="t1"] .v29-in-no').fill("7")
            A.locator('#stmtList .stmt[data-key="t1"] .v29-in-no').press("Enter")
            A.wait_for_timeout(500)
            doc3 = wait_cond(lambda: (lambda d: d if d and d["f"].get("no") == 7 else None)(sdk_get("entries", "t1")))
            ok("★ S3-6 A 순번 6 → 7 저장 → Firestore entries/t1.no = 7 · ↩️ 복구 토스트",
               bool(doc3) and card_text(A, "t1", ".ln-no") == "7번" and "6번 → 7번" in ui(A)["toast"], (doc3 and doc3["f"], ui(A)["toast"]))
            A.click("#v29UndoBtn")
            A.wait_for_timeout(500)
            ok("★ S3-7 A ↩️ 복구 → Firestore t1.no = 6",
               wait_cond(lambda: (lambda d: d if d and d["f"].get("no") == 6 else None)(sdk_get("entries", "t1"))) is not None
               and card_text(A, "t1", ".ln-no") == "6번", sdk_get("entries", "t1"))

            # ── S4 이름 합치기: 사라언니 → 사라 (키 t2 → t1) ──
            A.wait_for_timeout(6600)
            A.locator('#stmtList .stmt[data-key="t2"] [data-v29edit="name"]').click()
            A.wait_for_timeout(150)
            ninp = A.locator('#stmtList .stmt[data-key="t2"] .v29-in-name')
            ninp.fill("사라")
            A.wait_for_timeout(150)
            live = A.locator('#stmtList .stmt[data-key="t2"] #v29SimLive').inner_text()
            ok("★ S4-0 이름 '사라' 입력 중 실시간 경고: 사라 (1건) · 합쳐져요",
               ("비슷한 이름 있음" in live) and ("사라" in live) and ("1건" in live) and ("합쳐져요" in live), live)
            ninp.press("Enter")
            A.wait_for_timeout(800)
            namesA2 = card_names(A)
            ok("★ S4-1 A 사라언니 → 사라 합치기 — 카드 3장 (사라 4건 · 민정 · 김민정)",
               namesA2 == ["사라", "민정", "김민정"] and card_text(A, "t1", ".pill-count") == "4건", (namesA2, card_text(A, "t1", ".pill-count")))
            ok("★ S4-2 A 합쳐진 사라 카드 — 상품 합계 26,000원 (5,000+5,000+8,000+8,000)",
               card_text(A, "t1", ".stmt-total:not(.final) b") == "26,000원", card_text(A, "t1", ".stmt-total:not(.final) b"))
            ok("★ S4-3 A 합쳐진 카드 사진 2장 (사라 1장 + 사라언니 1장 → 새 키 t1 로)",
               wait_cond(lambda: "2" in (card_text(A, "t1", ".pt-lab") or "")) is not None, card_text(A, "t1", ".pt-lab"))
            ok("★ S4-4 A 합쳐진 카드 AI 상태 = 남는 그룹(사라)의 ✅ 발송완료 · 배너 1건(민정) · 못함 1",
               "발송완료" in (card_text(A, "t1", ".v23aistat") or "") and "1건" in ui(A)["banner"] and ui(A)["fFail"] == "1",
               (card_text(A, "t1", ".v23aistat"), ui(A)["banner"], ui(A)["fFail"]))
            ok("★ S4-5 A 저장 토스트 — '사라언니 → 사라 저장 · 사라 (4건)으로 합쳐졌어요' + ↩️ 복구",
               ("합쳐졌어요" in ui(A)["toast"]) and ("4건" in ui(A)["toast"]) and ui(A)["undoBtn"], ui(A)["toast"])
            A.screenshot(path=os.path.join(PREVIEW, "cloud_390_A_merged.png"))

            # Firestore 확인 — entries · photo_items · ai_send_queue
            fs_ok = wait_cond(lambda: (lambda es: es if all(es.get(i) and es[i]["f"].get("tiktok") == "사라" for i in ("t1", "t2", "t3", "t4")) else None)(
                {d["id"]: d for d in sdk_list("entries") if d["id"] in ("t1", "t2", "t3", "t4")}))
            ok("★ S4-6 Firestore entries — t1·t2·t3·t4 tiktok='사라' (사라언니 3줄 자동 저장)",
               bool(fs_ok), [d["f"].get("tiktok") for d in sdk_list("entries") if d["id"] in ("t1", "t2", "t3", "t4")])
            phs = wait_cond(lambda: (lambda m: m if m.get("ph_sara", {}).get("pk") == PK["사라"] and m.get("ph_unni", {}).get("pk") == PK["사라"] else None)(
                {d["id"]: d["f"] for d in sdk_list("photo_items")}))
            ok("★ S4-7 Firestore photo_items — ph_sara·ph_unni pk 가 모두 오늘|g:t1 로 이동 (phCloudRekey)",
               bool(phs), {d["id"]: d["f"].get("pk") for d in sdk_list("photo_items")})
            qs = wait_cond(lambda: (lambda m: m if (ai_doc_id(PK["사라언니"]) not in m) and (ai_doc_id(PK["사라"]) in m)
                                    and (m[ai_doc_id(PK["사라"])].get("status") == "sent")
                                    and len(m) == 3 else None)({d["id"]: d["f"] for d in sdk_list("ai_send_queue")}))
            ok("★ S4-8 Firestore ai_send_queue — q(사라언니) 삭제 · q(사라) 은 남는 그룹 상태(✅ sent) 유지 · 큐 3건(사라·민정·김민정)",
               bool(qs), {k[:10]: (v.get("status"), v.get("key")) for k, v in {d["id"]: d["f"] for d in sdk_list("ai_send_queue")}.items()})

            # 폰 B 실시간
            ok("★ S4-9 B 실시간 — 카드 3장(사라 4건) · 사진 2장 · ✅ 발송완료 · 배너 1건",
               wait_cond(lambda: card_names(B) == ["사라", "민정", "김민정"] and card_text(B, "t1", ".pill-count") == "4건"
                         and ("2" in (card_text(B, "t1", ".pt-lab") or "")) and ("발송완료" in (card_text(B, "t1", ".v23aistat") or ""))
                         and "1건" in ui(B)["banner"]) is not None,
               (card_names(B), card_text(B, "t1", ".pt-lab"), card_text(B, "t1", ".v23aistat"), ui(B)["banner"]))
            tab(A, "input", 700)
            uiA_in = ui(A)
            ok("★ S4-10 A 1번 탭 원장 — 오늘 8줄 그대로 · 11·16·18번 줄 틱톡 '사라'",
               uiA_in["rows"] == 8 and A.evaluate("""() => ['t2','t3','t4'].map(id => (document.querySelector('#todayList .entry[data-id="' + id + '"] .tc-tt') || {}).textContent || '').join(',')""") == "사라,사라,사라",
               A.evaluate("""() => ['t2','t3','t4'].map(id => (document.querySelector('#todayList .entry[data-id="' + id + '"] .tc-tt') || {}).textContent || '').join(',')"""))
            tab(A, "customers", 800)
            ok("★ S4-11 A 3번 탭 고객분류표 3명", "3명" in ui(A)["custCount"], ui(A)["custCount"])
            tab(A, "statement", 700)

            # ↩️ 복구 → Firestore·사진·AI 큐·B 실시간 되돌림
            A.click("#v29UndoBtn")
            A.wait_for_timeout(800)
            ok("★ S4-12 A ↩️ 복구 → 사라 1건 · 사라언니 3건 되돌림",
               card_names(A) == ["사라", "사라언니", "민정", "김민정"] and card_text(A, "t1", ".pill-count") == "1건"
               and card_text(A, "t2", ".pill-count") == "3건", card_names(A))
            ok("★ S4-13 Firestore entries t2·t3·t4.tiktok='사라언니' 되돌림",
               wait_cond(lambda: all((d["f"].get("tiktok") == "사라언니") for d in sdk_list("entries") if d["id"] in ("t2", "t3", "t4")) or None) is not None,
               [d["f"].get("tiktok") for d in sdk_list("entries") if d["id"] in ("t2", "t3", "t4")])
            ok("★ S4-14 Firestore photo_items pk 되돌림 — ph_unni → 오늘|g:t2 · ph_sara → 오늘|g:t1",
               wait_cond(lambda: (lambda m: m if (m.get("ph_unni") == PK["사라언니"] and m.get("ph_sara") == PK["사라"]) else None)(
                   {d["id"]: d["f"].get("pk") for d in sdk_list("photo_items")})) is not None,
               {d["id"]: d["f"].get("pk") for d in sdk_list("photo_items")})
            qs2 = wait_cond(lambda: (lambda m: m if (ai_doc_id(PK["사라언니"]) in m) and (m[ai_doc_id(PK["사라언니"])].get("status") == "failed")
                                     and (ai_doc_id(PK["사라"]) in m) and (m[ai_doc_id(PK["사라"])].get("status") == "sent")
                                     and len(m) == 4 else None)({d["id"]: d["f"] for d in sdk_list("ai_send_queue")}))
            ok("★ S4-15 Firestore ai_send_queue 되돌림 — q(사라언니) ⚠️ failed 되살아남 · q(사라) ✅ sent · 큐 4건",
               bool(qs2), {k[:10]: (v.get("status"), v.get("key")) for k, v in {d["id"]: d["f"] for d in sdk_list("ai_send_queue")}.items()})
            ok("★ S4-16 B 실시간 되돌림 — 사라언니 3건 카드 · ⚠️ 발송못함 · 배너 2건 · 사진 1장씩",
               wait_cond(lambda: card_names(B) == ["사라", "사라언니", "민정", "김민정"] and card_text(B, "t2", ".pill-count") == "3건"
                         and ("발송못함" in (card_text(B, "t2", ".v23aistat") or "")) and "2건" in ui(B)["banner"]
                         and ("1" in (card_text(B, "t2", ".pt-lab") or ""))) is not None,
               (card_names(B), card_text(B, "t2", ".v23aistat"), ui(B)["banner"], card_text(B, "t2", ".pt-lab")))
            ok("A·B 콘솔/페이지 오류 0건 (일시 네트워크 오류 제외)",
               not [e for e in errs["A"] if clean_err(e)] and not [e for e in errs["B"] if clean_err(e)],
               ([e for e in errs["A"] if clean_err(e)][:3], [e for e in errs["B"] if clean_err(e)][:3]))
            A.screenshot(path=os.path.join(PREVIEW, "cloud_390_A_after_undo.png"))
            ctxA.close()
            ctxB.close()

            # ── S5 폰 C: 1번 탭 과거 날짜(어제) 불러와 수정·추가·삭제 + GC 로 빠진 entries 서버 재수신 ──
            ctxC, C = open_phone(b, errs["C"], prod, SEED_FRESH, logs=logsC)
            ok("S5-0 C 비밀번호 1515 로 열림", unlock(C))
            ok("★ S5-1 C 연결 — 알약 '실시간'", bool(wait_live(C)), ui(C))
            ok("★ S5-2 C 오늘 8줄", wait_cond(lambda: ui(C)["rows"] == 8) is not None, ui(C))
            # 달력 → 어제
            C.click("#kkcalToggle1")
            C.wait_for_timeout(300)
            cell = C.locator(f'#kkcal1 [data-kkcal="{YDAY}"]')
            ct = cell.inner_text()
            ok("★ S5-3 C 달력 어제 칸 '5건'", "5건" in ct, ct)
            cell.click()
            C.wait_for_timeout(600)
            uC = ui(C)
            ok("★ S5-4 C 어제 선택 — 1번 탭 유지 · 과거 날짜 배지 · 5줄 · 합계 74,000원 · 다음 순번 6",
               "v29-past" in uC["barCls"] and uC["rows"] == 5 and uC["count"] == "5건" and uC["rowsSum"] == 74000 and uC["sum"] == "61,000원"
               and uC["inpNo"] == "6" and uC["stmtDate"] == YDAY and uC["salesDate"] == YDAY
               and "등록 내역 수정 중" in uC["title"] and f"{int(YDAY[5:7])}/{int(YDAY[8:10])}" in uC["h2"],
               uC)
            ok("★ S5-5 C seori.ui_state.v1.salesDate = 어제 저장", uC["uiState"].get("salesDate") == YDAY, uC["uiState"].get("salesDate"))
            C.screenshot(path=os.path.join(PREVIEW, "cloud_390_C_past_yday.png"))

            # GC 모사 — 로컬에서 어제 entries 를 지운 뒤 다시 어제를 고르면 서버에서 5건을 다시 받아야 한다
            dropped = C.evaluate("(ds) => window.__v29.dropDate(ds)", YDAY)
            after_drop = ui(C)
            ok("★ S5-6 C GC 모사 — 로컬에서 어제 entries %d건 삭제 → 화면 0줄 (state 에서도 빠짐)" % dropped,
               dropped == 5 and after_drop["rows"] == 0 and C.evaluate("(ds) => window.__v29.lsDate(ds)", YDAY) == 0,
               (dropped, after_drop["rows"], C.evaluate("(ds) => window.__v29.lsDate(ds)", YDAY)))
            logsC.clear()
            C.evaluate("(ds) => window.__v29.ensure(ds)", YDAY)
            ok("★ S5-7 C 서버(Firestore entries · date==어제)에서 5건을 빠짐없이 다시 불러옴 — 5줄 · 74,000원 · '새로 반영' 로그",
               wait_cond(lambda: ui(C)["rows"] == 5 and ui(C)["rowsSum"] == 74000 and any("[v29] 과거 날짜 entries 서버 확인" in x and "5건" in x and "새로 반영" in x for x in logsC)) is not None,
               (ui(C), [x for x in logsC if "[v29]" in x][:4]))
            ok("★ S5-8 C 서버에서 받아 로컬(localStorage)에도 어제 5건 저장됨",
               C.evaluate("(ds) => window.__v29.lsDate(ds)", YDAY) == 5, C.evaluate("(ds) => window.__v29.lsDate(ds)", YDAY))

            # 어제 줄 금액 인라인 수정 y4 23,000 → 20,000
            row4 = C.locator("#todayList .entry[data-id='y4']")
            row4.locator('[data-act="edit"][data-field="price"]').click()
            C.wait_for_timeout(200)
            C.locator("#todayList .cell-in").fill("20000")
            C.locator("#todayList .cell-in").press("Enter")
            C.wait_for_timeout(500)
            dy4 = wait_cond(lambda: (lambda d: d if d and d["f"].get("price") == 20000 else None)(sdk_get("entries", "y4")))
            ok("★ S5-9 C 어제 4번 단비 가격 20000 저장 → Firestore entries/y4.price = 20000 · date=어제 그대로",
               bool(dy4) and dy4["f"].get("date") == YDAY and "장부 저장됨" in ui(C)["toast"] and ui(C)["undoBtn"],
               (dy4 and dy4["f"], ui(C)["toast"]))
            tab(C, "statement", 800)
            uCs = ui(C)
            ok("★ S5-10 C 2번 탭 정산서도 어제 — 5건 · 상품 합계 71,000원 · 단비 카드 20,000원",
               uCs["stmtDate"] == YDAY and uCs["stmtCount"] == "5건" and uCs["stmtTotal"] == "71,000원"
               and "20,000원" in (card_text(C, "y4", ".lines") or ""),
               (uCs["stmtDate"], uCs["stmtCount"], uCs["stmtTotal"], card_text(C, "y4", ".lines")))
            tab(C, "input", 700)
            C.click("#v29UndoBtn")
            C.wait_for_timeout(600)
            ok("★ S5-11 C ↩️ 복구 → Firestore y4.price = 23000 · 화면 74,000원",
               wait_cond(lambda: (lambda d: d if d and d["f"].get("price") == 23000 else None)(sdk_get("entries", "y4"))) is not None
               and ui(C)["rowsSum"] == 74000, ui(C)["rowsSum"])

            # 어제 추가 등록 (6번 새손님 7,000 · date=어제)
            C.wait_for_timeout(6600)
            C.fill("#inpTikTok", "새손님")
            C.fill("#inpPrice", "7000")
            C.click("#btnSubmit")
            C.wait_for_timeout(600)
            added = wait_cond(lambda: next((d for d in sdk_list("entries") if d["f"].get("tiktok") == "새손님"), None))
            ok("★ S5-12 C 어제 추가 등록 — Firestore entries 새 문서 (date=어제 · no=6 · 7,000원) · 화면 6줄 · 81,000원",
               bool(added) and added["f"].get("date") == YDAY and added["f"].get("no") == 6 and added["f"].get("price") == 7000
               and ui(C)["rows"] == 6 and ui(C)["rowsSum"] == 81000, (added and added["f"], ui(C)["rows"], ui(C)["rowsSum"]))
            C.click("#v29UndoBtn")
            C.wait_for_timeout(600)
            ok("★ S5-13 C ↩️ 복구 → Firestore 에서 새 문서 삭제 · 화면 5줄 · 74,000원",
               wait_cond(lambda: not any(d["f"].get("tiktok") == "새손님" for d in sdk_list("entries"))) is not None
               and ui(C)["rows"] == 5 and ui(C)["rowsSum"] == 74000, (ui(C)["rows"], ui(C)["rowsSum"]))

            # 어제 줄 삭제 (y5 보리) → Firestore 삭제 → ↩️ 복구
            C.wait_for_timeout(6600)
            C.locator("#todayList .entry[data-id='y5'] [data-act='del']").click()
            C.wait_for_timeout(200)
            C.locator("#todayList .entry[data-id='y5'] [data-act='del-yes']").click()
            C.wait_for_timeout(600)
            ok("★ S5-14 C 어제 5번 보리 삭제 → Firestore entries/y5 삭제 · 화면 4줄",
               wait_cond(lambda: sdk_get("entries", "y5") is None) is not None and ui(C)["rows"] == 4, (ui(C)["rows"], sdk_get("entries", "y5")))
            C.click("#v29UndoBtn")
            C.wait_for_timeout(600)
            ok("★ S5-15 C ↩️ 복구 → Firestore y5 되살아남(9,000원 · date=어제) · 화면 5줄",
               wait_cond(lambda: (lambda d: d if d and d["f"].get("price") == 9000 and d["f"].get("date") == YDAY else None)(sdk_get("entries", "y5"))) is not None
               and ui(C)["rows"] == 5, (ui(C)["rows"], sdk_get("entries", "y5")))

            # 새로고침 → salesDate 어제 유지 · 5줄
            C.wait_for_timeout(500)
            C.reload(wait_until="load")
            C.wait_for_timeout(1200)
            ok("★ S5-16 C 새로고침 뒤에도 어제 날짜·5줄 유지 (seori.ui_state.v1.salesDate)",
               wait_cond(lambda: "v29-past" in ui(C)["barCls"] and ui(C)["rows"] == 5 and ui(C)["salesDate"] == YDAY) is not None,
               (ui(C)["barCls"], ui(C)["rows"], ui(C)["salesDate"]))
            C.click("#v29BackToday")
            C.wait_for_timeout(600)
            ok("★ S5-17 C [오늘로 ↩] → 오늘 8줄 · 배지 사라짐 · salesDate 오늘",
               ui(C)["rows"] == 8 and "v29-past" not in ui(C)["barCls"] and ui(C)["salesDate"] == "", ui(C))
            ok("★ S5-18 C 콘솔/페이지 오류 0건 (일시 네트워크 오류 제외)",
               not [e for e in errs["C"] if clean_err(e)], [e for e in errs["C"] if clean_err(e)][:4])
            C.screenshot(path=os.path.join(PREVIEW, "cloud_390_C_today_after_past.png"))
            ctxC.close()

            # ── S6 정리 · 운영 요청 0건 ──
            FINISHED["v"] = True
            cleanup_test_shop()
            left = sum(len(sdk_list(c)) for c in COLS) + sum(1 for c in CFGS if sdk_get("config", c))
            ok("검사 뒤 shops/seori-test29 비움 (모든 컬렉션·config 0건)", left == 0, left)
            ok("★ 운영 shops/seori 요청 0건 — 검사 브라우저는 shops/seori-test29 만 씀", len(prod) == 0, prod[:4])
            ctxR.close()
            b.close()
    except Exception:  # noqa: BLE001
        traceback.print_exc()
        ok("검사 실행", False, "예외 발생")
    finally:
        if not FINISHED["v"]:
            try:
                cleanup_test_shop()
                left = sum(len(sdk_list(c)) for c in COLS)
                ok("검사 뒤 shops/seori-test29 비움 (모든 컬렉션 0건)", left == 0, left)
            except Exception as e:  # noqa: BLE001
                ok("검사 구역 정리", False, str(e))
            ok("★ 운영 shops/seori 요청 0건 — 검사 브라우저는 shops/seori-test29 만 씀", len(prod) == 0, prod[:4])
        srv.shutdown()
        shutil.rmtree(tmp, ignore_errors=True)

    json.dump({"results": results}, open(os.path.join(LOGS, "test_v29_cloud_result.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    bad = [r for r in results if not r[1]]
    print(f"\n=== {len(results) - len(bad)}/{len(results)} 통과 ===")
    if bad:
        print("실패:")
        for n, _, d in bad:
            print(" -", n, "—", str(d)[:400])
        raise SystemExit(1)


if __name__ == "__main__":
    main()
