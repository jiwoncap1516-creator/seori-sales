#!/usr/bin/env python3
"""서리놀이터 정산서 v21 — 화면·스크롤 유지 (localStorage `seori.ui_state.v1`) 검증

v21 변경: 나갔다 들어오거나 새로고침(reload) · 알트탭(visibilitychange) 뒤에도
  마지막으로 보던 화면 상태가 그대로 유지된다.
  ① 저장 (`seori.ui_state.v1`) — 활성 탭 · 날짜(#stmtDate) · 1번 탭 판매 입력 초안(순번·틱톡·카톡·가격) ·
     1·2·3번 탭 검색어(todaySearch·stmtSearch·custSearch) · 4번 탭 매출 기간/필터(SALE_UI month·selStart·selEnd·auto) ·
     탭별 스크롤 위치(scroll.input/statement/customers/sales)
     · 입력·탭 전환 즉시 + 스크롤 150ms debounce + pagehide · visibilitychange 즉시 flush
  ② 복원 — init() 에서 렌더 전에 날짜·검색어·매출 필터, setNextNo 뒤 초안,
     데이터 렌더링이 끝난 직후(다음 프레임 + 클라우드·사진 복원 뒤에도) 그 탭의 스크롤 위치로 정확히.
  ③ 탭 전환 — 각 탭이 보던 스크롤 위치를 기억, 같은 탭을 다시 누르면 맨 위로
  ④ 명시적 초기화(1번 탭 초기화) · 검색어 ✕ · 등록 완료 때는 저장된 초안/검색어를 정리
  ⑤ sw.js 캐시 `seori-sales-v21` · README v21 섹션

`?mock=1` (클라우드 접속 0). 씨앗 = v20 검색바 테스트와 같은 34명 · 63건 · 1,184,000원.
실행:
  LD_LIBRARY_PATH=/workspace/.pwlibs/root/usr/lib/x86_64-linux-gnu:/workspace/.pwlibs/root/usr/lib \\
    python3 tests/test_v21_persist_state.py
"""
import datetime
import http.server
import json
import os
import re
import threading

from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHOTS = os.path.join(ROOT, "tests", "shots")
LOGS = os.path.join(ROOT, "tests", "logs")
PREVIEW = os.path.join(ROOT, "_test", "v21")
PORT = 8875
BASE = f"http://127.0.0.1:{PORT}"
URL = BASE + "/index.html?mock=1"
results = []

KST = datetime.timezone(datetime.timedelta(hours=9))
_T = datetime.datetime.now(KST).date()
T = _T.strftime("%Y-%m-%d")
Y = (_T - datetime.timedelta(days=1)).strftime("%Y-%m-%d")
UI_KEY = "seori.ui_state.v1"

PIN_HASH = "3b63292c8999a662b5a4d827c750e05f121959b2327dea15a709b9b9999ae972"  # sha256('seori:1515')


def ok(name, cond, detail=""):
    results.append((name, bool(cond), "" if cond else str(detail)[:1200]))
    print(("PASS " if cond else "FAIL ") + name + (("  — " + str(detail)[:1200]) if detail and not cond else ""))


def build_groups():
    """v20 과 같은 씨앗: 34명 · 63건 · 1,184,000원 (무료배송 6명, 택배비 28명 → 최종 1,296,000원)."""
    first_nos = [2 + i for i in range(26)] + [29 + i for i in range(7)]
    second_pool = list(range(36, 64))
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

    high = {3: 55000, 7: 58000, 12: 60000, 16: 62000, 22: 55000, 27: 60000}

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
  try {
    if (sessionStorage.getItem('__seori_seeded_v21')) return;
    sessionStorage.setItem('__seori_seeded_v21', '1');
    localStorage.clear();
  } catch (e) { return; }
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


SNAP_JS = r"""
() => {
  const q = (s) => document.querySelector(s);
  const t = (el) => el ? el.textContent.replace(/\s+/g, ' ').trim() : '';
  const val = (s) => { const el = q(s); return el ? el.value : null; };
  let stored = null;
  try { stored = JSON.parse(localStorage.getItem('seori.ui_state.v1') || 'null'); } catch (e) {}
  const de = document.documentElement;
  return {
    tab: (q('.tabbar .tb.on') || {}).getAttribute ? q('.tabbar .tb.on').getAttribute('data-tab') : '',
    hidden: { input: q('#tab-input').hidden, statement: q('#tab-statement').hidden,
              customers: q('#tab-customers').hidden, sales: q('#tab-sales').hidden },
    y: Math.round(window.scrollY || 0),
    maxY: Math.max(0, de.scrollHeight - window.innerHeight),
    date: val('#stmtDate'),
    draft: { no: val('#inpNo'), tiktok: val('#inpTikTok'), kakao: val('#inpKakao'), price: val('#inpPrice') },
    todayQ: val('#todaySearch'), todayRows: document.querySelectorAll('#todayList .entry').length,
    todayBadge: t(q('#todaySbarN')), todayCount: t(q('#todayCount')),
    todayX: !!(q('#todaySearchX') && q('#todaySearchX').classList.contains('on')),
    todayEmpty: t(q('#todayList .empty')),
    stmtQ: val('#stmtSearch'), stmtCards: document.querySelectorAll('#stmtList .stmt').length,
    stmtNames: [...document.querySelectorAll('#stmtList .stmt .cust-name')].map(e => e.textContent),
    stmtBadge: t(q('#stmtSbarN')), stmtPeople: t(q('#stmtPeople')), stmtCount: t(q('#stmtCount')),
    stmtTotal: t(q('#stmtTotal')), stmtFinal: t(q('#stmtFinal')), stmtX: !!(q('#stmtSearchX') && q('#stmtSearchX').classList.contains('on')),
    stmtEmpty: t(q('#stmtList .empty')),
    custQ: val('#custSearch'),
    custShown: [...document.querySelectorAll('#custList .cust, #custAllList .cust')].filter(c => !c.hidden && c.offsetParent !== null).length,
    custBadge: t(q('#custSbarN')), custCount: t(q('#custCount')),
    custX: !!(q('#custSearchX') && q('#custSearchX').classList.contains('on')),
    calTitle: t(q('#calTitle')),
    calSel: [...document.querySelectorAll('#calGrid .cell.sel')].map(c => c.getAttribute('data-date')),
    dHead: t(q('#detailCard .d-date')), dTag: t(q('#detailCard .d-tag')),
    clearRange: !!q('#clearRange'),
    stored: stored,
    sw: de.scrollWidth, iw: window.innerWidth
  };
}
"""


def snap(page):
    return page.evaluate(SNAP_JS)


def stored(page):
    return page.evaluate("() => { try { return JSON.parse(localStorage.getItem('seori.ui_state.v1') || 'null'); } catch (e) { return null; } }")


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


def reload(page, wait=500):
    page.reload(wait_until="load")
    page.wait_for_timeout(wait)


def goto(page, url, wait=600):
    page.goto(url, wait_until="load")
    page.wait_for_timeout(wait)


def tab(page, name, wait=400):
    page.click(f".tabbar .tb[data-tab='{name}']")
    page.wait_for_timeout(wait)


def scroll_to(page, y, wait=320):
    page.evaluate("(y) => window.scrollTo(0, y)", y)
    page.wait_for_timeout(wait)


def shot(page, name):
    p = os.path.join(PREVIEW, name)
    page.screenshot(path=p)
    print("SHOT", p)
    return p


def no_errors(errs):
    return not [e for e in errs if "favicon" not in e]


def main():
    for d in (SHOTS, LOGS, PREVIEW):
        os.makedirs(d, exist_ok=True)
    srv = serve()
    report = {}
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(args=["--no-sandbox"])
            src = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()
            sw = open(os.path.join(ROOT, "sw.js"), encoding="utf-8").read()
            readme = open(os.path.join(ROOT, "README.md"), encoding="utf-8").read()

            # ═══════════════════════════════════════════════════════════
            # A. 정적 검사
            # ═══════════════════════════════════════════════════════════
            print("\n===== A. 정적 검사 =====")
            ok("정적 — sw.js 캐시 seori-sales-v29 · 옛 v23~v14 캐시 없음 · v14 아이콘 ?v=14 ASSETS 유지",
               "const CACHE = 'seori-sales-v29';" in sw
               and all(f"seori-sales-v{n}" not in sw for n in (28, 27, 26, 25, 24, 23, 22, 21, 20, 19, 18, 17, 16, 15, 14))
               and all((f"'./{f}?v=14'") in sw for f in
                       ["manifest.webmanifest", "icon-192.png", "icon-512.png", "icon-512-maskable.png", "icon-180.png"]), "")
            ok("정적 — v21 저장소·함수 마커 (seori.ui_state.v1 · 150ms debounce · 저장/복원/스크롤)",
               all(x in src for x in [
                   "var UI_KEY = 'seori.ui_state.v1';",
                   "var UI_SAVE_DEBOUNCE = 150;",
                   "history.scrollRestoration = 'manual'",
                   "function uiSnapshot(){",
                   "function uiCaptureScroll(){",
                   "function uiSaveSoon(){",
                   "function uiSaveNow(){",
                   "function uiFlush(){",
                   "function uiApplySaved(saved){",
                   "function uiApplyDraft(saved){",
                   "function uiJumpScroll(tab){",
                   "function uiBootScroll(tab){",
                   "function uiReapplyBootScroll(){",
                   "function uiClearAfterReset(){",
                   "scroll: { input: uiNum(UI.scroll.input), statement: uiNum(UI.scroll.statement),",
                   "draft: { no: uiFieldVal('inpNo'), tiktok: uiFieldVal('inpTikTok'), kakao: uiFieldVal('inpKakao'), price: uiFieldVal('inpPrice') },",
                   "search: { today: uiFieldVal('todaySearch'), stmt: uiFieldVal('stmtSearch'), cust: uiFieldVal('custSearch') },",
                   "sales: { month: SALE_UI.month, selStart: SALE_UI.selStart, selEnd: SALE_UI.selEnd, auto: !!SALE_UI.auto },",
                   "window.addEventListener('pagehide', uiFlush);",
                   "document.addEventListener('visibilitychange', function(){",
                   "window.addEventListener('scroll', function(){",
                   "['pointerdown', 'touchstart', 'wheel', 'keydown'].forEach(function(ev){",
                   "if (savedUi) uiApplySaved(savedUi);",
                   "if (savedUi) uiApplyDraft(savedUi);",
                   "showTab(savedUi ? uiTabOf(savedUi.tab) : 'input', { boot: true });",
                   "uiReapplyBootScroll();",
                   "if (UI && UI.keepNo && el.value === UI.keepNo) return;",
                   "uiClearAfterReset();",
                   "['todaySearchX', 'stmtSearchX', 'custSearchX'].forEach(function(id){",
                   "['inpNo', 'inpTikTok', 'inpKakao', 'inpPrice'].forEach(function(id){",
                   "['todaySearch', 'stmtSearch', 'custSearch'].forEach(function(id){",
               ]), "")
            ok("정적 — v20 검색바 · v19 사진 · v18 이하 마커 유지 (회귀)",
               all(x in src for x in [
                   'id="todaySbar"', 'id="stmtSbar"', 'id="custSbar"', "var todayQuery = '';", "var stmtQuery = '';",
                   "var PH_DB_NAME = 'seori_photos_v1';", "function phRestoreFromIDB()",
                   "var RESTORE_GUARD_UNTIL = 0;", "function refreshPhotosForDate(ds, rebuild)",
                   'background:#FFF6DF;border:2px solid #D9A84E;color:#3A2A12;', 'id="calGrid"',
                   'id="todayActs"', 'id="confirmSheet"']), "")
            ok("정적 — README v21 섹션 (제목 · seori.ui_state.v1 · seori-sales-v21 · 초기화 정리)",
               "## v21 에서 바뀐 것" in readme and "seori.ui_state.v1" in readme
               and "seori-sales-v21" in readme and "test_v21_persist_state.py" in readme
               and readme.index("## v21 에서 바뀐 것") < readme.index("## v20 에서 바뀐 것"), "")

            # ═══════════════════════════════════════════════════════════
            # B. 390px — 1번 탭: 초안 · 검색어 · 스크롤 → reload
            # ═══════════════════════════════════════════════════════════
            print("\n===== B. 1번 탭 — 초안 · 검색어 · 스크롤 유지 =====")
            errs = []
            ctx, page = open_app(browser, 390, 844, errs=errs)
            try:
                s0 = snap(page)
                ok("B 초기 — 1번 탭 · 63건 · 저장본 없음", s0["tab"] == "input" and s0["todayRows"] == 63
                   and s0["stored"] is None and s0["y"] == 0, s0)
                page.fill("#inpNo", "77")
                page.fill("#inpTikTok", "초안손님")
                page.fill("#inpKakao", "초안카톡")
                page.fill("#inpPrice", "15000")
                page.fill("#todaySearch", "1")
                page.wait_for_timeout(300)
                s1 = snap(page)
                ok("B 입력 — 초안 4칸 · 검색 `1` → 16건 · 배지 16건 · `16건 찾음` · ✕ 켜짐",
                   s1["draft"] == {"no": "77", "tiktok": "초안손님", "kakao": "초안카톡", "price": "15,000"}
                   and s1["todayRows"] == 16 and s1["todayBadge"] == "16건" and s1["todayCount"] == "16건 찾음"
                   and s1["todayX"], (s1["draft"], s1["todayRows"], s1["todayCount"]))
                scroll_to(page, 700)
                sy = page.evaluate("() => Math.round(window.scrollY)")
                ok("B 스크롤 700 — 페이지 높이 충분(최대 " + str(s1["maxY"]) + ") · 스크롤 700 도달",
                   sy == 700 and s1["maxY"] >= 700, (sy, s1["maxY"]))
                page.wait_for_timeout(120)
                st = stored(page)
                ok("저장본(seori.ui_state.v1) — 탭 input · 날짜 오늘 · 초안 4칸 · 검색 today=`1` · scroll.input=700 · ts",
                   st and st.get("v") == 1 and st.get("tab") == "input" and st.get("date") == T
                   and st.get("draft") == {"no": "77", "tiktok": "초안손님", "kakao": "초안카톡", "price": "15,000"}
                   and st.get("search", {}).get("today") == "1"
                   and st.get("scroll", {}).get("input") == 700 and st.get("ts"), st)
                shot(page, "v21_390_before_reload.png")

                reload(page)
                s2 = snap(page)
                ok("★ reload 뒤 — 1번 탭 그대로 · 초안(순번 77 · 틱톡 · 카톡 · 15,000) 그대로",
                   s2["tab"] == "input" and not s2["hidden"]["input"]
                   and s2["draft"] == {"no": "77", "tiktok": "초안손님", "kakao": "초안카톡", "price": "15,000"},
                   (s2["tab"], s2["draft"]))
                ok("★ reload 뒤 — 검색어 `1` 유지 · 16건 필터 · 배지 16건 · `16건 찾음` · ✕ 켜짐",
                   s2["todayQ"] == "1" and s2["todayRows"] == 16 and s2["todayBadge"] == "16건"
                   and s2["todayCount"] == "16건 찾음" and s2["todayX"], (s2["todayQ"], s2["todayRows"], s2["todayCount"]))
                ok("★ reload 뒤 — 1번 탭 스크롤 위치 정확히 700 (렌더 끝난 직후 복원)",
                   abs(s2["y"] - 700) <= 2, (s2["y"], s2["maxY"]))
                shot(page, "v21_390_tab1_after_reload.png")

                reload(page)
                s3 = snap(page)
                ok("두 번째 reload 뒤에도 — 스크롤 700 · 초안 · 검색어 그대로 (복원이 저장본을 덮지 않음)",
                   abs(s3["y"] - 700) <= 2 and s3["draft"]["no"] == "77" and s3["todayQ"] == "1"
                   and s3["todayRows"] == 16, (s3["y"], s3["draft"], s3["todayQ"]))
                ok("B 콘솔 오류 0", no_errors(errs), errs[:5])
                report["tab1"] = {"after_reload": s2["y"], "draft": s2["draft"], "q": s2["todayQ"]}
            finally:
                ctx.close()

            # ═══════════════════════════════════════════════════════════
            # C. 390px — 2번 탭: 탭 · 스크롤 · 날짜 · 검색어 → reload
            # ═══════════════════════════════════════════════════════════
            print("\n===== C. 2번 탭 — 탭 · 스크롤 · 날짜 · 검색어 유지 =====")
            errs = []
            ctx, page = open_app(browser, 390, 844, errs=errs)
            try:
                tab(page, "statement")
                page.wait_for_timeout(250)
                st = stored(page)
                ok("C 2번 탭 전환 — 저장본 tab=statement", st and st.get("tab") == "statement", st and st.get("tab"))
                scroll_to(page, 1200)
                ok("C 2번 탭 스크롤 1200 도달", page.evaluate("() => Math.round(window.scrollY)") == 1200, page.evaluate("() => window.scrollY"))
                reload(page)
                s1 = snap(page)
                ok("★ reload 뒤 — 2번 탭 활성 · 카드 34장 · 요약(1,184,000원 · 63건 · 34명 · 최종 1,296,000원)",
                   s1["tab"] == "statement" and not s1["hidden"]["statement"] and s1["stmtCards"] == 34
                   and s1["stmtTotal"].replace(" ", "") == "1,184,000원" and s1["stmtCount"] == "63건"
                   and s1["stmtPeople"] == "34명" and s1["stmtFinal"].replace(" ", "") == "1,296,000원",
                   (s1["tab"], s1["stmtCards"], s1["stmtTotal"], s1["stmtCount"], s1["stmtPeople"]))
                ok("★ reload 뒤 — 2번 탭 스크롤 위치 정확히 1200",
                   abs(s1["y"] - 1200) <= 2, (s1["y"], s1["maxY"]))
                shot(page, "v21_390_tab2_after_reload.png")

                # 날짜 변경 → reload → 유지
                page.fill("#stmtDate", Y)
                page.wait_for_timeout(350)
                sy1 = snap(page)
                ok("C 날짜를 어제(" + Y + ")로 — 2번 탭 그 날 내역 없음(0장)", sy1["date"] == Y and sy1["stmtCards"] == 0, (sy1["date"], sy1["stmtCards"]))
                reload(page)
                sy2 = snap(page)
                ok("★ 날짜 유지 — reload 뒤에도 #stmtDate=" + Y + " · 2번 탭 · 그 날 내역 없음",
                   sy2["tab"] == "statement" and sy2["date"] == Y and sy2["stmtCards"] == 0, (sy2["tab"], sy2["date"], sy2["stmtCards"]))
                page.click("#btnToday")
                page.wait_for_timeout(350)
                reload(page)
                sy3 = snap(page)
                ok("`오늘` 버튼 → 날짜 오늘로 → reload 뒤에도 오늘 · 카드 34장",
                   sy3["date"] == T and sy3["stmtCards"] == 34, (sy3["date"], sy3["stmtCards"]))

                # 검색어 → reload → 유지
                page.fill("#stmtSearch", "지수")
                page.wait_for_timeout(300)
                sq1 = snap(page)
                ok("C 2번 탭 검색 `지수` → 2명(지수 · 지수언니)", sq1["stmtCards"] == 2
                   and sorted(sq1["stmtNames"]) == ["지수", "지수언니"], sq1["stmtNames"])
                reload(page)
                sq2 = snap(page)
                ok("★ reload 뒤 — 검색어 `지수` 유지 · 2명 · 배지 2명 · 요약은 34명 유지",
                   sq2["tab"] == "statement" and sq2["stmtQ"] == "지수" and sq2["stmtCards"] == 2
                   and sq2["stmtBadge"] == "2명" and sq2["stmtPeople"] == "34명" and sq2["stmtX"],
                   (sq2["stmtQ"], sq2["stmtCards"], sq2["stmtBadge"], sq2["stmtPeople"]))
                page.click("#stmtSearchX")
                page.wait_for_timeout(300)
                reload(page)
                sq3 = snap(page)
                ok("2번 탭 ✕ 지우기 → reload 뒤 검색어 빈칸 · 34명 원복 (지운 검색어가 되살아나지 않음)",
                   sq3["stmtQ"] == "" and sq3["stmtCards"] == 34 and sq3["stmtBadge"] == "34명" and not sq3["stmtX"],
                   (sq3["stmtQ"], sq3["stmtCards"]))
                ok("C 콘솔 오류 0", no_errors(errs), errs[:5])
                report["tab2"] = {"after_reload": s1["y"], "date_after_reload": sy2["date"]}
            finally:
                ctx.close()

            # ═══════════════════════════════════════════════════════════
            # D. 390px — 3번 탭: 탭 · 스크롤 · 검색어 → reload
            # ═══════════════════════════════════════════════════════════
            print("\n===== D. 3번 탭 — 탭 · 스크롤 · 검색어 유지 =====")
            errs = []
            ctx, page = open_app(browser, 390, 844, errs=errs)
            try:
                tab(page, "customers")
                page.click("#btnFoldAll")        # v23: 3번 탭 전체 손님 펼침 (펼침 상태도 ui_state.custAllOpen 으로 유지)
                page.wait_for_timeout(320)
                scroll_to(page, 900)
                ok("D 3번 탭 스크롤 900 도달", page.evaluate("() => Math.round(window.scrollY)") == 900, page.evaluate("() => window.scrollY"))
                reload(page)
                s1 = snap(page)
                ok("★ reload 뒤 — 3번 탭 활성 · 고객 카드 34명 · 배지 34명 · 스크롤 900",
                   s1["tab"] == "customers" and not s1["hidden"]["customers"] and s1["custShown"] == 34
                   and s1["custBadge"] == "34명" and abs(s1["y"] - 900) <= 2,
                   (s1["tab"], s1["custShown"], s1["custBadge"], s1["y"]))
                shot(page, "v21_390_tab3_after_reload.png")
                page.fill("#custSearch", "지수")
                page.wait_for_timeout(300)
                reload(page)
                s2 = snap(page)
                ok("★ reload 뒤 — 3번 탭 검색어 `지수` 유지 · 2명 · 배지 2명 · `2명 찾음` · ✕ 켜짐",
                   s2["tab"] == "customers" and s2["custQ"] == "지수" and s2["custShown"] == 2
                   and s2["custBadge"] == "2명" and s2["custCount"] == "2명 찾음" and s2["custX"],
                   (s2["custQ"], s2["custShown"], s2["custCount"]))
                page.click("#custSearchX")
                page.wait_for_timeout(300)
                reload(page)
                s3 = snap(page)
                ok("3번 탭 ✕ 지우기 → reload 뒤 검색어 빈칸 · 34명 원복",
                   s3["custQ"] == "" and s3["custShown"] == 34 and s3["custBadge"] == "34명" and not s3["custX"],
                   (s3["custQ"], s3["custShown"]))
                ok("D 콘솔 오류 0", no_errors(errs), errs[:5])
                report["tab3"] = {"after_reload": s1["y"]}
            finally:
                ctx.close()

            # ═══════════════════════════════════════════════════════════
            # E. 390px — 4번 탭: 매출 월 · 기간 선택 · 스크롤 → reload
            # ═══════════════════════════════════════════════════════════
            print("\n===== E. 4번 탭 — 매출 기간/필터 · 스크롤 유지 =====")
            errs = []
            ctx, page = open_app(browser, 390, 844, errs=errs)
            try:
                tab(page, "sales")
                s0 = snap(page)
                ok("E 4번 탭 — 이번 달 달력 · 오늘 선택 · 탭 sales 저장",
                   s0["tab"] == "sales" and s0["calTitle"] == f"{_T.year}년 {_T.month}월"
                   and s0["calSel"] == [T] and s0["stored"]["tab"] == "sales",
                   (s0["tab"], s0["calTitle"], s0["calSel"]))
                page.click("#prevM")
                page.wait_for_timeout(300)
                pm_year = _T.year if _T.month > 1 else _T.year - 1
                pm_month = _T.month - 1 if _T.month > 1 else 12
                pm = f"{pm_year:04d}-{pm_month:02d}"
                s1 = snap(page)
                ok("E ◀ 전달 → 달력 " + str(pm_year) + "년 " + str(pm_month) + "월 · 선택 없음",
                   s1["calTitle"] == f"{pm_year}년 {pm_month}월" and s1["calSel"] == [], (s1["calTitle"], s1["calSel"]))
                cells = page.evaluate("() => [...document.querySelectorAll('#calGrid .cell[data-date]')].map(c => c.getAttribute('data-date'))")
                d1, d2 = cells[9], cells[19]
                page.click(f"#calGrid .cell[data-date='{d1}']")
                page.wait_for_timeout(220)
                page.click(f"#calGrid .cell[data-date='{d2}']")
                page.wait_for_timeout(280)
                s2 = snap(page)
                p1 = d1.split("-")
                p2 = d2.split("-")
                exp_head = f"{int(p1[1])}월 {int(p1[2])}일 ~ {int(p2[2])}일"
                ok("E 기간 선택 — " + exp_head + " · 기간 태그 · ✕ 기간 해제 버튼",
                   s2["calSel"] == [d1, d2] and s2["dHead"] == exp_head and s2["dTag"] == "기간" and s2["clearRange"],
                   (s2["calSel"], s2["dHead"], s2["dTag"], s2["clearRange"]))
                scroll_to(page, 400)
                sy = page.evaluate("() => Math.round(window.scrollY)")
                ok("E 4번 탭 스크롤 400 도달 · 저장본 매출 필터(month·selStart·selEnd·auto=false)",
                   sy == 400 and stored(page)["sales"] == {"month": pm, "selStart": d1, "selEnd": d2, "auto": False},
                   (sy, stored(page)["sales"]))
                reload(page)
                s3 = snap(page)
                ok("★ reload 뒤 — 4번 탭 활성 · 달력 " + f"{pm_year}년 {pm_month}월" + " · 기간 " + exp_head + " 선택 그대로",
                   s3["tab"] == "sales" and not s3["hidden"]["sales"] and s3["calTitle"] == f"{pm_year}년 {pm_month}월"
                   and s3["calSel"] == [d1, d2] and s3["dHead"] == exp_head and s3["dTag"] == "기간" and s3["clearRange"],
                   (s3["tab"], s3["calTitle"], s3["calSel"], s3["dHead"]))
                ok("★ reload 뒤 — 4번 탭 스크롤 위치 정확히 400 (기간 상세 렌더 뒤 복원)",
                   abs(s3["y"] - 400) <= 2, (s3["y"], s3["maxY"]))
                shot(page, "v21_390_tab4_after_reload.png")

                page.click("#clearRange")
                page.wait_for_timeout(300)
                reload(page)
                s4 = snap(page)
                ok("✕ 기간 해제 → reload 뒤 — 하루 선택(" + d1 + ")으로 저장 · 기간 태그 없음 · 달은 그대로",
                   s4["calSel"] == [d1] and s4["dTag"] == "" and s4["calTitle"] == f"{pm_year}년 {pm_month}월"
                   and s4["dHead"].startswith(f"{int(p1[1])}월 {int(p1[2])}일"), (s4["calSel"], s4["dTag"], s4["dHead"]))
                ok("E 콘솔 오류 0", no_errors(errs), errs[:5])
                report["tab4"] = {"after_reload": s3["y"], "head": s3["dHead"], "month": pm}
            finally:
                ctx.close()

            # ═══════════════════════════════════════════════════════════
            # F. visibilitychange · pagehide 즉시 flush (debounce 기다리지 않음)
            # ═══════════════════════════════════════════════════════════
            print("\n===== F. visibilitychange · pagehide 즉시 flush =====")
            errs = []
            ctx, page = open_app(browser, 390, 844, errs=errs)
            try:
                page.fill("#todaySearch", "마미")
                # 150ms debounce 를 기다리지 않고 바로 visibilitychange → 즉시 저장돼야 한다
                vis = page.evaluate("""() => {
                  document.dispatchEvent(new Event('visibilitychange'));
                  try { return JSON.parse(localStorage.getItem('seori.ui_state.v1') || 'null'); } catch (e) { return null; }
                }""")
                ok("visibilitychange 즉시 flush — debounce 안 기다리고 저장본 search.today=`마미`",
                   vis and vis.get("search", {}).get("today") == "마미", vis)
                reload(page)
                s1 = snap(page)
                ok("★ visibilitychange 뒤 reload — 검색어 `마미` 유지 · 2건", s1["todayQ"] == "마미" and s1["todayRows"] == 2,
                   (s1["todayQ"], s1["todayRows"]))

                page.fill("#todaySearch", "스텔라")
                # pagehide 즉시 flush + 그 순간 스크롤 위치도 함께
                ph = page.evaluate("""() => {
                  window.scrollTo(0, 300);
                  const y = Math.round(window.scrollY || 0);
                  window.dispatchEvent(new Event('pagehide'));
                  let st = null;
                  try { st = JSON.parse(localStorage.getItem('seori.ui_state.v1') || 'null'); } catch (e) {}
                  return { y: y, st: st };
                }""")
                ok("pagehide 즉시 flush — debounce 안 기다리고 검색어 `스텔라` · 스크롤 위치 함께 저장",
                   ph["st"] and ph["st"].get("search", {}).get("today") == "스텔라"
                   and ph["st"].get("scroll", {}).get("input") == ph["y"], ph)
                reload(page)
                s2 = snap(page)
                ok("★ pagehide 뒤 reload — 검색어 `스텔라` · 2건 · 스크롤 위치 그대로",
                   s2["todayQ"] == "스텔라" and s2["todayRows"] == 2 and abs(s2["y"] - ph["y"]) <= 2,
                   (s2["todayQ"], s2["todayRows"], s2["y"], ph["y"]))
                ok("F 콘솔 오류 0", no_errors(errs), errs[:5])
                report["flush"] = {"pagehide_y": ph["y"]}
            finally:
                ctx.close()

            # ═══════════════════════════════════════════════════════════
            # G. 초기화 · 등록 완료 → 저장된 초안/검색어 정리
            # ═══════════════════════════════════════════════════════════
            print("\n===== G. 초기화 · 등록 완료 — 저장된 초안/검색어 정리 =====")
            errs = []
            ctx, page = open_app(browser, 390, 844, errs=errs)
            try:
                page.fill("#inpNo", "55")
                page.fill("#inpTikTok", "초안")
                page.fill("#inpKakao", "초안카")
                page.fill("#inpPrice", "5000")
                page.fill("#todaySearch", "1")
                page.wait_for_timeout(300)
                st0 = stored(page)
                ok("G 초기화 전 — 저장본에 초안(`초안` · 5,000) · 검색어 `1`",
                   st0["draft"]["tiktok"] == "초안" and st0["draft"]["price"] == "5,000" and st0["search"]["today"] == "1", st0["draft"])
                page.click("#btnTodayReset")
                page.wait_for_timeout(600)
                ok("G 초기화 확인 창 — 열림 · 0.45초 잠금 해제 후 누를 수 있음",
                   page.evaluate("() => !document.querySelector('#confirmSheet').hidden")
                   and page.text_content("#cfOk").strip() == "확인 — 초기화"
                   and page.evaluate("() => !document.querySelector('#cfOk').disabled"), "")
                page.click("#cfOk")
                page.wait_for_timeout(450)
                s1 = snap(page)
                ok("초기화 직후 — 오늘 내역 0건 · 초안 4칸 비움 · 검색어 빈칸 · 다음 순번 1",
                   s1["todayRows"] == 0 and s1["draft"] == {"no": "1", "tiktok": "", "kakao": "", "price": ""}
                   and s1["todayQ"] == "" and s1["todayBadge"] == "0건", (s1["todayRows"], s1["draft"], s1["todayQ"]))
                st1 = stored(page)
                ok("★ 초기화 → 저장본 정리 — draft 비움(no 1) · search today/stmt/cust 모두 빈칸",
                   st1["draft"] == {"no": "1", "tiktok": "", "kakao": "", "price": ""}
                   and st1["search"] == {"today": "", "stmt": "", "cust": ""}, st1)
                reload(page)
                s2 = snap(page)
                ok("★ 초기화 뒤 reload — 빈 화면 그대로 · 초안·검색어 되살아나지 않음",
                   s2["todayRows"] == 0 and s2["draft"] == {"no": "1", "tiktok": "", "kakao": "", "price": ""}
                   and s2["todayQ"] == "", (s2["todayRows"], s2["draft"], s2["todayQ"]))

                page.fill("#inpTikTok", "새손님")
                page.fill("#inpPrice", "8000")
                page.wait_for_timeout(260)
                page.click("#btnSubmit")
                page.wait_for_timeout(450)
                s3 = snap(page)
                st3 = stored(page)
                ok("등록 완료 — 1건 · 입력칸 비움 · 저장본 초안도 비움(다음 순번 2)",
                   s3["todayRows"] == 1 and s3["draft"]["tiktok"] == "" and s3["draft"]["price"] == ""
                   and st3["draft"]["tiktok"] == "" and st3["draft"]["price"] == "" and st3["draft"]["no"] == "2",
                   (s3["todayRows"], s3["draft"], st3["draft"]))
                reload(page)
                s4 = snap(page)
                ok("★ 등록 뒤 reload — 초안 되살아나지 않음 · 1건 · 다음 순번 2",
                   s4["todayRows"] == 1 and s4["draft"] == {"no": "2", "tiktok": "", "kakao": "", "price": ""},
                   (s4["todayRows"], s4["draft"]))
                ok("G 콘솔 오류 0", no_errors(errs), errs[:5])
            finally:
                ctx.close()

            # ═══════════════════════════════════════════════════════════
            # H. 탭 전환 스크롤 기억 · 나갔다 들어오기 (about:blank → URL)
            # ═══════════════════════════════════════════════════════════
            print("\n===== H. 탭 전환 스크롤 기억 · 나갔다 들어오기 =====")
            errs = []
            ctx, page = open_app(browser, 390, 844, errs=errs)
            try:
                page.fill("#inpTikTok", "왕복손님")
                page.fill("#inpPrice", "9000")
                scroll_to(page, 700)
                tab(page, "statement", wait=450)
                scroll_to(page, 1200)
                ok("H 2번 탭 스크롤 1200", page.evaluate("() => Math.round(window.scrollY)") == 1200, page.evaluate("() => window.scrollY"))
                tab(page, "input", wait=450)
                y_in = page.evaluate("() => Math.round(window.scrollY)")
                ok("★ 탭 전환 — 1번 탭 돌아오면 보던 스크롤 700 그대로", abs(y_in - 700) <= 2, y_in)
                tab(page, "statement", wait=450)
                y_st = page.evaluate("() => Math.round(window.scrollY)")
                ok("★ 탭 전환 — 2번 탭 돌아오면 보던 스크롤 1200 그대로", abs(y_st - 1200) <= 2, y_st)
                st = stored(page)
                ok("저장본 — 탭별 스크롤 input=700 · statement=1200 함께 저장",
                   st["scroll"]["input"] == 700 and st["scroll"]["statement"] == 1200, st["scroll"])
                tab(page, "statement", wait=400)   # 같은 탭 다시 누르기 → 맨 위로
                y_top = page.evaluate("() => Math.round(window.scrollY)")
                page.wait_for_timeout(200)
                ok("같은 탭을 다시 누르면 맨 위로 (기존 동작 유지) · 저장본도 0",
                   y_top == 0 and stored(page)["scroll"]["statement"] == 0, (y_top, stored(page)["scroll"]))
                tab(page, "input", wait=450)

                # 나갔다 들어오기 — about:blank 로 떠났다가 다시 주소로 (pagehide flush → boot 복원)
                goto(page, "about:blank", wait=100)
                goto(page, URL, wait=650)
                s_back = snap(page)
                ok("★ 나갔다 들어오기(about:blank → 주소) — 1번 탭 · 초안(왕복손님 · 9,000) · 스크롤 700 그대로",
                   s_back["tab"] == "input" and s_back["draft"]["tiktok"] == "왕복손님"
                   and s_back["draft"]["price"] == "9,000" and abs(s_back["y"] - 700) <= 2,
                   (s_back["tab"], s_back["draft"], s_back["y"]))
                ok("H 콘솔 오류 0", no_errors(errs), errs[:5])
                report["tabswitch"] = {"y_in": y_in, "y_st": y_st}
            finally:
                ctx.close()

            # ═══════════════════════════════════════════════════════════
            # I. 320px 좁은 폰 — 유지 + 가로 넘침 0
            # ═══════════════════════════════════════════════════════════
            print("\n===== I. 320px 좁은 폰 =====")
            errs = []
            ctx, page = open_app(browser, 320, 800, errs=errs)
            try:
                page.fill("#inpTikTok", "좁은화면")
                page.fill("#inpPrice", "12000")
                page.fill("#todaySearch", "1")
                page.wait_for_timeout(300)
                scroll_to(page, 700)
                sy = page.evaluate("() => Math.round(window.scrollY)")
                reload(page)
                s1 = snap(page)
                ok("★ 320 reload — 초안(좁은화면 · 12,000) · 검색어 `1` 16건 · 스크롤 700 그대로",
                   s1["draft"]["tiktok"] == "좁은화면" and s1["draft"]["price"] == "12,000"
                   and s1["todayQ"] == "1" and s1["todayRows"] == 16 and abs(s1["y"] - sy) <= 2 and sy >= 600,
                   (s1["draft"], s1["todayQ"], s1["todayRows"], s1["y"], sy))
                ok("320 reload 뒤 가로 넘침 0", s1["sw"] <= 320, (s1["sw"], s1["iw"]))
                shot(page, "v21_320_tab1_after_reload.png")
                ok("I 콘솔 오류 0", no_errors(errs), errs[:5])
                report["narrow"] = {"y": s1["y"]}
            finally:
                ctx.close()

            browser.close()
    finally:
        srv.shutdown()

    json.dump({"results": results, "report": report},
              open(os.path.join(LOGS, "test_v21_result.json"), "w"), ensure_ascii=False, indent=1)
    bad = [r for r in results if not r[1]]
    print(f"\n=== {len(results) - len(bad)}/{len(results)} 통과 ===")
    if bad:
        print("실패:")
        for n, _, d in bad:
            print(" -", n, "—", str(d)[:300])
        raise SystemExit(1)


if __name__ == "__main__":
    main()
