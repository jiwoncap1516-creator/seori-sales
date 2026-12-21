#!/usr/bin/env python3
"""서리놀이터 정산서 v20 — 1·2·3번 탭 공통 40px 슬림 상단 고정 검색바(.sbar) 검증

v20 변경 (지원님 승인 시안 `work/_seori_stmt_search_preview/` 그대로 적용)
  ① 3개 탭 공통 `.sbar` CSS — 높이 40px(≤340px 38px) · 둥글기 12px · 1.5px var(--green) 테두리 ·
     흰 바탕 · position:sticky; top:0; z-index:16 · 결과 수 배지(.sb-n) · ✕ 지우기(.sb-x.on)
  ② 1번 탭 `판매 입력` — `오늘 등록 내역` 아래·표 위 `🔍 이름 · 틱톡 · 카톡 · 번호 검색` 바
     · renderToday(): 번호·틱톡·카톡 필터 · 배지 `N건` · 헤더 `N건 찾음` · ✕ 원복
  ③ 2번 탭 `개인정산서` — `손님별 정산서` 아래·카드 위 `🔍 손님 이름 · 틱톡 · 카톡 검색` 바
     · renderStatement(): 이름·틱톡·카톡 필터 · 배지 `N명` · 하루 전체 요약 숫자는 그대로 · ✕ 원복
  ④ 3번 탭 `고객분류표` — 기존 54px `.searchwrap` → 같은 40px `.sbar` (custSearch·custSearchX 유지)
     · applyCustSearch(): 배지 `N명` · 스크롤 상단 고정
  ⑤ sw.js 캐시 `seori-sales-v20`

`?mock=1` (클라우드 접속 0). 씨앗 = 시안과 같은 34명 · 63건 · 상품 합계 1,184,000원 · 최종 1,296,000원.
실행:
  LD_LIBRARY_PATH=/workspace/.pwlibs/root/usr/lib/x86_64-linux-gnu:/workspace/.pwlibs/root/usr/lib \
    python3 tests/test_v20_searchbar.py
"""
import http.server
import json
import os
import threading

from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHOTS = os.path.join(ROOT, "tests", "shots")
LOGS = os.path.join(ROOT, "tests", "logs")
PREVIEW = os.path.join(ROOT, "_test", "v20")
PORT = 8874
BASE = f"http://127.0.0.1:{PORT}"
URL = BASE + "/index.html?mock=1"
results = []

PIN_HASH = "3b63292c8999a662b5a4d827c750e05f121959b2327dea15a709b9b9999ae972"  # sha256('seori:1515')


def ok(name, cond, detail=""):
    results.append((name, bool(cond), "" if cond else str(detail)[:1200]))
    print(("PASS " if cond else "FAIL ") + name + (("  — " + str(detail)[:1200]) if detail and not cond else ""))


def build_groups():
    """시안과 같은 씨앗: 34명 · 63건 · 1,184,000원 (무료배송 6명, 택배비 28명 → 최종 1,296,000원)."""
    first_nos = [2 + i for i in range(26)] + [29 + i for i in range(7)]  # 2..27, 29..35
    second_pool = list(range(36, 64))  # 36..63
    names = [
        ("라미", "RaMi", ""), ("에스텔", "에스텔", "에스텔"), ("스텔라", "스텔라", ""), ("화령", "화령", ""),
        ("딸기", "딸기", ""), ("일광화", "일광화", ""), ("제퍼링", "제퍼링", ""), ("울무", "울무", ""),
        ("소연", "소연", ""), ("지수", "지수", ""), ("지수언니", "", "지수언니"), ("유리", "유리", "유리"),
        ("민지", "민지", ""), ("해피", "", "해피"), ("쏠", "쏠", ""), ("루나", "루나", ""), ("하늘", "하늘", ""),
        ("봄", "", "봄이"), ("별", "별", ""), ("초코", "초코", ""), ("밀크", "밀크", "밀크"), ("단비", "단비", ""),
        ("보리", "보리", ""), ("현주", "현주", ""), ("수빈", "", "수빈"), ("은지", "은지", ""), ("아영", "아영", ""),
        ("세라", "세라", ""), ("나나", "나나", ""), ("모모", "모모", ""), ("케이", "케이", ""), ("한별", "한별", ""),
        ("다온", "다온", ""),
    ]
    groups = [{"name": "마미", "tiktok": "마미", "kakao": "", "nos": [1, 28], "prices": [15000, 4000]}]
    for i in range(33):
        n = names[i]
        groups.append({"name": n[0], "tiktok": n[1], "kakao": n[2], "nos": [first_nos[i]], "prices": []})
    for i in range(28):
        groups[1 + i]["nos"].append(second_pool[i])

    high = {3: 55000, 7: 58000, 12: 60000, 16: 62000, 22: 55000, 27: 60000}  # 무료배송 6명

    def split2(t):
        a = (t // 2) // 1000 * 1000
        return [a, t - a]

    total = 19000
    for gno, t in high.items():
        ps = split2(t)
        groups[gno - 1]["prices"] = ps
        total += sum(ps)
    low2 = [groups[n - 1] for n in range(2, 30) if n not in high]
    single = [groups[n - 1] for n in range(30, 35)]
    single_prices = [20000, 25000, 15000, 30000, 18000]
    for g, p in zip(single, single_prices):
        g["prices"] = [p]
    rem = 1184000 - total - sum(single_prices)
    first = [15000] * len(low2)
    second_sum = rem - sum(first)
    sec = [12000] * len(low2)
    diff = second_sum - sum(sec)
    i = 0
    while diff != 0:
        j = i % len(low2)
        if diff > 0 and sec[j] < 25000:
            sec[j] += 1000
            diff -= 1000
        elif diff < 0 and sec[j] > 4000:
            sec[j] -= 1000
            diff += 1000
        i += 1
    for g, p1, p2 in zip(low2, first, sec):
        g["prices"] = [p1, p2]

    assert len(groups) == 34
    assert sum(len(g["nos"]) for g in groups) == 63
    assert sum(sum(g["prices"]) for g in groups) == 1184000
    return groups


GROUPS = build_groups()
SEED_DATA = json.dumps({"pin": PIN_HASH, "groups": GROUPS}, ensure_ascii=False)

SEED = r"""
(function(){
  try { localStorage.clear(); } catch (e) {}
  var S = SEED_DATA;
  localStorage.setItem('seori.pin.v1', S.pin);
  localStorage.setItem('seori.pinok.v1', S.pin);
  function p2(n){ return (n < 10 ? '0' : '') + n; }
  var d = new Date();
  var TODAY = d.getFullYear() + '-' + p2(d.getMonth() + 1) + '-' + p2(d.getDate());
  S.groups.forEach(function(g){
    g.nos.forEach(function(no, i){
      var id = 'e' + (no < 10 ? '0' : '') + no;
      var hh = 10 + Math.floor(i * 5 + (no % 7));
      var mm = (no * 7) % 60;
      var ts = TODAY + 'T' + p2(Math.min(23, hh)) + ':' + p2(mm) + ':00';
      localStorage.setItem('seori.entry.v1.' + id, JSON.stringify({
        id: id, no: no, date: TODAY,
        tiktok: g.tiktok || '', kakao: g.kakao || '',
        price: g.prices[i], ts: ts, updatedAt: no
      }));
    });
  });
})();
""".replace("SEED_DATA", SEED_DATA)


class Quiet(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **k):
        super().__init__(*a, directory=ROOT, **k)

    def log_message(self, *a):
        pass


def serve():
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", PORT), Quiet)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def open_app(browser, width=390, height=844, errs=None):
    ctx = browser.new_context(viewport={"width": width, "height": height}, device_scale_factor=2,
                              locale="ko-KR", timezone_id="Asia/Seoul", service_workers="block")
    ctx.add_init_script(SEED)
    page = ctx.new_page()
    if errs is not None:
        page.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
    page.goto(URL, wait_until="load")
    page.wait_for_function("() => document.querySelectorAll('#todayList .entry').length >= 60", timeout=8000)
    page.wait_for_timeout(350)
    return ctx, page


def goto_tab(page, tab):
    page.click(f".tabbar .tb[data-tab='{tab}']")
    page.wait_for_timeout(320)


BAR_JS = r"""
(sel) => {
  const px = (v) => Math.round(v * 10) / 10;
  const bar = document.querySelector(sel);
  if (!bar) return null;
  const b = bar.getBoundingClientRect();
  const cs = getComputedStyle(bar);
  const inp = bar.querySelector('.sb-in');
  const nEl = bar.querySelector('.sb-n');
  const xEl = bar.querySelector('.sb-x');
  const ics = inp ? getComputedStyle(inp) : null;
  let phW = null;
  if (inp && ics){
    const c = document.createElement('canvas').getContext('2d');
    c.font = ics.fontWeight + ' ' + ics.fontSize + ' ' + ics.fontFamily;
    phW = Math.ceil(c.measureText(inp.getAttribute('placeholder') || '').width);
  }
  const ir = inp ? inp.getBoundingClientRect() : null;
  return {
    exist: true,
    box: { x: px(b.x), y: px(b.y), w: px(b.width), h: px(b.height), bottom: px(b.bottom) },
    height: px(b.height), radius: cs.borderTopLeftRadius, position: cs.position, top: cs.top, zIndex: cs.zIndex,
    borderW: cs.borderTopWidth, borderC: cs.borderTopColor, bg: cs.backgroundColor, shadow: cs.boxShadow,
    padding: cs.padding, margin: cs.margin, gap: cs.gap,
    input: inp ? { id: inp.id, value: inp.value, placeholder: inp.getAttribute('placeholder'),
                   fontSize: ics.fontSize, weight: ics.fontWeight, w: px(ir.width), h: px(ir.height),
                   phW: phW, fits: phW <= ir.width - 2 } : null,
    badge: nEl ? { id: nEl.id, text: nEl.textContent, fontSize: getComputedStyle(nEl).fontSize,
                   w: px(nEl.getBoundingClientRect().width), h: px(nEl.getBoundingClientRect().height) } : null,
    clearX: xEl ? { id: xEl.id, text: xEl.textContent, on: xEl.classList.contains('on'),
                    w: px(xEl.getBoundingClientRect().width), h: px(xEl.getBoundingClientRect().height) } : null,
    tag: bar.tagName, cls: bar.className
  };
}
"""


def bar_info(page, sel):
    return page.evaluate(BAR_JS, sel)


FIT_JS = r"""
() => {
  const de = document.documentElement;
  const over = [];
  document.querySelectorAll('body *').forEach(el => {
    const r = el.getBoundingClientRect();
    if (r.width === 0 || r.height === 0) return;
    if (getComputedStyle(el).visibility === 'hidden') return;
    if (r.right > window.innerWidth + 1.5 && !el.closest('.tabbar') && !el.closest('.photo-strip'))
      over.push((el.id ? '#' + el.id : el.className || el.tagName) + ':' + Math.round(r.right));
    if (r.left < -1.5 && !el.closest('.tabbar') && !el.closest('.photo-strip'))
      over.push('L:' + (el.id ? '#' + el.id : el.className || el.tagName) + ':' + Math.round(r.left));
  });
  return { sw: de.scrollWidth, iw: window.innerWidth, over: over.slice(0, 8) };
}
"""


def fit(page):
    return page.evaluate(FIT_JS)


STICKY_JS = r"""
([barSel]) => {
  const bar = document.querySelector(barSel);
  const r = bar.getBoundingClientRect();
  return { docTop: Math.round((r.top + window.scrollY) * 10) / 10, top: Math.round(r.top * 10) / 10 };
}
"""


OVERLAP_JS = r"""
([barSel, listSel]) => {
  const px = (v) => Math.round(v * 10) / 10;
  const bar = document.querySelector(barSel).getBoundingClientRect();
  const rows = [...document.querySelectorAll(listSel)].filter(el => {
    if (el.hidden) return false;
    const st = getComputedStyle(el);
    return st.display !== 'none' && st.visibility !== 'hidden';
  });
  const below = rows.filter(el => { const r = el.getBoundingClientRect(); return r.bottom > bar.bottom + 0.5 && r.top < window.innerHeight; });
  const first = below[0] ? below[0].getBoundingClientRect() : null;
  const underBar = rows.filter(el => { const r = el.getBoundingClientRect();
    return r.top < bar.bottom - 0.5 && r.bottom > bar.top + 0.5; }).length;
  return {
    barTop: px(bar.top), barBottom: px(bar.bottom),
    firstTop: first ? px(first.top) : null, firstBottom: first ? px(first.bottom) : null,
    firstText: below[0] ? (below[0].querySelector('.cust-name') || below[0].querySelector('.tc-tt') || {}).textContent || '' : null,
    gap: first ? px(first.top - bar.bottom) : null,
    underBar: underBar
  };
}
"""


def sticky_check(page, bar_sel, list_sel):
    """검색바가 화면 맨 위(top 0)에 붙는지 — 자연 위치→top 0, +160px 더 내려도 top 0."""
    st0 = page.evaluate(STICKY_JS, [bar_sel])
    top_before = page.evaluate("""(sel) => { const r = document.querySelector(sel).getBoundingClientRect();
        return Math.round(r.top*10)/10; }""", bar_sel)
    page.evaluate("(y) => window.scrollTo(0, y)", max(0, st0["docTop"]))
    page.wait_for_timeout(260)
    at = page.evaluate("""(sel) => { const r = document.querySelector(sel).getBoundingClientRect();
        return { top: Math.round(r.top*10)/10, scrollY: Math.round(window.scrollY) }; }""", bar_sel)
    ov1 = page.evaluate(OVERLAP_JS, [bar_sel, list_sel])
    page.evaluate("(y) => window.scrollTo(0, y)", at["scrollY"] + 160)
    page.wait_for_timeout(200)
    after = page.evaluate("""(sel) => { const r = document.querySelector(sel).getBoundingClientRect();
        return { top: Math.round(r.top*10)/10, scrollY: Math.round(window.scrollY) }; }""", bar_sel)
    page.evaluate("(y) => window.scrollTo(0, y)", at["scrollY"])
    page.wait_for_timeout(220)
    return {"docTop": st0["docTop"], "topBefore": top_before, "topAt": at["top"], "scrollAt": at["scrollY"],
            "topAfter160": after["top"], "scrollAfter": after["scrollY"], "overlap": ov1,
            "stuck": abs(at["top"]) <= 0.5 and abs(after["top"]) <= 0.5}


def tab_state(page):
    return page.evaluate(r"""() => ({
      rows: [...document.querySelectorAll('#todayList .entry')].length,
      count: document.querySelector('#todayCount').textContent,
      badge: document.querySelector('#todaySbarN') ? document.querySelector('#todaySbarN').textContent : null,
      xOn: document.querySelector('#todaySearchX') ? document.querySelector('#todaySearchX').classList.contains('on') : null,
      val: document.querySelector('#todaySearch') ? document.querySelector('#todaySearch').value : null,
      nos: [...document.querySelectorAll('#todayList .entry .tc-no')].map(e => e.textContent.trim()),
      empty: (document.querySelector('#todayList .empty') || {}).textContent || '',
      focus: document.activeElement ? document.activeElement.id : ''
    })""")


def stmt_state(page):
    return page.evaluate(r"""() => ({
      cards: [...document.querySelectorAll('#stmtList .stmt')].length,
      names: [...document.querySelectorAll('#stmtList .stmt .cust-name')].map(e => e.textContent),
      badge: document.querySelector('#stmtSbarN') ? document.querySelector('#stmtSbarN').textContent : null,
      xOn: document.querySelector('#stmtSearchX') ? document.querySelector('#stmtSearchX').classList.contains('on') : null,
      val: document.querySelector('#stmtSearch') ? document.querySelector('#stmtSearch').value : null,
      empty: (document.querySelector('#stmtList .empty') || {}).textContent || '',
      total: document.querySelector('#stmtTotal').textContent,
      final: document.querySelector('#stmtFinal').textContent,
      count: document.querySelector('#stmtCount').textContent,
      people: document.querySelector('#stmtPeople').textContent,
      focus: document.activeElement ? document.activeElement.id : ''
    })""")


def cust_state(page):
    return page.evaluate(r"""() => ({
      all: [...document.querySelectorAll('#custList .cust, #custAllList .cust')].length,
      shown: [...document.querySelectorAll('#custList .cust, #custAllList .cust')].filter(c => !c.hidden && c.offsetParent !== null).length,
      names: [...document.querySelectorAll('#custList .cust, #custAllList .cust')].filter(c => !c.hidden && c.offsetParent !== null).map(c => c.querySelector('.cust-name').textContent),
      badge: document.querySelector('#custSbarN') ? document.querySelector('#custSbarN').textContent : null,
      xOn: document.querySelector('#custSearchX') ? document.querySelector('#custSearchX').classList.contains('on') : null,
      val: document.querySelector('#custSearch') ? document.querySelector('#custSearch').value : null,
      head: document.querySelector('#custCount').textContent,
      nohit: !!document.querySelector('#custNoHit')
    })""")


def shot(page, name):
    p = os.path.join(PREVIEW, name)
    page.screenshot(path=p)
    print("SHOT", p)
    return p


def main():
    for d in (SHOTS, LOGS, PREVIEW):
        os.makedirs(d, exist_ok=True)
    srv = serve()
    report = {"static": {}, "desktop": {}, "narrow": {}}
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(args=["--no-sandbox"])
            src = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()
            sw = open(os.path.join(ROOT, "sw.js"), encoding="utf-8").read()

            # ═══════════════════════════════════════════════════════════
            # A. 정적 검사
            # ═══════════════════════════════════════════════════════════
            print("\n===== A. 정적 검사 =====")
            ok("정적 — sw.js 캐시 seori-sales-v29 · 옛 v23~v14 캐시 없음 · v14 아이콘 ?v=14 ASSETS 유지",
               "const CACHE = 'seori-sales-v29';" in sw
               and all(f"seori-sales-v{n}" not in sw for n in (28, 27, 26, 25, 24, 23, 22, 21, 20, 19, 18, 17, 16, 15, 14))
               and all((f"'./{f}?v=14'") in sw for f in
                       ["manifest.webmanifest", "icon-192.png", "icon-512.png", "icon-512-maskable.png", "icon-180.png"]), "")
            ok("정적 — .sbar CSS (40px · radius 12px · 1.5px var(--green) · 흰 바탕 · sticky top:0 · z-index:16)",
               all(x in src for x in [
                   ".sbar{",
                   "position:-webkit-sticky;position:sticky;top:0;z-index:16;",
                   "display:flex;align-items:center;gap:5px;height:40px;margin:6px 0 8px;padding:0 5px 0 10px;",
                   "border-radius:12px;border:1.5px solid var(--green);background:#fff;box-shadow:var(--shadow);",
                   ".sbar:focus-within{box-shadow:0 0 0 3px rgba(28,107,76,.16);}",
                   ".sbar .sb-ic{flex:0 0 auto;font-size:14px;line-height:1;}",
                   "font-size:15px;font-weight:700;color:var(--ink);letter-spacing:-.01em;",
                   ".sbar .sb-in::placeholder{color:#B0A488;font-weight:600;}",
                   "min-width:42px;text-align:center;padding:2px 7px;border-radius:999px;",
                   "background:var(--green-soft);color:var(--green-d);font-size:12.5px;font-weight:900;line-height:1.35;",
                   ".sbar .sb-x{", "width:26px;height:26px;border-radius:50%;",
                   ".sbar .sb-x.on{background:var(--green-soft);border-color:rgba(28,107,76,.32);color:var(--green-d);}",
                   "#custSbar{margin-top:12px;}",
                   "@media (max-width:340px){", ".sbar{height:38px;padding:0 4px 0 8px;gap:4px;}",
                   ".sbar .sb-in{font-size:13.5px;}", ".sbar .sb-n{min-width:36px;padding:2px 6px;font-size:11.5px;}",
                   ".sbar .sb-x{width:24px;height:24px;font-size:10px;}"]), "")
            ok("정적 — 3개 탭 마크업 (todaySbar·stmtSbar·custSbar · 입력·배지·✕ id · placeholder)",
               all(x in src for x in [
                   'id="todaySbar"', 'id="todaySearch"', 'id="todaySbarN"', 'id="todaySearchX"',
                   'id="stmtSbar"', 'id="stmtSearch"', 'id="stmtSbarN"', 'id="stmtSearchX"',
                   'id="custSbar"', 'id="custSearch"', 'id="custSbarN"', 'id="custSearchX"',
                   'placeholder="이름 · 틱톡 · 카톡 · 번호 검색"',
                   'placeholder="손님 이름 · 틱톡 · 카톡 검색"']), "")
            ok("정적 — 기존 3번 탭 searchwrap 마크업 제거 · custSearch/custSearchX id 유지",
               'class="searchwrap"' not in src and 'class="searchin"' not in src
               and '이름 또는 카톡 닉네임 검색' not in src
               and 'id="custSearch"' in src and 'id="custSearchX"' in src, "")
            ok("정적 — JS 필터 마커 (todayQuery·todayHit·stmtQuery·stmtHit·배지 갱신·요약 전체 기준 유지·리스너)",
               all(x in src for x in [
                   "var todayQuery = '';", "function todayHit(e, q)",
                   "if ($('#todaySbarN')) $('#todaySbarN').textContent = list.length + '건';",
                   "if ($('#todaySearchX')) $('#todaySearchX').classList.toggle('on', !!q);",
                   "'<div class=\"empty\"><b>🔍</b>찾는 내역이 없어요.<br>이름·틱톡·카톡·번호를 다시 확인해 주세요.</div>'",
                   "var stmtQuery = '';", "function stmtHit(g, q)",
                   "var allGroups = groupEntries(list).sort(function(a, b){",
                   "var total = allGroups.reduce(function(a, g){ return a + g.total; }, 0);",
                   "var finalTotal = allGroups.reduce(function(a, g){ return a + depositOf(g.total); }, 0);",
                   "$('#stmtPeople').textContent = allGroups.length + '명';",
                   "if ($('#stmtSbarN')) $('#stmtSbarN').textContent = groups.length + '명';",
                   "if ($('#stmtSearchX')) $('#stmtSearchX').classList.toggle('on', !!q);",
                   "'<div class=\"empty\"><b>🔍</b>찾는 손님이 없어요.<br>손님 이름·틱톡·카톡을 다시 확인해 주세요.</div>'",
                   "if ($('#custSbarN')) $('#custSbarN').textContent = (q ? shown : custGroups.length) + '명';",
                   "var ts = $('#todaySearch');", "var tx = $('#todaySearchX');",
                   "var ss = $('#stmtSearch');", "var sx = $('#stmtSearchX');",
                   "todayQuery = (this.value || '').trim().toLowerCase();",
                   "stmtQuery = (this.value || '').trim().toLowerCase();"]), "")
            ok("정적 — v19 사진 영구 저장·v18 이하 마커 유지 (회귀)",
               all(x in src for x in ["var PH_DB_NAME = 'seori_photos_v1';", "function phPersistKeys()",
                                      "var RESTORE_GUARD_UNTIL = 0;", "function refreshPhotosForDate(ds, rebuild)",
                                      "if (g && g.key) return d + '|g:' + String(g.key);",
                                      'background:#FFF6DF;border:2px solid #D9A84E;color:#3A2A12;', 'id="calGrid"']), "")

            # ═══════════════════════════════════════════════════════════
            # B. 390px — 1·2·3번 탭 검색바 · 필터 · sticky · 넘침/겹침
            # ═══════════════════════════════════════════════════════════
            print("\n===== B. 390px 3탭 검색바 =====")
            errs = []
            ctx, page = open_app(browser, 390, 844, errs=errs)
            try:
                # ── 1번 탭 ──────────────────────────────────────────────
                b1 = bar_info(page, "#todaySbar")
                t1 = tab_state(page)
                ok("390 1번 탭 — .sbar 존재 · 높이 40px · 둥글기 12px · sticky top:0 z-index:16 · 진초록 테두리(CSS 1.5px) · 흰 바탕",
                   b1 and b1["height"] == 40 and b1["radius"] == "12px" and b1["position"] == "sticky"
                   and b1["top"] == "0px" and b1["zIndex"] == "16" and b1["borderW"] in ("1px", "1.5px")
                   and b1["borderC"] == "rgb(28, 107, 76)" and b1["bg"] == "rgb(255, 255, 255)"
                   and b1["input"]["fontSize"] == "15px" and b1["input"]["weight"] == "700"
                   and b1["badge"]["fontSize"] == "12.5px" and b1["clearX"]["w"] == 26, b1)
                sig1 = (b1["height"], b1["radius"], b1["position"], b1["top"], b1["zIndex"], b1["bg"])
                ok("390 1번 탭 — 기본 63건 · 배지 63건 · 플레이스홀더 잘림 없음 · ✕ 꺼짐",
                   t1["rows"] == 63 and t1["badge"] == "63건" and t1["count"] == "63건"
                   and b1["input"]["placeholder"] == "이름 · 틱톡 · 카톡 · 번호 검색"
                   and b1["input"]["fits"] and not t1["xOn"], (t1["rows"], t1["badge"], b1["input"]))
                f1 = fit(page)
                ok("390 1번 탭 가로 넘침 0", f1["sw"] <= 390 and not f1["over"], f1)
                # 자연 위치에서 바 ↔ 아래 내용 겹침 없음 (바가 화면 아래쪽에 있어 첫 줄이 화면 밖일 수 있음 — 바 밑으로 들어간 줄 0)
                ov0 = page.evaluate(OVERLAP_JS, ["#todaySbar", "#todayList .entry"])
                ok("390 1번 탭 — 검색바 아래 내용과 겹침 없음 (바 밑으로 들어간 줄 0)",
                   ov0["underBar"] == 0 and (ov0["firstTop"] is None or ov0["firstTop"] >= ov0["barBottom"] + 2), ov0)
                st1 = sticky_check(page, "#todaySbar", "#todayList .entry")
                ok("390 1번 탭 — 스크롤 시 상단 고정 (top 0 · 160px 더 내려도 top 0) · 붙은 뒤 첫 줄과 겹침 없음",
                   st1["stuck"] and abs(st1["topAt"]) <= 0.5 and abs(st1["topAfter160"]) <= 0.5
                   and st1["overlap"]["firstTop"] is not None
                   and st1["overlap"]["firstTop"] >= st1["overlap"]["barBottom"] + 2, st1)
                shot(page, "v20_390_tab1_sticky.png")

                # 1번 탭 필터 — 이름/틱톡 `마미` → 2건
                page.fill("#todaySearch", "마미")
                page.wait_for_timeout(280)
                s = tab_state(page)
                ok("390 1번 탭 검색 `마미` → 2건(1번·28번) · 배지 2건 · 헤더 `2건 찾음` · ✕ 초록",
                   s["rows"] == 2 and s["badge"] == "2건" and s["count"] == "2건 찾음" and s["xOn"]
                   and sorted(s["nos"]) == ["1", "28"], s)
                shot(page, "v20_390_tab1_search_mami.png")
                # 번호 검색 `28` → 1건
                page.fill("#todaySearch", "28")
                page.wait_for_timeout(280)
                s = tab_state(page)
                ok("390 1번 탭 번호 검색 `28` → 1건 (28번) · 배지 1건",
                   s["rows"] == 1 and s["badge"] == "1건" and s["nos"] == ["28"], s)
                # 틱톡 검색 `스텔라` → 2건 (4번·38번)
                page.fill("#todaySearch", "스텔라")
                page.wait_for_timeout(280)
                s = tab_state(page)
                ok("390 1번 탭 틱톡 검색 `스텔라` → 2건 (4번·38번) · 배지 2건",
                   s["rows"] == 2 and s["badge"] == "2건" and sorted(s["nos"]) == ["38", "4"], s)
                # 카톡 검색 `봄이` (이름 봄 · 틱톡 없음 · 카톡 봄이) → 2건
                page.fill("#todaySearch", "봄이")
                page.wait_for_timeout(280)
                s = tab_state(page)
                ok("390 1번 탭 카톡 검색 `봄이` → 카톡이 봄이인 줄만 (배지 2건) · 결과 전부 카톡 봄이",
                   s["rows"] == 2 and s["badge"] == "2건"
                   and page.evaluate("""() => [...document.querySelectorAll('#todayList .entry')].every(e => e.querySelector('.tc-kk').textContent.trim() === '봄이')"""), s)
                # 대소문자 무시 — RaMi 틱톡 · rami / RAMI 둘 다 2건
                page.fill("#todaySearch", "RAMI")
                page.wait_for_timeout(250)
                su = tab_state(page)
                page.fill("#todaySearch", "rami")
                page.wait_for_timeout(250)
                sl = tab_state(page)
                ok("390 1번 탭 대소문자 무시 (틱톡 RaMi · RAMI = rami → 2건)",
                   su["rows"] == sl["rows"] == 2 and su["badge"] == sl["badge"] == "2건", (su, sl))
                # 없는 말
                page.fill("#todaySearch", "zzzz")
                page.wait_for_timeout(280)
                s = tab_state(page)
                ok("390 1번 탭 없는 말 `zzzz` → 0건 · 빈 안내 `🔍 찾는 내역이 없어요` · 배지 0건",
                   s["rows"] == 0 and s["badge"] == "0건" and "찾는 내역이 없어요" in s["empty"] and s["xOn"], s)
                # 탭 이동해도 검색어 유지
                goto_tab(page, "statement")
                goto_tab(page, "input")
                s = tab_state(page)
                ok("390 1번 탭 — 다른 탭 갔다 와도 검색어 `zzzz` · 0건 유지",
                   s["val"] == "zzzz" and s["rows"] == 0 and s["badge"] == "0건", s)
                # ✕ 지우기 → 원복 + 포커스
                page.click("#todaySearchX")
                page.wait_for_timeout(280)
                s = tab_state(page)
                ok("390 1번 탭 ✕ → 입력 비움 · 63건 원복 · 배지 63건 · 헤더 63건 · ✕ 꺼짐 · 입력칸 포커스",
                   s["val"] == "" and s["rows"] == 63 and s["badge"] == "63건" and s["count"] == "63건"
                   and not s["xOn"] and s["focus"] == "todaySearch", s)
                page.evaluate("() => window.scrollTo(0, 0)")

                # ── 2번 탭 ──────────────────────────────────────────────
                goto_tab(page, "statement")
                b2 = bar_info(page, "#stmtSbar")
                t2 = stmt_state(page)
                ok("390 2번 탭 — .sbar 높이 40px · 둥글기 12px · sticky · 배지 34명 · 카드 34장",
                   b2 and b2["height"] == 40 and b2["radius"] == "12px" and b2["position"] == "sticky"
                   and b2["top"] == "0px" and b2["zIndex"] == "16"
                   and t2["cards"] == 34 and t2["badge"] == "34명"
                   and b2["input"]["placeholder"] == "손님 이름 · 틱톡 · 카톡 검색"
                   and b2["input"]["fits"], (b2, t2["cards"], t2["badge"]))
                sig2 = (b2["height"], b2["radius"], b2["position"], b2["top"], b2["zIndex"], b2["bg"])
                ok("390 2번 탭 — 하루 전체 요약 (상품 합계 1,184,000원 · 63건 · 34명 · 최종 1,296,000원)",
                   t2["total"].replace(" ", "") == "1,184,000원" and t2["count"] == "63건"
                   and t2["people"] == "34명" and t2["final"].replace(" ", "") == "1,296,000원", t2)
                f2 = fit(page)
                ok("390 2번 탭 가로 넘침 0", f2["sw"] <= 390 and not f2["over"], f2)
                st2 = sticky_check(page, "#stmtSbar", "#stmtList .stmt")
                ok("390 2번 탭 — 스크롤 시 상단 고정 · 붙은 뒤 첫 카드와 겹침 없음",
                   st2["stuck"] and st2["overlap"]["firstTop"] is not None
                   and st2["overlap"]["firstTop"] >= st2["overlap"]["barBottom"] + 2, st2)
                shot(page, "v20_390_tab2_sticky.png")

                # 2번 탭 검색 — 이름/틱톡 `마미` → 1명, 요약은 34명 그대로
                page.fill("#stmtSearch", "마미")
                page.wait_for_timeout(300)
                s = stmt_state(page)
                ok("390 2번 탭 검색 `마미` → 1명(마미) · 배지 1명 · 요약 숫자는 하루 전체 그대로(34명·63건·1,184,000원)",
                   s["cards"] == 1 and s["names"] == ["마미"] and s["badge"] == "1명" and s["xOn"]
                   and s["people"] == "34명" and s["count"] == "63건"
                   and s["total"].replace(" ", "") == "1,184,000원" and s["final"].replace(" ", "") == "1,296,000원", s)
                # `지수` → 지수 · 지수언니 2명
                page.fill("#stmtSearch", "지수")
                page.wait_for_timeout(300)
                s = stmt_state(page)
                ok("390 2번 탭 검색 `지수` → 2명(지수 · 지수언니) · 배지 2명 · 요약 34명 유지",
                   s["cards"] == 2 and sorted(s["names"]) == ["지수", "지수언니"] and s["badge"] == "2명"
                   and s["people"] == "34명", s)
                shot(page, "v20_390_tab2_search_jisu.png")
                # 카톡 검색 `봄이` → 봄이 1명
                page.fill("#stmtSearch", "봄이")
                page.wait_for_timeout(300)
                s = stmt_state(page)
                ok("390 2번 탭 카톡 검색 `봄이` → 1명(봄이)",
                   s["cards"] == 1 and s["names"] == ["봄이"] and s["badge"] == "1명", s)
                # 없는 말
                page.fill("#stmtSearch", "zzzz")
                page.wait_for_timeout(300)
                s = stmt_state(page)
                ok("390 2번 탭 없는 말 `zzzz` → 0명 · 빈 안내 `🔍 찾는 손님이 없어요` · 배지 0명 · 요약 유지",
                   s["cards"] == 0 and s["badge"] == "0명" and "찾는 손님이 없어요" in s["empty"]
                   and s["people"] == "34명" and s["total"].replace(" ", "") == "1,184,000원", s)
                # ✕
                page.click("#stmtSearchX")
                page.wait_for_timeout(300)
                s = stmt_state(page)
                ok("390 2번 탭 ✕ → 입력 비움 · 34명 원복 · 배지 34명 · ✕ 꺼짐 · 입력칸 포커스",
                   s["val"] == "" and s["cards"] == 34 and s["badge"] == "34명" and not s["xOn"]
                   and s["focus"] == "stmtSearch", s)
                page.evaluate("() => window.scrollTo(0, 0)")

                # ── 3번 탭 ──────────────────────────────────────────────
                goto_tab(page, "customers")
                # v23: 3번 탭은 평소 전체 손님(34명)이 접혀 있다 — 접힘 바를 눌러 전체 손님을 펼치고 검사
                page.click("#btnFoldAll")
                page.wait_for_timeout(320)
                b3 = bar_info(page, "#custSbar")
                t3 = cust_state(page)
                ok("390 3번 탭 — 기존 searchwrap → 같은 .sbar (40px · 12px · sticky · 진초록 테두리 · 배지 34명)",
                   b3 and b3["height"] == 40 and b3["radius"] == "12px" and b3["position"] == "sticky"
                   and b3["top"] == "0px" and b3["zIndex"] == "16" and b3["borderW"] in ("1px", "1.5px")
                   and b3["input"]["id"] == "custSearch" and b3["clearX"]["id"] == "custSearchX"
                   and b3["input"]["placeholder"] == "손님 이름 · 틱톡 · 카톡 검색"
                   and b3["input"]["fits"] and t3["all"] == 34 and t3["badge"] == "34명", (b3, t3))
                sig3 = (b3["height"], b3["radius"], b3["position"], b3["top"], b3["zIndex"], b3["bg"])
                ok("390 3번 탭 — 옛 .searchwrap DOM 없음 · 고객 카드 34장 그대로",
                   page.evaluate("() => !document.querySelector('#tab-customers .searchwrap')") and t3["all"] == 34, t3)
                f3 = fit(page)
                ok("390 3번 탭 가로 넘침 0", f3["sw"] <= 390 and not f3["over"], f3)
                st3 = sticky_check(page, "#custSbar", "#custList .cust, #custAllList .cust")
                ok("390 3번 탭 — 스크롤 시 상단 고정 (top 0 · 160px 더 내려도 top 0) · 첫 카드와 겹침 없음",
                   st3["stuck"] and st3["overlap"]["firstTop"] is not None
                   and st3["overlap"]["firstTop"] >= st3["overlap"]["barBottom"] + 2, st3)
                shot(page, "v20_390_tab3_sticky.png")

                page.fill("#custSearch", "지수")
                page.wait_for_timeout(300)
                s = cust_state(page)
                ok("390 3번 탭 검색 `지수` → 2명(지수 · 지수언니) · 배지 2명 · 헤더 `2명 찾음` · ✕ 초록",
                   s["shown"] == 2 and sorted(s["names"]) == ["지수", "지수언니"] and s["badge"] == "2명"
                   and s["head"] == "2명 찾음" and s["xOn"], s)
                shot(page, "v20_390_tab3_search_jisu.png")
                page.fill("#custSearch", "zzzz")
                page.wait_for_timeout(300)
                s = cust_state(page)
                ok("390 3번 탭 없는 말 `zzzz` → 0명 · 배지 0명 · 빈 안내 · 헤더 0명 찾음",
                   s["shown"] == 0 and s["badge"] == "0명" and s["head"] == "0명 찾음" and s["nohit"], s)
                page.click("#custSearchX")
                page.wait_for_timeout(300)
                s = cust_state(page)
                ok("390 3번 탭 ✕ → 입력 비움 · 34명 원복 · 배지 34명 · ✕ 꺼짐",
                   s["val"] == "" and s["shown"] == 34 and s["badge"] == "34명" and not s["xOn"], s)

                # 3개 탭 공통 스타일 동일 (각 탭이 보일 때 측정한 값)
                sig = [sig1, sig2, sig3]
                ok("390 3개 탭 검색바 공통 스타일 동일 (40px·12px·sticky·top 0·z 16·흰 바탕)",
                   len(set(sig)) == 1 and sig[0] == (40, "12px", "sticky", "0px", "16", "rgb(255, 255, 255)"), sig)
                ok("390 콘솔 오류 0", not [e for e in errs if "favicon" not in e], errs[:5])
                report["desktop"] = {"tab1": st1, "tab2": st2, "tab3": st3, "styles": sig}
            finally:
                ctx.close()

            # ═══════════════════════════════════════════════════════════
            # C. 320px — 좁은 폰 (38px · 글자 13.5px · 넘침 0 · 잘림 0 · sticky)
            # ═══════════════════════════════════════════════════════════
            print("\n===== C. 320px 좁은 폰 =====")
            errs2 = []
            ctx2, p2 = open_app(browser, 320, 800, errs=errs2)
            try:
                # 1번 탭
                b1 = bar_info(p2, "#todaySbar")
                ok("320 1번 탭 — 높이 38px · 둥글기 12px · 글자 13.5px · 배지 11.5px · ✕ 24px · placeholder 잘림 없음",
                   b1 and b1["height"] == 38 and b1["radius"] == "12px"
                   and b1["input"]["fontSize"] == "13.5px" and b1["badge"]["fontSize"] == "11.5px"
                   and b1["clearX"]["w"] == 24 and b1["input"]["fits"]
                   and b1["badge"]["text"] == "63건", b1)
                f = fit(p2)
                ok("320 1번 탭 가로 넘침 0", f["sw"] <= 320 and not f["over"], f)
                st = sticky_check(p2, "#todaySbar", "#todayList .entry")
                ok("320 1번 탭 — 스크롤 시 상단 고정 · 첫 줄과 겹침 없음",
                   st["stuck"] and st["overlap"]["firstTop"] is not None
                   and st["overlap"]["firstTop"] >= st["overlap"]["barBottom"] + 2, st)
                shot(p2, "v20_320_tab1.png")
                p2.fill("#todaySearch", "마미")
                p2.wait_for_timeout(280)
                s = tab_state(p2)
                ok("320 1번 탭 검색 `마미` → 2건 · 배지 2건",
                   s["rows"] == 2 and s["badge"] == "2건" and sorted(s["nos"]) == ["1", "28"], s)
                p2.click("#todaySearchX")
                p2.wait_for_timeout(200)
                p2.evaluate("() => window.scrollTo(0, 0)")

                # 2번 탭
                goto_tab(p2, "statement")
                b2 = bar_info(p2, "#stmtSbar")
                ok("320 2번 탭 — 높이 38px · placeholder 잘림 없음 · 배지 34명",
                   b2 and b2["height"] == 38 and b2["radius"] == "12px" and b2["input"]["fits"]
                   and b2["badge"]["text"] == "34명", b2)
                f = fit(p2)
                ok("320 2번 탭 가로 넘침 0", f["sw"] <= 320 and not f["over"], f)
                st = sticky_check(p2, "#stmtSbar", "#stmtList .stmt")
                ok("320 2번 탭 — 스크롤 시 상단 고정 · 첫 카드와 겹침 없음",
                   st["stuck"] and st["overlap"]["firstTop"] is not None
                   and st["overlap"]["firstTop"] >= st["overlap"]["barBottom"] + 2, st)
                shot(p2, "v20_320_tab2.png")
                p2.fill("#stmtSearch", "지수")
                p2.wait_for_timeout(280)
                s = stmt_state(p2)
                ok("320 2번 탭 검색 `지수` → 2명 · 배지 2명 · 요약 34명 유지",
                   s["cards"] == 2 and s["badge"] == "2명" and s["people"] == "34명", s)
                p2.click("#stmtSearchX")
                p2.wait_for_timeout(200)
                p2.evaluate("() => window.scrollTo(0, 0)")

                # 3번 탭
                goto_tab(p2, "customers")
                p2.click("#btnFoldAll")          # v23: 전체 손님 펼침
                p2.wait_for_timeout(320)
                b3 = bar_info(p2, "#custSbar")
                ok("320 3번 탭 — 높이 38px · placeholder 잘림 없음 · 배지 34명",
                   b3 and b3["height"] == 38 and b3["radius"] == "12px" and b3["input"]["fits"]
                   and b3["badge"]["text"] == "34명", b3)
                f = fit(p2)
                ok("320 3번 탭 가로 넘침 0", f["sw"] <= 320 and not f["over"], f)
                st = sticky_check(p2, "#custSbar", "#custList .cust, #custAllList .cust")
                ok("320 3번 탭 — 스크롤 시 상단 고정 · 첫 카드와 겹침 없음",
                   st["stuck"] and st["overlap"]["firstTop"] is not None
                   and st["overlap"]["firstTop"] >= st["overlap"]["barBottom"] + 2, st)
                shot(p2, "v20_320_tab3.png")
                p2.fill("#custSearch", "지수")
                p2.wait_for_timeout(280)
                s = cust_state(p2)
                ok("320 3번 탭 검색 `지수` → 2명 · 배지 2명",
                   s["shown"] == 2 and s["badge"] == "2명", s)
                ok("320 콘솔 오류 0", not [e for e in errs2 if "favicon" not in e], errs2[:5])
                report["narrow"] = {"tab1": st, "tab2": st, "tab3": st}
            finally:
                ctx2.close()
            browser.close()
    finally:
        srv.shutdown()

    json.dump({"results": results, "report": report},
              open(os.path.join(LOGS, "test_v20_result.json"), "w"), ensure_ascii=False, indent=1)
    bad = [r for r in results if not r[1]]
    print(f"\n=== {len(results) - len(bad)}/{len(results)} 통과 ===")
    if bad:
        print("실패:")
        for n, _, d in bad:
            print(" -", n, "—", str(d)[:300])
        raise SystemExit(1)


if __name__ == "__main__":
    main()
