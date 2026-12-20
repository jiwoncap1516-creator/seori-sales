#!/usr/bin/env python3
"""서리놀이터 정산서 v28 — 실제 Firestore 검사 구역(shops/seori-test28)
🧹 localStorage 저장공간 자동 정리 · 기록 복구 (QuotaExceededError · 옛 화면 0원 멈춤 해결)

운영 경로(shops/seori)는 절대 건드리지 않는다 — index.html 임시 복사본에서 매장 경로만
`shops/seori-test28` 로, API 키만 검사용 키로 바꿔 실제 Firestore 에 연결한다.
(임시 복사본에만 읽기 전용 상태 훅 `window.__v28` 를 붙인다 — 저장소 index.html 은 그대로.)

확인하는 것
  S1  shops/seori-test28 시드 — 오늘 entries 5 · 어제 2 · 12일 전 2 · regulars · addrdb · archives 3 · photo_items · cs_items · config/auth
  S2  폰 A(정상) — ?v=28 연결 → 오늘 0건이던 기기에 서버에서 강제 복구(netPullFromServer → renderAll)
      오늘 5줄 · 2번 탭 카드 5장 · localStorage 에 오늘 5 · archives 3 · 12일 전 entries 도 그대로(압박 아님)
      · __v28.gc().pulled/recovered true · quota false · pressure false
  S3  폰 B(5MB 꽉 참 — 서리놀이터 archives·옛 entries 찌꺼기 있음) —
      부팅 자동 정리(gcLocalStorage 'safe') → archives·7일 넘은 entries 삭제(서버 사본은 그대로) →
      서버 오늘 5건이 localStorage 에 저장·렌더 · 다른 앱 filler 는 그대로 · pending/tomb/pin/pinOk/dev/ui_state/regulars/addrdb 그대로
  S4  폰 C(5MB 꽉 참 — 다른 앱 filler 뿐, 서리놀이터 찌꺼기 0) —
      서버 오늘 5건이 메모리(LS_MEM)에라도 들어와 화면에 5줄·카드 5장 표시(0원 멈춤 없음) ·
      폰 C 에서 새 판매 등록 → Firestore 에 기록됨 → 폰 A 실시간 수신 · 다른 앱 filler 0개 삭제
  S5  ★ 운영 shops/seori 요청 0건 · 끝나면 shops/seori-test28 비움

실행:
  LD_LIBRARY_PATH=/workspace/.pwlibs/root/usr/lib/x86_64-linux-gnu:/workspace/.pwlibs/root/usr/lib \\
    python3 tests/test_v28_cloud_sync.py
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
PORT = 8882
TEST_SHOP = "seori-test28"
KEY = "AIzaSyBCHp7YWGhFD3lV7tHjDM5MMXDvDSv_nP4"
PROJECT = "dream-karrot-shop"
COLS = ["entries", "regulars", "addrs", "addrdb", "hiddenCards", "archives", "photo_items", "ai_send_queue", "ai_cs_board", "cs_items"]
CFGS = ["auth", "shopinfo", "prices", "dayclose", "reghidden"]
PREVIEW = os.path.join(ROOT, "_test", "v28_cloud")
LOGS = os.path.join(ROOT, "tests", "logs")
TMP = os.path.join(ROOT, "_test", "v28_cloud_tmp")
results = []
os.makedirs(PREVIEW, exist_ok=True)
os.makedirs(LOGS, exist_ok=True)

KST = datetime.timezone(datetime.timedelta(hours=9))
NOW = datetime.datetime.now(KST)
T = NOW.strftime("%Y-%m-%d")
YDAY = (NOW - datetime.timedelta(days=1)).strftime("%Y-%m-%d")
OLD = (NOW - datetime.timedelta(days=12)).strftime("%Y-%m-%d")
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


# ── Firebase JS SDK 읽기 도우미 (REST 429 대비) ──────────────────────────────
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
    hook = ("var LS_QUOTA_CHARS = 5242880; window.__v28 = {"
            " gc: function(){ return { quota: LS_GC.quota, pressure: LS_GC.pressure, mem: LS_GC.mem, freed: LS_GC.freed,"
            " runs: LS_GC.runs, pulled: LS_GC.pulled, recovered: LS_GC.recovered, memKeys: Object.keys(LS_MEM).length, log: LS_GC.log.slice() }; },"
            " usage: function(){ return lsUsage(); },"
            " today: function(){ return lsTodayEntryCount(); },"
            " lsToday: function(){ var n=0,t=TODAY(); lsAllKeys().forEach(function(k){ if(k.indexOf(K.entry)===0 && !lsMemKey(k) && lsEntryDateOf(k)===t) n++; }); return n; },"
            " memToday: function(){ var n=0,t=TODAY(); Object.keys(LS_MEM).forEach(function(k){ if(k.indexOf(K.entry)===0 && lsEntryDateOf(k)===t) n++; }); return n; },"
            " pull: function(){ return lsPullAndRender(); } };" + chr(10))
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

    def __init__(self, prod_writes):
        self.prod_writes = prod_writes

    def handler(self, route):
        req = route.request
        u, m = req.url, req.method
        try:
            if "firestore.googleapis.com" in u or "identitytoolkit.googleapis.com" in u or "securetoken.googleapis.com" in u:
                if "/shops/seori/" in u or u.rstrip("/").endswith("/shops/seori") or "/shops/seori?" in u:
                    self.prod_writes.append(m + " " + u[:140])
        except Exception:  # noqa: BLE001
            pass
        route.continue_()


FILL_EXACT = r"""
  function fillExact(prefix, sizes){
    sizes.forEach(function(sz){
      var chunk = new Array(sz + 1).join('x'), i = 0;
      while (i < 300){
        try { localStorage.setItem(prefix + sz + '_' + i, chunk); i++; } catch (e) { break; }
      }
    });
  }
  fillExact('other_app_fine_', [100000, 10000, 1000, 100, 10, 1]);
"""

SEED_A = r"""
(function(){
  try { if (sessionStorage.getItem('__v28A')) return; sessionStorage.setItem('__v28A', '1'); } catch (e) {}
  try { localStorage.clear(); } catch (e) {}
  localStorage.setItem('seori.dayclose.v1.recs', '[]');
})();
"""


def seed_full(with_archives, guard):
    """5MB 꽉 찬 폰 — 다른 앱 filler + (선택) 서리놀이터 archives·옛 entries 찌꺼기.
       오늘 entries 는 로컬에 0건으로 시작한다(서버에서 강제 복구되는지 보려고)."""
    before = r"""
  var S = __SEED__;
  localStorage.setItem('seori.pin.v1', S.pin);
  localStorage.setItem('seori.pinok.v1', S.pin);
  localStorage.setItem('seori.dev.v1', '1');
  localStorage.setItem('seori.ui_state.v1', JSON.stringify({ v: 1, tab: 'input' }));
  localStorage.setItem('seori.regular.v1.r_stella', JSON.stringify({ id: 'r_stella', tiktok: '스텔라', kakao: '', ts: S.today + 'T08:00:00', updatedAt: 1 }));
  localStorage.setItem('seori.addrdb.v1.' + S.addrId, JSON.stringify({ id: S.addrId, name: '스텔라', phone: '010-8821-3390', addr: '인천 연수구 송도과학로 16 12층', kakao: '', ts: S.today + 'T09:00:00', updatedAt: 1 }));
  localStorage.setItem('seori.pending.v1', JSON.stringify({ entries: {}, regulars: {}, addrs: {}, addrdb: {}, hiddenCards: {}, archives: {}, auth: {} }));
  localStorage.setItem('seori.tomb.v1', JSON.stringify({ entries: {}, regulars: {}, addrs: {}, addrdb: {}, hiddenCards: {}, archives: {} }));
  localStorage.setItem('seori.dayclose.v1.recs', '[]');
  /* 어제·옛날 entries 로컬 사본 — 어제 것은 유지, 7일 넘은 옛 것은 정리 대상 */
  localStorage.setItem('seori.entry.v1.jy1', JSON.stringify({ id: 'jy1', no: 1, date: S.yday, tiktok: '어제로컬', kakao: '', price: 5000, ts: S.yday + 'T10:00:00', updatedAt: 1 }));
  localStorage.setItem('seori.entry.v1.jo1', JSON.stringify({ id: 'jo1', no: 1, date: S.old, tiktok: '옛로컬1', kakao: '', price: 6000, ts: S.old + 'T10:00:00', updatedAt: 1 }));
  localStorage.setItem('seori.entry.v1.jo2', JSON.stringify({ id: 'jo2', no: 2, date: S.old, tiktok: '옛로컬2', kakao: '', price: 7000, ts: S.old + 'T10:01:00', updatedAt: 1 }));
  __ARCH__
  __FILL__
""".replace("__SEED__", json.dumps({"pin": PIN_HASH, "today": T, "yday": YDAY, "old": OLD, "addrId": addr_doc_id("스텔라")}, ensure_ascii=False)) \
   .replace("__ARCH__", ("for (var a = 1; a <= 3; a++){ localStorage.setItem('seori.archives.v1.junk' + a, JSON.stringify({ id: 'junk' + a, name: '보관' + a, ids: [], at: 1, updatedAt: a, pad: new Array(40001).join('q') })); }" if with_archives else "")) \
   .replace("__FILL__", FILL_EXACT)
    return "".join([
        "(function(){",
        f"  try {{ if (sessionStorage.getItem('{guard}')) return; sessionStorage.setItem('{guard}', '1'); }} catch (e) {{}}",
        "  try { localStorage.clear(); } catch (e) {}",
        before,
        "})();"])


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


def open_phone(b, errs, prod_writes, init_js):
    ctx = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, locale="ko-KR",
                        timezone_id="Asia/Seoul", service_workers="block",
                        permissions=["clipboard-read", "clipboard-write"])
    ctx.add_init_script(init_js)
    ctx.route("**/*", Net(prod_writes).handler)
    page = ctx.new_page()
    page.on("console", lambda m: errs.append(m.text + " @ " + str((m.location or {}).get("url", ""))[:200]) if m.type == "error" else None)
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


def ui_state(page):
    return page.evaluate(r"""() => {
      const S_ADDR_ID = "abjrsiqTthZTrnbw";
      const t = (e) => e ? (e.textContent || '').replace(/\s+/g, ' ').trim() : '';
      const keys = [];
      for (let i = 0; i < localStorage.length; i++) keys.push(localStorage.key(i));
      return {
        rows: document.querySelectorAll('#todayList .trow:not(.thead)').length,
        names: [...document.querySelectorAll('#todayList .trow:not(.thead)')].map(x => t(x)).join(' | '),
        sum: t(document.getElementById('topSum')),
        pill: t(document.getElementById('netPillTx')), barHidden: document.getElementById('netBar').hidden,
        unus: keys.filter(k => k.indexOf('other_app_') === 0).length,
        arch: keys.filter(k => k.indexOf('seori.archives.v1.') === 0).length,
        entLocal: keys.filter(k => k.indexOf('seori.entry.v1.') === 0).length,
        localKeys: {
          pin: keys.indexOf('seori.pin.v1') >= 0, pinok: keys.indexOf('seori.pinok.v1') >= 0,
          dev: keys.indexOf('seori.dev.v1') >= 0, ui: keys.indexOf('seori.ui_state.v1') >= 0,
          reg: keys.indexOf('seori.regular.v1.r_stella') >= 0, addrdb: keys.indexOf('seori.addrdb.v1.' + S_ADDR_ID) >= 0,
          pending: keys.indexOf('seori.pending.v1') >= 0, tomb: keys.indexOf('seori.tomb.v1') >= 0,
          o1: keys.indexOf('seori.entry.v1.o1') >= 0, jo1: keys.indexOf('seori.entry.v1.jo1') >= 0, jy1: keys.indexOf('seori.entry.v1.jy1') >= 0,
        },
      };
    }""")


def g(page):
    return page.evaluate("() => window.__v28 ? window.__v28.gc() : null")


def wait_recovered(page, timeout=25000):
    """lsBootRecover → netPullFromServer → renderAll 이 끝나(g.pulled && g.recovered)를 기다린다"""
    return wait_until(lambda: (lambda x: x if x and x["pulled"] and x["recovered"] else None)(g(page)), timeout, 250)


def add_sale(page, name, price):
    tab(page, "input", 500)
    page.fill("#inpTikTok", name)
    page.fill("#inpPrice", price)
    page.click("#btnSubmit")
    page.wait_for_timeout(900)


TODAY_ENTRIES = [("t1", 1, "스텔라", 13000), ("t2", 2, "하늘", 5000), ("t3", 3, "마미", 12000),
                 ("t4", 4, "루나", 8000), ("t5", 5, "소라", 7000)]
TODAY_SUM = sum(x[3] for x in TODAY_ENTRIES)
TODAY_NAMES = [x[2] for x in TODAY_ENTRIES]


def main():
    tmp = TMP
    shutil.rmtree(tmp, ignore_errors=True)
    os.makedirs(tmp)
    prepare(tmp)
    srv = serve(tmp)

    errsA, errsB, errsC, prod_writes = [], [], [], []
    ctxR = None
    FINISHED = {"v": False}
    try:
        with sync_playwright() as p:
            b = p.chromium.launch(args=["--no-sandbox"])
            ctxR, R = sdk_page(b, PORT)
            READER["page"] = R
            cleanup_test_shop()
            ok("S1-0 검사 전 shops/seori-test28 비움", sum(len(sdk_list(c)) for c in COLS) == 0)

            # ── S1 시드 ──
            now = int(time.time() * 1000)
            sts = []
            sts.append(rest_put("config", "auth", {"pinHash": PIN_HASH, "pinLen": 4, "updatedAt": now, "note": "서리놀이터 정산서 비밀번호"})[0])
            for eid, no, tk, price in TODAY_ENTRIES:
                sts.append(rest_put("entries", eid, {"id": eid, "no": no, "date": T, "tiktok": tk, "kakao": "", "price": price,
                                                     "ts": T + "T10:0" + str(no) + ":00", "updatedAt": 1000 + no})[0])
            for eid, no, tk, price in [("y1", 1, "어제하늘", 9000), ("y2", 2, "어제루나", 4000)]:
                sts.append(rest_put("entries", eid, {"id": eid, "no": no, "date": YDAY, "tiktok": tk, "kakao": "", "price": price,
                                                     "ts": YDAY + "T10:0" + str(no) + ":00", "updatedAt": 900 + no})[0])
            for eid, no, tk, price in [("o1", 1, "옛스텔라", 11000), ("o2", 2, "옛하늘", 6000)]:
                sts.append(rest_put("entries", eid, {"id": eid, "no": no, "date": OLD, "tiktok": tk, "kakao": "", "price": price,
                                                     "ts": OLD + "T10:0" + str(no) + ":00", "updatedAt": 500 + no})[0])
            sts.append(rest_put("regulars", "r_stella", {"id": "r_stella", "tiktok": "스텔라", "kakao": "", "ts": T + "T08:00:00", "updatedAt": 1})[0])
            sts.append(rest_put("addrdb", addr_doc_id("스텔라"), {"id": addr_doc_id("스텔라"), "name": "스텔라", "phone": "010-8821-3390",
                                                                 "addr": "인천 연수구 송도과학로 16 12층", "kakao": "", "ts": T + "T09:00:00", "updatedAt": 1})[0])
            for i, nm in enumerate(["보관함A", "보관함B", "보관함C"], 1):
                sts.append(rest_put("archives", f"arc{i}", {"id": f"arc{i}", "t": nm, "k": "", "name": nm, "ids": [f"e{i}"],
                                                             "at": now - i * 1000, "updatedAt": 10 + i})[0])
            sts.append(rest_put("photo_items", "p_t1", {"pk": "t1", "name": "스텔라", "fileName": "정산서_스텔라_1.jpg",
                                                        "dataUrl": TINY_JPG, "createdAt": now, "updatedAt": 1, "entryNo": 1, "entryId": "t1"})[0])
            sts.append(rest_put("cs_items", "cs_v28_01", {"date": T, "order": 1, "tiktok": "스텔라", "kakao": "제니퍼",
                                                          "cs": ["택배 언제 오나요?"], "last": "12/20 10:00", "status": "open", "updatedAt": 1})[0])
            ok("S1 shops/seori-test28 시드 — config/auth · entries 9(오늘 5·어제 2·12일 전 2) · regulars · addrdb · archives 3 · photo_items · cs_items",
               all(x in (200, 201) for x in sts), sts)

            # ── S2 폰 A(정상) — 오늘 로컬 0건 → 부팅 때 서버 강제 복구 ──
            ctxA, A = open_phone(b, errsA, prod_writes, SEED_A)
            ok("S2-0 A 비밀번호 1515 로 열림", unlock(A))
            liveA = wait_until(lambda: (lambda s: s if s["pill"] == "실시간" and s["barHidden"] else None)(ui_state(A)), 30000, 300)
            ok("★ S2-1 A 연결 — 알약 '실시간' · 배너 숨김", bool(liveA), ui_state(A))
            ok("★ S2-2 A 부팅 강제 복구 — 오늘 entries 가 로컬 0건이면 netPullFromServer → renderAll (오늘 5줄 · 합계)",
               wait_until(lambda: (lambda u: u if u["rows"] == 5 and u["sum"] == "{:,}원".format(TODAY_SUM) else None)(ui_state(A)), 25000, 300) is not None,
               ui_state(A))
            wait_recovered(A)
            ua = ui_state(A); ga = g(A)
            sum_txt = "{:,}원".format(TODAY_SUM)
            ok("★ S2-3 A 오늘 5줄 · 합계 %s · localStorage 9(오늘 5·어제 2·12일 전 2) · archives 3 · 압박 아님" % sum_txt,
               ua["rows"] == 5 and ua["sum"] == sum_txt and ua["arch"] == 3 and ua["entLocal"] == 9 and ua["localKeys"]["o1"]
               and A.evaluate("() => window.__v28.lsToday()") == 5 and A.evaluate("() => window.__v28.memToday()") == 0,
               (ua, ga, A.evaluate("() => ({ ls: window.__v28.lsToday(), mem: window.__v28.memToday() })")))
            ok("★ S2-4 A 상태 — 서버 강제 복구(pulled·recovered true) · quota false · pressure false · memKeys 0 (정상 저장공간)",
               ga is not None and ga["pulled"] and ga["recovered"] and not ga["quota"] and not ga["pressure"] and ga["memKeys"] == 0, ga)
            tab(A, "statement", 900)
            namesA = card_names(A)
            ok("★ S2-5 A 2번 탭 카드 5장 (스텔라·하늘·마미·루나·소라)", all(n in namesA for n in TODAY_NAMES) and len(namesA) == 5, namesA)
            tab(A, "input", 500)
            A.screenshot(path=os.path.join(PREVIEW, "cloud_390_A_recovered.png"))

            # ── S3 폰 B — 5MB 꽉 참 + 서리놀이터 archives·옛 entries 찌꺼기 ──
            ctxB, B = open_phone(b, errsB, prod_writes, seed_full(True, "__v28B"))
            ok("S3-0 B 비밀번호 1515 로 열림 (로컬 해시)", unlock(B))
            liveB = wait_until(lambda: (lambda s: s if s["pill"] == "실시간" and s["barHidden"] else None)(ui_state(B)), 30000, 300)
            ok("★ S3-1 B 연결 — 알약 '실시간' · 배너 숨김", bool(liveB), ui_state(B))
            ok("★ S3-2 B 부팅 자동 정리 후 서버 오늘 5건 저장·렌더 (오늘 5줄 · 합계 %s)" % sum_txt,
               wait_until(lambda: (lambda u: u if u["rows"] == 5 and u["sum"] == sum_txt else None)(ui_state(B)), 25000, 300) is not None,
               (ui_state(B), g(B)))
            wait_recovered(B)
            ub = ui_state(B); gb = g(B)
            ok("★ S3-3 B — archives 찌꺼기 3개 · 12일 전 옛 로컬 entries 정리 · 어제 로컬 entry 유지",
               ub["arch"] == 0 and not ub["localKeys"]["jo1"] and ub["localKeys"]["jy1"], ub)
            ok("★ S3-4 B — pressure true · 서버 강제 복구(pulled·recovered true) · 오늘 5건이 localStorage 에 저장(lsToday 5) · 옛 entries·archives 는 메모리에만",
               gb is not None and gb["pressure"] and gb["recovered"] and gb["pulled"]
               and B.evaluate("() => window.__v28.lsToday()") == 5 and gb["memKeys"] == 5,
               (gb, B.evaluate("() => ({ ls: window.__v28.lsToday(), mem: window.__v28.memToday(), u: window.__v28.usage() })")))
            ok("★ S3-5 B — 보호 키(pin·pinOk·dev·ui_state·regulars·addrdb·pending·tomb) · 어제 로컬 entry · 다른 앱 filler 그대로",
               all(ub["localKeys"][k] for k in ("pin", "pinok", "dev", "ui", "reg", "addrdb", "pending", "tomb", "jy1")) and ub["unus"] >= 30, ub)
            tab(B, "statement", 900)
            namesB = card_names(B)
            ok("★ S3-6 B 2번 탭 카드 5장 (서버 오늘 5건)", all(n in namesB for n in TODAY_NAMES) and len(namesB) == 5, namesB)
            tab(B, "input", 500)
            B.screenshot(path=os.path.join(PREVIEW, "cloud_390_B_after_gc.png"))

            # ── S4 폰 C — 다른 앱 filler 로만 5MB 꽉 참 (서리 찌꺼기 0) → 메모리 복구 + 새 판매가 Firestore 로 ──
            ctxC, C = open_phone(b, errsC, prod_writes, seed_full(False, "__v28C"))
            ok("S4-0 C 비밀번호 1515 로 열림 (로컬 해시)", unlock(C))
            liveC = wait_until(lambda: (lambda s: s if s["pill"] == "실시간" and s["barHidden"] else None)(ui_state(C)), 30000, 300)
            ok("★ S4-1 C 연결 — 알약 '실시간' · 배너 숨김", bool(liveC), ui_state(C))
            ok("★ S4-2 C — 저장공간이 꽉 차도 서버 오늘 5건이 메모리(LS_MEM)에라도 들어와 5줄 · 합계 %s 렌더 (0원 멈춤 없음)" % sum_txt,
               wait_until(lambda: (lambda u: u if u["rows"] == 5 and u["sum"] == sum_txt else None)(ui_state(C)), 25000, 300) is not None,
               (ui_state(C), g(C)))
            wait_recovered(C)
            uc = ui_state(C); gc_ = g(C)
            c_ls, c_mem = C.evaluate("() => window.__v28.lsToday()"), C.evaluate("() => window.__v28.memToday()")
            ok("★ S4-3 C — quota true · 오늘 5건 전부 저장(로컬 %d + 메모리 %d) · recovered·pulled true · 판매 손실 없음" % (c_ls, c_mem),
               gc_ is not None and gc_["quota"] and gc_["recovered"] and gc_["pulled"]
               and c_ls + c_mem == 5 and c_mem >= 1,
               (gc_, {"ls": c_ls, "mem": c_mem}))
            ok("★ S4-4 C — 다른 앱 filler 0개 삭제 · 서리놀이터 보호 키 그대로 · 어제 로컬 entry 유지",
               uc["unus"] >= 30 and all(uc["localKeys"][k] for k in ("pin", "pinok", "dev", "ui", "reg", "addrdb", "pending", "tomb", "jy1")),
               uc)
            tab(C, "statement", 900)
            namesC = card_names(C)
            ok("★ S4-5 C 2번 탭 카드 5장", all(n in namesC for n in TODAY_NAMES) and len(namesC) == 5, namesC)
            tab(C, "input", 500)
            C.screenshot(path=os.path.join(PREVIEW, "cloud_390_C_mem_recovered.png"))

            # 폰 C 에서 새 판매 → Firestore 기록 → 폰 A 실시간 수신
            add_sale(C, "서버복구손님", "9000")
            uc2 = ui_state(C)
            ok("★ S4-6 C 저장공간 꽉 찬 채 새 판매 등록 → 화면 6줄 · %s (로컬+메모리 6건)" % "{:,}원".format(TODAY_SUM + 9000),
               uc2["rows"] == 6 and uc2["sum"] == "{:,}원".format(TODAY_SUM + 9000) and "서버복구손님" in uc2["names"]
               and C.evaluate("() => window.__v28.lsToday() + window.__v28.memToday()") == 6,
               (uc2, C.evaluate("() => ({ ls: window.__v28.lsToday(), mem: window.__v28.memToday() })")))
            doc = wait_until(lambda: next((d for d in sdk_list("entries") if d["f"].get("tiktok") == "서버복구손님"), None), 25000, 500)
            ok("★ S4-7 C 새 판매가 Firestore(shops/seori-test28/entries)에 기록됨 — 9,000원 · 오늘 날짜",
               bool(doc) and doc["f"].get("price") == 9000 and doc["f"].get("date") == T, doc and doc["f"])
            tab(A, "statement", 600)
            ok("★ S4-8 폰 A(정상) 실시간 수신 — 2번 탭 카드에 '서버복구손님'",
               wait_until(lambda: "서버복구손님" in card_names(A), 20000, 400), card_names(A))
            C.screenshot(path=os.path.join(PREVIEW, "cloud_390_C_sale_saved.png"))

            ok("S5 A·B·C 콘솔/페이지 오류 0건 (QuotaExceededError·네트워크 일시 오류 제외)",
               not [e for e in errsA if clean_err(e)] and not [e for e in errsB if clean_err(e)] and not [e for e in errsC if clean_err(e)],
               ([e for e in errsA if clean_err(e)][:3], [e for e in errsB if clean_err(e)][:3], [e for e in errsC if clean_err(e)][:3]))
            ctxA.close(); ctxB.close(); ctxC.close()

            # ── S5 정리 · 운영 요청 0건 ──
            FINISHED["v"] = True
            cleanup_test_shop()
            left = sum(len(sdk_list(c)) for c in COLS) + sum(1 for c in CFGS if sdk_get("config", c))
            ok("검사 뒤 shops/seori-test28 비움 (모든 컬렉션·config 0건)", left == 0, left)
            ok("★ 운영 shops/seori 요청 0건 — 검사 브라우저는 shops/seori-test28 만 씀", len(prod_writes) == 0, prod_writes[:4])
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
                ok("검사 뒤 shops/seori-test28 비움 (모든 컬렉션 0건)", left == 0, left)
            except Exception as e:  # noqa: BLE001
                ok("검사 구역 정리", False, str(e))
            ok("★ 운영 shops/seori 요청 0건 — 검사 브라우저는 shops/seori-test28 만 씀", len(prod_writes) == 0, prod_writes[:4])
        srv.shutdown()
        shutil.rmtree(tmp, ignore_errors=True)

    json.dump({"results": results}, open(os.path.join(LOGS, "test_v28_cloud_result.json"), "w", encoding="utf-8"),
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
