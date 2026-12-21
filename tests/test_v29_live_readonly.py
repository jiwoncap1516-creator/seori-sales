#!/usr/bin/env python3
"""서리놀이터 v29 — 배포 주소 읽기 전용 검사 (✏️ 개인정산서 인라인 편집 · 비슷한 이름 경고 · 1번 탭 과거 날짜 수정)

· 라이브 index.html · sw.js md5 = 로컬 파일 md5 (v29 그대로 서빙되는지)
· 라이브 sw.js 캐시 seori-sales-v29 · v29 마커 (v29Commit · v29PromoteGroupKey · v29EnsureDateEntries ·
  v29LocalMovePhoto · v29SetSalesDate · ui_state.salesDate) · v28/v27/v26/v25/v24 마커 보존 · 검사용 훅 없음
· 운영 Firestore(dream-karrot-shop shops/seori) 쓰기 차단(Write/:commit/PATCH/DELETE 요청 abort)
  + 앞뒤 문서 스냅샷(운영 전체) 그대로인지 JS SDK 읽기 전용으로 확인 (쓰기 0)
· 390×844 라이브 ?v=29 — 비밀번호 1515 로 열어 읽기만:
    · 실시간 알약 · 1번 탭 오늘 N줄 · 합계 ≠ 0원 (0원 멈춤 없음)
    · 1번 탭 📅 달력 → 지난 날짜 선택 → 2번 탭으로 이동하지 않고 1번 탭에 과거 날짜 배지
      `⚠️ M월 D일 (요일) 등록 내역 수정 중` · [오늘로 ↩] · 그날 N줄 · [v29] 서버 확인 로그
      (자동 저장 안내 · 다음 순번) → 스크린샷 → [오늘로 ↩]
    · 2번 탭 개인정산서 — 카드 N장 · 안내 한 줄 · 클릭 편집 칸(이름·틱톡·순번·금액) · 비슷한 이름 경고 N장 → 스크린샷
· 320×568 라이브 ?v=29 — 실시간 · 넘침 0 · 2번 탭 편집 칸 존재 → 스크린샷
· 콘솔 오류 0

실행:
  LD_LIBRARY_PATH=/workspace/.pwlibs/root/usr/lib/x86_64-linux-gnu:/workspace/.pwlibs/root/usr/lib \
    python3 tests/test_v29_live_readonly.py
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
PREVIEW = os.path.join(ROOT, "_test", "v29_live")
LOGS = os.path.join(ROOT, "tests", "logs")
COLS = ["entries", "regulars", "addrs", "addrdb", "hiddenCards", "archives", "photo_items", "ai_send_queue", "ai_cs_board", "cs_items"]
CFGS = ["dayclose", "auth", "shopinfo", "prices", "reghidden"]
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
    while time.time() < end:
        try:
            if fn():
                return True
        except Exception:  # noqa: BLE001
            pass
        time.sleep(step / 1000)
    return False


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
                                          "Could not reach Cloud Firestore backend", "Failed to load resource: the server responded with a status of 400",
                                          "ERR_ABORTED"))


def tab(page, name, wait=800):
    page.click(f".tabbar .tb[data-tab='{name}']")
    page.wait_for_timeout(wait)


def on_console(m, errs, logs):
    txt = m.text or ""
    if "[v29]" in txt:
        logs.append(txt)
    if m.type == "error" and "Quota" not in txt:
        errs.append(txt)


NET_JS = r"""
() => {
  const t = (el) => el ? (el.textContent || '').replace(/\s+/g, ' ').trim() : '';
  const de = document.documentElement;
  return {
    vw: innerWidth, docOverflowX: de.scrollWidth > de.clientWidth,
    ver: de.getAttribute('data-ver'),
    pillText: t(document.getElementById('netPillTx')), barHidden: document.getElementById('netBar').hidden,
    bodyCls: document.body.className,
    rows: document.querySelectorAll('#todayList .trow.entry').length,
    rowsSum: [...document.querySelectorAll('#todayList .trow.entry .tc-pr')].reduce((a, e) => a + (Number((e.textContent || '').replace(/[^0-9]/g, '')) || 0), 0),
    cards: document.querySelectorAll('#stmtList .stmt').length,
    simWarn: document.querySelectorAll('#stmtList .v29-simwarn').length,
    editBtns: document.querySelectorAll('#stmtList [data-v29edit]').length,
    hint: t(document.getElementById('v29Hint')),
    barCls: (document.getElementById('kkcalBar1') || {}).className || '',
    title: t(document.getElementById('kkcalTitle1')),
    h2: t(document.getElementById('todaySecTitle')),
    inpNo: (document.getElementById('inpNo') || {}).value || '',
    stmtDate: (document.getElementById('stmtDate') || {}).value || '',
    toast: t(document.getElementById('toast')),
    cal1Hidden: document.getElementById('kkcal1').hidden,
    curTab: (document.querySelector('.tabbar .tb.on') || {}).getAttribute ? document.querySelector('.tabbar .tb.on').getAttribute('data-tab') : '',
    hasGate: !!document.getElementById('pinGate') && !document.getElementById('pinGate').hidden,
    clipped: (() => { const o = []; document.querySelectorAll('#stmtList .v29-simwarn, #stmtList .v29-hint, .v29-hint, #v29PastNote, #kkcalTitle1, #todaySecTitle').forEach(el => { if (el.getClientRects().length && el.scrollWidth > el.clientWidth + 2 && getComputedStyle(el).overflowX !== 'visible') o.push(el.className); }); return o; })(),
    overflow: (() => { const o = []; document.querySelectorAll('body *').forEach(el => { if (!el.getClientRects().length) return; const cs = getComputedStyle(el); if (cs.position === 'fixed') return; const b = el.getBoundingClientRect(); if (b.width > 0 && (b.right > innerWidth + 0.6 || b.left < -0.6)) { const p = el.parentElement; if (!(p && getComputedStyle(p).overflowX !== 'visible')) o.push(String(el.className || el.tagName).slice(0, 30)); } }); return o.slice(0, 8); })(),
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
    errs, blocked, requests_seen, logs = [], [], [], []
    key = alternate_key(ROOT)
    local_index = open(os.path.join(ROOT, "index.html"), "rb").read()
    local_sw = open(os.path.join(ROOT, "sw.js"), "rb").read()
    md5_local_index = hashlib.md5(local_index).hexdigest()
    md5_local_sw = hashlib.md5(local_sw).hexdigest()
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
        ok("운영 shops/seori 스냅샷(읽기 전용) — 문서 수 · cs_items N건",
           isinstance(before, dict) and len(before) > 0 and not any(k.endswith("__error") for k in before),
           [k for k in before if k.endswith("__error")][:3])
        prod_today = [k for k in before if k.startswith("entries|") and (before[k] or {}).get("date") == TODAY]
        past_dates = sorted(set((before[k] or {}).get("date") for k in before if k.startswith("entries|") and (before[k] or {}).get("date") and (before[k] or {}).get("date") < TODAY))
        past_date = past_dates[-1] if past_dates else ""
        past_e = [k for k in before if k.startswith("entries|") and (before[k] or {}).get("date") == past_date] if past_date else []
        st["prod_before_n"] = len(before)
        st["prod_today_entries"] = len(prod_today)
        st["prod_past_date"] = past_date
        st["prod_past_entries"] = len(past_e)
        print("운영 오늘 entries:", len(prod_today), "지난 날짜:", past_date, len(past_e))
        ok("운영 오늘 entries — %d건 (아침이라 0건일 수 있음 · 지난 날짜 entries %d건으로 검사)" % (len(prod_today), len(past_e)), True)
        ok("운영 지난 날짜 entries 가 서버에 있음 (과거 날짜 검사 대상)", bool(past_date) and len(past_e) > 0, (past_date, len(past_e)))

        # ══════════ 1. 라이브 ?v=29 390×844 ══════════
        ctx = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                            locale="ko-KR", timezone_id="Asia/Seoul", service_workers="block")
        page = ctx.new_page()
        page.route("**/*", guard)
        page.on("console", lambda m: on_console(m, errs, logs))
        page.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
        page.goto(URL + "?v=29&livecheck=" + str(int(time.time())), wait_until="load", timeout=60000)
        page.wait_for_timeout(1500)

        src = page.evaluate("""async () => {
            const r = await fetch('./index.html?livecheck=' + Date.now(), {cache: 'no-store'});
            return r.ok ? await r.text() : ('HTTP ' + r.status);
        }""") or ""
        sw_txt = page.evaluate("""async () => {
            const r = await fetch('./sw.js?livecheck=' + Date.now(), {cache: 'no-store'});
            return r.ok ? await r.text() : ('HTTP ' + r.status);
        }""") or ""
        ok("★ GitHub Pages index.html md5 = 로컬 index.html md5 (v29 그대로 서빙)",
           hashlib.md5(src.encode("utf-8")).hexdigest() == md5_local_index,
           {"live": hashlib.md5(src.encode("utf-8")).hexdigest(), "local": md5_local_index})
        ok("★ GitHub Pages sw.js md5 = 로컬 sw.js md5",
           hashlib.md5(sw_txt.encode("utf-8")).hexdigest() == md5_local_sw,
           {"live": hashlib.md5(sw_txt.encode("utf-8")).hexdigest(), "local": md5_local_sw})
        ok("라이브 sw.js 캐시 = seori-sales-v29 · 옛 v28~v14 캐시 없음 · 아이콘 ?v=14 ASSETS 유지",
           "const CACHE = 'seori-sales-v29';" in sw_txt
           and all(f"seori-sales-v{n}" not in sw_txt for n in range(14, 29))
           and all((f"'./{f}?v=14'") in sw_txt for f in
                   ["manifest.webmanifest", "icon-192.png", "icon-512.png", "icon-512-maskable.png", "icon-180.png"]),
           sw_txt[:300])
        ok("★ 라이브 index.html 이 v29 — data-ver · app-version · 주석 · v29 JS·CSS 마커",
           all(s in src for s in [
               'data-ver="v29"', '<meta name="app-version" content="v29">', "서리놀이터 정산서 v29",
               "function v29Commit(){", "function v29LinesHtml(g){", "function v29NameHtml(g){", "function v29TikHtml(g){",
               "function v29SimList(g, nameOverride){", "function v29PromoteGroupKey(srcPk, tgtPk, newPk, nameAfter){",
               "phCloudRekey(list, newPk);", "function v29LocalMovePhoto(id, fromPk, toPk, item){", "function v29PkLive(pk){",
               "function v29EnsureDateEntries(ds){", "fs.where('date', '==', String(ds))", "function v29SetSalesDate(ds){",
               "function v29UndoNow(){", "salesDate: v29SalesDate(),", "id=\"v29BackToday\"", "id=\"v29Hint\"",
               ".v29-editbox{", ".v29-ebar{", ".v29-simwarn{", ".kkcal-bar.v29-past{", ".toast.v29-act{",
           ]) and "__setNet" not in src and "window.__v29" not in src and "seori_preview" not in src, "")
        ok("★ 라이브 v29 — v28 저장공간 정리 · v27 재연결 알약·배너 · v26 카톡 인라인·📅 미니 달력 · v25 CS 확인 보드 · v24 원클릭전송 마커 유지",
           all(s in src for s in ["function gcLocalStorage(mode, probeK, probeV){", "function lsBootRecover(){", "function netReconnect(){",
                                  "function netAutoReconnect(){", "function netPullFromServer(){", 'id="btnNet"', 'id="netBar"',
                                  "function kk26CandsOf(", "function kkcalBuild(", 'id="csBoard"', "var CS_COL = 'cs_items';",
                                  "setTimeout(step, 650)", 'data-act="photo-download"']))

        opened = unlock(page)
        ok("운영 비밀번호 1515 로 열린다 (읽기만 — 데이터를 바꾸는 버튼은 누르지 않음)", opened,
           page.text_content("#pinMsg") if not opened else "")
        if opened:
            live = wait_until(lambda: page.evaluate(NET_JS)["pillText"] == "실시간", 30000, 300)
            rows_ok = wait_until(lambda: (lambda x: x if (x["rows"] == len(prod_today) and (x["rows"] == 0 or x["rowsSum"] > 0)) else None)(page.evaluate(NET_JS)), 25000, 300)
            m = page.evaluate(NET_JS)
            st["prod_live_rows"] = m["rows"]; st["prod_live_rowsSum"] = m["rowsSum"]
            ok("★ 390 라이브 ?v=29 — [🔄 ● 실시간] · 배너 숨김 · data-ver=v29 · 오늘 %d줄(서버 %d건) · 합계 %s · 넘침 0"
               % (m["rows"], len(prod_today), "{:,}원".format(m["rowsSum"])),
               live and m["pillText"] == "실시간" and m["barHidden"] and m["ver"] == "v29" and not m["docOverflowX"]
               and bool(rows_ok) and (m["rows"] == 0 or m["rowsSum"] > 0) and "net-" not in m["bodyCls"] and m["title"] == "오늘 판매 입력",
               (m["pillText"], m["ver"], m["rows"], m["rowsSum"], m["title"], len(prod_today)))
            ok("★ 390 운영 1번 탭 — 과거 날짜 배지 숨김 · 클릭 편집 없음(읽기만)", m["barCls"] == "kkcal-bar" and m["h2"] == "오늘 등록 내역", (m["barCls"], m["h2"]))
            p1 = os.path.join(PREVIEW, "live_v29_390_prod_tab1.png")
            page.screenshot(path=p1); print("SHOT", p1)

            # 1번 탭 📅 달력 → 지난 날짜(서버 entries 있는 가장 최근 과거 날짜) 선택 (읽기 전용)
            if past_date:
                page.click("#kkcalToggle1")
                page.wait_for_timeout(350)
                pd_y, pd_m, pd_d = [int(x) for x in past_date.split("-")]
                cur_ym = page.evaluate("() => { const t = document.querySelector('#kkcal1 .kkcal-title, #kkcal1 .kk-h, #kkcal1'); return (document.querySelector('#kkcal1').textContent || '').slice(0, 60); }")
                # 달력이 다른 달이면 ◀ 로 이동
                for _ in range(3):
                    has_cell = page.locator(f'#kkcal1 [data-kkcal="{past_date}"]').count() > 0
                    if has_cell:
                        break
                    prev = page.locator("#kkcal1 [data-kknav='-1']")
                    if prev.count() == 0:
                        break
                    prev.click()
                    page.wait_for_timeout(250)
                cell = page.locator(f'#kkcal1 [data-kkcal="{past_date}"]')
                ok("라이브 1번 탭 📅 달력에 지난 날짜 %s 칸 있음" % past_date, cell.count() == 1, cur_ym)
                if cell.count() == 1:
                    ctext = cell.inner_text()
                    ok("라이브 달력 지난 날짜 칸에 '%d건' (서버 entries %d건)" % (len(past_e), len(past_e)), f"{len(past_e)}건" in ctext, ctext)
                    cell.click()
                    page.wait_for_timeout(700)
                    mp = page.evaluate(NET_JS)
                    wd = "일월화수목금토"[(datetime.date(pd_y, pd_m, pd_d).weekday() + 1) % 7]
                    ok("★ 390 운영 1번 탭 과거 날짜 — 2번 탭으로 이동하지 않고 1번 탭 유지 · 과거 날짜 배지(.v29-past) · '⚠️ %d월 %d일 (%s) 등록 내역 수정 중' · [오늘로 ↩] · 다음 순번"
                       % (pd_m, pd_d, wd),
                       mp["curTab"] == "input" and mp["cal1Hidden"] and "v29-past" in mp["barCls"]
                       and "등록 내역 수정 중" in mp["title"] and ("%d월 %d일" % (pd_m, pd_d)) in mp["title"]
                       and page.locator("#v29BackToday").is_visible(),
                       (mp["curTab"], mp["cal1Hidden"], mp["barCls"], mp["title"]))
                    ok("★ 390 운영 과거 날짜 — 그날 %d줄(서버 %d건) · 제목 '%d/%d (%s) 등록 내역' · 2번 탭 날짜도 %s"
                       % (len(past_e), len(past_e), pd_m, pd_d, wd, past_date),
                       mp["rows"] == len(past_e) and mp["h2"].startswith("%d/%d (%s)" % (pd_m, pd_d, wd))
                       and mp["stmtDate"] == past_date and (mp["inpNo"].isdigit() and int(mp["inpNo"]) == max(int((before[k] or {}).get("no") or 0) for k in past_e) + 1),
                       (mp["rows"], len(past_e), mp["h2"], mp["stmtDate"], mp["inpNo"]))
                    ok("★ 390 운영 과거 날짜 — 과거 날짜 자동 저장 안내 · [v29] 서버 entries 확인 로그",
                       "자동 저장" in page.evaluate("() => document.getElementById('v29PastNote').textContent")
                       and any("[v29] 과거 날짜 entries 서버 확인" in x for x in logs),
                       (page.evaluate("() => document.getElementById('v29PastNote').textContent")[:60], [x for x in logs if "[v29]" in x][:4]))
                    ok("390 운영 과거 날짜 — 가로 넘침 0 · 잘림 0", not mp["overflow"] and not mp["clipped"], (mp["overflow"], mp["clipped"]))
                    p2 = os.path.join(PREVIEW, "live_v29_390_prod_past.png")
                    page.screenshot(path=p2); print("SHOT", p2)

                    # 2번 탭 개인정산서 — 과거 날짜(서버 entries 있는 날)의 카드로 인라인 편집 칸·경고 확인 (읽기만)
                    tab(page, "statement", 1000)
                    wait_until(lambda: page.evaluate(NET_JS)["cards"] > 0, 20000, 300)
                    ms = page.evaluate(NET_JS)
                    st["prod_live_cards"] = ms["cards"]; st["prod_live_simwarn"] = ms["simWarn"]; st["prod_live_editBtns"] = ms["editBtns"]
                    ok("★ 390 라이브 2번 탭 (%s) — 카드 %d장 · 안내 한 줄 · 클릭 편집 칸 %d개(이름·틱톡·순번·금액) · 비슷한 이름 경고 %d장 · 실시간"
                       % (past_date, ms["cards"], ms["editBtns"], ms["simWarn"]),
                       ms["cards"] > 0 and ("자동 저장" in ms["hint"]) and ("복구" in ms["hint"]) and ms["editBtns"] >= ms["cards"] * 2 and ms["pillText"] == "실시간",
                       (ms["cards"], ms["editBtns"], ms["hint"][:60], ms["pillText"]))
                    ok("390 운영 2번 탭 — 가로 넘침 0 · 잘림 0", not ms["overflow"] and not ms["clipped"], (ms["overflow"], ms["clipped"]))
                    p3 = os.path.join(PREVIEW, "live_v29_390_prod_tab2.png")
                    page.screenshot(path=p3); print("SHOT", p3)
                    page.evaluate("() => window.scrollTo(0, 0)")
                    page.wait_for_timeout(150)
                    p3b = os.path.join(PREVIEW, "live_v29_390_prod_tab2_top.png")
                    page.screenshot(path=p3b); print("SHOT", p3b)
                    tab(page, "input", 600)
                    page.click("#v29BackToday")
                    page.wait_for_timeout(600)
                    mb = page.evaluate(NET_JS)
                    ok("★ 390 운영 [오늘로 ↩] → '오늘 등록 내역' · %d줄(서버 %d건) · 배지 사라짐 · 2번 탭 날짜 오늘" % (mb["rows"], len(prod_today)),
                       mb["h2"] == "오늘 등록 내역" and mb["rows"] == len(prod_today) and "v29-past" not in mb["barCls"] and mb["stmtDate"] == TODAY,
                       (mb["h2"], mb["rows"], len(prod_today), mb["barCls"], mb["stmtDate"]))
            # 오늘 2번 탭 (운영 오늘 entries 가 있으면 카드, 없으면 빈 안내)
            tab(page, "statement", 900)
            page.wait_for_timeout(400)
            mt = page.evaluate(NET_JS)
            if prod_today:
                ok("★ 390 운영 오늘 2번 탭 — 카드 %d장 · 실시간" % mt["cards"], mt["cards"] > 0 and mt["pillText"] == "실시간", (mt["cards"], mt["pillText"]))
            else:
                empty_txt = page.evaluate("() => (document.querySelector('#stmtList .empty') || {}).textContent || ''")
                ok("★ 390 운영 오늘 2번 탭 — 오늘 entries 아직 0건 → 빈 안내 · 실시간 · 오류 0",
                   mt["cards"] == 0 and ("판매 내역이 없어요" in empty_txt) and mt["pillText"] == "실시간", (mt["cards"], empty_txt[:60]))
            ok("390 운영 콘솔 오류 0", not [e for e in errs if clean_err(e)], errs[:4])
        ctx.close()

        # ══════════ 2. 라이브 ?v=29 320×568 ══════════
        errs3 = []
        ctx3 = b.new_context(viewport={"width": 320, "height": 568}, device_scale_factor=2,
                             locale="ko-KR", timezone_id="Asia/Seoul", service_workers="block")
        p3p = ctx3.new_page()
        p3p.route("**/*", guard)
        p3p.on("console", lambda m: on_console(m, errs3, logs))
        p3p.on("pageerror", lambda e: errs3.append("pageerror: " + str(e)))
        p3p.goto(URL + "?v=29&livecheck=" + str(int(time.time())), wait_until="load", timeout=60000)
        p3p.wait_for_timeout(1200)
        ok("320 라이브 ?v=29 비밀번호 1515 로 열림", unlock(p3p))
        live3 = wait_until(lambda: p3p.evaluate(NET_JS)["pillText"] == "실시간", 30000, 300)
        wait_until(lambda: (lambda x: x if x["rows"] == len(prod_today) else None)(p3p.evaluate(NET_JS)), 25000, 300)
        m4 = p3p.evaluate(NET_JS)
        ok("★ 320×568 라이브 — 실시간 · 가로 넘침 0 · 오늘 %d줄(서버 %d건) · 과거 날짜 배지 숨김" % (m4["rows"], len(prod_today)),
           live3 and not m4["docOverflowX"] and m4["rows"] == len(prod_today) and "v29-past" not in m4["barCls"],
           (m4["pillText"], m4["docOverflowX"], m4["rows"], m4["barCls"]))
        q1 = os.path.join(PREVIEW, "live_v29_320_prod.png")
        p3p.screenshot(path=q1); print("SHOT", q1)
        # 지난 날짜(서버 entries 있는 날)를 1번 탭 달력에서 골라 320 좁은 폰에서 과거 날짜 배지·줄 확인
        if past_date:
            p3p.click("#kkcalToggle1")
            p3p.wait_for_timeout(350)
            for _ in range(3):
                if p3p.locator(f'#kkcal1 [data-kkcal="{past_date}"]').count() > 0:
                    break
                prev = p3p.locator("#kkcal1 [data-kknav='-1']")
                if prev.count() == 0:
                    break
                prev.click()
                p3p.wait_for_timeout(250)
            if p3p.locator(f'#kkcal1 [data-kkcal="{past_date}"]').count() == 1:
                p3p.locator(f'#kkcal1 [data-kkcal="{past_date}"]').click()
                p3p.wait_for_timeout(700)
                mp = p3p.evaluate(NET_JS)
                ok("★ 320×568 라이브 1번 탭 과거 날짜(%s) — 과거 날짜 배지 · %d줄 · 가로 넘침 0 · 잘림 0" % (past_date, mp["rows"]),
                   "v29-past" in mp["barCls"] and mp["curTab"] == "input" and mp["rows"] == len(past_e)
                   and not mp["docOverflowX"] and not mp["overflow"] and not mp["clipped"],
                   (mp["barCls"], mp["curTab"], mp["rows"], len(past_e), mp["overflow"], mp["clipped"]))
                q2 = os.path.join(PREVIEW, "live_v29_320_prod_past.png")
                p3p.screenshot(path=q2); print("SHOT", q2)
                tab(p3p, "statement", 1000)
                wait_until(lambda: p3p.evaluate(NET_JS)["cards"] > 0, 20000, 300)
                m5 = p3p.evaluate(NET_JS)
                ok("★ 320×568 라이브 2번 탭 — 카드 %d장 · 클릭 편집 칸 %d개 · 가로 넘침 0 · 잘림 0" % (m5["cards"], m5["editBtns"]),
                   m5["cards"] > 0 and m5["editBtns"] >= m5["cards"] * 2 and not m5["overflow"] and not m5["clipped"],
                   (m5["cards"], m5["editBtns"], m5["overflow"], m5["clipped"]))
                p4 = os.path.join(PREVIEW, "live_v29_320_prod_tab2.png")
                p3p.screenshot(path=p4); print("SHOT", p4)
        ok("320 라이브 콘솔 오류 0", not [e for e in errs3 if clean_err(e)], errs3[:4])
        ctx3.close()

        # ══════════ 3. 운영 무변경 확인 ══════════
        after = snapshot_prod(b, key) if key else {}
        st["prod_after_n"] = len(after)
        added = sorted(set(after) - set(before))
        removed = sorted(set(before) - set(after))
        changed = sorted(k for k in before if k in after and json.dumps(before[k], sort_keys=True, default=str) != json.dumps(after[k], sort_keys=True, default=str))
        st["added"] = added[:10]; st["removed"] = removed[:10]; st["changed"] = changed[:10]
        non_entry_added = [k for k in added if not k.startswith("entries|")]
        non_entry_removed = [k for k in removed if not k.startswith("entries|")]
        ok("★ 운영 shops/seori — 검사로 추가·삭제된 비-entries 문서 0건 (cs_items 포함 · entries 는 동시 실사용 변동만 가능)",
           not non_entry_added and not non_entry_removed,
           {"added": non_entry_added[:6], "removed": non_entry_removed[:6], "entries_added": [k for k in added if k.startswith("entries|")][:4]})
        cs_changed = [k for k in changed if k.startswith("cs_items|")]
        ok("운영 shops/seori — cs_items 변경 0 · 앞뒤 지문 (다른 문서는 동시 실사용 변동만 가능)",
           not cs_changed, {"changed": changed[:6], "cs_changed": cs_changed[:6],
                            "md5_before": snap_md5(before), "md5_after": snap_md5(after)})

        def is_write_req(r):
            mth, u = (r.split(" ", 1) + [""])[:2]
            return (mth in ("PUT", "PATCH", "DELETE") or ":commit" in u or "/Write/" in u
                    or "/Write?" in u or ":batchWrite" in u)
        ok("★ 운영 Firestore 쓰기 요청 0건 — 검사 브라우저가 보낸 쓰기 요청·차단 모두 0",
           len(blocked) == 0 and not [r for r in requests_seen if is_write_req(r)],
           {"blocked": blocked[:5], "methods": sorted(set(r.split(" ")[0] for r in requests_seen))})
        b.close()

    json.dump({"results": results, "state": st, "blocked": blocked,
               "requests_seen": sorted(set(requests_seen))[:60], "v29_logs": logs[:30]},
              open(os.path.join(LOGS, "test_v29_live_result.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    bad = [r for r in results if not r[1]]
    print(f"\n=== {len(results) - len(bad)}/{len(results)} 통과 ===")
    if bad:
        print("실패:")
        for n, _, d in bad:
            print(" -", n, "—", str(d)[:400])
        raise SystemExit(1)


if __name__ == "__main__":
    main()
