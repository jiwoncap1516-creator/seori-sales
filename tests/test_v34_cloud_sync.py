#!/usr/bin/env python3
"""서리놀이터 정산서 v34 — 실제 Firestore 검사 구역(shops/seori-test34)

🏷️ 드림 정산식 셀러 UI — 헤더 알약(쭉 유지) · 셀러 시트 추가/삭제 · 일괄 지정 · 행 알약 #N번부터 끝까지 즉시 저장·동기화

운영 경로(shops/seori)는 절대 건드리지 않는다 — index.html 임시 복사본에서 매장 경로만
`shops/seori-test34` 로, API 키만 검사용 키로 바꿔 실제 Firestore 에 연결한다.

확인하는 것
  C1  shops/seori-test34 시드 — 오늘 entries 6 (셀러 없음) · config/auth
  C2  폰 A: (+) 셀러 시트에서 미영·지수 추가 → Firestore config/sellers = [미영, 지수]
  C3  폰 A: 헤더 알약 '미영' → 시트 '이 날짜 전체' → Firestore entries 6건 seller='미영'
      → 폰 B 실시간 반영(표 알약·요약 한 줄)
  C4  폰 A: ↩️ 복구 → Firestore 6건 seller='' 원복 → 폰 B 실시간
  C5  폰 A: t1 행 알약 → '이 1줄만' 지수 → Firestore t1=지수 · 폰 B
  C6  폰 A: 시트 대상 미영 → '미지정만' → Firestore t1=지수 보호 · 나머지 5건 미영
  C7  폰 A: ↩️ 복구 → t1 지수 · 나머지 미지정 원복
  C8  폰 A: 헤더 셀러 '미영' 으로 새 판매 → Firestore 새 entry.seller='미영' → 폰 B 실시간
  C9  폰 A: 새로고침 → 헤더 알약 '미영●' 유지(seori.seller.last.v1) → 새 판매도 '미영'
  C10 폰 A: 셀러 '지수' 삭제 → Firestore config/sellers [미영] → ↩️ 복구 → [미영, 지수]
  C11 운영 shops/seori 요청 0건 · 콘솔 오류 0 · 끝나면 shops/seori-test34 비움

실행:
  LD_LIBRARY_PATH=/workspace/.pwlibs/root/usr/lib/x86_64-linux-gnu:/workspace/.pwlibs/root/usr/lib \\
    python3 tests/test_v33_cloud_sync.py
"""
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
import urllib.error
import urllib.parse
import urllib.request

from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from altkey import alternate_key  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PORT = 8887
TEST_SHOP = "seori-test34"
KEY = "AIzaSyBCHp7YWGhFD3lV7tHjDM5MMXDvDSv_nP4"
PROJECT = "dream-karrot-shop"
COLS = ["entries", "regulars", "addrs", "addrdb", "hiddenCards", "archives", "photo_items", "ai_send_queue", "ai_cs_board", "cs_items"]
CFGS = ["auth", "shopinfo", "prices", "dayclose", "reghidden", "sellers"]
PREVIEW = os.path.join(ROOT, "_test", "v34_cloud")
LOGS = os.path.join(ROOT, "tests", "logs")
TMP = os.path.join(ROOT, "_test", "v34_cloud_tmp")
results = []
os.makedirs(PREVIEW, exist_ok=True)
os.makedirs(LOGS, exist_ok=True)

KST = datetime.timezone(datetime.timedelta(hours=9))
NOW = datetime.datetime.now(KST)
T = NOW.strftime("%Y-%m-%d")
PIN_HASH = "3b63292c8999a662b5a4d827c750e05f121959b2327dea15a709b9b9999ae972"
ALT_KEY = alternate_key(ROOT) or KEY


def ok(name, cond, detail=""):
    results.append((name, bool(cond), "" if cond else str(detail)[:1500]))
    print(("PASS " if cond else "FAIL ") + name + (("  — " + str(detail)[:500]) if detail and not cond else ""))


def wait_until(fn, timeout=25000, step=300):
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


# ── Firestore REST (검사 구역 전용) ──────────────────────────────────────────
_TOK = {"t": "", "at": 0.0, "rt": ""}
_TOK_FILE = os.path.join(ROOT, "_test", "v34_cloud_token.json")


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
            _TOK["t"] = j["idToken"]; _TOK["rt"] = j.get("refreshToken", ""); _TOK["at"] = time.time()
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
    r = urllib.request.Request(url, data=(json.dumps(data).encode() if data is not None else None), headers=hd, method=method)
    try:
        with urllib.request.urlopen(r, timeout=20) as f:
            body = f.read().decode()
            return f.status, (json.loads(body) if body else {})
    except urllib.error.HTTPError as e:
        txt = e.read().decode()[:400]
        if _retry and e.code in (401, 403) and tok:
            return _req(url, data, _token(force=True), method, _retry=False)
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


def cleanup_test_shop():
    pg = READER["page"]
    if pg is not None:
        try:
            for col in COLS:
                for d in pg.evaluate(SDK_LIST_JS, [TEST_SHOP, col]):
                    pg.evaluate(SDK_DEL_JS, [TEST_SHOP, col, d["id"]])
            for cfg in CFGS:
                pg.evaluate(SDK_DEL_JS, [TEST_SHOP, "config", cfg])
            return True
        except Exception:  # noqa: BLE001
            pass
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
    return False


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
    open(p, "w", encoding="utf-8").write(html)


def serve(tmp):
    class H(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a, **k):
            pass

    srv = http.server.ThreadingHTTPServer(("127.0.0.1", PORT), functools.partial(H, directory=tmp))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


class Net:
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
  try { if (sessionStorage.getItem('__v33seed')) return; sessionStorage.setItem('__v33seed', '1'); } catch (e) {}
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


def open_phone(b, errs, prod, init_js):
    ctx = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, locale="ko-KR",
                        timezone_id="Asia/Seoul", service_workers="block")
    ctx.add_init_script(init_js)
    ctx.route("**/*", Net(prod).handler)
    page = ctx.new_page()
    page.on("console", lambda m: errs.append(m.text + " @ " + str((m.location or {}).get("url", ""))[:200]) if m.type == "error" else None)
    page.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
    page.goto(f"http://127.0.0.1:{PORT}/index.html", wait_until="load", timeout=60000)
    page.wait_for_timeout(800)
    return ctx, page


def clean_err(e):
    s = str(e)
    return not any(x in s for x in ("ERR_INTERNET_DISCONNECTED", "Could not reach Cloud Firestore backend",
                                    "Failed to get document", "unavailable", "favicon", "Network request failed",
                                    "ERR_FAILED", "offline", "permission", "not-found", "Failed to fetch",
                                    "ERR_ABORTED", "net::ERR", "Quota", "quota"))


def rows_sellers(page):
    return page.evaluate(
        """() => Object.fromEntries(Array.from(document.querySelectorAll('#todayList .entry')).map(r => [r.getAttribute('data-id'), ((r.querySelector('.slpill') || {}).textContent || '').trim()]))"""
    )


def hdr_state(page):
    return page.evaluate("""() => ({ pills: Array.from(document.querySelectorAll('#hdrSellers .hseller')).map(e => (e.textContent || '').trim() + (e.classList.contains('on') ? '*' : '')),
      line: ((document.getElementById('slLine') || {}).textContent || '').replace(/\\s+/g, ' ').trim(),
      last: (() => { try { return localStorage.getItem('seori.seller.last.v1'); } catch (e) { return null; } })() })""")


def open_sheet(page):
    page.evaluate("() => window.scrollTo(0, document.getElementById('secToday').getBoundingClientRect().top + window.scrollY - 40)")
    page.click("#btnSellerPlus")
    page.wait_for_timeout(500)


def open_pop(page, eid):
    page.evaluate("() => window.scrollTo(0, document.getElementById('secToday').getBoundingClientRect().top + window.scrollY - 40)")
    page.click(f"#todayList .entry[data-id='{eid}'] .slpill")
    page.wait_for_timeout(500)


def wait_live(page, timeout=30000):
    return wait_until(lambda: page.evaluate("() => { const p = document.getElementById('netPillTx'); return p && p.textContent.trim() === '실시간'; }"), timeout, 300)


TODAY_E = [
    ("t1", 6, "사라", 5000), ("t2", 11, "사라언니", 5000), ("t3", 16, "사라언니", 8000),
    ("t4", 18, "사라언니", 8000), ("t5", 41, "민정", 12000), ("t6", 43, "민정", 7000),
]
TOTAL = sum(x[3] for x in TODAY_E)   # 45,000
IDS = [x[0] for x in TODAY_E]


def sdk_get(col, doc_id):
    return READER["page"].evaluate(SDK_GET_JS, [TEST_SHOP, col, doc_id])


def sdk_list(col):
    return READER["page"].evaluate(SDK_LIST_JS, [TEST_SHOP, col])


def sdk_sellers():
    return {d["id"]: ((d["data"] or {}).get("seller") or "") for d in sdk_list("entries")}


def main():
    tmp = TMP
    shutil.rmtree(tmp, ignore_errors=True)
    os.makedirs(tmp)
    prepare(tmp)
    srv = serve(tmp)
    ok("C0 alternate key · 준비", bool(alternate_key(ROOT)) and "var SHOP = ['shops', 'seori-test34'];" in open(os.path.join(tmp, "index.html"), encoding="utf-8").read())
    try:
        with sync_playwright() as pw:
            b = pw.chromium.launch(args=["--no-sandbox"])
            try:
                rctx = b.new_context(viewport={"width": 400, "height": 400})
                rpg = rctx.new_page()
                rpg.goto(f"http://127.0.0.1:{PORT}/manifest.webmanifest", wait_until="load")
                rpg.evaluate(SDK_INIT_JS, {"key": ALT_KEY, "project": PROJECT})
                READER["page"] = rpg
                cleanup_test_shop()

                tok = _token()
                for eid, no, tt, price in TODAY_E:
                    st, _ = rest_put("entries", eid, {"id": eid, "no": no, "date": T, "tiktok": tt, "kakao": "",
                                                      "price": price, "ts": f"{T}T09:0{no % 10}:00", "updatedAt": 1}, tok)
                    assert st in (200, 201), st
                st, _ = rest_put("config", "auth", {"pinHash": PIN_HASH, "pinLen": 4, "updatedAt": 1}, tok)
                assert st in (200, 201), st
                seeded = sdk_list("entries")
                ok("C1 shops/seori-test34 시드 — 오늘 entries 6 (셀러 없음) · config/auth",
                   len(seeded) == 6 and all("seller" not in (d["data"] or {}) for d in seeded),
                   [(d["id"], d["data"].get("seller")) for d in seeded])

                prod_writes = []
                errs_a, errs_b = [], []

                ctxA, A = open_phone(b, errs_a, prod_writes, SEED_FRESH.replace("__v33seed", "__v34seedA"))
                ok("C2a 폰 A — 1515 잠금 해제 · 실시간 연결", unlock(A) and bool(wait_live(A)))
                A.wait_for_function("() => document.querySelectorAll('#todayList .entry').length === 6", timeout=20000)

                # C2 (+) 셀러 시트에서 미영·지수 추가 → config/sellers
                open_sheet(A)
                ok("C2b 폰 A (+) 셀러 시트 열림 — 셀러 없음 상태 안내 · 미지정 6건",
                   A.evaluate("() => !document.getElementById('slSheet').hidden")
                   and "등록된 셀러가 없어요" in A.inner_text("#slSheetList")
                   and "6건" in A.inner_text("#slSheetSum"),
                   (A.inner_text("#slSheetSum"), A.inner_text("#slSheetList")[:80]))
                A.fill("#slNewName", "미영"); A.click("#slAddBtn"); A.wait_for_timeout(600)
                A.fill("#slNewName", "지수"); A.click("#slAddBtn"); A.wait_for_timeout(700)
                ok("C2c 폰 A 시트에서 셀러 미영·지수 등록 → Firestore config/sellers",
                   wait_until(lambda: (sdk_get("config", "sellers") or {}).get("list") == ["미영", "지수"], 15000),
                   sdk_get("config", "sellers"))
                # 시트 닫고 헤더 알약 미영 선택 (기본 활성 = 첫 셀러 미영)
                A.click("#slSheetX"); A.wait_for_timeout(300)
                hs = hdr_state(A)
                ok("C2d 헤더 알약 [미영●, 지수] — 기본 활성 = 첫 셀러 미영 · 안내줄",
                   hs["pills"] == ["미영*", "지수"] and "미영" in hs["line"], hs)

                # C3 시트 '이 날짜 전체' → Firestore 6건 미영
                open_sheet(A)
                A.click("#bulkAllBtn"); A.wait_for_timeout(900)
                g3 = wait_until(lambda: all(sdk_sellers().get(i) == "미영" for i in IDS), 15000)
                ok("C3 폰 A 시트 '이 날짜 전체' → Firestore entries 6건 모두 seller='미영'",
                   bool(g3) and all(v == "미영" for v in sdk_sellers().values()), sdk_sellers())
                A.click("#slSheetX"); A.wait_for_timeout(300)

                ctxB, B = open_phone(b, errs_b, prod_writes, SEED_FRESH.replace("__v33seed", "__v34seedB"))
                ok("C3a 폰 B — 잠금 해제 · 실시간", unlock(B) and bool(wait_live(B)))
                B.wait_for_function("() => document.querySelectorAll('#todayList .entry').length === 6", timeout=20000)
                b3 = wait_until(lambda: all(v == "미영" for v in rows_sellers(B).values())
                                and "미영 4.5만" in hdr_state(B)["line"], 20000)
                ok("C3b 폰 B 실시간 — 6줄 표 알약 모두 미영 · 요약 '미영 4.5만'", bool(b3), (rows_sellers(B), hdr_state(B)))

                # C4 ↩️ 복구 → Firestore 원복 → 폰 B
                A.click("#v29UndoBtn"); A.wait_for_timeout(900)
                g4 = wait_until(lambda: all((v or "") == "" for v in sdk_sellers().values()), 15000)
                b4 = wait_until(lambda: all(v == "미지정" for v in rows_sellers(B).values()), 20000)
                ok("C4 폰 A ↩️ 복구 → Firestore 6건 seller '' 원복 → 폰 B 표 알약 '미지정'", bool(g4) and bool(b4), (sdk_sellers(), rows_sellers(B)))
                A.wait_for_timeout(400)

                # C5 t1 행 알약 → '이 1줄만' 지수
                open_pop(A, "t1")
                A.click("#popOpts .pop-opt[data-pick='지수']"); A.wait_for_timeout(250)
                A.click("#popScope .scope-opt[data-scope='only']"); A.wait_for_timeout(250)
                A.click("#popApply"); A.wait_for_timeout(800)
                g5 = wait_until(lambda: sdk_sellers().get("t1") == "지수" and all(sdk_sellers().get(i) == "" for i in IDS if i != "t1"), 15000)
                ok("C5 폰 A t1 행 알약 → '이 1줄만' 지수 → Firestore t1=지수 · 나머지 미지정", bool(g5), sdk_sellers())
                b5 = wait_until(lambda: rows_sellers(B).get("t1") == "지수" and rows_sellers(B).get("t2") == "미지정", 20000)
                ok("C5b 폰 B 실시간 — t1 지수 알약", bool(b5), rows_sellers(B))
                A.wait_for_timeout(400)

                # C6 시트 대상 미영 → '미지정만'
                open_sheet(A)
                A.click("#slSheetTargets .v34-tg[data-v34tg='미영']"); A.wait_for_timeout(250)
                A.click("#bulkNoneBtn"); A.wait_for_timeout(900)
                g6 = wait_until(lambda: (lambda m: m.get("t1") == "지수" and all(m.get(i) == "미영" for i in IDS if i != "t1"))(sdk_sellers()), 15000)
                ok("C6 폰 A 시트 '미지정만' → Firestore t1=지수 보호 · 나머지 5건=미영", bool(g6), sdk_sellers())
                b6 = wait_until(lambda: (lambda m: m.get("t1") == "지수" and all(m.get(i) == "미영" for i in IDS if i != "t1"))(rows_sellers(B)), 20000)
                ok("C6b 폰 B 실시간 — t1 지수 · 나머지 미영", bool(b6), rows_sellers(B))

                # C7 ↩️ 복구 → t1 지수 · 나머지 미지정
                A.click("#v29UndoBtn"); A.wait_for_timeout(900)
                g7 = wait_until(lambda: (lambda m: m.get("t1") == "지수" and all((m.get(i) or "") == "" for i in IDS if i != "t1"))(sdk_sellers()), 15000)
                ok("C7 폰 A ↩️ 복구 → Firestore t1=지수 · 나머지 미지정 원복", bool(g7), sdk_sellers())
                b7 = wait_until(lambda: rows_sellers(B).get("t1") == "지수" and rows_sellers(B).get("t2") == "미지정", 20000)
                ok("C7b 폰 B 실시간 — 원복 반영", bool(b7), rows_sellers(B))
                A.click("#slSheetX"); A.wait_for_timeout(300)

                # C8 헤더 알약 '미영' → 새 판매
                A.click("#hdrSellers .hseller[data-hs='미영']"); A.wait_for_timeout(400)
                A.fill("#inpTikTok", "새손님"); A.fill("#inpPrice", "20")
                A.click("#btnSubmit"); A.wait_for_timeout(800)
                newdoc = wait_until(lambda: next((d for d in sdk_list("entries") if (d["data"] or {}).get("tiktok") == "새손님"), None), 15000)
                ok("C8 폰 A 헤더 '미영' 새 판매(20,000) → Firestore 새 entry.seller='미영'",
                   newdoc and newdoc["data"].get("seller") == "미영" and newdoc["data"].get("price") == 20000, newdoc)
                b8 = wait_until(lambda: "미영 2만" in hdr_state(B)["line"] and "새손님" in B.inner_text("#todayList"), 15000)
                ok("C8b 폰 B 실시간 — 요약 '미영 2만' · 새 판매 줄", bool(b8), (hdr_state(B), B.inner_text("#todayList")[:120]))

                # C9 새로고침 → 헤더 알약 미영● 유지 → 새 판매도 미영
                A.reload(wait_until="load")
                A.wait_for_function("() => document.querySelectorAll('#todayList .entry').length >= 6", timeout=20000)
                A.wait_for_timeout(1000)
                hs9 = hdr_state(A)
                ok("C9 폰 A 새로고침 → 헤더 알약 '미영●' 유지 (seori.seller.last.v1='미영')",
                   hs9["pills"] == ["미영*", "지수"] and hs9["last"] == "미영", hs9)
                A.fill("#inpTikTok", "리로드손님"); A.fill("#inpPrice", "15")
                A.click("#btnSubmit"); A.wait_for_timeout(800)
                newdoc2 = wait_until(lambda: next((d for d in sdk_list("entries") if (d["data"] or {}).get("tiktok") == "리로드손님"), None), 15000)
                ok("C9b 새로고침 뒤 새 판매 → Firestore entry.seller='미영'",
                   newdoc2 and newdoc2["data"].get("seller") == "미영" and newdoc2["data"].get("price") == 15000, newdoc2)

                # C10 셀러 '지수' 삭제 → Firestore config/sellers [미영] → ↩️ 복구 → [미영, 지수]
                open_sheet(A)
                A.click("#slSheetList [data-v34del='지수']"); A.wait_for_timeout(900)
                g10 = wait_until(lambda: (sdk_get("config", "sellers") or {}).get("list") == ["미영"], 15000)
                ok("C10 폰 A 시트 '지수 × 삭제' → Firestore config/sellers ['미영']", bool(g10), sdk_get("config", "sellers"))
                A.click("#v29UndoBtn"); A.wait_for_timeout(900)
                g10b = wait_until(lambda: (sdk_get("config", "sellers") or {}).get("list") == ["미영", "지수"], 15000)
                ok("C10b ↩️ 복구 → Firestore config/sellers ['미영', '지수'] 복원", bool(g10b), sdk_get("config", "sellers"))
                A.click("#slSheetX"); A.wait_for_timeout(300)

                ok("C11 운영 shops/seori 요청 0건 (감시된 Firestore 요청)", len(prod_writes) == 0, prod_writes[:5])
                ea = [e for e in errs_a if clean_err(e)]
                eb = [e for e in errs_b if clean_err(e)]
                ok("C11b 콘솔 오류 0 (폰 A · 폰 B)", len(ea) == 0 and len(eb) == 0, (ea[:3], eb[:3]))
                A.screenshot(path=os.path.join(PREVIEW, "v34_cloud_A_after.png"))
                B.screenshot(path=os.path.join(PREVIEW, "v34_cloud_B_after.png"))
                cleanup_test_shop()
                left = len(sdk_list("entries")) + len(sdk_list("regulars")) + (1 if sdk_get("config", "sellers") else 0) + (1 if sdk_get("config", "auth") else 0)
                ok(f"C12 shops/{TEST_SHOP} 정리 (남은 문서 {left})", left == 0, left)
                ctxA.close(); ctxB.close()
            finally:
                b.close()
    finally:
        try:
            if READER["page"] is not None:
                cleanup_test_shop()
        except Exception:  # noqa: BLE001
            pass
        READER["page"] = None
        srv.shutdown()
        shutil.rmtree(tmp, ignore_errors=True)
    json.dump({"results": results}, open(os.path.join(LOGS, "test_v34_cloud_sync_result.json"), "w", encoding="utf-8"),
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
