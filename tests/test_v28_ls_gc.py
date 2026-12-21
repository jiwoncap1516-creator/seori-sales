#!/usr/bin/env python3
"""서리놀이터 정산서 v29 — 로컬 ?mock=1 검사 (🧹 localStorage 저장공간 자동 정리 · 기록 복구)

  A. 정적 — v29 표기 · sw 캐시 seori-sales-v29 · v28 JS 마커(gcLocalStorage · lsBootCheck ·
             lsBootRecover · lsPullAndRender · lsTodayEntryCount · LS_MEM · lsEntryIsOld 등)
             · v27/v26/v25/v24 마커 유지 · 미리보기 전용 없음
  B. 5MB 꽉 찬 상태(390×844) — 오래된 archives · 10일 전 entries · photo_items 사본 · 다른 앱 filler
     ① 부팅 자동 정리 — archives(단 pending 보관함은 유지) · 7일 넘은 entries(pending 은 유지) ·
        photo_items 사본 삭제 / 오늘·어제 entries · pending · tomb · pin · pinOk · dev · ui_state ·
        regulars · addrdb · 다른 앱 filler 는 그대로
     ② 정리 뒤 새 판매 등록 → localStorage 에 저장되고 오늘 목록·합계에 정상 렌더링
  C. 정리해도 가득 찬 경우(2일 전 entries 만 남음) — 판매 저장 시 QuotaExceededError →
     gcLocalStorage('safe') → gcLocalStorage('hard') 가 오늘·어제 외 가장 오래된 날짜 entries 부터
     하나씩 비우며 저장 성공 → 새 entries 가 localStorage 에 저장 · 오늘·어제·보호 키 그대로
  D. 다른 앱이 5MB 를 다 쓰고 서리놀이터 찌꺼기가 없는 경우 — 저장 실패 시 메모리(LS_MEM)로
     화면 세션 동안 판매가 등록·표시됨(옛 0원 멈춤 없음) · 다른 앱 filler 는 1개도 지우지 않음
  E. 사용량이 낮을 때 — 오래된 entries 를 굳이 지우지 않는다 (자동 정리는 사용량 높거나 실패 시에만)
  F. 320×568 · 콘솔 오류 0 · v27 실시간 알약 그대로

실행:
  LD_LIBRARY_PATH=/workspace/.pwlibs/root/usr/lib/x86_64-linux-gnu:/workspace/.pwlibs/root/usr/lib \
    python3 tests/test_v28_ls_gc.py
"""
import datetime
import functools
import http.server
import json
import os
import threading

from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PORT = 8894
PREVIEW = os.path.join(ROOT, "_test", "v28")
LOGS = os.path.join(ROOT, "tests", "logs")
PIN_HASH = "3b63292c8999a662b5a4d827c750e05f121959b2327dea15a709b9b9999ae972"  # sha256('seori:1515')
os.makedirs(PREVIEW, exist_ok=True)
os.makedirs(LOGS, exist_ok=True)

KST = datetime.timezone(datetime.timedelta(hours=9))
NOW = datetime.datetime.now(KST)
TODAY = NOW.strftime("%Y-%m-%d")
YDAY = (NOW - datetime.timedelta(days=1)).strftime("%Y-%m-%d")
D2 = (NOW - datetime.timedelta(days=2)).strftime("%Y-%m-%d")
D3 = (NOW - datetime.timedelta(days=3)).strftime("%Y-%m-%d")
OLD10 = (NOW - datetime.timedelta(days=10)).strftime("%Y-%m-%d")
OLD12 = (NOW - datetime.timedelta(days=12)).strftime("%Y-%m-%d")

results = []


def ok(name, cond, detail=""):
    results.append((name, bool(cond), "" if cond else str(detail)[:1500]))
    print(("PASS " if cond else "FAIL ") + name + (("  — " + str(detail)[:500]) if detail and not cond else ""))


def serve():
    class H(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a, **k):
            pass
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", PORT), functools.partial(H, directory=ROOT))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


# ── 시드 스크립트 (init script — 첫 로드에만) ────────────────────────────────
def seed_js(entries, setup_before_fill, fill_js, guard="__v28_seed"):
    return r"""
(function(){
  try { if (sessionStorage.getItem('__GUARD__')) return; sessionStorage.setItem('__GUARD__', '1'); } catch (e) {}
  try { localStorage.clear(); } catch (e) {}
  function ent(id, date, no, tt, price){
    var o = { id: id, no: no, date: date, tiktok: tt, kakao: '', price: price,
              ts: date + 'T10:' + (no < 10 ? '0' : '') + no + ':00', updatedAt: 1000 + no };
    localStorage.setItem('seori.entry.v1.' + id, JSON.stringify(o));
  }
  var S = __SEED__;
  localStorage.setItem('seori.pin.v1', S.pin);
  localStorage.setItem('seori.pinok.v1', S.pin);
  localStorage.setItem('seori.dev.v1', '1');
  localStorage.setItem('seori.ui_state.v1', JSON.stringify({ v: 1, tab: 'input' }));
  localStorage.setItem('seori.regular.v1.r1', JSON.stringify({ id: 'r1', tiktok: '단골님', kakao: '', ts: S.today + 'T08:00:00', updatedAt: 1 }));
  localStorage.setItem('seori.addrdb.v1.a1', JSON.stringify({ id: 'a1', name: '단골님', phone: '010-1111-2222', addr: '경기도 평택시 목천로 1', kakao: '', ts: S.today + 'T09:00:00', updatedAt: 1 }));
  S.entries.forEach(function(e){ ent(e[0], e[1], e[2], e[3], e[4]); });
  __BEFORE__
  __FILL__
})();
""".replace("__GUARD__", guard).replace("__SEED__", json.dumps({
        "pin": PIN_HASH, "today": TODAY, "entries": entries
    }, ensure_ascii=False)).replace("__BEFORE__", setup_before_fill).replace("__FILL__", fill_js)


FILL_TO_QUOTA = r"""
  function fillToQuota(prefix, chunk, startAt){
    var i = startAt || 0, last = null;
    while (true){
      var k = prefix + i, v = chunk;
      try { localStorage.setItem(k, v); last = k; }
      catch (e) { last = k; break; }
      i++;
      if (i > 200) break;
    }
    return last;
  }
"""
FILL_UNTIL = FILL_TO_QUOTA + r"""
  var lastK = fillToQuota('other_app_bulk_', new Array(100001).join('x'), 0);
  try { localStorage.removeItem(lastK); } catch (e) {}   /* 마지막 조각을 빼서 여유 공간을 남긴다 */
"""
# 남은 공간을 1글자 단위까지 조여 완전히 꽉 채운다 (저장 실패 → gc 재시도 경로 검사용)
FILL_EXACT = r"""
  function fillExact(prefix, sizes){
    sizes.forEach(function(sz){
      var chunk = new Array(sz + 1).join('x'), i = 0;
      while (i < 300){
        try { localStorage.setItem(prefix + sz + '_' + i, chunk); i++; } catch (e) { break; }
      }
    });
  }
  fillExact('other_app_fine_', [100000, 10000, 1000, 100, 10, 1]);
"""


def state_keys_js():
    return r"""() => {
      const keys = [];
      for (let i = 0; i < localStorage.length; i++) keys.push(localStorage.key(i));
      const unus = keys.filter(k => k.indexOf('other_app_') === 0).length;
      const ent = {};
      keys.filter(k => k.indexOf('seori.entry.v1.') === 0).forEach(k => { const o = JSON.parse(localStorage.getItem(k)); ent[k.slice(15)] = o.date; });
      const byDate = {};
      Object.values(ent).forEach(d => { byDate[d] = (byDate[d] || 0) + 1; });
      let all = 0; keys.forEach(k => all += k.length + (localStorage.getItem(k) || '').length);
      return { keys, unus, ent, byDate, all,
        has: k => keys.indexOf(k) >= 0,
        archives: keys.filter(k => k.indexOf('seori.archives.v1.') === 0),
        photos: keys.filter(k => k.indexOf('seori.photo_items') === 0 || k.indexOf('seori.photos.cache') === 0),
        hasKey: Object.fromEntries(['seori.pending.v1','seori.tomb.v1','seori.pin.v1','seori.pinok.v1','seori.dev.v1','seori.ui_state.v1','seori.regular.v1.r1','seori.addrdb.v1.a1'].map(k => [k, keys.indexOf(k) >= 0])) };
    }"""


def ui_js():
    return r"""() => {
      const t = (e) => e ? (e.textContent || '').replace(/\s+/g, ' ').trim() : '';
      return {
        rows: document.querySelectorAll('#todayList .trow:not(.thead)').length,
        names: [...document.querySelectorAll('#todayList .trow:not(.thead)')].map(x => t(x)).join(' | '),
        sum: t(document.getElementById('topSum')),
        pill: t(document.getElementById('netPillTx')),
        barHidden: document.getElementById('netBar').hidden,
        ver: document.documentElement.getAttribute('data-ver'),
        toast: t(document.getElementById('toast')),
      };
    }"""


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


def add_sale(page, name, price="7000"):
    page.click(".tabbar .tb[data-tab='input']")
    page.wait_for_timeout(200)
    page.fill("#inpTikTok", name)
    page.fill("#inpPrice", price)
    page.click("#btnSubmit")
    page.wait_for_timeout(700)


def open_ctx(browser, seed, width=390, height=844, logs=None, errs=None):
    ctx = browser.new_context(viewport={"width": width, "height": height}, device_scale_factor=2,
                              locale="ko-KR", timezone_id="Asia/Seoul", color_scheme="light",
                              service_workers="block")
    ctx.add_init_script(seed)
    page = ctx.new_page()
    page.on("console", lambda m: (logs.append(m.text) if logs is not None else None) if m.type in ("info", "warning") else (errs.append(m.text) if (errs is not None and m.type == "error") else None))
    page.on("pageerror", lambda e: errs.append("pageerror: " + str(e)) if errs is not None else None)
    page.goto(f"http://127.0.0.1:{PORT}/index.html?mock=1", wait_until="load")
    page.wait_for_timeout(700)
    return ctx, page


# ── A. 정적 ─────────────────────────────────────────────────────────────────
def checks_static():
    src = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()
    sw = open(os.path.join(ROOT, "sw.js"), encoding="utf-8").read()
    ok("A1 v29 표기 — data-ver=\"v29\" · app-version v29 · 주석 '서리놀이터 정산서 v29'",
       'data-ver="v29"' in src and '<meta name="app-version" content="v29">' in src and "서리놀이터 정산서 v29" in src)
    ok("A2 sw.js 캐시 seori-sales-v29 · 옛 캐시(v14~v28) 없음 · v14 아이콘 ASSETS 유지",
       "const CACHE = 'seori-sales-v29';" in sw
       and all(f"seori-sales-v{n}" not in sw for n in range(14, 29))
       and 'seori-sales-v29' in sw
       and all((f"'./{f}?v=14'") in sw for f in ["manifest.webmanifest", "icon-192.png", "icon-512.png", "icon-512-maskable.png", "icon-180.png"]),
       sw[:200])
    ok("A3 v28 JS 마커 — gcLocalStorage · lsBootCheck · lsBootRecover · lsPullAndRender · lsTodayEntryCount · lsAllKeys · lsIsQuota · lsEntryIsOld · LS_MEM · LS_GC",
       all(s in src for s in [
           "function gcLocalStorage(mode, probeK, probeV){",
           "function lsBootCheck(reason){",
           "function lsBootRecover(){",
           "function lsPullAndRender(){",
           "function lsTodayEntryCount(){",
           "function lsAllKeys(){",
           "function lsIsQuota(e){",
           "function lsEntryIsOld(date){",
           "function lsIsProtectedKey(k){",
           "var LS_MEM = {};",
           "var LS_GC = {",
           "var LS_QUOTA_CHARS = 5242880;",
           "var LS_HIGH_ALL = 4200000;",
           "var LS_HIGH_SEORI = 1200000;",
           "var LS_KEEP_DAYS = 7;",
           "lsBootCheck('init');",
           "lsBootCheck('boot');",
           "lsBootCheck('reconnect');",
           "lsBootRecover();",
           "gcLocalStorage('safe')",
           "gcLocalStorage('hard', k, v)",
           "netPullFromServer()",
       ]))
    ok("A4 v28 자동 정리 대상 마커 — archives · 7일 넘은 entries · photo_items 사본 · pending 보호",
       all(s in src for s in [
           "k.indexOf(K.archives) !== 0",
           "lsEntryIsOld(lsEntryDateOf(k))",
           "k.indexOf('seori.photo_items') !== 0 && k.indexOf('seori.photos.cache') !== 0",
           "if (pendingArch[id] || lsIsProtectedKey(k)) return;",
           "if (pendingEntries[id] || lsIsProtectedKey(k)) return;",
           "LS_MEM[_lsk] = _lsv; LS_GC.mem++;",
       ]))
    ok("A5 보호 키 — pending · tomb · pin · pinOk · dev · ui_state · regulars · addrdb · hiddenCards · mock",
       all(s in src for s in [
           "if (k === P.pending || k === P.tomb || k === P.pin || k === P.pinOk || k === P.dev) return true;",
           "if (k === 'seori.ui_state.v1') return true;",
           "if (k.indexOf('seori.regular.v1.') === 0 || k.indexOf('seori.regular.') === 0) return true;",
           "if (k.indexOf('seori.addrdb.v1.') === 0 || k.indexOf('seori.addrdb.legacy.v1') === 0) return true;",
           "if (k.indexOf('seori.hiddenCards.v1.') === 0) return true;",
           "if (k.indexOf('mock') >= 0) return true;",
       ]))
    ok("A6 v27·v26·v25·v24 마커 보존 (실시간 알약 · 끊김 배너 · netReconnect · kk26 · csBoard · 원클릭전송)",
       all(s in src for s in ["function netReconnect(){", "function netAutoReconnect(){", "function netPullFromServer(){",
                              "function netClearCaches(){", 'id="btnNet"', 'id="netBar"',
                              "function kk26CandsOf(", 'id="csBoard"', 'data-act="photo-download"']))
    ok("A7 미리보기 전용 훅 없음 (__setNet · seori_preview · __v28 훅)",
       "__setNet" not in src and "seori_preview" not in src and "window.__v28" not in src)
    ok("A8 운영 경로 그대로 — SHOP = ['shops', 'seori'] · 서버 복구는 읽기(getDocsFromServer)만",
       "var SHOP = ['shops', 'seori'];" in src and "dream-karrot-shop" in src and "getDocsFromServer(fs.query(col))" in src)


# ── B. 5MB 꽉 찬 상태 → 부팅 자동 정리 → 저장·렌더 ──────────────────────────
def run_b(browser):
    entries = [
        ["t1", TODAY, 1, "오늘손님1", 5000], ["t2", TODAY, 2, "오늘손님2", 7000], ["t3", TODAY, 3, "오늘손님3", 9000],
        ["t4", TODAY, 4, "오늘손님4", 11000], ["t5", TODAY, 5, "오늘손님5", 13000], ["t6", TODAY, 6, "오늘손님6", 15000],
        ["y1", YDAY, 1, "어제손님1", 6000], ["y2", YDAY, 2, "어제손님2", 8000], ["y3", YDAY, 3, "어제손님3", 10000],
    ] + [[f"o{i}", OLD10 if i % 2 else OLD12, i, f"옛손님{i}", 5000] for i in range(1, 21)]
    before = r"""
  /* 💾 보관함 로컬 사본 5개 (arc1 은 아직 못 올린 pending → 지우면 안 된다) — 40k 글자씩 */
  for (var a = 1; a <= 5; a++){
    localStorage.setItem('seori.archives.v1.arc' + a, JSON.stringify({
      id: 'arc' + a, t: '보관' + a, k: '', name: '보관' + a, ids: ['x' + a],
      at: Date.now(), updatedAt: 10 + a, pad: new Array(40001).join('a') }));
  }
  /* 사진 사본이 localStorage 에 들어있는 경우(있으면 정리 대상) */
  localStorage.setItem('seori.photo_items.cache1', JSON.stringify({ pk: 'p1', dataUrl: 'data:image/jpeg;base64,' + new Array(50001).join('A') }));
  localStorage.setItem('seori.pending.v1', JSON.stringify({ entries: { o1: true }, archives: { arc1: true }, regulars: {}, addrdb: {}, hiddenCards: {}, auth: {} }));
  localStorage.setItem('seori.tomb.v1', JSON.stringify({ entries: { tomb1: Date.now() }, regulars: {}, addrs: {}, addrdb: {}, hiddenCards: {}, archives: {} }));
"""
    seed = seed_js(entries, before, FILL_UNTIL, guard="__v28_seedB")
    logs, errs = [], []
    ctx, page = open_ctx(browser, seed, logs=logs, errs=errs)
    try:
        unlocked = unlock(page)
        st = page.evaluate(state_keys_js())
        ok("★ B0 5MB 꽉 찬 상태에서 열림 · 사용량이 높아 부팅 자동 정리 실행",
           unlocked and any("[ls-gc] init" in x for x in logs), (unlocked, [x for x in logs if "[ls-gc]" in x][:4]))
        ok("★ B1 오래된 archives 로컬 사본 정리 — arc2~5 삭제 · 아직 못 올린 pending arc1 은 유지",
           ("seori.archives.v1.arc1" in st["keys"]) and all(f"seori.archives.v1.arc{a}" not in st["keys"] for a in (2, 3, 4, 5)),
           st["archives"])
        ok("★ B2 7일 이상 지난 entries 정리 — 옛날(10·12일 전) 20개 삭제 · pending 인 o1 은 유지",
           st["byDate"].get(OLD12, 0) == 0 and st["byDate"].get(OLD10, 0) == 1 and "o1" in st["ent"] and st["ent"].get("o1") == OLD10,
           st["byDate"])
        ok("★ B3 photo_items 사본 정리 · 다른 앱(other_app_bulk_*) filler 는 1개도 지우지 않음",
           not st["photos"] and st["unus"] >= 30,
           (st["photos"], st["unus"]))
        ok("★ B4 오늘 6 · 어제 3 entries 그대로 · pending/tomb/pin/pinOk/dev/ui_state/regulars/addrdb 그대로",
           st["byDate"].get(TODAY, 0) == 6 and st["byDate"].get(YDAY, 0) == 3
           and all(st["hasKey"].values()), st["hasKey"])
        ui = page.evaluate(ui_js())
        ok("★ B5 정리 뒤 오늘 6줄 렌더 · 합계 60,000원 · v27 실시간 알약 그대로",
           ui["rows"] == 6 and ui["sum"] == "60,000원" and ui["pill"] == "실시간" and ui["barHidden"] and ui["ver"] == "v29", ui)
        page.screenshot(path=os.path.join(PREVIEW, "v28_390_b_after_gc.png"))
        # 정리 뒤 새 판매 → localStorage 에 저장되고 오늘 목록·합계 반영
        add_sale(page, "새손님", "7000")
        st2 = page.evaluate(state_keys_js())
        ui2 = page.evaluate(ui_js())
        new_ids = [k for k, d in st2["ent"].items() if d == TODAY and k not in ("t1", "t2", "t3", "t4", "t5", "t6")]
        ok("★ B6 정리 뒤 새 판매 등록 → localStorage 에 정상 저장(QuotaExceeded 없음) · 7줄 · 67,000원 렌더",
           len(new_ids) == 1 and ui2["rows"] == 7 and ui2["sum"] == "67,000원" and "새손님" in ui2["names"],
           (new_ids, ui2))
        ok("B7 콘솔/페이지 오류 0", not errs, errs[:4])
    finally:
        ctx.close()


# ── C. 정리해도 가득 참 → QuotaExceededError → hard gc 순차 제거 → 저장 성공 ──
def run_c(browser):
    entries = [["t1", TODAY, 1, "오늘손님1", 5000], ["t2", TODAY, 2, "오늘손님2", 7000], ["t3", TODAY, 3, "오늘손님3", 9000],
               ["y1", YDAY, 1, "어제손님1", 6000], ["y2", YDAY, 2, "어제손님2", 8000]] \
        + [[f"d2_{i}", D2, i, f"그제손님{i}", 5000] for i in range(1, 31)] \
        + [[f"d3_{i}", D3, i, f"사흘전손님{i}", 5000] for i in range(1, 11)]
    before = r"""
  localStorage.setItem('seori.pending.v1', JSON.stringify({ entries: {}, regulars: {}, addrs: {}, addrdb: {}, hiddenCards: {}, archives: {}, auth: {} }));
  localStorage.setItem('seori.tomb.v1', JSON.stringify({ entries: {}, regulars: {}, addrs: {}, addrdb: {}, hiddenCards: {}, archives: {} }));
"""
    seed = seed_js(entries, before, FILL_EXACT, guard="__v28_seedC")
    logs, errs = [], []
    ctx, page = open_ctx(browser, seed, logs=logs, errs=errs)
    try:
        unlocked = unlock(page)
        ok("C0 열림 · 부팅 자동 정리 로그", unlocked and any("[ls-gc] init" in x for x in logs), [x for x in logs if "[ls-gc]" in x][:4])
        add_sale(page, "꽉찬손님", "9000")
        st = page.evaluate(state_keys_js())
        ui = page.evaluate(ui_js())
        new_ids = [k for k, d in st["ent"].items() if d == TODAY and k not in ("t1", "t2", "t3")]
        ok("★ C1 QuotaExceededError → gcLocalStorage('safe'→'hard') 재시도로 새 판매가 localStorage 에 저장됨",
           len(new_ids) == 1 and any("hard" in x for x in logs), (new_ids, [x for x in logs if "[ls-gc]" in x][:6]))
        ok("★ C2 오늘·어제 entries 는 그대로(3 + 2) · 오늘 목록 4줄 · 합계 30,000원 렌더",
           st["byDate"].get(TODAY, 0) == 4 and st["byDate"].get(YDAY, 0) == 2
           and ui["rows"] == 4 and ui["sum"] == "30,000원" and "꽉찬손님" in ui["names"], (st["byDate"], ui))
        d2n, d3n = st["byDate"].get(D2, 0), st["byDate"].get(D3, 0)
        ok("★ C3 hard 정리는 오늘·어제 외 가장 오래된 날짜부터 비움 — 사흘 전이 다 비워진 뒤에야 그제를 비운다",
           0 < (d2n + d3n) < 40 and (d2n < 30) == (d3n == 0), st["byDate"])
        ok("★ C4 보호 키(pending·tomb·pin·pinOk·dev·ui_state·regulars·addrdb) 그대로 · 다른 앱 filler 그대로",
           all(st["hasKey"].values()) and st["unus"] >= 30, (st["hasKey"], st["unus"]))
        page.screenshot(path=os.path.join(PREVIEW, "v28_390_c_hard_gc.png"))
        ok("C5 콘솔/페이지 오류 0 (QuotaExceededError 는 페이지 오류로 올리지 않음)", not errs, errs[:4])
    finally:
        ctx.close()


# ── D. 다른 앱이 5MB 다 씀 · 서리놀이터 찌꺼기 0 → 메모리(LS_MEM)로 표시·등록 ──
def run_d(browser):
    entries = [["t1", TODAY, 1, "오늘손님1", 5000], ["t2", TODAY, 2, "오늘손님2", 7000], ["y1", YDAY, 1, "어제손님1", 6000]]
    before = r"""
  localStorage.setItem('seori.pending.v1', JSON.stringify({ entries: {}, regulars: {}, addrs: {}, addrdb: {}, hiddenCards: {}, archives: {}, auth: {} }));
  localStorage.setItem('seori.tomb.v1', JSON.stringify({ entries: {}, regulars: {}, addrs: {}, addrdb: {}, hiddenCards: {}, archives: {} }));
"""
    # 남은 공간을 다른 앱 filler 로 1글자 단위까지 채운다 (여유 0 → 저장 실패)
    seed = seed_js(entries, before, FILL_EXACT, guard="__v28_seedD")
    logs, errs = [], []
    ctx, page = open_ctx(browser, seed, logs=logs, errs=errs)
    try:
        unlocked = unlock(page)
        st = page.evaluate(state_keys_js())
        ui = page.evaluate(ui_js())
        ok("D0 열림 · 오늘 3줄(2 + 어제 1 아님 → 오늘 2줄) · 다른 앱 filler 그대로",
           unlocked and ui["rows"] == 2 and ui["sum"] == "12,000원" and st["unus"] >= 30, (ui, st["unus"]))
        add_sale(page, "메모리손님", "9000")
        st2 = page.evaluate(state_keys_js())
        ui2 = page.evaluate(ui_js())
        ok("★ D1 다른 앱이 5MB 를 다 써 저장 실패 → 메모리(LS_MEM)로 새 판매 등록·표시(3줄 · 21,000원) — 0원 멈춤 없음",
           ui2["rows"] == 3 and ui2["sum"] == "21,000원" and "메모리손님" in ui2["names"], (ui2, [x for x in logs if "[ls-gc]" in x][:5]))
        ok("★ D2 다른 앱 filler 는 1개도 지우지 않음 · 서리놀이터 보호 키 그대로 · 오늘 2 entries(localStorage)·어제 1 유지",
           st2["unus"] == st["unus"] and all(st2["hasKey"].values())
           and st2["byDate"].get(TODAY, 0) == 2 and st2["byDate"].get(YDAY, 0) == 1,
           (st["unus"], st2["unus"], st2["hasKey"], st2["byDate"]))
        ok("D3 콘솔/페이지 오류 0", not errs, errs[:4])
        page.screenshot(path=os.path.join(PREVIEW, "v28_390_d_mem_fallback.png"))
    finally:
        ctx.close()


# ── E. 사용량이 낮을 때 — 오래된 entries 를 굳이 지우지 않는다 ──────────────
def run_e(browser):
    entries = [["t1", TODAY, 1, "오늘손님1", 5000], ["o1", OLD10, 1, "옛손님1", 5000], ["o2", OLD12, 2, "옛손님2", 6000]]
    seed = r"""
(function(){
  try { if (sessionStorage.getItem('__v28_seedE')) return; sessionStorage.setItem('__v28_seedE', '1'); } catch (e) {}
  try { localStorage.clear(); } catch (e) {}
  var S = __SEED__;
  localStorage.setItem('seori.pin.v1', S.pin);
  localStorage.setItem('seori.pinok.v1', S.pin);
  S.entries.forEach(function(e){
    localStorage.setItem('seori.entry.v1.' + e[0], JSON.stringify({ id: e[0], no: e[2], date: e[1], tiktok: e[3], kakao: '', price: e[4], ts: e[1] + 'T10:00:00', updatedAt: 1 }));
  });
})();
""".replace("__SEED__", json.dumps({"pin": PIN_HASH, "entries": entries}, ensure_ascii=False))
    logs, errs = [], []
    ctx, page = open_ctx(browser, seed, logs=logs, errs=errs)
    try:
        unlocked = unlock(page)
        st = page.evaluate(state_keys_js())
        ok("★ E1 사용량이 낮으면 부팅 자동 정리 없음 — 10·12일 전 entries 도 그대로 (사용량 높거나 저장 실패 시에만)",
           unlocked and "o1" in st["ent"] and "o2" in st["ent"] and not any("[ls-gc]" in x for x in logs),
           (st["byDate"], [x for x in logs if "[ls-gc]" in x][:3]))
        ui = page.evaluate(ui_js())
        ok("E2 오늘 1줄 · 합계 5,000원", ui["rows"] == 1 and ui["sum"] == "5,000원", ui)
        ok("E3 콘솔/페이지 오류 0", not errs, errs[:4])
    finally:
        ctx.close()


# ── F. 320×568 ─────────────────────────────────────────────────────────────
def run_f(browser):
    entries = [["t1", TODAY, 1, "오늘손님1", 5000], ["t2", TODAY, 2, "오늘손님2", 7000]]
    before = r"""
  for (var a = 1; a <= 3; a++){
    localStorage.setItem('seori.archives.v1.arc' + a, JSON.stringify({ id: 'arc' + a, name: '보관' + a, ids: [], at: 1, updatedAt: a, pad: new Array(30001).join('z') }));
  }
"""
    seed = seed_js(entries, before, FILL_UNTIL, guard="__v28_seedF")
    logs, errs = [], []
    ctx, page = open_ctx(browser, seed, width=320, height=568, logs=logs, errs=errs)
    try:
        unlocked = unlock(page)
        m = page.evaluate(r"""() => ({ vw: innerWidth, sw: document.documentElement.scrollWidth, cw: document.documentElement.clientWidth,
            pill: (document.getElementById('netPillTx')||{}).textContent, rows: document.querySelectorAll('#todayList .trow:not(.thead)').length,
            arch: Object.keys(localStorage).filter(k => k.indexOf('seori.archives.v1.') === 0).length })""")
        ok("★ F1 320×568 — 자동 정리 뒤 가로 넘침 0 · 오늘 2줄 · 알약 실시간",
           unlocked and m["sw"] <= m["cw"] and m["rows"] == 2 and m["pill"] == "실시간" and m["arch"] == 0, m)
        page.screenshot(path=os.path.join(PREVIEW, "v28_320.png"))
        ok("F2 콘솔/페이지 오류 0", not errs, errs[:4])
    finally:
        ctx.close()


def main():
    srv = serve()
    try:
        checks_static()
        with sync_playwright() as p:
            browser = p.chromium.launch(args=["--no-sandbox"])
            try:
                run_b(browser)
                run_c(browser)
                run_d(browser)
                run_e(browser)
                run_f(browser)
            finally:
                browser.close()
    finally:
        srv.shutdown()
    json.dump({"results": results}, open(os.path.join(LOGS, "test_v28_ls_gc_result.json"), "w", encoding="utf-8"),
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
