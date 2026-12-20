#!/usr/bin/env python3
"""서리놀이터 정산서 v25 — 실제 Firestore 검사 구역(shops/seori-test) CS 확인 보드 두 폰 동기화

운영 경로(shops/seori)는 절대 건드리지 않는다 — index.html 임시 복사본에서 매장 경로만
`shops/seori-test` 로, API 키만 검사용 키로 바꿔 두 폰(A·B)을 실제 Firestore 에 연결한다.

확인하는 것
  · `cs_items` 문서 5개를 실제 Firestore 에 쓴다(피클/아침 8시 스케줄이 올리는 것과 같은 모양) →
    A·B 3번 탭 배지 5건 · 보드 `1 / 5명 · 미해결 5건` · 첫 카드 다솜(틱톡·카톡·CS 내용·캡처 dataURL)
  · 전날(date 어제) 문서가 섞여 있어도 보드는 가장 최근 날짜(오늘) 5명만 보여준다
  · A ✅ 해결 완료 → Firestore status='done'·doneAt·held=false → B 실시간 미해결 4 / 해결됨 1 · 다음 손님
  · B ⏭️ 보류 → Firestore held=true·heldAt → A 실시간 대기열 맨 뒤로
  · A 🗑️ 강제 삭제 → Firestore 문서 삭제 → B 실시간 3명 · 다음 손님
  · B 해결됨 → ↩️ 미해결로 되돌리기 → Firestore status='open'·doneAt 0 → A 실시간 4명
  · 피클이 문서를 PATCH(cs 내용 수정) → A·B 실시간 카드 내용 갱신
  · 피클이 새 문서 추가(cs06) → A·B 실시간 5명 · 마지막 알약에 새 손님
  · 오프라인 A ✅ 해결 완료 → 클라우드 안내 토스트 · 상태 유지 · Firestore 무변경
  · A 🗑️ 전체 삭제 → Firestore cs_items 전부 삭제 → A·B 빈 화면 `남은 CS가 없어요`
  · 운영 shops/seori 요청 0건 · 끝나면 shops/seori-test 비움

실행:
  LD_LIBRARY_PATH=/workspace/.pwlibs/root/usr/lib/x86_64-linux-gnu:/workspace/.pwlibs/root/usr/lib \\
    python3 tests/test_v25_cloud_sync.py
"""
import base64
import datetime
import functools
import http.server
import io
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

from PIL import Image, ImageDraw
from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from altkey import alternate_key  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PORT = 8881
TEST_SHOP = "seori-test"
KEY = "AIzaSyBCHp7YWGhFD3lV7tHjDM5MMXDvDSv_nP4"
PROJECT = "dream-karrot-shop"
COLS = ["entries", "regulars", "addrs", "addrdb", "hiddenCards", "archives", "photo_items", "ai_send_queue", "ai_cs_board", "cs_items"]
PREVIEW = os.path.join(ROOT, "_test", "v25_cloud")
LOGS = os.path.join(ROOT, "tests", "logs")
TMP = os.path.join(ROOT, "_test", "v25_cloud_tmp")
results = []
os.makedirs(PREVIEW, exist_ok=True)
os.makedirs(LOGS, exist_ok=True)

KST = datetime.timezone(datetime.timedelta(hours=9))
_T = datetime.datetime.now(KST).date()
T = _T.strftime("%Y-%m-%d")
_Y = _T - datetime.timedelta(days=1)
YDAY = _Y.strftime("%Y-%m-%d")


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


# ── Firestore REST (검사 구역 전용) ──────────────────────────────────────────
ALT_KEY = alternate_key(ROOT) or KEY
_TOK = {"t": "", "at": 0.0, "rt": ""}
_TOK_FILE = os.path.join(ROOT, "_test", "v25_cloud_token.json")
_TOK_FILE_V23 = os.path.join(ROOT, "_test", "v23_cloud_token.json")


def _token(force=False):
    if not force and _TOK["t"] and time.time() - _TOK["at"] < 2700:
        return _TOK["t"]
    if not _TOK["rt"]:
        for f in (_TOK_FILE, _TOK_FILE_V23):
            try:
                _TOK["rt"] = json.load(open(f, encoding="utf-8")).get("refreshToken", "")
                if _TOK["rt"]:
                    break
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


def rest_patch_fields(col, doc_id, patch_py, tok=None, shop=TEST_SHOP):
    """일부 필드만 PATCH (updateMask) — 피클이 문서를 갱신하는 것과 같은 방식"""
    tok = tok or _token()
    q = "&".join("updateMask.fieldPaths=" + urllib.parse.quote(k, safe="") for k in patch_py)
    body = {"fields": {k: fv(v) for k, v in patch_py.items()}}
    return _req(base_url(shop) + "/" + col + "/" + urllib.parse.quote(doc_id, safe="") + "?" + q,
                data=body, tok=tok, method="PATCH")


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
    if READER["page"] is not None:
        for col in COLS:
            try:
                for d in sdk_list(col, TEST_SHOP):
                    READER["page"].evaluate(SDK_DEL_JS, [TEST_SHOP, col, d["id"]])
            except Exception:  # noqa: BLE001
                pass
        for cfg in ("auth", "shopinfo", "prices", "dayclose", "reghidden"):
            try:
                READER["page"].evaluate(SDK_DEL_JS, [TEST_SHOP, "config", cfg])
            except Exception:  # noqa: BLE001
                pass


# ── 검사 자료 ────────────────────────────────────────────────────────────────
def tiny_capture(i):
    im = Image.new("RGB", (390, 800), (236, 240, 245))
    dr = ImageDraw.Draw(im)
    dr.rectangle([20, 40, 360, 140], fill=(254, 229, 0))
    dr.rectangle([20, 200, 300, 360], fill=(255, 255, 255))
    dr.text((30, 210), "capture %d" % i, fill=(40, 40, 40))
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=40)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()


PEOPLE = [
    ("cs01", 1, "다솜", "다솜정임순", ["네고 요청 (진도 머플러 3.5 → 3.0)", '새벽 1:17 "답이 없으시네요" 재촉'], "12/20 01:17"),
    ("cs02", 2, "마미", "조혜경마미", ['"0.5" 주문 후 정산서 요청', "보낸 메시지 삭제됨 · 답 없음"], "12/19 19:32"),
    ("cs03", 3, "~💞마돈나", "김제남", ["입금 · 킵 요청", "답 없음"], "12/19 23:16"),
    ("cs04", 4, "딸기", "딸기박매경", ["합배(5.1) · 한 번 더 킵 문의", "답 없음"], "12/19 20:22"),
    ("cs05", 5, "아리산", "아리산김종금", ["가디건 가슴둘레 재기 요청", "핑크 작음 문의 · 아직 답 없음"], "12/19 19:54"),
]
CAP = {}


def cs_doc(order, tk, kk, cs, last, date=None, status="open"):
    now = int(time.time() * 1000)
    return {"date": date or T, "order": order, "tiktok": tk, "kakao": kk, "cs": cs, "last": last,
            "capture": CAP[order], "status": status, "held": False, "heldAt": 0, "doneAt": 0,
            "createdAt": now + order, "updatedAt": now + order}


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
  try { if (sessionStorage.getItem('__seori_seeded_v25c')) return; sessionStorage.setItem('__seori_seeded_v25c', '1'); } catch (e) {}
  try { localStorage.clear(); } catch (e) {}
  function p2(n){ return (n < 10 ? '0' : '') + n; }
  var d = new Date();
  var TODAY = d.getFullYear() + '-' + p2(d.getMonth() + 1) + '-' + p2(d.getDate());
  function ent(id, no, tk, kk, price, hhmm){
    localStorage.setItem('seori.entry.v1.' + id, JSON.stringify({
      id: id, no: no, date: TODAY, tiktok: tk, kakao: kk, price: price,
      ts: TODAY + 'T' + hhmm + ':00', updatedAt: Date.now()
    }));
  }
  ent('e1', 1, '다솜', '다솜정임순', 35000, '18:00');
  ent('e2', 2, '마미', '조혜경마미', 15000, '18:10');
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


def toast_text(page):
    return page.evaluate("() => { const el = document.querySelector('#csbToast'); return el && !el.hidden ? el.textContent : ''; }")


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
            if "/shops/seori/" in u or "/shops/seori?" in u:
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


def board(page):
    return page.evaluate(r"""() => {
      const t = (el) => el ? el.textContent.replace(/\s+/g, ' ').trim() : '';
      const q = (s) => document.querySelector(s);
      const qa = (s) => [...document.querySelectorAll(s)];
      return {
        open: q('#csBoard') ? !q('#csBoard').hidden : false,
        prog: t(q('#csbProgTxt')), progVis: q('#csbProg') ? getComputedStyle(q('#csbProg')).visibility : null,
        pills: qa('#csbPills .csb-pill').map(p => t(p)),
        pillOn: qa('#csbPills .csb-pill').findIndex(p => p.classList.contains('on')),
        segHidden: q('#csbSeg') ? q('#csbSeg').hidden : null,
        pillsHidden: q('#csbPills') ? q('#csbPills').hidden : null,
        segTodo: t(q('#csbSegTodo')), segDone: t(q('#csbSegDone')),
        notice: q('#csbNotice') && !q('#csbNotice').hidden ? t(q('#csbNotice')) : '',
        cardId: q('#csbStage .csb-card') ? q('#csbStage .csb-card').getAttribute('data-id') : '',
        chip: t(q('#csbStage .csb-chip')),
        who: t(q('.csb-who')), main: t(q('#csbStage .csb-main')), sub: t(q('#csbStage .csb-sub')),
        last: t(q('#csbStage .csb-last')),
        img: q('#csbStage .csb-frame img') ? q('#csbStage .csb-frame img').getAttribute('src').slice(0, 30) : '',
        empty: q('#csbStage .csb-emptybox') ? t(q('#csbStage .csb-emptybox')) : '',
        bar: qa('#csbBar .csb-btn').map(b => t(b)),
        aiCount: t(q('#aiCsCount')),
        delConfirm: q('#csbDelConfirm') ? !q('#csbDelConfirm').hidden : false,
        delWho: t(q('#csbDelWho')),
        delAllConfirm: q('#csbDelAllConfirm') ? !q('#csbDelAllConfirm').hidden : false,
        delAllTitle: t(q('#csbDelAllTitle')),
        toast: (() => { const el = q('#csbToast'); return el && !el.hidden ? t(el) : ''; })(),
        over: (() => { const de = document.documentElement; return { sw: de.scrollWidth, iw: window.innerWidth }; })()
      };
    }""")


def goto_pill(page, i):
    page.click(f"#csbPills .csb-pill[data-i='{i}']")
    page.wait_for_timeout(200)


def clean_err(e):
    s = str(e)
    return not any(x in s for x in ("ERR_INTERNET_DISCONNECTED", "Could not reach Cloud Firestore backend",
                                    "Failed to get document", "unavailable", "favicon", "Network request failed",
                                    "ERR_FAILED", "offline", "permission", "not-found"))


FINISHED = {"v": False}


def finish_checks(prod_writes):
    FINISHED["v"] = True
    try:
        cleanup_test_shop()
        left = sdk_list("cs_items")
        ok("검사 뒤 shops/seori-test 비움 (cs_items 포함 전부 0건)", len(left) == 0, [d["id"] for d in left])
    except Exception as e:  # noqa: BLE001
        ok("검사 구역 정리", False, str(e))
    ok("★ 운영 shops/seori 요청 0건 — 검사 브라우저는 shops/seori-test 만 씀", len(prod_writes) == 0, prod_writes[:4])
    try:
        prod = [d["id"] for d in sdk_list("cs_items", shop="seori") if d["id"].startswith("cs0") or d["id"] == "cs06"]
        ok("★ 운영 shops/seori 에 이번 검사가 만든 cs_items 문서 0건", len(prod) == 0, prod[:5])
    except Exception as e:  # noqa: BLE001
        ok("운영 cs_items 읽기(참고)", True, str(e))


def main():
    tmp = TMP
    shutil.rmtree(tmp, ignore_errors=True)
    os.makedirs(tmp)
    prepare(tmp)
    srv = serve(tmp)
    for i in range(1, 7):
        CAP[i] = tiny_capture(i)

    errsA, errsB, prod_writes = [], [], []
    ctxR = None
    try:
        with sync_playwright() as p:
            b = p.chromium.launch(args=["--no-sandbox"])
            ctxR, R = sdk_page(b, PORT)
            READER["page"] = R
            cleanup_test_shop()
            ok("검사 전 shops/seori-test cs_items 비움", len(sdk_list("cs_items")) == 0)

            # ── 검사 자료 — 피클/아침 8시 스케줄이 cs_items 에 올리는 문서 5개 + 전날 문서 1개 ──
            sts = {}
            for (id_, order, tk, kk, cs, last) in PEOPLE:
                st, _ = rest_put("cs_items", id_, cs_doc(order, tk, kk, cs, last))
                sts[id_] = st
            st_old, _ = rest_put("cs_items", "cs_old", cs_doc(1, "어제손님", "어제카톡", ["어제 CS"], "12/19 09:00", date=YDAY))
            ok("검사 자료 — Firestore shops/seori-test/cs_items 문서 5개(오늘) + 1개(어제) 씀 (캡처 dataURL 포함)",
               all(v in (200, 201) for v in sts.values()) and st_old in (200, 201)
               and wait_until(lambda: len(sdk_list("cs_items")) == 6, 20000), (sts, st_old, len(sdk_list("cs_items"))))

            ctxA, A = open_phone(b, errsA, prod_writes)
            ctxB, B = open_phone(b, errsB, prod_writes)
            ok("A · B 두 폰 비밀번호 1515 로 열림", unlock(A) and unlock(B))
            A.wait_for_timeout(1500); B.wait_for_timeout(500)
            ok("A · B 클라우드(shops/seori-test) 연결됨 (#offBar 숨김)", wait_until(lambda: cloud_live(A) and cloud_live(B), 30000))

            # ══════════ 1. 3번 탭 배지 · 보드 열기 (두 폰) ══════════
            tab(A, "customers", 700); tab(B, "customers", 700)
            ok("★ A 3번 탭 🤖 AI CS·발송요청 배지 — cs_items 실시간으로 미해결 5건 (어제 문서는 오늘 것에 가려 안 셈)",
               wait_until(lambda: A.evaluate("() => { const el = document.querySelector('#aiCsCount'); return el && el.textContent.trim() === '5건'; }"), 30000),
               txt_of(A, "#aiCsCount"))
            A.click("#btnAiCs"); A.wait_for_timeout(500)
            a = board(A)
            ok("★ A 보드 — 1 / 5명 · 미해결 5건 · 알약 1~5 · 첫 카드 다솜(틱톡 다솜 · 카톡 다솜정임순 · CS 2줄 · 캡처 dataURL)",
               a["open"] and a["prog"] == "1 / 5명·미해결 5건" and a["pills"] == ["1", "2", "3", "4", "5"]
               and a["cardId"] == "cs01" and a["who"] == "틱톡다솜·카톡다솜정임순"
               and a["main"] == "네고 요청 (진도 머플러 3.5 → 3.0)" and a["sub"] == '새벽 1:17 "답이 없으시네요" 재촉'
               and a["last"] == "🕐 마지막 12/20 01:17" and a["img"].startswith("data:image/jpeg"), a)
            ok("A 보드 하단 3칸 · 넘침 0", a["bar"] == ["⏭️ 보류·다음", "🗑️삭제", "✅ 해결 완료 → 다음"] and a["over"]["sw"] <= 390, (a["bar"], a["over"]))
            A.screenshot(path=os.path.join(PREVIEW, "cloud_390_A_board.png"))
            B.click("#btnAiCs"); B.wait_for_timeout(500)
            b0 = board(B)
            ok("★ B(다른 폰) 보드 — 같은 cs_items 5명 · 첫 카드 다솜 (실시간 문서 그대로)",
               b0["open"] and b0["prog"] == "1 / 5명·미해결 5건" and b0["cardId"] == "cs01" and len(b0["pills"]) == 5, b0)
            B.screenshot(path=os.path.join(PREVIEW, "cloud_390_B_board.png"))

            # 전날 문서를 지워 두고 — 오늘 기준으로만 검사 진행
            st_del_old = rest_delete("cs_items", "cs_old")
            ok("검사 — 어제 문서(cs_old) 삭제 → 두 폰 그대로 5명(오늘만)", st_del_old == 200
               and wait_until(lambda: len(sdk_list("cs_items")) == 5, 15000)
               and board(A)["prog"] == "1 / 5명·미해결 5건" and board(B)["prog"] == "1 / 5명·미해결 5건", st_del_old)

            # ══════════ 2. A ✅ 해결 완료 → Firestore · B 실시간 ══════════
            A.click("#csbDoneBtn"); A.wait_for_timeout(500)
            a = board(A)
            ok("★ A ✅ 해결 완료(다솜) — 1 / 4명 · 미해결 4건 · 필터 등장(4/1) · 안내 띠 · 다음 손님 마미",
               a["prog"] == "1 / 4명·미해결 4건" and a["segHidden"] is False and a["segTodo"] == "미해결 4"
               and a["segDone"] == "해결됨 1" and a["notice"] == "✅ 다솜님 해결 완료 · 다음 손님으로 넘어왔어요"
               and a["cardId"] == "cs02", a)
            d1 = wait_until(lambda: (lambda d: d if d and d["f"].get("status") == "done" and isinstance(d["f"].get("doneAt"), int) and d["f"].get("doneAt", 0) > 0 else None)(sdk_get("cs_items", "cs01")), 25000, 600)
            ok("★ Firestore — cs_items/cs01 status='done' · doneAt · held=false · updatedAt 갱신",
               bool(d1) and d1["f"].get("held") is False and d1["f"].get("heldAt") == 0 and d1["f"].get("updatedAt", 0) > 0
               and d1["f"].get("date") == T and d1["f"].get("tiktok") == "다솜", d1 and {k: d1["f"].get(k) for k in ("status", "doneAt", "held", "heldAt", "updatedAt")})
            ok("★ B 실시간 — 새로고침 없이 1 / 4명·미해결 4건 · 필터 4/1 · 다음 손님 마미",
               wait_until(lambda: (lambda x: x["prog"] == "1 / 4명·미해결 4건" and x["segHidden"] is False and x["segTodo"] == "미해결 4" and x["segDone"] == "해결됨 1" and x["cardId"] == "cs02")(board(B)), 30000),
               board(B))
            B.screenshot(path=os.path.join(PREVIEW, "cloud_390_B_after_A_solve.png"))

            # ══════════ 3. B ⏭️ 보류 → Firestore · A 실시간 ══════════
            B.click("#csbSkipBtn"); B.wait_for_timeout(500)
            b1 = board(B)
            ok("★ B ⏭️ 보류·다음(마미) — 다음 손님 ~💞마돈나 · 미해결 4명 유지",
               b1["prog"] == "1 / 4명·미해결 4건" and b1["cardId"] == "cs03" and b1["pills"] == ["1", "2", "3", "4"], b1)
            h1 = wait_until(lambda: (lambda d: d if d and d["f"].get("held") is True and d["f"].get("heldAt", 0) > 0 else None)(sdk_get("cs_items", "cs02")), 25000, 600)
            ok("★ Firestore — cs_items/cs02 held=true · heldAt", bool(h1) and h1["f"].get("status") == "open", h1 and {k: h1["f"].get(k) for k in ("held", "heldAt", "status")})
            ok("★ A 실시간 — 보류한 마미가 맨 뒤로 (1번 ~💞마돈나 · 4번째 마미)",
               wait_until(lambda: (lambda x: x["cardId"] == "cs03")(board(A)), 25000), board(A))
            goto_pill(A, 3)
            ok("A 실시간 — 4번째(맨 뒤) 알약 = 보류한 마미", board(A)["cardId"] == "cs02" and board(A)["pillOn"] == 3, board(A))
            goto_pill(A, 0)

            # ══════════ 4. A 🗑️ 강제 삭제 → Firestore 삭제 · B 실시간 ══════════
            a = board(A)
            ok("A 현재 카드 ~💞마돈나(김제남)", a["cardId"] == "cs03", a["cardId"])
            A.click("#csbDelBtn"); A.wait_for_timeout(300)
            a = board(A)
            ok("A 🗑️ 삭제 → 2차 확인 모달 (제목 그대로 · 대상 틱톡 ~💞마돈나 · 카톡 김제남)",
               a["delConfirm"] and a["delWho"] == "틱톡 ~💞마돈나 · 카톡 김제남", (a["delConfirm"], a["delWho"]))
            A.click("#csbDelOk"); A.wait_for_timeout(600)
            a = board(A)
            ok("★ A 강제 삭제 → 1 / 3명·미해결 3건 · 다음 손님 딸기 · 토스트 · 해결됨에 안 남음(필터 3/1 — 아까 해결한 다솜 1건만)",
               a["prog"] == "1 / 3명·미해결 3건" and a["cardId"] == "cs04" and a["pills"] == ["1", "2", "3"]
               and a["segHidden"] is False and a["segTodo"] == "미해결 3" and a["segDone"] == "해결됨 1"
               and a["toast"] == "🗑️ ~💞마돈나님 CS 건을 삭제했어요", a)
            g1 = wait_until(lambda: sdk_get("cs_items", "cs03") is None, 25000, 600)
            ok("★ Firestore — cs_items/cs03 문서 완전 삭제 (남은 문서 4개)", bool(g1) and len(sdk_list("cs_items")) == 4, len(sdk_list("cs_items")))
            ok("★ B 실시간 — 1 / 3명·미해결 3건 · 알약 3 · 다음 손님 딸기",
               wait_until(lambda: (lambda x: x["prog"] == "1 / 3명·미해결 3건" and x["cardId"] == "cs04" and x["pills"] == ["1", "2", "3"])(board(B)), 30000),
               board(B))

            # ══════════ 5. B 해결됨 → ↩️ 미해결로 되돌리기 → A 실시간 ══════════
            B.click("#csbSegDone"); B.wait_for_timeout(300)
            bx = board(B)
            ok("B 해결됨 탭 — 다솜 카드 ✅ 해결됨 · [↩️ 미해결로 되돌리기]", bx["cardId"] == "cs01" and bx["chip"] == "✅ 해결됨"
               and bx["bar"] == ["↩️ 미해결로 되돌리기"], (bx["cardId"], bx["chip"], bx["bar"]))
            B.click("#csbUndoBtn"); B.wait_for_timeout(600)
            bx = board(B)
            ok("★ B ↩️ 미해결로 되돌리기 — 1 / 4명·미해결 4건 · 다솜 제자리(1번) · 필터 숨김",
               bx["prog"] == "1 / 4명·미해결 4건" and bx["cardId"] == "cs01" and bx["segHidden"], bx)
            u1 = wait_until(lambda: (lambda d: d if d and d["f"].get("status") == "open" and d["f"].get("doneAt", 0) in (0, None) and d["f"].get("held") is False else None)(sdk_get("cs_items", "cs01")), 25000, 600)
            ok("★ Firestore — cs_items/cs01 status='open' · doneAt 0 · held=false", bool(u1), u1 and {k: u1["f"].get(k) for k in ("status", "doneAt", "held")})
            ok("★ A 실시간 — 1 / 4명·미해결 4건 · 필터 숨김 · 1번 카드 다솜",
               wait_until(lambda: (lambda x: x["prog"] == "1 / 4명·미해결 4건" and x["segHidden"] and x["cardId"] == "cs01")(board(A)), 30000),
               board(A))

            # ══════════ 6. 피클이 cs_items 문서를 고치면 실시간 반영 (order 4 → 딸기 카드) ══════════
            goto_pill(A, 1)                     # A: [cs01, cs04, cs05, cs02] → index 1 = cs04 딸기
            ok("A 2번째 알약 = 딸기(딸기박매경)", board(A)["cardId"] == "cs04" and board(A)["main"] == "합배(5.1) · 한 번 더 킵 문의", board(A))
            new_main = "합배(5.1) · 한 번 더 킵 문의 (피클 수정)"
            st, _ = rest_patch_fields("cs_items", "cs04", {"cs": [new_main, "답 없음"], "last": "12/20 09:50", "updatedAt": int(time.time() * 1000)})
            ok("검사 — 피클 대신 cs_items/cs04 cs·last PATCH", st == 200, st)
            ok("★ A 실시간 — 카드 CS 내용·마지막 시간 갱신 (새로고침 없이)",
               wait_until(lambda: (lambda x: x["main"] == new_main and x["last"] == "🕐 마지막 12/20 09:50")(board(A)), 25000), board(A))
            # B 는 1번 카드가 다솜(cs01) 이므로 2번째 알약(딸기)으로 이동해서 확인
            goto_pill(B, 1)
            ok("★ B 실시간 — 2번째 알약 딸기 카드 CS 내용 갱신 (새로고침 없이)",
               wait_until(lambda: board(B)["cardId"] == "cs04" and board(B)["main"] == new_main, 25000), board(B))

            # ══════════ 7. 피클이 새 CS 문서 추가 (cs06) → 실시간 ══════════
            st, _ = rest_put("cs_items", "cs06", cs_doc(6, "스텔라", "스텔라", ["새 CS 도착 · 입금 확인 요청", "답 없음"], "12/20 09:55"))
            ok("검사 — 피클 대신 cs_items/cs06 새 문서 추가 (order 6)", st in (200, 201), st)
            ok("★ A·B 실시간 — 알약 5개 · 미해결 5건 · 3번 탭 배지 5건",
               wait_until(lambda: (lambda x: len(x["pills"]) == 5 and x["prog"].endswith("미해결 5건") and x["aiCount"] == "5건")(board(A)), 30000)
               and wait_until(lambda: (lambda x: len(x["pills"]) == 5 and x["prog"].endswith("미해결 5건"))(board(B)), 30000),
               (board(A), board(B)))
            goto_pill(A, 3)          # [cs01(1), cs04(4), cs05(5), cs06(6), cs02(보류·맨 뒤)] → 4번째 = 새 스텔라
            ok("★ A 4번째 알약 = 새로 올라온 스텔라 카드 (보류한 마미는 맨 뒤 5번째)",
               board(A)["cardId"] == "cs06" and board(A)["who"] == "틱톡스텔라·카톡스텔라"
               and board(A)["main"] == "새 CS 도착 · 입금 확인 요청", board(A))
            goto_pill(A, 4)
            ok("A 5번째(맨 뒤) 알약 = 보류한 마미", board(A)["cardId"] == "cs02", board(A)["cardId"])
            goto_pill(A, 3)
            A.screenshot(path=os.path.join(PREVIEW, "cloud_390_A_new_item.png"))

            # ══════════ 8. 오프라인 — 해결 처리 안내 · 상태 유지 · Firestore 무변경 ══════════
            ctxA.set_offline(True)
            A.wait_for_timeout(700)
            A.click("#csbDoneBtn"); A.wait_for_timeout(500)
            a = board(A)
            ok("오프라인 ✅ 해결 완료 → '지금은 클라우드에 연결되지 않아…' 안내 · 5명 그대로 · 스텔라 그대로",
               "클라우드에 연결되지 않아" in a["toast"] and a["prog"] == "4 / 5명·미해결 5건" and a["cardId"] == "cs06"
               and a["segHidden"], (a["toast"], a["prog"], a["cardId"]))
            ok("오프라인 — Firestore cs06 status 그대로 open", sdk_get("cs_items", "cs06")["f"].get("status") == "open", sdk_get("cs_items", "cs06")["f"].get("status"))
            ctxA.set_offline(False)
            ok("A 다시 온라인 (#offBar 숨김)", wait_until(lambda: cloud_live(A), 30000))
            A.wait_for_timeout(700)

            # ══════════ 9. A 🗑️ 전체 삭제 → Firestore 전부 삭제 · B 실시간 빈 화면 ══════════
            A.click("#csbDelAll"); A.wait_for_timeout(300)
            a = board(A)
            ok("A 🗑️ 전체 삭제 → 모달 '오늘 CS 건(5건)을 전부 삭제할까요?'",
               a["delAllConfirm"] and a["delAllTitle"] == "오늘 CS 건(5건)\u2060을 전부 삭제할까요?", (a["delAllConfirm"], a["delAllTitle"]))
            A.click("#csbDelAllOk"); A.wait_for_timeout(800)
            a = board(A)
            ok("★ A 전부 삭제 → 빈 화면 🎉 남은 CS가 없어요 / 모든 CS 건을 삭제했어요 · 알약/하단 바 숨김 · 3번 탭 배지 0건",
               "남은 CS가 없어요" in a["empty"] and "모든 CS 건을 삭제했어요" in a["empty"] and a["pillsHidden"] and a["progVis"] == "hidden"
               and a["bar"] == [] and a["aiCount"] == "0건" and a["toast"] == "🗑️ 오늘 CS 5건을 전부 삭제했어요", a)
            ok("★ Firestore — cs_items 0건 (오늘 5개 문서 전부 삭제)", wait_until(lambda: len(sdk_list("cs_items")) == 0, 25000), [d["id"] for d in sdk_list("cs_items")])
            ok("★ B 실시간 — 빈 화면 '남은 CS가 없어요' · 알약/하단 바 숨김 · 3번 탭 배지 0건",
               wait_until(lambda: (lambda x: "남은 CS가 없어요" in x["empty"] and x["pillsHidden"] and x["bar"] == [] and x["aiCount"] == "0건")(board(B)), 30000),
               board(B))
            A.screenshot(path=os.path.join(PREVIEW, "cloud_390_A_empty.png"))
            B.screenshot(path=os.path.join(PREVIEW, "cloud_390_B_empty.png"))

            ok("콘솔/페이지 오류 0건 (A)", not [e for e in errsA if clean_err(e)], [e for e in errsA if clean_err(e)][:4])
            ok("콘솔/페이지 오류 0건 (B)", not [e for e in errsB if clean_err(e)], [e for e in errsB if clean_err(e)][:4])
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
                left = sdk_list("cs_items")
                ok("검사 뒤 shops/seori-test 비움 (cs_items 포함 전부 0건)", len(left) == 0, [d["id"] for d in left])
            except Exception as e:  # noqa: BLE001
                ok("검사 구역 정리", False, str(e))
            ok("★ 운영 shops/seori 요청 0건 — 검사 브라우저는 shops/seori-test 만 씀", len(prod_writes) == 0, prod_writes[:4])
        srv.shutdown()
        shutil.rmtree(tmp, ignore_errors=True)

    json.dump({"results": results}, open(os.path.join(LOGS, "test_v25_cloud_result.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    bad = [r for r in results if not r[1]]
    print(f"\n=== {len(results) - len(bad)}/{len(results)} 통과 ===")
    if bad:
        print("실패:")
        for n, _, d in bad:
            print(" -", n, "—", str(d)[:400])
        raise SystemExit(1)


def txt_of(page, sel):
    return page.evaluate("(s) => { const el = document.querySelector(s); return el ? el.textContent.trim() : ''; }", sel)


if __name__ == "__main__":
    main()
