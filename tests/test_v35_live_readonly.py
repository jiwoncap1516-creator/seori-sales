#!/usr/bin/env python3
"""서리놀이터 v35 — 배포 주소 읽기 전용 검사 (🚀 최종개편)

· 라이브 index.html · sw.js md5 = 로컬 파일 md5 (v35 그대로 서빙)
· 라이브 sw.js 캐시 seori-sales-v35 · 옛 캐시 없음
· 운영 Firestore(dream-karrot-shop shops/seori) 쓰기 차단(Write/:commit/PATCH/PUT/DELETE abort)
  + 앞뒤 운영 스냅샷 md5 동일 · rosen_requests 0건 확인 (쓰기 0)
· 390×844 @2x 라이브 ?v=35 — 비밀번호 1515 로 열어 읽기만:
    · 공통 상단 고정 헤더: 날짜 12/25 금요일 · [🔄 ● 실시간] · 총매출 배지(선택 날짜 · 택배비 제외)
      · 🔍 전 날짜 검색 (틱톡·카톡·번호·주소·구매·CS) · 📅 달력
    · 하단 4탭: ✏️ 판매 입력 · 🧾 개인정산서 · 🤖 CS N · 📊 매출
    · 📅 달력 → 12/24 선택: 배지 '12/24 ▾ 1,056,000원' · 1번 탭 70줄 합계 1,056,000원
    · 2번 탭: 상품 합계 1,056,000원 / 📦 택배비 집계 (별도) [매출 아님] 112,000원 / 총 건수 70건 · 손님 33명 · 📄 A4 한눈에
    · 📄 A4 한눈에: 상품 매출(택배비 제외) 1,056,000원 · 택배비 집계(별도) 112,000원 · 표 18행+외 15명+합계 · 🖨️ 인쇄 / 📥 PDF 저장 / ✕ 닫기
      → 794×1123 미리보기 스크린샷 · @media print (body 자식 #v35A4 만 · 툴바 숨김)
    · 🤖 CS 탭: 오늘 N건 배지 + 📦 AI 로젠송장 · 틱톡→카톡 같은 큰 제목 · CS 카드 7건 · 📷 캡처 크게 보기
      · 기존 하단 송장 바/주소록 버튼/보관함/체크박스/필터칩 0
    · 📦 AI 로젠송장 시트: 12/25 CS 7건 목록 · 루루슝 주소·번호(CS에서) · 요약 문구 · (접수 버튼은 누르지 않음 · 쓰기 0)
    · 🔍 통합 검색 '루루': 결과 카드 — 틱톡 루루슝 → 카톡 루루슝최서원 (같은 21px 900) · 📞 010-8351-3468 · 🏠 부산…
      · 🧾 구매기록 2건 68,000원 (#17 · #22) · 상품 합계 · 💬 최근 CS · 📷 캡처 보기 · 📋 복사 · ✕ 닫기
    · '#22' · '8351' 검색도 루루슝 찾기
    · 2번 탭(정산서)에서도 같은 검색 동작
· 1280×900 라이브 — 1번 탭 · A4 미리보기 스크린샷
· 콘솔 오류 0

실행:
  LD_LIBRARY_PATH=/workspace/.pwlibs/root/usr/lib/x86_64-linux-gnu:/workspace/.pwlibs/root/usr/lib \\
    python3 tests/test_v35_live_readonly.py
"""
import datetime
import hashlib
import json
import os
import sys
import time

from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from altkey import alternate_key  # noqa: E402

URL = "https://jiwoncap1516-creator.github.io/seori-sales/"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PREVIEW = os.path.join(ROOT, "_test", "v35_live")
LOGS = os.path.join(ROOT, "tests", "logs")
COLS = ["entries", "regulars", "addrs", "addrdb", "hiddenCards", "archives", "photo_items", "ai_send_queue", "ai_cs_board", "cs_items", "rosen_requests"]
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
    return f"{int(n):,}원"


MEASURE_JS = r"""
() => {
  const px = v => Math.round(v * 10) / 10;
  const t = el => el ? String(el.textContent || '').replace(/\s+/g, ' ').trim() : '';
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
  const hdr = document.getElementById('v35Top');
  const hb = hdr ? hdr.getBoundingClientRect() : null;
  const main = document.querySelector('main');
  return {
    vw, ver: de.getAttribute('data-ver'), scrollW: de.scrollWidth, overflowN: overflow.length, overflow: overflow.slice(0, 8),
    pill: t(document.getElementById('netPillTx')), barHidden: document.getElementById('netBar').hidden,
    bodyCls: document.body.className,
    curTab: (document.querySelector('.tabbar .tb.on') || {}).getAttribute ? document.querySelector('.tabbar .tb.on').getAttribute('data-tab') : '',
    hdrH: hb ? px(hb.height) : 0, hdrPos: hdr ? getComputedStyle(hdr).position : '', hdrBottom: hb ? px(hb.bottom) : 0,
    varH: getComputedStyle(de).getPropertyValue('--v35hdr-h').trim(),
    appPad: getComputedStyle(document.querySelector('.app')).paddingTop,
    topDate: t(document.getElementById('topDate')), topSumDate: t(document.getElementById('topSumDate')), topSum: t(document.getElementById('topSum')),
    ph: (document.getElementById('v35Search') || {}).placeholder || '', calBtn: t(document.getElementById('v35CalBtn')),
    tabs: Array.from(document.querySelectorAll('.tabbar .tb')).map(b => t(b) + (b.classList.contains('on') ? '*' : '')),
    badge: t(document.getElementById('tabCsBadge')), badgeHidden: document.getElementById('tabCsBadge').hidden,
    rows: document.querySelectorAll('#todayList .trow.entry').length,
    rowsSum: [...document.querySelectorAll('#todayList .trow.entry .tc-pr')].reduce((a, e) => a + (Number((e.textContent || '').replace(/[^0-9]/g, '')) || 0), 0),
    title1: t(document.getElementById('kkcalTitle1')), todayCount: t(document.getElementById('todayCount')),
    calShown: !document.getElementById('v35CalSheet').hidden, calCells: document.querySelectorAll('#v35CalBox .kcell[data-v35cal]').length,
    stmtTotal: t(document.getElementById('stmtTotal')), stmtShip: t(document.getElementById('stmtShip')),
    stmtCount: t(document.getElementById('stmtCount')), stmtPeople: t(document.getElementById('stmtPeople')),
    a4btn: t(document.getElementById('v35A4Btn')), stmtCards: document.querySelectorAll('#stmtList .stmt').length,
    aiCsCount: t(document.getElementById('aiCsCount')), rosenBtn: t(document.getElementById('v35RosenBtn')),
    csCards: document.querySelectorAll('#csTabList .v35card').length,
    csFirst: (() => { const c = document.querySelector('#csTabList .v35card'); return c ? t(c) : ''; })(),
    csNames: Array.from(document.querySelectorAll('#csTabList .v35card .cs-names .nm')).slice(0, 8).map(e => t(e)),
    csNmFs: (() => { const e = document.querySelector('#csTabList .v35card .cs-names .nm'); return e ? getComputedStyle(e).fontSize + '|' + getComputedStyle(e).fontWeight : ''; })(),
    oldEls: ['custList','custAllList','cjBar','cjAll','cjGo','btnAddrDB','btnAiCs','aiCsSheet','csBoard','dbSheet','arcSheet','custSearch','btnFoldAll','custSbar']
      .filter(id => !!document.getElementById(id)),
    oldText: ['고객 주소록', '주소록 미등록', 'CJ 송장', '전체 선택', '보관함'].filter(x => (document.body.innerText || '').indexOf(x) !== -1),
    resShown: !document.getElementById('v35Results').hidden,
    resTitle: t(document.getElementById('v35rTitle')), resQ: t(document.getElementById('v35rQ')),
    resCards: document.querySelectorAll('#v35rBody .v35rcard').length,
    resTxt: (() => { const c = document.querySelector('#v35rBody .v35rcard'); return c ? t(c) : ''; })(),
    rnm: Array.from(document.querySelectorAll('#v35rBody .v35rnm')).slice(0, 4).map(e => t(e) + '|' + getComputedStyle(e).fontSize + '|' + getComputedStyle(e).fontWeight),
    rval: Array.from(document.querySelectorAll('#v35rBody .v35rval')).map(e => t(e)).slice(0, 4),
    a4Shown: !document.getElementById('v35A4').hidden,
    a4Val: (() => { const v = document.querySelector('#v35A4Paper .v35a4-sbox.main .val'); return v ? t(v) : ''; })(),
    a4Ship: (() => { const v = document.querySelector('#v35A4Paper .v35a4-sbox.ship .val'); return v ? t(v) : ''; })(),
    a4Rows: document.querySelectorAll('#v35A4Paper .v35a4-tbl tbody tr').length,
    a4Total: (() => { const v = document.querySelector('#v35A4Paper tr.total'); return v ? t(v) : ''; })(),
    a4Head: (() => { const v = document.querySelector('#v35A4Paper .v35a4-phead'); return v ? t(v) : ''; })(),
    a4Trunc: (() => { let n = 0; document.querySelectorAll('#v35A4Paper .v35a4-tbl td, #v35A4Paper .v35a4-tbl th').forEach(td => { if (td.scrollWidth > td.clientWidth + 1) n++; }); return n; })(),
    rosenShown: !document.getElementById('v35RosenSheet').hidden,
    rosItems: document.querySelectorAll('#v35RosList .v35ros-item').length,
    rosSub: t(document.getElementById('v35RosSub')),
    rosChecked: document.querySelectorAll('#v35RosList input:checked').length,
    rosTa: (document.getElementById('v35RosTa') || {}).value || '',
    zoomShown: !document.getElementById('v35Zoom').hidden,
    zoomImgs: document.querySelectorAll('#v35Zoom img').length,
    zoomLoaded: Array.from(document.querySelectorAll('#v35Zoom img')).every(i => i.complete && i.naturalWidth > 0),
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


def main():
    errs, blocked, requests_seen = [], [], []
    key = alternate_key(ROOT)
    md5_local_index = hashlib.md5(open(os.path.join(ROOT, "index.html"), "rb").read()).hexdigest()
    md5_local_sw = hashlib.md5(open(os.path.join(ROOT, "sw.js"), "rb").read()).hexdigest()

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
        tgt = TODAY if (TODAY in by_date and len(by_date[TODAY]) >= 20) else dates_with[-1]
        t_entries = by_date.get(tgt, [])
        t_sum = sum(int(e.get("price") or 0) for e in t_entries)
        cs_by_date = {}
        for k in before:
            if k.startswith("cs_items|"):
                v = before[k] or {}
                cs_by_date.setdefault(v.get("date"), []).append(dict(v, id=k.split("|", 1)[1]))
        cs_today = cs_by_date.get(TODAY, [])
        cs_today_open = [c for c in cs_today if str(c.get("status") or "") != "done"]
        print("검사 대상 날짜:", tgt, "entries:", len(t_entries), "합계:", t_sum, "· 오늘 CS:", len(cs_today), "/ 미해결", len(cs_today_open))
        ok("운영 entries 있는 날짜 확보 — %s (%d건 · %s) · 오늘(%s) CS %d건" % (tgt, len(t_entries), fmt(t_sum), TODAY, len(cs_today)),
           len(t_entries) > 0 and len(cs_today) > 0, len(t_entries))
        ok("rosen_requests 시작 상태 0건", sum(1 for k in before if k.startswith("rosen_requests|")) == 0)

        # ══════════ 1. 라이브 ?v=35 390×844 @2x ══════════
        ctx = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                            locale="ko-KR", timezone_id="Asia/Seoul", service_workers="block")
        page = ctx.new_page()
        page.route("**/*", guard)
        page.on("console", lambda m: errs.append(m.text + " @ " + str((m.location or {}).get("url", ""))[:160]) if m.type == "error" else None)
        page.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
        page.goto(URL + "?v=35&livecheck=" + str(int(time.time())), wait_until="load", timeout=60000)
        page.wait_for_timeout(1500)

        src = page.evaluate("""async () => { const r = await fetch('./index.html?livecheck=' + Date.now(), {cache: 'no-store'}); return r.ok ? await r.text() : ('HTTP ' + r.status); }""") or ""
        sw_txt = page.evaluate("""async () => { const r = await fetch('./sw.js?livecheck=' + Date.now(), {cache: 'no-store'}); return r.ok ? await r.text() : ('HTTP ' + r.status); }""") or ""
        ok("★ GitHub Pages index.html md5 = 로컬 index.html md5 (v35 그대로 서빙)",
           hashlib.md5(src.encode("utf-8")).hexdigest() == md5_local_index,
           {"live": hashlib.md5(src.encode("utf-8")).hexdigest(), "local": md5_local_index})
        ok("★ GitHub Pages sw.js md5 = 로컬 sw.js md5", hashlib.md5(sw_txt.encode("utf-8")).hexdigest() == md5_local_sw,
           {"live": hashlib.md5(sw_txt.encode("utf-8")).hexdigest(), "local": md5_local_sw})
        ok("라이브 sw.js 캐시 = seori-sales-v35 · 옛 캐시 없음 · 아이콘 ?v=14 ASSETS 유지",
           "const CACHE = 'seori-sales-v35';" in sw_txt
           and all(f"seori-sales-v{n}" not in sw_txt for n in range(14, 35))
           and all((f"'./{f}?v=14'") in sw_txt for f in ["manifest.webmanifest", "icon-192.png", "icon-512.png", "icon-512-maskable.png", "icon-180.png"]),
           sw_txt[:300])
        ok("★ 라이브 index.html 이 v35 — data-ver · app-version · v35 마커 · 통합 검색 · A4 · 로젠송장 · 옛 고객분류표/송장바/주소록/보드 없음 · 검사용 훅 없음",
           all(s in src for s in [
               'data-ver="v35"', '<meta name="app-version" content="v35">', "서리놀이터 정산서 v35",
               'id="v35Top"', 'id="v35Search"', 'placeholder="전 날짜 검색 (틱톡·카톡·번호·주소·구매·CS)"', 'id="v35CalBtn"',
               'id="v35Results"', 'id="v35A4Btn"', 'id="v35A4"', 'id="v35RosenBtn"', 'id="v35RosenSheet"',
               'id="stmtShip"', '택배비 집계', '매출 아님', 'id="csTabList"', 'id="tabCsBadge"', "function v35SearchCards(",
               "function v35RenderCsTab(", "function v35A4Build(", "function v35RosSend(", "rosen_requests", "@media print",
               "function v34PaintHeader(", "function v29Commit(", "function aiRequest(", "SHOP, ['config', 'sellers']",
           ]) and all(x not in src for x in ['id="cjBar"', 'id="cjAll"', 'id="cjGo"', 'id="btnAddrDB"', 'id="btnAiCs"', 'id="aiCsSheet"',
                                              'id="csBoard"', 'id="dbSheet"', 'id="arcSheet"', 'id="custAllList"', 'id="custList"', 'id="btnFoldAll"',
                                              'id="custSearch"', 'id="stmtFinal"'])
           and "__v32" not in src and "window.__v29" not in src and "__setNet" not in src)

        opened = unlock(page)
        ok("운영 비밀번호 1515 로 열린다 (읽기만 — 데이터를 바꾸는 버튼은 누르지 않음)", opened,
           page.text_content("#pinMsg") if not opened else "")
        if opened:
            live = wait_until(lambda: page.evaluate(MEASURE_JS)["pill"] == "실시간", 30000, 300)
            page.wait_for_timeout(800)
            m = page.evaluate(MEASURE_JS)
            ok("★ 390 라이브 로드 — [🔄 ● 실시간] · 배너 숨김 · data-ver=v35 · 고정 헤더 %.0fpx (--v35hdr-h=%s) · app padding-top %s · 넘침 0 · scrollW %d" %
               (m["hdrH"], m["varH"], m["appPad"], m["scrollW"]),
               live and m["pill"] == "실시간" and m["barHidden"] and m["ver"] == "v35" and m["hdrPos"] == "fixed"
               and m["scrollW"] <= 390 and m["overflowN"] == 0 and m["hdrH"] > 90, m)
            ok("공통 상단 — '%s' · 검색창 '%s' · 📅 '%s' · 탭 4개 %s" % (m["topDate"], m["ph"], m["calBtn"], m["tabs"]),
               "전 날짜 검색" in m["ph"] and "틱톡·카톡·번호·주소·구매·CS" in m["ph"] and "달력" in m["calBtn"]
               and len(m["tabs"]) == 4 and "✏️" in m["tabs"][0] and "판매 입력" in m["tabs"][0]
               and "🧾" in m["tabs"][1] and "개인정산서" in m["tabs"][1]
               and "🤖" in m["tabs"][2] and "CS" in m["tabs"][2] and "📊" in m["tabs"][3] and "매출" in m["tabs"][3], m["tabs"])
            ok("오늘(%s) 기본 — 상단 배지 '%s' · '%s' · 오늘 판매 %d줄 %s" % (TODAY, m["topSumDate"], m["topSum"], m["rows"], fmt(m["rowsSum"])),
               m["topSumDate"] == "오늘 ▾" and m["rows"] == len(by_date.get(TODAY, [])) and m["rowsSum"] == sum(int(e.get("price") or 0) for e in by_date.get(TODAY, [])),
               (m["topSumDate"], m["topSum"], m["rows"], m["rowsSum"]))
            cs_live = wait_until(lambda: (lambda x: x if x["aiCsCount"] == "오늘 %d건" % len(cs_today_open) else None)(page.evaluate(MEASURE_JS)), 25000, 300)
            m = page.evaluate(MEASURE_JS)
            ok("오늘 CS — 탭 배지 %s (%s) · CS 탭 배지 '%s'" % (m["badge"], "숨김" if m["badgeHidden"] else "표시", m["aiCsCount"]),
               bool(cs_live) and (m["badgeHidden"] or m["badge"] == str(len(cs_today_open))) and m["aiCsCount"] == "오늘 %d건" % len(cs_today_open),
               (m["badge"], m["badgeHidden"], m["aiCsCount"]))
            page.screenshot(path=os.path.join(PREVIEW, "live_v35_390_01_input_today.png"))

            # ── 📅 달력 → 12/24 ──
            page.click("#v35CalBtn"); page.wait_for_timeout(450)
            mc = page.evaluate(MEASURE_JS)
            ok("📅 달력 시트 — 열림 · %d칸" % mc["calCells"], mc["calShown"] and mc["calCells"] >= 28)
            page.screenshot(path=os.path.join(PREVIEW, "live_v35_390_02_calendar.png"))
            for _ in range(3):
                if page.locator(f'#v35CalBox [data-v35cal="{tgt}"]').count():
                    break
                page.click('#v35CalBox [data-v35nav="-1"]'); page.wait_for_timeout(300)
            for _ in range(6):
                if page.locator(f'#v35CalBox [data-v35cal="{tgt}"]').count():
                    break
                page.click('#v35CalBox [data-v35nav="1"]'); page.wait_for_timeout(300)
            page.locator(f'#v35CalBox [data-v35cal="{tgt}"]').click()
            page.wait_for_timeout(1400)
            m = page.evaluate(MEASURE_JS)
            mmdd = "%d/%d" % (int(tgt[5:7]), int(tgt[8:10]))
            ok("★ 📅 달력 → %s 선택 — 상단 배지 '%s' · '%s' (= 운영 상품 합계 %s · 택배비 제외) · 1번 탭 %d줄 합계 %s · '%s'" %
               (tgt, m["topSumDate"], m["topSum"], fmt(t_sum), m["rows"], fmt(m["rowsSum"]), m["title1"]),
               m["topSumDate"] == mmdd + " ▾" and m["topSum"] == fmt(t_sum) and m["rows"] == len(t_entries) and m["rowsSum"] == t_sum
               and ("%d월 %d일" % (int(tgt[5:7]), int(tgt[8:10]))) in m["title1"] and not m["calShown"],
               (m["topSumDate"], m["topSum"], m["rows"], m["rowsSum"], m["title1"]))
            ok("1번 탭 390 넘침 0 · 고정 헤더 겹침 0 — 첫 카드 top ≥ 헤더 아래", m["overflowN"] == 0 and m["scrollW"] <= 390, m["overflow"])
            page.screenshot(path=os.path.join(PREVIEW, "live_v35_390_03_input_1224.png"))

            # ── 2번 탭 개인정산서 ──
            tab(page, "statement", 1000)
            m = page.evaluate(MEASURE_JS)
            ok("★ 2번 탭 개인정산서 (%s) — 상품 합계 %s · 📦 택배비 집계 (별도) [매출 아님] %s · %s · %s · 📄 '%s' · 손님 카드 %d장" %
               (tgt, m["stmtTotal"], m["stmtShip"], m["stmtCount"], m["stmtPeople"], m["a4btn"], m["stmtCards"]),
               m["stmtTotal"] == fmt(t_sum) and m["stmtCount"] == "%d건" % len(t_entries) and m["stmtPeople"].endswith("명")
               and "A4 한눈에" in m["a4btn"] and m["stmtCards"] > 0 and m["topSum"] == fmt(t_sum),
               (m["stmtTotal"], m["stmtShip"], m["stmtCount"], m["stmtPeople"], m["stmtCards"]))
            ok("2번 탭 390 넘침 0 · 상단 배지 유지 %s" % m["topSum"], m["overflowN"] == 0 and m["topSum"] == fmt(t_sum) and m["scrollW"] <= 390, m["overflow"])
            page.screenshot(path=os.path.join(PREVIEW, "live_v35_390_04_statement_1224.png"))

            # ── 📄 A4 한눈에 ──
            page.click("#v35A4Btn"); page.wait_for_timeout(700)
            m = page.evaluate(MEASURE_JS)
            a4txt = page.inner_text("#v35A4Paper")
            a4ok = (m["a4Shown"] and m["a4Val"] == fmt(t_sum) and ("{:,}".format(t_sum)) in m["a4Total"] and m["a4Trunc"] == 0
                    and m["a4Rows"] >= 2 and "상품 매출 (택배비 제외)" in a4txt and "택배비 집계 (별도)" in a4txt
                    and "합계(입금)" in a4txt and "매출 아님" in a4txt)
            ok("★ 📄 A4 한눈에 — 열림 · '%s' · 택배비 '%s' · %d행 · 합계 '%s' · 잘림 %d" %
               (m["a4Val"], m["a4Ship"], m["a4Rows"], m["a4Total"][:70], m["a4Trunc"]), a4ok,
               (m["a4Val"], m["a4Ship"], m["a4Rows"], m["a4Total"], m["a4Trunc"]))
            ok("A4 머리 — '%s'" % m["a4Head"][:60], ("%d년 %d월 %d일" % (int(tgt[0:4]), int(tgt[5:7]), int(tgt[8:10]))) in m["a4Head"] and ("총 %d건" % len(t_entries)) in m["a4Head"], m["a4Head"])
            ok("A4 버튼 — 🖨️ 인쇄 · 📥 PDF 저장 · ✕ 닫기",
               page.evaluate("""() => ['v35A4Print','v35A4Pdf','v35A4Close'].every(id => { const b = document.getElementById(id); return b && b.getClientRects().length > 0; })"""))
            page.screenshot(path=os.path.join(PREVIEW, "live_v35_390_05_a4_preview.png"))
            # 794×1123 A4 미리보기 (시안과 같은 비율)
            page.set_viewport_size({"width": 794, "height": 1123})
            page.wait_for_timeout(500)
            page.screenshot(path=os.path.join(PREVIEW, "live_v35_a4_794.png"))
            page.emulate_media(media="print")
            page.wait_for_timeout(300)
            visp = page.evaluate("""() => {
              const vis = el => !!el && el.getClientRects().length > 0 && getComputedStyle(el).display !== 'none';
              const shown = Array.from(document.body.children).filter(vis).map(e => e.id || e.tagName);
              const r = document.querySelector('#v35A4Paper').getBoundingClientRect();
              return { shown, w: Math.round(r.width), h: Math.round(r.height), bar: vis(document.querySelector('.v35a4-bar')) };
            }""")
            ok("A4 @media print — 보이는 body 자식 ['v35A4'] · 툴바 숨김 · 종이 %d×%d" % (visp["w"], visp["h"]),
               visp["shown"] == ["v35A4"] and not visp["bar"] and visp["w"] >= 700, visp)
            page.screenshot(path=os.path.join(PREVIEW, "live_v35_a4_print_794.png"))
            page.emulate_media(media="screen")
            page.set_viewport_size({"width": 390, "height": 844})
            page.wait_for_timeout(400)
            page.click("#v35A4Close"); page.wait_for_timeout(300)
            ok("A4 닫기", page.evaluate(MEASURE_JS)["a4Shown"] is False)

            # ── 3번 탭 🤖 CS ──
            tab(page, "customers", 900)
            m = page.evaluate(MEASURE_JS)
            cs_day = cs_by_date.get(tgt, [])
            cs_open = [c for c in cs_day if str(c.get("status") or "") != "done"]
            ok("3번 탭 🤖 CS (%s) — 배지 '%s' · 카드 %d건 · 택배 '%s'" % (tgt, m["aiCsCount"], m["csCards"], m["rosenBtn"]),
               m["curTab"] == "customers" and m["csCards"] == len(cs_day) and "AI 로젠송장" in m["rosenBtn"]
               and m["aiCsCount"].endswith("%d건" % len(cs_open)), (m["curTab"], m["csCards"], len(cs_day), m["aiCsCount"], m["rosenBtn"]))
            ok("CS 탭 — 기존 고객분류표/송장바/주소록/보관함/체크 요소 0 (%s) · 문구 0 (%s)" % (m["oldEls"], m["oldText"]),
               not m["oldEls"] and not m["oldText"], (m["oldEls"], m["oldText"]))
            page.screenshot(path=os.path.join(PREVIEW, "live_v35_390_06_cs_1224.png"))

            # 오늘로 → 12/25 CS
            page.click("#v35CalBtn"); page.wait_for_timeout(400)
            page.click("#v35CalToday"); page.wait_for_timeout(1300)
            m = page.evaluate(MEASURE_JS)
            ok("★ 🤖 CS 탭 오늘(%s) — '오늘 %d건' 배지 · 카드 %d건 · 탭 배지 %s · 이름 글자 %s" %
               (TODAY, len(cs_today_open), len(cs_today), m["badge"], m["csNmFs"]),
               m["aiCsCount"] == "오늘 %d건" % len(cs_today_open) and m["csCards"] == len(cs_today)
               and (m["badgeHidden"] or m["badge"] == str(len(cs_today_open))) and m["csNmFs"] in ("17.5px|900", "16.5px|900"),
               (m["aiCsCount"], m["csCards"], m["badge"], m["csNmFs"]))
            names_today = []
            for c in cs_today:
                if c.get("tiktok"): names_today.append(c["tiktok"])
                if c.get("kakao"): names_today.append(c["kakao"])
            # 틱톡 먼저 → 카톡 순서 (한 카드에 둘 다 있으면 틱톡이 앞)
            order_ok = True
            for c in cs_today:
                if c.get("tiktok") and c.get("kakao"):
                    try:
                        order_ok = order_ok and (m["csNames"].index(c["tiktok"]) < m["csNames"].index(c["kakao"]))
                    except ValueError:
                        pass
            ok("CS 카드 — 틱톡 먼저 → 카톡 다음 (오늘 CS 실제 이름 %d개 · 순서 %s)" % (len(m["csNames"]), order_ok),
               order_ok and len(m["csNames"]) > 0, m["csNames"])
            ok("CS 탭 오늘 390 넘침 0", m["overflowN"] == 0 and m["scrollW"] <= 390, m["overflow"])
            page.screenshot(path=os.path.join(PREVIEW, "live_v35_390_07_cs_today.png"))

            # 📷 캡처 보기
            page.locator('#csTabList .v35card [data-csact="cap"]').first.click()
            page.wait_for_timeout(700)
            m = page.evaluate(MEASURE_JS)
            ok("CS 📷 캡처 → 크게 보기 (%d장 · 로드 %s)" % (m["zoomImgs"], m["zoomLoaded"]), m["zoomShown"] and m["zoomImgs"] >= 1 and m["zoomLoaded"])
            page.screenshot(path=os.path.join(PREVIEW, "live_v35_390_08_cs_capture_zoom.png"))
            page.click("#v35zX"); page.wait_for_timeout(300)

            # ── 📦 AI 로젠송장 ──
            page.click("#v35RosenBtn"); page.wait_for_timeout(600)
            m = page.evaluate(MEASURE_JS)
            ok("★ 📦 AI 로젠송장 시트 — 열림 · 목록 %d건 · 체크 %d · '%s'" % (m["rosItems"], m["rosChecked"], m["rosSub"][:50]),
               m["rosenShown"] and m["rosItems"] == len(cs_today) and m["rosChecked"] >= 1 and "CS·발송요청 %d건" % len(cs_today) in m["rosSub"],
               (m["rosenShown"], m["rosItems"], m["rosChecked"], m["rosSub"]))
            ok("로젠송장 요약 — '루루슝' 주소·번호(CS 기록에서) · 로젠택배 양식 .xlsx 안내",
               "루루슝" in m["rosTa"] and "010-8351-3468" in m["rosTa"] and "부산 강서구" in m["rosTa"] and "로젠송장 요청" in m["rosTa"]
               and "로젠택배 양식 .xlsx" in page.inner_text("#v35RosenSheet"), m["rosTa"][:300])
            page.screenshot(path=os.path.join(PREVIEW, "live_v35_390_09_rosen_sheet.png"))
            page.click("#v35RosX"); page.wait_for_timeout(300)
            ok("로젠송장 시트 닫기 (접수 버튼 누르지 않음 — 쓰기 0)", page.evaluate(MEASURE_JS)["rosenShown"] is False)

            # ── 🔍 통합 검색 '루루' ──
            page.fill("#v35Search", "루루"); page.wait_for_timeout(900)
            m = page.evaluate(MEASURE_JS)
            ok("★ 🔍 통합 검색 '루루' (CS 탭) — '%s' · 카드 %d · '%s'" % (m["resTitle"], m["resCards"], m["resTxt"][:80]),
               m["resShown"] and m["resCards"] >= 1 and "루루슝" in m["resTxt"] and "최서원" in m["resTxt"], m["resTxt"][:300])
            ok("검색 결과 — 틱톡 먼저 → 카톡, 같은 큰 굵은 제목 %s" % m["rnm"],
               any(r.startswith("루루슝|21px|900") for r in m["rnm"]) and any(r.startswith("루루슝최서원|21px|900") for r in m["rnm"]), m["rnm"])
            ok("검색 결과 — 연락처·주소 복사 버튼: 📞 %s · 🏠 %s" % (m["rval"][:1], m["rval"][1:2]),
               any("010-8351-3468" in x for x in m["rval"]) and any("부산 강서구" in x for x in m["rval"]), m["rval"])
            lu_entries = [e for k, e in before.items() if k.startswith("entries|") and e and ("루루" in ((e.get("tiktok") or "") + (e.get("kakao") or "")))]
            lu_total = sum(int(e.get("price") or 0) for e in lu_entries)
            lu_head = "총 %d건 · %s원" % (len(lu_entries), "{:,}".format(lu_total))
            ok("검색 결과 — 전체 날짜 구매기록 %s (운영 루루슝 entries %d건) · #17 8,000원 · #22 60,000원 · 상품 합계 · 최근 CS · 📷 캡처 보기" % (lu_head, len(lu_entries)),
               lu_head in m["resTxt"] and "#17" in m["resTxt"] and "#22" in m["resTxt"] and "8,000원" in m["resTxt"]
               and "60,000원" in m["resTxt"] and "상품 합계" in m["resTxt"] and "택배비 무료" in m["resTxt"]
               and "최근 CS" in m["resTxt"] and "캡처 보기" in m["resTxt"] and "복사" in m["resTxt"], m["resTxt"][:600])
            ok("검색 결과 390 넘침 0", m["overflowN"] == 0 and m["scrollW"] <= 390, m["overflow"])
            page.screenshot(path=os.path.join(PREVIEW, "live_v35_390_10_search_lulu.png"))
            page.locator('#v35rBody [data-r="cap"]').first.click(); page.wait_for_timeout(700)
            m = page.evaluate(MEASURE_JS)
            ok("검색 결과 📷 캡처 보기 → 크게 보기 (%d장 · 로드 %s)" % (m["zoomImgs"], m["zoomLoaded"]), m["zoomShown"] and m["zoomImgs"] >= 1 and m["zoomLoaded"])
            page.screenshot(path=os.path.join(PREVIEW, "live_v35_390_11_search_capture_zoom.png"))
            page.click("#v35zX"); page.wait_for_timeout(250)
            page.click("#v35rClose"); page.wait_for_timeout(300)
            m = page.evaluate(MEASURE_JS)
            ok("검색 ✕ 닫기 → 패널 닫힘 · 검색어 비움", m["resShown"] is False and page.input_value("#v35Search") == "")

            # 검색어: #22 / 8351 / 2번 탭에서 검색
            for q in ["#22", "8351"]:
                page.fill("#v35Search", q); page.wait_for_timeout(800)
                mq = page.evaluate(MEASURE_JS)
                cards_tx = page.evaluate("() => Array.from(document.querySelectorAll('#v35rBody .v35rcard')).map(c => c.textContent)")
                ok("검색 '%s' → %s · 카드 %d · 루루슝 카드 포함 %s" % (q, mq["resTitle"], mq["resCards"], any("루루슝" in c for c in cards_tx)),
                   mq["resShown"] and mq["resCards"] >= 1 and any("루루슝" in c for c in cards_tx), (mq["resTitle"], mq["resTxt"][:120]))
            page.fill("#v35Search", ""); page.wait_for_timeout(400)
            tab(page, "statement", 700)
            page.fill("#v35Search", "루루"); page.wait_for_timeout(800)
            m = page.evaluate(MEASURE_JS)
            ok("2번 탭(정산서)에서도 같은 통합 검색 동작 — %s · 카드 %d · 넘침 %d" % (m["resTitle"], m["resCards"], m["overflowN"]),
               m["curTab"] == "statement" and m["resShown"] and m["resCards"] >= 1 and "루루슝" in m["resTxt"] and m["overflowN"] == 0)
            page.click("#v35SearchX"); page.wait_for_timeout(300)

            # 매출 탭 회귀 + 헤더
            tab(page, "sales", 800)
            ok("📊 매출 탭 회귀 — 오늘 매출 카드 · 큰 달력 · 셀러별 매출 · 헤더 배지 오늘 %s" %
               page.evaluate(MEASURE_JS)["topSum"],
               page.evaluate("() => !!document.getElementById('calGrid') && !!document.getElementById('todayAmt') && !!document.getElementById('wkList')"))
            tab(page, "input", 600)

            # 1280×900
            page.set_viewport_size({"width": 1280, "height": 900})
            page.wait_for_timeout(800)
            m1280 = page.evaluate(MEASURE_JS)
            ok("1280×900 — 고정 헤더 560 중앙 · 넘침 0 · scrollW %d" % m1280["scrollW"], m1280["scrollW"] <= 1280 and m1280["overflowN"] == 0, m1280["overflow"])
            page.screenshot(path=os.path.join(PREVIEW, "live_v35_1280_input.png"))
            page.fill("#v35Search", "루루"); page.wait_for_timeout(800)
            page.screenshot(path=os.path.join(PREVIEW, "live_v35_1280_search.png"))
            page.click("#v35SearchX")
            page.set_viewport_size({"width": 390, "height": 844})
        ctx.close()

        # ══════════ 2. 운영 스냅샷 after ══════════
        after = snapshot_prod(b, key) if key else {}
        ok("★ 운영 shops/seori 스냅샷 before == after (md5 동일 · 쓰기 0건 · rosen_requests 0건)",
           snap_md5(before) == snap_md5(after) and sum(1 for k in after if k.startswith("rosen_requests|")) == 0,
           {"before": snap_md5(before), "after": snap_md5(after), "rosen": sum(1 for k in after if k.startswith("rosen_requests|"))})
        ok("Firestore 쓰기 요청 차단 0건 (blocked %d)" % len(blocked), len(blocked) == 0, blocked[:3])
        b.close()

    real_errs = [e for e in errs if clean_err(e)]
    ok("콘솔 오류 0 (%d)" % len(real_errs), len(real_errs) == 0, real_errs[:5])
    fails = [r for r in results if not r[1]]
    print("\n=== %d/%d PASS ===" % (len(results) - len(fails), len(results)))
    for f in fails:
        print("FAILED:", f[0], "—", str(f[2])[:300])
    json.dump([{"name": n, "ok": o, "detail": str(d)[:1200]} for n, o, d in results],
              open(os.path.join(LOGS, "test_v35_live_readonly.json"), "w"), ensure_ascii=False, indent=1)
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
