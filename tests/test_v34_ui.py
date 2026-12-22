#!/usr/bin/env python3
"""서리놀이터 정산서 v34 — 로컬 ?mock=1 검사
(🏷️ 드림 정산식 셀러 UI — 판매 입력 헤더 셀러 알약 · 한 줄 슬림 표 셀러 알약 ·
   행 알약 → #N번부터 끝까지 시트 · (+) / ⚙ 셀러 관리 시트)

  A. 정적 — v34 표기 · sw 캐시 seori-sales-v34 · v33 좁은 셀러 바/행 select/폼 select 제거 ·  새 요소 마커 · v32/v29 기능 마커 유지
  H. 390×844 초기 — 헤더 알약(배우●, 신입) + (+) · 안내줄 · 슬림 표 6열(번호|틱톡|카톡|셀러|가격|관리) · 셀러 알약 열 · 요약 한 줄 + ⚙ 셀러
  S. 셀러 전환(배우 → mini) → 새 판매 등록(mini) → 새로고침 후에도 mini 유지 → 새 판매도 mini
  P. 행(21번) 알약 톡 → 기본 '#21번부터 끝까지 (3건)' → 신입 적용 → 21·22·23 모두 변경 + ↩️ 복구 원복
  O. '이 1줄만' — 21번만 변경 · ↩️ 복구
  G. (+) 셀러 관리 시트 — 추가 · 중복/빈칸 차단 · 삭제(+↩️ 복구 — 배정 판매 미지정 원복) · 날짜 전체 · 미지정만
  M. 매출 탭 🏷️ 셀러별 매출 요약 유지 (셀러 합계 일치)
  R. 320px — 가로 넘침 0 · 헤더 알약 · 알약 시트/관리 시트 · 1280px — 넘침 0 · 시트 폭 560
  E. 콘솔 오류 0 · 운영(실서버) 요청 0 (?mock=1)

실행:
  LD_LIBRARY_PATH=/workspace/.pwlibs/root/usr/lib/x86_64-linux-gnu:/workspace/.pwlibs/root/usr/lib \
    python3 tests/test_v34_ui.py
"""
import datetime
import http.server
import json
import os
import threading

from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PORT = 8897
PREVIEW = os.path.join(ROOT, "_test", "v34")
LOGS = os.path.join(ROOT, "tests", "logs")
PIN_HASH = "3b63292c8999a662b5a4d827c750e05f121959b2327dea15a709b9b9999ae972"
os.makedirs(PREVIEW, exist_ok=True)
os.makedirs(LOGS, exist_ok=True)

KST = datetime.timezone(datetime.timedelta(hours=9))
NOW = datetime.datetime.now(KST)
TODAY = NOW.strftime("%Y-%m-%d")
YDAY = (NOW.date() - datetime.timedelta(days=1)).strftime("%Y-%m-%d")

results = []


def ok(name, cond, detail=""):
    results.append((name, bool(cond), "" if cond else str(detail)[:1500]))
    print(("PASS " if cond else "FAIL ") + name + (("  — " + str(detail)[:500]) if detail and not cond else ""))


# ── 씨앗: 오늘 23건 (배우 18건 245,000 · 신입 5건 69,000 · 합 314,000) + 어제 10건(미지정) ──
TODAY_RAW = [
    (23, "눌감사", "", 10000, "배우"), (22, "미선", "", 5000, "배우"), (21, "올무", "민최올무", 5000, "배우"),
    (20, "쏘이", "", 15000, "배우"), (19, "쏘이", "", 20000, "신입"), (18, "뿌리", "", 10000, "배우"),
    (17, "뿌리", "", 20000, "배우"), (16, "미선", "", 15000, "신입"), (15, "눌감사", "", 20000, "배우"),
    (14, "눌감사", "", 15000, "배우"), (13, "올무", "", 14000, "신입"), (12, "퐁당", "", 10000, "배우"),
    (11, "퐁당", "", 15000, "배우"), (10, "소이", "", 20000, "배우"), (9, "소이", "", 10000, "신입"),
    (8, "민트", "미민트", 5000, "배우"), (7, "민트", "", 10000, "배우"), (6, "도리", "", 15000, "배우"),
    (5, "도리", "", 25000, "배우"), (4, "하늘", "", 10000, "신입"), (3, "하늘", "", 15000, "배우"),
    (2, "별", "", 10000, "배우"), (1, "별", "", 20000, "배우"),
]
YDAY_ROWS = [("별", 11000), ("초코", 14000), ("밀크", 17000), ("단비", 23000), ("보리", 9000),
             ("현주", 12000), ("수빈", 29000), ("은지", 7000), ("아영", 33000), ("해피", 45000)]


def build_seed():
    entries = []
    for no, tt, kk, pr, sl in TODAY_RAW:
        entries.append({"id": f"v34t{no}", "no": no, "date": TODAY, "tiktok": tt, "kakao": kk,
                        "price": pr, "ts": f"{TODAY}T10:{no:02d}:00", "seller": sl})
    for i, (tt, pr) in enumerate(YDAY_ROWS, start=1):
        entries.append({"id": f"v34y{i}", "no": i, "date": YDAY, "tiktok": tt, "kakao": "",
                        "price": pr, "ts": f"{YDAY}T10:{i:02d}:00", "seller": ""})
    return {"entries": entries, "sellers": ["배우", "신입"]}


SEED = build_seed()
TODAY_TOTAL = sum(r[3] for r in TODAY_RAW)          # 314,000
BAEU_TOTAL = sum(r[3] for r in TODAY_RAW if r[4] == "배우")   # 245,000
SINIP_TOTAL = sum(r[3] for r in TODAY_RAW if r[4] == "신입")  # 69,000
TODAY_N = len(TODAY_RAW)
TODAY_IDS = [f"v34t{r[0]}" for r in TODAY_RAW]
YDAY_IDS = [f"v34y{i}" for i in range(1, len(YDAY_ROWS) + 1)]


def seed_js(guard):
    data = dict(SEED, today=TODAY, yday=YDAY, pin=PIN_HASH)
    return r"""
(function(){
  try {
    if (sessionStorage.getItem('__GUARD__')) return;
    sessionStorage.setItem('__GUARD__', '1');
    localStorage.clear();
  } catch (e) { try { localStorage.clear(); } catch (e2) {} }
  var S = __SEED__;
  localStorage.setItem('seori.pin.v1', S.pin);
  localStorage.setItem('seori.pinok.v1', S.pin);
  localStorage.setItem('seori.dev.v1', '1');
  localStorage.setItem('seori.ui.fold.reg.v1', '1');
  localStorage.setItem('seori.ui.fold.price.v1', '1');
  localStorage.setItem('seori.sellers.v1', JSON.stringify({ list: S.sellers, updatedAt: 1000 }));
  S.entries.forEach(function(e){
    localStorage.setItem('seori.entry.v1.' + e.id, JSON.stringify({
      id: e.id, no: e.no, date: e.date, tiktok: e.tiktok || '', kakao: e.kakao || '',
      price: e.price, ts: e.ts, seller: e.seller || '', updatedAt: 1
    }));
  });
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


MEASURE_JS = r"""
() => {
  const px = v => Math.round(v * 10) / 10;
  const t = el => el ? String(el.textContent || '').replace(/\s+/g, ' ').trim() : '';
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
      if (!(p && getComputedStyle(p).overflowX !== 'visible')) overflow.push(el.tagName + '.' + String(el.className || '').slice(0, 40) + ' r=' + px(b.right));
    }
  });
  const row = document.querySelector('#todayList .entry');
  const pill = document.querySelector('#todayList .slpill');
  const hdr = document.getElementById('hdrSellers');
  const act = document.querySelector('#hdrSellers .hseller.on');
  const plus = document.getElementById('btnSellerPlus');
  const line = document.getElementById('sellerLine');
  return {
    vw, ver: de.getAttribute('data-ver'), scrollW: de.scrollWidth, overflowN: overflow.length, overflow: overflow.slice(0, 10),
    rowsN: document.querySelectorAll('#todayList .entry').length,
    rowH: row ? px(row.getBoundingClientRect().height) : 0,
    pillH: pill ? px(pill.getBoundingClientRect().height) : 0,
    pillFs: pill ? getComputedStyle(pill).fontSize : '',
    theadCols: Array.from(document.querySelectorAll('#todayList .thead .tc')).map(e => t(e)),
    pills: Array.from(document.querySelectorAll('#todayList .entry .slpill')).map(e => t(e)),
    hsellers: Array.from(document.querySelectorAll('#hdrSellers .hseller')).map(e => t(e) + (e.classList.contains('on') ? '*' : '')),
    active: act ? t(act) : '',
    note: t(document.getElementById('hdrNote')),
    slLine: t(document.getElementById('slLine')),
    hdrH: hdr ? px(hdr.getBoundingClientRect().height) : 0,
    hdrRight: hdr ? px(hdr.getBoundingClientRect().right) : 0,
    plusH: plus ? px(plus.getBoundingClientRect().height) : 0,
    plusRight: plus ? px(plus.getBoundingClientRect().right) : 0,
    hasOldBar: !!document.getElementById('sellerBar'),
    hasOldSel: !!document.getElementById('inpSeller'),
    hasOldForm: !!document.getElementById('sellerForm'),
    oldRows: document.querySelectorAll('#todayList select, #todayList .slrow').length,
    slGear: !!document.getElementById('btnSellerGear'),
    lineText: line ? t(line) : '',
    sheetShown: !document.getElementById('slSheet').hidden,
    popShown: !document.getElementById('slPop').hidden,
    toastTop: document.getElementById('toast').classList.contains('top'),
  };
}
"""

POP_JS = r"""
() => {
  const t = el => el ? String(el.textContent || '').replace(/\s+/g, ' ').trim() : '';
  const w = document.getElementById('slPop');
  const card = w.querySelector('.pop-card');
  const b = card ? card.getBoundingClientRect() : null;
  const ap = document.getElementById('popApply');
  return {
    shown: !w.hidden,
    ttl: t(document.getElementById('popTtl')),
    who: t(document.getElementById('popWho')),
    opts: Array.from(document.querySelectorAll('#popOpts .pop-opt')).map(e => t(e) + (e.classList.contains('on') ? '*' : '')),
    scopes: Array.from(document.querySelectorAll('#popScope .scope-opt')).map(e => t(e) + (e.classList.contains('on') ? '*' : '')),
    apply: t(ap), applyDisabled: !!ap.disabled,
    cardW: b ? Math.round(b.width) : 0, cardH: b ? Math.round(b.height) : 0,
    vh: window.innerHeight,
    cancelText: t(document.getElementById('popMng')),
  };
}
"""

SHEET_JS = r"""
() => {
  const t = el => el ? String(el.textContent || '').replace(/\s+/g, ' ').trim() : '';
  const w = document.getElementById('slSheet');
  const sh = w.querySelector('.sheet');
  const b = sh ? sh.getBoundingClientRect() : null;
  return {
    shown: !w.hidden,
    sum: t(document.getElementById('slSheetSum')),
    rows: Array.from(document.querySelectorAll('#slSheetList .v34-row')).map(r => ({
      pill: t(r.querySelector('.v34-spill')), amt: t(r.querySelector('.v34-amt')), sub: t(r.querySelector('.v34-sub')),
      del: !!r.querySelector('[data-v34del]'), delName: (r.querySelector('[data-v34del]') || {}).getAttribute ? r.querySelector('[data-v34del]').getAttribute('data-v34del') : '',
    })),
    targets: Array.from(document.querySelectorAll('#slSheetTargets .v34-tg')).map(e => t(e) + (e.classList.contains('on') ? '*' : '')),
    allN: t(document.getElementById('bulkAllN')), allT: t(document.getElementById('bulkAllT')), allDisabled: !!document.getElementById('bulkAllBtn').disabled,
    noneN: t(document.getElementById('bulkNoneN')), noneT: t(document.getElementById('bulkNoneT')), noneDisabled: !!document.getElementById('bulkNoneBtn').disabled,
    sheetW: b ? Math.round(b.width) : 0, sheetH: b ? Math.round(b.height) : 0, vh: window.innerHeight,
    note: t(w.querySelector('.v34-note')),
  };
}
"""


def measure(page):
    return page.evaluate(MEASURE_JS)


def pop_state(page):
    return page.evaluate(POP_JS)


def sheet_state(page):
    return page.evaluate(SHEET_JS)


def new_page(browser, width=390, height=844, guard="__v34_seed"):
    ctx = browser.new_context(
        viewport={"width": width, "height": height}, device_scale_factor=2,
        locale="ko-KR", timezone_id="Asia/Seoul", service_workers="block",
    )
    ctx.add_init_script(seed_js(guard))
    page = ctx.new_page()
    errors = []
    external = []
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("request", lambda r: external.append(r.url) if ("firestore" in r.url or "googleapis.com/v1" in r.url or "firebaseio" in r.url) else None)
    return ctx, page, errors, external


WAIT_READY = "() => document.querySelectorAll('#todayList .entry').length > 0"


def open_app(page):
    page.goto(f"http://127.0.0.1:{PORT}/index.html?mock=1", wait_until="load")
    page.wait_for_function(WAIT_READY, timeout=10000)
    page.wait_for_timeout(300)


def open_tab(page, tab):
    page.click(f".tabbar .tb[data-tab='{tab}']")
    page.wait_for_timeout(400)


def entry_ls(page, eid):
    return page.evaluate("(id) => JSON.parse(localStorage.getItem('seori.entry.v1.' + id) || 'null')", eid)


def sellers_ls(page):
    return page.evaluate("() => JSON.parse(localStorage.getItem('seori.sellers.v1') || 'null')")


def last_ls(page):
    return page.evaluate("() => localStorage.getItem('seori.seller.last.v1')")


def today_sellers(page, ids):
    return {eid: ((entry_ls(page, eid) or {}).get("seller") or "") for eid in ids}


def today_snapshot(page, ids):
    return {eid: ((entry_ls(page, eid) or {}).get("seller") or "") for eid in ids}


def row_pills(page):
    return page.evaluate("""() => Array.from(document.querySelectorAll('#todayList .entry')).map(r => ({
      id: r.getAttribute('data-id'),
      no: ((r.querySelector('.tc-no') || {}).textContent || '').trim(),
      pill: ((r.querySelector('.slpill') || {}).textContent || '').trim(),
    }))""")


def toast_state(page):
    return page.evaluate(
        """() => {
      const t = document.getElementById('toast');
      if (!t) return null;
      return { on: t.classList.contains('on'), text: t.textContent.trim(), undo: !!document.getElementById('v29UndoBtn'),
               top: t.classList.contains('top') };
    }"""
    )


def wait_toast_gone(page):
    try:
        page.wait_for_function("() => { const t = document.getElementById('toast'); return !t || !t.classList.contains('on'); }", timeout=9000)
    except Exception:  # noqa: BLE001
        pass


def scroll_to(page, el_id, offset=70):
    page.evaluate("(a) => { const el = document.getElementById(a.id); if (el) window.scrollTo(0, el.getBoundingClientRect().top + window.scrollY - a.o); }", {"id": el_id, "o": offset})
    page.wait_for_timeout(200)


def submit_sale(page, tiktok, price):
    page.fill("#inpTikTok", tiktok)
    page.fill("#inpPrice", str(price))
    page.click("#btnSubmit")
    page.wait_for_timeout(420)


def click_hdr_seller(page, name):
    page.click(f"#hdrSellers .hseller[data-hs='{name}']")
    page.wait_for_timeout(280)


def open_seller_sheet(page):
    scroll_to(page, "secToday", 40)
    page.click("#btnSellerPlus")
    page.wait_for_timeout(350)


def open_row_pop(page, eid):
    scroll_to(page, "secToday", 40)
    page.click(f"#todayList .entry[data-id='{eid}'] .slpill")
    page.wait_for_timeout(350)


# ── A. 정적 ────────────────────────────────────────────────────────────────
def checks_static():
    src = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()
    sw = open(os.path.join(ROOT, "sw.js"), encoding="utf-8").read()
    ok("A1 v34 표기 — data-ver=\"v34\" · app-version v34 · 주석 '서리놀이터 정산서 v34'",
       'data-ver="v34"' in src and '<meta name="app-version" content="v34">' in src and "서리놀이터 정산서 v34" in src)
    ok("A2 sw.js 캐시 seori-sales-v34 · 옛 캐시(v14~v33) 없음 · v14 아이콘 ASSETS 유지",
       "const CACHE = 'seori-sales-v34';" in sw
       and all(f"seori-sales-v{v}" not in sw for v in range(14, 34))
       and all((f"'./{f}?v=14'") in sw for f in ["manifest.webmanifest", "icon-192.png", "icon-512.png", "icon-512-maskable.png", "icon-180.png"]),
       sw[:260])
    ok("A3 v33 좁은 셀러 바·행 select·폼 select 완전 제거 (HTML·JS)",
       all(x not in src for x in ['id="sellerBar"', 'id="sellerInp"', 'id="sellerChips"', 'id="sellerAdd"',
                                  'id="sellerForm"', 'id="inpSeller"', 'id="slBulkAll"', 'id="slBulkNone"',
                                  'class="slrow', 'data-slid=', 'v32FormSeller', 'v32RowSellerOpts',
                                  'v32PaintSellerBar', 'v32SyncFormSeller', 'v33BulkApply', 'v33PaintBulk']),
       "old v33 seller markup/js still present")
    ok("A4 v34 새 요소 마커 — 헤더 알약 · (+) · 요약 한 줄 + ⚙ 셀러 · 셀러 알약 열 · 시트 2장",
       all(s in src for s in [
           'id="hdrSellers"', 'id="btnSellerPlus"', 'class="hdr-sell"', 'id="hdrNote"',
           'id="sellerLine"', 'id="slLine"', 'id="btnSellerGear"',
           '<span class="tc tc-sl">셀러</span>', "function v34RowPill(e){",
           'id="slSheet"', 'id="slPop"', 'id="slNewName"', 'id="slAddBtn"', 'id="slSheetList"',
           'id="slSheetTargets"', 'id="bulkAllBtn"', 'id="bulkNoneBtn"', 'id="popApply"', 'id="popMng"',
           "function v34OpenRowPop(id){", "function v34RowPopApply(){", "function v34PaintSellerSheet(){",
           "function v34SheetBulkApply(mode){", "function v34SellerAdd(){", "function v34SellerDelete(nm){",
           "function v34ActiveSeller(S){", "seori.seller.last.v1", "#N번부터 끝까지", "이 1줄만",
           "이 날짜 전체", "미지정만", "↩️ 복구", "function v34PaintSellerUI(){",
       ]))
    ok("A5 v32/v29 기능 마커 유지 — 매출 탭 셀러별 매출 · config/sellers 실시간 공유 · saveLocal seller 보존 · ↩️ 복구 · 사진(IndexedDB) · 초안",
       all(s in src for s in [
           "function v32SellerSummary(items, total){", "function v32SaleSumHtml(", "function sellerWatch(){",
           "SHOP, ['config', 'sellers']", "function sellerPush(){", "function v32Sellers(){",
           "if (kind === 'entries' && rec && rec.seller === undefined){",
           "function v29UndoShow(htmlText, recs, q, ph, fn){", "function v29UndoNow(){",
           "function photoKeyOf(g, dateStr){", "/* v30 — 입력 즉시 저장 (디바운스 없음", "function uiSaveNow(){",
           "seller: String(r.seller || '').trim(), ts: String(r.ts || ''), updatedAt",
       ]))
    ok("A6 헤더 알약은 한 번 고르면 쭉 유지 — 신규 판매 등록이 v34ActiveSeller() 사용 · 셀러 알약/시트 CSS 존재",
       "seller: v34ActiveSeller() }" in src
       and ".hseller.on{background:var(--green-soft);border-color:rgba(28,107,76,.55);color:var(--green-d);}" in src
       and ".slpill{" in src and ".pop-card{" in src and ".v34-bk.all{" in src
       and ".hdr-note{" in src)


# ── H. 초기 390×844 ────────────────────────────────────────────────────────
def scenario_390(browser):
    ctx, page, errs, ext = new_page(browser, 390, 844, "__v34_main")
    open_app(page)

    m = measure(page)
    ok("H1 390 초기 — 헤더 셀러 알약 [배우●, 신입] + (+) · 안내줄 '계속 ‘배우’ 로 등록돼요 · 새로고침에도 유지'",
       m["hsellers"] == ["배우*", "신입"] and "‘배우’" in m["note"] and "계속" in m["note"] and "등록돼요" in m["note"]
       and "새로고침에도 유지" in m["note"] and m["plusH"] >= 28 and m["note"].startswith("↻"),
       (m["hsellers"], m["note"], m["plusH"]))
    ok("H2 v33 지저분한 요소 없음 — #sellerBar·#inpSeller·#sellerForm 없음 · 표 안 select/slrow 0개",
       (not m["hasOldBar"]) and (not m["hasOldSel"]) and (not m["hasOldForm"]) and m["oldRows"] == 0, m)
    ok("H3 표 머리 6열 — 번호 | 틱톡 | 카톡 | 셀러 | 가격 | 관리 · 23줄 · 한 줄 슬림(<=43px) · 셀러 알약(27px)",
       m["theadCols"] == ["번호", "틱톡", "카톡", "셀러", "가격", "관리"] and m["rowsN"] == TODAY_N
       and m["rowH"] <= 43.5 and 22 <= m["pillH"] <= 30 and m["pillFs"] in ("12px",),
       (m["theadCols"], m["rowsN"], m["rowH"], m["pillH"], m["pillFs"]))
    rp = row_pills(page)
    pill_map = {r["id"]: r["pill"] for r in rp}
    ok("H4 줄 셀러 알약 — 21번 '배우' · 19번 '신입' · 셀러 칸이 셀러 알약 · 23줄 모두 셀러 있음",
       pill_map.get("v34t21") == "배우" and pill_map.get("v34t19") == "신입"
       and sum(1 for r in rp if r["pill"] == "배우") == 18 and sum(1 for r in rp if r["pill"] == "신입") == 5, rp[:4])
    ok("H5 요약 한 줄 + ⚙ 셀러 — '배우 24.5만 · 신입 6.9만 · 전체 31.4만' · ⚙ 셀러 버튼 있음",
       m["slGear"] and "배우 24.5만" in m["slLine"] and "신입 6.9만" in m["slLine"] and "전체 31.4만" in m["slLine"]
       and "미지정" not in m["slLine"],
       m["slLine"])
    ok("H6 390 가로 넘침 0 · 헤더 오른쪽이 화면 안(<=390) · (+) 도 화면 안",
       m["overflowN"] == 0 and m["scrollW"] == 390 and m["plusRight"] <= 390 and m["ver"] == "v34",
       (m["overflowN"], m["overflow"], m["scrollW"], m["plusRight"]))

    scroll_to(page, "secInput", 6)
    shot(page, "v34_390_1_input_header.png")
    scroll_to(page, "secToday", 6)
    shot(page, "v34_390_2_table_slim.png")

    # M. 매출 탭 🏷️ 셀러별 매출 유지 (지금 초기 상태에서)
    open_tab(page, "sales")
    page.wait_for_timeout(400)
    sum_rows = page.evaluate("""() => Array.from(document.querySelectorAll('#saleSellerSum .sls-row')).map(r => ({
      n: ((r.querySelector('.sls-n') || {}).textContent || '').trim(),
      c: ((r.querySelector('.sls-c') || {}).textContent || '').trim(),
      a: ((r.querySelector('.sls-a') || {}).textContent || '').trim() }))""")
    ok("M1 매출 탭 🏷️ 셀러별 매출 유지 — 전체 23건 314,000원 · 배우 18건 245,000원 · 신입 5건 69,000원",
       len(sum_rows) == 3
       and sum_rows[0] == {"n": "전체", "c": "23건", "a": f"{TODAY_TOTAL:,}원"}
       and sum_rows[1] == {"n": "배우", "c": "18건", "a": f"{BAEU_TOTAL:,}원"}
       and sum_rows[2] == {"n": "신입", "c": "5건", "a": f"{SINIP_TOTAL:,}원"},
       sum_rows)
    open_tab(page, "input")
    page.wait_for_timeout(300)

    # ── G0: (+) 셀러 관리 시트로 'mini' 추가 (셀러 전환 테스트용) ──
    open_seller_sheet(page)
    s0 = sheet_state(page)
    ok("G0 (+) → 셀러 관리 시트 — 오늘 23건 314,000원 합계 · 배우/신입/미지정 줄 · 대상 알약 · 이 날짜 전체/미지정만 버튼",
       s0["shown"] and "23건" in s0["sum"] and "314,000원" in s0["sum"]
       and [r["pill"] for r in s0["rows"]] == ["배우", "신입", "미지정"]
       and s0["rows"][0]["amt"] == "245,000원" and "18건 · 78%" == s0["rows"][0]["sub"]
       and s0["rows"][1]["amt"] == "69,000원" and s0["rows"][1]["sub"] == "5건 · 22%"
       and s0["rows"][2]["amt"] == "0원" and s0["rows"][2]["sub"] == "0건" and (not s0["rows"][2]["del"])
       and s0["targets"] == ["배우*", "신입"] and s0["allN"] == "23건" and s0["allT"] == "배우"
       and s0["noneN"] == "0건" and s0["noneDisabled"],
       s0)
    page.fill("#slNewName", "mini")
    page.click("#slAddBtn")
    page.wait_for_timeout(350)
    s1 = sheet_state(page)
    sl1 = sellers_ls(page)
    ts1 = toast_state(page)
    ok("G1 시트에서 'mini' 추가 — config/sellers(로컬) 목록에 mini · 목록에 mini 0원 0건 줄 · 헤더 알약에 mini 생김 · 토스트",
       (sl1 or {}).get("list") == ["배우", "신입", "mini"] and [r["pill"] for r in s1["rows"]] == ["배우", "신입", "mini", "미지정"]
       and s1["rows"][2]["amt"] == "0원" and s1["rows"][2]["sub"] == "0건 · 0%"
       and ts1 and "‘mini’ 셀러를 추가했어요" in ts1["text"],
       (sl1, [r["pill"] for r in s1["rows"]], ts1))
    page.fill("#slNewName", "배우")
    page.click("#slAddBtn")
    page.wait_for_timeout(300)
    ts2 = toast_state(page)
    ok("G2 중복 이름 차단 — 목록 그대로 ['배우','신입','mini'] · 토스트 '이미 있는 셀러예요 · 배우'",
       (sellers_ls(page) or {}).get("list") == ["배우", "신입", "mini"] and ts2 and "이미 있는 셀러예요" in ts2["text"], ts2)
    page.fill("#slNewName", "   ")
    page.click("#slAddBtn")
    page.wait_for_timeout(300)
    ok("G3 빈 이름은 등록 안 함 — 목록 그대로 · 안내 토스트", (sellers_ls(page) or {}).get("list") == ["배우", "신입", "mini"]
       and "셀러 이름을 넣어 주세요" in (toast_state(page) or {}).get("text", ""), toast_state(page))
    wait_toast_gone(page)

    ok("G4 셀러 시트 — 삭제 안내 · 일괄 대상 알약 [배우●, 신입, mini] (기본 = 지금 고른 셀러)",
       s1["shown"] and s1["targets"] == ["배우*", "신입", "mini"] and "미지정" in s1["note"] and "↩️ 복구" in s1["note"], s1["targets"])
    shot(page, "v34_390_5_seller_sheet.png")
    page.click("#slSheetX")
    page.wait_for_timeout(250)
    m2 = measure(page)
    ok("G5 시트 닫기 — 헤더 알약 [배우●, 신입, mini] 로 갱신",
       (not m2["sheetShown"]) and m2["hsellers"] == ["배우*", "신입", "mini"], m2["hsellers"])

    # ── S. 셀러 전환(배우 → mini) → 새 판매 등록(mini) → 새로고침 후에도 mini 유지 ──
    click_hdr_seller(page, "mini")
    m3 = measure(page)
    ts3 = toast_state(page)
    ok("S1 헤더 'mini' 알약 탭 — 활성 mini(연민트) · 안내줄 ‘mini’ · 토스트 '계속 ‘mini’ 로 등록돼요 · 새로고침에도 유지'",
       m3["hsellers"] == ["배우", "신입", "mini*"] and "‘mini’" in m3["note"]
       and ts3 and "계속 ‘mini’ 로 등록돼요" in ts3["text"] and "새로고침에도 유지" in ts3["text"]
       and last_ls(page) == "mini",
       (m3["hsellers"], m3["note"], ts3, last_ls(page)))
    on_bg = page.evaluate("() => getComputedStyle(document.querySelector('#hdrSellers .hseller.on')).backgroundColor")
    ok("S1b 선택된 알약만 연민트+딥그린 글자 강조", on_bg == "rgb(227, 241, 231)", on_bg)

    scroll_to(page, "secInput", 6)
    shot(page, "v34_390_1_input_header.png")
    wait_toast_gone(page)
    scroll_to(page, "secInput", 6)
    submit_sale(page, "테스트손님", 12000)
    new_rows = page.evaluate("""() => Array.from(document.querySelectorAll('#todayList .entry')).map(r => r.getAttribute('data-id'))""")
    new_id = [i for i in new_rows if i not in set(TODAY_IDS)]
    ok("S2 'mini' 선택 상태로 새 판매 등록 — 새 줄 1개 seller='mini' · 24건 · 표 알약에 mini",
       len(new_id) == 1 and (entry_ls(page, new_id[0]) or {}).get("seller") == "mini"
       and (entry_ls(page, new_id[0]) or {}).get("no") == 24 and len(new_rows) == TODAY_N + 1,
       (new_id, entry_ls(page, new_id[0]) if new_id else None))

    page.reload(wait_until="load")
    page.wait_for_function(WAIT_READY, timeout=10000)
    page.wait_for_timeout(400)
    m4 = measure(page)
    ok("S3 새로고침 후에도 mini 유지 — 헤더 알약 mini● · 안내줄 ‘mini’ · seori.seller.last.v1='mini'",
       m4["hsellers"] == ["배우", "신입", "mini*"] and "‘mini’" in m4["note"] and last_ls(page) == "mini",
       (m4["hsellers"], m4["note"], last_ls(page)))
    scroll_to(page, "secToday", 6)
    shot(page, "v34_390_6_after_reload_mini.png")
    submit_sale(page, "새로고침후", 8000)
    new_rows2 = page.evaluate("""() => Array.from(document.querySelectorAll('#todayList .entry')).map(r => r.getAttribute('data-id'))""")
    new_id2 = [i for i in new_rows2 if i not in set(TODAY_IDS) and i != new_id[0]]
    ok("S4 새로고침 뒤 등록한 판매도 seller='mini' · 순번 25 · 총 25건",
       len(new_id2) == 1 and (entry_ls(page, new_id2[0]) or {}).get("seller") == "mini"
       and (entry_ls(page, new_id2[0]) or {}).get("no") == 25 and len(new_rows2) == TODAY_N + 2,
       (new_id2, entry_ls(page, new_id2[0]) if new_id2 else None))
    wait_toast_gone(page)

    # ── P. 행(21번) 알약 톡 → #21번부터 끝까지 ──
    all_ids_25 = [f"v34t{n}" for n in range(1, 24)] + new_id + new_id2
    before_p = today_snapshot(page, all_ids_25)
    open_row_pop(page, "v34t21")
    p0 = pop_state(page)
    ok("P1 21번 알약 톡 → 시트 — '21번 셀러 바꾸기' · '올무 · 민최올무 · 5,000원' · 바꿀 셀러 [배우●, 신입, mini, 미지정]",
       p0["shown"] and p0["ttl"] == "21번 셀러 바꾸기" and p0["who"] == "올무 · 민최올무 · 5,000원"
       and p0["opts"] == ["배우*", "신입", "mini", "미지정"],
       p0)
    ok("P2 적용 범위 기본 = '#21번부터 끝까지' + 건수(21~25 = 5건) · 옆 보조 '이 1줄만' · 바꿀 셀러=배우(이미 배우 3건 · 바꿀 2건 있어 활성)",
       p0["scopes"] == ["#21번부터 끝까지 5건*", "이 1줄만"] and (not p0["applyDisabled"])
       and p0["apply"] == "#21번부터 끝까지 5건 → 배우로 바꾸기",
       p0["scopes"] + [p0["apply"], p0["applyDisabled"]])
    shot(page, "v34_390_3_row_pop.png")
    # 24번(mini) → 이미 mini 인 줄만 있으면 적용 비활성 + '이미 mini'
    page.click("#popX")
    page.wait_for_timeout(200)
    open_row_pop(page, new_id[0])
    pm = pop_state(page)
    ok("P2b 24번 알약 톡 — 기본 '#24번부터 끝까지 2건*' (24·25) · 둘 다 이미 mini → 적용 비활성 '#24번부터 끝까지 2건 · 이미 mini'",
       pm["ttl"] == "24번 셀러 바꾸기" and pm["scopes"] == ["#24번부터 끝까지 2건*", "이 1줄만"]
       and pm["applyDisabled"] and pm["apply"] == "#24번부터 끝까지 2건 · 이미 mini",
       pm)
    page.click("#popX")
    page.wait_for_timeout(200)
    open_row_pop(page, "v34t21")
    p0 = pop_state(page)

    page.click("#popOpts .pop-opt[data-pick='신입']")
    page.wait_for_timeout(250)
    p1 = pop_state(page)
    ok("P3 '신입' 고르면 적용 버튼 '#21번부터 끝까지 5건 → 신입으로 바꾸기' (받침 → 으로) · 활성",
       p1["opts"] == ["배우", "신입*", "mini", "미지정"] and p1["apply"] == "#21번부터 끝까지 5건 → 신입으로 바꾸기"
       and (not p1["applyDisabled"]),
       (p1["opts"], p1["apply"], p1["applyDisabled"]))
    page.click("#popApply")
    page.wait_for_timeout(450)
    after_p = today_snapshot(page, all_ids_25)
    ts_p = toast_state(page)
    p2 = pop_state(page)
    exp_ok = all(after_p[f"v34t{n}"] == "신입" for n in range(21, 24)) and after_p[new_id[0]] == "신입" and after_p[new_id2[0]] == "신입"
    others_ok = all(after_p[f"v34t{n}"] == before_p[f"v34t{n}"] for n in range(1, 21))
    rp2 = {r["id"]: r["pill"] for r in row_pills(page)}
    ok("P4 적용 → 21~25 5건 모두 '신입' · 1~20은 그대로 · 표 알약도 신입 · 시트 닫힘",
       exp_ok and others_ok and (not p2["shown"]) and rp2.get("v34t21") == "신입" and rp2.get("v34t23") == "신입"
       and rp2.get("v34t20") == "배우",
       (after_p, rp2.get("v34t21")))
    ok("P4b 토스트 '#21번부터 끝까지 신입으로 바꿨어요' + ↩️ 복구",
       ts_p and ts_p["on"] and ts_p["undo"] and "#21번부터 끝까지 신입으로 바꿨어요" in ts_p["text"], ts_p)
    shot(page, "v34_390_4_pop_applied_toast.png")

    page.click("#v29UndoBtn")
    page.wait_for_timeout(450)
    undo_p = today_snapshot(page, all_ids_25)
    ts_pu = toast_state(page)
    ok("P5 ↩️ 복구 → 이전 상태 완벽 복원 (21~23 배우 · 새 판매 2건 mini) · '되돌렸어요'",
       undo_p == before_p and ts_pu and "되돌렸어요" in ts_pu["text"], (undo_p, before_p, ts_pu))
    wait_toast_gone(page)

    # ── O. 이 1줄만 ──
    open_row_pop(page, "v34t21")
    page.click("#popOpts .pop-opt[data-pick='mini']")
    page.wait_for_timeout(200)
    page.click("#popScope .scope-opt[data-scope='only']")
    page.wait_for_timeout(250)
    p3 = pop_state(page)
    ok("O1 '이 1줄만' 선택 → 버튼 '21번 한 줄 → mini로 바꾸기'",
       p3["scopes"] == ["#21번부터 끝까지 5건", "이 1줄만*"] and p3["apply"] == "21번 한 줄 → mini로 바꾸기" and (not p3["applyDisabled"]),
       (p3["scopes"], p3["apply"]))
    page.click("#popApply")
    page.wait_for_timeout(450)
    after_o = today_snapshot(page, all_ids_25)
    ts_o = toast_state(page)
    ok("O2 1줄만 적용 — 21번만 mini · 22·23·새 판매는 그대로 · 토스트 '21번 한 줄 mini로 바꿨어요' + ↩️ 복구",
       after_o["v34t21"] == "mini" and all(after_o[f"v34t{n}"] == before_p[f"v34t{n}"] for n in (1, 2, 19, 20, 22, 23))
       and after_o[new_id[0]] == "mini" and after_o[new_id2[0]] == "mini"
       and ts_o and ts_o["undo"] and "21번 한 줄 mini로 바꿨어요" in ts_o["text"],
       (after_o.get("v34t21"), after_o.get("v34t22"), ts_o))
    page.click("#v29UndoBtn")
    page.wait_for_timeout(400)
    ok("O3 ↩️ 복구 → 21번 다시 배우", today_snapshot(page, all_ids_25) == before_p, today_snapshot(page, ["v34t21"]))
    wait_toast_gone(page)

    # ── P6. 시트 하단 '⚙ 셀러 관리 (추가 · 삭제)' 이동 ──
    open_row_pop(page, "v34t21")
    page.click("#popMng")
    page.wait_for_timeout(400)
    p4 = pop_state(page)
    s2 = sheet_state(page)
    ok("P6 줄 시트 하단 '⚙ 셀러 관리 (추가 · 삭제)' → 줄 시트 닫히고 셀러 관리 시트 열림",
       (not p4["shown"]) and s2["shown"] and "25건" in s2["sum"], (p4["shown"], s2["shown"], s2["sum"]))
    page.click("#slSheetX")
    page.wait_for_timeout(250)

    # ── G6. 시트에서 삭제(+복구) — 배정된 판매는 미지정으로 ──
    open_seller_sheet(page)
    s3 = sheet_state(page)
    ok("G6 삭제 전 시트 — 신입 69,000원 · 5건 · 22%",
       s3["rows"][1]["pill"] == "신입" and s3["rows"][1]["amt"] == "69,000원" and s3["rows"][1]["sub"].startswith("5건 · "),
       s3["rows"][1])
    before_del = today_snapshot(page, all_ids_25 + YDAY_IDS)
    page.click("#slSheetList [data-v34del='신입']")
    page.wait_for_timeout(450)
    after_del = today_snapshot(page, all_ids_25 + YDAY_IDS)
    ts_d = toast_state(page)
    s4 = sheet_state(page)
    ok("G7 '신입 × 삭제' — 목록에서 빠짐(배우·mini) · 신입이던 5건 미지정 · 토스트 '셀러 신입를 삭제했어요 · 5건 미지정' + ↩️ 복구 · 시트 열린 채 위쪽 토스트",
       (sellers_ls(page) or {}).get("list") == ["배우", "mini"]
       and after_del["v34t19"] == "" and after_del["v34t16"] == "" and after_del["v34t13"] == ""
       and after_del["v34t9"] == "" and after_del["v34t4"] == ""
       and sum(1 for k in TODAY_IDS if after_del[k] == "") == 5
       and all(after_del[k] == before_del[k] for k in TODAY_IDS if before_del[k] != "신입")
       and ts_d and ts_d["undo"] and "삭제했어요" in ts_d["text"] and "5건 미지정" in ts_d["text"]
       and ts_d["top"] and [r["pill"] for r in s4["rows"]] == ["배우", "mini", "미지정"]
       and s4["rows"][2]["amt"] == "69,000원" and s4["rows"][2]["sub"] == "5건",
       (sellers_ls(page), after_del.get("v34t19"), ts_d, [r["pill"] for r in s4["rows"]], s4["rows"][2] if len(s4["rows"]) > 2 else None))
    shot(page, "v34_390_7_sheet_deleted_toast.png")
    page.click("#v29UndoBtn")
    page.wait_for_timeout(500)
    after_du = today_snapshot(page, all_ids_25 + YDAY_IDS)
    s5 = sheet_state(page)
    ok("G8 ↩️ 복구 → 셀러 신입 되살아남(배우·신입·mini 순서 그대로) · 5건 다시 신입 · 시트에도 반영",
       (sellers_ls(page) or {}).get("list") == ["배우", "신입", "mini"] and after_du == before_del
       and [r["pill"] for r in s5["rows"]] == ["배우", "신입", "mini", "미지정"]
       and s5["rows"][1]["amt"] == "69,000원",
       (sellers_ls(page), after_du.get("v34t19"), [r["pill"] for r in s5["rows"]]))
    wait_toast_gone(page)

    # ── G9. 일괄 지정 — 이 날짜 전체 → mini ──
    before_bulk = today_snapshot(page, all_ids_25)
    page.click("#slSheetTargets .v34-tg[data-v34tg='mini']")
    page.wait_for_timeout(250)
    s6 = sheet_state(page)
    ok("G9 대상 알약 'mini' 선택 — [배우, 신입, mini●] · 전체 버튼 '이 날짜 전체 25건 → mini'",
       s6["targets"] == ["배우", "신입", "mini*"] and s6["allT"] == "mini" and s6["allN"] == "25건" and (not s6["allDisabled"]),
       (s6["targets"], s6["allT"], s6["allN"]))
    page.click("#bulkAllBtn")
    page.wait_for_timeout(500)
    after_bulk = today_snapshot(page, all_ids_25 + YDAY_IDS)
    ts_b = toast_state(page)
    s7 = sheet_state(page)
    ok("G10 '이 날짜 전체 25건 → mini' — 오늘 25건 모두 mini(이미 mini 2건 제외 23건 변경) · 어제는 그대로 · 토스트 ↩️ 복구 · 시트 합계/버튼 갱신",
       all(after_bulk[k] == "mini" for k in all_ids_25) and all(after_bulk[k] == "" for k in YDAY_IDS)
       and ts_b and ts_b["undo"] and "이 날짜 23건" in ts_b["text"] and "mini" in ts_b["text"]
       and s7["allDisabled"] and "미지정" not in s7["sum"] and "mini 33.4만" in s7["sum"],
       (ts_b, s7["sum"], s7["allDisabled"]))
    page.click("#v29UndoBtn")
    page.wait_for_timeout(500)
    ok("G11 ↩️ 복구 → 일괄 지정 전 상태 정확 복원", today_snapshot(page, all_ids_25) == before_bulk,
       today_snapshot(page, all_ids_25))
    wait_toast_gone(page)

    # ── G12. 미지정만 — '신입' 삭제로 미지정 5건 만든 뒤 → 배우 ──
    page.click("#slSheetList [data-v34del='신입']")
    page.wait_for_timeout(450)
    page.click("#slSheetTargets .v34-tg[data-v34tg='배우']")
    page.wait_for_timeout(250)
    s8 = sheet_state(page)
    after_d2 = today_snapshot(page, all_ids_25)
    ok("G12 '신입' 삭제 직후 — 미지정 5건 · 대상 '배우' → '미지정만 5건 → 배우' 활성 · 전체 25건 → 배우",
       s8["noneN"] == "5건" and s8["noneT"] == "배우" and (not s8["noneDisabled"])
       and s8["allN"] == "25건" and s8["allT"] == "배우"
       and sum(1 for k in all_ids_25 if after_d2[k] == "") == 5,
       (s8["noneN"], s8["noneT"], s8["noneDisabled"], s8["allN"], s8["allT"]))
    page.click("#bulkNoneBtn")
    page.wait_for_timeout(500)
    after_n = today_snapshot(page, all_ids_25)
    ts_n = toast_state(page)
    exp_after_none = dict(after_d2)
    for k in all_ids_25:
        if after_d2[k] == "":
            exp_after_none[k] = "배우"
    ok("G13 '미지정만 5건 → 배우' — 미지정 5건만 배우(배우 23건) · 나머지 mini 2건 그대로 · 토스트 '미지정 5건' + ↩️ 복구",
       after_n == exp_after_none
       and sum(1 for k in all_ids_25 if after_n[k] == "배우") == 23
       and sum(1 for k in all_ids_25 if after_n[k] == "mini") == 2
       and ts_n and ts_n["undo"] and "미지정 5건" in ts_n["text"] and "배우" in ts_n["text"],
       (after_n, exp_after_none, ts_n))
    page.click("#v29UndoBtn")
    page.wait_for_timeout(500)
    ok("G14 ↩️ 복구 → 미지정 5건 정확 복원", today_snapshot(page, all_ids_25) == after_d2,
       today_snapshot(page, all_ids_25))
    wait_toast_gone(page)
    # 셀러 '신입' 다시 추가 (뒤 테스트를 위해)
    page.fill("#slNewName", "신입")
    page.click("#slAddBtn")
    page.wait_for_timeout(300)
    page.click("#slSheetX")
    page.wait_for_timeout(200)

    m5 = measure(page)
    ok("G15 시트 닫은 뒤 — 헤더 알약 [배우, mini●, 신입] (신입 다시 추가 · 고른 셀러 mini 유지)",
       m5["hsellers"] == ["배우", "mini*", "신입"], m5["hsellers"])

    # ── E. 콘솔 오류 0 · 실서버 요청 0 ──
    ok("E1 390 시나리오 콘솔 오류 0 · Firestore/Firebase 요청 0 (?mock=1)", len(errs) == 0 and len(ext) == 0, (errs[:5], ext[:5]))
    ctx.close()


# ── R. 320 / 1280 ──────────────────────────────────────────────────────────
def scenario_320(browser):
    ctx, page, errs, ext = new_page(browser, 320, 568, "__v34_320")
    open_app(page)
    m = measure(page)
    ok("R1 320 초기 — 가로 넘침 0 · 헤더 알약 [배우●, 신입] + (+) 화면 안 · 표 6열 · 알약",
       m["overflowN"] == 0 and m["scrollW"] == 320 and m["hsellers"] == ["배우*", "신입"]
       and m["plusRight"] <= 320 and m["theadCols"] == ["번호", "틱톡", "카톡", "셀러", "가격", "관리"]
       and m["rowsN"] == TODAY_N,
       (m["overflowN"], m["overflow"], m["scrollW"], m["hsellers"], m["plusRight"]))
    scroll_to(page, "secInput", 6)
    shot(page, "v34_320_1_header.png")
    scroll_to(page, "secToday", 6)
    shot(page, "v34_320_2_table.png")

    open_row_pop(page, "v34t21")
    p = pop_state(page)
    ok("R2 320 줄 시트 — 넘침 0 · 시트 폭 320 · 카드 높이 화면 안(<=568) · '이 1줄만' 함께",
       p["shown"] and p["ttl"] == "21번 셀러 바꾸기" and p["scopes"][0].startswith("#21번부터 끝까지") and p["cardW"] == 320
       and p["cardH"] <= 568,
       p)
    shot(page, "v34_320_3_pop.png")
    page.click("#popX")
    page.wait_for_timeout(200)
    open_seller_sheet(page)
    s = sheet_state(page)
    ok("R3 320 셀러 관리 시트 — 넘침 0 · 시트 폭 320 · 목록/대상/버튼 있음",
       s["shown"] and s["sheetW"] == 320 and [r["pill"] for r in s["rows"]] == ["배우", "신입", "미지정"]
       and s["allN"] == "23건",
       (s["sheetW"], [r["pill"] for r in s["rows"]], s["allN"]))
    m2 = measure(page)
    ok("R3b 320 시트 열림 상태에서도 가로 넘침 0", m2["overflowN"] == 0, m2["overflow"])
    shot(page, "v34_320_4_seller_sheet.png")
    page.click("#slSheetX")
    page.wait_for_timeout(200)
    ok("R4 320 콘솔 오류 0", len(errs) == 0, errs[:4])
    ctx.close()


def scenario_1280(browser):
    ctx, page, errs, ext = new_page(browser, 1280, 900, "__v34_1280")
    open_app(page)
    m = measure(page)
    ok("R5 1280 초기 — 넘침 0 · 헤더 알약 + 표 6열 · 23줄",
       m["overflowN"] == 0 and m["scrollW"] == 1280 and m["hsellers"] == ["배우*", "신입"]
       and m["theadCols"] == ["번호", "틱톡", "카톡", "셀러", "가격", "관리"] and m["rowsN"] == TODAY_N,
       (m["overflowN"], m["overflow"], m["scrollW"], m["hsellers"]))
    scroll_to(page, "secInput", 6)
    shot(page, "v34_1280_1_tab1.png")
    open_row_pop(page, "v34t21")
    p = pop_state(page)
    ok("R6 1280 줄 시트 — 카드 폭 560(최대) · 화면 안", p["shown"] and p["cardW"] == 560, p)
    page.click("#popX")
    page.wait_for_timeout(200)
    open_seller_sheet(page)
    s = sheet_state(page)
    ok("R7 1280 셀러 관리 시트 — 폭 560 · 목록 있음", s["shown"] and s["sheetW"] == 560, s)
    shot(page, "v34_1280_2_seller_sheet.png")
    page.click("#slSheetX")
    page.wait_for_timeout(200)
    ok("R8 1280 콘솔 오류 0", len(errs) == 0, errs[:4])
    ctx.close()


def main():
    srv = serve()
    try:
        checks_static()
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            scenario_390(browser)
            scenario_320(browser)
            scenario_1280(browser)
            browser.close()
    finally:
        srv.shutdown()
    npass = sum(1 for _, c, _ in results if c)
    nfail = len(results) - npass
    print(f"\n=== v34 UI 로컬 검사: {npass}/{len(results)} 통과 · 실패 {nfail} ===")
    logp = os.path.join(LOGS, "test_v34_ui.log")
    with open(logp, "w", encoding="utf-8") as f:
        for name, cond, det in results:
            f.write(("PASS " if cond else "FAIL ") + name + ("" if cond else ("  — " + det)) + "\n")
        f.write(f"\nTOTAL {npass}/{len(results)}\n")
    print("log:", logp)
    return 0 if nfail == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
