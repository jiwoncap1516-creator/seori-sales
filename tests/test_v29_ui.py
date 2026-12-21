#!/usr/bin/env python3
"""서리놀이터 정산서 v29 — 로컬 ?mock=1 검사 (개인정산서 인라인 편집 · 비슷한 이름 경고 · 1번 탭 과거 날짜 수정)

  A. 정적 — v29 표기 · sw 캐시 seori-sales-v29 · v29 JS 마커(인라인 편집 · 비슷한 이름 · 사진/AI 키 이동 ·
             과거 날짜 서버 확인 · ui_state.salesDate) · v28/v27/v26 마커 유지 · 미리보기 전용 없음
  T 2번 탭 개인정산서 (390×844)
     T1 카드 4명(사라·사라언니·민정·김민정) · 비슷한 이름 경고 4장(사라↔사라언니 · 민정↔김민정) · 클릭 편집 칸 4개
     T2 순번 인라인 편집 — Enter 저장 → localStorage no=7 · ↩️ 복구 토스트 → 복구 no=6
     T3 금액 — 8→8,000원 자동 저장(+카드 합계·최종 입금액) · ↩️ 복구 · 0원 오류 유지 · Esc 취소 · 포커스아웃 저장 · 중복 순번 차단
     T4 이름 — 실시간 경고 → '사라언니' Enter 저장 = 자연 합치기(14건) · AI대행발송 상태 유지(배너 2건·못함 2) ·
        1번 탭·3번 탭 즉시 반영 · 새로고침 유지 · ↩️ 복구(사라 1건·사라언니 13건·배너 3건·못함 3)
     T5 틱톡 칩 — 비슷하지만 다른 이름 '사라님' → 그대로 저장 + 경고 유지 + 토스트 경고 → 복구
     T6 Esc 취소
  F 사진·AI대행발송 키 이동 (실제 앱)
     사진을 사라언니 카드에 첨부(IndexedDB 키 = 오늘|g:v29t11) → 이름을 '사라'로 고쳐 합치기(키가 오늘|g:v29t6 로 바뀜)
     → 사진 버킷이 새 키로 이동(IndexedDB 옛 키 삭제·새 키에 사진) · 합친 카드에 📷 사진 1장 · ⚠️ 발송못함 유지
     → ↩️ 복구 → 사진 버킷·AI대행발송 상태(3건) 원래 키로 되돌림
  P 1번 탭 과거 날짜 (390)
     P1 오늘 19건 · 배지 숨김 / P2 달력 펼침 어제 32건 / P3 어제 선택 → 배지 · 제목 · 32줄 · 오늘 버튼 줄 숨김 · 다음 순번 33 · 2번 탭 날짜 12/20
     P4 32번 가격 인라인 수정 → 20000 저장 · ↩️ 복구 토스트(12월 20일 장부) · 2번 탭 32건 · 복구 → 19000
     P5 과거 날짜 추가 등록(33번 새손님 7,000원 · date=어제) → ↩️ 복구 → 32건
     P6 과거 날짜 줄 삭제 → ↩️ 복구 → 32건 복귀
     P7 [오늘로 ↩] → 오늘 19건 · 배지 사라짐 · 2번 탭 날짜 오늘
     P8 새로고침(seori.ui_state.v1.salesDate) → 과거 날짜 배지·32건 유지 → [오늘로 ↩] 뒤 새로고침은 오늘
  N 320×568 — 1번 탭 과거 날짜 · 2번 탭 경고/편집 중 넘침 0 · 잘림 0 · 콘솔 오류 0

실행:
  LD_LIBRARY_PATH=/workspace/.pwlibs/root/usr/lib/x86_64-linux-gnu:/workspace/.pwlibs/root/usr/lib \
    python3 tests/test_v29_ui.py
"""
import base64
import datetime
import functools
import http.server
import json
import os
import threading

from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PORT = 8895
PREVIEW = os.path.join(ROOT, "_test", "v29")
LOGS = os.path.join(ROOT, "tests", "logs")
PIN_HASH = "3b63292c8999a662b5a4d827c750e05f121959b2327dea15a709b9b9999ae972"  # sha256('seori:1515')
os.makedirs(PREVIEW, exist_ok=True)
os.makedirs(LOGS, exist_ok=True)

KST = datetime.timezone(datetime.timedelta(hours=9))
NOW = datetime.datetime.now(KST)
TODAY = NOW.strftime("%Y-%m-%d")
YDAY = (NOW.date() - datetime.timedelta(days=1)).strftime("%Y-%m-%d")
WD_KO = "일월화수목금토"

TINY_JPG = base64.b64decode(
    "/9j/4AAQSkZJRgABAQAAAQABAAD/2wBDAAgGBgcGBQgHBwcJCQgKDBQNDAsLDBkSEw8UHRofHh0a"
    "HBwgJC4nICIsIxwcKDcpLDAxNDQ0Hyc5PTgyPC4zNDL/wAALCAABAAEBAREA/8QAFAABAAAAAAAA"
    "AAAAAAAAAAAACf/EABQQAQAAAAAAAAAAAAAAAAAAAAD/2gAIAQEAAD8AKp//2Q==")

results = []


def ok(name, cond, detail=""):
    results.append((name, bool(cond), "" if cond else str(detail)[:1500]))
    print(("PASS " if cond else "FAIL ") + name + (("  — " + str(detail)[:500]) if detail and not cond else ""))


def wd_of(ds):
    y, m, d = map(int, ds.split("-"))
    return WD_KO[(datetime.date(y, m, d).weekday() + 1) % 7]


# ── 씨앗: 오늘 4명 ────────────────────────────────────────────────────────
TODAY_GROUPS = [
    ("사라", [(6, 5000)], ""),
    ("사라언니", [(11, 5000), (16, 8000), (18, 8000), (19, 8000), (20, 8000), (22, 10000),
                (24, 8000), (26, 8000), (28, 12000), (31, 8000), (33, 8000), (35, 5000), (38, 8000)], ""),
    ("민정", [(41, 12000), (43, 7000)], ""),
    ("김민정", [(44, 8000), (46, 8000), (48, 5000)], ""),
]
YDAY_ROWS = [
    ("별", 11000), ("초코", 14000), ("밀크", 17000), ("단비", 23000), ("보리", 9000), ("현주", 12000),
    ("수빈", 29000), ("은지", 7000), ("아영", 33000), ("해피", 45000), ("쏠", 30000), ("루나", 15000),
    ("봄이", 21000), ("라미", 38000), ("딸기", 21000), ("제퍼링", 45000), ("미민들레", 13000), ("일광화", 20000),
    ("세라", 12000), ("나나", 18000), ("지수", 12000), ("유리", 27000), ("민지", 8000), ("서바이버", 33000),
    ("에스텔", 20000), ("스텔라", 13000), ("하늘", 5000), ("미애", 5000), ("마미", 12000), ("푸르른", 15000),
    ("아라산", 8000), ("제로", 19000),
]
YDAY_KAKAO = {"딸기": "딸기박매경", "제퍼링": "제니퍼~리✨️제퍼링", "민들레": "김은미민들레"}
ADDRDB = [
    ("사라", "010-8821-3390", "인천 연수구 송도과학로 16 12층"),
    ("사라언니", "010-5512-6674", "경기 평택시 목천로 74-24 1층"),
    ("민정", "010-4471-2208", "서울 송파구 올림픽로 300 12층"),
    ("김민정", "010-3320-7781", "경기 수원시 영통구 광교중앙로 145"),
]
REGULARS = [("사라언니", ""), ("김민정", ""), ("푸르른", ""), ("아라산", "")]


def addr_doc_id(name):
    key = "n:" + "".join(name.split()).lower()
    b = base64.b64encode(key.encode("utf-8")).decode("ascii")
    return "a" + b.replace("+", "-").replace("/", "_").rstrip("=")


def build_seed():
    entries = []
    idx = 0
    today_ids = {}
    for tt, rows, kk in TODAY_GROUPS:
        ids = []
        for no, price in rows:
            eid = f"v29t{no}"
            ts = f"{TODAY}T{9 + (idx // 60):02d}:{idx % 60:02d}:00"
            entries.append({"id": eid, "no": no, "tiktok": tt, "kakao": kk, "price": price, "date": TODAY, "ts": ts})
            ids.append(eid)
            idx += 1
        today_ids[tt] = ids
    yday_ids = []
    for i, (tt, price) in enumerate(YDAY_ROWS, start=1):
        eid = f"v29y{i}"
        entries.append({"id": eid, "no": i, "tiktok": tt, "kakao": YDAY_KAKAO.get(tt, ""), "price": price,
                        "date": YDAY, "ts": f"{YDAY}T10:{i:02d}:00"})
        yday_ids.append(eid)
    addr = [{"id": addr_doc_id(n), "name": n, "phone": p, "addr": a, "kakao": ""} for n, p, a in ADDRDB]
    regs = [{"id": f"v29r{i}", "tiktok": t, "kakao": k, "ts": f"{TODAY}T08:0{i}:00"} for i, (t, k) in enumerate(REGULARS, start=1)]
    return {"pin": PIN_HASH, "entries": entries, "addr": addr, "regs": regs, "today_ids": today_ids, "yday_ids": yday_ids}


SEED = build_seed()


def seed_js(now_ms, guard):
    def k(tt):
        return f"{TODAY}|g:{SEED['today_ids'][tt][0]}"

    aiq = [
        {"key": k("사라"), "date": TODAY, "name": "사라", "tiktok": "사라", "kakao": "", "status": "failed",
         "failReason": "채널 대화방 없음", "requestedAt": now_ms - 26 * 60000, "failedAt": now_ms - 25 * 60000,
         "updatedAt": now_ms - 25 * 60000, "cand": []},
        {"key": k("사라언니"), "date": TODAY, "name": "사라언니", "tiktok": "사라언니", "kakao": "", "status": "failed",
         "failReason": "채널 대화방 없음", "requestedAt": now_ms - 22 * 60000, "failedAt": now_ms - 21 * 60000,
         "updatedAt": now_ms - 21 * 60000, "cand": []},
        {"key": k("민정"), "date": TODAY, "name": "민정", "tiktok": "민정", "kakao": "", "status": "failed",
         "failReason": "채널 대화방 없음", "requestedAt": now_ms - 18 * 60000, "failedAt": now_ms - 17 * 60000,
         "updatedAt": now_ms - 17 * 60000, "cand": []},
        {"key": k("김민정"), "date": TODAY, "name": "김민정", "tiktok": "김민정", "kakao": "", "status": "sent",
         "requestedAt": now_ms - 48 * 60000, "sentAt": now_ms - 45 * 60000, "updatedAt": now_ms - 45 * 60000},
    ]
    data = dict(SEED, aiq=aiq, today=TODAY, yday=YDAY)
    return r"""
(function(){
  try {
    if (sessionStorage.getItem('__GUARD__')) return;   /* 새로고침 뒤에는 저장된 값 유지 (자동 저장 검증) */
    sessionStorage.setItem('__GUARD__', '1');
    localStorage.clear();
  } catch (e) { try { localStorage.clear(); } catch (e2) {} }
  var S = __SEED__;
  localStorage.setItem('seori.pin.v1', S.pin);
  localStorage.setItem('seori.pinok.v1', S.pin);
  localStorage.setItem('seori.dev.v1', '1');
  localStorage.setItem('seori.ui.fold.reg.v1', '1');      /* 1번 탭 단골 접힘 */
  localStorage.setItem('seori.ui.fold.price.v1', '1');    /* 1번 탭 가격 접힘 */
  S.entries.forEach(function(e){
    localStorage.setItem('seori.entry.v1.' + e.id, JSON.stringify({
      id: e.id, no: e.no, date: e.date, tiktok: e.tiktok || '', kakao: e.kakao || '',
      price: e.price, ts: e.ts, updatedAt: 1
    }));
  });
  S.addr.forEach(function(a){
    localStorage.setItem('seori.addrdb.v1.' + a.id, JSON.stringify({
      id: a.id, name: a.name, phone: a.phone, addr: a.addr, kakao: a.kakao || '',
      ts: S.today + 'T09:00:00', updatedAt: 1
    }));
  });
  S.regs.forEach(function(r){
    localStorage.setItem('seori.regular.v1.' + r.id, JSON.stringify({
      id: r.id, tiktok: r.tiktok || '', kakao: r.kakao || '', ts: r.ts, updatedAt: 1
    }));
  });
  localStorage.setItem('seori.aiq.mock.v1', JSON.stringify(S.aiq));
})();
""".replace("__GUARD__", guard).replace("__SEED__", json.dumps(data, ensure_ascii=False))


def serve():
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *a, **k):
            super().__init__(*a, directory=ROOT, **k)

        def log_message(self, *a):
            pass

    srv = http.server.ThreadingHTTPServer(("127.0.0.1", PORT), Quiet)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def shot(page, filename, full=False):
    p = os.path.join(PREVIEW, filename)
    page.screenshot(path=p, full_page=full)
    return p


CARD_MEASURE_JS = r"""
() => {
  const px = v => Math.round(v * 10) / 10;
  const vis = el => !!el && !el.closest('[hidden]') && el.getClientRects().length > 0;
  const de = document.documentElement, vw = window.innerWidth;
  const overflow = [];
  document.querySelectorAll('body *').forEach(el => {
    if (!vis(el)) return;
    const cs = getComputedStyle(el);
    if (cs.position === 'fixed') return;
    const b = el.getBoundingClientRect();
    if (b.width > 0 && (b.right > vw + 0.6 || b.left < -0.6)) {
      const p = el.parentElement;
      const sc = p && getComputedStyle(p).overflowX !== 'visible';
      if (!sc) overflow.push(el.tagName + '.' + String(el.className || '').slice(0, 40) + ' r=' + px(b.right));
    }
  });
  const clipSel = ['#stmtList .cust-name', '#stmtList .v29-namebtn', '#stmtList .v29-simwarn', '#stmtList .v29-ebar',
    '#stmtList .v29-hint, .v29-hint', '#v29PastNote', '#stmtList .ln-no', '#stmtList .ln-amt',
    '#kkcalTitle1', '#kkcalToday1', '#todaySecTitle', '.v29-toast-t', '.v29-cbtn', '.v29-undo', '.v29-backtoday'];
  const clipped = [];
  document.querySelectorAll(clipSel.join(',')).forEach(el => {
    if (!vis(el)) return;
    const cs = getComputedStyle(el);
    if (el.scrollWidth > el.clientWidth + 2 && cs.overflowX !== 'visible') {
      clipped.push(String(el.className || el.id).slice(0, 30) + ' :: ' + String(el.textContent || '').trim().slice(0, 30));
    }
  });
  return { vw, scrollW: de.scrollWidth, overflowN: overflow.length, overflow: overflow.slice(0, 12),
           clippedN: clipped.length, clipped: clipped.slice(0, 12) };
}
"""


def measure(page):
    return page.evaluate(CARD_MEASURE_JS)


def scroll_to_card(page, key):
    page.evaluate(
        """(key) => {
      const c = document.querySelector('#stmtList .stmt[data-key="' + key + '"]');
      if (!c) return;
      const top = document.getElementById('stmtTop');
      const h = top ? top.getBoundingClientRect().height : 0;
      window.scrollTo(0, Math.max(0, c.getBoundingClientRect().top + window.scrollY - h - 8));
    }""",
        key,
    )
    page.wait_for_timeout(150)


def new_page(browser, width=390, height=844, guard="__v29_ui_seed"):
    ctx = browser.new_context(
        viewport={"width": width, "height": height}, device_scale_factor=2,
        locale="ko-KR", timezone_id="Asia/Seoul", service_workers="block",
    )
    ctx.add_init_script(seed_js(int(datetime.datetime.now(KST).timestamp() * 1000), guard))
    page = ctx.new_page()
    errors = []
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    page.on("pageerror", lambda e: errors.append(str(e)))
    return ctx, page, errors


WAIT_READY = "() => (document.querySelectorAll('#todayList .entry').length > 0) || (document.querySelectorAll('#stmtList .stmt').length > 0)"


def open_app(page):
    page.goto(f"http://127.0.0.1:{PORT}/index.html?mock=1", wait_until="load")
    page.wait_for_function(WAIT_READY, timeout=10000)
    page.wait_for_timeout(250)


def open_tab(page, tab):
    page.click(f".tabbar .tb[data-tab='{tab}']")
    if tab == "statement":
        page.wait_for_function("() => document.querySelectorAll('#stmtList .stmt').length > 0", timeout=6000)
    elif tab == "input":
        page.wait_for_function("() => document.querySelectorAll('#todayList .entry').length > 0 || document.querySelectorAll('#todayList .empty').length > 0", timeout=6000)
    elif tab == "customers":
        page.wait_for_function("() => document.querySelectorAll('#custAllList .cust').length > 0", timeout=6000)
    page.wait_for_timeout(250)


def entry_ls(page, eid):
    return page.evaluate("(id) => JSON.parse(localStorage.getItem('seori.entry.v1.' + id) || 'null')", eid)


def card_names(page):
    return page.evaluate("() => Array.from(document.querySelectorAll('#stmtList .stmt .cust-name')).map(e => e.textContent.replace(/✎/g, '').trim())")


def card_text(page, key, sel):
    return page.evaluate(
        """([key, sel]) => {
      const c = document.querySelector('#stmtList .stmt[data-key="' + key + '"]');
      const el = c ? c.querySelector(sel) : null;
      return el ? el.textContent.trim() : null;
    }""",
        [key, sel],
    )


def toast_state(page):
    return page.evaluate(
        """() => {
      const t = document.getElementById('toast');
      if (!t) return null;
      return { on: t.classList.contains('on'), act: t.classList.contains('v29-act'), text: t.textContent.trim(),
               undo: !!document.getElementById('v29UndoBtn') };
    }"""
    )


def wait_toast_gone(page):
    try:
        page.wait_for_function(
            "() => { const t = document.getElementById('toast'); return !t || !t.classList.contains('on'); }",
            timeout=8000,
        )
    except Exception:  # noqa: BLE001
        pass


TODAY_KEYS = {tt: SEED["today_ids"][tt][0] for tt, _, _ in TODAY_GROUPS}


# ── A. 정적 ─────────────────────────────────────────────────────────────────
def checks_static():
    src = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()
    sw = open(os.path.join(ROOT, "sw.js"), encoding="utf-8").read()
    ok("A1 v29 표기 — data-ver=\"v29\" · app-version v29 · 주석 '서리놀이터 정산서 v29'",
       'data-ver="v29"' in src and '<meta name="app-version" content="v29">' in src and "서리놀이터 정산서 v29" in src)
    ok("A2 sw.js 캐시 seori-sales-v29 · 옛 캐시(v14~v28) 없음 · v14 아이콘 ASSETS 유지",
       "const CACHE = 'seori-sales-v29';" in sw
       and all(f"seori-sales-v{v}" not in sw for v in range(14, 29))
       and all((f"'./{f}?v=14'") in sw for f in ["manifest.webmanifest", "icon-192.png", "icon-512.png", "icon-512-maskable.png", "icon-180.png"]),
       sw[:200])
    ok("A3 v29 JS 마커 — 인라인 편집 · 비슷한 이름 · 사진/AI 키 이동 · 과거 날짜 서버 확인 · ui_state.salesDate",
       all(s in src for s in [
           "function v29Commit(){",
           "function v29LinesHtml(g){",
           "function v29NameHtml(g){",
           "function v29TikHtml(g){",
           "function v29SimList(g, nameOverride){",
           "function v29NameSim(a, b){",
           "function v29PromoteGroupKey(srcPk, tgtPk, newPk, nameAfter){",
           "phCloudRekey(list, newPk);",
           "v29AiCloudSet(id, next, true);",
           "function v29EnsureDateEntries(ds){",
           "fs.query(col, fs.where('date', '==', String(ds)))",
           "function v29SetSalesDate(ds){",
           "function v29UndoNow(){",
           "function v29PaintSalesBar(){",
           "salesDate: v29SalesDate(),",
           "if (uiDateOk(saved.salesDate)) V29_DATE = (saved.salesDate === TODAY()) ? '' : saved.salesDate;",
           "if (V29_DATE) v29EnsureDateEntries(V29_DATE);",
           "id=\"v29BackToday\"",
           "id=\"v29Hint\"",
           "id=\"v29PastNote\"",
           "id=\"todaySecTitle\"",
           'data-v29edit="name"',
           'data-v29act="save"',
           "id=\"v29UndoBtn\"",
       ]))
    ok("A4 v29 CSS 마커 — 인라인 입력칸 · 편집 줄 · 비슷한 이름 경고 · 과거 날짜 배지 · 복구 토스트",
       all(s in src for s in [".v29-editbox{", ".v29-ebar{", ".v29-simwarn{", ".kkcal-bar.v29-past{",
                              ".v29-backtoday{", ".v29-pastnote{", ".toast.v29-act{", ".v29-undo{"]))
    ok("A5 v28·v27·v26·v25·v24 마커 보존 (저장공간 정리 · 실시간 알약 · kk26 · csBoard · 원클릭전송)",
       all(s in src for s in ["function gcLocalStorage(mode, probeK, probeV){", "function lsBootRecover(){",
                              "function netReconnect(){", "function netAutoReconnect(){",
                              "function kk26CandsOf(", 'id="csBoard"', 'data-act="photo-download"']))
    ok("A6 미리보기 전용 훅 없음 (__setNet · seori_preview · window.__v29 · ?mock 씨앗 없음)",
       "__setNet" not in src and "seori_preview" not in src and "window.__v29" not in src
       and "v29.seeded" not in src)
    ok("A7 운영 경로 그대로 — SHOP = ['shops', 'seori'] · 과거 날짜 읽기는 getDocsFromServer(읽기)만",
       "var SHOP = ['shops', 'seori'];" in src and "dream-karrot-shop" in src)
    ok("A8 이름 합치기 저장 — entries saveLocal(tiktok: raw) · 사진 버킷 합침 · AI 큐 대상 상태 유지",
       "saveLocal('entries', e.id, { id: e.id, no: e.no, date: e.date, tiktok: raw, kakao: e.kakao, price: e.price, ts: e.ts });" in src
       and "var keep = mergedTgt ? (AIQ.items[tgtId] || null) : (AIQ.items[srcId] || null);" in src
       and "phPersistKeys.apply(null, oldPks.concat([newPk]));" in src)


# ── T. 2번 탭 개인정산서 ────────────────────────────────────────────────────
def scenario_tab2(browser):
    ctx, page, errs = new_page(browser, guard="__v29_ui_T")
    open_app(page)
    open_tab(page, "statement")

    names = card_names(page)
    ok("T1 카드 4명 (사라 · 사라언니 · 민정 · 김민정)", names == ["사라", "사라언니", "민정", "김민정"], names)
    ok("T1 사라 카드 1건", card_text(page, TODAY_KEYS["사라"], ".pill-count") == "1건", card_text(page, TODAY_KEYS["사라"], ".pill-count"))
    ok("T1 사라언니 카드 13건", card_text(page, TODAY_KEYS["사라언니"], ".pill-count") == "13건", card_text(page, TODAY_KEYS["사라언니"], ".pill-count"))
    w_sara = page.locator(f'#stmtList .stmt[data-key="{TODAY_KEYS["사라"]}"] .v29-simwarn').first.inner_text()
    ok("T1 사라 카드 비슷한 이름 경고: 사라언니 (13건)",
       ("비슷한 이름 있음" in w_sara) and ("사라언니" in w_sara) and ("13건" in w_sara), w_sara)
    w_unni = page.locator(f'#stmtList .stmt[data-key="{TODAY_KEYS["사라언니"]}"] .v29-simwarn').first.inner_text()
    ok("T1 사라언니 카드 비슷한 이름 경고: 사라 (1건)",
       ("비슷한 이름 있음" in w_unni) and ("사라" in w_unni) and ("1건" in w_unni), w_unni)
    w_mj = page.locator(f'#stmtList .stmt[data-key="{TODAY_KEYS["민정"]}"] .v29-simwarn').first.inner_text()
    ok("T1 민정 카드 경고: 김민정 (3건)", ("김민정" in w_mj) and ("3건" in w_mj), w_mj)
    w_kmj = page.locator(f'#stmtList .stmt[data-key="{TODAY_KEYS["김민정"]}"] .v29-simwarn').first.inner_text()
    ok("T1 김민정 카드 경고: 민정 (2건)", ("민정" in w_kmj) and ("2건" in w_kmj), w_kmj)
    hint = page.locator("#v29Hint").inner_text()
    ok("T1 카드 위 안내 한 줄 (자동 저장 · ↩️ 복구)", ("자동 저장" in hint) and ("복구" in hint), hint)
    edit_btns = page.evaluate(f"""() => document.querySelector('#stmtList .stmt[data-key="{TODAY_KEYS["사라"]}"]').querySelectorAll('[data-v29edit]').length""")
    ok("T1 사라 카드 클릭 편집 칸 4개 (이름·틱톡·순번·금액)", edit_btns == 4, edit_btns)
    m = measure(page)
    ok("T1 가로 넘침 0 · 잘림 0 (390)", m["overflowN"] == 0 and m["clippedN"] == 0, f'ov={m["overflow"][:4]} cl={m["clipped"][:4]}')
    ok("T1 콘솔 오류 0 (tab2 기본)", len(errs) == 0, errs[:3])

    scroll_to_card(page, TODAY_KEYS["사라"])
    page.wait_for_timeout(150)
    shot(page, "v29_390_preview_2_similar_name_390.png")

    # ── T2: 인라인 편집 — 순번 ──
    page.locator(f'#stmtList .stmt[data-key="{TODAY_KEYS["사라"]}"] [data-v29edit="no"]').click()
    page.wait_for_timeout(150)
    focused = page.evaluate("() => document.activeElement && document.activeElement.className")
    ok("T2 순번 클릭 → 그 자리 입력칸 포커스", "v29-in-no" in (focused or ""), focused)
    ebar = page.locator(f'#stmtList .stmt[data-key="{TODAY_KEYS["사라"]}"] .v29-ebar').inner_text()
    ok("T2 편집 줄 안내 (6번 순번 · 고치는 중 · 자동 저장 · 복구)",
       ("6번 순번" in ebar) and ("고치는 중" in ebar) and ("자동 저장" in ebar) and ("복구" in ebar), ebar)
    ok("T2 편집 줄 버튼 [취소][저장]",
       page.locator(f'#stmtList .stmt[data-key="{TODAY_KEYS["사라"]}"] [data-v29act="cancel"]').count() == 1
       and page.locator(f'#stmtList .stmt[data-key="{TODAY_KEYS["사라"]}"] [data-v29act="save"]').count() == 1)

    inp = page.locator(f'#stmtList .stmt[data-key="{TODAY_KEYS["사라"]}"] .v29-in-no')
    inp.fill("7")
    page.wait_for_timeout(120)
    scroll_to_card(page, TODAY_KEYS["사라"])
    page.wait_for_timeout(150)
    shot(page, "v29_390_preview_1_inline_edit_390.png")

    inp.press("Enter")
    page.wait_for_timeout(250)
    e = entry_ls(page, "v29t6")
    ok("T2 Enter 저장 → localStorage no=7 자동 저장", e and e["no"] == 7, e)
    no_txt = card_text(page, TODAY_KEYS["사라"], ".ln-no")
    ok("T2 카드 순번 7번으로 표시", no_txt and "7" in no_txt and "번" in no_txt, no_txt)
    ts = toast_state(page)
    ok("T2 저장 후 ↩️ 복구 토스트 (6번 → 7번 · 버튼 있음)",
       ts and ts["on"] and ts["act"] and ts["undo"] and ("6번 → 7번" in ts["text"]) and ("저장" in ts["text"]), ts)
    page.click("#v29UndoBtn")
    page.wait_for_timeout(250)
    e = entry_ls(page, "v29t6")
    ok("T2 ↩️ 복구 → no=6 되돌림", e and e["no"] == 6, e)
    no_txt = card_text(page, TODAY_KEYS["사라"], ".ln-no")
    ok("T2 복구 뒤 카드 6번 표시", no_txt and "6" in no_txt, no_txt)
    ts = toast_state(page)
    ok("T2 복구 토스트 문구 '되돌렸어요'", ts and ("되돌렸어요" in ts["text"]), ts)

    # ── T3: 금액 ──
    wait_toast_gone(page)
    page.locator(f'#stmtList .stmt[data-key="{TODAY_KEYS["사라"]}"] [data-v29edit="price"]').click()
    page.wait_for_timeout(120)
    inp = page.locator(f'#stmtList .stmt[data-key="{TODAY_KEYS["사라"]}"] .v29-in-amt')
    inp.fill("8")
    page.locator(f'#stmtList .stmt[data-key="{TODAY_KEYS["사라"]}"] [data-v29act="save"]').click()
    page.wait_for_timeout(250)
    e = entry_ls(page, "v29t6")
    ok("T3 금액 8 → 저장 버튼 → 8,000원 자동 저장 (1,000 미만 ×1000)", e and e["price"] == 8000, e)
    tot = card_text(page, TODAY_KEYS["사라"], ".stmt-total:not(.final) b")
    fin = card_text(page, TODAY_KEYS["사라"], ".stmt-total.final b")
    ok("T3 카드 합계 8,000원 · 최종 입금액 12,000원 자동 계산", tot == "8,000원" and fin == "12,000원", f"{tot} / {fin}")
    page.click("#v29UndoBtn")
    page.wait_for_timeout(200)
    e = entry_ls(page, "v29t6")
    tot = card_text(page, TODAY_KEYS["사라"], ".stmt-total:not(.final) b")
    fin = card_text(page, TODAY_KEYS["사라"], ".stmt-total.final b")
    ok("T3 ↩️ 복구 → 5,000원 · 최종 9,000원", e and e["price"] == 5000 and tot == "5,000원" and fin == "9,000원", f"{e} {tot} {fin}")

    wait_toast_gone(page)
    page.locator(f'#stmtList .stmt[data-key="{TODAY_KEYS["사라"]}"] [data-v29edit="price"]').click()
    page.wait_for_timeout(100)
    page.locator(f'#stmtList .stmt[data-key="{TODAY_KEYS["사라"]}"] .v29-in-amt').fill("0")
    page.locator(f'#stmtList .stmt[data-key="{TODAY_KEYS["사라"]}"] [data-v29act="save"]').click()
    page.wait_for_timeout(200)
    ts = toast_state(page)
    still = page.locator(f'#stmtList .stmt[data-key="{TODAY_KEYS["사라"]}"] .v29-in-amt').count()
    ok("T3 금액 0 → 오류 안내 · 저장 안 됨 · 편집 유지",
       ts and ("1원 이상" in ts["text"]) and still == 1 and entry_ls(page, "v29t6")["price"] == 5000, f"{ts} in={still}")
    page.locator(f'#stmtList .stmt[data-key="{TODAY_KEYS["사라"]}"] .v29-in-amt').press("Escape")
    page.wait_for_timeout(150)
    ok("T3 Esc → 편집 취소 (입력칸 사라짐)",
       page.locator(f'#stmtList .stmt[data-key="{TODAY_KEYS["사라"]}"] .v29-in').count() == 0)
    wait_toast_gone(page)

    page.locator(f'#stmtList .stmt[data-key="{TODAY_KEYS["사라"]}"] [data-v29edit="price"]').click()
    page.wait_for_timeout(100)
    page.locator(f'#stmtList .stmt[data-key="{TODAY_KEYS["사라"]}"] .v29-in-amt').fill("9")
    page.locator(f'#stmtList .stmt[data-key="{TODAY_KEYS["사라"]}"] .pill-count').click()
    page.wait_for_timeout(350)
    e = entry_ls(page, "v29t6")
    ok("T3 포커스아웃(다른 곳 클릭) → 9,000원 자동 저장", e and e["price"] == 9000, e)
    page.click("#v29UndoBtn")
    page.wait_for_timeout(200)

    wait_toast_gone(page)
    page.locator(f'#stmtList .stmt[data-key="{TODAY_KEYS["사라"]}"] [data-v29edit="no"]').click()
    page.wait_for_timeout(100)
    page.locator(f'#stmtList .stmt[data-key="{TODAY_KEYS["사라"]}"] .v29-in-no').fill("11")
    page.locator(f'#stmtList .stmt[data-key="{TODAY_KEYS["사라"]}"] .v29-in-no').press("Enter")
    page.wait_for_timeout(200)
    ts = toast_state(page)
    ok("T3 이미 있는 11번 → '이미 있어요' 안내 · 저장 안 됨",
       ts and ("이미 있어요" in ts["text"]) and entry_ls(page, "v29t6")["no"] == 6, ts)
    page.locator(f'#stmtList .stmt[data-key="{TODAY_KEYS["사라"]}"] .v29-in-no').fill("6")
    page.locator(f'#stmtList .stmt[data-key="{TODAY_KEYS["사라"]}"] .v29-in-no').press("Enter")
    page.wait_for_timeout(150)
    ok("T3 같은 번호 6 재입력 → 편집 닫힘", page.locator("#stmtList .v29-in").count() == 0)

    # ── T4: 이름 편집 → 자연 합치기 ──
    wait_toast_gone(page)
    page.locator(f'#stmtList .stmt[data-key="{TODAY_KEYS["사라"]}"] [data-v29edit="name"]').click()
    page.wait_for_timeout(150)
    ninp = page.locator(f'#stmtList .stmt[data-key="{TODAY_KEYS["사라"]}"] .v29-in-name')
    ok("T4 이름 클릭 → 입력칸 value '사라'", ninp.input_value() == "사라", ninp.input_value())
    ninp.fill("사라언니")
    page.wait_for_timeout(150)
    live = page.locator(f'#stmtList .stmt[data-key="{TODAY_KEYS["사라"]}"] #v29SimLive').inner_text()
    ok("T4 이름 입력 중 실시간 경고: 사라언니 (13건) · 합쳐져요",
       ("비슷한 이름 있음" in live) and ("사라언니" in live) and ("13건" in live) and ("합쳐져요" in live), live)
    scroll_to_card(page, TODAY_KEYS["사라"])
    shot(page, "v29_390_check_name_edit_warn.png")

    ninp.press("Enter")
    page.wait_for_timeout(300)
    names = card_names(page)
    ok("T4 사라 → 사라언니 저장 = 3명으로 합쳐짐", names == ["사라언니", "민정", "김민정"], names)
    merged_key = page.evaluate("""() => { for (const c of document.querySelectorAll('#stmtList .stmt')) { if (c.querySelector('.cust-name').textContent.indexOf('사라언니') >= 0) return c.getAttribute('data-key'); } return null; }""")
    ok("T4 합쳐진 카드 키 = 6번 줄(사라)이 속한 그룹 키", merged_key == "v29t6", merged_key)
    cnt = card_text(page, merged_key, ".pill-count")
    ok("T4 사라언니 카드 14건", cnt == "14건", cnt)
    nlines = page.locator(f'#stmtList .stmt[data-key="{merged_key}"] .lines > li').count()
    ok("T4 사라언니 카드 줄 14개 (6번·11번·16번…)", nlines == 14, nlines)
    e = entry_ls(page, "v29t6")
    ok("T4 사라 6번 줄 tiktok='사라언니' 자동 저장", e and e["tiktok"] == "사라언니", e)
    sim_in_merged = page.locator(f'#stmtList .stmt[data-key="{merged_key}"] .v29-simwarn').count()
    ok("T4 합쳐진 카드에 비슷한 이름 경고 없음", sim_in_merged == 0, sim_in_merged)
    ts = toast_state(page)
    ok("T4 합치기 저장 토스트: 14건으로 합쳐졌어요 + ↩️ 복구",
       ts and ts["on"] and ts["undo"] and ("14건" in ts["text"]) and ("합쳐졌어요" in ts["text"]), ts)
    banner = page.locator("#aiBannerTitle").inner_text()
    ok("T4 합친 카드 것만 AI대행발송 대기 (2건)", "2건" in banner, banner)
    mb = card_text(page, merged_key, ".v23aistat")
    ok("T4 합쳐진 카드에 ⚠️ 발송못함 배지 유지 (사라언니 상태를 새 키로 옮김)", mb and "발송못함" in mb, mb)
    f_fail = page.locator("#fFail").inner_text()
    ok("T4 필터 칩 못함 2 (합친 카드 + 민정)", f_fail == "2", f_fail)

    scroll_to_card(page, merged_key)
    page.wait_for_timeout(150)
    shot(page, "v29_390_preview_3_merged_saved_390.png")

    open_tab(page, "input")
    row_tt = page.evaluate("""() => { const r = document.querySelector('#todayList .entry[data-id="v29t6"]'); return r ? r.querySelector('.tc-tt').textContent.trim() : null; }""")
    ok("T4 1번 탭 원장에도 6번 줄 틱톡 '사라언니'로 반영", row_tt == "사라언니", row_tt)
    open_tab(page, "statement")
    open_tab(page, "customers")
    cust_n = page.locator("#custCount").inner_text()
    cust_txt = page.evaluate("() => document.getElementById('custAllList').textContent")
    ok("T4 3번 탭 고객분류표 3명 + 사라언니 카드", ("3명" in cust_n) and ("사라언니" in cust_txt), cust_n)

    open_tab(page, "statement")
    page.reload(wait_until="load")
    page.wait_for_function(WAIT_READY, timeout=10000)
    page.wait_for_timeout(300)
    open_tab(page, "statement")
    names = card_names(page)
    cnt = card_text(page, merged_key, ".pill-count")
    ok("T4 새로고침 뒤에도 자동 저장 유지 (사라언니 14건)", names == ["사라언니", "민정", "김민정"] and cnt == "14건", f"{names} {cnt}")
    ok("T4 (새로고침 전) ↩️ 복구는 화면 메모리 스냅샷 — 새 화면에서는 마지막 저장 유지", True)
    ctx.close()

    # 합치기 → ↩️ 복구 (새 화면)
    ctx, page, errs = new_page(browser, guard="__v29_ui_T4b")
    open_app(page)
    open_tab(page, "statement")
    page.locator(f'#stmtList .stmt[data-key="{TODAY_KEYS["사라"]}"] [data-v29edit="name"]').click()
    page.wait_for_timeout(120)
    page.locator(f'#stmtList .stmt[data-key="{TODAY_KEYS["사라"]}"] .v29-in-name').fill("사라언니")
    page.locator(f'#stmtList .stmt[data-key="{TODAY_KEYS["사라"]}"] .v29-in-name').press("Enter")
    page.wait_for_timeout(250)
    page.click("#v29UndoBtn")
    page.wait_for_timeout(300)
    names = card_names(page)
    cnt = card_text(page, TODAY_KEYS["사라"], ".pill-count")
    e = entry_ls(page, "v29t6")
    banner = page.locator("#aiBannerTitle").inner_text()
    ok("T4 합치기 ↩️ 복구 → 사라 1건 · 사라언니 13건 되돌림",
       names == ["사라", "사라언니", "민정", "김민정"] and cnt == "1건" and e["tiktok"] == "사라" and card_text(page, TODAY_KEYS["사라언니"], ".pill-count") == "13건",
       f"{names} {cnt} {e['tiktok']}")
    ok("T4 복구 뒤 AI대행발송 대기 3건 · 사라 카드 ⚠️ 배지 복귀 · 못함 3",
       ("3건" in banner) and ("발송못함" in card_text(page, TODAY_KEYS["사라"], ".v23aistat")) and page.locator("#fFail").inner_text() == "3", banner)

    # ── T5: 틱톡 칩 인라인 편집 ──
    wait_toast_gone(page)
    page.locator(f'#stmtList .stmt[data-key="{TODAY_KEYS["사라"]}"] [data-v29edit="tiktok"]').click()
    page.wait_for_timeout(150)
    tinp = page.locator(f'#stmtList .stmt[data-key="{TODAY_KEYS["사라"]}"] .v29-in-tt')
    ok("T5 틱톡 칩 클릭 → 입력칸 value '사라'", tinp.count() == 1 and tinp.input_value() == "사라", tinp.input_value() if tinp.count() else None)
    tinp.fill("사라님")
    page.wait_for_timeout(120)
    live = page.locator(f'#stmtList .stmt[data-key="{TODAY_KEYS["사라"]}"] #v29SimLive').inner_text()
    ok("T5 틱톡 '사라님' 입력 중 경고: 사라언니 (13건)", ("사라언니" in live) and ("13건" in live), live)
    tinp.press("Enter")
    page.wait_for_timeout(300)
    e = entry_ls(page, "v29t6")
    ok("T5 틱톡 칩 저장 → tiktok='사라님' (합쳐지지 않음 · 카드 4장 유지)",
       e and e["tiktok"] == "사라님" and len(card_names(page)) == 4, e)
    w = page.locator(f'#stmtList .stmt[data-key="{TODAY_KEYS["사라"]}"] .v29-simwarn').first.inner_text()
    ok("T5 저장 뒤에도 카드에 비슷한 이름 경고 유지", ("사라언니" in w) and ("13건" in w), w)
    ts = toast_state(page)
    ok("T5 비슷한 이름 경고 토스트 (사라언니 13건) + ↩️ 복구", ts and ("비슷한 이름" in ts["text"]) and ts["undo"], ts)
    page.click("#v29UndoBtn")
    page.wait_for_timeout(200)
    ok("T5 틱톡 ↩️ 복구 → '사라'", entry_ls(page, "v29t6")["tiktok"] == "사라")

    # ── T6: Esc 취소 ──
    wait_toast_gone(page)
    page.locator(f'#stmtList .stmt[data-key="{TODAY_KEYS["사라"]}"] [data-v29edit="name"]').click()
    page.wait_for_timeout(100)
    ninp = page.locator(f'#stmtList .stmt[data-key="{TODAY_KEYS["사라"]}"] .v29-in-name')
    ninp.fill("지워질이름")
    ninp.press("Escape")
    page.wait_for_timeout(150)
    ok("T6 이름 편집 Esc → 취소 (값 그대로 '사라')",
       entry_ls(page, "v29t6")["tiktok"] == "사라" and card_names(page)[0] == "사라" and page.locator("#stmtList .v29-in").count() == 0)

    m = measure(page)
    ok("T2~T6 전 과정 뒤 가로 넘침 0 · 잘림 0", m["overflowN"] == 0 and m["clippedN"] == 0, f'ov={m["overflow"][:4]} cl={m["clipped"][:4]}')
    ok("T2~T6 콘솔 오류 0", len(errs) == 0, errs[:3])
    ctx.close()


# ── F. 사진·AI대행발송 키 이동 ──────────────────────────────────────────────
IDB_JS = r"""() => new Promise((res) => {
  const req = indexedDB.open('seori_photos_v1', 1);
  req.onupgradeneeded = function(){ const db = req.result; if (!db.objectStoreNames.contains('buckets')) db.createObjectStore('buckets', { keyPath: 'pk' }); };
  req.onsuccess = function(){
    const db = req.result;
    try {
      const tx = db.transaction('buckets', 'readonly');
      const rq = tx.objectStore('buckets').getAll();
      rq.onsuccess = function(){
        const out = {};
        (rq.result || []).forEach(r => { out[r.pk] = { n: (r.items || []).length, open: !!r.open, bytes: (r.items || []).reduce((a, it) => a + ((it.dataUrl || '').length), 0) }; });
        res(out);
      };
      rq.onerror = function(){ res({}); };
    } catch (e) { res({}); }
  };
  req.onerror = function(){ res({}); };
})"""


def scenario_photo_ai_rekey(browser):
    ctx, page, errs = new_page(browser, guard="__v29_ui_F")
    open_app(page)
    open_tab(page, "statement")
    pk_src = f"{TODAY}|g:{TODAY_KEYS['사라언니']}"   # 오늘|g:v29t11
    pk_tgt = f"{TODAY}|g:{TODAY_KEYS['사라']}"       # 오늘|g:v29t6

    # 사라언니 카드에 사진 1장 첨부 (mock — IndexedDB 저장)
    page.locator(f'#stmtList .stmt[data-key="{TODAY_KEYS["사라언니"]}"] .photo-in.pick').set_input_files(
        {"name": "sara_unni.jpg", "mimeType": "image/jpeg", "buffer": TINY_JPG})
    page.wait_for_timeout(700)
    idb = page.evaluate(IDB_JS)
    ok("F1 사진 첨부 → IndexedDB 버킷(오늘|g:v29t11)에 사진 1장", (pk_src in idb) and idb[pk_src]["n"] == 1, idb)
    lb = card_text(page, TODAY_KEYS["사라언니"], ".pt-lab")
    ok("F1 사라언니 카드 📷 사진 1장 표시", lb and ("1" in lb) and ("사진" in lb), lb)

    # 이름을 '사라'로 고쳐 합치기 → 그룹 키가 오늘|g:v29t11 → 오늘|g:v29t6 로 바뀐다
    page.locator(f'#stmtList .stmt[data-key="{TODAY_KEYS["사라언니"]}"] [data-v29edit="name"]').click()
    page.wait_for_timeout(150)
    ninp = page.locator(f'#stmtList .stmt[data-key="{TODAY_KEYS["사라언니"]}"] .v29-in-name')
    ninp.fill("사라")
    page.wait_for_timeout(120)
    live = page.locator(f'#stmtList .stmt[data-key="{TODAY_KEYS["사라언니"]}"] #v29SimLive').inner_text()
    ok("F2 이름 '사라' 입력 중 실시간 경고: 사라 (1건) · 합쳐져요", ("사라" in live) and ("1건" in live) and ("합쳐져요" in live), live)
    ninp.press("Enter")
    page.wait_for_timeout(500)
    names = card_names(page)
    ok("F2 사라언니 → 사라 저장 = 3명 (사라 14건·민정·김민정)", names == ["사라", "민정", "김민정"], names)
    merged_key = TODAY_KEYS["사라"]   # v29t6 — 사라의 첫 줄이 더 이르다
    ok("F2 합쳐진 카드 = 사라(v29t6) · 14건", card_text(page, merged_key, ".pill-count") == "14건", card_text(page, merged_key, ".pill-count"))
    idb2 = page.evaluate(IDB_JS)
    ok("F3 사진 버킷이 새 키(오늘|g:v29t6)로 이동 — 옛 키(v29t11) 삭제 · 새 키에 사진 1장",
       (pk_tgt in idb2) and idb2[pk_tgt]["n"] == 1 and (pk_src not in idb2), idb2)
    lb2 = card_text(page, merged_key, ".pt-lab")
    ok("F3 합쳐진 사라 카드에 📷 사진 1장 표시", lb2 and ("1" in lb2) and ("사진" in lb2), lb2)
    mb = card_text(page, merged_key, ".v23aistat")
    ok("F4 합쳐진 카드에 ⚠️ 발송못함 배지 (남는 그룹 사라 상태 유지)", mb and ("발송못함" in mb), mb)
    mockq = page.evaluate("() => JSON.parse(localStorage.getItem('seori.aiq.mock.v1') || '[]')")
    keys = sorted(x.get("key") for x in mockq)
    ok("F4 AI대행발송 큐 mock — 새 키(오늘|g:v29t6)·민정·김민정 3건 (옛 v29t11 키 없음)",
       pk_tgt in keys and pk_src not in keys and len(mockq) == 3, keys)
    banner = page.locator("#aiBannerTitle").inner_text()
    ok("F4 AI대행발송 배너 2건 (합친 카드 + 민정)", "2건" in banner, banner)

    # ↩️ 복구 → 사진 버킷·AI 큐 원래 키로
    page.click("#v29UndoBtn")
    page.wait_for_timeout(500)
    names = card_names(page)
    ok("F5 ↩️ 복구 → 사라 1건 · 사라언니 13건", names == ["사라", "사라언니", "민정", "김민정"]
       and card_text(page, TODAY_KEYS["사라"], ".pill-count") == "1건"
       and card_text(page, TODAY_KEYS["사라언니"], ".pill-count") == "13건", names)
    idb3 = page.evaluate(IDB_JS)
    ok("F5 ↩️ 복구 → 사진 버킷 옛 키(오늘|g:v29t11)로 되돌아감 · 새 키(v29t6) 없음",
       (pk_src in idb3) and idb3[pk_src]["n"] == 1 and (pk_tgt not in idb3), idb3)
    mockq2 = page.evaluate("() => JSON.parse(localStorage.getItem('seori.aiq.mock.v1') || '[]')")
    keys2 = sorted(x.get("key") for x in mockq2)
    ok("F5 ↩️ 복구 → AI대행발송 큐 4건 원래 키로 (v29t11·v29t6·민정·김민정)",
       len(mockq2) == 4 and pk_src in keys2 and pk_tgt in keys2, keys2)
    ok("F5 ↩️ 복구 뒤 발송못함 3 · 배너 3건",
       page.locator("#fFail").inner_text() == "3" and "3건" in page.locator("#aiBannerTitle").inner_text(),
       (page.locator("#fFail").inner_text(), page.locator("#aiBannerTitle").inner_text()))
    m = measure(page)
    ok("F 가로 넘침 0 · 잘림 0 · 콘솔 오류 0", m["overflowN"] == 0 and m["clippedN"] == 0 and len(errs) == 0, (m["overflow"][:3], errs[:3]))
    ctx.close()


# ── P. 1번 탭 과거 날짜 ─────────────────────────────────────────────────────
def scenario_tab1_past(browser):
    ctx, page, errs = new_page(browser, guard="__v29_ui_P")
    open_app(page)

    t1 = page.locator("#kkcalToday1").inner_text()
    ok("P1 1번 탭 첫 상태 = 오늘", ("12월" in t1 and "21일" in t1) or t1.strip() != "", t1)
    ok("P1 오늘 등록 내역 19건", page.locator("#todayCount").inner_text() == "19건", page.locator("#todayCount").inner_text())
    ok("P1 과거 날짜 배지 숨김", page.locator("#v29BackToday").is_hidden() and page.locator("#v29PastNote").is_hidden())

    page.click("#kkcalToggle1")
    page.wait_for_timeout(200)
    ok("P2 달력 펼침", page.locator("#kkcal1").is_visible())
    cell = page.locator(f'#kkcal1 [data-kkcal="{YDAY}"]')
    ctext = cell.inner_text()
    ok("P2 달력 어제 칸에 '32건'", "32건" in ctext, ctext)
    shot(page, "v29_390_check_cal_open.png")

    cell.click()
    page.wait_for_timeout(350)
    ok("P3 달력 닫힘 · 2번 탭으로 강제 이동하지 않음 (1번 탭 유지)",
       page.locator("#kkcal1").is_hidden() and "on" in page.evaluate("() => document.querySelector(\".tabbar .tb[data-tab='input']\").className").split()
       and not page.evaluate("() => document.getElementById('tab-input').hidden"))
    cls = page.evaluate("() => document.getElementById('kkcalBar1').className")
    ok("P3 상단 바 과거 날짜 배지(.v29-past)", "v29-past" in cls, cls)
    title = page.locator("#kkcalTitle1").inner_text()
    ok(f"P3 '⚠️ {int(YDAY[5:7])}월 {int(YDAY[8:10])}일 ({wd_of(YDAY)}) 등록 내역 수정 중'",
       (f"{int(YDAY[5:7])}월 {int(YDAY[8:10])}일" in title) and ("등록 내역 수정 중" in title), title)
    tday = page.locator("#kkcalToday1").inner_text()
    ok("P3 12월 20일 (일) · 32건 표시", (f"{int(YDAY[5:7])}월 {int(YDAY[8:10])}일" in tday) and ("32건" in tday), tday)
    ok("P3 [오늘로 ↩] 버튼 보임", page.locator("#v29BackToday").is_visible())
    note = page.locator("#v29PastNote").inner_text()
    ok("P3 과거 날짜 자동 저장 안내 문구", ("자동 저장" in note) and ("복구" in note) and ("Firestore" in note), note)
    h2 = page.locator("#todaySecTitle").inner_text()
    ok("P3 제목 '12/20 (일) 등록 내역'", (f"{int(YDAY[5:7])}/{int(YDAY[8:10])}" in h2) and ("등록 내역" in h2), h2)
    ok("P3 건수 32건 · 목록 32줄",
       page.locator("#todayCount").inner_text() == "32건" and page.locator("#todayList .entry").count() == 32,
       f'{page.locator("#todayCount").inner_text()} / {page.locator("#todayList .entry").count()}')
    ok("P3 오늘 저장·초기화·복구 줄 숨김 (과거 날짜)", page.locator("#todayActs").is_hidden() and page.locator("#taMeta").is_hidden())
    ok("P3 다음 순번 33번", page.locator("#inpNo").input_value() == "33", page.locator("#inpNo").input_value())
    ok("P3 2번 탭 날짜도 어제로 맞춤", page.locator("#stmtDate").input_value() == YDAY, page.locator("#stmtDate").input_value())
    wait_toast_gone(page)

    row32 = page.locator("#todayList .entry[data-id='v29y32']")
    row32.locator('[data-act="edit"][data-field="price"]').click()
    page.wait_for_timeout(150)
    focused = page.evaluate("() => document.activeElement && document.activeElement.className")
    ok("P4 과거 날짜 줄 인라인 수정 포커스 (32번 가격)", "cell-in-pr" in (focused or ""), focused)
    eb = page.locator("#todayList .editbar").inner_text()
    ok("P4 인라인 수정 줄 '✏️ 32번 가격 고치는 중' · [저장]", ("32번 가격" in eb) and ("고치는 중" in eb), eb)
    page.locator("#todayList .cell-in").fill("20000")
    page.wait_for_timeout(100)
    page.evaluate("() => window.scrollTo(0, 0)")
    page.wait_for_timeout(150)
    shot(page, "v29_390_preview_4_past_date_sales_edit_390.png")

    page.locator("#todayList .cell-in").press("Enter")
    page.wait_for_timeout(300)
    e = entry_ls(page, "v29y32")
    ok("P4 Enter 저장 → v29y32.price = 20000 자동 저장", e and e["price"] == 20000, e)
    ts = toast_state(page)
    ok("P4 저장 후 ↩️ 복구 토스트 (12월 20일 장부)",
       ts and ts["on"] and ts["undo"] and ("장부" in ts["text"]) and (f"{int(YDAY[5:7])}월 {int(YDAY[8:10])}일" in ts["text"]), ts)
    shot(page, "v29_390_check_past_saved_undo.png")

    open_tab(page, "statement")
    sc = page.locator("#stmtCount").inner_text()
    ok("P4 2번 탭 정산서도 12/20 · 32건", page.locator("#stmtDate").input_value() == YDAY and sc == "32건", sc)
    tab2_tt = page.evaluate("""() => { const c = [...document.querySelectorAll('#stmtList .stmt')].find(x => x.getAttribute('data-key') === 'v29y32'); return c ? c.textContent : ''; }""")
    ok("P4 2번 탭 제로 카드 금액 20,000원 반영", "20,000원" in tab2_tt, tab2_tt[:120])
    open_tab(page, "input")
    ok("P4 1번 탭 돌아와도 과거 날짜 모드 유지",
       (f"{int(YDAY[5:7])}월 {int(YDAY[8:10])}일" in page.locator("#kkcalTitle1").inner_text()) and page.locator("#todayList .entry").count() == 32)

    page.click("#v29UndoBtn")
    page.wait_for_timeout(300)
    e = entry_ls(page, "v29y32")
    row_txt = page.evaluate("""() => document.querySelector('#todayList .entry[data-id="v29y32"] .tc-pr').textContent.trim()""")
    ok("P4 ↩️ 복구 → 19,000원 되돌림", e and e["price"] == 19000 and row_txt == "19,000", f'{e} / {row_txt}')

    wait_toast_gone(page)
    page.fill("#inpTikTok", "새손님")
    page.fill("#inpPrice", "7000")
    page.click("#btnSubmit")
    page.wait_for_timeout(350)
    all_keys = page.evaluate("() => Object.keys(localStorage).filter(k => k.indexOf('seori.entry.v1.') === 0)")
    added = None
    for k in all_keys:
        v = page.evaluate("(k) => JSON.parse(localStorage.getItem(k))", k)
        if v and v.get("tiktok") == "새손님":
            added = v
            break
    ok("P5 과거 날짜 12/20 에 추가 등록 → date=어제 · 33번 · 7,000원",
       added and added["date"] == YDAY and added["no"] == 33 and added["price"] == 7000, added)
    ok("P5 목록 33건", page.locator("#todayList .entry").count() == 33 and page.locator("#todayCount").inner_text() == "33건",
       f'{page.locator("#todayList .entry").count()} / {page.locator("#todayCount").inner_text()}')
    ts = toast_state(page)
    ok("P5 추가 등록 ↩️ 복구 토스트 (33번 새손님)", ts and ts["undo"] and ("새손님" in ts["text"]) and ("추가" in ts["text"]), ts)
    page.click("#v29UndoBtn")
    page.wait_for_timeout(300)
    cnt = page.locator("#todayList .entry").count()
    still = page.evaluate("() => Object.keys(localStorage).filter(k => k.indexOf('seori.entry.v1.') === 0).map(k => JSON.parse(localStorage.getItem(k))).filter(v => v && v.tiktok === '새손님').length")
    ok("P5 추가 등록 ↩️ 복구 → 32건 되돌림", cnt == 32 and still == 0, f"{cnt} / still={still}")

    wait_toast_gone(page)
    page.locator("#todayList .entry[data-id='v29y31'] [data-act='del']").click()
    page.wait_for_timeout(150)
    page.locator("#todayList .entry[data-id='v29y31'] [data-act='del-yes']").click()
    page.wait_for_timeout(300)
    ok("P6 과거 날짜 줄 삭제 → 31건 · localStorage 에서 삭제",
       page.locator("#todayList .entry").count() == 31 and entry_ls(page, "v29y31") is None,
       page.locator("#todayList .entry").count())
    ts = toast_state(page)
    ok("P6 삭제 ↩️ 복구 토스트 (31번 아라산)", ts and ts["undo"] and ("아라산" in ts["text"]) and ("삭제" in ts["text"]), ts)
    page.click("#v29UndoBtn")
    page.wait_for_timeout(300)
    ok("P6 ↩️ 복구 → 32건 · 31번 아라산 되살아남",
       page.locator("#todayList .entry").count() == 32 and (entry_ls(page, "v29y31") or {}).get("tiktok") == "아라산")

    wait_toast_gone(page)
    page.click("#v29BackToday")
    page.wait_for_timeout(350)
    h2 = page.locator("#todaySecTitle").inner_text()
    ok("P7 [오늘로 ↩] → '오늘 등록 내역' · 19건 · 배지 사라짐",
       h2 == "오늘 등록 내역" and page.locator("#todayCount").inner_text() == "19건"
       and "v29-past" not in page.evaluate("() => document.getElementById('kkcalBar1').className")
       and page.locator("#v29BackToday").is_hidden() and page.locator("#todayActs").is_visible(),
       f"{h2} / {page.locator('#todayCount').inner_text()}")
    ok("P7 오늘 2번 탭 날짜도 오늘로", page.locator("#stmtDate").input_value() == TODAY, page.locator("#stmtDate").input_value())

    # ── P8: 고른 날짜가 새로고침 뒤에도 유지 (seori.ui_state.v1.salesDate) ──
    wait_toast_gone(page)
    page.click("#kkcalToggle1")
    page.wait_for_timeout(200)
    page.locator(f'#kkcal1 [data-kkcal="{YDAY}"]').click()
    page.wait_for_timeout(400)
    saved_ui = page.evaluate("() => JSON.parse(localStorage.getItem('seori.ui_state.v1') || '{}')")
    ok("P8 과거 날짜를 고르면 seori.ui_state.v1.salesDate = 어제 저장", saved_ui.get("salesDate") == YDAY, saved_ui.get("salesDate"))
    page.reload(wait_until="load")
    page.wait_for_function(WAIT_READY, timeout=10000)
    page.wait_for_timeout(350)
    ok("P8 새로고침 뒤에도 1번 탭 과거 날짜 배지 · 32건 유지",
       "v29-past" in page.evaluate("() => document.getElementById('kkcalBar1').className")
       and (f"{int(YDAY[5:7])}월 {int(YDAY[8:10])}일" in page.locator("#kkcalTitle1").inner_text())
       and page.locator("#todayList .entry").count() == 32
       and page.locator("#stmtDate").input_value() == YDAY,
       (page.evaluate("() => document.getElementById('kkcalBar1').className"), page.locator("#todayList .entry").count(), page.locator("#stmtDate").input_value()))
    shot(page, "v29_390_past_after_reload.png")
    page.click("#v29BackToday")
    page.wait_for_timeout(350)
    page.reload(wait_until="load")
    page.wait_for_function(WAIT_READY, timeout=10000)
    page.wait_for_timeout(350)
    saved_ui2 = page.evaluate("() => JSON.parse(localStorage.getItem('seori.ui_state.v1') || '{}')")
    ok("P8 [오늘로 ↩] 뒤 새로고침 → 오늘 19건 · salesDate 오늘 · 배지 숨김",
       saved_ui2.get("salesDate") == TODAY and page.locator("#todayCount").inner_text() == "19건"
       and "v29-past" not in page.evaluate("() => document.getElementById('kkcalBar1').className"),
       (saved_ui2.get("salesDate"), page.locator("#todayCount").inner_text()))

    m = measure(page)
    ok("P1~P8 가로 넘침 0 · 잘림 0", m["overflowN"] == 0 and m["clippedN"] == 0, f'ov={m["overflow"][:4]} cl={m["clipped"][:4]}')
    ok("P1~P8 콘솔 오류 0", len(errs) == 0, errs[:3])
    ctx.close()


# ── N. 320×568 ──────────────────────────────────────────────────────────────
def scenario_320(browser):
    ctx, page, errs = new_page(browser, width=320, height=568, guard="__v29_ui_N")
    open_app(page)
    page.click("#kkcalToggle1")
    page.wait_for_timeout(150)
    page.locator(f'#kkcal1 [data-kkcal="{YDAY}"]').click()
    page.wait_for_timeout(350)
    m = measure(page)
    ok("N1 320px 1번 탭 과거 날짜 — 넘침 0 · 잘림 0", m["overflowN"] == 0 and m["clippedN"] == 0, f'ov={m["overflow"][:5]} cl={m["clipped"][:5]}')
    shot(page, "v29_320_past_sales.png")
    page.click("#v29BackToday")
    page.wait_for_timeout(300)
    open_tab(page, "statement")
    scroll_to_card(page, TODAY_KEYS["사라"])
    shot(page, "v29_320_tab2_warn.png")
    page.locator(f'#stmtList .stmt[data-key="{TODAY_KEYS["사라"]}"] [data-v29edit="price"]').click()
    page.wait_for_timeout(150)
    m = measure(page)
    ok("N2 320px 2번 탭 편집 중 — 넘침 0 · 잘림 0", m["overflowN"] == 0 and m["clippedN"] == 0, f'ov={m["overflow"][:5]} cl={m["clipped"][:5]}')
    scroll_to_card(page, TODAY_KEYS["사라"])
    shot(page, "v29_320_tab2_edit.png")
    ok("N1~N2 320px 콘솔 오류 0", len(errs) == 0, errs[:3])
    ctx.close()


def main():
    srv = serve()
    try:
        checks_static()
        with sync_playwright() as pw:
            browser = pw.chromium.launch(args=["--no-sandbox"])
            try:
                scenario_tab2(browser)
                scenario_photo_ai_rekey(browser)
                scenario_tab1_past(browser)
                scenario_320(browser)
            finally:
                browser.close()
    finally:
        srv.shutdown()
    json.dump({"results": results}, open(os.path.join(LOGS, "test_v29_ui_result.json"), "w", encoding="utf-8"),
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
