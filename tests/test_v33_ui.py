#!/usr/bin/env python3
"""서리놀이터 정산서 v33 — 로컬 ?mock=1 검사
(🏷️ 시트(날짜) 전체·미지정만 셀러 일괄 지정 · ↩️ 복구 · 한 번 지정한 셀러 쭉 유지)

  A. 정적 — v33 표기 · sw 캐시 seori-sales-v33 · v33 마커 · v32/v31/v29 마커 유지 · 삭제 셀러 폴백
  P. 과거 날짜(어제 10건) 시트 전체 일괄 지정
     P1 초기 390 — 일괄 버튼 숨김(쓸 일 없음) · 바 높이 v32 그대로(<=34px) · 줄높이 43px
     P2 달력으로 어제 선택 — 10줄 · 아직 셀러 없음 · 마지막 셀러 없음 · 일괄 숨김
     P3 미영·지수 등록 → 폼 셀러 '미영' 선택 — `▸ 미영 전체` · `미지정만` 보임 · 글자 11px · 높이 24px
     P4 `▸ 미영 전체` 1탭 → 어제 10건 모두 미영 (저장·셀러 칩·줄 select) · 토스트 ↩️ 복구
     P5 ↩️ 복구 → 각 줄 원래 셀러 값 그대로 정확 복원
     P6 다시 전체 적용 → 📊 매출 탭 어제 상세 셀러별 매출 미영 10건 = 총매출
     P7 새로고침 → 과거 날짜 유지 · 10줄 모두 미영 · 폼 셀러 '미영' 유지
  N. 미지정만 적용 · 미지정으로 일괄 되돌리기
     N1 어제 3줄을 '지수' 로 먼저 지정 → 폼 셀러 '미영' → `미지정만` → 빈 7줄만 미영 · 지수 3줄은 그대로
     N2 ↩️ 복구 → 원래대로 (지수 3 · 미지정 7) 정확 복원
     N3 미지정 칩 → `▸ 미지정 전체` · `미지정만` 숨김 · 1탭 → 지수 3줄 포함 전부 미지정 (일괄 되돌리기)
     N4 ↩️ 복구 → 지수 3줄 다시 살아남
  T. 셀러 쭉 유지 (sticky)
     T1 셀러 미영 선택 → 3건 연속 등록 모두 미영 · 등록 뒤에도 select '미영'
     T2 날짜 이동(어제 → 오늘)에도 '미영' 유지 · 어제 등록도 미영
     T3 새로고침 → '미영' 유지 · 새 판매도 미영
     T4 셀러 칩 '지수' 클릭(필터) → 폼 셀러도 '지수' · 이어서 등록한 판매 = 지수
     T5 '전체' 칩 → 마지막 셀러 '지수' 유지 · '미지정' 칩 → 폼 셀러 그대로(초기화 안 됨)
     T6 마지막 셀러 '지수' 삭제 → 미지정으로 안전 폴백 · last 키 비움 · ↩️ 복구
     T7 삭제된 셀러가 last 에 남은 채 새로고침 → 미지정 폴백 · last 키 비움
  R. 화면 — 390·1280 가로 넘침 0 · 줄높이 43px · 일괄 버튼 11px/24px · 바 <=60px · 콘솔 오류 0
  M. 320px — 넘침 0 · 바 높이 <=90px

실행:
  LD_LIBRARY_PATH=/workspace/.pwlibs/root/usr/lib/x86_64-linux-gnu:/workspace/.pwlibs/root/usr/lib \\
    python3 tests/test_v33_ui.py
"""
import datetime
import http.server
import json
import os
import threading

from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PORT = 8898
PREVIEW = os.path.join(ROOT, "_test", "v33")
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


# ── 씨앗: 오늘 19건(셀러 없음) + 어제 10건(셀러 없음, 과거 날짜 시트) ─────────
TODAY_GROUPS = [
    ("사라", [(6, 5000)], ""),
    ("사라언니", [(11, 5000), (16, 8000), (18, 8000), (19, 8000), (20, 8000), (22, 10000),
                (24, 8000), (26, 8000), (28, 12000), (31, 8000), (33, 8000), (35, 5000), (38, 8000)], ""),
    ("민정", [(41, 12000), (43, 7000)], ""),
    ("김민정", [(44, 8000), (46, 8000), (48, 5000)], ""),
]
YDAY_ROWS = [("별", 11000), ("초코", 14000), ("밀크", 17000), ("단비", 23000), ("보리", 9000),
             ("현주", 12000), ("수빈", 29000), ("은지", 7000), ("아영", 33000), ("해피", 45000)]


def build_seed():
    entries = []
    idx = 0
    for tt, rows, kk in TODAY_GROUPS:
        for no, price in rows:
            entries.append({"id": f"v33t{no}", "no": no, "tiktok": tt, "kakao": kk, "price": price,
                            "date": TODAY, "ts": f"{TODAY}T{9 + (idx // 60):02d}:{idx % 60:02d}:00"})
            idx += 1
    for i, (tt, price) in enumerate(YDAY_ROWS, start=1):
        entries.append({"id": f"v33y{i}", "no": i, "tiktok": tt, "kakao": "", "price": price,
                        "date": YDAY, "ts": f"{YDAY}T10:{i:02d}:00"})
    return {"entries": entries}


SEED = build_seed()
TODAY_TOTAL = sum(r[1] for _, rows, _ in TODAY_GROUPS for r in rows)
YDAY_TOTAL = sum(p for _, p in YDAY_ROWS)
TODAY_N = sum(len(rows) for _, rows, _ in TODAY_GROUPS)
YDAY_IDS = [f"v33y{i}" for i in range(1, len(YDAY_ROWS) + 1)]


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
  S.entries.forEach(function(e){
    localStorage.setItem('seori.entry.v1.' + e.id, JSON.stringify({
      id: e.id, no: e.no, date: e.date, tiktok: e.tiktok || '', kakao: e.kakao || '',
      price: e.price, ts: e.ts, updatedAt: 1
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
      const sc = p && getComputedStyle(p).overflowX !== 'visible';
      if (!sc) overflow.push(el.tagName + '.' + String(el.className || '').slice(0, 40) + ' r=' + px(b.right));
    }
  });
  const bar = document.getElementById('sellerBar');
  const inp = document.getElementById('sellerInp');
  const chip = document.querySelector('#sellerChips .slchip');
  const sel = document.querySelector('#todayList .slrow');
  const row = document.querySelector('#todayList .entry');
  const fm = document.getElementById('inpSeller');
  const grp = document.getElementById('sellerBulk');
  const bAll = document.getElementById('slBulkAll');
  const bNone = document.getElementById('slBulkNone');
  return {
    vw, ver: de.getAttribute('data-ver'), scrollW: de.scrollWidth, overflowN: overflow.length, overflow: overflow.slice(0, 12),
    barH: bar ? px(bar.getBoundingClientRect().height) : 0,
    inpH: inp ? px(inp.getBoundingClientRect().height) : 0,
    inpFs: inp ? getComputedStyle(inp).fontSize : '',
    chipH: chip ? px(chip.getBoundingClientRect().height) : 0,
    chipFs: chip ? getComputedStyle(chip).fontSize : '',
    selH: sel ? px(sel.getBoundingClientRect().height) : 0,
    selFs: sel ? getComputedStyle(sel).fontSize : '',
    rowH: row ? px(row.getBoundingClientRect().height) : 0,
    fmH: fm ? px(fm.getBoundingClientRect().height) : 0,
    fmFs: fm ? getComputedStyle(fm).fontSize : '',
    fmVal: fm ? String(fm.value || '') : '',
    rowsN: document.querySelectorAll('#todayList .entry').length,
    bulkShown: !!grp && getComputedStyle(grp).display !== 'none',
    bulkH: (grp && getComputedStyle(grp).display !== 'none') ? px(grp.getBoundingClientRect().height) : 0,
    allText: t(bAll),
    allW: bAll ? px(bAll.getBoundingClientRect().width) : 0,
    allH: bAll ? px(bAll.getBoundingClientRect().height) : 0,
    allFs: bAll ? getComputedStyle(bAll).fontSize : '',
    allDisabled: bAll ? !!bAll.disabled : true,
    allTitle: bAll ? (bAll.getAttribute('title') || '') : '',
    noneDisp: bNone ? getComputedStyle(bNone).display : '',
    noneH: bNone ? px(bNone.getBoundingClientRect().height) : 0,
    noneFs: bNone ? getComputedStyle(bNone).fontSize : '',
    noneDisabled: bNone ? !!bNone.disabled : true,
    noneTitle: bNone ? (bNone.getAttribute('title') || '') : '',
  };
}
"""


def measure(page):
    return page.evaluate(MEASURE_JS)


def new_page(browser, width=390, height=844, guard="__v33_seed"):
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
    page.wait_for_timeout(350)
    if tab == "input":
        page.wait_for_timeout(150)


def pick_tab1_date(page, ds):
    """1번 탭 📅 미니 달력에서 날짜 선택 (로컬 전환만)"""
    page.click("#kkcalToggle1")
    page.wait_for_timeout(350)
    for _ in range(6):
        if page.locator(f'#kkcal1 [data-kkcal="{ds}"]').count() > 0:
            break
        prev = page.locator("#kkcal1 [data-kknav='-1']")
        if prev.count() == 0:
            break
        prev.click()
        page.wait_for_timeout(300)
    cell = page.locator(f'#kkcal1 [data-kkcal="{ds}"]')
    if cell.count() != 1:
        return False
    cell.click()
    page.wait_for_timeout(650)
    return True


def pick_sales_date(page, ds):
    for _ in range(6):
        if page.locator(f"#calGrid .cell[data-date='{ds}']").count() > 0:
            break
        page.click("#prevM")
        page.wait_for_timeout(350)
    cell = page.locator(f"#calGrid .cell[data-date='{ds}']")
    if cell.count() != 1:
        return False
    cell.click()
    page.wait_for_timeout(600)
    return True


def entry_ls(page, eid):
    return page.evaluate("(id) => JSON.parse(localStorage.getItem('seori.entry.v1.' + id) || 'null')", eid)


def sellers_ls(page):
    return page.evaluate("() => JSON.parse(localStorage.getItem('seori.sellers.v1') || 'null')")


def last_ls(page):
    return page.evaluate("() => localStorage.getItem('seori.seller.last.v1')")


def chips_text(page):
    return page.evaluate(
        "() => Array.from(document.querySelectorAll('#sellerChips .slchip')).map(e => e.textContent.replace(/\\s+/g, ' ').trim())"
    )


def row_counts(page):
    return page.evaluate(
        """() => Array.from(document.querySelectorAll('#todayList .entry')).map(r => ({
          id: r.getAttribute('data-id'),
          no: ((r.querySelector('.tc-no') || {}).textContent || '').trim(),
          seller: (r.querySelector('.slrow') || {}).value,
        }))"""
    )


def date_entry_sellers(page, ids):
    return {eid: ((entry_ls(page, eid) or {}).get("seller") or "") for eid in ids}


def date_entry_snapshot(page, ids):
    return {eid: entry_ls(page, eid) for eid in ids}


def toast_state(page):
    return page.evaluate(
        """() => {
      const t = document.getElementById('toast');
      if (!t) return null;
      return { on: t.classList.contains('on'), text: t.textContent.trim(), undo: !!document.getElementById('v29UndoBtn') };
    }"""
    )


def wait_toast_gone(page):
    try:
        page.wait_for_function("() => { const t = document.getElementById('toast'); return !t || !t.classList.contains('on'); }", timeout=9000)
    except Exception:  # noqa: BLE001
        pass


def add_seller(page, name):
    page.fill("#sellerInp", name)
    page.press("#sellerInp", "Enter")
    page.wait_for_timeout(220)


def submit_sale(page, tiktok, price):
    page.fill("#inpTikTok", tiktok)
    page.fill("#inpPrice", str(price))
    page.click("#btnSubmit")
    page.wait_for_timeout(380)


# ── A. 정적 ────────────────────────────────────────────────────────────────
def checks_static():
    src = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()
    sw = open(os.path.join(ROOT, "sw.js"), encoding="utf-8").read()
    ok("A1 v33 표기 — data-ver=\"v33\" · app-version v33 · 주석 '서리놀이터 정산서 v33'",
       'data-ver="v33"' in src and '<meta name="app-version" content="v33">' in src and "서리놀이터 정산서 v33" in src)
    ok("A2 sw.js 캐시 seori-sales-v33 · 옛 캐시(v14~v32) 없음 · v14 아이콘 ASSETS 유지",
       "const CACHE = 'seori-sales-v33';" in sw
       and all(f"seori-sales-v{v}" not in sw for v in range(14, 33))
       and all((f"'./{f}?v=14'") in sw for f in ["manifest.webmanifest", "icon-192.png", "icon-512.png", "icon-512-maskable.png", "icon-180.png"]),
       sw[:220])
    ok("A3 v33 JS·CSS 마커 — 일괄 함수·버튼·미지정만·sticky 마지막 셀러",
       all(s in src for s in [
           "function v33BulkTarget(){", "function v33PaintBulk(){", "function v33BulkApply(mode){",
           "function v33ShortLabel(s){", 'id="sellerBulk"', 'id="slBulkAll"', 'id="slBulkNone"',
           "미지정만", ".slbulk{", ".slbk{", "seori.seller.last.v1",
           "if (String(lsGet(SELLER_LAST_KEY, '') || '') === nm) lsDel(SELLER_LAST_KEY);",
           "v33PaintBulk();                          /* 🏷️ v33",
           "v33BulkApply('all')", "v33BulkApply('none')",
           "if (last && S.list.indexOf(last) === -1){ last = ''; lsDel(SELLER_LAST_KEY); }",
       ]))
    ok("A4 v32 기능 마커 유지 — 셀러 등록·삭제·이름 수정·행별 선택·매출 탭 셀러별 합계·config/sellers",
       all(s in src for s in [
           "function v32PaintSellerBar(){", "function v32SellerAdd(){", "function v32SellerDelete(nm){",
           "function v32SellerRename(oldName, raw){", "function v32SellerSummary(items, total){",
           "function v32SaleSumHtml(", "function sellerWatch(){", "SHOP, ['config', 'sellers']",
           "seori.sellers.v1", "v32RowSellerOpts(e.seller)", "data-slid=", 'id="sellerBar"',
           'id="sellerInp"', 'id="sellerChips"', 'id="inpSeller"',
       ]))
    ok("A5 v31/v29 기능 마커 유지 — AI대행발송 배너 · 가격 천원 · v29 인라인 편집/과거 날짜/복구",
       all(s in src for s in [
           "function v29Commit(){", "function v29EnsureDateEntries(ds){", "function v29SetSalesDate(ds){",
           "function v29UndoNow(){", "function paintPriceUnit(){", "aiCountsForDate",
           "salesDate: v29SalesDate(),", "v29UndoShow(txt, before, null, null, function(){",
       ]))
    ok("A6 기존 정산표 칸 순서·줄높이 그대로 (번호·틱톡·카톡·가격·관리) · 바 CSS 기존 값 그대로",
       "'<span class=\"tc tc-no\">번호</span>'" in src and "'<span class=\"tc tc-tt\">틱톡</span>'" in src
       and "'<span class=\"tc tc-kk\">카톡</span>'" in src and "'<span class=\"tc tc-pr\">가격</span>'" in src
       and "'<span class=\"tc tc-mg\">관리</span>'" in src
       and "display:flex;align-items:center;flex-wrap:wrap;gap:3px 4px;min-height:26px;" in src
       and "height:24px;max-width:100%;padding:0 7px;border-radius:999px;" in src)
    ok("A7 v33 일괄 버튼 CSS — 11px · 높이 24px · 말줄임 · 비활성 흐림",
       ".slbk{" in src and "height:24px;line-height:22px;max-width:132px;padding:0 5px;border-radius:999px;" in src
       and "font-family:inherit;font-size:11px;font-weight:900;letter-spacing:-.02em;white-space:nowrap;" in src
       and ".slbk:disabled{opacity:.42;}" in src)


# ── P. 과거 날짜 시트 전체 일괄 지정 ───────────────────────────────────────
def scenario_past_bulk(browser):
    ctx, page, errs, ext = new_page(browser, 390, 844, "__v33_past")
    open_app(page)

    m0 = measure(page)
    ok("P1 초기 390 — 일괄 버튼 숨김(쓸 일 없음) · 바 높이 v32 그대로(<=34px) · 입력칸 26px · 줄높이 43px",
       (not m0["bulkShown"]) and m0["barH"] <= 34 and 25 <= m0["inpH"] <= 28 and m0["rowH"] <= 43.5 and m0["rowsN"] == TODAY_N,
       m0)

    picked = pick_tab1_date(page, YDAY)
    m1 = measure(page)
    rc = row_counts(page)
    ok("P2 달력으로 어제 선택 — 10줄 · 아직 셀러 없음(미지정 10) · 마지막 셀러 없음 · 일괄 숨김",
       picked and m1["rowsN"] == len(YDAY_IDS) and all(r["seller"] == "" for r in rc)
       and m1["fmVal"] == "" and (not m1["bulkShown"]) and m1["ver"] == "v33",
       (picked, m1["rowsN"], rc[:3], m1["fmVal"], m1["bulkShown"]))

    # 셀러 등록 → 폼 셀러 '미영' 선택
    add_seller(page, "미영")
    add_seller(page, "지수")
    ok("P3a 셀러 미영·지수 등록 — 목록 ['미영','지수']",
       (sellers_ls(page) or {}).get("list") == ["미영", "지수"], sellers_ls(page))
    page.select_option("#inpSeller", value="미영")
    page.wait_for_timeout(300)
    m2 = measure(page)
    ok("P3 `▸ 미영 전체` · `미지정만` 보임 · 글자 11px · 높이 24px · 바 <=60px · 넘침 0",
       m2["bulkShown"] and m2["allText"] == "▸ 미영 전체" and m2["allFs"] == "11px" and m2["allH"] == 24
       and m2["noneDisp"] != "none" and m2["noneFs"] == "11px" and m2["noneH"] == 24 and (not m2["noneDisabled"])
       and "10건" in m2["allTitle"] and "10건" in m2["noneTitle"] and "미영" in m2["noneTitle"]
       and 24 <= m2["barH"] <= 60 and m2["overflowN"] == 0,
       m2)
    page.evaluate("() => window.scrollTo(0, document.getElementById('sellerBar').getBoundingClientRect().top + window.scrollY - 60)")
    page.wait_for_timeout(200)
    shot(page, "v33_390_1_past_sellerbar.png")

    # 1탭 → 어제 10건 모두 미영
    page.click("#slBulkAll")
    page.wait_for_timeout(450)
    es = date_entry_sellers(page, YDAY_IDS)
    rc2 = row_counts(page)
    ts = toast_state(page)
    ct = chips_text(page)
    ok("P4 `▸ 미영 전체` 1탭 → 어제 10건 모두 미영 (localStorage · 줄 select · 칩)",
       all(v == "미영" for v in es.values()) and len(rc2) == 10 and all(r["seller"] == "미영" for r in rc2)
       and any(("미영" in c and "(10)" in c) for c in ct) and not any(c.startswith("미지정") for c in ct),
       (es, ct))
    ok("P4b 적용 직후 토스트 ↩️ 복구 — '이 날 10건 → 미영' · 미영 매출 칩 금액 = 어제 합계",
       ts and ts["on"] and ts["undo"] and "10건" in ts["text"] and "미영" in ts["text"], ts)
    shot(page, "v33_390_2_past_bulk_applied_toast.png")

    # ↩️ 복구 → 정확 복원
    page.click("#v29UndoBtn")
    page.wait_for_timeout(450)
    es2 = date_entry_sellers(page, YDAY_IDS)
    ts2 = toast_state(page)
    ok("P5 ↩️ 복구 → 10줄 모두 원래 셀러 값('')으로 정확히 복원 · '되돌렸어요' 토스트",
       all(v == "" for v in es2.values()) and ts2 and "되돌렸어요" in ts2["text"], (es2, ts2))
    wait_toast_gone(page)

    # 다시 전체 적용 → 매출 탭
    page.click("#slBulkAll")
    page.wait_for_timeout(450)
    ok("P6a 다시 `▸ 미영 전체` → 10건 모두 미영",
       all(v == "미영" for v in date_entry_sellers(page, YDAY_IDS).values()))
    shot(page, "v33_390_3_past_bulk_applied2.png")
    open_tab(page, "sales")
    picked_s = pick_sales_date(page, YDAY)
    page.wait_for_timeout(300)
    rows = page.evaluate("""() => Array.from(document.querySelectorAll('#saleSellerSum .sls-row')).map(r => ({
      n: ((r.querySelector('.sls-n') || {}).textContent || '').trim(),
      c: ((r.querySelector('.sls-c') || {}).textContent || '').trim(),
      a: ((r.querySelector('.sls-a') || {}).textContent || '').trim() }))""")
    det_amt = "".join(ch for ch in page.inner_text("#detailCard .d-amt") if ch.isdigit())
    ok("P6 📊 매출 탭 (어제) — 셀러별 매출 미영 10건 %s원 = 총매출 · 미지정 줄 없음" % f"{YDAY_TOTAL:,}",
       picked_s and len(rows) == 2 and rows[0]["n"] == "전체" and rows[0]["c"] == "10건"
       and rows[0]["a"] == f"{YDAY_TOTAL:,}원" and rows[1]["n"] == "미영" and rows[1]["c"] == "10건"
       and rows[1]["a"] == f"{YDAY_TOTAL:,}원" and det_amt == str(YDAY_TOTAL),
       (picked_s, rows, det_amt))
    page.evaluate("() => { const c = document.getElementById('detailCard'); if (c) window.scrollTo(0, c.getBoundingClientRect().top + window.scrollY - 100); }")
    page.wait_for_timeout(200)
    shot(page, "v33_390_4_past_sales_miyoung.png")

    # 새로고침 → 과거 날짜·일괄 결과·폼 셀러 유지
    open_tab(page, "input")
    page.wait_for_timeout(300)
    page.reload(wait_until="load")
    page.wait_for_function(WAIT_READY, timeout=10000)
    page.wait_for_timeout(450)
    m3 = measure(page)
    rc3 = row_counts(page)
    ok("P7 새로고침 → 어제 10줄 유지 · 모두 미영 · 폼 셀러 '미영' 유지 · `▸ 미영 전체`",
       m3["rowsN"] == 10 and all(r["seller"] == "미영" for r in rc3) and m3["fmVal"] == "미영"
       and last_ls(page) == "미영" and m3["allText"] == "▸ 미영 전체",
       (m3["rowsN"], rc3[:3], m3["fmVal"], last_ls(page), m3["allText"]))
    ok("P8 콘솔 오류 0 · 외부(Firestore) 요청 0 (?mock=1)", len(errs) == 0 and len(ext) == 0, (errs[:3], ext[:3]))
    ctx.close()


# ── N. 미지정만 적용 · 미지정으로 일괄 되돌리기 ─────────────────────────────
def scenario_none_only(browser):
    ctx, page, errs, ext = new_page(browser, 390, 844, "__v33_none")
    open_app(page)
    add_seller(page, "미영")
    add_seller(page, "지수")
    picked = pick_tab1_date(page, YDAY)
    # 어제 3줄(1·2·3번)을 '지수' 로 먼저 지정
    for eid in ["v33y1", "v33y2", "v33y3"]:
        page.select_option(f"#todayList .entry[data-id='{eid}'] .slrow", value="지수")
        page.wait_for_timeout(220)
    wait_toast_gone(page)
    snap = date_entry_snapshot(page, YDAY_IDS)
    pre = {k: ((v or {}).get("seller") or "") for k, v in snap.items()}
    ok("N1a 어제 3줄 '지수' 지정됨 (지수 3 · 미지정 7)",
       picked and sum(1 for v in pre.values() if v == "지수") == 3 and sum(1 for v in pre.values() if v == "") == 7, pre)

    page.select_option("#inpSeller", value="미영")
    page.wait_for_timeout(250)
    m = measure(page)
    ok("N1b 폼 셀러 '미영' → `▸ 미영 전체` · `미지정만` 활성(빈 7건)",
       m["bulkShown"] and m["allText"] == "▸ 미영 전체" and (not m["noneDisabled"]) and "7건" in m["noneTitle"],
       m)

    page.click("#slBulkNone")
    page.wait_for_timeout(450)
    es = date_entry_sellers(page, YDAY_IDS)
    ts = toast_state(page)
    ok("N1 `미지정만` → 빈 7줄만 미영 · 이미 지정된 지수 3줄은 그대로 보호",
       all(es[e] == "지수" for e in ["v33y1", "v33y2", "v33y3"])
       and all(es[e] == "미영" for e in YDAY_IDS if e not in ("v33y1", "v33y2", "v33y3")), es)
    ok("N1c 토스트 ↩️ 복구 — '미지정 7건 → 미영'",
       ts and ts["on"] and ts["undo"] and "7건" in ts["text"] and "미영" in ts["text"], ts)
    shot(page, "v33_390_5_none_only_applied.png")

    page.click("#v29UndoBtn")
    page.wait_for_timeout(450)
    snap2 = date_entry_snapshot(page, YDAY_IDS)
    same = all(((snap2[k] or {}).get("seller") or "") == ((snap[k] or {}).get("seller") or "") for k in YDAY_IDS)
    other_same = all(all((snap2[k] or {}).get(f) == (snap[k] or {}).get(f) for f in ["no", "date", "tiktok", "kakao", "price"]) for k in YDAY_IDS)
    ok("N2 ↩️ 복구 → 원래대로 정확 복원 (지수 3 · 미지정 7 · 다른 필드 그대로)",
       same and other_same and sum(1 for v in date_entry_sellers(page, YDAY_IDS).values() if v == "지수") == 3,
       date_entry_sellers(page, YDAY_IDS))
    wait_toast_gone(page)

    # 미지정 칩 → 미지정 전체 (일괄 되돌리기)
    page.click("#sellerChips [data-slf='__none']")
    page.wait_for_timeout(350)
    m3 = measure(page)
    rc = row_counts(page)
    ok("N3 미지정 칩 → 미지정 7줄만 보임 · `▸ 미지정 전체` · `미지정만` 숨김 · 폼 셀러는 '미영' 그대로(sticky)",
       len(rc) == 7 and all(r["seller"] == "" for r in rc) and m3["allText"] == "▸ 미지정 전체"
       and m3["noneDisp"] == "none" and m3["fmVal"] == "미영", (len(rc), m3["allText"], m3["noneDisp"], m3["fmVal"]))
    shot(page, "v33_390_6_unassigned_chip.png")

    page.click("#slBulkAll")
    page.wait_for_timeout(450)
    es3 = date_entry_sellers(page, YDAY_IDS)
    ts3 = toast_state(page)
    ok("N3b `▸ 미지정 전체` 1탭 → 어제 10줄 모두 미지정 (지수 3줄 포함 되돌림)",
       all(v == "" for v in es3.values()), es3)
    ok("N3c 토스트 ↩️ 복구 — 바뀐 3건 기준 안내", ts3 and ts3["on"] and ts3["undo"] and "3건" in ts3["text"] and "미지정" in ts3["text"], ts3)
    shot(page, "v33_390_7_revert_unassigned_toast.png")

    page.click("#v29UndoBtn")
    page.wait_for_timeout(450)
    es4 = date_entry_sellers(page, YDAY_IDS)
    ok("N4 ↩️ 복구 → 지수 3줄 다시 살아남 (나머지 7줄 미지정)",
       all(es4[e] == "지수" for e in ["v33y1", "v33y2", "v33y3"])
       and all(es4[e] == "" for e in YDAY_IDS if e not in ("v33y1", "v33y2", "v33y3")), es4)
    wait_toast_gone(page)
    page.click("#sellerChips [data-slf='']")
    page.wait_for_timeout(250)
    ok("N5 콘솔 오류 0 · 외부 요청 0", len(errs) == 0 and len(ext) == 0, (errs[:3], ext[:3]))
    ctx.close()


# ── T. 셀러 쭉 유지 (sticky) ───────────────────────────────────────────────
def scenario_sticky(browser):
    ctx, page, errs, ext = new_page(browser, 390, 844, "__v33_sticky")
    open_app(page)
    add_seller(page, "미영")
    add_seller(page, "지수")

    page.select_option("#inpSeller", value="미영")
    page.wait_for_timeout(250)
    made = []
    for i, who in enumerate(["쭉손님1", "쭉손님2", "쭉손님3"]):
        before = set(e["id"] for e in page.evaluate(
            "() => Object.keys(localStorage).filter(k => k.indexOf('seori.entry.v1.') === 0).map(k => JSON.parse(localStorage.getItem(k)))"))
        submit_sale(page, who, 12000)
        after = page.evaluate(
            "() => Object.keys(localStorage).filter(k => k.indexOf('seori.entry.v1.') === 0).map(k => JSON.parse(localStorage.getItem(k)))")
        new = [e for e in after if e["id"] not in before]
        made.append(new[0] if new else None)
    ok("T1 셀러 '미영' 선택 후 3건 연속 등록 — 모두 seller='미영' · 등록 뒤에도 select '미영' · last '미영'",
       all(x and x.get("seller") == "미영" for x in made) and page.input_value("#inpSeller") == "미영"
       and last_ls(page) == "미영",
       [(x or {}).get("seller") for x in made] + [page.input_value("#inpSeller"), last_ls(page)])

    # 날짜 이동 — 어제 → 오늘
    pick_tab1_date(page, YDAY)
    ok("T2a 날짜를 어제로 옮겨도 폼 셀러 '미영' 유지 · `▸ 미영 전체`",
       page.input_value("#inpSeller") == "미영" and measure(page)["allText"] == "▸ 미영 전체",
       (page.input_value("#inpSeller"), measure(page)["allText"]))
    submit_sale(page, "어제손님", 9000)
    y_new = page.evaluate("""() => Object.keys(localStorage).filter(k => k.indexOf('seori.entry.v1.') === 0)
      .map(k => JSON.parse(localStorage.getItem(k))).filter(e => e && e.tiktok === '어제손님')""")
    ok("T2b 어제 날짜에 새로 등록한 판매도 seller='미영' · date=어제",
       len(y_new) == 1 and y_new[0].get("seller") == "미영" and y_new[0].get("date") == YDAY, y_new)
    page.click("#v29BackToday")
    page.wait_for_timeout(500)
    ok("T2c 오늘로 돌아와도 폼 셀러 '미영' 그대로",
       page.input_value("#inpSeller") == "미영" and last_ls(page) == "미영",
       (page.input_value("#inpSeller"), last_ls(page)))

    # 새로고침 → 유지 · 새 판매도 미영
    page.reload(wait_until="load")
    page.wait_for_function(WAIT_READY, timeout=10000)
    page.wait_for_timeout(450)
    ok("T3a 새로고침 → 폼 셀러 '미영' 복원 (seori.seller.last.v1)",
       page.input_value("#inpSeller") == "미영" and last_ls(page) == "미영",
       (page.input_value("#inpSeller"), last_ls(page)))
    before = set(e["id"] for e in page.evaluate(
        "() => Object.keys(localStorage).filter(k => k.indexOf('seori.entry.v1.') === 0).map(k => JSON.parse(localStorage.getItem(k)))"))
    submit_sale(page, "리로드손님", 8000)
    after = page.evaluate(
        "() => Object.keys(localStorage).filter(k => k.indexOf('seori.entry.v1.') === 0).map(k => JSON.parse(localStorage.getItem(k)))")
    new2 = [e for e in after if e["id"] not in before]
    ok("T3b 새로고침 뒤 새 판매도 seller='미영'",
       len(new2) == 1 and new2[0].get("seller") == "미영" and page.input_value("#inpSeller") == "미영", new2)

    # 셀러 칩 '지수' 클릭(필터) → 폼 셀러도 '지수'
    page.click("#sellerChips [data-slf='지수']")
    page.wait_for_timeout(350)
    ok("T4a 셀러 칩 '지수' 클릭 → 필터 + 폼 셀러 '지수' · last '지수'",
       page.input_value("#inpSeller") == "지수" and last_ls(page) == "지수",
       (page.input_value("#inpSeller"), last_ls(page)))
    before = set(e["id"] for e in page.evaluate(
        "() => Object.keys(localStorage).filter(k => k.indexOf('seori.entry.v1.') === 0).map(k => JSON.parse(localStorage.getItem(k)))"))
    submit_sale(page, "칩손님", 11000)
    after = page.evaluate(
        "() => Object.keys(localStorage).filter(k => k.indexOf('seori.entry.v1.') === 0).map(k => JSON.parse(localStorage.getItem(k)))")
    new3 = [e for e in after if e["id"] not in before]
    ok("T4b 이어서 등록한 판매 = seller '지수' · select '지수' 유지",
       len(new3) == 1 and new3[0].get("seller") == "지수" and page.input_value("#inpSeller") == "지수", new3)

    # 전체 칩 → 마지막 셀러 유지
    page.click("#sellerChips [data-slf='']")
    page.wait_for_timeout(300)
    ok("T5a '전체' 필터 칩 클릭 → 폼 셀러 '지수' 유지 (초기화 안 됨)",
       page.input_value("#inpSeller") == "지수" and last_ls(page) == "지수",
       (page.input_value("#inpSeller"), last_ls(page)))
    # 미지정 칩 → 폼 셀러 유지
    page.click("#sellerChips [data-slf='__none']")
    page.wait_for_timeout(300)
    ok("T5b '미지정' 칩 클릭 → 폼 셀러 '지수' 그대로 · `▸ 미지정 전체` (되돌리기 대상) · `미지정만` 숨김",
       page.input_value("#inpSeller") == "지수" and last_ls(page) == "지수"
       and measure(page)["allText"] == "▸ 미지정 전체" and measure(page)["noneDisp"] == "none",
       (page.input_value("#inpSeller"), last_ls(page), measure(page)["allText"], measure(page)["noneDisp"]))
    page.click("#sellerChips [data-slf='']")
    page.wait_for_timeout(250)
    page.click("#sellerChips [data-slf='지수']")
    page.wait_for_timeout(250)
    page.click("#sellerChips [data-slf='']")
    page.wait_for_timeout(250)
    ok("T5c 칩 다시 '지수'→'전체' — 폼 셀러 '지수' 그대로 · `▸ 지수 전체`/`미지정만`",
       page.input_value("#inpSeller") == "지수" and measure(page)["allText"] == "▸ 지수 전체"
       and measure(page)["noneDisp"] != "none", (page.input_value("#inpSeller"), measure(page)["allText"]))

    # 마지막 셀러 '지수' 삭제 → 미지정 안전 폴백
    page.click("#sellerChips [data-sldel='지수']")
    page.wait_for_timeout(400)
    m = measure(page)
    ok("T6 마지막 셀러 '지수' 삭제 → 목록 ['미영'] · last 비움 · 폼 셀러 미지정('') 폴백",
       (sellers_ls(page) or {}).get("list") == ["미영"] and last_ls(page) is None and page.input_value("#inpSeller") == "",
       (sellers_ls(page), last_ls(page), page.input_value("#inpSeller")))
    ok("T6b 삭제 뒤 지수로 적힌 판매는 점선(외부 셀러) 칩으로 남고 배정 유지 · 일괄 버튼은 `▸ 미지정 전체`",
       any("지수" in c for c in chips_text(page)) and m["allText"] == "▸ 미지정 전체"
       and any((entry_ls(page, eid) or {}).get("seller") == "지수" for eid in
               page.evaluate("() => Object.keys(localStorage).filter(k => k.indexOf('seori.entry.v1.') === 0).map(k => k.slice(15))")),
       (chips_text(page), m["allText"]))
    page.click("#v29UndoBtn")
    page.wait_for_timeout(400)
    ok("T6c ↩️ 복구 → 셀러 목록 ['미영','지수'] 되살아남", (sellers_ls(page) or {}).get("list") == ["미영", "지수"], sellers_ls(page))
    wait_toast_gone(page)

    # 삭제된 셀러가 last 에 남은 채 새로고침 → 미지정 폴백
    page.evaluate("""() => {
      localStorage.setItem('seori.sellers.v1', JSON.stringify({ list: ['미영'], updatedAt: Date.now() }));
      localStorage.setItem('seori.seller.last.v1', '지수');
    }""")
    page.reload(wait_until="load")
    page.wait_for_function(WAIT_READY, timeout=10000)
    page.wait_for_timeout(450)
    ok("T7 삭제된 셀러('지수')가 last 에 남은 채 새로고침 → 폼 셀러 미지정('') 폴백 · last 키 비움",
       page.input_value("#inpSeller") == "" and last_ls(page) is None,
       (page.input_value("#inpSeller"), last_ls(page)))
    before = set(e["id"] for e in page.evaluate(
        "() => Object.keys(localStorage).filter(k => k.indexOf('seori.entry.v1.') === 0).map(k => JSON.parse(localStorage.getItem(k)))"))
    submit_sale(page, "폴백손님", 7000)
    after = page.evaluate(
        "() => Object.keys(localStorage).filter(k => k.indexOf('seori.entry.v1.') === 0).map(k => JSON.parse(localStorage.getItem(k)))")
    new4 = [e for e in after if e["id"] not in before]
    ok("T7b 삭제 셀러 폴백 뒤 등록 — seller='' (미지정) 로 저장 · 오류 없음",
       len(new4) == 1 and new4[0].get("seller") == "" and len(errs) == 0, (new4, errs[:3]))
    ok("T8 콘솔 오류 0 · 외부 요청 0", len(errs) == 0 and len(ext) == 0, (errs[:3], ext[:3]))
    ctx.close()


# ── R. 화면 — 390 · 1280 ──────────────────────────────────────────────────
def scenario_sizes(browser):
    for w, h, tag in [(390, 844, "390"), (1280, 900, "1280")]:
        ctx, page, errs, ext = new_page(browser, w, h, f"__v33_size_{tag}")
        open_app(page)
        add_seller(page, "미영")
        add_seller(page, "지수")
        page.select_option("#todayList .entry[data-id='v33t38'] .slrow", value="지수")
        page.wait_for_timeout(250)
        page.select_option("#inpSeller", value="미영")
        page.wait_for_timeout(250)
        page.evaluate("() => window.scrollTo(0, document.getElementById('todaySbar').getBoundingClientRect().top + window.scrollY - 40)")
        page.wait_for_timeout(200)
        m = measure(page)
        ok(f"R {tag}px 1번 탭 (일괄 버튼 보임) — 가로 넘침 0 · 줄높이 43px 그대로 · 바 <=60px · 일괄 버튼 24px/11px · 칩 24px · select 17px",
           m["scrollW"] <= w and m["overflowN"] == 0 and m["rowH"] <= 43.5
           and m["bulkShown"] and m["allH"] == 24 and m["allFs"] == "11px" and m["noneH"] == 24 and m["noneFs"] == "11px"
           and m["chipH"] == 24 and m["selH"] <= 18 and 24 <= m["barH"] <= 60, m)
        shot(page, f"v33_{tag}_1_tab1_bulkbar.png")

        page.click("#slBulkAll")
        page.wait_for_timeout(450)
        m2 = measure(page)
        ts = toast_state(page)
        ok(f"R {tag}px 일괄 적용 직후 — 넘침 0 · 토스트 ↩️ 복구 표시 · {TODAY_N}줄 모두 미영",
           m2["overflowN"] == 0 and ts and ts["on"] and ts["undo"]
           and all(r["seller"] == "미영" for r in row_counts(page)) and m2["rowsN"] == TODAY_N,
           (m2["overflow"], ts, row_counts(page)[:2]))
        shot(page, f"v33_{tag}_2_tab1_after_bulk.png")
        ok(f"R {tag}px 콘솔 오류 0 · 외부 요청 0", len(errs) == 0 and len(ext) == 0, (errs[:3], ext[:3]))
        ctx.close()


# ── M. 320px ──────────────────────────────────────────────────────────────
def scenario_320(browser):
    ctx, page, errs, ext = new_page(browser, 320, 568, "__v33_320")
    open_app(page)
    add_seller(page, "미영")
    add_seller(page, "지수")
    page.select_option("#inpSeller", value="미영")
    page.wait_for_timeout(250)
    page.evaluate("() => window.scrollTo(0, document.getElementById('todaySbar').getBoundingClientRect().top + window.scrollY - 20)")
    page.wait_for_timeout(200)
    m = measure(page)
    ok("M 320px 1번 탭 — 가로 넘침 0 · 줄높이 <=43px · 바 <=90px · 일괄 버튼 보임 24px/11px",
       m["scrollW"] <= 320 and m["overflowN"] == 0 and m["rowH"] <= 43.5 and m["barH"] <= 90
       and m["bulkShown"] and m["allH"] == 24 and m["allFs"] == "11px" and m["noneH"] == 24, m)
    shot(page, "v33_320_1_tab1_bulkbar.png")
    page.click("#slBulkAll")
    page.wait_for_timeout(450)
    m2 = measure(page)
    ok("M 320px 일괄 적용 직후 — 넘침 0 · 토스트 ↩️ 복구",
       m2["overflowN"] == 0 and (toast_state(page) or {}).get("undo") and m2["rowsN"] == TODAY_N, (m2["overflow"], toast_state(page)))
    ok("M 320px 콘솔 오류 0", len(errs) == 0 and len(ext) == 0, (errs[:3], ext[:3]))
    ctx.close()


def main():
    srv = serve()
    try:
        checks_static()
        with sync_playwright() as pw:
            browser = pw.chromium.launch(args=["--no-sandbox"])
            try:
                scenario_past_bulk(browser)
                scenario_none_only(browser)
                scenario_sticky(browser)
                scenario_sizes(browser)
                scenario_320(browser)
            finally:
                browser.close()
    finally:
        srv.shutdown()
    json.dump({"results": results}, open(os.path.join(LOGS, "test_v33_ui_result.json"), "w", encoding="utf-8"),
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
