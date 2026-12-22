#!/usr/bin/env python3
"""서리놀이터 v33 — 배포 주소 읽기 전용 검사 (🏷️ 시트 전체·미지정만 셀러 일괄 지정 버튼 · 셀러 쭉 유지)

· 라이브 index.html · sw.js md5 = 로컬 파일 md5 (v33 그대로 서빙되는지)
· 라이브 sw.js 캐시 seori-sales-v33 · v32 마커 · v31/v29 마커 보존 · 검사용 훅 없음
· 운영 Firestore(dream-karrot-shop shops/seori) 쓰기 차단(Write/:commit/PATCH/DELETE 요청 abort)
  + 앞뒤 운영 전체 스냅샷(entries·config … ) 그대로인지 JS SDK 읽기 전용으로 확인 (쓰기 0)
· 390×844 라이브 ?v=33 — 비밀번호 1515 로 열어 읽기만:
    · [🔄 ● 실시간] · 배너 숨김 · data-ver=v33
    · 1번 탭에서 entries 가 있는 날(오늘 또는 가장 최근 지난 날)을 달력으로 골라 내역 표시
    · 정산표 바로 위 셀러 바 — 입력칸 · ＋ · '전체 금액 (N)' · '미지정 금액 (N)' (읽기만 · 서버 집계와 일치)
    · 줄마다 작은 셀러 선택칸 N개 · 줄높이 43px 그대로 · 바 얇음 · 글자 11px · 가로 넘침 0
    · 미지정 칩 클릭(로컬 필터만) → 그 줄만 + 일괄 버튼 '▸ 미지정 전체'(11px · 24px · 미지정만 숨김) → 스크린샷 · '전체' → 복귀 (쓰기 버튼은 누르지 않음)
    · 📊 매출 탭의 그 날짜 상세 — 셀러별 매출 줄(전체 · 미지정) 합계 일치 · 줄 클릭 → 입력 내역 필터 → 스크린샷
· 1280×900 라이브 ?v=33 — 1번 탭 셀러 바 · 매출 탭 셀러별 매출 → 스크린샷
· 320×568 라이브 ?v=33 — 넘침 0 · 바/선택칸/일괄 버튼 있음 → 스크린샷
· 콘솔 오류 0

실행:
  LD_LIBRARY_PATH=/workspace/.pwlibs/root/usr/lib/x86_64-linux-gnu:/workspace/.pwlibs/root/usr/lib \
    python3 tests/test_v33_live_readonly.py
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
PREVIEW = os.path.join(ROOT, "_test", "v33_live")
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
  const bar = document.getElementById('sellerBar'), inp = document.getElementById('sellerInp');
  const chip = document.querySelector('#sellerChips .slchip');
  const sel = document.querySelector('#todayList .slrow');
  const row = document.querySelector('#todayList .entry');
  const fm = document.getElementById('inpSeller');
  const grp = document.getElementById('sellerBulk');
  const bAll = document.getElementById('slBulkAll');
  const bNone = document.getElementById('slBulkNone');
  return {
    fmVal: fm ? String(fm.value || '') : '',
    lastKey: (() => { try { return localStorage.getItem('seori.seller.last.v1'); } catch (e) { return null; } })(),
    bulkShown: !!grp && getComputedStyle(grp).display !== 'none',
    allText: t(bAll), allH: bAll ? px(bAll.getBoundingClientRect().height) : 0,
    allFs: bAll ? getComputedStyle(bAll).fontSize : '', noneDisp: bNone ? getComputedStyle(bNone).display : '',
    noneH: bNone ? px(bNone.getBoundingClientRect().height) : 0, noneFs: bNone ? getComputedStyle(bNone).fontSize : '',
    vw, ver: de.getAttribute('data-ver'), scrollW: de.scrollWidth, overflowN: overflow.length, overflow: overflow.slice(0, 8),
    pill: t(document.getElementById('netPillTx')), barHidden: document.getElementById('netBar').hidden,
    bodyCls: document.body.className,
    curTab: (document.querySelector('.tabbar .tb.on') || {}).getAttribute ? document.querySelector('.tabbar .tb.on').getAttribute('data-tab') : '',
    rows: document.querySelectorAll('#todayList .trow.entry').length,
    rowsSum: [...document.querySelectorAll('#todayList .trow.entry .tc-pr')].reduce((a, e) => a + (Number((e.textContent || '').replace(/[^0-9]/g, '')) || 0), 0),
    selN: document.querySelectorAll('#todayList .slrow').length,
    barH: bar ? px(bar.getBoundingClientRect().height) : 0,
    inpH: inp ? px(inp.getBoundingClientRect().height) : 0,
    inpFs: inp ? getComputedStyle(inp).fontSize : '',
    chipH: chip ? px(chip.getBoundingClientRect().height) : 0,
    chipFs: chip ? getComputedStyle(chip).fontSize : '',
    selH: sel ? px(sel.getBoundingClientRect().height) : 0,
    selFs: sel ? getComputedStyle(sel).fontSize : '',
    rowH: row ? px(row.getBoundingClientRect().height) : 0,
    fmH: fm ? px(fm.getBoundingClientRect().height) : 0,
    chips: Array.from(document.querySelectorAll('#sellerChips .slchip')).map(e => t(e)),
    chipKeys: Array.from(document.querySelectorAll('#sellerChips .slchip')).map(e => e.getAttribute('data-slf')),
    formOpts: Array.from(document.querySelectorAll('#inpSeller option')).map(o => o.value),
    hasBar: !!bar, hasInp: !!inp, hasAdd: !!document.getElementById('sellerAdd'),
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
    todayAmt: t(document.getElementById('todayAmt')),
    detAmt: t(document.querySelector('#detailCard .d-amt')),
    detSub: t(document.querySelector('#detailCard .d-sub')),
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

        # 날짜별 운영 entries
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
        st.update({"prod_before_n": len(before), "target_date": target, "target_entries": len(t_entries),
                   "target_sum": t_sum, "unassigned_n": t_un_n, "assigned_n": t_ass, "cfg_sellers": cfg_sellers})
        print("검사 날짜:", target, "entries:", len(t_entries), "합계:", t_sum, "지정:", t_ass, "미지정:", t_un_n, "config/sellers:", cfg_sellers)
        ok("운영 entries 있는 날짜 확보 — %s (오늘 %s %d건) · 셀러 값: 지정 %d건 / 미지정 %d건 · config/sellers %s"
           % (target, TODAY, len(by_date.get(TODAY, [])), t_ass, t_un_n, "없음" if cfg_sellers is None else cfg_sellers),
           len(t_entries) > 0, len(t_entries))

        # ══════════ 1. 라이브 ?v=32 390×844 ══════════
        ctx = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                            locale="ko-KR", timezone_id="Asia/Seoul", service_workers="block")
        page = ctx.new_page()
        page.route("**/*", guard)
        page.on("console", lambda m: errs.append(m.text + " @ " + str((m.location or {}).get("url", ""))[:160]) if m.type == "error" else None)
        page.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
        page.goto(URL + "?v=33&livecheck=" + str(int(time.time())), wait_until="load", timeout=60000)
        page.wait_for_timeout(1500)

        src = page.evaluate("""async () => { const r = await fetch('./index.html?livecheck=' + Date.now(), {cache: 'no-store'}); return r.ok ? await r.text() : ('HTTP ' + r.status); }""") or ""
        sw_txt = page.evaluate("""async () => { const r = await fetch('./sw.js?livecheck=' + Date.now(), {cache: 'no-store'}); return r.ok ? await r.text() : ('HTTP ' + r.status); }""") or ""
        ok("★ GitHub Pages index.html md5 = 로컬 index.html md5 (v33 그대로 서빙)",
           hashlib.md5(src.encode("utf-8")).hexdigest() == md5_local_index,
           {"live": hashlib.md5(src.encode("utf-8")).hexdigest(), "local": md5_local_index})
        ok("★ GitHub Pages sw.js md5 = 로컬 sw.js md5", hashlib.md5(sw_txt.encode("utf-8")).hexdigest() == md5_local_sw,
           {"live": hashlib.md5(sw_txt.encode("utf-8")).hexdigest(), "local": md5_local_sw})
        ok("라이브 sw.js 캐시 = seori-sales-v33 · 옛 v32~v14 캐시 없음 · 아이콘 ?v=14 ASSETS 유지",
           "const CACHE = 'seori-sales-v33';" in sw_txt
           and all(f"seori-sales-v{n}" not in sw_txt for n in range(14, 33))
           and all((f"'./{f}?v=14'") in sw_txt for f in ["manifest.webmanifest", "icon-192.png", "icon-512.png", "icon-512-maskable.png", "icon-180.png"]),
           sw_txt[:300])
        ok("★ 라이브 index.html 이 v33 — data-ver · app-version · 주석 · v33 JS·CSS 마커 · v32 마커 · 검사용 훅 없음",
           all(s in src for s in [
               'data-ver="v33"', '<meta name="app-version" content="v33">', "서리놀이터 정산서 v33",
               "function v33BulkTarget(){", "function v33PaintBulk(){", "function v33BulkApply(mode){",
               'id="sellerBulk"', 'id="slBulkAll"', 'id="slBulkNone"', "미지정만", ".slbulk{", ".slbk{",
               "function v32PaintSellerBar(){", "function v32SellerAdd(){", "function v32SellerDelete(nm){",
               "function v32SellerRename(oldName, raw){", "function v32SellerSummary(items, total){",
               "function v32SaleSumHtml(", "function sellerWatch(){", "SHOP, ['config', 'sellers']", "seori.sellers.v1",
               'id="sellerBar"', 'id="sellerInp"', 'id="sellerChips"', 'id="inpSeller"', "v32RowSellerOpts(e.seller)",
               ".slbar{", ".slchip{", ".sls-row{", "v32PaintSellerBar();",
           ]) and "__v32" not in src and "window.__v29" not in src and "__setNet" not in src)
        ok("★ 라이브 v33 — v31 AI대행발송 배너·가격 천원 · v29 인라인 편집/과거 날짜 마커 유지",
           all(s in src for s in ["function v29Commit(){", "function v29EnsureDateEntries(ds){", "function v29SetSalesDate(ds){",
                                  "function v29UndoNow(){", "function paintPriceUnit(){", "aiCountsForDate", "salesDate: v29SalesDate(),"]))

        opened = unlock(page)
        ok("운영 비밀번호 1515 로 열린다 (읽기만 — 데이터를 바꾸는 버튼은 누르지 않음)", opened,
           page.text_content("#pinMsg") if not opened else "")
        if opened:
            live = wait_until(lambda: page.evaluate(MEASURE_JS)["pill"] == "실시간", 30000, 300)
            m0 = page.evaluate(MEASURE_JS)
            ok("★ 390 라이브 ?v=33 — [🔄 ● 실시간] · 배너 숨김 · data-ver=v33 · 오늘 %d줄 · 넘침 0"
               % m0["rows"],
               live and m0["pill"] == "실시간" and m0["barHidden"] and m0["ver"] == "v33" and m0["scrollW"] <= 390
               and "net-" not in m0["bodyCls"], (m0["pill"], m0["ver"], m0["rows"], m0["scrollW"]))

            picked = (target == TODAY) or pick_kcal_date(page, target)
            rows_ok = wait_until(lambda: (lambda x: x if (x["rows"] == len(t_entries) and x["rowsSum"] == t_sum) else None)(page.evaluate(MEASURE_JS)), 25000, 300)
            m = page.evaluate(MEASURE_JS)
            ok("★ 390 라이브 1번 탭 (%s) — %d줄 (=운영 entries) · 합계 %s · 과거 날짜 배지 '%s'"
               % (target, m["rows"], fmt(m["rowsSum"]), m["title1"]),
               picked and bool(rows_ok) and m["rows"] == len(t_entries) and m["rowsSum"] == t_sum, (picked, m["rows"], m["rowsSum"], m["title1"]))
            ok("★ 390 라이브 1번 탭 — 정산표 바로 위 셀러 바(입력칸 · ＋) · 글자 11~12px · 입력칸 26px · 칩 24px · 바 얇음(<=60px)",
               m["hasBar"] and m["hasInp"] and m["hasAdd"] and 25 <= m["inpH"] <= 28 and m["inpFs"] in ("11px", "11.5px", "12px")
               and m["chipH"] == 24 and m["chipFs"] == "11px" and 24 <= m["barH"] <= 60, m)
            ok("★ 390 라이브 1번 탭 — 줄마다 작은 셀러 선택칸 %d개(=줄 수 %d) · 줄높이 43px 그대로 · 선택칸 17px/10.5px · 폼 select 27px"
               % (m["selN"], m["rows"]),
               m["selN"] == m["rows"] and m["rows"] > 0 and m["rowH"] <= 43.5 and m["selH"] <= 18 and m["selFs"] == "10.5px"
               and m["fmH"] in (26, 27, 28), m)
            chips_ok = ("전체 %s (%d)" % (short_amt(t_sum), len(t_entries))) in m["chips"]
            if t_un_n > 0:
                chips_ok = chips_ok and (("미지정 %s (%d)" % (short_amt(t_un_sum), t_un_n)) in m["chips"])
            ok("★ 390 라이브 셀러 칩 — '전체 %s (%d)'%s (서버 entries 집계와 일치)"
               % (short_amt(t_sum), len(t_entries), (" + '미지정 %s (%d)'" % (short_amt(t_un_sum), t_un_n)) if t_un_n > 0 else ""),
               chips_ok, (m["chips"], t_sum, len(t_entries), t_un_sum, t_un_n))
            ok("390 라이브 1번 탭 — 가로 넘침 0", m["overflowN"] == 0, m["overflow"])
            # 🏷️ v33 일괄 버튼 — 대상 셀러 없음(새 기기 last 없음) → 셀러 붙은 줄이 있을 때만 보임 (v32 바 높이 그대로)
            ok("★ 390 라이브 v33 일괄 버튼 — 대상 없음·미지정 줄만이면 숨김(v32 높이 그대로) · 셀러 붙은 줄 있으면 `▸ 미지정 전체`(24px/11px) · 넘침 0",
               m["fmVal"] == "" and m["bulkShown"] == (t_ass > 0)
               and ((not m["bulkShown"]) or (m["allText"] == "▸ 미지정 전체" and m["allH"] == 24 and m["allFs"] == "11px" and m["noneDisp"] == "none"))
               and m["overflowN"] == 0,
               (m["fmVal"], m["bulkShown"], t_ass, m["allText"], m["allH"], m["allFs"], m["noneDisp"], m["overflow"]))
            page.evaluate("() => window.scrollTo(0, document.getElementById('todaySbar').getBoundingClientRect().top + window.scrollY - 40)")
            page.wait_for_timeout(250)
            p1 = os.path.join(PREVIEW, "live_v33_390_tab1_seller_bar.png")
            page.screenshot(path=p1); print("SHOT", p1)

            if t_un_n > 0 and "__none" in m["chipKeys"]:
                page.click("#sellerChips [data-slf='__none']")
                page.wait_for_timeout(350)
                mf = page.evaluate(MEASURE_JS)
                ok("★ 390 라이브 필터 — '미지정' 칩 클릭 → 미지정 %d줄만 (총 %d줄) · todayCount '%s' · 넘침 0"
                   % (t_un_n, len(t_entries), mf["todayCount"]),
                   mf["rows"] == t_un_n and mf["todayCount"] == ("%d건" % t_un_n) and mf["overflowN"] == 0, (mf["rows"], t_un_n, mf["todayCount"]))
                ok("★ 390 라이브 v33 일괄 버튼 — 미지정 칩 클릭(로컬 필터만) → `▸ 미지정 전체` 보임 · `미지정만` 숨김 · 24px/11px · 넘침 0 (쓰기 버튼은 누르지 않음)",
                   mf["bulkShown"] and mf["allText"] == "▸ 미지정 전체" and mf["noneDisp"] == "none"
                   and mf["allH"] == 24 and mf["allFs"] == "11px" and mf["overflowN"] == 0,
                   (mf["bulkShown"], mf["allText"], mf["noneDisp"], mf["allH"], mf["allFs"], mf["overflow"]))
                p1b = os.path.join(PREVIEW, "live_v33_390_tab1_filter_unassigned.png")
                page.screenshot(path=p1b); print("SHOT", p1b)
                page.click("#sellerChips [data-slf='']")
                page.wait_for_timeout(350)
                mfu = page.evaluate(MEASURE_JS)
                ok("390 라이브 필터 해제 — '전체' 칩 → %d줄 복귀 · 일괄 버튼 숨김 상태 원래로(셀러 붙은 줄 없으면 숨김)" % len(t_entries),
                   mfu["rows"] == len(t_entries) and mfu["bulkShown"] == (t_ass > 0),
                   (mfu["rows"], mfu["bulkShown"], t_ass))
            page.evaluate("() => window.scrollTo(0, 0)")
            page.wait_for_timeout(200)

            # 📊 매출 탭 — 검사 날짜 상세
            tab(page, "sales", 900)
            sales_picked = (target == TODAY) or pick_sales_date(page, target)
            wait_until(lambda: (lambda x: x if x["detDate"].startswith("%d월 %d일" % (int(target[5:7]), int(target[8:10]))) else None)(page.evaluate(MEASURE_JS)), 8000, 250)
            ms = page.evaluate(MEASURE_JS)
            det_amt = num_of(ms["detAmt"])
            rows_sum_check = sum(num_of(r["a"]) for r in ms["sumRows"][1:])
            exact = (det_amt == t_sum)
            _mt = re.match(r"\s*(\d+)", ms["detSub"])
            det_cnt = int(_mt.group(1)) if _mt else -1
            ok("★ 390 라이브 📊 매출 탭 (%s) — 상세 금액 %s = 입력 합계 %s · 셀러별 매출 줄 %d개(전체 · 미지정) 합계 일치"
               % (target, ms["detAmt"], fmt(t_sum), len(ms["sumRows"])),
               sales_picked and ms["detDate"].startswith("%d월 %d일" % (int(target[5:7]), int(target[8:10])))
               and det_amt == t_sum and len(ms["sumRows"]) >= (2 if t_un_n > 0 else 1)
               and ms["sumRows"][0]["n"] == "전체" and num_of(ms["sumRows"][0]["a"]) == det_amt
               and rows_sum_check == det_amt and det_cnt == num_of(ms["sumRows"][0]["c"]) and det_cnt == len(t_entries)
               and any(r["n"] == "미지정" and r["c"] == f"{t_un_n}건" and r["a"] == fmt(t_un_sum) for r in ms["sumRows"]) == (t_un_n > 0),
               (sales_picked, ms["detDate"], ms["detAmt"], ms["sumRows"], ms["detSub"], t_sum, t_un_n, t_un_sum))
            ok("390 라이브 매출 탭 — 셀러별 매출 줄은 버튼(누르면 그 셀러만) · 가로 넘침 0",
               all(r["tag"] == "BUTTON" for r in ms["sumRows"]) and ms["overflowN"] == 0,
               (ms["sumRows"], ms["overflow"]))
            page.evaluate("() => { const c = document.getElementById('detailCard'); if (c) window.scrollTo(0, c.getBoundingClientRect().top + window.scrollY - 100); }")
            page.wait_for_timeout(250)
            ps1 = os.path.join(PREVIEW, "live_v33_390_sales_seller_summary.png")
            page.screenshot(path=ps1); print("SHOT", ps1)
            if t_un_n > 0:
                page.click("#saleSellerSum button[data-slsum='__none']")
                page.wait_for_timeout(400)
                mf2 = page.evaluate(MEASURE_JS)
                ok("★ 390 라이브 매출 필터 — '미지정' 줄 클릭 → 입력 내역 %d줄만('미지정 %d건 / 전체 %d건')" % (t_un_n, t_un_n, len(t_entries)),
                   mf2["detRows"] == t_un_n and ("미지정 %d건 / 전체 %d건" % (t_un_n, len(t_entries))) in mf2["detCap"],
                   (mf2["detRows"], t_un_n, mf2["detCap"]))
                ps2 = os.path.join(PREVIEW, "live_v33_390_sales_filter.png")
                page.screenshot(path=ps2); print("SHOT", ps2)
                page.click("#saleSellerSum button[data-slsum='']")
                page.wait_for_timeout(350)
                ok("390 라이브 매출 필터 해제 — '전체' 줄 → 입력 내역 %d줄 복귀" % len(t_entries),
                   page.evaluate(MEASURE_JS)["detRows"] == len(t_entries))
            tab(page, "input", 700)
            m2 = page.evaluate(MEASURE_JS)
            ok("390 라이브 복귀 후 1번 탭 — 넘침 0 · 셀러 바 유지 · 선택칸 %d개" % m2["selN"],
               m2["overflowN"] == 0 and m2["hasBar"] and m2["selN"] == len(t_entries), (m2["overflow"], m2["selN"]))
        ctx.close()

        # ══════════ 2. 라이브 1280×900 ══════════
        ctx2 = b.new_context(viewport={"width": 1280, "height": 900}, device_scale_factor=1,
                             locale="ko-KR", timezone_id="Asia/Seoul", service_workers="block")
        page2 = ctx2.new_page()
        page2.route("**/*", guard)
        page2.on("console", lambda m: errs.append("[1280] " + m.text) if m.type == "error" else None)
        page2.on("pageerror", lambda e: errs.append("[1280] pageerror: " + str(e)))
        page2.goto(URL + "?v=33&livecheck=" + str(int(time.time())) + "&pc=1", wait_until="load", timeout=60000)
        page2.wait_for_timeout(1500)
        if unlock(page2):
            wait_until(lambda: page2.evaluate(MEASURE_JS)["pill"] == "실시간", 30000, 300)
            if target != TODAY:
                pick_kcal_date(page2, target)
            wait_until(lambda: page2.evaluate(MEASURE_JS)["rows"] == len(t_entries), 25000, 300)
            m3 = page2.evaluate(MEASURE_JS)
            ok("★ 1280 라이브 1번 탭 — 셀러 바 한 줄(<=34px) · 줄마다 셀러 선택칸 %d개 · 줄높이 43px · 넘침 0" % m3["selN"],
               m3["barH"] <= 34 and m3["selN"] == m3["rows"] and m3["rows"] == len(t_entries) and m3["rowH"] <= 43.5 and m3["overflowN"] == 0,
               (m3["barH"], m3["selN"], m3["rows"], m3["rowH"], m3["overflow"]))
            page2.evaluate("() => window.scrollTo(0, document.getElementById('todaySbar').getBoundingClientRect().top + window.scrollY - 30)")
            page2.wait_for_timeout(250)
            p4 = os.path.join(PREVIEW, "live_v33_1280_tab1_seller_bar.png")
            page2.screenshot(path=p4); print("SHOT", p4)
            if t_un_n > 0 and page2.locator("#sellerChips [data-slf='__none']").count() > 0:
                page2.click("#sellerChips [data-slf='__none']")
                page2.wait_for_timeout(350)
                m3b = page2.evaluate(MEASURE_JS)
                ok("★ 1280 라이브 v33 일괄 버튼 — 미지정 칩 클릭 → `▸ 미지정 전체` 24px/11px · 넘침 0 · 바 <=60px",
                   m3b["bulkShown"] and m3b["allText"] == "▸ 미지정 전체" and m3b["allH"] == 24 and m3b["allFs"] == "11px"
                   and m3b["noneDisp"] == "none" and m3b["overflowN"] == 0 and m3b["barH"] <= 60,
                   (m3b["bulkShown"], m3b["allText"], m3b["allH"], m3b["barH"], m3b["overflow"]))
                p4b = os.path.join(PREVIEW, "live_v33_1280_tab1_bulkbar.png")
                page2.screenshot(path=p4b); print("SHOT", p4b)
                page2.click("#sellerChips [data-slf='']")
                page2.wait_for_timeout(300)
            tab(page2, "sales", 900)
            if target != TODAY:
                pick_sales_date(page2, target)
            wait_until(lambda: (lambda x: x if num_of(x["detAmt"]) == t_sum else None)(page2.evaluate(MEASURE_JS)), 8000, 250)
            m4 = page2.evaluate(MEASURE_JS)
            ok("★ 1280 라이브 매출 탭 — 셀러별 매출 줄 · 합계 일치 · 넘침 0",
               len(m4["sumRows"]) >= 2 and m4["sumRows"][0]["n"] == "전체" and num_of(m4["sumRows"][0]["a"]) == t_sum
               and num_of(m4["detAmt"]) == t_sum and m4["overflowN"] == 0, (m4["sumRows"], m4["detAmt"], m4["overflow"]))
            page2.evaluate("() => { const c = document.getElementById('detailCard'); if (c) window.scrollTo(0, c.getBoundingClientRect().top + window.scrollY - 120); }")
            page2.wait_for_timeout(250)
            p5 = os.path.join(PREVIEW, "live_v33_1280_sales_seller_summary.png")
            page2.screenshot(path=p5); print("SHOT", p5)
        ctx2.close()

        # ══════════ 3. 라이브 320×568 ══════════
        ctx3 = b.new_context(viewport={"width": 320, "height": 568}, device_scale_factor=2,
                             locale="ko-KR", timezone_id="Asia/Seoul", service_workers="block")
        page3 = ctx3.new_page()
        page3.route("**/*", guard)
        page3.on("console", lambda m: errs.append("[320] " + m.text) if m.type == "error" else None)
        page3.on("pageerror", lambda e: errs.append("[320] pageerror: " + str(e)))
        page3.goto(URL + "?v=33&livecheck=" + str(int(time.time())) + "&sm=1", wait_until="load", timeout=60000)
        page3.wait_for_timeout(1500)
        if unlock(page3):
            wait_until(lambda: page3.evaluate(MEASURE_JS)["pill"] == "실시간", 30000, 300)
            if target != TODAY:
                pick_kcal_date(page3, target)
            wait_until(lambda: page3.evaluate(MEASURE_JS)["rows"] == len(t_entries), 25000, 300)
            m5 = page3.evaluate(MEASURE_JS)
            ok("★ 320 라이브 1번 탭 — 넘침 0 · 셀러 바/선택칸 있음 · 줄높이 <=43px",
               m5["overflowN"] == 0 and m5["hasBar"] and m5["selN"] == len(t_entries) and m5["rowH"] <= 43.5
               and m5["rows"] == len(t_entries), m5)
            page3.evaluate("() => window.scrollTo(0, document.getElementById('todaySbar').getBoundingClientRect().top + window.scrollY - 20)")
            page3.wait_for_timeout(250)
            if t_un_n > 0 and page3.locator("#sellerChips [data-slf='__none']").count() > 0:
                page3.click("#sellerChips [data-slf='__none']")
                page3.wait_for_timeout(350)
                m5b = page3.evaluate(MEASURE_JS)
                ok("★ 320 라이브 v33 일괄 버튼 — 미지정 칩 클릭 → `▸ 미지정 전체` 24px/11px · 넘침 0 · 바 <=90px",
                   m5b["bulkShown"] and m5b["allText"] == "▸ 미지정 전체" and m5b["allH"] == 24 and m5b["allFs"] == "11px"
                   and m5b["noneDisp"] == "none" and m5b["overflowN"] == 0 and m5b["barH"] <= 90,
                   (m5b["bulkShown"], m5b["allText"], m5b["allH"], m5b["barH"], m5b["overflow"]))
                page3.evaluate("() => window.scrollTo(0, document.getElementById('todaySbar').getBoundingClientRect().top + window.scrollY - 20)")
                page3.wait_for_timeout(200)
            p6 = os.path.join(PREVIEW, "live_v33_320_tab1_seller_bar.png")
            page3.screenshot(path=p6); print("SHOT", p6)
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
    json.dump({"results": results, "state": st}, open(os.path.join(LOGS, "test_v33_live_readonly_result.json"), "w", encoding="utf-8"),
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
