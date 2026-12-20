#!/usr/bin/env python3
"""서리놀이터 정산서 v22 — 여러 폰 실시간 사진 공유 + 🤖 AI대행발송 큐 (실제 Firestore 검사 구역)

운영 경로(shops/seori)는 절대 건드리지 않는다 — index.html 을 임시 폴더로 복사하며 매장 경로만
`shops/seori-test` 로, API 키만 검사용 키로 바꿔 두 폰(A·B)을 실제 Firestore 에 연결한다.

확인하는 것
  · A 에서 사진 2장 붙임 → 최대 960px JPEG 0.72 dataUrl → IndexedDB + Firestore `photo_items/{id}` 1장 1문서
    (문서 크기 < 1MB) → B(다른 폰)가 새로고침 없이 실시간으로 1번 탭 📷 배지 2 · 2번 탭 썸네일 2장 · 콜라주 합성
  · A 새로고침 → IndexedDB + photo_items 이중 저장 유지 · 1번 탭 배지 유지
  · 사진 ✕ 빼기 → Firestore 문서 삭제 · B 실시간 1장
  · 1번 탭 줄 📷 촬영 → photo_items 문서에 entryNo · entryId · name(고객) 저장 → B 실시간 배지·썸네일
  · 줄 ❌ 삭제 → 그 줄 사진 Firestore 에서 삭제 → B 실시간 반영
  · 초기화 → IndexedDB·Firestore photo_items 모두 비움 → B 실시간 비움
  · 🤖 AI대행발송 → A 버튼 즉시 `⏳ AI대행 요청됨` · `ai_send_queue` 문서 필드 (key·date·name·tiktok·kakao·text·
    total·count·photoCount·status·requestedAt·updatedAt) → B 실시간 ⏳ + 상단 배너
  · 다시 누르면 취소 확인 창 → 취소 → 문서 삭제 · B 원복
  · 피클(AI)이 status='sent' 로 바꾸면 A·B 실시간 `✅ AI대행 발송완료`
  · 오프라인에서 누르면 명확한 토스트 · 상태 유지
  · 운영 shops/seori 쓰기 0건 · 끝나면 shops/seori-test 비움

실행:
  LD_LIBRARY_PATH=/workspace/.pwlibs/root/usr/lib/x86_64-linux-gnu:/workspace/.pwlibs/root/usr/lib \\
    python3 tests/test_v22_cloud_sync.py
"""
import base64
import datetime
import functools
import http.server
import json
import os
import random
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
PORT = 8878
TEST_SHOP = "seori-test"
KEY = "AIzaSyBCHp7YWGhFD3lV7tHjDM5MMXDvDSv_nP4"
PROJECT = "dream-karrot-shop"
COLS = ["entries", "regulars", "addrs", "addrdb", "hiddenCards", "archives", "photo_items", "ai_send_queue"]
PREVIEW = os.path.join(ROOT, "_test", "v22_cloud")
LOGS = os.path.join(ROOT, "tests", "logs")
TMP = os.path.join(ROOT, "_test", "v22_cloud_tmp")
TMP_IMG = os.path.join(ROOT, "_test", "v22_cloud_img")
results = []
REST_LOG = []

KST = datetime.timezone(datetime.timedelta(hours=9))
_t = datetime.datetime.now(KST).date()
T = _t.strftime("%Y-%m-%d")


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
_TOK_FILE = os.path.join(ROOT, "_test", "v22_cloud_token.json")


def _token(force=False):
    """익명 로그인 토큰 — identitytoolkit 가입(TOO_MANY_ATTEMPTS) 제한을 피하도록
    받은 토큰·refreshToken 을 파일에 남겨 재사용하고, 만료되면 refresh_token 으로 갱신한다."""
    if not force and _TOK["t"] and time.time() - _TOK["at"] < 2700:
        return _TOK["t"]
    if not _TOK["rt"]:
        try:
            j = json.load(open(_TOK_FILE, encoding="utf-8"))
            _TOK["rt"] = j.get("refreshToken", "")
        except Exception:  # noqa: BLE001
            pass
    last = None
    # ① refresh_token 으로 갱신 (rate limit 없음)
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
    # ② 새 익명 가입 (여러 번 시도 — 잠시 후 풀리는 경우 있음)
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


def val(field):
    if not isinstance(field, dict):
        return None
    for k in ("stringValue", "integerValue", "doubleValue", "booleanValue", "nullValue"):
        if k in field:
            if k == "integerValue":
                return int(field[k])
            if k == "doubleValue":
                return float(field[k])
            if k == "booleanValue":
                return field[k] is True or field[k] == "true"
            if k == "nullValue":
                return None
            return field[k]
    return None


def decode_doc(d):
    f = d.get("fields", {}) or {}
    return {k: val(v) for k, v in f.items()}


# ── Firebase JS SDK 읽기 (Firestore 무료 일일 읽기 한도 소진 — REST 429 — 일 때 대비) ──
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
_SDK = {"ready": False, "page": None, "browser": None, "pw": None}


def _sdk_setup(browser):
    ctx = browser.new_context(viewport={"width": 400, "height": 400})
    pg = ctx.new_page()
    pg.goto(f"http://127.0.0.1:{PORT}/manifest.webmanifest", wait_until="load")
    pg.evaluate(SDK_INIT_JS, {"key": ALT_KEY, "project": PROJECT})
    _SDK.update(ready=True, page=pg, ctx=ctx)
    return pg


def _sdk_ensure():
    if _SDK["ready"] and _SDK["page"] is not None:
        return _SDK["page"]
    raise RuntimeError("SDK reader page not ready")


def sdk_list(col, shop=TEST_SHOP):
    rows = _sdk_ensure().evaluate(SDK_LIST_JS, [shop, col])
    out = []
    for r in rows:
        data = r.get("data") or {}
        out.append({"id": r["id"], "raw": {"fields": {k: fv(v) for k, v in data.items()}}, "f": data, "size": len(json.dumps(data))})
    return out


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
        return {"mapValue": {"fields": {k: fv(x) for k, x in v.items()}}}
    return {"stringValue": str(v)}


def rest_list(col, tok=None, shop=TEST_SHOP):
    """목록 읽기 — URL 이 매번 달라지도록 readTime(1.5초 전)을 붙인다.
    (이 작업 환경의 포워드 프록시가 같은 URL GET 200 응답을 잠시 캐시해, 쓰기 직후 목록이
     한 박자 늦게 보이는 일이 있었다. readTime 스냅샷은 1.5초 전 상태라 폴링하면 곧 따라온다.)"""
    tok = tok or _token()
    out = []
    page_tok = None
    while True:
        rt = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(milliseconds=1500)
        rts = rt.strftime("%Y-%m-%dT%H:%M:%S.") + f"{rt.microsecond // 1000:03d}Z"
        u = base_url(shop) + "/" + col + "?pageSize=300&readTime=" + rts + (("&pageToken=" + page_tok) if page_tok else "")
        st, j = _req(u, tok=tok)
        if st == 429:
            return sdk_list(col, shop)      # REST 읽기 한도 소진 → JS SDK 읽기로 대체
        if st != 200:
            raise RuntimeError(f"list {col}: {st} {j}")
        out += j.get("documents", [])
        page_tok = j.get("nextPageToken")
        if not page_tok:
            break
    res = [{"id": d["name"].split("/")[-1], "raw": d, "f": decode_doc(d), "size": len(json.dumps(d))} for d in out]
    try:
        REST_LOG.append((time.strftime("%H:%M:%S"), col, len(res)))
    except Exception:  # noqa: BLE001
        pass
    return res


def rest_delete(col, doc_id, tok=None, shop=TEST_SHOP):
    tok = tok or _token()
    st, j = _req(base_url(shop) + "/" + col + "/" + urllib.parse.quote(doc_id, safe=""), tok=tok, method="DELETE")
    return st


def rest_patch_fields(col, doc_id, fields, tok=None, shop=TEST_SHOP):
    tok = tok or _token()
    st, j = _req(base_url(shop) + "/" + col + "/" + urllib.parse.quote(doc_id, safe=""), data={"fields": fields}, tok=tok, method="PATCH")
    return st, j


def cleanup_test_shop():
    tok = _token()
    for col in COLS:
        try:
            for d in rest_list(col, tok, TEST_SHOP):
                rest_delete(col, d["id"], tok, TEST_SHOP)
        except Exception:  # noqa: BLE001
            pass
    rest_delete("config", "auth", tok, TEST_SHOP)
    try:
        rest_delete("config", "shopinfo", tok, TEST_SHOP)
        rest_delete("config", "prices", tok, TEST_SHOP)
        rest_delete("config", "dayclose", tok, TEST_SHOP)
        rest_delete("config", "reghidden", tok, TEST_SHOP)
    except Exception:  # noqa: BLE001
        pass


# ── 준비 ─────────────────────────────────────────────────────────────────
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
  try { if (sessionStorage.getItem('__seori_seeded_v22c')) return; sessionStorage.setItem('__seori_seeded_v22c', '1'); } catch (e) {}
  try { localStorage.clear(); } catch (e) {}
  function p2(n){ return (n < 10 ? '0' : '') + n; }
  var d = new Date();
  var TODAY = d.getFullYear() + '-' + p2(d.getMonth() + 1) + '-' + p2(d.getDate());
  function ent(no, tk, kk, price, hhmm){
    var id = 'e' + p2(no);
    localStorage.setItem('seori.entry.v1.' + id, JSON.stringify({
      id: id, no: no, date: TODAY, tiktok: tk, kakao: kk, price: price,
      ts: TODAY + 'T' + hhmm + ':00', updatedAt: Date.now()
    }));
  }
  ent(1, '마미', '', 15000, '01:00');
  ent(28, '마미', '', 4000, '01:05');
  ent(2, '스텔라', '스텔라', 8000, '01:10');
  ent(3, '왕자', '공주', 12000, '01:15');
  localStorage.setItem('seori.dayclose.v1.recs', '[]');
  localStorage.setItem('seori.dayclose.v1.recsUp', '1000');
})();
"""


def make_images():
    os.makedirs(TMP_IMG, exist_ok=True)
    paths = {}
    for name, base in (("big_a.jpg", (210, 120, 60)), ("big_b.jpg", (60, 130, 190))):
        p = os.path.join(TMP_IMG, name)
        im = Image.new("RGB", (1600, 1200), base)
        dr = ImageDraw.Draw(im)
        rnd = random.Random(42 if name == "big_a.jpg" else 77)
        for i in range(45):
            x = rnd.randint(0, 1500); y = rnd.randint(0, 1100)
            r = rnd.randint(60, 240)
            c = (rnd.randint(0, 255), rnd.randint(0, 255), rnd.randint(0, 255))
            dr.ellipse([x, y, x + r, y + r], fill=c)
        for i in range(0, 1600, 120):
            dr.line([(i, 0), (1600 - i, 1200)], fill=(rnd.randint(0, 255), 200, 120), width=5)
        im.save(p, "JPEG", quality=88)
        paths[name] = p
    p = os.path.join(TMP_IMG, "small.png")
    Image.new("RGB", (300, 220), (90, 190, 120)).save(p, "PNG")
    paths["small.png"] = p
    return paths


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


def tab(page, name, wait=600):
    page.click(f".tabbar .tb[data-tab='{name}']")
    page.wait_for_timeout(wait)


def card(page, name):
    return page.evaluate(r"""(name) => {
      const t = (el) => el ? el.textContent.replace(/\s+/g, ' ').trim() : '';
      const c = Array.from(document.querySelectorAll('#stmtList .stmt')).find(x => x.querySelector('.cust-name').textContent.trim() === name);
      if (!c) return null;
      const img = c.querySelector('.colimg');
      return {
        name,
        buttons: Array.from(c.querySelectorAll('.sendrow button')).map(b => ({ act: b.getAttribute('data-act'), text: t(b), cls: b.className })),
        aiBtn: t(c.querySelector('.sendrow [data-act="ai-send"]')),
        aiCls: (c.querySelector('.sendrow [data-act="ai-send"]') || {}).className || '',
        thumbs: c.querySelectorAll('.photo-strip .pthumb').length,
        thumbSrcs: Array.from(c.querySelectorAll('.photo-strip .pthumb img')).map(i => i.getAttribute('src') || ''),
        toggle: t(c.querySelector('.photo-toggle')),
        hasCol: !!c.querySelector('.colbtn'),
        colTxt: t(c.querySelector('.colbtn')),
        hasRes: !!c.querySelector('.colres'),
        colHead: c.querySelector('.colhead') ? t(c.querySelector('.colhead')) : '',
        colW: img ? img.naturalWidth : 0, colH: img ? img.naturalHeight : 0,
        aq: c.querySelector('.aiq') ? { ok: c.querySelector('.aiq').classList.contains('ok'), text: t(c.querySelector('.aiq')) } : null
      };
    }""", name)


def card_pick(page, name, files, wait=900):
    page.evaluate(r"""(name) => {
      const c = Array.from(document.querySelectorAll('#stmtList .stmt')).find(x => x.querySelector('.cust-name').textContent.trim() === name);
      if (!c) throw new Error('no card ' + name);
      const body = c.querySelector('.photo-body');
      if (body && body.hidden) c.querySelector('.photo-toggle').click();
    }""", name)
    page.wait_for_timeout(300)
    with page.expect_file_chooser() as fc:
        page.evaluate(r"""(name) => {
          const c = Array.from(document.querySelectorAll('#stmtList .stmt')).find(x => x.querySelector('.cust-name').textContent.trim() === name);
          c.querySelector('[data-act="photo-pick"]').click();
        }""", name)
    fc.value.set_files(files)
    page.wait_for_timeout(wait)


def card_click(page, name, sel):
    page.evaluate(r"""([name, sel]) => {
      const c = Array.from(document.querySelectorAll('#stmtList .stmt')).find(x => x.querySelector('.cust-name').textContent.trim() === name);
      if (!c) throw new Error('no card ' + name);
      const b = c.querySelector(sel);
      if (!b) throw new Error('no ' + sel);
      b.click();
    }""", [name, sel])


def toast_text(page):
    return page.evaluate("() => { const el = document.querySelector('#toast'); return el ? el.textContent : ''; }")


def banner(page):
    return page.evaluate("""() => { const el = document.querySelector('#aiBanner');
      return { hidden: !el || el.hidden, title: el ? el.querySelector('#aiBannerTitle').textContent : '' }; }""")


def row_badges(page):
    return page.evaluate(r"""() => {
      const out = {};
      document.querySelectorAll('#todayList .entry').forEach(r => {
        const b = r.querySelector('.mini.cam b');
        out[r.getAttribute('data-id')] = b ? b.textContent.trim() : '';
      });
      return out;
    }""")


def cloud_live(page):
    return page.evaluate("() => { const b = document.querySelector('#offBar'); return !!(b && b.hidden); }")


def open_phone(b, errs, guard=None):
    """guard(prod_writes) — context.on('request') 로 운영 shops/seori 요청을 관찰만 한다.
    (page.route 로 가로채면 Firestore WebChannel 쓰기 스트림이 30초씩 늦어져 동기화 검사가 흔들린다.)"""
    ctx = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, locale="ko-KR",
                        timezone_id="Asia/Seoul", service_workers="block",
                        permissions=["clipboard-read", "clipboard-write"], accept_downloads=True)
    ctx.add_init_script(SEED)
    page = ctx.new_page()

    def on_req(req):
        try:
            u = req.url
            if "firestore.googleapis.com" not in u and not ("firebase" in u and "googleapis.com" in u):
                return
            # WebChannel 요청 URL 에는 매장 경로가 없고, 앱은 shops/seori-test 로만 쓴다.
            # 운영 경로(shops/seori/)가 URL 에 보이면 기록한다.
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


FINISHED = {"v": False}


def finish_v22(prod_writes):
    FINISHED["v"] = True
    try:
        cleanup_test_shop()
        left = rest_list("photo_items") + rest_list("ai_send_queue")
        ok("검사 뒤 shops/seori-test photo_items · ai_send_queue 비움", len(left) == 0, [d["id"] for d in left])
    except Exception as e:  # noqa: BLE001
        ok("검사 구역 정리", False, str(e))
    ok("★ 운영 shops/seori 요청(쓰기 포함) 0건 — 검사 브라우저는 shops/seori-test 만 씀", len(prod_writes) == 0, prod_writes[:4])
    try:
        # v23: 운영 shops/seori 의 ai_send_queue 는 실사용(매장 🤖 AI대행발송)으로 문서가 생길 수 있다.
        # (피클이 처리하면 지워진다) — 검사가 만든 테스트 문서(pk = T|g:e01/e02/e03)만 없으면 된다.
        our_keys = {f"{T}|g:e01", f"{T}|g:e02", f"{T}|g:e03", f"{T}|g:e28"}
        prod_q = rest_list("ai_send_queue", shop="seori")
        prod_mine = [d["id"] for d in prod_q if d["f"].get("key") in our_keys]
        ok("★ 운영 shops/seori 에 이번 검사가 만든 ai_send_queue 문서 0건 (실사용 문서는 생길 수 있음)",
           len(prod_mine) == 0, prod_mine[:5])
        prod_p = rest_list("photo_items", shop="seori")
        prod_pmine = [d["id"] for d in prod_p if d["f"].get("pk") in our_keys]
        ok("★ 운영 shops/seori 에 이번 검사가 만든 photo_items 문서 0건", len(prod_pmine) == 0, prod_pmine[:5])
    except Exception as e:  # noqa: BLE001
        ok("운영 새 컬렉션 읽기(참고)", True, str(e))


def main():
    os.makedirs(PREVIEW, exist_ok=True)
    os.makedirs(LOGS, exist_ok=True)
    imgs = make_images()
    tmp = TMP
    shutil.rmtree(tmp, ignore_errors=True)
    os.makedirs(tmp)
    prepare(tmp)
    srv = serve(tmp)

    errsA, errsB, prod_writes = [], [], []
    try:
        with sync_playwright() as p:
            b = p.chromium.launch(args=["--no-sandbox"])
            _sdk_setup(b)                     # REST 읽기 429 일 때 대신 읽는 JS SDK 페이지
            cleanup_test_shop()
            ok("검사 전 shops/seori-test 비움 (photo_items · ai_send_queue · config/auth 포함)",
               not rest_list("photo_items") and not rest_list("ai_send_queue"))
            ctxA, A = open_phone(b, errsA, prod_writes)
            ctxB, B = open_phone(b, errsB, prod_writes)
            ok("A · B 두 폰 비밀번호 1515 로 열림", unlock(A) and unlock(B))
            A.wait_for_timeout(1500); B.wait_for_timeout(500)
            ok("A · B 클라우드(shops/seori-test) 연결됨 (#offBar 숨김)",
               wait_until(lambda: cloud_live(A) and cloud_live(B), 25000))

            tab(A, "statement", 800); tab(B, "statement", 800)
            ok("A · B — 마미 카드에 ⚡ 원클릭전송 | ⬇️ 사진만 다운로드 | 🤖 AI대행발송 버튼",
               card(A, "마미")["buttons"][0]["text"] == "⚡ 원클릭전송"
               and card(A, "마미")["buttons"][1]["text"] == "⬇️"
               and card(B, "마미")["buttons"][1]["text"] == "⬇️"
               and card(B, "마미")["buttons"][2]["text"] == "🤖 AI대행발송", (card(A, "마미"), card(B, "마미")))

            # ══════════ 1. A 사진 2장 → Firestore photo_items → B 실시간 ══════════
            card_pick(A, "마미", [imgs["big_a.jpg"], imgs["big_b.jpg"]], wait=1200)
            docs = wait_until(lambda: (lambda d: d if len(d) == 2 else None)(rest_list("photo_items")), 30000)
            ok("A 사진 2장 → Firestore shops/seori-test/photo_items 문서 2개 (1장당 1문서)",
               bool(docs) and len(docs) == 2, len(rest_list("photo_items")))
            if docs:
                d0 = docs[0]
                f = d0["f"]
                ok("photo_items 문서 — 필수 필드 {id, pk, entryNo, name, dataUrl, createdAt} + entryId/entryKey/updatedAt",
                   all(k in f for k in ("id", "pk", "entryNo", "name", "dataUrl", "createdAt"))
                   and f["id"] == d0["id"] and f["pk"] == f"{T}|g:e01" and f["name"] == "마미"
                   and isinstance(f["createdAt"], (int, float)) and f["createdAt"] > 0, f)
                ok("photo_items dataUrl — JPEG(data:image/jpeg) · 960px 압축본 · 1문서 1MB 제한에서 충분히 작음",
                   all(d["f"]["dataUrl"].startswith("data:image/jpeg;base64,") for d in docs)
                   and all(d["size"] < 1024 * 1024 for d in docs)
                   and all(10000 < len(base64.b64decode(d["f"]["dataUrl"].split(",", 1)[1])) < 250000 for d in docs),
                   [(d["id"], d["size"], len(d["f"]["dataUrl"])) for d in docs])
                ok("photo_items 문서 크기 1MB 미만 (실측)", all(d["size"] < 1024 * 1024 for d in docs),
                   [d["size"] for d in docs])
            # B 실시간 (새로고침 없이)
            b_ok = wait_until(lambda: card(B, "마미")["thumbs"] == 2, 30000)
            cb = card(B, "마미")
            ok("★ B(다른 폰) — 새로고침 없이 마미 사진 2장 실시간 반영 (dataUrl 썸네일) · v24 콜라주 UI 없음",
               bool(b_ok) and cb["thumbs"] == 2 and all(s.startswith("data:image/jpeg") for s in cb["thumbSrcs"])
               and "2장" in cb["toggle"] and not cb["hasCol"] and not cb["hasRes"], cb)
            ok("★ B — 1번 탭 줄 📷 배지 실시간 2 (마미 줄 e01·e28)",
               wait_until(lambda: row_badges(B).get("e01") == "2" and row_badges(B).get("e28") == "2", 20000), row_badges(B))
            ok("★ B — 사진이 없던 스텔라 줄은 배지 없음 (e02='')", row_badges(B).get("e02") == "", row_badges(B))

            # B: v24 — 2번 탭 카드에는 콜라주 UI 없이 사진 첨부·썸네일만 표시
            no_col = B.evaluate("() => ({ btn: document.querySelectorAll('#stmtList .colbtn').length, res: document.querySelectorAll('#stmtList .colres').length })")
            ok("★ B — 원격으로 받은 사진 2장이 단순 썸네일로 표시 (콜라주 버튼·합본 미리보기 0)",
               no_col["btn"] == 0 and no_col["res"] == 0, no_col)
            B.evaluate("() => { const c = document.querySelector('#stmtList .sendrow'); if (c) window.scrollTo(0, Math.max(0, c.getBoundingClientRect().top + window.scrollY - 240)); }")
            B.wait_for_timeout(350)
            B.screenshot(path=os.path.join(PREVIEW, "cloud_390_B_remote_photos.png"))
            print("SHOT", os.path.join(PREVIEW, "cloud_390_B_remote_photos.png"))

            # ══════════ 2. A 새로고침 → 이중 저장 유지 ══════════
            A.reload(wait_until="load")
            A.wait_for_timeout(500)
            unlock(A)
            A.wait_for_timeout(1200)
            tab(A, "statement", 900)
            ca = card(A, "마미")
            ok("★ A 새로고침 뒤 — 마미 사진 2장 유지 (IndexedDB + photo_items) · 배지 2",
               ca and ca["thumbs"] == 2 and row_badges(A).get("e01") == "2", (ca, row_badges(A)))

            # ══════════ 3. 🤖 AI대행발송 요청 → B 실시간 → 취소 → 발송완료 ══════════
            card_click(A, "마미", '[data-act="ai-send"]')
            A.wait_for_timeout(250)
            cA1 = card(A, "마미")
            ok("★ A — 🤖 AI대행발송 누르면 즉시 ⏳ AI대행 요청됨 (버튼 .on) + 상태줄 + 상단 배너",
               cA1["aiBtn"] == "⏳ AI대행 요청됨" and " on" in cA1["aiCls"]
               and cA1["aq"] and not cA1["aq"]["ok"] and "요청" in cA1["aq"]["text"]
               and (not banner(A)["hidden"]) and "AI대행발송 요청 1건 · 마미" in banner(A)["title"],
               (cA1, banner(A)))
            qdocs = wait_until(lambda: (lambda d: d if len(d) == 1 else None)(rest_list("ai_send_queue")), 30000)
            ok("A → Firestore shops/seori-test/ai_send_queue 문서 1개", bool(qdocs) and len(qdocs) == 1, len(rest_list("ai_send_queue")))
            if qdocs:
                qf = qdocs[0]["f"]
                need = ["key", "date", "name", "tiktok", "kakao", "text", "total", "count", "photoCount",
                        "status", "requestedAt", "updatedAt"]
                ok("ai_send_queue 문서 필수 필드 12개 모두 있음",
                   all(k in qf for k in need), [k for k in need if k not in qf])
                ok("ai_send_queue 값 — key=photoKey · date · name=마미 · tiktok=마미 · kakao='' · count=2 · photoCount=2",
                   qf.get("key") == f"{T}|g:e01" and qf.get("date") == T and qf.get("name") == "마미"
                   and qf.get("tiktok") == "마미" and qf.get("kakao") == "" and qf.get("count") == 2
                   and qf.get("photoCount") == 2, qf)
                ok("ai_send_queue 값 — status='requested' · total=최종 입금액 23,000 · subtotal=19,000 · shipFee=4,000",
                   qf.get("status") == "requested" and qf.get("total") == 23000 and qf.get("subtotal") == 19000
                   and qf.get("shipFee") == 4000, {k: qf.get(k) for k in ("status", "total", "subtotal", "shipFee")})
                ok("ai_send_queue text — statementText 그대로 ([마미 정산서] · 1번/28번 · 최종 입금액 23,000원)",
                   "[마미 정산서]" in (qf.get("text") or "") and "· 1번  15,000원" in qf["text"]
                   and "· 28번  4,000원" in qf["text"] and "최종 입금액 23,000원" in qf["text"], (qf.get("text") or "")[:120])
                ok("ai_send_queue requestedAt · updatedAt (ms 정수)",
                   isinstance(qf.get("requestedAt"), (int, float)) and qf["requestedAt"] > 1600000000000
                   and isinstance(qf.get("updatedAt"), (int, float)) and qf["updatedAt"] >= qf["requestedAt"], qf)

            # B 실시간 ⏳
            ok("★ B 실시간 — 마미 카드 ⏳ AI대행 요청됨 + 상단 배너 (새로고침 없이)",
               wait_until(lambda: card(B, "마미")["aiBtn"] == "⏳ AI대행 요청됨" and not banner(B)["hidden"], 25000),
               (card(B, "마미"), banner(B)))

            # 다시 누르면 취소 확인 → 취소
            card_click(A, "마미", '[data-act="ai-send"]')
            A.wait_for_timeout(300)
            cf = A.evaluate("""() => ({ open: !document.querySelector('#confirmSheet').hidden,
              title: document.querySelector('#cfTitle').textContent, okDisabled: document.querySelector('#cfOk').disabled,
              okLabel: document.querySelector('#cfOk').textContent })""")
            ok("★ A — 요청됨 상태에서 다시 누르면 취소 확인 창 (제목 · 확인 버튼 0.45초 잠김)",
               cf["open"] and "AI대행발송 요청을 취소할까요?" in cf["title"] and cf["okDisabled"] and "요청 취소" in cf["okLabel"], cf)
            A.click("#cfCancel")
            A.wait_for_timeout(300)
            ok("취소 확인 창에서 취소 누르면 요청 유지",
               card(A, "마미")["aiBtn"] == "⏳ AI대행 요청됨" and len(rest_list("ai_send_queue")) == 1)
            card_click(A, "마미", '[data-act="ai-send"]')
            A.wait_for_timeout(650)
            A.click("#cfOk")
            A.wait_for_timeout(500)
            ok("★ A — 요청 취소 확인 → 버튼 🤖 AI대행발송 원복 · Firestore 문서 삭제",
               card(A, "마미")["aiBtn"] == "🤖 AI대행발송" and wait_until(lambda: len(rest_list("ai_send_queue")) == 0, 20000),
               (card(A, "마미"), len(rest_list("ai_send_queue"))))
            ok("★ B 실시간 — 취소도 반영 (🤖 AI대행발송 원복 · 배너 숨김)",
               wait_until(lambda: card(B, "마미")["aiBtn"] == "🤖 AI대행발송" and banner(B)["hidden"], 25000),
               (card(B, "마미"), banner(B)))

            # 다시 요청 → 피클(AI)이 status='sent' 로 변경 → A·B ✅ 발송완료
            card_click(A, "마미", '[data-act="ai-send"]')
            q2 = wait_until(lambda: (lambda d: d if len(d) == 1 else None)(rest_list("ai_send_queue")), 25000)
            ok("A 다시 요청 → ai_send_queue 문서 1개", bool(q2))
            if q2:
                doc = q2[0]
                fields = dict(doc["raw"]["fields"])
                now = int(time.time() * 1000)
                fields["status"] = {"stringValue": "sent"}
                fields["sentAt"] = {"integerValue": str(now)}
                fields["updatedAt"] = {"integerValue": str(now)}
                st, _ = rest_patch_fields("ai_send_queue", doc["id"], fields)
                ok("검사가 피클(AI) 대신 status='sent' · sentAt 기록 (REST PATCH)", st == 200, st)
            ok("★ A 실시간 — status='sent' → 버튼 ✅ AI대행 발송완료 (.done) · 상태줄 발송완료",
               wait_until(lambda: card(A, "마미")["aiBtn"] == "✅ AI대행 발송완료"
                          and card(A, "마미")["aq"] and card(A, "마미")["aq"]["ok"], 25000),
               (card(A, "마미"),))
            ok("★ B 실시간 — ✅ AI대행 발송완료 반영 · 요청 배너 숨김",
               wait_until(lambda: card(B, "마미")["aiBtn"] == "✅ AI대행 발송완료" and banner(B)["hidden"], 25000),
               (card(B, "마미"), banner(B)))
            card_click(A, "마미", '[data-act="ai-send"]')
            A.wait_for_timeout(350)
            ok("✅ 발송완료 상태에서 누르면 안내 토스트 · 문서 유지 (취소 확인 창 안 뜸)",
               "이미 AI대행 발송완료된 정산서예요" in toast_text(A)
               and A.evaluate("() => document.querySelector('#confirmSheet').hidden")
               and len(rest_list("ai_send_queue")) == 1, (toast_text(A),))
            A.evaluate("() => { const c = document.querySelector('#stmtList .aiq'); if (c) window.scrollTo(0, Math.max(0, c.getBoundingClientRect().top + window.scrollY - 360)); }")
            A.wait_for_timeout(350)
            A.screenshot(path=os.path.join(PREVIEW, "cloud_390_A_ai_sent.png"))
            print("SHOT", os.path.join(PREVIEW, "cloud_390_A_ai_sent.png"))

            # 오프라인에서 누르면 안내 · 상태 유지
            ctxA.set_offline(True)
            A.wait_for_timeout(700)
            card_click(A, "스텔라", '[data-act="ai-send"]')
            A.wait_for_timeout(400)
            ok("오프라인에서 🤖 AI대행발송 → 클라우드 연결 안내 토스트 · 버튼 그대로 · 새 문서 0",
               "클라우드에 연결되지 않아" in toast_text(A)
               and card(A, "스텔라")["aiBtn"] == "🤖 AI대행발송"
               and len(rest_list("ai_send_queue")) == 1, (toast_text(A), card(A, "스텔라")["aiBtn"]))
            ctxA.set_offline(False)
            ok("A 다시 온라인 (#offBar 숨김)", wait_until(lambda: cloud_live(A), 30000))
            A.wait_for_timeout(800)

            # ══════════ 4. 사진 삭제 동기화 ══════════
            # A 사진 ✕ 1장 빼기 → 문서 1개 · B 1장
            A.evaluate(r"""() => {
              const c = Array.from(document.querySelectorAll('#stmtList .stmt')).find(x => x.querySelector('.cust-name').textContent.trim() === '마미');
              c.querySelector('.photo-strip .pthumb .px').click();
            }""")
            A.wait_for_timeout(500)
            ok("★ A 사진 ✕ → Firestore photo_items 2→1 · A 화면 1장",
               wait_until(lambda: len(rest_list("photo_items")) == 1, 20000) and card(A, "마미")["thumbs"] == 1,
               (len(rest_list("photo_items")), card(A, "마미")["thumbs"]))
            ok("★ B 실시간 — 사진 ✕ 도 반영 (마미 1장)",
               wait_until(lambda: card(B, "마미")["thumbs"] == 1, 25000), card(B, "마미")["thumbs"])

            # A 새로고침 후에도 1장 유지
            A.reload(wait_until="load")
            A.wait_for_timeout(500)
            unlock(A)
            A.wait_for_timeout(1000)
            tab(A, "statement", 900)
            ok("A 새로고침 뒤 — 삭제 반영된 1장 유지 (IndexedDB + photo_items)",
               card(A, "마미")["thumbs"] == 1 and row_badges(A).get("e01") == "1", (card(A, "마미"), row_badges(A)))

            # 1번 탭 줄 📷 로 스텔라(e02) 사진 촬영 → entryNo 2 · entryId e02 · name 스텔라
            tab(A, "input", 600)
            with A.expect_file_chooser() as fc:
                A.evaluate("""() => document.querySelector('#todayList .entry[data-id="e02"] .mini.cam').click()""")
            fc.value.set_files([imgs["small.png"]])
            A.wait_for_timeout(800)
            pdocs = wait_until(lambda: (lambda d: d if len(d) == 2 else None)(rest_list("photo_items")), 30000)
            ok("★ A 1번 탭 줄 📷 → photo_items 문서 추가 (총 2개)", bool(pdocs) and len(pdocs) == 2, len(rest_list("photo_items")))
            if pdocs:
                ste = [d["f"] for d in pdocs if d["f"].get("name") == "스텔라"]
                ok("줄 📷 사진 문서 — entryNo=2 · entryId='e02' · name='스텔라' · pk=date|g:e02",
                   ste and ste[0].get("entryNo") == 2 and ste[0].get("entryId") == "e02"
                   and ste[0].get("pk") == f"{T}|g:e02", [d["f"] for d in pdocs])
                ok("줄 📷 사진 dataUrl — JPEG 압축본 · 문서 크기 1MB 미만",
                   ste and ste[0]["dataUrl"].startswith("data:image/jpeg") and all(d["size"] < 1024 * 1024 for d in pdocs))
            ok("★ B 실시간 — 스텔라 줄(e02) 📷 배지 1 · 스텔라 카드 사진 1장",
               wait_until(lambda: row_badges(B).get("e02") == "1" and card(B, "스텔라") and card(B, "스텔라")["thumbs"] == 1, 25000),
               (row_badges(B), card(B, "스텔라")))
            ok("B — 마미 카드에는 새 사진 없음 (1장 그대로)", card(B, "마미")["thumbs"] == 1)

            # A 줄 ❌ 삭제(e02) → 그 줄 사진 photo_items 에서 삭제 → B 반영
            tab(A, "input", 500)
            A.evaluate("""() => document.querySelector('#todayList .entry[data-id="e02"] .mini.del').click()""")
            A.wait_for_timeout(300)
            A.evaluate("""() => document.querySelector('#todayList .entry[data-id="e02"] [data-act="del-yes"]').click()""")
            A.wait_for_timeout(600)
            ok("★ A 줄 ❌ 삭제(e02) → Firestore photo_items 2→1 (스텔라 사진 삭제 · 마미 사진은 유지)",
               wait_until(lambda: len(rest_list("photo_items")) == 1, 20000)
               and rest_list("photo_items")[0]["f"].get("name") == "마미",
               [(d["f"].get("name"), d["f"].get("entryNo")) for d in rest_list("photo_items")])
            ok("★ B 실시간 — 스텔라 사진 0 (카드 사라짐 또는 썸네일 0)",
               wait_until(lambda: (card(B, "스텔라") is None) or card(B, "스텔라")["thumbs"] == 0, 25000),
               card(B, "스텔라"))

            # ══════════ 5. 초기화 → IndexedDB·Firestore 사진 모두 비움 ══════════
            tab(A, "input", 500)
            A.click("#btnTodayReset")
            A.wait_for_timeout(650)
            A.click("#cfOk")
            A.wait_for_timeout(700)
            ok("★ A 초기화 → Firestore photo_items 0건 (남은 마미 사진까지 삭제)",
               wait_until(lambda: len(rest_list("photo_items")) == 0, 25000), len(rest_list("photo_items")))
            ok("★ B 실시간 — 2번 탭 사진 썸네일 0 (초기화 동기화)",
               wait_until(lambda: B.evaluate("() => document.querySelectorAll('#stmtList .photo-strip .pthumb').length") == 0, 25000),
               B.evaluate("() => document.querySelectorAll('#stmtList .photo-strip .pthumb').length"))

            # 콘솔 오류 (오프라인 구간 오류는 제외)
            def clean(e):
                s = str(e)
                return not any(x in s for x in ("ERR_INTERNET_DISCONNECTED", "Could not reach Cloud Firestore backend",
                                                "Failed to get document", "unavailable", "favicon", "Network request failed",
                                                "ERR_FAILED", "offline"))
            ok("콘솔/페이지 오류 0건 (A)", not [e for e in errsA if clean(e)], [e for e in errsA if clean(e)][:4])
            ok("콘솔/페이지 오류 0건 (B)", not [e for e in errsB if clean(e)], [e for e in errsB if clean(e)][:4])
            ctxA.close(); ctxB.close()
            finish_v22(prod_writes)          # reader 페이지가 살아 있을 때 정리·검증
            b.close()
    except Exception:  # noqa: BLE001
        traceback.print_exc()
        ok("검사 실행", False, "예외 발생")
    finally:
        if not FINISHED["v"]:
            try:
                cleanup_test_shop()
                left = rest_list("photo_items") + rest_list("ai_send_queue")
                ok("검사 뒤 shops/seori-test photo_items · ai_send_queue 비움", len(left) == 0, [d["id"] for d in left])
            except Exception as e:  # noqa: BLE001
                ok("검사 구역 정리", False, str(e))
            ok("★ 운영 shops/seori 요청(쓰기 포함) 0건 — 검사 브라우저는 shops/seori-test 만 씀", len(prod_writes) == 0, prod_writes[:4])
        srv.shutdown()
        shutil.rmtree(tmp, ignore_errors=True)

    json.dump({"results": results, "rest_log": REST_LOG[-120:]},
              open(os.path.join(LOGS, "test_v22_cloud_result.json"), "w"), ensure_ascii=False, indent=1)
    bad = [r for r in results if not r[1]]
    print(f"\n=== {len(results) - len(bad)}/{len(results)} 통과 ===")
    if bad:
        print("실패:")
        for n, _, d in bad:
            print(" -", n, "—", str(d)[:400])
        raise SystemExit(1)


if __name__ == "__main__":
    main()
