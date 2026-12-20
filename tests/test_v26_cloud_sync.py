#!/usr/bin/env python3
"""서리놀이터 정산서 v26 — 실제 Firestore 검사 구역(shops/seori-test26) 두 폰 실시간 동기화

운영 경로(shops/seori)는 절대 건드리지 않는다 — index.html 임시 복사본에서 매장 경로만
`shops/seori-test26` 로, API 키만 검사용 키로 바꿔 두 폰(A·B)을 실제 Firestore 에 연결한다.

확인하는 것
  · phone A·B 에 오늘 판매 4건(스텔라·하늘·마미·루나) + 단골 + 주소록(스텔라 전화·주소) + ai_send_queue(3건)
  · A·B 2번 탭 — 스텔라 cand[] 후보 2칩 · 하늘 failReason fallback 후보 2칩 · 루나 후보 0 · 마미 저장 칩
  · A 스텔라 후보 칩 탭 → entries.kakao · regulars.kakao · addrdb.kakao(전화·주소 유지) Firestore 반영
    → B 실시간 저장 칩 · 후보 ✓ · 🔄 AI 재발송 강조 · B 3번 탭 고객 카드 '카톡 …'
  · B 하늘 fallback 후보 칩 탭 → entries.kakao · addrdb 새 줄 '하늘' → A 실시간 저장 칩
  · B 루나 직접 입력 '루나공방' + Enter → entries.kakao · addrdb 새 줄 '루나' → A 실시간 저장 칩
  · A 마미 저장 칩 탭 → '조혜경마미2' 수정 저장 → entries.kakao · addrdb.kakao(전화·주소 유지) → B 실시간
  · A 스텔라 🔄 AI 재발송 → ai_send_queue status=requested · kakao=김승희콩타작 스텔라 → B 실시간 ⏳ 요청됨
  · 운영 shops/seori 요청 0건 · 끝나면 shops/seori-test26 비움

실행:
  LD_LIBRARY_PATH=/workspace/.pwlibs/root/usr/lib/x86_64-linux-gnu:/workspace/.pwlibs/root/usr/lib \\
    python3 tests/test_v26_cloud_sync.py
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
TEST_SHOP = "seori-test26"
KEY = "AIzaSyBCHp7YWGhFD3lV7tHjDM5MMXDvDSv_nP4"
PROJECT = "dream-karrot-shop"
COLS = ["entries", "regulars", "addrs", "addrdb", "hiddenCards", "archives", "photo_items", "ai_send_queue", "ai_cs_board", "cs_items"]
PREVIEW = os.path.join(ROOT, "_test", "v26_cloud")
LOGS = os.path.join(ROOT, "tests", "logs")
TMP = os.path.join(ROOT, "_test", "v26_cloud_tmp")
results = []
os.makedirs(PREVIEW, exist_ok=True)
os.makedirs(LOGS, exist_ok=True)

KST = datetime.timezone(datetime.timedelta(hours=9))
T = datetime.datetime.now(KST).strftime("%Y-%m-%d")
CAND_STELLA = ["김승희콩타작 스텔라", "박명옥스텔라"]
FALLBACK_HANEUL = ["율사랑❤️김하늘", "하늘쌤"]


def ok(name, cond, detail=""):
    results.append((name, bool(cond), "" if cond else str(detail)[:1500]))
    print(("PASS " if cond else "FAIL ") + name + (("  — " + str(detail)[:600]) if detail and not cond else ""))


def wait_until(fn, timeout=30000, step=300):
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
_TOK_FILE = os.path.join(ROOT, "_test", "v26_cloud_token.json")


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
    r = urllib.request.Request(url, data=(json.dumps(data).encode() if data is not None else None),
                               headers={"Content-Type": "application/json", **({"Authorization": "Bearer " + tok} if tok else {})},
                               method=method)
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
    """shops/seori-test26 비우기 — JS SDK(읽기 도우미 페이지) 우선, REST 는 429 때가 있어 보조로만."""
    pg = READER["page"]
    done = False
    if pg is not None:
        try:
            for col in COLS:
                for d in sdk_list(col, TEST_SHOP):
                    pg.evaluate(SDK_DEL_JS, [TEST_SHOP, col, d["id"]])
            for cfg in ("auth", "shopinfo", "prices", "dayclose", "reghidden"):
                pg.evaluate(SDK_DEL_JS, [TEST_SHOP, "config", cfg])
            done = True
        except Exception:  # noqa: BLE001
            done = False
    if not done:
        try:
            for col in COLS:
                for d in rest_list(col):
                    rest_delete(col, d)
            for cfg in ("auth", "shopinfo", "prices", "dayclose", "reghidden"):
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
    open(p, "w", encoding="utf-8").write(html)


def serve(tmp):
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=tmp)
    handler.log_message = lambda *a, **k: None
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", PORT), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


SEED = r"""
(function(){
  try { if (sessionStorage.getItem('__seori_seeded_v26c')) return; sessionStorage.setItem('__seori_seeded_v26c', '1'); } catch (e) {}
  try { localStorage.clear(); } catch (e) {}
  /* v26 클라우드 검사 — 판매 4건·단골·주소록·ai_send_queue 는 Firestore(shops/seori-test26)에 미리 씀.
     폰은 빈 로컬에서 시작해 실시간 스냅샷으로 받는다. */
  localStorage.setItem('seori.dayclose.v1.recs', '[]');
  localStorage.setItem('seori.dayclose.v1.recsUp', '1000');
})();
"""


def unlock(page, pin="1515"):
    end = time.time() + 25
    while time.time() < end:
        if page.evaluate("() => !document.querySelector('#pinGate') || document.querySelector('#pinGate').hidden"):
            return True
        time.sleep(0.25)
    for d in pin:
        page.click(f'#keypad .key[data-k="{d}"]')
    page.click("#pinOk")
    okk = wait_until(lambda: page.evaluate("() => document.querySelector('#pinGate').hidden"), 20000)
    page.wait_for_timeout(300)
    return bool(okk)


def cloud_live(page):
    return page.evaluate("() => { const b = document.querySelector('#offBar'); return !!(b && b.hidden); }")


def open_phone(b, errs, guard=None):
    ctx = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, locale="ko-KR",
                        timezone_id="Asia/Seoul", service_workers="block", permissions=["clipboard-read", "clipboard-write"])
    ctx.add_init_script(SEED)
    page = ctx.new_page()

    def on_req(req):
        try:
            u = req.url
            if "firestore.googleapis.com" not in u and not ("firebase" in u and "googleapis.com" in u):
                return
            if "/shops/seori/" in u or "/shops/seori?" in u or u.rstrip("/").endswith("/shops/seori"):
                if guard is not None:
                    guard.append(req.method + " " + u[:140])
        except Exception:  # noqa: BLE001
            pass
    ctx.on("request", on_req)
    page.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
    page.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
    page.goto(f"http://127.0.0.1:{PORT}/index.html", wait_until="load", timeout=60000)
    page.wait_for_timeout(1000)
    return ctx, page


def tab(page, name, wait=600):
    page.click(f".tabbar .tb[data-tab='{name}']")
    page.wait_for_timeout(wait)


STATE_JS = r"""
() => {
  const t = (el) => el ? el.textContent.replace(/\s+/g, ' ').trim() : '';
  const out = { cards: {}, overflow: (() => { const de = document.documentElement; return { sw: de.scrollWidth, iw: window.innerWidth }; })(),
    toast: t(document.querySelector('#toast')) };
  document.querySelectorAll('#stmtList .stmt').forEach((c) => {
    const name = t(c.querySelector('.cust-name'));
    const fld = c.querySelector('.who .kk26, .who .kk26-saved');
    const aiBtn = c.querySelector('.sendrow .btn.ai-send');
    const aiq = c.querySelector('.aiq');
    out.cards[name] = {
      key: c.getAttribute('data-key'),
      fieldCls: fld ? fld.className : '', fieldText: fld ? t(fld) : '',
      inputVal: fld && fld.querySelector('.kk26-in') ? fld.querySelector('.kk26-in').value : null,
      cands: [...c.querySelectorAll('.kk26-cand')].map(b => ({ text: t(b), on: b.classList.contains('on') })),
      badge: t(c.querySelector('.v23aistat')),
      l2: aiq ? t(aiq.querySelector('.aiq-l2')) : '',
      ready: aiBtn ? aiBtn.classList.contains('kk26-ready') : false,
      aiBtnText: t(aiBtn),
    };
  });
  return out;
}
"""


def state(page):
    return page.evaluate(STATE_JS)


def clean_err(e):
    s = str(e)
    return not any(x in s for x in ("ERR_INTERNET_DISCONNECTED", "Could not reach Cloud Firestore backend",
                                    "Failed to get document", "unavailable", "favicon", "Network request failed",
                                    "ERR_FAILED", "offline", "permission", "not-found", "Failed to fetch"))


FINISHED = {"v": False}


def finish_checks(prod_writes):
    FINISHED["v"] = True
    try:
        cleanup_test_shop()
        left = sum(len(sdk_list(c)) for c in COLS)
        ok("검사 뒤 shops/seori-test26 비움 (모든 컬렉션 0건)", left == 0, left)
    except Exception as e:  # noqa: BLE001
        ok("검사 구역 정리", False, str(e))
    ok("★ 운영 shops/seori 요청 0건 — 검사 브라우저는 shops/seori-test26 만 씀", len(prod_writes) == 0, prod_writes[:4])


def main():
    tmp = TMP
    shutil.rmtree(tmp, ignore_errors=True)
    os.makedirs(tmp)
    prepare(tmp)
    srv = serve(tmp)

    errsA, errsB, prod_writes = [], [], []
    ctxR = None
    try:
        with sync_playwright() as p:
            b = p.chromium.launch(args=["--no-sandbox"])
            ctxR, R = sdk_page(b, PORT)
            READER["page"] = R
            cleanup_test_shop()
            ok("검사 전 shops/seori-test26 비움", sum(len(sdk_list(c)) for c in COLS) == 0)

            # ── 검사 자료: 주소록(스텔라 전화·주소) · ai_send_queue 3건 ──
            now = int(time.time() * 1000)
            st_addr, _ = rest_put("addrdb", addr_doc_id("스텔라"), {
                "id": addr_doc_id("스텔라"), "name": "스텔라", "phone": "010-8821-3390",
                "addr": "인천 연수구 송도과학로 16 12층", "kakao": "", "ts": T + "T09:00:00", "updatedAt": 1})
            ok("검사 자료 — addrdb '스텔라'(전화·주소 · 카톡 빈칸) 씀", st_addr in (200, 201), st_addr)

            pk1, pk2, pk3 = f"{T}|g:e1", f"{T}|g:e2", f"{T}|g:e3"
            st_q = []
            st_q.append(rest_put("ai_send_queue", ai_doc_id(pk1), {
                "key": pk1, "date": T, "name": "스텔라", "tiktok": "스텔라", "kakao": "", "status": "failed",
                "failReason": "동명이인 후보 2개 방(김승희콩타작 스텔라 등)",
                "cand": CAND_STELLA, "requestedAt": now - 600000, "failedAt": now - 590000, "updatedAt": now - 590000})[0])
            st_q.append(rest_put("ai_send_queue", ai_doc_id(pk2), {
                "key": pk2, "date": T, "name": "하늘", "tiktok": "하늘", "kakao": "", "status": "failed",
                "failReason": "동명이인 후보 2개 방(율사랑❤️김하늘, 하늘쌤)",
                "requestedAt": now - 500000, "failedAt": now - 490000, "updatedAt": now - 490000})[0])
            st_q.append(rest_put("ai_send_queue", ai_doc_id(pk3), {
                "key": pk3, "date": T, "name": "마미", "tiktok": "마미", "kakao": "조혜경마미", "status": "sent",
                "requestedAt": now - 900000, "sentAt": now - 800000, "updatedAt": now - 800000})[0])
            ok("검사 자료 — ai_send_queue 3건 (스텔라 cand[] · 하늘 failReason fallback · 마미 sent)",
               all(x in (200, 201) for x in st_q) and len(sdk_list("ai_send_queue")) == 3, st_q)

            # 판매 4건 + 단골 r_stella 를 Firestore 에 미리 씀 (두 폰이 실시간으로 받는다)
            st_e = []
            for eid, no, tk, kk, price, hhmm in [
                    ("e1", 1, "스텔라", "", 13000, "10:01"), ("e2", 2, "하늘", "", 5000, "10:02"),
                    ("e3", 3, "마미", "조혜경마미", 12000, "10:03"), ("e4", 4, "루나", "", 8000, "10:04")]:
                st_e.append(rest_put("entries", eid, {
                    "id": eid, "no": no, "date": T, "tiktok": tk, "kakao": kk, "price": price,
                    "ts": T + "T" + hhmm + ":00", "updatedAt": 1000 + no})[0])
            st_reg, _ = rest_put("regulars", "r_stella", {
                "id": "r_stella", "tiktok": "스텔라", "kakao": "", "ts": T + "T08:00:00", "updatedAt": 1})
            ok("검사 자료 — entries 4건 · regulars r_stella 씀", all(x in (200, 201) for x in st_e) and st_reg in (200, 201),
               (st_e, st_reg))

            ctxA, A = open_phone(b, errsA, prod_writes)
            ctxB, B = open_phone(b, errsB, prod_writes)
            ok("A · B 두 폰 비밀번호 1515 로 열림", unlock(A) and unlock(B))
            A.wait_for_timeout(1200); B.wait_for_timeout(400)
            ok("A · B 클라우드(shops/seori-test26) 연결됨 (#offBar 숨김)", wait_until(lambda: cloud_live(A) and cloud_live(B), 30000))

            ok("Firestore entries 4건 (e1~e4) 준비됨", len(sdk_list("entries")) == 4, [d["id"] for d in sdk_list("entries")])

            tab(A, "statement", 800); tab(B, "statement", 800)
            ok("A · B 2번 탭 카드 4장 (스텔라·하늘·마미·루나)",
               wait_until(lambda: len(state(A)["cards"]) >= 4 and len(state(B)["cards"]) >= 4, 25000),
               (list(state(A)["cards"]), list(state(B)["cards"])))

            # ══════════ 1. 후보 칩 — cand[] · failReason fallback (두 폰) ══════════
            a0, b0 = state(A), state(B)
            ok("★ A 2번 탭 — 스텔라 cand[] 후보 칩 2개 · 하늘 failReason fallback 후보 칩 2개 · 루나 후보 0 · 마미 저장 칩(조혜경마미)",
               [c["text"] for c in a0["cards"]["스텔라"]["cands"]] == CAND_STELLA
               and [c["text"] for c in a0["cards"]["하늘"]["cands"]] == FALLBACK_HANEUL
               and len(a0["cards"]["루나"]["cands"]) == 0
               and "kk26-saved" in a0["cards"]["마미"]["fieldCls"] and "조혜경마미" in a0["cards"]["마미"]["fieldText"],
               (a0["cards"]["스텔라"]["cands"], a0["cards"]["하늘"]["cands"], a0["cards"]["마미"]["fieldText"]))
            ok("★ B 2번 탭 — 같은 후보 칩 2개 · 2개 · 마미 저장 칩 (실시간 ai_send_queue 그대로)",
               [c["text"] for c in b0["cards"]["스텔라"]["cands"]] == CAND_STELLA
               and [c["text"] for c in b0["cards"]["하늘"]["cands"]] == FALLBACK_HANEUL
               and "kk26-saved" in b0["cards"]["마미"]["fieldCls"],
               (b0["cards"]["스텔라"]["cands"], b0["cards"]["하늘"]["cands"]))
            A.screenshot(path=os.path.join(PREVIEW, "cloud_390_A_initial.png"))
            B.screenshot(path=os.path.join(PREVIEW, "cloud_390_B_initial.png"))

            # ══════════ 2. A 스텔라 후보 탭 → Firestore · B 실시간 ══════════
            A.click("#stmtList .stmt[data-key='e1'] .kk26-cand[data-cand='김승희콩타작 스텔라']")
            A.wait_for_timeout(500)
            a1 = state(A)
            ok("★ A 스텔라 후보 탭 → 저장 칩 · 후보 ✓ · 🔄 AI 재발송 kk26-ready · 상태줄 저장됨",
               "kk26-saved" in a1["cards"]["스텔라"]["fieldCls"] and "김승희콩타작 스텔라" in a1["cards"]["스텔라"]["fieldText"]
               and sum(1 for c in a1["cards"]["스텔라"]["cands"] if c["on"]) == 1 and a1["cards"]["스텔라"]["ready"]
               and "저장됨" in a1["cards"]["스텔라"]["l2"], a1["cards"]["스텔라"])
            e1 = wait_until(lambda: (lambda d: d if d and d["f"].get("kakao") == "김승희콩타작 스텔라" else None)(sdk_get("entries", "e1")), 25000, 500)
            ok("★ Firestore — entries/e1 kakao='김승희콩타작 스텔라'", bool(e1), lambda: sdk_get("entries", "e1"))
            ad1 = wait_until(lambda: (lambda d: d if d and d["f"].get("kakao") == "김승희콩타작 스텔라" else None)(sdk_get("addrdb", addr_doc_id("스텔라"))), 25000, 500)
            ok("★ Firestore — addrdb '스텔라' kakao 교체 · 전화·주소 그대로",
               bool(ad1) and ad1["f"].get("phone") == "010-8821-3390" and "송도" in ad1["f"].get("addr", ""),
               ad1 and {k: ad1["f"].get(k) for k in ("name", "phone", "addr", "kakao")})
            r1 = wait_until(lambda: (lambda d: d if d and d["f"].get("kakao") == "김승희콩타작 스텔라" else None)(sdk_get("regulars", "r_stella")), 25000, 500)
            ok("★ Firestore — regulars/r_stella kakao='김승희콩타작 스텔라'", bool(r1), r1 and r1["f"])
            ok("★ B 실시간 — 스텔라 카드 저장 칩(김승희콩타작 스텔라) · 후보 ✓ · 🔄 AI 재발송 강조",
               wait_until(lambda: (lambda c: "kk26-saved" in c["fieldCls"] and "김승희콩타작 스텔라" in c["fieldText"]
                                   and sum(1 for x in c["cands"] if x["on"]) == 1 and c["ready"])(state(B)["cards"]["스텔라"]), 30000),
               state(B)["cards"]["스텔라"])
            tab(B, "customers", 700)
            B.click("#btnFoldAll"); B.wait_for_timeout(400)
            b3 = B.evaluate("() => { const c = document.querySelector('#custAllList .card[data-key=\"e1\"]'); return c ? c.textContent.replace(/\\s+/g,' ').trim() : ''; }")
            ok("★ B 3번 탭 고객분류표 — 스텔라 카드 '카톡 김승희콩타작 스텔라' 실시간 반영", "카톡 김승희콩타작 스텔라" in b3, b3[:160])
            tab(B, "statement", 600)

            # ══════════ 3. B 하늘 fallback 후보 탭 → Firestore · A 실시간 ══════════
            B.click("#stmtList .stmt[data-key='e2'] .kk26-cand[data-cand='율사랑❤️김하늘']")
            B.wait_for_timeout(500)
            e2 = wait_until(lambda: (lambda d: d if d and d["f"].get("kakao") == "율사랑❤️김하늘" else None)(sdk_get("entries", "e2")), 25000, 500)
            ok("★ Firestore — B 후보 탭 → entries/e2 kakao='율사랑❤️김하늘'", bool(e2), lambda: sdk_get("entries", "e2"))
            adh = wait_until(lambda: (lambda d: d if d and d["f"].get("kakao") == "율사랑❤️김하늘" else None)(sdk_get("addrdb", addr_doc_id("하늘"))), 25000, 500)
            ok("Firestore — addrdb 새 줄 '하늘' 생성 · kakao='율사랑❤️김하늘'", bool(adh) and adh["f"].get("name") == "하늘", adh and adh["f"])
            ok("★ A 실시간 — 하늘 카드 저장 칩 '율사랑❤️김하늘' · 🔄 AI 재발송 강조",
               wait_until(lambda: (lambda c: "kk26-saved" in c["fieldCls"] and "율사랑❤️김하늘" in c["fieldText"] and c["ready"])(state(A)["cards"]["하늘"]), 30000),
               state(A)["cards"]["하늘"])

            # ══════════ 4. B 루나 직접 입력 + Enter → Firestore · A 실시간 ══════════
            B.click("#stmtList .stmt[data-key='e4'] .kk26-in")
            B.fill("#stmtList .stmt[data-key='e4'] .kk26-in", "루나공방")
            B.keyboard.press("Enter")
            B.wait_for_timeout(500)
            e4 = wait_until(lambda: (lambda d: d if d and d["f"].get("kakao") == "루나공방" else None)(sdk_get("entries", "e4")), 25000, 500)
            ok("★ Firestore — B 직접 입력 '루나공방' + Enter → entries/e4 kakao='루나공방'", bool(e4), lambda: sdk_get("entries", "e4"))
            adl = wait_until(lambda: (lambda d: d if d and d["f"].get("kakao") == "루나공방" else None)(sdk_get("addrdb", addr_doc_id("루나"))), 25000, 500)
            ok("Firestore — addrdb 새 줄 '루나' 생성 · kakao='루나공방'", bool(adl) and adl["f"].get("name") == "루나", adl and adl["f"])
            ok("★ A 실시간 — 루나 카드 저장 칩 '루나공방'",
               wait_until(lambda: (lambda c: "kk26-saved" in c["fieldCls"] and "루나공방" in c["fieldText"])(state(A)["cards"]["루나"]), 30000),
               state(A)["cards"]["루나"])

            # ══════════ 5. A 마미 저장 칩 탭 → 수정 저장 → Firestore · B 실시간 ══════════
            A.click("#stmtList .stmt[data-key='e3'] .kk26-saved b")
            A.wait_for_timeout(400)
            ain = A.evaluate("() => { const i = document.querySelector('#stmtList .stmt[data-key=\"e3\"] .kk26-in'); return i ? {v: i.value, f: document.activeElement === i} : null; }")
            ok("A 마미 저장 칩 탭 → 그 자리 입력칸(조혜경마미 미리 채움 · 포커스)", bool(ain) and ain["v"] == "조혜경마미" and ain["f"], ain)
            A.fill("#stmtList .stmt[data-key='e3'] .kk26-in", "조혜경마미2")
            A.keyboard.press("Enter")
            A.wait_for_timeout(500)
            e3 = wait_until(lambda: (lambda d: d if d and d["f"].get("kakao") == "조혜경마미2" else None)(sdk_get("entries", "e3")), 25000, 500)
            ok("★ Firestore — A 마미 수정 → entries/e3 kakao='조혜경마미2'", bool(e3), lambda: sdk_get("entries", "e3"))
            ok("★ B 실시간 — 마미 카드 저장 칩 '조혜경마미2'",
               wait_until(lambda: (lambda c: "kk26-saved" in c["fieldCls"] and "조혜경마미2" in c["fieldText"])(state(B)["cards"]["마미"]), 30000),
               state(B)["cards"]["마미"])

            # ══════════ 6. A 스텔라 🔄 AI 재발송 → Firestore 요청됨 · B 실시간 ══════════
            A.click("#stmtList .stmt[data-key='e1'] .sendrow .btn.ai-send.retry")
            A.wait_for_timeout(600)
            q1 = wait_until(lambda: (lambda d: d if d and d["f"].get("status") == "requested" and d["f"].get("kakao") == "김승희콩타작 스텔라" and d["f"].get("requestedAt", 0) >= now else None)(sdk_get("ai_send_queue", ai_doc_id(pk1))), 25000, 500)
            ok("★ Firestore — ai_send_queue 스텔라 status='requested' · kakao=김승희콩타작 스텔라 · requestedAt 갱신 · failReason 삭제",
               bool(q1) and ("failReason" not in q1["f"] or not q1["f"].get("failReason")),
               q1 and {k: q1["f"].get(k) for k in ("status", "kakao", "requestedAt", "failReason")})
            ok("★ B 실시간 — 스텔라 카드 배지 ⏳ 요청됨",
               wait_until(lambda: "요청됨" in state(B)["cards"]["스텔라"]["badge"], 30000), state(B)["cards"]["스텔라"]["badge"])
            B.screenshot(path=os.path.join(PREVIEW, "cloud_390_B_after_A.png"))
            A.screenshot(path=os.path.join(PREVIEW, "cloud_390_A_after.png"))
            ok("A · B 콘솔/페이지 오류 0건 (네트워크 일시 오류 제외)",
               not [e for e in errsA if clean_err(e)] and not [e for e in errsB if clean_err(e)],
               ([e for e in errsA if clean_err(e)][:3], [e for e in errsB if clean_err(e)][:3]))
            ctxA.close(); ctxB.close()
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
                ok("검사 뒤 shops/seori-test26 비움 (모든 컬렉션 0건)", left == 0, left)
            except Exception as e:  # noqa: BLE001
                ok("검사 구역 정리", False, str(e))
            ok("★ 운영 shops/seori 요청 0건 — 검사 브라우저는 shops/seori-test26 만 씀", len(prod_writes) == 0, prod_writes[:4])
        srv.shutdown()
        shutil.rmtree(tmp, ignore_errors=True)

    json.dump({"results": results}, open(os.path.join(LOGS, "test_v26_cloud_result.json"), "w", encoding="utf-8"),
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
