#!/usr/bin/env python3
"""서리놀이터 v34 — 배포 주소 읽기 전용 검사 (🏷️ 드림 정산식 셀러 UI — 헤더 셀러 알약 · 슬림 표 셀러 알약 · #N번부터 끝까지 시트 · 셀러 관리 시트)

· 라이브 index.html · sw.js md5 = 로컬 파일 md5 (v34 그대로 서빙되는지)
· 라이브 sw.js 캐시 seori-sales-v34 · 옛 캐시 없음 · 검사용 훅 없음
· 운영 Firestore(dream-karrot-shop shops/seori) 쓰기 차단(Write/:commit/PATCH/PUT/DELETE 요청 abort)
  + 앞뒤 운영 전체 스냅샷(entries·config … ) 그대로인지 JS SDK 읽기 전용으로 확인 (쓰기 0)
· 390×844 라이브 ?v=34 — 비밀번호 1515 로 열어 읽기만:
    · [🔄 ● 실시간] · 배너 숨김 · data-ver=v34
    · 1번 탭에서 entries 가 있는 날(오늘 또는 가장 최근 지난 날)을 달력으로 골라 내역 표시
    · 3 판매 입력 헤더 오른쪽 셀러 알약(등록 셀러들 · 첫 셀러 활성) + (+) · 안내줄 '계속 ‘[셀러]’ 로 등록돼요 · 새로고침에도 유지'
    · 한 줄 슬림 표 6열(번호|틱톡|카톡|셀러|가격|관리) · 줄마다 셀러 알약(미지정 N개) · 줄높이 <=43px
    · 요약 한 줄(셀러별 · 미지정 · 전체 = 서버 집계) + ⚙ 셀러
    · 행 셀러 알약 톡(로컬만) → '#N번부터 끝까지 (M건)*' + '이 1줄만' 시트 → 스크린샷 → 닫기 (적용 버튼은 누르지 않음 · 쓰기 0)
    · 헤더 알약 '신입님' 탭(로컬 localStorage만) → 활성 전환 확인 → '배우님' 으로 되돌림
    · (+)·⚙ 셀러(로컬만) → 셀러 관리 시트(등록 셀러 0원 · 미지정 합계 · 대상 알약 · 이 날짜 전체/미지정만 버튼) → 스크린샷 → 닫기 (추가·삭제·일괄 버튼은 누르지 않음)
    · 📊 매출 탭의 그 날짜 상세 — 🏷️ 셀러별 매출 줄 합계 일치 · 줄 클릭(로컬 필터) → 스크린샷
· 1280×900 라이브 ?v=34 — 1번 탭 · 줄 시트 · 셀러 관리 시트 → 스크린샷
· 320×568 라이브 ?v=34 — 넘침 0 · 헤더 알약/알약/시트 · 스크린샷
· 콘솔 오류 0

실행:
  LD_LIBRARY_PATH=/workspace/.pwlibs/root/usr/lib/x86_64-linux-gnu:/workspace/.pwlibs/root/usr/lib \
    python3 tests/test_v34_live_readonly.py
"""
import datetime
import hashlib
import json
import math
import os
import re
import sys
import time

from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from altkey import alternate_key  # noqa: E402

URL = "https://jiwoncap1516-creator.github.io/seori-sales/"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PREVIEW = os.path.join(ROOT, "_test", "v34_live")
LOGS = os.path.join(ROOT, "tests", "logs")
COLS = ["entries", "regulars", "addrs", "addrdb", "hiddenCards", "archives", "photo_items", "ai_send_queue", "ai_cs_board", "cs_items"]
CFGS = ["dayclose", "auth", "shopinfo", "prices", "reghidden", "sellers"]
results = []
os.makedirs(PREVIEW, exist_ok=True)
os.makedirs(LOGS, exist_ok=True)

KST = datetime.timezone(datetime.timedelta(hours=9))
NOW = datetime.datetime.now(KST)
TODAY = NOW.strftime("%Y-%m-%d")


def ok(name, cond, detail=""):
    results.append((name, bool(cond), detail))
    print(("PASS " if cond else "FAIL ") + name + (("  — " + str(detail)[:600]) if detail and not cond else ""))


def wait_until(fn, timeout=20000, step=250):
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


def unlock(page, pin="1515"):
    page.wait_for_timeout(1200)
    if page.evaluate("() => !document.querySelector('#pinGate') || document.querySelector('#pinGate').hidden"):
        return True
    for d in pin:
        page.click(f'#keypad .key[data-k="{d}"]')
    page.click("#pinOk")
    return wait_until(lambda: page.evaluate("() => document.querySelector('#pinGate').hidden"), 20000)


def clean_err(e):
    return not any(x in str(e) for x in ("favicon", "Quota", "quota", "429", "ERR_INTERNET_DISCONNECTED",
                                          "ERR_NETWORK_CHANGED", "Failed to load resource: net::ERR",
                                          "Could not reach Cloud Firestore backend",
                                          "Failed to load resource: the server responded with a status of 400",
                                          "ERR_ABORTED"))


def tab(page, name, wait=800):
    page.click(f".tabbar .tb[data-tab='{name}']")
    page.wait_for_timeout(wait)


def fmt(n):
    return f"{n:,}원"


def js_round(x):
    return int(math.floor(x + 0.5))


def short_amt(n):
    """앱의 saleShortAmt 와 같은 규칙 (Math.round = .5 올림)"""
    n = int(n or 0)
    if not n:
        return "0"
    if n >= 100000000:
        return f"{js_round(n / 1000000) / 100:g}억"
    if n >= 10000000:
        return f"{js_round(n / 10000)}만"
    if n < 1000:
        return f"{n:,}원"
    return f"{js_round(n / 1000) / 10:g}만"


def num_of(s):
    d = re.sub(r"[^0-9]", "", str(s or ""))
    return int(d) if d else 0


MEASURE_JS = r"""
() => {
  const px = v => Math.round(v * 10) / 10;
  const t = (el) => el ? (el.textContent || '').replace(/\s+/g, ' ').trim() : '';
  const vis = el => !!el && !el.closest('[hidden]') && el.getClientRects().length > 0;
  const de = document.documentElement, vw = innerWidth;
  const overflow = [];
  document.querySelectorAll('body *').forEach(el => {
    if (!vis(el)) return;
    const cs = getComputedStyle(el);
    if (cs.position === 'fixed') return;
    const b = el.getBoundingClientRect();
    if (b.width > 0 && (b.right > vw + 0.6 || b.left < -0.6)) {
      const p = el.parentElement;
      if (!(p && getComputedStyle(p).overflowX !== 'visible')) overflow.push(String(el.className || el.tagName).slice(0, 30));
    }
  });
  const row = document.querySelector('#todayList .entry');
  const pill = document.querySelector('#todayList .slpill');
  const plus = document.getElementById('btnSellerPlus');
  const pop = document.getElementById('slPop'), sh = document.getElementById('slSheet');
  return {
    vw, ver: de.getAttribute('data-ver'), scrollW: de.scrollWidth, overflowN: overflow.length, overflow: overflow.slice(0, 8),
    pill: t(document.getElementById('netPillTx')), barHidden: document.getElementById('netBar').hidden,
    bodyCls: document.body.className,
    curTab: (document.querySelector('.tabbar .tb.on') || {}).getAttribute ? document.querySelector('.tabbar .tb.on').getAttribute('data-tab') : '',
    rows: document.querySelectorAll('#todayList .trow.entry').length,
    rowsSum: [...document.querySelectorAll('#todayList .trow.entry .tc-pr')].reduce((a, e) => a + (Number((e.textContent || '').replace(/[^0-9]/g, '')) || 0), 0),
    rowH: row ? px(row.getBoundingClientRect().height) : 0,
    pillH: pill ? px(pill.getBoundingClientRect().height) : 0,
    pillFs: pill ? getComputedStyle(pill).fontSize : '',
    theadCols: Array.from(document.querySelectorAll('#todayList .thead .tc')).map(e => t(e)),
    rowPills: Array.from(document.querySelectorAll('#todayList .entry .slpill')).map(e => t(e)),
    hsellers: Array.from(document.querySelectorAll('#hdrSellers .hseller')).map(e => t(e) + (e.classList.contains('on') ? '*' : '')),
    note: t(document.getElementById('hdrNote')),
    slLine: t(document.getElementById('slLine')),
    slGear: !!document.getElementById('btnSellerGear'), gearText: t(document.getElementById('btnSellerGear')),
    plusH: plus ? px(plus.getBoundingClientRect().height) : 0,
    plusRight: plus ? px(plus.getBoundingClientRect().right) : 0,
    hasOldBar: !!document.getElementById('sellerBar'), hasOldSel: !!document.getElementById('inpSeller'),
    oldRows: document.querySelectorAll('#todayList select, #todayList .slrow').length,
    popShown: pop ? !pop.hidden : false, sheetShown: sh ? !sh.hidden : false,
    title1: t(document.getElementById('kkcalTitle1')),
    today1: t(document.getElementById('kkcalToday1')),
    h2: t(document.getElementById('todaySecTitle')),
    todayCount: t(document.getElementById('todayCount')),
    sumRows: Array.from(document.querySelectorAll('#saleSellerSum .sls-row')).map(r => ({
      n: t(r.querySelector('.sls-n')), c: t(r.querySelector('.sls-c')), a: t(r.querySelector('.sls-a')), tag: r.tagName, key: r.getAttribute('data-slsum')
    })),
    hasSum: !!document.getElementById('saleSellerSum'),
    detRows: document.querySelectorAll('#detailCard .d-tbl tbody tr').length,
    detCap: (() => { const c = document.querySelectorAll('#detailCard .d-tcap')[0]; return t(c); })(),
    detDate: t(document.querySelector('#detailCard .d-date')),
    detAmt: t(document.querySelector('#detailCard .d-amt')),
    detSub: t(document.querySelector('#detailCard .d-sub')),
    lastKey: (() => { try { return localStorage.getItem('seori.seller.last.v1'); } catch (e) { return null; } })(),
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
    shown: w ? !w.hidden : false,
    ttl: t(document.getElementById('popTtl')), who: t(document.getElementById('popWho')),
    opts: Array.from(document.querySelectorAll('#popOpts .pop-opt')).map(e => t(e) + (e.classList.contains('on') ? '*' : '')),
    scopes: Array.from(document.querySelectorAll('#popScope .scope-opt')).map(e => t(e) + (e.classList.contains('on') ? '*' : '')),
    apply: t(ap), applyDisabled: ap ? !!ap.disabled : true,
    cardW: b ? Math.round(b.width) : 0, cardH: b ? Math.round(b.height) : 0, vh: innerHeight,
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
    shown: w ? !w.hidden : false,
    sum: t(document.getElementById('slSheetSum')),
    rows: Array.from(document.querySelectorAll('#slSheetList .v34-row')).map(r => ({
      pill: t(r.querySelector('.v34-spill')), amt: t(r.querySelector('.v34-amt')), sub: t(r.querySelector('.v34-sub')),
      delName: (r.querySelector('[data-v34del]') || {}).getAttribute ? r.querySelector('[data-v34del]').getAttribute('data-v34del') : '',
    })),
    targets: Array.from(document.querySelectorAll('#slSheetTargets .v34-tg')).map(e => t(e) + (e.classList.contains('on') ? '*' : '')),
    allN: t(document.getElementById('bulkAllN')), allT: t(document.getElementById('bulkAllT')),
    noneN: t(document.getElementById('bulkNoneN')), noneT: t(document.getElementById('bulkNoneT')),
    sheetW: b ? Math.round(b.width) : 0, sheetH: b ? Math.round(b.height) : 0, vh: innerHeight,
  };
}
"""

# ── 운영 스냅샷 (JS SDK 읽기 전용) ───────────────────────────────────────────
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
SDK_SNAPSHOT_JS = r"""async ([cols, cfgs]) => {
  const { fsMod, db } = window.__sdk;
  const out = {};
  for (const col of cols) {
    try {
      const snap = await fsMod.getDocs(fsMod.collection(db, 'shops', 'seori', col));
      snap.forEach(d => { out[col + '|' + d.id] = d.data(); });
    } catch (e) { out[col + '|__error'] = String(e); }
  }
  for (const c of cfgs) {
    try {
      const s = await fsMod.getDoc(fsMod.doc(db, 'shops', 'seori', 'config', c));
      out['config|' + c] = s.exists() ? s.data() : null;
    } catch (e) { out['config|' + c + '__error'] = String(e); }
  }
  return out;
}"""


def snapshot_prod(b, key):
    ctx = b.new_context(viewport={"width": 400, "height": 400})
    pg = ctx.new_page()
    try:
        pg.goto(URL + "manifest.webmanifest?livecheck=" + str(int(time.time())), wait_until="load", timeout=60000)
        pg.evaluate(SDK_INIT_JS, {"key": key, "project": "dream-karrot-shop"})
        return pg.evaluate(SDK_SNAPSHOT_JS, [COLS, CFGS])
    finally:
        ctx.close()


def snap_md5(snap):
    return hashlib.md5(json.dumps(snap, sort_keys=True, ensure_ascii=False, default=str).encode("utf-8")).hexdigest()


def pick_kcal_date(page, ds):
    """1번 탭 📅 미니 달력에서 날짜 선택 (로컬 전환만 · 서버 쓰기 없음)"""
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
    page.wait_for_timeout(700)
    return True


def pick_sales_date(page, ds):
    """📊 매출 탭 달력에서 날짜 선택 (로컬 전환만)"""
    for _ in range(6):
        if page.locator(f"#calGrid .cell[data-date='{ds}']").count() > 0:
            break
        page.click("#prevM")
        page.wait_for_timeout(350)
    cell = page.locator(f"#calGrid .cell[data-date='{ds}']")
    if cell.count() != 1:
        return False
    cell.click()
    page.wait_for_timeout(500)
    return True


def main():
    errs, blocked, requests_seen = [], [], []
    key = alternate_key(ROOT)
    md5_local_index = hashlib.md5(open(os.path.join(ROOT, "index.html"), "rb").read()).hexdigest()
    md5_local_sw = hashlib.md5(open(os.path.join(ROOT, "sw.js"), "rb").read()).hexdigest()
    st = {}

    def guard(route):
        req = route.request
        u, mth = req.url, req.method
        if "firestore.googleapis.com" in u or ("firebase" in u and "googleapis" in u):
            requests_seen.append(mth + " " + u.split("?")[0][-80:])
            is_write = (mth in ("PUT", "PATCH", "DELETE") or ":commit" in u or "/Write/" in u
                        or "/Write?" in u or ":batchWrite" in u)
            if is_write:
                blocked.append(mth + " " + u[:160])
                route.abort()
                return
        route.continue_()

    with sync_playwright() as p:
        b = p.chromium.launch(args=["--no-sandbox"])
        before = snapshot_prod(b, key) if key else {}
        ok("운영 shops/seori 스냅샷(읽기 전용) — 문서 수 · 오류 없음",
           isinstance(before, dict) and len(before) > 0 and not any(k.endswith("__error") for k in before),
           [k for k in before if k.endswith("__error")][:3])

        by_date = {}
        for k in before:
            if not k.startswith("entries|"):
                continue
            e = before[k] or {}
            d = e.get("date")
            if d:
                by_date.setdefault(d, []).append(e)
        dates_with = sorted(by_date.keys())
        target = TODAY if TODAY in by_date else (dates_with[-1] if dates_with else TODAY)
        t_entries = by_date.get(target, [])
        t_sum = sum(int(e.get("price") or 0) for e in t_entries)
        t_sellers = [str(e.get("seller") or "").strip() for e in t_entries]
        t_un_n = sum(1 for s in t_sellers if not s)
        t_un_sum = sum(int(e.get("price") or 0) for e, s in zip(t_entries, t_sellers) if not s)
        t_ass = len(t_entries) - t_un_n
        cfg_sellers = before.get("config|sellers")
        sel_list = [str(x) for x in ((cfg_sellers or {}).get("list") or [])]
        st.update({"prod_before_n": len(before), "target_date": target, "target_entries": len(t_entries),
                   "target_sum": t_sum, "unassigned_n": t_un_n, "assigned_n": t_ass, "cfg_sellers": cfg_sellers})
        print("검사 날짜:", target, "entries:", len(t_entries), "합계:", t_sum, "지정:", t_ass, "미지정:", t_un_n, "config/sellers:", cfg_sellers)
        ok("운영 entries 있는 날짜 확보 — %s (오늘 %s %d건) · 셀러 값: 지정 %d건 / 미지정 %d건 · config/sellers %s"
           % (target, TODAY, len(by_date.get(TODAY, [])), t_ass, t_un_n, sel_list),
           len(t_entries) > 0, len(t_entries))

        # ══════════ 1. 라이브 ?v=34 390×844 ══════════
        ctx = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                            locale="ko-KR", timezone_id="Asia/Seoul", service_workers="block")
        page = ctx.new_page()
        page.route("**/*", guard)
        page.on("console", lambda m: errs.append(m.text + " @ " + str((m.location or {}).get("url", ""))[:160]) if m.type == "error" else None)
        page.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
        page.goto(URL + "?v=34&livecheck=" + str(int(time.time())), wait_until="load", timeout=60000)
        page.wait_for_timeout(1500)

        src = page.evaluate("""async () => { const r = await fetch('./index.html?livecheck=' + Date.now(), {cache: 'no-store'}); return r.ok ? await r.text() : ('HTTP ' + r.status); }""") or ""
        sw_txt = page.evaluate("""async () => { const r = await fetch('./sw.js?livecheck=' + Date.now(), {cache: 'no-store'}); return r.ok ? await r.text() : ('HTTP ' + r.status); }""") or ""
        ok("★ GitHub Pages index.html md5 = 로컬 index.html md5 (v34 그대로 서빙)",
           hashlib.md5(src.encode("utf-8")).hexdigest() == md5_local_index,
           {"live": hashlib.md5(src.encode("utf-8")).hexdigest(), "local": md5_local_index})
        ok("★ GitHub Pages sw.js md5 = 로컬 sw.js md5", hashlib.md5(sw_txt.encode("utf-8")).hexdigest() == md5_local_sw,
           {"live": hashlib.md5(sw_txt.encode("utf-8")).hexdigest(), "local": md5_local_sw})
        ok("라이브 sw.js 캐시 = seori-sales-v34 · 옛 v33~v14 캐시 없음 · 아이콘 ?v=14 ASSETS 유지",
           "const CACHE = 'seori-sales-v34';" in sw_txt
           and all(f"seori-sales-v{n}" not in sw_txt for n in range(14, 34))
           and all((f"'./{f}?v=14'") in sw_txt for f in ["manifest.webmanifest", "icon-192.png", "icon-512.png", "icon-512-maskable.png", "icon-180.png"]),
           sw_txt[:300])
        ok("★ 라이브 index.html 이 v34 — data-ver · app-version · 주석 · v34 마커 · v33 셀러 바/행 select 없음 · v32/v29 마커 · 검사용 훅 없음",
           all(s in src for s in [
               'data-ver="v34"', '<meta name="app-version" content="v34">', "서리놀이터 정산서 v34",
               'id="hdrSellers"', 'id="btnSellerPlus"', 'id="slLine"', 'id="btnSellerGear"', 'id="slSheet"', 'id="slPop"',
               '<span class="tc tc-sl">셀러</span>', "function v34RowPill(e){", "function v34ActiveSeller(S){",
               "function v34OpenRowPop(id){", "function v34RowPopApply(){", "function v34PaintSellerSheet(){",
               "function v34SheetBulkApply(mode){", "function v34SellerAdd(){", "function v34SellerDelete(nm){",
               "#N번부터 끝까지", "이 1줄만", "이 날짜 전체", "미지정만", "seori.seller.last.v1",
               "function v32SellerSummary(items, total){", "function v32SaleSumHtml(", "function sellerWatch(){",
               "SHOP, ['config', 'sellers']", "seori.sellers.v1", ".slpill{", ".hseller.on{", ".pop-card{", ".v34-bk.all{",
               "function v29Commit(){", "function v29EnsureDateEntries(ds){", "function v29UndoNow(){", "aiCountsForDate",
           ]) and all(x not in src for x in ['id="sellerBar"', 'id="inpSeller"', 'id="sellerForm"', 'class="slrow', 'v32PaintSellerBar', 'v33BulkApply'])
           and "__v32" not in src and "window.__v29" not in src and "__setNet" not in src)

        opened = unlock(page)
        ok("운영 비밀번호 1515 로 열린다 (읽기만 — 데이터를 바꾸는 버튼은 누르지 않음)", opened,
           page.text_content("#pinMsg") if not opened else "")
        if opened:
            live = wait_until(lambda: page.evaluate(MEASURE_JS)["pill"] == "실시간", 30000, 300)
            m0 = page.evaluate(MEASURE_JS)
            ok("★ 390 라이브 ?v=34 — [🔄 ● 실시간] · 배너 숨김 · data-ver=v34 · 오늘 %d줄 · 넘침 0" % m0["rows"],
               live and m0["pill"] == "실시간" and m0["barHidden"] and m0["ver"] == "v34" and m0["scrollW"] <= 390
               and "net-" not in m0["bodyCls"], (m0["pill"], m0["ver"], m0["rows"], m0["scrollW"]))

            picked = (target == TODAY) or pick_kcal_date(page, target)
            rows_ok = wait_until(lambda: (lambda x: x if (x["rows"] == len(t_entries) and x["rowsSum"] == t_sum) else None)(page.evaluate(MEASURE_JS)), 25000, 300)
            m = page.evaluate(MEASURE_JS)
            ok("★ 390 라이브 1번 탭 (%s) — %d줄 (=운영 entries) · 합계 %s · 과거 날짜 배지 '%s'"
               % (target, m["rows"], fmt(m["rowsSum"]), m["title1"]),
               picked and bool(rows_ok) and m["rows"] == len(t_entries) and m["rowsSum"] == t_sum, (picked, m["rows"], m["rowsSum"], m["title1"]))

            # 헤더 셀러 알약 — config/sellers 그대로 + 첫 셀러 활성
            hs_wait = wait_until(lambda: (lambda x: x if len(x["hsellers"]) == len(sel_list) else None)(page.evaluate(MEASURE_JS)), 15000, 300)
            m = page.evaluate(MEASURE_JS)
            exp_hs = [s + ("*" if i == 0 else "") for i, s in enumerate(sel_list)]
            if sel_list:
                ok("★ 390 라이브 헤더 셀러 알약 — config/sellers %s 그대로(첫 셀러 활성) · (+) 원형 · 안내줄 '계속 ‘%s’ 로 등록돼요 · 새로고침에도 유지'"
                   % (exp_hs, sel_list[0]),
                   bool(hs_wait) and m["hsellers"] == exp_hs and m["plusH"] >= 28 and m["plusRight"] <= 390
                   and ("‘" + sel_list[0] + "’") in m["note"] and "등록돼요" in m["note"] and "새로고침에도 유지" in m["note"]
                   and m["note"].startswith("↻"),
                   (m["hsellers"], exp_hs, m["note"], m["plusH"], m["plusRight"]))
            else:
                # 운영 config/sellers 가 비어 있는 날 — 알약 없이 (+) 와 안내줄만 (추가하면 알약 등장)
                ok("★ 390 라이브 헤더 — config/sellers 가 비어 있어 알약 0개 · (+) 원형 · 안내줄 '＋ 로 셀러를 추가하면 … 계속 그 셀로 등록돼요' · 넘침 0",
                   bool(hs_wait) and m["hsellers"] == [] and m["plusH"] >= 28 and m["plusRight"] <= 390
                   and m["note"].startswith("↻") and "셀러를 추가하면" in m["note"] and "등록돼요" in m["note"],
                   (m["hsellers"], m["note"], m["plusH"], m["plusRight"]))
            ok("390 라이브 v33 좁은 셀러 바·폼/행 select 없음 — #sellerBar 0 · #inpSeller 0 · 표 안 select 0",
               (not m["hasOldBar"]) and (not m["hasOldSel"]) and m["oldRows"] == 0, m)

            ok("★ 390 라이브 슬림 표 — 머리 6열(번호|틱톡|카톡|셀러|가격|관리) · 줄높이 <=43px · 셀러 알약 높이 22~30 · 미지정 알약 %d개(=서버 미지정 %d)"
               % (m["rowPills"].count("미지정") if sel_list else -1, t_un_n),
               m["theadCols"] == ["번호", "틱톡", "카톡", "셀러", "가격", "관리"] and m["rows"] > 0 and m["rowH"] <= 43.5
               and 22 <= m["pillH"] <= 30 and len(m["rowPills"]) == m["rows"]
               and (m["rowPills"].count("미지정") == t_un_n if not sel_list else True),
               (m["theadCols"], m["rowH"], m["pillH"], m["pillFs"], m["rowPills"][:5]))
            # 요약 한 줄 — 셀러별 금액은 서버 entries 기준으로 계산
            exp_parts = []
            for sname in sel_list:
                s_sum = sum(int(e.get("price") or 0) for e, s in zip(t_entries, t_sellers) if s == sname)
                exp_parts.append(f"{sname} {short_amt(s_sum)}")
            if t_un_n > 0:
                exp_parts.append(f"미지정 {short_amt(t_un_sum)}")
            exp_line = " ".join(exp_parts) + (f" 전체 {short_amt(t_sum)}" if exp_parts else f"전체 {short_amt(t_sum)}")
            ok("★ 390 라이브 요약 한 줄 + ⚙ 셀러 — '%s' (서버 집계와 일치) · 버튼 '%s'" % (exp_line, m["gearText"]),
               all(p in m["slLine"] for p in exp_parts) and f"전체 {short_amt(t_sum)}" in m["slLine"] and m["slGear"]
               and "셀러" in m["gearText"],
               (m["slLine"], exp_line, m["gearText"]))
            ok("390 라이브 1번 탭 — 가로 넘침 0", m["overflowN"] == 0, m["overflow"])
            page.evaluate("() => window.scrollTo(0, document.getElementById('secInput').getBoundingClientRect().top + window.scrollY - 6)")
            page.wait_for_timeout(250)
            p1 = os.path.join(PREVIEW, "live_v34_390_tab1_header.png")
            page.screenshot(path=p1); print("SHOT", p1)
            page.evaluate("() => window.scrollTo(0, document.getElementById('secToday').getBoundingClientRect().top + window.scrollY - 6)")
            page.wait_for_timeout(250)
            p1b = os.path.join(PREVIEW, "live_v34_390_tab1_table.png")
            page.screenshot(path=p1b); print("SHOT", p1b)

            # ── 행 셀러 알약 톡 → #N번부터 끝까지 시트 (열기만 · 적용 안 누름) ──
            row_info = page.evaluate("""() => { const rows = Array.from(document.querySelectorAll('#todayList .entry'));
              const r = rows[Math.min(2, rows.length - 1)];
              const pill = r.querySelector('.slpill');
              return { id: r.getAttribute('data-id'), no: Number(((r.querySelector('.tc-no') || {}).textContent || '0').trim()),
                       pill: pill ? pill.textContent.trim() : '' }; }""")
            if row_info and row_info["no"]:
                page.click(f"#todayList .entry[data-id='{row_info['id']}'] .slpill")
                page.wait_for_timeout(400)
                pp = page.evaluate(POP_JS)
                exp_from = sum(1 for e in t_entries if int(e.get("no") or 0) >= row_info["no"])
                exp_title = f"{row_info['no']}번 셀러 바꾸기"
                ok("★ 390 라이브 행 %d번 알약 톡 → '%s' · 기본 '#%d번부터 끝까지 %d건*' + '이 1줄만' · 바꿀 셀러 [%s] · 적용 버튼 있음(누르지 않음)"
                   % (row_info["no"], exp_title, row_info["no"], exp_from, ", ".join(sel_list + ["미지정"])),
                   pp["shown"] and pp["ttl"] == exp_title and pp["who"] != ""
                   and pp["scopes"][0] == f"#{row_info['no']}번부터 끝까지 {exp_from}건*" and pp["scopes"][1] == "이 1줄만"
                   and pp["opts"] == [s if s not in (row_info["pill"] if row_info["pill"] != "미지정" else "") else s + "*" for s in sel_list] + ["미지정" + ("*" if row_info["pill"] == "미지정" else "")]
                   and pp["apply"] != "",
                   (pp, row_info, exp_from))
                p2 = os.path.join(PREVIEW, "live_v34_390_row_pop.png")
                page.screenshot(path=p2); print("SHOT", p2)
                page.click("#popX")
                page.wait_for_timeout(300)
                ok("390 라이브 줄 시트 닫기 — 시트 닫힘 · 쓰기 없음(적용 버튼 안 누름)", not page.evaluate(POP_JS)["shown"])

            # ── 헤더 알약 전환 (로컬 localStorage 만) ──
            if len(sel_list) >= 2:
                page.click(f"#hdrSellers .hseller[data-hs='{sel_list[1]}']")
                page.wait_for_timeout(350)
                mh = page.evaluate(MEASURE_JS)
                ok("★ 390 라이브 헤더 알약 '%s' 탭(로컬만) → 활성 '%s*' · 안내줄 ‘%s’ · seori.seller.last.v1='%s' · 서버 쓰기 없음"
                   % (sel_list[1], sel_list[1], sel_list[1], sel_list[1]),
                   mh["hsellers"] == [sel_list[0], sel_list[1] + "*"] + sel_list[2:] and ("‘" + sel_list[1] + "’") in mh["note"]
                   and mh["lastKey"] == sel_list[1] and len(blocked) == 0,
                   (mh["hsellers"], mh["note"], mh["lastKey"], blocked[:2]))
                page.click(f"#hdrSellers .hseller[data-hs='{sel_list[0]}']")
                page.wait_for_timeout(350)
                mh2 = page.evaluate(MEASURE_JS)
                ok("390 라이브 헤더 알약 '%s' 로 되돌림 — 활성 원래대로" % sel_list[0],
                   mh2["hsellers"] == exp_hs and mh2["lastKey"] == sel_list[0], (mh2["hsellers"], mh2["lastKey"]))

            # ── (+) → 셀러 관리 시트 (열기만 · 추가/삭제/일괄 버튼 안 누름) ──
            page.evaluate("() => window.scrollTo(0, document.getElementById('secToday').getBoundingClientRect().top + window.scrollY - 40)")
            page.click("#btnSellerPlus")
            page.wait_for_timeout(400)
            sh1 = page.evaluate(SHEET_JS)
            exp_pills = sel_list + ["미지정"]
            if sel_list:
                ok("★ 390 라이브 (+) 셀러 관리 시트 — 합계에 '%d건' · 목록 %s · 미지정 %s/%d건 · 대상 알약 [%s*] · 이 날짜 전체 %d건 → %s · 미지정만 %d건"
                   % (len(t_entries), exp_pills, fmt(t_un_sum), t_un_n, sel_list[0], len(t_entries), sel_list[0], t_un_n),
                   sh1["shown"] and f"{len(t_entries)}건" in sh1["sum"] and fmt(t_sum) in sh1["sum"]
                   and [r["pill"] for r in sh1["rows"]] == exp_pills
                   and sh1["rows"][-1]["amt"] == fmt(t_un_sum) and sh1["rows"][-1]["sub"] == f"{t_un_n}건"
                   and all(r["delName"] == p for r, p in zip(sh1["rows"][:-1], sel_list))
                   and sh1["targets"] == [sel_list[0] + "*"] + sel_list[1:]
                   and sh1["allN"] == f"{len(t_entries)}건" and sh1["allT"] == sel_list[0]
                   and sh1["noneN"] == f"{t_un_n}건" and sh1["noneT"] == sel_list[0],
                   sh1)
            else:
                # config/sellers 가 비어 있는 날 — '등록된 셀러가 없어요' 안내 + 미지정 줄 + 대상 알약 없이 안내 · 버튼 '—'/비활성
                sh1_dis = page.evaluate("() => ({a: !!document.getElementById('bulkAllBtn').disabled, n: !!document.getElementById('bulkNoneBtn').disabled})")
                tk = page.evaluate("() => (document.getElementById('slSheetTargets').textContent || '').trim()")
                ok("★ 390 라이브 (+) 셀러 관리 시트 (config/sellers 비어 있음) — '등록된 셀러가 없어요' 안내 · 미지정 %s %d건 · 대상 알약 없음(%s) · 버튼 비활성 · 합계 %d건"
                   % (fmt(t_un_sum), t_un_n, tk, len(t_entries)),
                   sh1["shown"] and f"{len(t_entries)}건" in sh1["sum"] and fmt(t_sum) in sh1["sum"]
                   and sh1["rows"] == [{"pill": "미지정", "amt": fmt(t_un_sum), "sub": f"{t_un_n}건", "delName": ""}]
                   and sh1["targets"] == [] and "셀러를 먼저 추가해 주세요" in tk
                   and sh1["allT"] == "—" and sh1["noneT"] == "—" and sh1_dis["a"] and sh1_dis["n"],
                   (sh1, tk, sh1_dis))
            ok("390 라이브 셀러 시트 입력칸 placeholder '셀러 이름 (예: 배우)' · ＋ 추가 버튼 · 삭제 안내 · 일괄 버튼 2개 (추가는 누르지 않음)",
               page.evaluate("() => (document.getElementById('slNewName').placeholder || '')") == "셀러 이름 (예: 배우)"
               and page.inner_text("#slAddBtn").strip() == "＋ 추가"
               and "미지정" in page.inner_text("#slSheet .v34-note")
               and page.locator("#bulkAllBtn").count() == 1 and page.locator("#bulkNoneBtn").count() == 1)
            p3 = os.path.join(PREVIEW, "live_v34_390_seller_sheet.png")
            page.screenshot(path=p3); print("SHOT", p3)
            page.click("#slSheetX")
            page.wait_for_timeout(300)
            # ⚙ 셀러 버튼으로도 열림 · ✕ 로 닫힘
            page.click("#btnSellerGear")
            page.wait_for_timeout(350)
            ok("390 라이브 ⚙ 셀러 버튼 → 같은 셀러 관리 시트 열림", page.evaluate(SHEET_JS)["shown"])
            page.click("#slSheetX")
            page.wait_for_timeout(250)
            ok("390 라이브 셀러 관리 시트 닫기 — 닫힘 · 열기/닫기만(추가·삭제·일괄 적용 안 누름)", not page.evaluate(SHEET_JS)["shown"])

            # ── 📊 매출 탭 — 검사 날짜 상세 ──
            tab(page, "sales", 900)
            sales_picked = (target == TODAY) or pick_sales_date(page, target)
            wait_until(lambda: (lambda x: x if x["detDate"].startswith("%d월 %d일" % (int(target[5:7]), int(target[8:10]))) else None)(page.evaluate(MEASURE_JS)), 8000, 250)
            ms = page.evaluate(MEASURE_JS)
            det_amt = num_of(ms["detAmt"])
            rows_sum_check = sum(num_of(r["a"]) for r in ms["sumRows"][1:])
            _mt = re.match(r"\s*(\d+)", ms["detSub"])
            det_cnt = int(_mt.group(1)) if _mt else -1
            ok("★ 390 라이브 📊 매출 탭 (%s) — 상세 금액 %s = 입력 합계 %s · 🏷️ 셀러별 매출 줄 %d개 합계 일치"
               % (target, ms["detAmt"], fmt(t_sum), len(ms["sumRows"])),
               sales_picked and ms["detDate"].startswith("%d월 %d일" % (int(target[5:7]), int(target[8:10])))
               and det_amt == t_sum and ms["hasSum"]
               and ms["sumRows"][0]["n"] == "전체" and num_of(ms["sumRows"][0]["a"]) == det_amt
               and rows_sum_check == det_amt and det_cnt == len(t_entries)
               and any(r["n"] == "미지정" and r["c"] == f"{t_un_n}건" and r["a"] == fmt(t_un_sum) for r in ms["sumRows"]) == (t_un_n > 0),
               (sales_picked, ms["detDate"], ms["detAmt"], ms["sumRows"], ms["detSub"], t_sum, t_un_n, t_un_sum))
            ok("390 라이브 매출 탭 — 셀러별 매출 줄은 버튼(누르면 그 셀러만) · 가로 넘침 0",
               all(r["tag"] == "BUTTON" for r in ms["sumRows"]) and ms["overflowN"] == 0, (ms["sumRows"], ms["overflow"]))
            page.evaluate("() => { const c = document.getElementById('detailCard'); if (c) window.scrollTo(0, c.getBoundingClientRect().top + window.scrollY - 100); }")
            page.wait_for_timeout(250)
            ps1 = os.path.join(PREVIEW, "live_v34_390_sales_seller_summary.png")
            page.screenshot(path=ps1); print("SHOT", ps1)
            if t_un_n > 0:
                page.click("#saleSellerSum button[data-slsum='__none']")
                page.wait_for_timeout(400)
                mf2 = page.evaluate(MEASURE_JS)
                ok("★ 390 라이브 매출 필터 — '미지정' 줄 클릭(로컬만) → 입력 내역 %d줄만('미지정 %d건 / 전체 %d건')" % (t_un_n, t_un_n, len(t_entries)),
                   mf2["detRows"] == t_un_n and ("미지정 %d건 / 전체 %d건" % (t_un_n, len(t_entries))) in mf2["detCap"],
                   (mf2["detRows"], t_un_n, mf2["detCap"]))
                page.click("#saleSellerSum button[data-slsum='']")
                page.wait_for_timeout(350)
                ok("390 라이브 매출 필터 해제 — '전체' 줄 → 입력 내역 %d줄 복귀" % len(t_entries),
                   page.evaluate(MEASURE_JS)["detRows"] == len(t_entries))
            tab(page, "input", 700)
            m2 = page.evaluate(MEASURE_JS)
            ok("390 라이브 복귀 후 1번 탭 — 넘침 0 · 헤더 알약 유지 · 알약 %d개" % len(m2["rowPills"]),
               m2["overflowN"] == 0 and m2["hsellers"] == exp_hs and len(m2["rowPills"]) == m2["rows"] and m2["rows"] == len(t_entries),
               (m2["overflow"], m2["hsellers"], len(m2["rowPills"])))
        ctx.close()

        # ══════════ 2. 라이브 1280×900 ══════════
        ctx2 = b.new_context(viewport={"width": 1280, "height": 900}, device_scale_factor=1,
                             locale="ko-KR", timezone_id="Asia/Seoul", service_workers="block")
        page2 = ctx2.new_page()
        page2.route("**/*", guard)
        page2.on("console", lambda m: errs.append("[1280] " + m.text) if m.type == "error" else None)
        page2.on("pageerror", lambda e: errs.append("[1280] pageerror: " + str(e)))
        page2.goto(URL + "?v=34&livecheck=" + str(int(time.time())) + "&pc=1", wait_until="load", timeout=60000)
        page2.wait_for_timeout(1500)
        if unlock(page2):
            wait_until(lambda: page2.evaluate(MEASURE_JS)["pill"] == "실시간", 30000, 300)
            if target != TODAY:
                pick_kcal_date(page2, target)
            wait_until(lambda: page2.evaluate(MEASURE_JS)["rows"] == len(t_entries), 25000, 300)
            wait_until(lambda: len(page2.evaluate(MEASURE_JS)["hsellers"]) == len(sel_list), 15000, 300)
            m3 = page2.evaluate(MEASURE_JS)
            ok("★ 1280 라이브 1번 탭 — 헤더 알약 + 표 6열 · %d줄 · 줄높이 <=43px · 넘침 0" % len(t_entries),
               m3["theadCols"] == ["번호", "틱톡", "카톡", "셀러", "가격", "관리"] and m3["hsellers"] == exp_hs
               and m3["rows"] == len(t_entries) and m3["rowsSum"] == t_sum and m3["rowH"] <= 43.5 and m3["overflowN"] == 0,
               (m3["theadCols"], m3["hsellers"], m3["rows"], m3["rowH"], m3["overflow"]))
            page2.evaluate("() => window.scrollTo(0, document.getElementById('secInput').getBoundingClientRect().top + window.scrollY - 6)")
            page2.wait_for_timeout(250)
            p4 = os.path.join(PREVIEW, "live_v34_1280_tab1.png")
            page2.screenshot(path=p4); print("SHOT", p4)
            # 줄 시트 · 셀러 관리 시트 (열기만)
            ri2 = page2.evaluate("""() => { const rows = Array.from(document.querySelectorAll('#todayList .entry'));
              const r = rows[Math.min(1, rows.length - 1)];
              return { id: r.getAttribute('data-id') }; }""")
            if ri2 and ri2.get("id"):
                page2.click(f"#todayList .entry[data-id='{ri2['id']}'] .slpill")
                page2.wait_for_timeout(400)
                pp2 = page2.evaluate(POP_JS)
                ok("★ 1280 라이브 줄 시트 — 카드 폭 560 · '#N번부터 끝까지' · '이 1줄만' · 넘침 0",
                   pp2["shown"] and pp2["cardW"] == 560 and "#" in pp2["scopes"][0] and pp2["scopes"][1] == "이 1줄만"
                   and page2.evaluate(MEASURE_JS)["overflowN"] == 0, pp2)
                p5 = os.path.join(PREVIEW, "live_v34_1280_row_pop.png")
                page2.screenshot(path=p5); print("SHOT", p5)
                page2.click("#popX")
                page2.wait_for_timeout(250)
            page2.click("#btnSellerPlus")
            page2.wait_for_timeout(400)
            sh2 = page2.evaluate(SHEET_JS)
            ok("★ 1280 라이브 셀러 관리 시트 — 폭 560 · 목록 %d줄 · 넘침 0" % len(sh2["rows"]),
               sh2["shown"] and sh2["sheetW"] == 560 and [r["pill"] for r in sh2["rows"]] == sel_list + ["미지정"]
               and page2.evaluate(MEASURE_JS)["overflowN"] == 0, sh2)
            if not sel_list:
                print("INFO: 운영 config/sellers 가 비어 있어 1280 시트는 목록 [미지정] 한 줄만")
            p6 = os.path.join(PREVIEW, "live_v34_1280_seller_sheet.png")
            page2.screenshot(path=p6); print("SHOT", p6)
            page2.click("#slSheetX")
            page2.wait_for_timeout(250)
            tab(page2, "sales", 900)
            if target != TODAY:
                pick_sales_date(page2, target)
            wait_until(lambda: (lambda x: x if num_of(x["detAmt"]) == t_sum else None)(page2.evaluate(MEASURE_JS)), 8000, 250)
            m4 = page2.evaluate(MEASURE_JS)
            ok("★ 1280 라이브 매출 탭 — 셀러별 매출 줄 · 합계 일치 · 넘침 0",
               len(m4["sumRows"]) >= 2 and m4["sumRows"][0]["n"] == "전체" and num_of(m4["sumRows"][0]["a"]) == t_sum
               and num_of(m4["detAmt"]) == t_sum and m4["overflowN"] == 0, (m4["sumRows"], m4["detAmt"], m4["overflow"]))
        ctx2.close()

        # ══════════ 3. 라이브 320×568 ══════════
        ctx3 = b.new_context(viewport={"width": 320, "height": 568}, device_scale_factor=2,
                             locale="ko-KR", timezone_id="Asia/Seoul", service_workers="block")
        page3 = ctx3.new_page()
        page3.route("**/*", guard)
        page3.on("console", lambda m: errs.append("[320] " + m.text) if m.type == "error" else None)
        page3.on("pageerror", lambda e: errs.append("[320] pageerror: " + str(e)))
        page3.goto(URL + "?v=34&livecheck=" + str(int(time.time())) + "&sm=1", wait_until="load", timeout=60000)
        page3.wait_for_timeout(1500)
        if unlock(page3):
            wait_until(lambda: page3.evaluate(MEASURE_JS)["pill"] == "실시간", 30000, 300)
            if target != TODAY:
                pick_kcal_date(page3, target)
            wait_until(lambda: page3.evaluate(MEASURE_JS)["rows"] == len(t_entries), 25000, 300)
            wait_until(lambda: len(page3.evaluate(MEASURE_JS)["hsellers"]) == len(sel_list), 15000, 300)
            m5 = page3.evaluate(MEASURE_JS)
            ok("★ 320 라이브 1번 탭 — 넘침 0 · 헤더 알약 [%s] + (+) 화면 안 · 표 6열 · 줄높이 <=43px"
               % ", ".join(exp_hs),
               m5["overflowN"] == 0 and m5["hsellers"] == exp_hs and m5["plusRight"] <= 320
               and m5["theadCols"] == ["번호", "틱톡", "카톡", "셀러", "가격", "관리"] and m5["rowH"] <= 43.5
               and m5["rows"] == len(t_entries), (m5["overflow"], m5["hsellers"], m5["plusRight"], m5["rowH"]))
            page3.evaluate("() => window.scrollTo(0, document.getElementById('secInput').getBoundingClientRect().top + window.scrollY - 6)")
            page3.wait_for_timeout(250)
            p7 = os.path.join(PREVIEW, "live_v34_320_tab1.png")
            page3.screenshot(path=p7); print("SHOT", p7)
            page3.evaluate("() => window.scrollTo(0, document.getElementById('secToday').getBoundingClientRect().top + window.scrollY - 40)")
            page3.click("#btnSellerPlus")
            page3.wait_for_timeout(400)
            sh3 = page3.evaluate(SHEET_JS)
            ok("★ 320 라이브 셀러 관리 시트 — 폭 320 · 목록 있음 · 넘침 0",
               sh3["shown"] and sh3["sheetW"] == 320 and len(sh3["rows"]) == len(sel_list) + 1
               and page3.evaluate(MEASURE_JS)["overflowN"] == 0, (sh3, page3.evaluate(MEASURE_JS)["overflow"]))
            p8 = os.path.join(PREVIEW, "live_v34_320_seller_sheet.png")
            page3.screenshot(path=p8); print("SHOT", p8)
            page3.click("#slSheetX")
            page3.wait_for_timeout(250)
            ri3 = page3.evaluate("""() => { const rows = Array.from(document.querySelectorAll('#todayList .entry'));
              const r = rows[Math.min(2, rows.length - 1)]; return r ? { id: r.getAttribute('data-id') } : null; }""")
            if ri3 and ri3.get("id"):
                page3.click(f"#todayList .entry[data-id='{ri3['id']}'] .slpill")
                page3.wait_for_timeout(400)
                pp3 = page3.evaluate(POP_JS)
                ok("★ 320 라이브 줄 시트 — 폭 320 · 카드 높이 화면 안(<=568) · 넘침 0",
                   pp3["shown"] and pp3["cardW"] == 320 and pp3["cardH"] <= 568
                   and page3.evaluate(MEASURE_JS)["overflowN"] == 0, pp3)
                p9 = os.path.join(PREVIEW, "live_v34_320_row_pop.png")
                page3.screenshot(path=p9); print("SHOT", p9)
                page3.click("#popX")
                page3.wait_for_timeout(200)
        ctx3.close()

        # ══════════ 4. 운영 스냅샷 비교 · 쓰기 0건 ══════════
        after = snapshot_prod(b, key) if key else {}
        ok("★ 운영 Firestore 앞뒤 스냅샷 동일 (문서 %d개 · md5 %s)" % (len(before), snap_md5(before)[:10]),
           snap_md5(before) == snap_md5(after),
           {"before": len(before), "after": len(after),
            "changed": [k for k in set(before) | set(after) if before.get(k) != after.get(k)][:6]})
        ok("★ 운영 Firestore 쓰기 요청 0건 (PATCH/PUT/DELETE/Write/:commit 차단 0)", len(blocked) == 0, blocked[:5])
        ea = [e for e in errs if clean_err(e)]
        ok("콘솔/페이지 오류 0", len(ea) == 0, ea[:5])
        b.close()
    json.dump({"results": results, "state": st}, open(os.path.join(LOGS, "test_v34_live_readonly_result.json"), "w", encoding="utf-8"),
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
