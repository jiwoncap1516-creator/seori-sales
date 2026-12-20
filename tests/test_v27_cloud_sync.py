#!/usr/bin/env python3
"""서리놀이터 정산서 v27 — 실제 Firestore 검사 구역(shops/seori-test27)
🔄 서버 재연결·새로고침(헤더 알약 + 끊김 배너) · 자동 재구독 · 두 폰 실시간 동기화

운영 경로(shops/seori)는 절대 건드리지 않는다 — index.html 임시 복사본에서 매장 경로만
`shops/seori-test27` 로, API 키만 검사용 키로 바꿔 두 폰(A·B)을 실제 Firestore 에 연결한다.
(임시 복사본에서만 NET_MS 60000 → 1500 으로 줄여 '60초 지난 구독' 자동 재구독을 빨리 검사한다.)

확인하는 것
  S1  shops/seori-test27 시드 — entries 3 · regulars · addrdb · photo_items · ai_send_queue · cs_items · config/auth
  S2  A·B 연결 — 알약 [🔄 ● 실시간] · 배너 숨김 · #offBar 숨김 · 콘솔 오류 0
  S3  A·B 2번 탭 카드 3장 (스텔라·하늘·마미) — 서버 실시간 데이터
  S4  A 판매 등록 → Firestore → B 실시간 카드 4장(소라) · B 알약 실시간 유지
  S5  B 오프라인 → 알약 [🔄 ● 끊김] + 노란 배너 `⚠️ 끊김 → 🔄 누르면 바로 복구`
      · B 오프라인 판매(오프라인손님) 로컬 저장(pending) · REST 로 e5(은지) 씀 → A 는 실시간으로 받음 · B 는 아직 못 받음
      · B 온라인 복귀 → 실시간 · B 가 은지(서버) 받고 · 오프라인손님(로컬 pending) 서버로 올라감 → A 도 받음
  S6  B 구독 차단(Listen/channel) → REST 로 e6(보리) 씀 → B 화면엔 없음
      → B 알약 탭 → [🔄 ● 연결 중…] (aria-busy · 아이콘 회전 · 배너 '🔄 서버에서 다시 불러오는 중…')
      → 구독 새로 붙고 · getDocsFromServer 로 보리 반영 → 실시간 복귀 · 배너 숨김 · 토스트 없음
  S7  B 알약 탭 중 로컬 유지 — 입력 중 칸(값·포커스) · 스크롤 · 로컬 entries/pending/tomb 그대로
  S8  B 오프라인에서 알약 탭 → 실패 토스트 · 끊김 유지 · 배너 그대로 → 온라인 복귀 → 실시간
  S9  자동 재구독(visibilitychange) — 구독 차단 + 1.5초 지남 + REST e7(수빈) → 돌아오면 조용히 다시 붙어 수빈 반영 ·
      입력값 유지 · 토스트 없음 · pageshow 도 같은 경로
  S10 부팅 실패(오프라인 아님·서버 막힘) → 끊김 + 배너 → 풀고 돌아오면(bootCloud 재시도) 자동 실시간 + 카드 로드
  S11 서비스 워커 캐시 — seori-sales- 캐시만 삭제 + registration.update() · 다른 캐시는 그대로
  S12 ★ 운영 shops/seori 요청 0건 · shops/seori-test27 비움

실행:
  LD_LIBRARY_PATH=/workspace/.pwlibs/root/usr/lib/x86_64-linux-gnu:/workspace/.pwlibs/root/usr/lib \\
    python3 tests/test_v27_cloud_sync.py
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
PORT = 8881
TEST_SHOP = "seori-test27"
KEY = "AIzaSyBCHp7YWGhFD3lV7tHjDM5MMXDvDSv_nP4"
PROJECT = "dream-karrot-shop"
COLS = ["entries", "regulars", "addrs", "addrdb", "hiddenCards", "archives", "photo_items", "ai_send_queue", "ai_cs_board", "cs_items"]
CFGS = ["auth", "shopinfo", "prices", "dayclose", "reghidden"]
PREVIEW = os.path.join(ROOT, "_test", "v27_cloud")
LOGS = os.path.join(ROOT, "tests", "logs")
TMP = os.path.join(ROOT, "_test", "v27_cloud_tmp")
results = []
os.makedirs(PREVIEW, exist_ok=True)
os.makedirs(LOGS, exist_ok=True)

KST = datetime.timezone(datetime.timedelta(hours=9))
T = datetime.datetime.now(KST).strftime("%Y-%m-%d")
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


def addr_doc_id(name):
    return "a" + b64url("n:" + "".join(name.split()).lower())


def ai_doc_id(pk):
    return "q" + b64url(pk)


# ── Firestore REST (검사 구역 전용) ──────────────────────────────────────────
ALT_KEY = alternate_key(ROOT) or KEY
_TOK = {"t": "", "at": 0.0, "rt": ""}
_TOK_FILE = os.path.join(ROOT, "_test", "v27_cloud_token.json")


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


def rest_list(col, shop=TEST_SHOP):
    tok = _token()
    st, j = _req(base_url(shop) + "/" + col + "?pageSize=300", tok=tok)
    if st != 200 or not isinstance(j, dict):
        return []
    return [d["name"].rsplit("/", 1)[-1] for d in (j.get("documents") or [])]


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
            for col in COLS:
                for d in rest_list(col):
                    rest_delete(col, d)
            for cfg in CFGS:
                rest_delete("config", cfg)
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
    assert "var NET_MS = 60000;" in html
    # 임시 복사본만 — 자동 재구독(60초)을 빨리 검사하려고 NET_MS 를 줄이고,
    # '죽은 구독'을 확실하게 만들기 위해 앱 내부 상태 도우미(netTeardown 등)를 노출한다. (저장소 index.html 은 그대로)
    hook = ("var NET_MS = 1500; window.__t = {"
            " st: function(){ return { on: CL.on, ready: CL.ready, err: CL.err, warned: CL.warned, state: CL.state,"
            " lastSnap: CL.lastSnap, unsubs: (CL.unsubs || []).length, netBusy: CL.netBusy, fs: !!CL.fs }; },"
            " teardown: function(){ netTeardown(); },"
            " err: function(){ CL.err = true; netPaint(); } };" + chr(10))
    html = html.replace("var NET_MS = 60000;", hook)
    open(p, "w", encoding="utf-8").write(html)


def serve(tmp):
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=tmp)
    handler.log_message = lambda *a, **k: None
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", PORT), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


SEED_LOCAL = r"""
(function(){
  try { if (sessionStorage.getItem('__v27_seeded')) return; sessionStorage.setItem('__v27_seeded', '1'); } catch (e) {}
  try { localStorage.clear(); } catch (e) {}
  localStorage.setItem('seori.dayclose.v1.recs', '[]');
  localStorage.setItem('seori.dayclose.v1.recsUp', '1000');
})();
"""

SEED_LOCAL_PIN = r"""
(function(){
  try { if (sessionStorage.getItem('__v27_seeded')) return; sessionStorage.setItem('__v27_seeded', '1'); } catch (e) {}
  try { localStorage.clear(); } catch (e) {}
  localStorage.setItem('seori.dayclose.v1.recs', '[]');
  localStorage.setItem('seori.dayclose.v1.recsUp', '1000');
  localStorage.setItem('seori.pin.v1', '__PIN__');
  localStorage.setItem('seori.pinok.v1', '__PIN__');
})();
""".replace("__PIN__", PIN_HASH)


class Net:
    """검사 폰 하나의 네트워크 스위치 + 운영 경로 요청 감시"""

    def __init__(self, prod_writes):
        self.block_boot = False
        self.prod_writes = prod_writes

    def handler(self, route):
        req = route.request
        u, m = req.url, req.method
        try:
            if "firestore.googleapis.com" in u or ("firebase" in u and "googleapis" in u) or "identitytoolkit.googleapis.com" in u or "securetoken.googleapis.com" in u:
                if "/shops/seori/" in u or u.rstrip("/").endswith("/shops/seori") or "/shops/seori?" in u:
                    self.prod_writes.append(m + " " + u[:140])
                if self.block_boot:
                    route.abort()
                    return
        except Exception:  # noqa: BLE001
            pass
        route.continue_()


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


def open_phone(b, errs, prod_writes, init_js=SEED_LOCAL, service_workers="block", block_boot=False):
    ctx = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, locale="ko-KR",
                        timezone_id="Asia/Seoul", service_workers=service_workers,
                        permissions=["clipboard-read", "clipboard-write"])
    ctx.add_init_script(init_js)
    net = Net(prod_writes)
    net.block_boot = block_boot
    ctx.route("**/*", net.handler)
    page = ctx.new_page()
    page.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
    page.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
    page.goto(f"http://127.0.0.1:{PORT}/index.html", wait_until="load", timeout=60000)
    page.wait_for_timeout(800)
    return ctx, page, net


def hook_state(page):
    return page.evaluate("() => window.__t ? window.__t.st() : null")


def fire_visible(page, ev="visibilitychange"):
    page.evaluate(r"""(ev) => {
      Object.defineProperty(document, 'hidden', { get: () => false, configurable: true });
      Object.defineProperty(document, 'visibilityState', { get: () => 'visible', configurable: true });
      if (ev === 'pageshow') window.dispatchEvent(new PageTransitionEvent('pageshow', { persisted: false }));
      else document.dispatchEvent(new Event('visibilitychange'));
    }""", ev)


def tab(page, name, wait=600):
    page.click(f".tabbar .tb[data-tab='{name}']")
    page.wait_for_timeout(wait)


def net_state(page):
    return page.evaluate(r"""() => {
      const t = (e) => e ? (e.textContent || '').replace(/\s+/g, ' ').trim() : '';
      const pill = document.getElementById('btnNet'), bar = document.getElementById('netBar');
      const ic = pill ? pill.querySelector('.netpill-ic') : null;
      const pcs = pill ? getComputedStyle(pill) : null;
      return {
        pill: t(document.getElementById('netPillTx')), ariaBusy: pill ? pill.getAttribute('aria-busy') : null,
        barHidden: bar.hidden, barText: t(document.getElementById('netBarTx')), cls: document.body.className,
        pillBg: pcs ? pcs.backgroundColor : '', spin: ic ? getComputedStyle(ic).animationName : '',
        offHidden: document.getElementById('offBar').hidden,
        toast: t(document.getElementById('toast')), toastOn: !!document.querySelector('#toast.on'),
      };
    }""")


def card_names(page):
    return page.evaluate("() => [...document.querySelectorAll('#stmtList .stmt .cust-name')].map(x => (x.textContent || '').trim())")


def store_js(page):
    return page.evaluate(r"""() => {
      const out = { entries: {}, pending: null, tomb: null, keys: [] };
      for (let i = 0; i < localStorage.length; i++) {
        const k = localStorage.key(i);
        out.keys.push(k);
        if (k.indexOf('seori.entry.v1.') === 0) out.entries[k] = localStorage.getItem(k);
      }
      try { out.pending = JSON.parse(localStorage.getItem('seori.pending.v1') || 'null'); } catch (e) {}
      try { out.tomb = JSON.parse(localStorage.getItem('seori.tomb.v1') || 'null'); } catch (e) {}
      return out;
    }""")


def pending_count(st):
    p = st.get("pending") or {}
    n = 0
    for v in p.values():
        if isinstance(v, dict):
            n += len(v)
    return n


def clean_err(e):
    s = str(e)
    return not any(x in s for x in ("ERR_INTERNET_DISCONNECTED", "Could not reach Cloud Firestore backend",
                                    "Failed to get document", "unavailable", "favicon", "Network request failed",
                                    "ERR_FAILED", "offline", "permission", "not-found", "Failed to fetch",
                                    "ERR_ABORTED", "net::ERR", "Quota"))


FINISHED = {"v": False}


def finish_checks(prod_writes):
    FINISHED["v"] = True
    try:
        cleanup_test_shop()
        left = sum(len(sdk_list(c)) for c in COLS) + sum(1 for c in CFGS if sdk_get("config", c))
        ok("검사 뒤 shops/seori-test27 비움 (모든 컬렉션·config 0건)", left == 0, left)
    except Exception as e:  # noqa: BLE001
        ok("검사 구역 정리", False, str(e))
    ok("★ 운영 shops/seori 요청 0건 — 검사 브라우저는 shops/seori-test27 만 씀", len(prod_writes) == 0, prod_writes[:4])


def main():
    tmp = TMP
    shutil.rmtree(tmp, ignore_errors=True)
    os.makedirs(tmp)
    prepare(tmp)
    srv = serve(tmp)

    errsA, errsB, errsC, errsD, prod_writes = [], [], [], [], []
    ctxR = None
    try:
        with sync_playwright() as p:
            b = p.chromium.launch(args=["--no-sandbox"])
            ctxR, R = sdk_page(b, PORT)
            READER["page"] = R
            cleanup_test_shop()
            ok("S1-0 검사 전 shops/seori-test27 비움", sum(len(sdk_list(c)) for c in COLS) == 0)

            # ── S1 시드 ──
            now = int(time.time() * 1000)
            sts = []
            sts.append(rest_put("config", "auth", {"pinHash": PIN_HASH, "pinLen": 4, "updatedAt": now, "note": "서리놀이터 정산서 비밀번호"})[0])
            for eid, no, tk, kk, price, hhmm in [
                    ("e1", 1, "스텔라", "", 13000, "10:01"), ("e2", 2, "하늘", "", 5000, "10:02"),
                    ("e3", 3, "마미", "조혜경마미", 12000, "10:03")]:
                sts.append(rest_put("entries", eid, {"id": eid, "no": no, "date": T, "tiktok": tk, "kakao": kk,
                                                     "price": price, "ts": T + "T" + hhmm + ":00", "updatedAt": 1000 + no})[0])
            sts.append(rest_put("regulars", "r_stella", {"id": "r_stella", "tiktok": "스텔라", "kakao": "", "ts": T + "T08:00:00", "updatedAt": 1})[0])
            sts.append(rest_put("addrdb", addr_doc_id("스텔라"), {"id": addr_doc_id("스텔라"), "name": "스텔라", "phone": "010-8821-3390",
                                                                 "addr": "인천 연수구 송도과학로 16 12층", "kakao": "", "ts": T + "T09:00:00", "updatedAt": 1})[0])
            sts.append(rest_put("photo_items", "p_e1", {"pk": "e1", "name": "스텔라", "fileName": "정산서_스텔라_1.jpg",
                                                        "dataUrl": TINY_JPG, "createdAt": now, "updatedAt": 1, "entryNo": 1, "entryId": "e1"})[0])
            sts.append(rest_put("ai_send_queue", ai_doc_id(f"{T}|g:e1"), {"key": f"{T}|g:e1", "date": T, "name": "스텔라", "tiktok": "스텔라",
                                                                         "kakao": "", "status": "sent", "requestedAt": now - 900000,
                                                                         "sentAt": now - 800000, "updatedAt": now - 800000})[0])
            sts.append(rest_put("cs_items", "cs_test_01", {"date": T, "order": 1, "tiktok": "스텔라", "kakao": "제니퍼",
                                                           "cs": ["택배 언제 오나요?"], "last": "12/20 10:00", "status": "open", "updatedAt": 1})[0])
            ok("S1 시드 — config/auth · entries 3 · regulars · addrdb · photo_items · ai_send_queue · cs_items",
               all(x in (200, 201) for x in sts), sts)

            ctxA, A, netA = open_phone(b, errsA, prod_writes)
            ctxB, B, netB = open_phone(b, errsB, prod_writes)
            ok("S2-0 A·B 비밀번호 1515 로 열림", unlock(A) and unlock(B))

            # ── S2 연결 상태 ──
            la = wait_until(lambda: net_state(A)["pill"] == "실시간" and net_state(A)["offHidden"], 30000, 400)
            lb = wait_until(lambda: net_state(B)["pill"] == "실시간" and net_state(B)["offHidden"], 30000, 400)
            sa, sb = net_state(A), net_state(B)
            ok("★ S2 A·B 연결 — 알약 [🔄 ● 실시간](초록·aria-busy 없음) · 배너 숨김 · #offBar 숨김",
               la and lb and sa["pill"] == "실시간" and sb["pill"] == "실시간" and sa["ariaBusy"] is None and sb["ariaBusy"] is None
               and sa["barHidden"] and sb["barHidden"] and sa["pillBg"] == "rgb(227, 241, 231)" and "net-" not in sa["cls"] and "net-" not in sb["cls"],
               (sa, sb))

            # ── S3 초기 실시간 동기화 ──
            tab(A, "statement", 800); tab(B, "statement", 800)
            ok("★ S3 A·B 2번 탭 카드 3장 (스텔라·하늘·마미) — 서버 실시간 스냅샷",
               wait_until(lambda: "스텔라" in card_names(A) and "하늘" in card_names(A) and "마미" in card_names(A)
                          and "스텔라" in card_names(B) and "하늘" in card_names(B) and "마미" in card_names(B), 20000, 400),
               (card_names(A), card_names(B)))
            phA = A.evaluate("() => (document.body.textContent || '').includes('📷') ")
            ok("S3-b 사진(photo_items) 실시간 반영 — A 화면에 📷 표시", phA)

            # ── S4 A 판매 등록 → Firestore → B 실시간 ──
            tab(A, "input", 600)
            A.fill("#inpTikTok", "소라"); A.fill("#inpPrice", "7000")
            A.click("#btnSubmit"); A.wait_for_timeout(500)
            new1 = wait_until(lambda: next((d for d in sdk_list("entries") if d["f"].get("tiktok") == "소라"), None), 25000, 500)
            ok("★ S4 Firestore — A 판매 등록 → entries '소라' 7,000원", bool(new1) and new1["f"].get("price") == 7000, new1 and new1["f"])
            ok("★ S4 B 실시간 — 2번 탭 카드 4장에 '소라' · B 알약 실시간 유지",
               wait_until(lambda: "소라" in card_names(B) and net_state(B)["pill"] == "실시간", 25000, 400),
               (card_names(B), net_state(B)))
            tab(A, "statement", 500)

            # ── S5 B 오프라인 → 끊김 → 오프라인 판매 → 온라인 복귀 ──
            ctxB.set_offline(True)
            offB = wait_until(lambda: (lambda s: s if s["pill"] == "끊김" and not s["barHidden"] else None)(net_state(B)), 12000, 200)
            ok("★ S5 B 오프라인 → 알약 '끊김' + 노란 배너 `⚠️ 끊김 → 🔄 누르면 바로 복구` · body.net-off · #offBar 표시(상태)",
               bool(offB) and offB["barText"] == "⚠️ 끊김 → 🔄 누르면 바로 복구" and "net-off" in offB["cls"] and not offB["offHidden"],
               net_state(B))
            B.screenshot(path=os.path.join(PREVIEW, "cloud_390_B_offline.png"))

            tab(B, "input", 600)
            B.fill("#inpTikTok", "오프라인손님"); B.fill("#inpPrice", "9000")
            B.click("#btnSubmit"); B.wait_for_timeout(600)
            st_off = store_js(B)
            got_local = any(json.loads(v).get("tiktok") == "오프라인손님" for v in st_off["entries"].values())
            ok("S5-b B 오프라인 판매 → 로컬에 저장(pending) · Firestore 엔 아직 없음",
               got_local and pending_count(st_off) >= 1 and not any(d["f"].get("tiktok") == "오프라인손님" for d in sdk_list("entries")),
               (got_local, pending_count(st_off)))

            st_e5, _ = rest_put("entries", "e5", {"id": "e5", "no": 5, "date": T, "tiktok": "은지", "kakao": "", "price": 8000,
                                                   "ts": T + "T10:05:00", "updatedAt": 2005})
            ok("S5-c REST 로 e5(은지) 씀", st_e5 in (200, 201), st_e5)
            ok("S5-d A(온라인) 는 은지 실시간 수신 · B(오프라인) 는 아직 못 받음",
               wait_until(lambda: "은지" in card_names(A), 20000, 400) and "은지" not in card_names(B),
               (card_names(A), card_names(B)))

            ctxB.set_offline(False)
            backB = wait_until(lambda: (lambda s: s if s["pill"] == "실시간" and s["barHidden"] else None)(net_state(B)), 20000, 250)
            ok("★ S5-e B 온라인 복귀 → 알약 '실시간' · 배너 숨김 · body.net-off 해제",
               bool(backB) and "net-off" not in backB["cls"], net_state(B))
            tab(B, "statement", 700)
            ok("★ S5-f B 온라인 복귀 뒤 — 은지(서버) 실시간 반영 + 오프라인손님(로컬 pending) Firestore 로 올라감",
               wait_until(lambda: "은지" in card_names(B), 20000, 400)
               and wait_until(lambda: any(d["f"].get("tiktok") == "오프라인손님" for d in sdk_list("entries")), 25000, 500)
               and wait_until(lambda: pending_count(store_js(B)) == 0, 20000, 400),
               (card_names(B), [d["f"].get("tiktok") for d in sdk_list("entries")], pending_count(store_js(B))))
            ok("★ S5-g A 도 오프라인손님 실시간 수신 (B 가 올린 것)",
               wait_until(lambda: "오프라인손님" in card_names(A), 20000, 400), card_names(A))

            # ── S6 구독이 죽은 화면(구독 해제) → 서버에 e6(보리) → 🔄 알약 탭 ──
            B.evaluate("() => window.__t.teardown()")
            hs0 = hook_state(B)
            st_e6, _ = rest_put("entries", "e6", {"id": "e6", "no": 6, "date": T, "tiktok": "보리", "kakao": "", "price": 11000,
                                                   "ts": T + "T10:06:00", "updatedAt": 2006})
            B.wait_for_timeout(1500)
            ok("S6-0 구독 0개(죽은 화면) · REST e6(보리) 씀 → B 는 못 받음 · 알약은 아직 실시간(조용히 굳은 상태)",
               hs0 and hs0["unsubs"] == 0 and st_e6 in (200, 201) and "보리" not in card_names(B)
               and net_state(B)["pill"] == "실시간",
               (hs0, st_e6, card_names(B), net_state(B)))
            ok("S6-0b A 는 보리 실시간 수신", wait_until(lambda: "보리" in card_names(A), 20000, 400), card_names(A))

            # 알약 탭 — 연결 중… 상태를 잡기 위해 CDP 지연을 잠깐 준다
            cdp = ctxB.new_cdp_session(B)
            try:
                cdp.send("Network.enable")
                cdp.send("Network.emulateNetworkConditions", {"offline": False, "latency": 900,
                                                              "downloadThroughput": -1, "uploadThroughput": -1})
            except Exception:  # noqa: BLE001
                pass
            B.evaluate("() => document.getElementById('btnNet').click()")
            busy = wait_until(lambda: (lambda s: s if s["pill"] == "연결 중…" else None)(net_state(B)), 4000, 80)
            ok("★ S6-1 알약 탭 → 알약 [🔄 ● 연결 중…] (aria-busy=true · 🔄 회전 · body.net-busy) + 배너 '🔄 서버에서 다시 불러오는 중…'",
               bool(busy) and busy["ariaBusy"] == "true" and busy["spin"] == "netspin" and "net-busy" in busy["cls"]
               and not busy["barHidden"] and busy["barText"] == "🔄 서버에서 다시 불러오는 중…",
               (busy, net_state(B)))
            B.screenshot(path=os.path.join(PREVIEW, "cloud_390_B_reconnecting.png"))
            try:
                cdp.send("Network.emulateNetworkConditions", {"offline": False, "latency": 0,
                                                              "downloadThroughput": -1, "uploadThroughput": -1})
            except Exception:  # noqa: BLE001
                pass
            doneB = wait_until(lambda: (lambda s: s if s["pill"] == "실시간" and s["barHidden"] else None)(net_state(B)), 30000, 250)
            ok("★ S6-2 성공 → 알약 '실시간' · 배너 숨김 · aria-busy 해제 · 토스트 없음",
               bool(doneB) and doneB["ariaBusy"] is None and "net-" not in doneB["cls"] and not doneB["toastOn"] and doneB["toast"] == "",
               net_state(B))
            ok("★ S6-3 getDocsFromServer 로 서버 최신 반영 — B 2번 탭 카드에 '보리' (죽은 구독 동안 못 받았던 것) · 구독 15개 다시 붙음",
               wait_until(lambda: "보리" in card_names(B), 12000, 300) and (hook_state(B) or {}).get("unsubs", 0) >= 14,
               (card_names(B), hook_state(B)))
            B.screenshot(path=os.path.join(PREVIEW, "cloud_390_B_after_reconnect.png"))
            ok("S6-4 B 가 다시 실시간 — 새 판매(은지) 또 들어오는지 확인용으로 e7 REST 씀 → B 실시간 수신",
               (rest_put("entries", "e7", {"id": "e7", "no": 7, "date": T, "tiktok": "수빈", "kakao": "", "price": 29000,
                                            "ts": T + "T10:07:00", "updatedAt": 2007})[0] in (200, 201))
               and wait_until(lambda: "수빈" in card_names(B), 15000, 300), card_names(B))

            # ── S7 🔄 중 로컬 유지 — 입력 중 칸(값·포커스) · 스크롤 · 로컬 저장 ──
            tab(B, "input", 600)
            B.fill("#inpTikTok", "입력중손님"); B.fill("#inpPrice", "3000")
            B.focus("#inpTikTok")
            B.evaluate("() => window.scrollTo(0, 420)")
            B.wait_for_timeout(200)
            before = store_js(B)
            sc_before = B.evaluate("() => Math.round(window.scrollY)")
            # 스크롤 유지 확인을 위해 REST 로 하나 더 (보리2 → 없음) … 입력칸/스크롤만 확인
            B.evaluate("() => document.getElementById('btnNet').click()")
            wait_until(lambda: net_state(B)["pill"] == "실시간" and net_state(B)["ariaBusy"] is None and net_state(B)["barHidden"], 20000, 200)
            B.wait_for_timeout(400)
            after = store_js(B)
            keep = B.evaluate(r"""() => ({
              t: document.getElementById('inpTikTok').value, p: document.getElementById('inpPrice').value,
              active: (document.activeElement || {}).id || '', scrollY: Math.round(window.scrollY),
              cards: document.querySelectorAll('#stmtList .stmt').length,
            })""")
            same_entries = before["entries"] == after["entries"]
            ok("★ S7 알약 탭(재연결) 중 — 입력 중 칸 값 '입력중손님'·'3,000' 그대로 · 포커스 inpTikTok 복귀 · 스크롤 420 유지",
               keep["t"] == "입력중손님" and keep["p"].replace(",", "") == "3000" and keep["active"] == "inpTikTok"
               and abs(keep["scrollY"] - sc_before) <= 4, (keep, sc_before))
            ok("★ S7-b 로컬 저장 그대로 — entries/pending/tomb 변경 없음 (로컬 우선 데이터 보존)",
               same_entries and before["pending"] == after["pending"] and before["tomb"] == after["tomb"],
               (sorted(k for k in set(before["entries"]) | set(after["entries"]) if before["entries"].get(k) != after["entries"].get(k))[:6],
                pending_count(before), pending_count(after)))
            ok("S7-c 사용자 입력칸이 없을 때도 재연결 뒤 구독 15개 · 알약 실시간", (hook_state(B) or {}).get("unsubs", 0) >= 14 and net_state(B)["pill"] == "실시간",
               (hook_state(B), net_state(B)))

            # ── S8 오프라인에서 알약 탭 → 실패 토스트 · 끊김 유지 ──
            tab(B, "statement", 500)
            ctxB.set_offline(True)
            wait_until(lambda: net_state(B)["pill"] == "끊김", 10000, 200)
            B.wait_for_timeout(300)
            B.evaluate("() => document.getElementById('btnNet').click()")
            failB = wait_until(lambda: (lambda s: s if "서버가 아직 바쁘거나 인터넷이 끊겼어요" in s["toast"] else None)(net_state(B)), 8000, 200)
            ok("★ S8 오프라인에서 알약 탭 → 토스트 '⚠️ 서버가 아직 바쁘거나 인터넷이 끊겼어요 · 잠시 뒤 다시 눌러 주세요' · 끊김 유지 · 배너 · aria-busy 해제",
               bool(failB) and failB["pill"] == "끊김" and not failB["barHidden"] and failB["ariaBusy"] is None,
               net_state(B))
            B.screenshot(path=os.path.join(PREVIEW, "cloud_390_B_reconnect_fail.png"))
            ctxB.set_offline(False)
            ok("S8-b 온라인 복귀 → 실시간", wait_until(lambda: net_state(B)["pill"] == "실시간" and net_state(B)["barHidden"], 15000, 250), net_state(B))
            B.wait_for_timeout(400)

            # ── S9 자동 재구독 — 구독 0개(죽은 화면) + 1.5초(NET_MS) 지남 + REST e8(아영) → visibilitychange ──
            B.evaluate("() => window.__t.teardown()")
            rest_put("entries", "e8", {"id": "e8", "no": 8, "date": T, "tiktok": "아영", "kakao": "", "price": 33000,
                                        "ts": T + "T10:08:00", "updatedAt": 2008})
            B.wait_for_timeout(1700)      # NET_MS(임시 1500ms) 초과
            ok("S9-0 B 는 아영을 못 받은 상태 (구독 0개 · 1.7초 지남)", (hook_state(B) or {}).get("unsubs") == 0 and "아영" not in card_names(B),
               (hook_state(B), card_names(B)))
            fire_visible(B, "visibilitychange")
            ok("★ S9 visibilitychange 자동 재구독 — 조용히 다시 붙어 아영 반영 · 구독 15개 복구 · 알약 실시간 · 토스트 없음",
               wait_until(lambda: "아영" in card_names(B) and net_state(B)["pill"] == "실시간", 15000, 250)
               and (hook_state(B) or {}).get("unsubs", 0) >= 14 and not net_state(B)["toastOn"],
               (card_names(B), net_state(B), hook_state(B)))
            # pageshow 도 같은 경로 — 구독 0개 + REST e9(모모) + 1.7초 뒤 pageshow
            B.evaluate("() => window.__t.teardown()")
            rest_put("entries", "e9", {"id": "e9", "no": 9, "date": T, "tiktok": "모모", "kakao": "", "price": 8000,
                                        "ts": T + "T10:09:00", "updatedAt": 2009})
            B.wait_for_timeout(1700)
            fire_visible(B, "pageshow")
            ok("★ S9-b pageshow 자동 재구독 경로 — 모모 반영 · 구독 15개 · 알약 실시간 유지 · 토스트 없음",
               wait_until(lambda: "모모" in card_names(B), 15000, 250) and net_state(B)["pill"] == "실시간"
               and (hook_state(B) or {}).get("unsubs", 0) >= 14 and not net_state(B)["toastOn"],
               (card_names(B), net_state(B), hook_state(B)))
            # 구독 오류 상태(CL.err) → 끊김 알약·배너 → 돌아오면 자동 재구독으로 실시간 복귀
            B.evaluate("() => window.__t.err()")
            B.wait_for_timeout(200)
            errB = net_state(B)
            ok("★ S9-c 구독 오류 상태(CL.err) → 알약 '끊김' + 노란 배너", errB["pill"] == "끊김" and not errB["barHidden"] and "net-off" in errB["cls"], errB)
            fire_visible(B, "visibilitychange")
            ok("★ S9-d 오류 상태에서 돌아오면 자동 재구독 → 알약 '실시간' · 배너 숨김 · 구독 15개",
               wait_until(lambda: net_state(B)["pill"] == "실시간" and net_state(B)["barHidden"], 15000, 250)
               and (hook_state(B) or {}).get("unsubs", 0) >= 14 and (hook_state(B) or {}).get("err") is False,
               (net_state(B), hook_state(B)))

            ok("A · B 콘솔/페이지 오류 0건 (네트워크 일시 오류 제외)",
               not [e for e in errsA if clean_err(e)] and not [e for e in errsB if clean_err(e)],
               ([e for e in errsA if clean_err(e)][:3], [e for e in errsB if clean_err(e)][:3]))
            ctxA.close(); ctxB.close()

            # ── S10 부팅 실패(서버 막힘 · 첫 로드부터) → 끊김 + 배너 → 풀고 돌아오면 자동 재연결 ──
            ctxC, C, netC = open_phone(b, errsC, prod_writes, init_js=SEED_LOCAL_PIN, block_boot=True)
            ok("S10-0 C 비밀번호 1515 로 열림 (로컬 해시)", unlock(C))
            offC = wait_until(lambda: (lambda s: s if s["pill"] == "끊김" and not s["barHidden"] else None)(net_state(C)), 20000, 300)
            ok("★ S10 부팅 실패 → 알약 '끊김' + 노란 배너 (로컬 해시로 잠금 해제 · 화면은 뜸) · 서버 데이터 0장",
               bool(offC) and offC["barText"] == "⚠️ 끊김 → 🔄 누르면 바로 복구" and "net-off" in offC["cls"]
               and len(card_names(C)) == 0, (net_state(C), card_names(C)))
            netC.block_boot = False
            fire_visible(C, "visibilitychange")
            liveC = wait_until(lambda: net_state(C)["pill"] == "실시간" and net_state(C)["barHidden"], 25000, 300)
            tab(C, "statement", 800)
            ok("★ S10-b 돌아오면(bootCloud 1회 재시도) 자동 연결 — 알약 '실시간' · 배너 숨김 · 서버 카드 로드",
               bool(liveC) and wait_until(lambda: "스텔라" in card_names(C), 20000, 400),
               (net_state(C), card_names(C)))
            ok("S10-c C 콘솔/페이지 오류 0건 (네트워크 일시 오류 제외)", not [e for e in errsC if clean_err(e)], [e for e in errsC if clean_err(e)][:3])
            ctxC.close()

            # ── S11 서비스 워커 캐시 — seori-sales- 캐시만 삭제 ──
            ctxD, D, netD = open_phone(b, errsD, prod_writes, service_workers="allow")
            ok("S11-0 D 열림 · 서비스 워커 준비", unlock(D))
            sw_ok = D.evaluate(r"""async () => {
              try {
                const reg = await navigator.serviceWorker.ready;
                return !!reg && !!reg.active;
              } catch (e) { return false; }
            }""")
            D.wait_for_timeout(500)
            D.evaluate(r"""async () => {
              await caches.open('seori-sales-v26').then(c => c.put('/__v27_dummy__', new Response('x')));
              await caches.open('other-app-cache').then(c => c.put('/__v27_other__', new Response('x')));
            }""")
            keys0 = D.evaluate("async () => await caches.keys()")
            D.evaluate("() => document.getElementById('btnNet').click()")
            doneD = wait_until(lambda: net_state(D)["pill"] == "실시간" and net_state(D)["ariaBusy"] is None and net_state(D)["barHidden"], 20000, 200)
            keys1 = D.evaluate("async () => await caches.keys()")
            ok("★ S11 서비스 워커 캐시 — 알약 탭 → seori-sales-v26 삭제 · 다른 캐시(other-app-cache)는 그대로 · sw.active 유지",
               sw_ok and "seori-sales-v26" in keys0 and "other-app-cache" in keys0
               and not any(str(k).startswith("seori-sales-") for k in keys1) and "other-app-cache" in keys1 and bool(doneD),
               (sw_ok, keys0, keys1, net_state(D)))
            ok("S11-b D 콘솔/페이지 오류 0건 (네트워크 일시 오류 제외)", not [e for e in errsD if clean_err(e)], [e for e in errsD if clean_err(e)][:3])
            ctxD.close()

            finish_checks(prod_writes)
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
                ok("검사 뒤 shops/seori-test27 비움 (모든 컬렉션 0건)", left == 0, left)
            except Exception as e:  # noqa: BLE001
                ok("검사 구역 정리", False, str(e))
            ok("★ 운영 shops/seori 요청 0건 — 검사 브라우저는 shops/seori-test27 만 씀", len(prod_writes) == 0, prod_writes[:4])
        srv.shutdown()
        shutil.rmtree(tmp, ignore_errors=True)

    json.dump({"results": results}, open(os.path.join(LOGS, "test_v27_cloud_result.json"), "w", encoding="utf-8"),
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
