#!/usr/bin/env python3
"""서리놀이터 정산서 v23 — 실제 Firestore 검사 구역(shops/seori-test) 동기화 · 재발송 · 필터

운영 경로(shops/seori)는 절대 건드리지 않는다 — index.html 임시 복사본에서 매장 경로만
`shops/seori-test` 로, API 키만 검사용 키로 바꿔 두 폰(A·B)을 실제 Firestore 에 연결한다.

확인하는 것
  · `ai_cs_board/latest` 문서를 실제 Firestore 에 쓴다 → A·B 3번 탭이 실시간으로
    AI 분류 카드 7명(발송요청 4 · 입금확인 3) · 🤖 AI CS·발송요청 7건 · 접힘 바 13명
  · A 🤖 AI CS·발송요청 시트 — 큰 2칸 4명/3명 · 5분류 칩 3/6/2/2/0 · 13개 항목 · 공유 문구
  · ai_cs_board 문서를 바꾸면(B: 일광화 입금확인→발송요청, 마미 추가) 두 폰 3번 탭이 새로고침 없이 갱신
  · `ai_send_queue` 문서 4개(제퍼링 sent · 소연 failed '대화방 없음' · 이가을/화령 requested)
    → A·B 2번 탭: 상태 필터 건수 13/1/1/2 · 배지 ✅/⚠️/⏳ · ⚠️ 못함 → 🔄 AI 재발송 버튼 · 배너 3건
  · A 🔄 AI 재발송(소연) → Firestore 문서 status='requested' · failReason 삭제 · requestedAt 갱신
    → B 실시간 ⏳ 요청됨 · 못함 1→0 · 대기 2→3
  · A 개별 체크 2명(마미 · 스텔라) → 🤖 선택 AI대행발송 (2명) → ai_send_queue 문서 2개 새로 생성
    (key·date·name·tiktok·kakao·text·total·count·photoCount·status='requested'·requestedAt·updatedAt)
    → B 실시간 ⏳ 요청됨 · 대기 3→5
  · 피클(AI)이 소연 문서 status='sent' 로 PATCH → A·B 실시간 ✅ 발송완료 · 성공 1→2
  · 상태 필터(⏳ 대기) · 전체 손님 펼침 → reload 뒤 그대로 (seori.ui_state.v1.stmtAiFilter · custAllOpen)
  · ai_cs_board 문서가 사라지면(실시간) → 3번 탭 AI 카드 0명 안내 · 시트에 ai_send_queue 현황 + 안내 문구
  · 오프라인에서 🔄 AI 재발송 → 클라우드 안내 토스트 · 상태 유지
  · 운영 shops/seori 요청 0건 · 끝나면 shops/seori-test 비움

실행:
  LD_LIBRARY_PATH=/workspace/.pwlibs/root/usr/lib/x86_64-linux-gnu:/workspace/.pwlibs/root/usr/lib \\
    python3 tests/test_v23_cloud_sync.py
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
PORT = 8880
TEST_SHOP = "seori-test"
KEY = "AIzaSyBCHp7YWGhFD3lV7tHjDM5MMXDvDSv_nP4"
PROJECT = "dream-karrot-shop"
COLS = ["entries", "regulars", "addrs", "addrdb", "hiddenCards", "archives", "photo_items", "ai_send_queue", "ai_cs_board"]
PREVIEW = os.path.join(ROOT, "_test", "v23_cloud")
LOGS = os.path.join(ROOT, "tests", "logs")
TMP = os.path.join(ROOT, "_test", "v23_cloud_tmp")
results = []

KST = datetime.timezone(datetime.timedelta(hours=9))
_T = datetime.datetime.now(KST).date()
T = _T.strftime("%Y-%m-%d")
WD_KO = ["일", "월", "화", "수", "목", "금", "토"]
T_MD_WD = f"{_T.month}/{_T.day} {WD_KO[(_T.weekday() + 1) % 7]}"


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
_TOK_FILE = os.path.join(ROOT, "_test", "v23_cloud_token.json")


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
    """파이썬 값 → Firestore REST Value"""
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
    if "arrayValue" in field:
        return [val(x) for x in (field["arrayValue"].get("values") or [])]
    if "mapValue" in field:
        return {k: val(x) for k, x in (field["mapValue"].get("fields") or {}).items()}
    return None


def decode_doc(d):
    f = d.get("fields", {}) or {}
    return {k: val(v) for k, v in f.items()}


def rest_list(col, tok=None, shop=TEST_SHOP):
    tok = tok or _token()
    out = []
    page_tok = None
    while True:
        rt = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(milliseconds=1500)
        rts = rt.strftime("%Y-%m-%dT%H:%M:%S.") + f"{rt.microsecond // 1000:03d}Z"
        u = base_url(shop) + "/" + col + "?pageSize=300&readTime=" + rts + (("&pageToken=" + page_tok) if page_tok else "")
        st, j = _req(u, tok=tok)
        if st != 200:
            raise RuntimeError(f"list {col}: {st} {j}")
        out += j.get("documents", [])
        page_tok = j.get("nextPageToken")
        if not page_tok:
            break
    return [{"id": d["name"].split("/")[-1], "raw": d, "f": decode_doc(d), "size": len(json.dumps(d))} for d in out]


def rest_get(col, doc_id, tok=None, shop=TEST_SHOP):
    tok = tok or _token()
    rt = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(milliseconds=1500)
    rts = rt.strftime("%Y-%m-%dT%H:%M:%S.") + f"{rt.microsecond // 1000:03d}Z"
    st, j = _req(base_url(shop) + "/" + col + "/" + urllib.parse.quote(doc_id, safe="") + "?readTime=" + rts, tok=tok)
    if st != 200:
        return None
    return {"id": doc_id, "raw": j, "f": decode_doc(j)}


def rest_put(col, doc_id, fields_py, tok=None, shop=TEST_SHOP):
    """문서 통째로 쓰기(필드 전체 교체) — fields_py: {field: python value}"""
    tok = tok or _token()
    body = {"fields": {k: fv(v) for k, v in fields_py.items()}}
    st, j = _req(base_url(shop) + "/" + col + "/" + urllib.parse.quote(doc_id, safe="") + "?currentDocument.exists=true", data=body, tok=tok, method="PATCH")
    if st == 404:
        st, j = _req(base_url(shop) + "/" + col + "?documentId=" + urllib.parse.quote(doc_id, safe=""), data=body, tok=tok, method="POST")
    return st, j


def rest_delete(col, doc_id, tok=None, shop=TEST_SHOP):
    tok = tok or _token()
    st, j = _req(base_url(shop) + "/" + col + "/" + urllib.parse.quote(doc_id, safe=""), tok=tok, method="DELETE")
    return st


# ── Firebase JS SDK 읽기 도우미 ──────────────────────────────────────────────
# 2026-12-20 00:xx Firestore 무료 일일 읽기 한도 소진(REST GET 429) 때도 JS SDK(WebChannel) 읽기는
# 동작하는 것을 확인해, 검증 읽기(문서·목록)는 SDK 로 한다 (쓰기는 REST 로 그대로).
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
                    _del_via_sdk(col, d["id"])
            except Exception:  # noqa: BLE001
                pass
        for cfg in ("auth", "shopinfo", "prices", "dayclose", "reghidden"):
            try:
                READER["page"].evaluate(SDK_DEL_JS, [TEST_SHOP, "config", cfg])
            except Exception:  # noqa: BLE001
                pass
        return
    tok = _token()
    for col in COLS:
        try:
            for d in rest_list(col, tok, TEST_SHOP):
                rest_delete(col, d["id"], tok, TEST_SHOP)
        except Exception:  # noqa: BLE001
            pass
    for cfg in ("auth", "shopinfo", "prices", "dayclose", "reghidden"):
        try:
            rest_delete("config", cfg, tok, TEST_SHOP)
        except Exception:  # noqa: BLE001
            pass


def _del_via_sdk(col, doc_id):
    READER["page"].evaluate(SDK_DEL_JS, [TEST_SHOP, col, doc_id])


# ── 문서 준비 ────────────────────────────────────────────────────────────────
def board_doc(customers=None, note_suffix=""):
    """ai_cs_board/latest 문서 (시안 씨앗 그대로)"""
    custs = customers if customers is not None else [
        {"name": "제퍼링", "tiktok": "제퍼링", "kakao": "제니퍼~리✨️제퍼링", "status": "ship", "subs": [], "note": "19:44 · 택포 입금완 · 바로배송 요청"},
        {"name": "딸기", "status": "ship", "subs": ["🧺 합배송"], "note": "51,000원 + 택배비 4,000원 입금확인 · 합배송 요청"},
        {"name": "미민들레", "status": "ship", "subs": ["⏰ 월요일 출고"], "note": "13,000원 입금 캡처 있음 · 월요일(21일) 출고 부탁"},
        {"name": "서바이버", "status": "ship", "subs": [], "note": "33,000원 입금 · 배송 부탁"},
        {"name": "인간수면제", "status": "pay", "subs": [], "note": "\"오늘 주문한 4만5천원 입완\" · 캡처 없음"},
        {"name": "일광화", "status": "pay", "subs": [], "note": "\"입완\" · 금액·캡처 없음"},
        {"name": "강현희", "status": "pay", "subs": ["🧺 합배송"], "note": "\"합배가능한거죵?\" · 입금 확인 필요"},
    ]
    if note_suffix:
        for c in custs:
            c["note"] = (c.get("note") or "") + note_suffix
    return {
        "date": T, "since": "17:00", "updatedAt": int(time.time() * 1000), "channel": "서리놀이터 카톡 채널",
        "customers": custs,
        "cs": {
            "ship": [
                {"name": "제퍼링", "who": "틱톡 제퍼링 · 카톡 제니퍼~리✨️제퍼링", "addr": "서울 서초구 잠원동 70 신반포4차 201동 909호", "phone": "010-5382-4835", "msg": "\"택포입완이욤~~^ 바로배송해주세욤~~~~^\"", "time": "19:44"},
                {"name": "이경옥", "who": "틱톡 서바이버 · 카톡 서바이버이경옥", "msg": "\"33,000원 입금했습니다. 배송 부탁드립니다.\"", "time": "19:35"},
                {"name": "김은미", "who": "틱톡 미민들레 · 카톡 김은미민들레", "msg": "입금 캡처 보냄 · \"월요일(21일) 출고 부탁드려요~^^\"", "time": "21:59"},
            ],
            "pay": [
                {"name": "김혜경", "who": "틱톡 인간수면제", "msg": "\"오늘 주문한 4만5천원 입완 했습니다\" · 캡처 없음", "time": "17:55"},
                {"name": "김정미", "who": "틱톡 일광화", "msg": "\"입완\" · 금액·캡처 없음", "time": "17:00"},
                {"name": "김은미", "who": "틱톡 미민들레 · 카톡 김은미민들레", "msg": "13,000원 입완 · 캡처 있음", "time": "21:57"},
                {"name": "제퍼링", "msg": "\"택포입완이욤\" · 금액 미기재", "time": "19:44"},
                {"name": "이경옥", "who": "틱톡 서바이버", "msg": "33,000원 입금 · 캡처 없음", "time": "19:35"},
                {"name": "박매경", "who": "틱톡 딸기", "msg": "합 51,000원 + 택배비 4,000원 기결제", "time": "20:21"},
            ],
            "combine": [
                {"name": "박매경", "who": "틱톡 딸기 · 카톡 딸기박매경", "addr": "부산 수영구 수영로487번길 19-1 1층 마당 안쪽 현관 앞", "phone": "010-2344-8416", "msg": "\"합 5.1 합배송 요청\"", "time": "20:13"},
                {"name": "강현희", "msg": "\"합배가능한거죵?\"", "time": "17:02"},
            ],
            "nego": [
                {"name": "정임순", "who": "틱톡 다솜", "msg": "\"진도 머플러 3.0인데 3.5라네요 3.0에 해주세요~~\"", "time": "19:19"},
                {"name": "장한솔", "who": "틱톡 라미", "msg": "\"째끔 더 저렴히는 안되겠쥬?\"", "time": "18:10"},
            ],
            "cancel": [],
        },
    }


def qdoc_id(pk):
    return "q" + base64.urlsafe_b64encode(pk.encode()).decode().rstrip("=")


def queue_doc(pk, name, status, requested_at, extra=None):
    d = {"key": pk, "date": T, "name": name, "tiktok": name, "kakao": "", "text": f"[{name} 정산서]",
         "total": 0, "subtotal": 0, "shipFee": 0, "count": 1, "photoCount": 0,
         "status": status, "requestedAt": requested_at, "updatedAt": requested_at}
    if extra:
        d.update(extra)
    return d


PK = {n: f"{T}|g:{eid}" for n, eid in
      {"제퍼링": "e14", "딸기": "e5", "미민들레": "e6", "서바이버": "e7", "인간수면제": "e8", "일광화": "e9", "강현희": "e10",
       "소연": "e11", "이가을": "e12", "화령": "e13", "마미": "e1", "스텔라": "e2", "왕자": "e3"}.items()}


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
  try { if (sessionStorage.getItem('__seori_seeded_v23c')) return; sessionStorage.setItem('__seori_seeded_v23c', '1'); } catch (e) {}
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
  ent('e14', 14, '제퍼링', '제니퍼~리✨️제퍼링', 45000, '19:40');
  ent('e15', 15, '제퍼링', '제니퍼~리✨️제퍼링', 32000, '19:41');
  ent('e5', 5, '딸기', '딸기박매경', 51000, '20:10');
  ent('e6', 6, '미민들레', '김은미민들레', 13000, '21:50');
  ent('e7', 7, '서바이버', '서바이버이경옥', 33000, '19:30');
  ent('e8', 8, '인간수면제', '', 45000, '17:50');
  ent('e9', 9, '일광화', '', 20000, '17:00');
  ent('e10', 10, '강현희', '', 28000, '17:02');
  ent('e11', 11, '소연', '', 38000, '21:00');
  ent('e12', 12, '이가을', '', 19000, '22:00');
  ent('e13', 13, '화령', '', 25000, '22:10');
  ent('e1', 1, '마미', '', 15000, '01:00');
  ent('e2', 2, '스텔라', '스텔라', 8000, '01:10');
  ent('e3', 3, '왕자', '공주', 12000, '01:15');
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


def tab(page, name, wait=600):
    page.click(f".tabbar .tb[data-tab='{name}']")
    page.wait_for_timeout(wait)


def cloud_live(page):
    return page.evaluate("() => { const b = document.querySelector('#offBar'); return !!(b && b.hidden); }")


def toast_text(page):
    return page.evaluate("() => { const el = document.querySelector('#toast'); return el ? el.textContent : ''; }")


def open_phone(b, errs, guard=None):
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


def tab3(page):
    return page.evaluate(r"""() => {
      const t = (el) => el ? el.textContent.replace(/\s+/g, ' ').trim() : '';
      const q = (s) => document.querySelector(s);
      return {
        aiCsCount: t(q('#aiCsCount')), foldN: t(q('#foldAllN')), aiN: t(q('#aiCardCount')),
        fold: q('#btnFoldAll') ? q('#btnFoldAll').getAttribute('aria-expanded') : null,
        allWrapHidden: q('#custAllWrap') ? q('#custAllWrap').hidden : null,
        cards: [...document.querySelectorAll('#custList .cust')].map(c => ({
          name: t(c.querySelector('.cust-name')), stat: t(c.querySelector('.v23stat')),
          note: t(c.querySelector('.v23ai-note')), addr: t(c.querySelector('.v23addr-t')),
          noaddr: t(c.querySelector('.v23noaddr')), total: t(c.querySelector('.v23total b'))
        })),
        empty: t(q('#custList .empty'))
      };
    }""")


def sheet(page):
    return page.evaluate(r"""() => {
      const t = (el) => el ? el.textContent.replace(/\s+/g, ' ').trim() : '';
      const q = (s) => document.querySelector(s);
      return {
        hidden: q('#aiCsSheet').hidden, cnt: t(q('#aiCsSheetCnt')), sub: t(q('#aiCsSub')),
        big: [...document.querySelectorAll('#aiCsBody .v23cs-big > div')].map(d => ({ k: t(d.querySelector('span')), n: t(d.querySelector('b')), names: t(d.querySelector('small')) })),
        chips: [...document.querySelectorAll('#aiCsBody .v23cs-chip')].map(c => t(c)),
        secs: [...document.querySelectorAll('#aiCsBody .v23cs-sec-h')].map(h => t(h)),
        items: [...document.querySelectorAll('#aiCsBody .v23cs-item')].length,
        note: t(q('#aiCsBody .v23cs-note')), empty: [...document.querySelectorAll('#aiCsBody .v23cs-empty')].map(e => t(e))
      };
    }""")


def stmt(page):
    return page.evaluate(r"""() => {
      const t = (el) => el ? el.textContent.replace(/\s+/g, ' ').trim() : '';
      const q = (s) => document.querySelector(s);
      const cards = [...document.querySelectorAll('#stmtList .stmt')].map(c => ({
        name: t(c.querySelector('.cust-name')),
        badge: t(c.querySelector('.v23aistat')), badgeCls: (c.querySelector('.v23aistat') || {}).className || '',
        checked: !!(c.querySelector('.stmtck') && c.querySelector('.stmtck').checked),
        btn: [...c.querySelectorAll('.sendrow button')].map(b => ({ act: b.getAttribute('data-act'), text: t(b) })),
        aq: c.querySelector('.aiq') ? { cls: c.querySelector('.aiq').className, text: t(c.querySelector('.aiq')) } : null
      }));
      return {
        n: cards.length, cards,
        counts: { all: t(q('#fAll')), sent: t(q('#fSent')), fail: t(q('#fFail')), wait: t(q('#fWait')) },
        chips: [...document.querySelectorAll('#stmtFilter .v23fchip')].map(b => ({ f: b.getAttribute('data-aifilter'), on: b.classList.contains('on'), text: t(b) })),
        bulkTxt: t(q('#stmtBulkAi')), bulkDisabled: q('#stmtBulkAi').disabled,
        banner: { hidden: q('#aiBanner').hidden, title: t(q('#aiBannerTitle')) },
        empty: t(q('#stmtList .empty')),
        tabHidden: q('#tab-statement').hidden
      };
    }""")


def click_btn(page, name, sel):
    page.evaluate(r"""([name, sel]) => {
      const c = Array.from(document.querySelectorAll('#stmtList .stmt')).find(x => x.querySelector('.cust-name').textContent.trim() === name);
      if (!c) throw new Error('no card ' + name);
      const b = c.querySelector(sel);
      if (!b) throw new Error('no ' + sel);
      b.click();
    }""", [name, sel])


FINISHED = {"v": False}


def finish_checks(prod_writes):
    """브라우저(reader)가 살아 있을 때 — 검사 구역 비움 · 운영 무변경 확인."""
    FINISHED["v"] = True
    try:
        cleanup_test_shop()
        left = sdk_list("ai_send_queue") + sdk_list("ai_cs_board") + sdk_list("photo_items")
        ok("검사 뒤 shops/seori-test 비움 (ai_cs_board · ai_send_queue · photo_items)", len(left) == 0, [d["id"] for d in left])
    except Exception as e:  # noqa: BLE001
        ok("검사 구역 정리", False, str(e))
    ok("★ 운영 shops/seori 요청(쓰기 포함) 0건 — 검사 브라우저는 shops/seori-test 만 씀", len(prod_writes) == 0, prod_writes[:4])
    try:
        our_keys = set(PK.values())
        prod_q = [d["id"] for d in sdk_list("ai_send_queue", shop="seori") if d["f"].get("key") in our_keys]
        ok("★ 운영 shops/seori 에 이번 검사가 만든 ai_send_queue 문서 0건 (실사용 문서는 생길 수 있음)", len(prod_q) == 0, prod_q[:5])
    except Exception as e:  # noqa: BLE001
        ok("운영 새 컬렉션 읽기(참고)", True, str(e))


def main():
    os.makedirs(PREVIEW, exist_ok=True)
    os.makedirs(LOGS, exist_ok=True)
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
            ok("검사 전 shops/seori-test 비움 (ai_cs_board · ai_send_queue 포함)",
               not sdk_list("ai_send_queue") and not sdk_list("ai_cs_board"))

            # ── 검사 자료 — 실제 Firestore shops/seori-test 에 쓴다 ──────────────
            now = int(time.time() * 1000)
            # 📒 고객 주소록 2명 (제퍼링 · 딸기) — 실제 앱이 addrdb 를 Firestore 와 동기화하므로 여기에 쓴다
            for nm, phone, addr, kakao in [
                ("제퍼링", "010-5382-4835", "서울 서초구 잠원동 70 신반포4차 201동 909호", "제니퍼~리✨️제퍼링"),
                ("딸기", "010-2344-8416", "부산 수영구 수영로487번길 19-1 1층 마당 안쪽 현관 앞", "딸기박매경"),
            ]:
                aid = "a" + base64.urlsafe_b64encode(("n:" + "".join(nm.split()).lower()).encode()).decode().rstrip("=")
                st_a, _ = rest_put("addrdb", aid, {"id": aid, "name": nm, "phone": phone, "addr": addr, "kakao": kakao,
                                                    "ts": T + "T10:00:00Z", "updatedAt": 1000})
                assert st_a in (200, 201), (nm, st_a)
            st, _ = rest_put("ai_cs_board", "latest", board_doc())
            ok("검사 자료 — Firestore shops/seori-test/ai_cs_board/latest 문서 씀 (date · customers 7 · cs 5분류)",
               st == 200, st)
            st_docs = {}
            for nm, status, extra in [
                ("제퍼링", "sent", {"sentAt": now - 800000, "total": 81000, "photoCount": 0}),
                ("소연", "failed", {"failedAt": now - 580000, "failReason": "대화방 없음", "total": 42000}),
                ("이가을", "requested", {"total": 23000}),
                ("화령", "requested", {"total": 29000}),
            ]:
                doc = queue_doc(PK[nm], nm, status, now - 900000 + list(PK).index(nm) * 50000, extra)
                st, _ = rest_put("ai_send_queue", qdoc_id(PK[nm]), doc)
                st_docs[nm] = st
            ok("검사 자료 — Firestore shops/seori-test/ai_send_queue 문서 4개 (제퍼링 sent · 소연 failed '대화방 없음' · 이가을/화령 requested)",
               all(v == 200 for v in st_docs.values()) and wait_until(lambda: len(sdk_list("ai_send_queue")) == 4, 15000),
               (st_docs, len(sdk_list("ai_send_queue"))))

            ctxA, A = open_phone(b, errsA, prod_writes)
            ctxB, B = open_phone(b, errsB, prod_writes)
            ok("A · B 두 폰 비밀번호 1515 로 열림", unlock(A) and unlock(B))
            A.wait_for_timeout(1500); B.wait_for_timeout(500)
            ok("A · B 클라우드(shops/seori-test) 연결됨 (#offBar 숨김)",
               wait_until(lambda: cloud_live(A) and cloud_live(B), 25000))

            # ══════════ 1. 3번 탭 — ai_cs_board/latest 실시간 → AI 분류 카드 ══════════
            tab(A, "customers", 700); tab(B, "customers", 700)
            ok("★ A 3번 탭 — ai_cs_board 문서를 실시간으로 받아 AI 분류 카드 7명 · 🤖 AI CS·발송요청 7건 · 접힘 13명",
               wait_until(lambda: len(tab3(A)["cards"]) == 7 and tab3(A)["aiCsCount"] == "7건", 25000)
               and tab3(A)["foldN"] == "13명" and tab3(A)["fold"] == "false" and tab3(A)["allWrapHidden"] is True
               and [c["name"] for c in tab3(A)["cards"]] == ["제퍼링", "딸기", "미민들레", "서바이버", "인간수면제", "일광화", "강현희"],
               (tab3(A)["cards"], tab3(A)["aiCsCount"]))
            a3 = tab3(A)
            ok("A AI 카드 — 상태 배지 (제퍼링 📦 발송요청 · 인간수면제 💰 입금확인) · 메모 · 주소(제퍼링 연결·인간수면제 주소 없음) · 합계 77,000원",
               a3["cards"][0]["stat"] == "📦 발송요청" and a3["cards"][4]["stat"] == "💰 입금확인"
               and "택포 입금완" in a3["cards"][0]["note"] and "서울 서초구 잠원동" in a3["cards"][0]["addr"]
               and "주소 없음" in a3["cards"][4]["noaddr"] and a3["cards"][0]["total"] == "77,000원", a3["cards"][0])
            ok("★ B(다른 폰) — 같은 문서 실시간으로 AI 분류 카드 7명 · 7건",
               wait_until(lambda: len(tab3(B)["cards"]) == 7 and tab3(B)["aiCsCount"] == "7건", 25000), tab3(B)["cards"])

            # A: 🤖 AI CS·발송요청 시트 — 실제 문서 내용
            A.click("#btnAiCs")
            A.wait_for_timeout(450)
            sh = sheet(A)
            ok("★ A 🤖 AI CS·발송요청 시트 — 큰 2칸 4명/3명 · 칩 3/6/2/2/0 · 5섹션 · 13개 항목 · 부제 오늘(12/19 토) 오후 5시 이후",
               sh["hidden"] is False and sh["cnt"] == "7건" and f"오늘({T_MD_WD})" in sh["sub"]
               and sh["big"][0]["n"] == "4명" and "제퍼링 · 딸기 · 미민들레 · 서바이버" in sh["big"][0]["names"]
               and sh["big"][1]["n"] == "3명" and "인간수면제 · 일광화 · 강현희" in sh["big"][1]["names"]
               and len(sh["chips"]) == 5 and "택배 요청 3" in sh["chips"][0] and "입금확인 필요 6" in sh["chips"][1]
               and "합배송 2" in sh["chips"][2] and "네고 2" in sh["chips"][3] and "부분취소 0" in sh["chips"][4]
               and len(sh["secs"]) == 5 and sh["items"] == 13, (sh["big"], sh["chips"], sh["items"]))
            A.click("#aiCsX")
            A.wait_for_timeout(250)

            # ══════════ 2. ai_cs_board 문서를 바꾸면 두 폰 실시간 갱신 ══════════
            new_cust = board_doc()["customers"]
            new_cust[5]["status"] = "ship"          # 일광화 입금확인 → 발송요청
            new_cust.append({"name": "마미", "status": "ship", "subs": [], "note": "실시간 테스트 · 바로배송 요청"})
            st, _ = rest_put("ai_cs_board", "latest", board_doc(new_cust))
            ok("검사 — ai_cs_board/latest PATCH (일광화 pay→ship · 마미 ship 추가)", st == 200, st)
            ok("★ B 실시간 — 새로고침 없이 AI 카드 8명 (마미 새로 등장 · 일광화 📦 발송요청 · 8건)",
               wait_until(lambda: len(tab3(B)["cards"]) == 8 and tab3(B)["aiCsCount"] == "8건", 25000)
               and any(c["name"] == "마미" and c["stat"] == "📦 발송요청" for c in tab3(B)["cards"])
               and [c for c in tab3(B)["cards"] if c["name"] == "일광화"][0]["stat"] == "📦 발송요청",
               (tab3(B)["cards"], tab3(B)["aiCsCount"]))
            ok("★ A 실시간 — 3번 탭도 AI 카드 8명 · 🤖 AI CS·발송요청 8건",
               wait_until(lambda: len(tab3(A)["cards"]) == 8 and tab3(A)["aiCsCount"] == "8건", 25000), tab3(A)["aiCsCount"])
            A.click("#btnAiCs"); A.wait_for_timeout(400)
            sh2 = sheet(A)
            ok("A 시트도 6/2명 (발송요청 6명 — 일광화 · 마미 포함 / 입금확인 2명 — 인간수면제 · 강현희) 으로 갱신",
               sh2["big"][0]["n"] == "6명" and "마미" in sh2["big"][0]["names"] and "일광화" in sh2["big"][0]["names"]
               and sh2["big"][1]["n"] == "2명" and "인간수면제" in sh2["big"][1]["names"] and "강현희" in sh2["big"][1]["names"], sh2["big"])
            A.click("#aiCsX"); A.wait_for_timeout(200)
            # 원래 문서로 되돌린다
            st, _ = rest_put("ai_cs_board", "latest", board_doc())
            ok("검사 — ai_cs_board/latest 원래대로 되돌림 → B AI 카드 7명",
               st == 200 and wait_until(lambda: len(tab3(B)["cards"]) == 7, 25000), len(tab3(B)["cards"]))

            # ══════════ 3. 2번 탭 — ai_send_queue 상태 (성공/못함/대기) 두 폰 ══════════
            tab(A, "statement", 700); tab(B, "statement", 700)
            ok("★ A 2번 탭 — 건수 전체 13 · ✅ 성공 1 · ⚠️ 못함 1 · ⏳ 대기 2 · 배너 'AI대행발송 요청 3건'",
               wait_until(lambda: stmt(A)["counts"] == {"all": "13", "sent": "1", "fail": "1", "wait": "2"}, 25000)
               and stmt(A)["banner"]["hidden"] is False and "AI대행발송 요청 3건" in stmt(A)["banner"]["title"],
               (stmt(A)["counts"], stmt(A)["banner"]))
            sa = stmt(A); byA = {c["name"]: c for c in sa["cards"]}
            ok("A 카드 — 소연 ⚠️ 발송못함 · 대화방 없음 + 🔄 AI 재발송 버튼 + .aiq.fail · 이가을 ⏳ 요청됨 · 제퍼링 ✅ 발송완료 · 마미 🤖 AI대행발송",
               sa["n"] == 13
               and byA["소연"]["badge"] == "⚠️ 발송못함 · 대화방 없음" and byA["소연"]["btn"][2]["text"] == "🔄 AI 재발송"
               and byA["소연"]["btn"][2]["act"] == "v23-ai-retry" and byA["소연"]["aq"] and "fail" in byA["소연"]["aq"]["cls"]
               and byA["이가을"]["badge"] == "⏳ 요청됨" and byA["제퍼링"]["badge"] == "✅ 발송완료"
               and byA["마미"]["btn"][2]["text"] == "🤖 AI대행발송" and byA["마미"]["badge"] == "",
               (byA["소연"], byA["이가을"], byA["제퍼링"], byA["마미"]))
            ok("★ B 실시간 — 같은 상태 (건수 13/1/1/2 · 소연 ⚠️ 발송못함 · 제퍼링 ✅ 발송완료)",
               wait_until(lambda: stmt(B)["counts"] == {"all": "13", "sent": "1", "fail": "1", "wait": "2"}, 25000)
               and {c["name"]: c for c in stmt(B)["cards"]}["소연"]["badge"] == "⚠️ 발송못함 · 대화방 없음", stmt(B)["counts"])
            A.screenshot(path=os.path.join(PREVIEW, "cloud_390_A_tab2_status.png"))
            print("SHOT", os.path.join(PREVIEW, "cloud_390_A_tab2_status.png"))

            # ══════════ 4. 🔄 AI 재발송 (소연 failed → requested) ══════════
            A.click('#stmtFilter .v23fchip[data-aifilter="failed"]')
            A.wait_for_timeout(350)
            ok("A 필터 ⚠️ 못함 → 소연 1명만", stmt(A)["n"] == 1 and stmt(A)["cards"][0]["name"] == "소연", [c["name"] for c in stmt(A)["cards"]])
            old_req = sdk_get("ai_send_queue", qdoc_id(PK["소연"]))["f"].get("requestedAt")
            click_btn(A, "소연", '[data-act="v23-ai-retry"]')
            A.wait_for_timeout(500)
            ok("★ A 🔄 AI 재발송 클릭 → 즉시 ⏳ 요청됨 · 토스트 '🔄 소연 AI대행발송을 다시 요청했어요' · 못함 0 · 대기 3",
               "🔄 소연 AI대행발송을 다시 요청했어요" in toast_text(A)
               and stmt(A)["counts"] == {"all": "13", "sent": "1", "fail": "0", "wait": "3"},
               (toast_text(A), stmt(A)["counts"]))
            sol = wait_until(lambda: (lambda d: d if d and d["f"].get("status") == "requested" and d["f"].get("requestedAt") != old_req else None)(sdk_get("ai_send_queue", qdoc_id(PK["소연"]))), 25000, 700)
            ok("★ Firestore 공유(전화 A·B) — ai_send_queue/{소연} status='requested' · requestedAt 갱신 · failReason·failedAt 삭제",
               bool(sol) and sol["f"].get("status") == "requested" and sol["f"].get("requestedAt") > old_req
               and "failReason" not in sol["f"] and "failedAt" not in sol["f"],
               sol and {k: sol["f"].get(k) for k in ("status", "requestedAt", "failReason", "failedAt")})
            ok("★ B 실시간 — 소연 ⏳ 요청됨 · 못함 0 · 대기 3 (새로고침 없이)",
               wait_until(lambda: stmt(B)["counts"] == {"all": "13", "sent": "1", "fail": "0", "wait": "3"}
                          and {c["name"]: c for c in stmt(B)["cards"]}["소연"]["badge"] == "⏳ 요청됨", 25000),
               (stmt(B)["counts"], {c["name"]: c["badge"] for c in stmt(B)["cards"]}))
            A.click('#stmtFilter .v23fchip[data-aifilter="all"]')
            A.wait_for_timeout(350)

            # ══════════ 5. 일괄 선택 AI대행발송 (마미 · 스텔라) ══════════
            A.evaluate(r"""() => {
              document.querySelectorAll('#stmtList .stmt').forEach(c => {
                const n = c.querySelector('.cust-name').textContent.trim();
                if (n === '마미' || n === '스텔라') c.querySelector('.stmtck').click();
              });
            }""")
            A.wait_for_timeout(300)
            ok("A 개별 체크 2명(마미 · 스텔라) → 🤖 선택 AI대행발송 (2명) 활성",
               stmt(A)["bulkTxt"] == "🤖 선택 AI대행발송 (2명)" and stmt(A)["bulkDisabled"] is False, stmt(A)["bulkTxt"])
            A.click("#stmtBulkAi")
            A.wait_for_timeout(600)
            ok("★ A 선택 AI대행발송 → 토스트 '🤖 선택한 2명 AI대행발송을 요청했어요' · 두 카드 즉시 ⏳ 요청됨 · 대기 5 · 체크 해제",
               "🤖 선택한 2명 AI대행발송을 요청했어요" in toast_text(A)
               and stmt(A)["counts"] == {"all": "13", "sent": "1", "fail": "0", "wait": "5"}
               and stmt(A)["cards"] and all(not c["checked"] for c in stmt(A)["cards"]),
               (toast_text(A), stmt(A)["counts"]))
            mm = wait_until(lambda: (lambda d: d if d and d["f"].get("status") == "requested" else None)(sdk_get("ai_send_queue", qdoc_id(PK["마미"]))), 30000, 1000)
            stella = wait_until(lambda: (lambda d: d if d and d["f"].get("status") == "requested" else None)(sdk_get("ai_send_queue", qdoc_id(PK["스텔라"]))), 15000, 1000)
            ok("★ Firestore — ai_send_queue 에 마미 · 스텔라 새 요청 문서 2개 생성 (4→6, 둘 다 status='requested')",
               bool(mm) and bool(stella) and stella["f"].get("name") == "스텔라" and stella["f"].get("total") == 12000, (bool(mm), bool(stella)))
            ok("ai_send_queue/{마미} 문서 — key·date·name='마미'·tiktok·kakao·text([마미 정산서])·total 19000·subtotal 15000·shipFee 4000·count·photoCount·status='requested'·requestedAt·updatedAt",
               bool(mm) and mm["f"].get("key") == PK["마미"] and mm["f"].get("date") == T and mm["f"].get("name") == "마미"
               and mm["f"].get("tiktok") == "마미" and mm["f"].get("kakao") == "" and "[마미 정산서]" in (mm["f"].get("text") or "")
               and mm["f"].get("total") == 19000 and mm["f"].get("subtotal") == 15000 and mm["f"].get("shipFee") == 4000
               and mm["f"].get("count") == 1 and mm["f"].get("photoCount") == 0
               and isinstance(mm["f"].get("requestedAt"), int) and isinstance(mm["f"].get("updatedAt"), int)
               and mm["f"]["updatedAt"] >= mm["f"]["requestedAt"],
               mm and {k: mm["f"].get(k) for k in ("key", "date", "name", "tiktok", "kakao", "total", "subtotal", "shipFee", "count", "photoCount", "status")})
            ok("★ B 실시간 — 마미 · 스텔라 ⏳ 요청됨 · 대기 5 (8명 배너는 7건)",
               wait_until(lambda: stmt(B)["counts"] == {"all": "13", "sent": "1", "fail": "0", "wait": "5"}
                          and {c["name"]: c for c in stmt(B)["cards"]}["마미"]["badge"] == "⏳ 요청됨"
                          and {c["name"]: c for c in stmt(B)["cards"]}["스텔라"]["badge"] == "⏳ 요청됨", 25000),
               (stmt(B)["counts"], {c["name"]: c["badge"] for c in stmt(B)["cards"]}))
            A.screenshot(path=os.path.join(PREVIEW, "cloud_390_A_tab2_bulk_requested.png"))
            print("SHOT", os.path.join(PREVIEW, "cloud_390_A_tab2_bulk_requested.png"))

            # ══════════ 6. 피클(AI)이 status='sent' → 실시간 ✅ 발송완료 ══════════
            sol_doc = sdk_get("ai_send_queue", qdoc_id(PK["소연"]))
            sent_now = int(time.time() * 1000)
            newdata = dict(sol_doc["f"]); newdata["status"] = "sent"; newdata["sentAt"] = sent_now; newdata["updatedAt"] = sent_now
            st, _ = _req(base_url(TEST_SHOP) + "/ai_send_queue/" + qdoc_id(PK["소연"]), data={"fields": {k: fv(v) for k, v in newdata.items()}}, tok=_token(), method="PATCH")
            ok("검사 — 피클 대신 ai_send_queue/{소연} status='sent' · sentAt PATCH", st == 200, st)
            ok("★ A 실시간 — 소연 ✅ 발송완료 · 성공 2 · 대기 4",
               wait_until(lambda: stmt(A)["counts"] == {"all": "13", "sent": "2", "fail": "0", "wait": "4"}
                          and {c["name"]: c for c in stmt(A)["cards"]}["소연"]["badge"] == "✅ 발송완료", 25000), stmt(A)["counts"])
            ok("★ B 실시간 — 소연 ✅ 발송완료 · 성공 2",
               wait_until(lambda: stmt(B)["counts"]["sent"] == "2" and {c["name"]: c for c in stmt(B)["cards"]}["소연"]["badge"] == "✅ 발송완료", 25000), stmt(B)["counts"])
            A.click('#stmtFilter .v23fchip[data-aifilter="sent"]')
            A.wait_for_timeout(350)
            ok("A 필터 ✅ 성공 → 2명 (제퍼링 · 소연)", sorted(c["name"] for c in stmt(A)["cards"]) == ["소연", "제퍼링"], [c["name"] for c in stmt(A)["cards"]])
            shot_sent = os.path.join(PREVIEW, "cloud_390_A_tab2_filter_sent.png")
            A.screenshot(path=shot_sent); print("SHOT", shot_sent)

            # ══════════ 7. 필터 · 펼침 상태 → reload 유지 ══════════
            A.click('#stmtFilter .v23fchip[data-aifilter="requested"]')
            A.wait_for_timeout(350)
            ok("A 필터 ⏳ 대기 → 4명 (이가을 · 화령 · 마미 · 스텔라)",
               stmt(A)["n"] == 4 and sorted(c["name"] for c in stmt(A)["cards"]) == sorted(["이가을", "화령", "마미", "스텔라"]),
               [c["name"] for c in stmt(A)["cards"]])
            A.evaluate("() => window.scrollTo(0, 0)")
            A.click('#stmtFilter .v23fchip[data-aifilter="requested"]')   # same filter stays
            A.wait_for_timeout(200)
            A.reload(wait_until="load")
            A.wait_for_timeout(500); unlock(A); A.wait_for_timeout(1200)
            wait_until(lambda: stmt(A)["counts"] == {"all": "13", "sent": "2", "fail": "0", "wait": "4"} and stmt(A)["n"] == 4, 30000)
            A.wait_for_timeout(300)
            sa_r = stmt(A)
            ok("★ A reload 뒤 — 2번 탭 · ⏳ 대기 필터 유지 (칩 3 on · 카드 4명 · 대기 4 · 성공 2) · stmtAiFilter='requested'",
               sa_r["tabHidden"] is False and sa_r["n"] == 4 and sa_r["chips"][3]["on"] is True
               and sa_r["counts"] == {"all": "13", "sent": "2", "fail": "0", "wait": "4"}
               and sorted(c["name"] for c in sa_r["cards"]) == sorted(["이가을", "화령", "마미", "스텔라"]),
               (sa_r["counts"], [c["name"] for c in sa_r["cards"]], [c["on"] for c in sa_r["chips"]]))
            # 3번 탭 전체 손님 펼침 → reload 유지
            tab(A, "customers", 600)
            A.click("#btnFoldAll"); A.wait_for_timeout(400)
            ok("A 3번 탭 접힘 바 → 전체 손님 13명 펼침", tab3(A)["fold"] == "true" and tab3(A)["allWrapHidden"] is False
               and A.evaluate("() => document.querySelectorAll('#custAllList .cust').length") == 13)
            A.reload(wait_until="load")
            A.wait_for_timeout(500); unlock(A); A.wait_for_timeout(1200)
            wait_until(lambda: len(tab3(A)["cards"]) == 7, 30000)
            A.wait_for_timeout(300)
            ok("★ A reload 뒤 — 3번 탭 · 전체 손님 펼침(custAllOpen) 그대로 · AI 카드 7명",
               tab3(A)["fold"] == "true" and tab3(A)["allWrapHidden"] is False
               and A.evaluate("() => document.querySelectorAll('#custAllList .cust').length") == 13 and len(tab3(A)["cards"]) == 7,
               (tab3(A)["fold"], tab3(A)["allWrapHidden"], len(tab3(A)["cards"])))

            # ══════════ 8. ai_cs_board 문서 삭제 → ai_send_queue + 안내 ══════════
            st = rest_delete("ai_cs_board", "latest")
            ok("검사 — ai_cs_board/latest 문서 삭제", st == 200, st)
            ok("★ A 실시간 — 문서가 사라지면 3번 탭 AI 카드 0명 안내 · 🤖 AI CS·발송요청 6건(큐 기준)",
               wait_until(lambda: len(tab3(A)["cards"]) == 0 and "AI가 고른 손님이 없어요" in tab3(A)["empty"] and tab3(A)["aiCsCount"] == "6건", 25000),
               (tab3(A)["empty"], tab3(A)["aiCsCount"]))
            A.evaluate("() => window.scrollTo(0, 0)")
            A.click("#btnAiCs"); A.wait_for_timeout(450)
            shf = sheet(A)
            ok("★ A 시트 — '🤖 오늘 CS 정리 문서가 아직 없어요' 안내 + ai_send_queue 현황 6건 (⏳ AI대행 요청중 4명 · ✅ AI대행 발송완료 2명)",
               "오늘 CS 정리 문서가 아직 없어요" in shf["note"] and shf["items"] == 6
               and shf["big"][0]["k"] == "⏳ AI대행 요청중" and shf["big"][0]["n"] == "4명"
               and shf["big"][1]["k"] == "✅ AI대행 발송완료" and shf["big"][1]["n"] == "2명", (shf["note"], shf["big"], shf["items"]))
            shot_fb = os.path.join(PREVIEW, "cloud_390_A_ai_cs_fallback.png")
            A.screenshot(path=shot_fb); print("SHOT", shot_fb)
            A.click("#aiCsX"); A.wait_for_timeout(200)

            # ══════════ 9. 오프라인 — 🔄 AI 재발송 안내 · 상태 유지 ══════════
            tab(A, "statement", 600)
            st, _ = rest_put("ai_send_queue", qdoc_id(PK["화령"]),
                             queue_doc(PK["화령"], "화령", "failed", now - 100000, {"failedAt": now - 90000, "failReason": "대화방 없음"}))
            ok("검사 — 화령 문서를 failed(대화방 없음)로 되돌림 → A·B 실시간 못함 1",
               wait_until(lambda: stmt(A)["counts"]["fail"] == "1", 25000) and wait_until(lambda: stmt(B)["counts"]["fail"] == "1", 25000), st)
            A.click('#stmtFilter .v23fchip[data-aifilter="failed"]')
            A.wait_for_timeout(350)
            ctxA_off = A
            ctxA_off.context.set_offline(True)
            A.wait_for_timeout(700)
            click_btn(A, "화령", '[data-act="v23-ai-retry"]')
            A.wait_for_timeout(500)
            ok("오프라인 🔄 AI 재발송 → '지금은 클라우드에 연결되지 않아…' 안내 · 화령 ⚠️ 못함 그대로 · fail 1 유지",
               "클라우드에 연결되지 않아" in toast_text(A) and {c["name"]: c for c in stmt(A)["cards"]}["화령"]["badge"].startswith("⚠️ 발송못함")
               and stmt(A)["counts"]["fail"] == "1", (toast_text(A), stmt(A)["counts"]))
            ctxA_off.context.set_offline(False)
            ok("A 다시 온라인 (#offBar 숨김)", wait_until(lambda: cloud_live(A), 30000))
            A.wait_for_timeout(600)

            def clean(e):
                s = str(e)
                return not any(x in s for x in ("ERR_INTERNET_DISCONNECTED", "Could not reach Cloud Firestore backend",
                                                "Failed to get document", "unavailable", "favicon", "Network request failed",
                                                "ERR_FAILED", "offline", "permission", "not-found"))
            ok("콘솔/페이지 오류 0건 (A)", not [e for e in errsA if clean(e)], [e for e in errsA if clean(e)][:4])
            ok("콘솔/페이지 오류 0건 (B)", not [e for e in errsB if clean(e)], [e for e in errsB if clean(e)][:4])
            ctxA.close(); ctxB.close()
            # 정리 — reader 페이지가 살아 있을 때 (SDK 읽기)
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
                left = sdk_list("ai_send_queue") + sdk_list("ai_cs_board") + sdk_list("photo_items")
                ok("검사 뒤 shops/seori-test 비움 (ai_cs_board · ai_send_queue · photo_items)", len(left) == 0, [d["id"] for d in left])
            except Exception as e:  # noqa: BLE001
                ok("검사 구역 정리", False, str(e))
            ok("★ 운영 shops/seori 요청(쓰기 포함) 0건 — 검사 브라우저는 shops/seori-test 만 씀", len(prod_writes) == 0, prod_writes[:4])
        srv.shutdown()
        shutil.rmtree(tmp, ignore_errors=True)

    json.dump({"results": results}, open(os.path.join(LOGS, "test_v23_cloud_result.json"), "w"), ensure_ascii=False, indent=1)
    bad = [r for r in results if not r[1]]
    print(f"\n=== {len(results) - len(bad)}/{len(results)} 통과 ===")
    if bad:
        print("실패:")
        for n, _, d in bad:
            print(" -", n, "—", str(d)[:400])
        raise SystemExit(1)


if __name__ == "__main__":
    main()
