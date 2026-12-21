#!/usr/bin/env python3
"""서리놀이터 정산서 v27 — 로컬 ?mock=1 검사 (🔄 서버 재연결 · 새로고침 알약 + 끊김 배너)

  A. 정적 — v27 표기(data-ver · app-version · 주석) · sw 캐시 seori-sales-v27 · v27 CSS/JS/마크업 마커
             · 미리보기 전용(__setNet · seori_preview) 없음 · v26/v25/v24 마커 유지
  B. 390×844 — 헤더 날짜 옆 [🔄 ● 실시간] 알약(초록) · 배너 숨김 · 헤더 안·한 줄·매출 버튼 왼쪽
             · ?mock=1 알약 탭 → '검사 모드' 토스트 · 로컬 저장 그대로
             · 오프라인(set_offline) → [🔄 ● 끊김](노랑) + 헤더 바로 아래 노란 배너 `⚠️ 끊김 → 🔄 누르면 바로 복구`
             · 오프라인 알약 탭 → 실패 토스트 + 끊김 유지 · 온라인 복귀 → 실시간 · 배너 숨김
  C. 320×568 — 실시간·끊김 모두 가로 넘침 0 · 글자 잘림 0 · 좁은 폰 알약 23px · 배너 13px
  D. 회귀 스모크 — 2번 탭 카드·v26 카톡 칸·📅 미니 달력 · 1번 탭 입력칸 포커스/값 유지

실행:
  LD_LIBRARY_PATH=/workspace/.pwlibs/root/usr/lib/x86_64-linux-gnu:/workspace/.pwlibs/root/usr/lib \\
    python3 tests/test_v27_ui.py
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
PORT = 8893
PREVIEW = os.path.join(ROOT, "_test", "v27")
LOGS = os.path.join(ROOT, "tests", "logs")
PIN_HASH = "3b63292c8999a662b5a4d827c750e05f121959b2327dea15a709b9b9999ae972"  # sha256('seori:1515')
os.makedirs(PREVIEW, exist_ok=True)
os.makedirs(LOGS, exist_ok=True)

KST = datetime.timezone(datetime.timedelta(hours=9))
TODAY = datetime.datetime.now(KST).strftime("%Y-%m-%d")

results = []


def ok(name, cond, detail=""):
    results.append((name, bool(cond), "" if cond else str(detail)[:1500]))
    print(("PASS " if cond else "FAIL ") + name + (("  — " + str(detail)[:500]) if detail and not cond else ""))


GROUPS = [
    ("v27e10", 10, "스텔라", "", 13000),
    ("v27e20", 20, "하늘", "", 5000),
    ("v27e30", 30, "마미", "조혜경마미", 12000),
    ("v27e40", 40, "루나", "", 8000),
    ("v27e50", 50, "소라", "", 7000),
    ("v27e60", 60, "미애", "", 5000),
]


def addr_doc_id(name: str) -> str:
    key = "n:" + "".join(name.split()).lower()
    b = base64.b64encode(key.encode("utf-8")).decode("ascii")
    return "a" + b.replace("+", "-").replace("/", "_").rstrip("=")


def seed_js():
    entries = [{"id": eid, "no": no, "tiktok": tt, "kakao": kk, "price": price, "date": TODAY}
               for (eid, no, tt, kk, price) in GROUPS]
    data = {"pin": PIN_HASH, "today": TODAY, "entries": entries,
            "addr": [{"id": addr_doc_id("스텔라"), "name": "스텔라", "phone": "010-8821-3390",
                      "addr": "인천 연수구 송도과학로 16 12층", "kakao": ""}]}
    return r"""
(function(){
  try { if (sessionStorage.getItem('__v27_ui_seeded')) return; sessionStorage.setItem('__v27_ui_seeded', '1'); } catch (e) {}
  try { localStorage.clear(); } catch (e) {}
  var S = __SEED__;
  localStorage.setItem('seori.pin.v1', S.pin);
  localStorage.setItem('seori.pinok.v1', S.pin);
  function p2(n){ return (n < 10 ? '0' : '') + n; }
  S.entries.forEach(function(e, i){
    localStorage.setItem('seori.entry.v1.' + e.id, JSON.stringify({
      id: e.id, no: e.no, date: S.today, tiktok: e.tiktok || '', kakao: e.kakao || '',
      price: e.price, ts: S.today + 'T' + p2(10 + i) + ':' + p2((i * 9) % 60) + ':00', updatedAt: e.no
    }));
  });
  S.addr.forEach(function(a){
    localStorage.setItem('seori.addrdb.v1.' + a.id, JSON.stringify({
      id: a.id, name: a.name, phone: a.phone, addr: a.addr, kakao: a.kakao || '',
      ts: S.today + 'T09:00:00', updatedAt: 1
    }));
  });
  localStorage.setItem('seori.dayclose.v1.recs', '[]');
})();
""".replace("__SEED__", json.dumps(data, ensure_ascii=False))


def serve():
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=ROOT)
    handler.log_message = lambda *a, **k: None
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", PORT), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


NET_MEASURE_JS = r"""
() => {
  const px = (v) => Math.round(v * 10) / 10;
  const t = (el) => el ? (el.textContent || '').replace(/\s+/g, ' ').trim() : '';
  const rect = (el) => { if (!el) return null; const b = el.getBoundingClientRect();
    return { x: px(b.x), y: px(b.y), w: px(b.width), h: px(b.height), right: px(b.right), bottom: px(b.bottom) }; };
  const vis = (el) => !!el && !el.closest('[hidden]') && el.getClientRects().length > 0;
  const vw = window.innerWidth, de = document.documentElement;
  const overflow = [];
  document.querySelectorAll('header.top *, .netbar *').forEach((el) => {
    if (!vis(el)) return;
    const b = el.getBoundingClientRect();
    if (b.width > 0 && (b.right > vw + 0.5 || b.left < -0.5)) overflow.push(el.tagName + '.' + String(el.className || '').slice(0, 30) + ' r=' + px(b.right));
  });
  const clipped = [];
  document.querySelectorAll('header.top *, .netbar *').forEach((el) => {
    if (!vis(el) || el.children.length) return;
    const cs = getComputedStyle(el);
    if ((el.textContent || '').trim() && (cs.overflowX === 'hidden' || cs.overflowX === 'clip' || cs.textOverflow === 'ellipsis')
        && el.scrollWidth > el.clientWidth + 1) clipped.push(String(el.className || el.tagName).slice(0, 26) + ':' + t(el).slice(0, 20) + ' ' + el.scrollWidth + '>' + el.clientWidth);
  });
  const hdr = document.querySelector('header.top');
  const brand = document.querySelector('header.top .brand');
  const meta = document.querySelector('.brand-meta');
  const pill = document.getElementById('btnNet');
  const tx = document.getElementById('netPillTx');
  const ic = pill ? pill.querySelector('.netpill-ic') : null;
  const dot = pill ? pill.querySelector('.netpill-dot') : null;
  const sum = document.querySelector('.top-sum');
  const date = document.getElementById('topDate');
  const bar = document.getElementById('netBar');
  const hr = hdr.getBoundingClientRect(), pr = pill.getBoundingClientRect(), mr = meta.getBoundingClientRect();
  const sr = sum.getBoundingClientRect(), dr = date.getBoundingClientRect();
  const br = (bar && !bar.hidden) ? bar.getBoundingClientRect() : null;
  const pcs = getComputedStyle(pill), dcs = getComputedStyle(dot);
  return {
    innerW: vw, docScrollW: de.scrollWidth, docClientW: de.clientWidth, docOverflowX: de.scrollWidth > de.clientWidth,
    overflow: overflow.slice(0, 8), clipped: clipped.slice(0, 8),
    header: rect(hdr), brand: rect(brand), meta: rect(meta), pill: rect(pill), sum: rect(sum), date: rect(date),
    pillText: t(tx), pillAriaBusy: pill.getAttribute('aria-busy'),
    pillFont: pcs.fontSize, pillBg: pcs.backgroundColor, pillColor: pcs.color,
    dotBg: dcs.backgroundColor,
    icSpin: getComputedStyle(ic).animationName,
    bodyCls: document.body.className,
    pillInHeader: pr.top >= hr.top - 0.5 && pr.bottom <= hr.bottom + 0.5,
    pillRightOfDate: pr.left >= dr.right - 0.5,
    pillLeftOfSum: pr.right <= sr.left + 0.5,
    metaOneRow: Math.abs((pr.top + pr.height / 2) - (mr.top + mr.height / 2)) < 1.5,
    brandOverlapsSum: brand.getBoundingClientRect().right > sr.left + 0.5,
    barHidden: bar.hidden, barText: t(document.getElementById('netBarTx')),
    bar: br ? { x: px(br.x), y: px(br.y), w: px(br.width), h: px(br.height), right: px(br.right), bottom: px(br.bottom) } : null,
    barFont: bar ? getComputedStyle(bar).fontSize : '',
    barBg: bar ? getComputedStyle(bar).backgroundImage : '',
    barBelowHeader: br ? (br.y >= hr.bottom - 1 && br.y - hr.bottom < 14) : null,
    offHidden: document.getElementById('offBar').hidden,
    offDisplay: getComputedStyle(document.getElementById('offBar')).display,
    dateText: t(date), sumText: t(document.getElementById('topSum')),
    toastText: t(document.getElementById('toast')), toastOn: !!document.querySelector('#toast.on'),
    cards: document.querySelectorAll('#stmtList .stmt').length,
    todayRows: document.querySelectorAll('#todayList .trow:not(.thead)').length,
    ver: de.getAttribute('data-ver'),
  };
}
"""


def unlock(page, pin="1515"):
    page.wait_for_timeout(400)
    if page.evaluate("() => !document.querySelector('#pinGate') || document.querySelector('#pinGate').hidden"):
        return True
    for d in pin:
        page.click(f'#keypad .key[data-k="{d}"]')
    page.click("#pinOk")
    try:
        page.wait_for_function("() => document.querySelector('#pinGate').hidden", timeout=10000)
        return True
    except Exception:  # noqa: BLE001
        return False


def store_js(page):
    return page.evaluate(r"""() => {
      const out = {};
      for (let i = 0; i < localStorage.length; i++) {
        const k = localStorage.key(i);
        if (k.indexOf('seori.') === 0 && k !== 'seori.ui_state.v1') out[k] = localStorage.getItem(k);
      }
      return out;
    }""")


def checks_static():
    src = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()
    sw = open(os.path.join(ROOT, "sw.js"), encoding="utf-8").read()
    ok("A1 v29 표기 — data-ver=\"v29\" · app-version v29 · 주석 '서리놀이터 정산서 v29'",
       'data-ver="v29"' in src and '<meta name="app-version" content="v29">' in src and "서리놀이터 정산서 v29" in src)
    ok("A2 sw.js 캐시 seori-sales-v29 · 옛 캐시(v28~v14) 없음 · v14 아이콘 ASSETS 유지",
       "const CACHE = 'seori-sales-v29';" in sw
       and all(f"seori-sales-v{n}" not in sw for n in range(14, 29))
       and 'seori-sales-v29' in sw
       and all((f"'./{f}?v=14'") in sw for f in ["manifest.webmanifest", "icon-192.png", "icon-512.png", "icon-512-maskable.png", "icon-180.png"]),
       sw[:200])
    ok("A3 v27 CSS 마커 — .brand-meta · .netpill/dot/ic/tx · netspin · body.net-off/busy · .netbar[hidden] · .offbar 숨김",
       all(s in src for s in [
           ".brand-meta{display:flex;align-items:center;gap:6px;",
           ".netpill{\n    position:relative;flex:0 0 auto;display:inline-flex;",
           ".netpill-dot{width:6.5px;height:6.5px;border-radius:50%;background:#1E9A63;",
           ".netpill[aria-busy=\"true\"] .netpill-ic{animation:netspin .8s linear infinite;}",
           "@keyframes netspin{to{transform:rotate(360deg);}}",
           "body.net-off .netpill{background:var(--gold-soft);",
           "body.net-busy .netpill{background:var(--gold-soft);",
           ".netbar[hidden]{display:none;}",
           ".offbar{display:none;}",
           "@media (max-width:340px){\n    .brand-meta{gap:4px;}\n    .brand-meta > #topDate{font-size:11.5px;}",
       ]))
    ok("A4 v27 JS 마커 — netState/netPaint/netTeardown/netAlive/netReconnect/netAutoReconnect/netPullFromServer/netClearCaches/netUpdateSW",
       all(s in src for s in [
           "function netState(){", "function netPaint(){", "function netTeardown(){", "function netAlive(){",
           "function netReconnect(){", "function netAutoReconnect(){", "function netPullFromServer(){",
           "function netClearCaches(){", "function netUpdateSW(){", "function netRenderAfter(){",
           "function netCaptureInput(){", "function netRestoreInput(",
           "var NET_MS = 60000;",
           "var NET_COLS = ['entries', 'regulars', 'addrdb', 'hiddenCards', 'archives'];",
           "var NET_QCOLS = ['photo_items', 'ai_send_queue', 'cs_items'];",
           "fs.getDocsFromServer(fs.query(col))",
           "keys.filter(function(k){ return String(k).indexOf('seori-sales-') === 0; })",
           "navigator.serviceWorker.getRegistration().then(function(r){ if (r) r.update(); })",
       ]))
    ok("A5 v27 마크업 — .brand-meta 안 #topDate + #btnNet(🔄 ● #netPillTx 실시간) · </header> 뒤 #netBar(#netBarTx)",
       all(s in src for s in [
           '<div class="brand-meta">', '<p id="topDate"></p>',
           'class="netpill" id="btnNet" aria-label="서버 재연결 · 새로고침"',
           '<span class="netpill-ic" aria-hidden="true">🔄</span>',
           '<span class="netpill-dot" aria-hidden="true"></span>',
           '<span class="netpill-tx" id="netPillTx">실시간</span>',
           'class="netbar" id="netBar" hidden aria-live="polite"',
           '<span id="netBarTx">⚠️ 끊김 → 🔄 누르면 바로 복구</span>',
       ]) and src.index('id="btnNet"') < src.index('id="topSum"')
         and src.index('</header>') < src.index('id="netBar"') < src.index('<main>'))
    ok("A6 미리보기 전용(__setNet · seori_preview · net-off 수동 setter) 실제 앱에 없음",
       "__setNet" not in src and "seori_preview" not in src and "window.__setNet" not in src)
    ok("A7 v27 재연결 진입점 — visibilitychange/pageshow → netAutoReconnect · 알약/배너 클릭 → netReconnect · 오프라인/온라인 처리",
       all(s in src for s in [
           "netAutoReconnect();             /* 🔄 v27: 다시 보이면 오래된 구독·끊김 자동 재연결 (조용히) */",
           "netAutoReconnect();             /* 🔄 v27: bfcache·뒤로가기로 돌아오면 자동 재연결 (조용히) */",
           "if (pill) pill.addEventListener('click', function(){ netReconnect(); });",
           "if (bar) bar.addEventListener('click', function(){ netReconnect(); });",
           "window.addEventListener('offline', function(){ setSyncState('local'); netPaint(); });",
           "toast('⚠️ 서버가 아직 바쁘거나 인터넷이 끊겼어요 · 잠시 뒤 다시 눌러 주세요');",
       ]))
    ok("A8 v26·v25·v24 마커 보존 (kk26 인라인·후보 칩·📅 미니 달력·csBoard·원클릭전송 650ms)",
       all(s in src for s in ["function kk26CandsOf(", "function kk26FieldHtml(", "function kkcalBuild(",
                              'id="csBoard"', "var CS_COL = 'cs_items';", "setTimeout(step, 650)",
                              'data-act="photo-download"'])
       and "+ collageBtnHtml(g, n)" not in src)
    ok("A9 운영 경로 그대로 — SHOP = ['shops', 'seori'] · FB_CONF 유지 · 서버 재연결은 읽기(getDocsFromServer)만",
       "var SHOP = ['shops', 'seori'];" in src and "dream-karrot-shop" in src
       and "getDocsFromServer(fs.query(col))" in src and "getDocsFromServer(CL.authRef)" not in src)


def run_390(browser):
    ctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                              locale="ko-KR", timezone_id="Asia/Seoul", color_scheme="light",
                              service_workers="block", permissions=["clipboard-read", "clipboard-write"])
    ctx.add_init_script(seed_js())
    page = ctx.new_page()
    errs = []
    page.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
    page.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
    page.goto(f"http://127.0.0.1:{PORT}/index.html?mock=1", wait_until="load")
    unlocked = unlock(page)
    try:
        page.wait_for_function("() => document.querySelectorAll('#todayList .trow:not(.thead)').length >= 6", timeout=8000)
    except Exception:  # noqa: BLE001
        pass
    rows = page.evaluate("() => document.querySelectorAll('#todayList .trow:not(.thead)').length")
    ok("B0 비밀번호 1515 로 열림 · 오늘 내역 6줄", unlocked and rows >= 6, rows)
    page.wait_for_timeout(400)

    m = page.evaluate(NET_MEASURE_JS)
    ok("★ B1 390 실시간 — 헤더 날짜 옆 [🔄 ● 실시간](초록) · 배너 숨김 · 헤더 안·날짜 오른쪽·매출 버튼 왼쪽·같은 줄",
       m["pillText"] == "실시간" and m["pillAriaBusy"] is None and m["barHidden"] and m["barText"] == "⚠️ 끊김 → 🔄 누르면 바로 복구"
       and m["pillInHeader"] and m["pillRightOfDate"] and m["pillLeftOfSum"] and m["metaOneRow"]
       and not m["brandOverlapsSum"] and m["bodyCls"].strip() == "" and m["offHidden"] and m["offDisplay"] == "none",
       m)
    ok("★ B2 실시간 색·크기 — 알약 높이 25px·글자 12px·연초록(#E3F1E7)·초록 점(#1E9A63) · 회전 없음 · 넘침/잘림 0",
       abs(m["pill"]["h"] - 25) < 1.2 and m["pillFont"] == "12px"
       and m["pillBg"] == "rgb(227, 241, 231)" and m["dotBg"] == "rgb(30, 154, 99)"
       and m["icSpin"] == "none" and not m["overflow"] and not m["clipped"] and not m["docOverflowX"],
       (m["pill"], m["pillFont"], m["pillBg"], m["dotBg"], m["icSpin"], m["overflow"], m["clipped"]))
    _n = datetime.datetime.now(KST)
    _wd = "일월화수목금토"[(_n.weekday() + 1) % 7]
    _today_lab = f"{_n.month}월 {_n.day}일 {_wd}요일"
    ok(f"★ B3 날짜 글씨 '{_today_lab}' 그대로 · 매출 버튼 '오늘 ▾ / 50,000원' 그대로 · 상단 바로 아래 1번 탭 📅 바",
       m["dateText"] == _today_lab and m["sumText"] == "50,000원"
       and "오늘" in page.evaluate("() => document.getElementById('btnRegHistory').textContent"),
       (m["dateText"], m["sumText"]))
    page.screenshot(path=os.path.join(PREVIEW, "v27_390_live.png"))
    print("SHOT", os.path.join(PREVIEW, "v27_390_live.png"))

    # ── 알약 탭 (?mock=1) — 서버에 연결하지 않는다는 안내 · 로컬 저장 그대로 ──
    before = store_js(page)
    page.click("#btnNet")
    page.wait_for_timeout(350)
    m2 = page.evaluate(NET_MEASURE_JS)
    after = store_js(page)
    ok("★ B4 ?mock=1 알약 탭 → '🧪 검사 모드예요 · 서버에는 연결하지 않아요' 토스트 · 알약 '실시간' 유지 · 로컬 저장 그대로",
       "검사 모드" in m2["toastText"] and m2["pillText"] == "실시간" and m2["barHidden"] is True and before == after,
       (m2["toastText"], m2["pillText"], changes(before, after)))
    wait_toast_gone(page)

    # ── 오프라인 → 끊김 알약 + 노란 배너 ──
    ctx.set_offline(True)
    page.wait_for_timeout(500)
    off = page.evaluate(NET_MEASURE_JS)
    ok("★ B5 오프라인 → [🔄 ● 끊김](노란 알약 #FCF1D8·점 #B47A12·글자 #7A5408) · body.net-off · 배너 표시",
       off["pillText"] == "끊김" and "net-off" in off["bodyCls"]
       and off["pillBg"] == "rgb(252, 241, 216)" and off["dotBg"] == "rgb(180, 122, 18)" and off["pillColor"] == "rgb(122, 84, 8)"
       and not off["barHidden"] and off["barText"] == "⚠️ 끊김 → 🔄 누르면 바로 복구",
       (off["pillText"], off["bodyCls"], off["pillBg"], off["dotBg"], off["pillColor"], off["barHidden"], off["barText"]))
    ok("★ B6 끊김 배너 — 헤더 바로 아래 전체 폭(높이 40px·radius 14·글자 14.5px 노란색) · 헤더 안 알약은 그대로 · 넘침/잘림 0",
       off["bar"] is not None and off["barBelowHeader"] and off["bar"]["h"] >= 39 and abs(off["bar"]["w"] - 362) < 2
       and off["barFont"] == "14.5px" and "255, 244, 210" in off["barBg"]
       and off["pillInHeader"] and off["pillLeftOfSum"] and not off["overflow"] and not off["clipped"] and not off["docOverflowX"],
       (off["bar"], off["barFont"], off["barBg"], off["barBelowHeader"], off["overflow"], off["clipped"]))
    page.screenshot(path=os.path.join(PREVIEW, "v27_390_offline.png"))
    print("SHOT", os.path.join(PREVIEW, "v27_390_offline.png"))

    # ── 오프라인 상태에서 알약 탭 → 실패 토스트 · 끊김 유지 ──
    wait_toast_gone(page)
    page.click("#btnNet")
    page.wait_for_timeout(400)
    off2 = page.evaluate(NET_MEASURE_JS)
    ok("★ B7 오프라인에서 알약 탭 → '⚠️ 서버가 아직 바쁘거나 인터넷이 끊겼어요' 토스트 · 끊김 유지 · 배너 그대로",
       "서버가 아직 바쁘거나 인터넷이 끊겼어요" in off2["toastText"] and off2["pillText"] == "끊김"
       and not off2["barHidden"] and "net-off" in off2["bodyCls"], (off2["toastText"], off2["pillText"], off2["barHidden"]))

    # ── 온라인 복귀 → 실시간 · 배너 숨김 ──
    ctx.set_offline(False)
    page.wait_for_timeout(600)
    back = page.evaluate(NET_MEASURE_JS)
    ok("★ B8 온라인 복귀 → [🔄 ● 실시간](초록) · 배너 숨김 · body.net-off 해제 · #offBar 표시 안 함",
       back["pillText"] == "실시간" and back["barHidden"] and "net-off" not in back["bodyCls"]
       and back["pillBg"] == "rgb(227, 241, 231)" and back["offHidden"] and back["offDisplay"] == "none",
       (back["pillText"], back["barHidden"], back["bodyCls"], back["pillBg"]))
    page.screenshot(path=os.path.join(PREVIEW, "v27_390_live_after.png"))

    ok("B9 390 콘솔/페이지 오류 0건", not errs, errs[:4])
    ctx.close()


def changes(a, b):
    return sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k))[:6]


def wait_toast_gone(page):
    try:
        page.wait_for_function("() => { const t = document.getElementById('toast'); return !t || !t.classList.contains('on'); }", timeout=4000)
    except Exception:  # noqa: BLE001
        pass


def run_320(browser):
    ctx = browser.new_context(viewport={"width": 320, "height": 568}, device_scale_factor=2,
                              locale="ko-KR", timezone_id="Asia/Seoul", color_scheme="light", service_workers="block")
    ctx.add_init_script(seed_js())
    page = ctx.new_page()
    errs = []
    page.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
    page.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
    page.goto(f"http://127.0.0.1:{PORT}/index.html?mock=1", wait_until="load")
    ok("C0 320 비밀번호 1515 로 열림", unlock(page))
    page.wait_for_timeout(500)
    m = page.evaluate(NET_MEASURE_JS)
    ok("★ C1 320×568 실시간 — 알약 23px·글자 11px·날짜 11.5px·헤더 안 한 줄 · 넘침/잘림 0",
       m["pillText"] == "실시간" and abs(m["pill"]["h"] - 23) < 1.2 and m["pillFont"] == "11px"
       and m["pillInHeader"] and m["pillRightOfDate"] and m["pillLeftOfSum"] and m["metaOneRow"]
       and not m["overflow"] and not m["clipped"] and not m["docOverflowX"],
       (m["pill"], m["pillFont"], m["overflow"], m["clipped"], m["metaOneRow"]))
    page.screenshot(path=os.path.join(PREVIEW, "v27_320_live.png"))
    print("SHOT", os.path.join(PREVIEW, "v27_320_live.png"))

    ctx.set_offline(True)
    page.wait_for_timeout(500)
    off = page.evaluate(NET_MEASURE_JS)
    ok("★ C2 320×568 끊김 — 노란 알약 + 배너 글자 13px · 헤더 바로 아래 · 넘침/잘림 0",
       off["pillText"] == "끊김" and not off["barHidden"] and off["barFont"] == "13px"
       and off["barBelowHeader"] and not off["overflow"] and not off["clipped"] and not off["docOverflowX"],
       (off["pillText"], off["barFont"], off["bar"], off["overflow"], off["clipped"]))
    page.screenshot(path=os.path.join(PREVIEW, "v27_320_offline.png"))
    print("SHOT", os.path.join(PREVIEW, "v27_320_offline.png"))
    ok("C3 320 콘솔/페이지 오류 0건", not errs, errs[:4])
    ctx.close()


def run_regression_smoke(browser):
    ctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                              locale="ko-KR", timezone_id="Asia/Seoul", service_workers="block")
    ctx.add_init_script(seed_js())
    page = ctx.new_page()
    errs = []
    page.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
    page.goto(f"http://127.0.0.1:{PORT}/index.html?mock=1", wait_until="load")
    ok("D0 열림", unlock(page))
    page.wait_for_timeout(400)
    # 1번 탭 입력칸에 적고 → 2번 탭 갔다 돌아오기(자동 재연결 경로) → 입력값 유지
    page.fill("#inpTikTok", "입력중손님")
    page.fill("#inpPrice", "12000")
    page.dispatch_event("#inpTikTok", "focus")
    page.click(".tabbar .tb[data-tab='statement']")
    page.wait_for_timeout(500)
    cards = page.evaluate("() => document.querySelectorAll('#stmtList .stmt').length")
    ok("D1 2번 탭 카드 6장 · v26 카톡 인라인 칸 있음 · 📅 미니 달력 토글 있음",
       cards == 6 and page.evaluate("() => !!document.querySelector('#stmtList .kk26-in') && !!document.getElementById('kkcalToggle2')"),
       cards)
    # pageshow 이벤트 → 자동 재연결 경로 실행 (mock) — 오류 없고 토스트 없음 · 화면 유지
    page.evaluate("() => window.dispatchEvent(new PageTransitionEvent('pageshow', { persisted: true }))")
    page.wait_for_timeout(300)
    st = page.evaluate("() => ({ toast: (document.querySelector('#toast')||{}).textContent || '', cards: document.querySelectorAll('#stmtList .stmt').length, bar: document.getElementById('netBar').hidden })")
    ok("D2 pageshow(자동 재연결 경로) — 토스트 없음 · 끊김 배너 없음 · 카드 그대로 (mock)", st["toast"].strip() == "" and st["cards"] == 6 and st["bar"], st)
    page.click(".tabbar .tb[data-tab='input']")
    page.wait_for_timeout(300)
    vals = page.evaluate("() => ({ t: document.getElementById('inpTikTok').value, p: document.getElementById('inpPrice').value })")
    ok("D3 1번 탭 초안 입력값 그대로 (입력중손님 · 12,000)", vals["t"] == "입력중손님" and vals["p"].replace(",", "") == "12000", vals)
    ok("D4 회귀 스모크 콘솔 오류 0", not errs, errs[:4])
    ctx.close()


def main():
    srv = serve()
    try:
        checks_static()
        with sync_playwright() as p:
            browser = p.chromium.launch(args=["--no-sandbox"])
            try:
                run_390(browser)
                run_320(browser)
                run_regression_smoke(browser)
            finally:
                browser.close()
    finally:
        srv.shutdown()
    json.dump({"results": results}, open(os.path.join(LOGS, "test_v27_ui_result.json"), "w", encoding="utf-8"),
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
