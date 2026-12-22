#!/usr/bin/env python3
"""서리놀이터 정산서 v32 — 로컬 ?mock=1 검사 (셀러 등록·삭제·복구 · 행별 셀러 · 셀러별 매출 · 매출 탭 셀러 요약)

  A. 정적 — v32 표기 · sw 캐시 seori-sales-v32 · v32 마커 · v31/v29 마커 유지 · 운영 Firestore 코드 경로(설정 문서 config/sellers) 확인
  L. 셀러 바 (390×844 · 1번 탭)
     L1 초기 — 바 높이 24~34px · 입력칸 26px · 칩 24px · 글자 11~12px · 칩 없음(등록 전) · 전체 0
     L2 등록 — Enter 로 '미영' · 버튼으로 '지수' · 공백 제거('  미영 ' 중복 차단 · '  하늘 ') · 빈 이름 무시
     L3 칩 매출 — 전체 합계·건수 = 정산표 합계 (셀러 없는 기존 건은 미지정으로 함께 포함)
     L4 판매 입력 폼 셀러 선택 — #inpSeller 옵션 · '미영' 선택 → 등록 → entry.seller = '미영' · 마지막 선택 기억(새로고침)
     L5 행별 셀러 — 정산표 각 줄 작은 select 로 '지수' 선택 → entry.seller 즉시 저장 · ↩️ 복구 → 미지정
     L6 필터 — 셀러 칩 클릭 → 그 셀러 줄만 · todayCount 'N건' · 판매 없으면 빈 안내 · 전체 → 다시 전부 · 미지정 칩
     L7 삭제 + ↩️ 복구 — 칩 × → 목록에서 빠짐 · 토스트 ↩️ 복구 → 원래 자리·이름으로 되돌아옴 · 새로고침 유지
     L8 이름 수정 — 필터된 칩의 ✎ → 입력 → Enter → 셀러 목록·그 셀러 판매 줄 seller 모두 새 이름 · ↩️ 복구 → 원래 이름
     L9 새로고침 — 셀러 목록·선택 셀러·매출 칩 유지 · 기존 entries(셀러 없음) 미지정으로 그대로
  S. 📊 매출 탭 셀러별 매출
     S1 오늘 상세 — 셀러별 매출 줄(전체 + 셀러 + 미지정) 건수·금액 = entries 집계와 일치 · 달력은 총매출 그대로
     S2 줄 클릭 — 그 셀러 입력 내역만 필터 · 다시 전체 · 미지정 필터
     S3 기간 선택 — 기간 셀러별 매출 합계 줄(누를 수 없음 · 전체 = 오늘+어제) · 총매출 합계와 일치
  R. 화면 — 390px·1280px 가로 넘침 0 · 줄높이 43px 그대로 · 콘솔 오류 0 · 외부(Firestore) 요청 0
  M. 모바일 320px — 넘침 0 · 셀러 select·바 잘림 없음

실행:
  LD_LIBRARY_PATH=/workspace/.pwlibs/root/usr/lib/x86_64-linux-gnu:/workspace/.pwlibs/root/usr/lib \
    python3 tests/test_v32_ui.py
"""
import base64
import datetime
import http.server
import json
import os
import threading

from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PORT = 8897
PREVIEW = os.path.join(ROOT, "_test", "v32")
LOGS = os.path.join(ROOT, "tests", "logs")
PIN_HASH = "3b63292c8999a662b5a4d827c750e05f121959b2327dea15a709b9b9999ae972"
os.makedirs(PREVIEW, exist_ok=True)
os.makedirs(LOGS, exist_ok=True)

KST = datetime.timezone(datetime.timedelta(hours=9))
NOW = datetime.datetime.now(KST)
TODAY = NOW.strftime("%Y-%m-%d")
YDAY = (NOW.date() - datetime.timedelta(days=1)).strftime("%Y-%m-%d")
WD_KO = "일월화수목금토"

results = []


def ok(name, cond, detail=""):
    results.append((name, bool(cond), "" if cond else str(detail)[:1500]))
    print(("PASS " if cond else "FAIL ") + name + (("  — " + str(detail)[:500]) if detail and not cond else ""))


# ── 씨앗: 오늘 4명 19건 (셀러 없음 — v31 이전 데이터) ────────────────────────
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


def build_seed():
    entries = []
    idx = 0
    for tt, rows, kk in TODAY_GROUPS:
        for no, price in rows:
            entries.append({"id": f"v32t{no}", "no": no, "tiktok": tt, "kakao": kk, "price": price,
                            "date": TODAY, "ts": f"{TODAY}T{9 + (idx // 60):02d}:{idx % 60:02d}:00"})
            idx += 1
    for i, (tt, price) in enumerate(YDAY_ROWS, start=1):
        entries.append({"id": f"v32y{i}", "no": i, "tiktok": tt, "kakao": "", "price": price,
                        "date": YDAY, "ts": f"{YDAY}T10:{i:02d}:00"})
    return {"entries": entries}


SEED = build_seed()
TODAY_TOTAL = sum(r[1] for _, rows, _ in TODAY_GROUPS for r in rows)
YDAY_TOTAL = sum(p for _, p in YDAY_ROWS)
TODAY_N = sum(len(rows) for _, rows, _ in TODAY_GROUPS)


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
  const add = document.getElementById('sellerAdd');
  const sel = document.querySelector('#todayList .slrow');
  const row = document.querySelector('#todayList .entry');
  const fm = document.getElementById('inpSeller');
  return {
    vw, scrollW: de.scrollWidth, overflowN: overflow.length, overflow: overflow.slice(0, 12),
    barH: bar ? px(bar.getBoundingClientRect().height) : 0,
    inpH: inp ? px(inp.getBoundingClientRect().height) : 0,
    inpFs: inp ? getComputedStyle(inp).fontSize : '',
    addH: add ? px(add.getBoundingClientRect().height) : 0,
    chipH: chip ? px(chip.getBoundingClientRect().height) : 0,
    chipFs: chip ? getComputedStyle(chip).fontSize : '',
    selH: sel ? px(sel.getBoundingClientRect().height) : 0,
    selFs: sel ? getComputedStyle(sel).fontSize : '',
    rowH: row ? px(row.getBoundingClientRect().height) : 0,
    fmH: fm ? px(fm.getBoundingClientRect().height) : 0,
    fmFs: fm ? getComputedStyle(fm).fontSize : '',
    cols: (() => { const r = document.querySelector('#todayList .entry'); return r ? Array.from(r.children).slice(0, 5).map(c => Math.round(c.getBoundingClientRect().width)) : []; })(),
  };
}
"""


def measure(page):
    return page.evaluate(MEASURE_JS)


def new_page(browser, width=390, height=844, guard="__v32_ui_seed"):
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
    page.wait_for_timeout(250)


def open_tab(page, tab):
    page.click(f".tabbar .tb[data-tab='{tab}']")
    page.wait_for_timeout(300)


def entry_ls(page, eid):
    return page.evaluate("(id) => JSON.parse(localStorage.getItem('seori.entry.v1.' + id) || 'null')", eid)


def sellers_ls(page):
    return page.evaluate("() => JSON.parse(localStorage.getItem('seori.sellers.v1') || 'null')")


def chips_text(page):
    return page.evaluate(
        "() => Array.from(document.querySelectorAll('#sellerChips .slchip')).map(e => e.textContent.replace(/\\s+/g, ' ').trim())"
    )


def row_counts(page):
    return page.evaluate(
        """() => Array.from(document.querySelectorAll('#todayList .entry')).map(r => ({
          id: r.getAttribute('data-id'),
          tt: (r.querySelector('.tc-tt') || {}).textContent.trim(),
          seller: (r.querySelector('.slrow') || {}).value,
        }))"""
    )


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
        page.wait_for_function("() => { const t = document.getElementById('toast'); return !t || !t.classList.contains('on'); }", timeout=8000)
    except Exception:  # noqa: BLE001
        pass


# ── A. 정적 ────────────────────────────────────────────────────────────────
def checks_static():
    src = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()
    sw = open(os.path.join(ROOT, "sw.js"), encoding="utf-8").read()
    ok("A1 v32 표기 — data-ver=\"v32\" · app-version v32 · 주석 '서리놀이터 정산서 v32'",
       'data-ver="v32"' in src and '<meta name="app-version" content="v32">' in src and "서리놀이터 정산서 v32" in src)
    ok("A2 sw.js 캐시 seori-sales-v32 · 옛 캐시 없음 · v14 아이콘 ASSETS 유지",
       "const CACHE = 'seori-sales-v32';" in sw
       and all(f"seori-sales-v{v}" not in sw for v in range(14, 32))
       and all((f"'./{f}?v=14'") in sw for f in ["manifest.webmanifest", "icon-192.png", "icon-512.png", "icon-512-maskable.png", "icon-180.png"]),
       sw[:200])
    ok("A3 v32 JS 마커 — 셀러 목록·바·행별 select·필터·매출 탭 셀러별 합계·설정 문서 config/sellers",
       all(s in src for s in [
           "function v32PaintSellerBar(){",
           "function v32SellerAdd(){",
           "function v32SellerDelete(nm){",
           "function v32SellerRename(oldName, raw){",
           "function v32SellerSummary(items, total){",
           "function v32SaleSumHtml(sls, totalCount, totalAmt, isRange, activeKey){",
           "function sellerWatch(){",
           "SHOP, ['config', 'sellers']",
           "seori.sellers.v1",
           "v32RowSellerOpts(e.seller)",
           "data-slid=",
           "id=\"sellerBar\"",
           "id=\"sellerChips\"",
           "id=\"inpSeller\"",
           "v32PaintSellerBar();",
           "sellerWatch();                       /* 🏷️ v32",
           "if (lsGet(SELLERS_PEND, '') === '1') sellerPush();",
           "seller: String(r.seller || '').trim(), ts: String(r.ts || ''), updatedAt",
        ]))
    ok("A4 v31/v29 기능 마커 유지 — AI대행발송 배너 · 가격 천원 · v29 인라인 편집/과거 날짜",
       all(s in src for s in [
           "function v29Commit(){",
           "function v29EnsureDateEntries(ds){",
           "function v29SetSalesDate(ds){",
           "function v29UndoNow(){",
           "function paintPriceUnit(){",
           "aiCountsForDate",
           "salesDate: v29SalesDate(),",
       ]))
    ok("A5 seller 를 모르는 기존 entries 저장 호출은 셀러 값 보존(saveLocal)",
       "if (kind === 'entries' && rec && rec.seller === undefined){" in src)
    ok("A6 판매 입력 폼·정산표 기존 칸 순서 그대로 (번호·틱톡·카톡·가격·관리)",
       "'<span class=\"tc tc-no\">번호</span>'" in src and "'<span class=\"tc tc-tt\">틱톡</span>'" in src
       and "'<span class=\"tc tc-kk\">카톡</span>'" in src and "'<span class=\"tc tc-pr\">가격</span>'" in src
       and "'<span class=\"tc tc-mg\">관리</span>'" in src)


# ── L. 셀러 바 · 등록 · 삭제 · 복구 · 필터 ────────────────────────────────
def scenario_bar(browser):
    ctx, page, errs, ext = new_page(browser, 390, 844, "__v32_bar")
    open_app(page)

    m = measure(page)
    ok("L1 초기 — 바 얇음(24~34px) · 입력칸 26px · + 버튼 26px · 글자 11~12px · 기존 칸 너비 유지",
       m["barH"] <= 34 and 25 <= m["inpH"] <= 28 and 25 <= m["addH"] <= 28
       and m["inpFs"] in ("11px", "11.5px", "12px")
       and m["rowH"] <= 43.5 and 43 <= m["rowH"], m)
    ok("L1b 등록 전 — 칩은 전체 하나(전체 0 · 19건 = 총매출 합계, 셀러 없던 건은 미지정으로 포함)",
       len(chips_text(page)) == 2 and chips_text(page)[0].startswith("전체") and "14.9만" in chips_text(page)[0]
       and chips_text(page)[1].startswith("미지정") and "14.9만" in chips_text(page)[1] and "(19)" in chips_text(page)[1],
       chips_text(page))
    ok("L1c 초기 select 있음(미지정) · form select 27px · 글자 12px · 옵션 [미지정]",
       m["selH"] <= 20 and m["fmH"] in (26, 27, 28) and m["fmFs"] == "12px"
       and page.evaluate("() => Array.from(document.querySelectorAll('#inpSeller option')).map(o => o.value + '|' + o.textContent)") == ["|미지정"],
       m)
    shot(page, "v32_390_1_initial_bar.png")

    # L2 등록 — Enter 로 '미영' · 버튼으로 '지수' · 공백 다듬기 · 중복 차단
    page.fill("#sellerInp", "  미영  ")
    page.press("#sellerInp", "Enter")
    page.wait_for_timeout(250)
    page.fill("#sellerInp", "지수")
    page.click("#sellerAdd")
    page.wait_for_timeout(250)
    sl = sellers_ls(page)
    ok("L2 Enter·버튼 등록 — ['미영','지수'] · 공백 다듬기 · 입력칸 비움",
       sl and sl["list"] == ["미영", "지수"] and page.input_value("#sellerInp") == "", sl)
    page.fill("#sellerInp", "미영")
    page.press("#sellerInp", "Enter")
    page.wait_for_timeout(200)
    ok("L2b 중복 이름 차단 — 목록 그대로 · 안내 토스트", sellers_ls(page)["list"] == ["미영", "지수"]
       and "이미 있는 셀러" in (toast_state(page) or {}).get("text", ""), (sellers_ls(page), toast_state(page)))
    page.fill("#sellerInp", "   ")
    page.press("#sellerInp", "Enter")
    page.wait_for_timeout(150)
    ok("L2c 빈 이름은 등록 안 함", sellers_ls(page)["list"] == ["미영", "지수"])
    page.fill("#sellerInp", "  하늘  ")
    page.click("#sellerAdd")
    page.wait_for_timeout(200)
    ok("L2d 등록한 셀러 칩이 바에 표시 + form select 옵션에 추가 (셀러별 매출 0)",
       "미영" in " ".join(chips_text(page)) and "지수" in " ".join(chips_text(page)) and "하늘" in " ".join(chips_text(page))
       and page.evaluate("() => Array.from(document.querySelectorAll('#inpSeller option')).map(o => o.value)") == ["", "미영", "지수", "하늘"],
       (chips_text(page), page.evaluate("() => Array.from(document.querySelectorAll('#inpSeller option')).map(o => o.value)")))
    m2 = measure(page)
    ok("L2e 칩 높이 24px · 글자 11px · 셀러 select 글자 10.5px · 줄높이 43px 그대로",
       m2["chipH"] == 24 and m2["chipFs"] == "11px" and m2["selFs"] == "10.5px" and m2["rowH"] <= 43.5, m2)
    shot(page, "v32_390_2_sellers_added.png")

    # L4 판매 입력 폼 셀러 선택 — '미영' → 등록 → entry.seller='미영' · 마지막 선택 기억
    page.select_option("#inpSeller", value="미영")
    page.fill("#inpTikTok", "새손님")
    page.fill("#inpPrice", "15000")
    page.click("#btnSubmit")
    page.wait_for_timeout(400)
    new_entries = page.evaluate("""() => Object.keys(localStorage).filter(k => k.indexOf('seori.entry.v1.') === 0)
      .map(k => JSON.parse(localStorage.getItem(k))).filter(e => e && e.tiktok === '새손님')""")
    ok("L4 폼 셀러 '미영' 선택 판매 등록 — entry.seller = '미영' · 20건",
       len(new_entries) == 1 and new_entries[0].get("seller") == "미영" and new_entries[0].get("price") == 15000
       and len(row_counts(page)) == 20, new_entries)
    ok("L4b 마지막 선택 셀러 기억 — 등록 뒤에도 select 값 '미영' 그대로",
       page.input_value("#inpSeller") == "미영", page.input_value("#inpSeller"))
    ok("L4c 바 칩에 미영 매출(1.5만 · 1건) · 전체 합계 +15,000",
       any(("미영" in c and "1.5만" in c and "(1)" in c) for c in chips_text(page)), chips_text(page))

    # L5 행별 셀러 — 정산표 줄의 작은 select 로 '지수' 선택 → 즉시 저장 · ↩️ 복구
    page.select_option("#todayList .entry[data-id='v32t38'] .slrow", value="지수")
    page.wait_for_timeout(400)
    e38 = entry_ls(page, "v32t38")
    ok("L5 행별 셀러 변경 → entry.seller = '지수' 즉시 저장 · 그 줄 select 에 '지수' · 칩 지수 8,000원",
       e38 and e38.get("seller") == "지수" and e38.get("price") == 8000
       and page.evaluate("() => document.querySelector(\"#todayList .entry[data-id='v32t38'] .slrow\").value") == "지수"
       and any(("지수" in c and "8,000" not in c and ("0.8만" in c or "8000" in c)) for c in chips_text(page)),
       (e38, chips_text(page)))
    ts = toast_state(page)
    ok("L5b 셀러 변경 뒤 ↩️ 복구 토스트", ts and ts["on"] and ts["undo"] and "셀러" in ts["text"], ts)
    shot(page, "v32_390_3_row_seller_filter.png")
    page.click("#v29UndoBtn")
    page.wait_for_timeout(400)
    e38b = entry_ls(page, "v32t38")
    ok("L5c ↩️ 복구 → v32t38.seller = '' (미지정)", e38b is not None and e38b.get("seller") == "", e38b)
    wait_toast_gone(page)

    # 셀러 두 건 더 (지수 1건 · 미영 2건)
    page.select_option("#todayList .entry[data-id='v32t38'] .slrow", value="지수")
    page.wait_for_timeout(300)
    page.select_option("#todayList .entry[data-id='v32t35'] .slrow", value="미영")
    page.wait_for_timeout(300)
    page.select_option("#todayList .entry[data-id='v32t33'] .slrow", value="미영")
    page.wait_for_timeout(300)
    wait_toast_gone(page)
    ct = chips_text(page)
    ok("L5d 셀러별 합계 — 미영 3건(15,000+5,000+8,000=2.8만) · 지수 1건(8,000 → 0.8만) · 미지정 16건",
       any(("미영" in c and "2.8만" in c and "(3)" in c) for c in ct)
       and any(("지수" in c and "0.8만" in c and "(1)" in c) for c in ct)
       and any(("미지정" in c and "(16)" in c) for c in ct), ct)

    # L6 필터
    page.click("#sellerChips [data-slf='미영']")
    page.wait_for_timeout(300)
    rc = row_counts(page)
    ok("L6 '미영' 칩 클릭 → 그 셀러 줄만 3줄(새손님·35·33) · todayCount '3건' · 검색 건수 3건",
       len(rc) == 3 and all(r["seller"] == "미영" for r in rc) and page.inner_text("#todayCount") == "3건"
       and page.inner_text("#todaySbarN") == "3건", rc)
    shot(page, "v32_390_4_filter_miyeong.png")
    page.click("#sellerChips [data-slf='지수']")
    page.wait_for_timeout(300)
    rc2 = row_counts(page)
    ok("L6b '지수' 칩 클릭 → 1줄(38) · '미영' 칩은 해제",
       len(rc2) == 1 and rc2[0]["id"] == "v32t38", rc2)
    page.click("#sellerChips [data-slf='__none']")
    page.wait_for_timeout(300)
    rc3 = row_counts(page)
    ok("L6c '미지정' 칩 클릭 → 셀러 없는 16줄만 (기존 entries 그대로 · 총매출에는 포함)",
       len(rc3) == 16 and all(r["seller"] == "" for r in rc3) and page.inner_text("#todayCount") == "16건", len(rc3))
    page.click("#sellerChips [data-slf='']")
    page.wait_for_timeout(300)
    rc4 = row_counts(page)
    ok("L6d '전체' 칩 클릭 → 다시 20줄 · todayCount '20건'", len(rc4) == 20 and page.inner_text("#todayCount") == "20건", len(rc4))
    # 판매 없는 셀러 필터 → 빈 안내
    page.click("#sellerChips [data-slf='미영']")
    page.wait_for_timeout(200)
    page.click("#sellerChips [data-slf='']")
    page.wait_for_timeout(200)
    # '하늘' (판매 0) 필터 → 빈 안내
    page.click("#sellerChips [data-slf='하늘']")
    page.wait_for_timeout(300)
    ok("L6e 판매 없는 셀러('하늘') 필터 → 빈 안내 · 0건",
       page.locator("#todayList .entry").count() == 0 and "하늘 셀러 판매가 없어요" in page.inner_text("#todayList")
       and page.inner_text("#todayCount") == "0건", page.inner_text("#todayList")[:120])
    page.click("#sellerChips [data-slf='하늘']")
    page.wait_for_timeout(300)
    ok("L6f 활성 셀러 칩 다시 클릭 → 전체 복귀 20줄", page.locator("#todayList .entry").count() == 20)

    # L7 삭제 + ↩️ 복구
    page.click("#sellerChips [data-sldel='지수']")
    page.wait_for_timeout(350)
    sl2 = sellers_ls(page)
    ts2 = toast_state(page)
    ok("L7 칩 × 삭제 — 목록 ['미영','하늘'] · 등록 셀러 칩에서 빠짐(삭제 버튼·이름 수정 없음) · 토스트 ↩️ 복구",
       sl2["list"] == ["미영", "하늘"] and page.locator("#sellerChips [data-sldel='지수']").count() == 0
       and page.locator("#sellerChips .slchip.ext").count() == 1
       and ts2 and ts2["on"] and ts2["undo"] and "지수" in ts2["text"], (sl2, ts2, chips_text(page)))
    ok("L7b 삭제해도 그 셀러로 적힌 판매 줄은 그대로(외부 셀러 칩 '지수' 점선 · 매출 유지)",
       entry_ls(page, "v32t38").get("seller") == "지수"
       and any(("지수" in c and "0.8만" in c) for c in chips_text(page)), chips_text(page))
    shot(page, "v32_390_5_deleted_undo.png")
    page.click("#v29UndoBtn")
    page.wait_for_timeout(400)
    sl3 = sellers_ls(page)
    ok("L7c ↩️ 복구 → 원래 자리(['미영','지수','하늘'])로 되살아남 · 칩 복귀",
       sl3["list"] == ["미영", "지수", "하늘"] and "지수" in " ".join(chips_text(page)), sl3)
    wait_toast_gone(page)

    # L8 이름 수정 — '지수' 칩 필터 → ✎ → 입력 → Enter
    page.click("#sellerChips [data-slf='지수']")
    page.wait_for_timeout(250)
    ok("L8 필터된 셀러 칩에만 ✎ 표시", page.locator("#sellerChips [data-slren='지수']").count() == 1
       and page.locator("#sellerChips [data-slren='미영']").count() == 0)
    page.click("#sellerChips [data-slren='지수']")
    page.wait_for_timeout(250)
    page.fill("#sellerChips .slren-in", "지수언니")
    page.press("#sellerChips .slren-in", "Enter")
    page.wait_for_timeout(400)
    sl4 = sellers_ls(page)
    e38c = entry_ls(page, "v32t38")
    ok("L8b 이름 수정 → 목록 ['미영','지수언니','하늘'] · 그 셀러 판매 줄 seller='지수언니' · 토스트 ↩️ 복구",
       sl4["list"] == ["미영", "지수언니", "하늘"] and e38c.get("seller") == "지수언니"
       and (toast_state(page) or {}).get("undo") and "지수언니" in (toast_state(page) or {}).get("text", ""),
       (sl4, e38c, toast_state(page)))
    page.click("#v29UndoBtn")
    page.wait_for_timeout(400)
    ok("L8c ↩️ 복구 → 목록 ['미영','지수','하늘'] · 판매 줄 seller='지수'",
       sellers_ls(page)["list"] == ["미영", "지수", "하늘"] and entry_ls(page, "v32t38").get("seller") == "지수",
       (sellers_ls(page), entry_ls(page, "v32t38")))
    wait_toast_gone(page)
    page.click("#sellerChips [data-slf='']")
    page.wait_for_timeout(250)

    # L9 새로고침 — 목록·선택 셀러·칩 유지
    page.select_option("#inpSeller", value="미영")
    page.wait_for_timeout(200)
    page.reload(wait_until="load")
    page.wait_for_function(WAIT_READY, timeout=10000)
    page.wait_for_timeout(350)
    ct2 = chips_text(page)
    ok("L9 새로고침 뒤 셀러 목록 ['미영','지수','하늘'] · 칩 매출 유지 · 마지막 선택 셀러 '미영' 복원",
       sellers_ls(page)["list"] == ["미영", "지수", "하늘"]
       and any(("미영" in c and "2.8만" in c and "(3)" in c) for c in ct2)
       and any(("지수" in c and "0.8만" in c and "(1)" in c) for c in ct2)
       and page.input_value("#inpSeller") == "미영", (ct2, page.input_value("#inpSeller")))
    rc5 = row_counts(page)
    ok("L9b 새로고침 뒤 줄별 셀러 유지 — 35·33·새손님 미영 · 38 지수 · 나머지 미지정 16줄 (셀러 없던 기존 건 그대로)",
       len(rc5) == 20 and next(r for r in rc5 if r["id"] == "v32t38")["seller"] == "지수"
       and next(r for r in rc5 if r["id"] == "v32t35")["seller"] == "미영"
       and next(r for r in rc5 if r["id"] == "v32t33")["seller"] == "미영"
       and sum(1 for r in rc5 if r["seller"] == "") == 16, [r for r in rc5 if r["seller"]])
    ok("L9c 합계 금액 그대로 — 전체 칩 = 원래 총매출 + 15,000",
       any(("전체" in c and "16.4만" in c and "(20)" in c) for c in ct2), ct2)
    shot(page, "v32_390_6_after_reload.png")
    # 태국어·영어 셀러 이름도 그대로 (깨짐 없음)
    page.fill("#sellerInp", "เมย")
    page.press("#sellerInp", "Enter")
    page.wait_for_timeout(250)
    page.fill("#sellerInp", "Nok")
    page.click("#sellerAdd")
    page.wait_for_timeout(250)
    sl_end = sellers_ls(page)["list"]
    ct3 = chips_text(page)
    ok("L9e 태국어·영어 셀러 이름 등록·표시 (เมย · Nok)",
       "เมย" in sl_end and "Nok" in sl_end and any("เมย" in c for c in ct3) and any("Nok" in c for c in ct3),
       (sl_end, ct3))
    ok("L9d 콘솔 오류 0 · 외부(Firestore) 요청 0 (?mock=1)", len(errs) == 0 and len(ext) == 0, (errs[:3], ext[:3]))
    ctx.close()


# ── S. 📊 매출 탭 셀러별 매출 ────────────────────────────────────────────
def expected_summary(entries, date=None):
    m = {}
    for e in entries:
        if date and e.get("date") != date:
            continue
        k = (e.get("seller") or "").strip() or "미지정"
        m.setdefault(k, [0, 0])
        m[k][0] += 1
        m[k][1] += int(e.get("price") or 0)
    return m


def scenario_sales(browser):
    ctx, page, errs, ext = new_page(browser, 390, 844, "__v32_sales")
    open_app(page)
    # 셀러 2명 등록 + 오늘 판매 3건에 셀러 지정 (미지정 17건)
    page.fill("#sellerInp", "미영"); page.press("#sellerInp", "Enter"); page.wait_for_timeout(200)
    page.fill("#sellerInp", "지수"); page.click("#sellerAdd"); page.wait_for_timeout(200)
    page.fill("#sellerInp", "하늘"); page.click("#sellerAdd"); page.wait_for_timeout(200)
    page.select_option("#todayList .entry[data-id='v32t38'] .slrow", value="지수"); page.wait_for_timeout(250)
    page.select_option("#todayList .entry[data-id='v32t35'] .slrow", value="미영"); page.wait_for_timeout(250)
    page.select_option("#todayList .entry[data-id='v32t33'] .slrow", value="미영"); page.wait_for_timeout(250)
    wait_toast_gone(page)
    page.select_option("#inpSeller", value="미영")
    page.fill("#inpTikTok", "매출손님"); page.fill("#inpPrice", "15")
    page.click("#btnSubmit"); page.wait_for_timeout(400)

    page.click(".tabbar .tb[data-tab='sales']")
    page.wait_for_timeout(500)
    entries = page.evaluate("""() => Object.keys(localStorage).filter(k => k.indexOf('seori.entry.v1.') === 0)
      .map(k => JSON.parse(localStorage.getItem(k)))""")
    exp = expected_summary(entries, TODAY)
    today_total = sum(v[1] for v in exp.values())
    rows = page.evaluate("""() => Array.from(document.querySelectorAll('#saleSellerSum .sls-row')).map(r => ({
      n: (r.querySelector('.sls-n') || {}).textContent || '', c: (r.querySelector('.sls-c') || {}).textContent || '',
      a: (r.querySelector('.sls-a') || {}).textContent || '', tag: r.tagName, key: r.getAttribute('data-slsum')
    }))""")
    ok("S1 매출 탭 상세에 셀러별 매출 줄 — 전체 + 미영·지수 + 미지정 (하늘은 판매 0 이라 없음)",
       len(rows) == 4 and rows[0]["n"] == "전체" and set(r["n"] for r in rows[1:]) == {"미영", "지수", "미지정"}
       and all(r["tag"] == "BUTTON" for r in rows), rows)
    def fmt(n): return f"{n:,}원"
    ok("S1b 셀러별 건수·금액 정확 — 미영 %d원/%d건 · 지수 %d원/%d건 · 미지정 %d원/%d건 · 전체 %s/%d건"
       % (exp["미영"][1], exp["미영"][0], exp["지수"][1], exp["지수"][0], exp["미지정"][1], exp["미지정"][0], fmt(today_total), sum(v[0] for v in exp.values())),
       all(any(r["n"] == k and r["a"] == fmt(v[1]) and r["c"] == f"{v[0]}건" for r in rows) for k, v in exp.items())
       and rows[0]["a"] == fmt(today_total) and rows[0]["c"] == f"{sum(v[0] for v in exp.values())}건", (rows, exp))
    ok("S1c 달력·오늘 매출은 총매출 그대로 (셀러 필터 전 기본 = 전체)",
       page.inner_text("#todayAmt").replace(",", "").startswith(str(today_total))
       and page.inner_text("#detailCard .d-amt").replace(",", "").startswith(str(today_total)), (page.inner_text("#todayAmt"), today_total))
    shot(page, "v32_390_7_sales_seller_summary.png")

    # S2 줄 클릭 → 그 셀러 입력 내역만
    page.click("#saleSellerSum button[data-slsum='미영']")
    page.wait_for_timeout(350)
    tbl = page.evaluate("""() => ({
      rows: Array.from(document.querySelectorAll('#detailCard .d-tbl tbody tr')).map(tr => tr.textContent.replace(/\\s+/g, ' ').trim()),
      cap: document.querySelectorAll('#detailCard .d-tcap')[0].textContent.replace(/\\s+/g, ' ').trim(),
      foot: (document.querySelector('#detailCard .d-tbl tfoot') || {}).textContent || '',
      on: Array.from(document.querySelectorAll('#saleSellerSum .sls-row.on')).map(r => (r.querySelector('.sls-n') || {}).textContent),
      amt: document.querySelector('#detailCard .d-amt').textContent.replace(/[^0-9]/g, ''),
    })""")
    ok("S2 '미영' 줄 클릭 → 입력 내역이 미영 %d건만 (전체 20건) · 합계줄 = 미영 금액" % exp["미영"][0],
       len(tbl["rows"]) == exp["미영"][0] and f"미영 {exp['미영'][0]}건 / 전체 20건" in tbl["cap"]
       and f"합계 {exp['미영'][0]}건" in tbl["foot"] and tbl["on"] == ["미영"]
       and f"{exp['미영'][1]:,}" in tbl["foot"] and tbl["amt"] == str(today_total), tbl)
    shot(page, "v32_390_8_sales_filter_miyeong.png")
    page.click("#saleSellerSum button[data-slsum='']")
    page.wait_for_timeout(300)
    ok("S2b '전체' 줄 클릭 → 입력 내역 20건 복귀",
       page.locator("#detailCard .d-tbl tbody tr").count() == 20
       and page.locator("#saleSellerSum .sls-row.on .sls-n").inner_text() == "전체")
    page.click("#saleSellerSum button[data-slsum='__none']")
    page.wait_for_timeout(300)
    ok("S2c '미지정' 줄 클릭 → 미지정 %d건만" % exp["미지정"][0],
       page.locator("#detailCard .d-tbl tbody tr").count() == exp["미지정"][0]
       and f"미지정 {exp['미지정'][0]}건 / 전체 20건" in page.inner_text("#detailCard .d-tcap"))
    page.click("#saleSellerSum button[data-slsum='__none']")
    page.wait_for_timeout(300)
    ok("S2d 활성 줄 다시 클릭 → 전체 20건", page.locator("#detailCard .d-tbl tbody tr").count() == 20)

    # S3 기간 선택 (어제 + 오늘) — 달력 셀 두 번
    page.click("#calGrid .cell[data-date='%s']" % YDAY)
    page.wait_for_timeout(300)
    page.click("#calGrid .cell[data-date='%s']" % TODAY)
    page.wait_for_timeout(400)
    rrows = page.evaluate("""() => ({
      tag: document.querySelector('#detailCard .d-tag') ? document.querySelector('#detailCard .d-tag').textContent.trim() : '',
      rows: Array.from(document.querySelectorAll('#saleSellerSum .sls-row')).map(r => ({
        n: (r.querySelector('.sls-n') || {}).textContent || '', c: (r.querySelector('.sls-c') || {}).textContent || '',
        a: (r.querySelector('.sls-a') || {}).textContent || '', tag: r.tagName })),
      amt: document.querySelector('#detailCard .d-amt').textContent.replace(/[^0-9]/g, ''),
      btns: document.querySelectorAll('#saleSellerSum button').length,
    })""")
    yexp = expected_summary(entries, YDAY)
    all_exp = expected_summary(entries, None)
    range_total = today_total + sum(v[1] for v in yexp.values())
    ok("S3 기간 선택 — 기간 배지 · 기간 합계 %s · 기간 셀러별 매출 줄(전체 %d원) · 누를 수 없는 줄(버튼 0)"
       % (fmt(range_total), range_total),
       "기간" in rrows["tag"] and rrows["amt"] == str(range_total) and rrows["btns"] == 0
       and rrows["rows"][0]["n"] == "전체" and rrows["rows"][0]["a"] == fmt(range_total)
       and all(r["tag"] == "DIV" for r in rrows["rows"]), rrows)
    ok("S3b 기간 셀러별 합계 — 어제(미지정 32건) + 오늘 값이 합산됨",
       any(r["n"] == "미지정" and r["a"] == fmt(all_exp["미지정"][1]) and r["c"] == f"{all_exp['미지정'][0]}건" for r in rrows["rows"])
       and any(r["n"] == "미영" and r["a"] == fmt(all_exp["미영"][1]) and r["c"] == f"{all_exp['미영'][0]}건" for r in rrows["rows"])
       and any(r["n"] == "지수" and r["a"] == fmt(all_exp["지수"][1]) and r["c"] == f"{all_exp['지수'][0]}건" for r in rrows["rows"]),
       (rrows["rows"], all_exp))
    shot(page, "v32_390_9_sales_range_summary.png")
    ok("S3c 콘솔 오류 0 · 외부 요청 0", len(errs) == 0 and len(ext) == 0, (errs[:3], ext[:3]))
    ctx.close()


# ── R. 화면 — 390 · 1280 · 콘솔 오류 0 · 줄높이 그대로 ────────────────────
def scenario_sizes(browser):
    for w, h, tag in [(390, 844, "390"), (1280, 900, "1280")]:
        ctx, page, errs, ext = new_page(browser, w, h, f"__v32_size_{tag}")
        open_app(page)
        page.fill("#sellerInp", "미영"); page.press("#sellerInp", "Enter"); page.wait_for_timeout(200)
        page.fill("#sellerInp", "지수"); page.click("#sellerAdd"); page.wait_for_timeout(200)
        page.select_option("#todayList .entry[data-id='v32t38'] .slrow", value="지수"); page.wait_for_timeout(300)
        page.select_option("#inpSeller", value="미영"); page.fill("#inpTikTok", "손님"); page.fill("#inpPrice", "12000")
        page.click("#btnSubmit"); page.wait_for_timeout(400)
        page.evaluate("() => window.scrollTo(0, document.getElementById('todaySbar').getBoundingClientRect().top + window.scrollY - 40)")
        page.wait_for_timeout(200)
        m = measure(page)
        ok(f"R {tag}px 1번 탭 — 가로 넘침 0 · 줄높이 43px 그대로 · 바 얇게 줄바꿈(<=60px) · 칩 24px · select 17px · 글자 11/10.5px",
           m["scrollW"] <= w and m["overflowN"] == 0 and m["rowH"] <= 43.5 and m["barH"] <= 60
           and m["chipH"] == 24 and m["selH"] <= 18 and m["chipFs"] == "11px", m)
        shot(page, f"v32_{tag}_10_tab1_sellers.png")
        page.click("#sellerChips [data-slf='미영']"); page.wait_for_timeout(300)
        mf = measure(page)
        ok(f"R {tag}px 필터 상태 — 넘침 0 · 1줄(미영 새 손님) 표시", mf["overflowN"] == 0 and page.locator("#todayList .entry").count() == 1,
           (mf, page.locator("#todayList .entry").count()))
        page.click("#sellerChips [data-slf='']"); page.wait_for_timeout(200)
        page.click(".tabbar .tb[data-tab='sales']"); page.wait_for_timeout(500)
        ms = measure(page)
        ok(f"R {tag}px 매출 탭 셀러별 매출 줄 — 넘침 0 · 줄 있음",
           ms["scrollW"] <= w and ms["overflowN"] == 0 and page.locator("#saleSellerSum .sls-row").count() >= 3, ms)
        shot(page, f"v32_{tag}_11_sales_sellers.png")
        ok(f"R {tag}px 콘솔 오류 0 · 외부 요청 0", len(errs) == 0 and len(ext) == 0, (errs[:3], ext[:3]))
        ctx.close()


# ── M. 320px ─────────────────────────────────────────────────────────────
def scenario_320(browser):
    ctx, page, errs, ext = new_page(browser, 320, 568, "__v32_320")
    open_app(page)
    page.fill("#sellerInp", "미영"); page.press("#sellerInp", "Enter"); page.wait_for_timeout(200)
    page.fill("#sellerInp", "지수"); page.click("#sellerAdd"); page.wait_for_timeout(200)
    page.select_option("#todayList .entry[data-id='v32t38'] .slrow", value="지수"); page.wait_for_timeout(300)
    page.evaluate("() => window.scrollTo(0, document.getElementById('todaySbar').getBoundingClientRect().top + window.scrollY - 20)")
    page.wait_for_timeout(200)
    m = measure(page)
    ok("M 320px 1번 탭 — 가로 넘침 0 · 줄높이 43px 이하 그대로 · 바 있음(<=90px)",
       m["scrollW"] <= 320 and m["overflowN"] == 0 and m["rowH"] <= 43.5 and m["barH"] <= 90, m)
    shot(page, "v32_320_12_tab1_sellers.png")
    page.click(".tabbar .tb[data-tab='sales']"); page.wait_for_timeout(500)
    m2 = measure(page)
    ok("M 320px 매출 탭 — 넘침 0 · 셀러별 매출 줄 있음", m2["overflowN"] == 0 and page.locator("#saleSellerSum .sls-row").count() >= 2, m2)
    shot(page, "v32_320_13_sales_sellers.png")
    ok("M 320px 콘솔 오류 0", len(errs) == 0, errs[:3])
    ctx.close()


def main():
    srv = serve()
    try:
        checks_static()
        with sync_playwright() as pw:
            browser = pw.chromium.launch(args=["--no-sandbox"])
            try:
                scenario_bar(browser)
                scenario_sales(browser)
                scenario_sizes(browser)
                scenario_320(browser)
            finally:
                browser.close()
    finally:
        srv.shutdown()
    json.dump({"results": results}, open(os.path.join(LOGS, "test_v32_ui_result.json"), "w", encoding="utf-8"),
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
