#!/usr/bin/env python3
"""서리놀이터 v28 — 배포 주소 읽기 전용 검사 (🧹 localStorage 저장공간 자동 정리 · 기록 복구)

· 라이브 index.html · sw.js md5 = 로컬 파일 md5 (v28 그대로 서빙되는지)
· 라이브 sw.js 캐시 seori-sales-v28 · v28 마커 (gcLocalStorage · lsBootCheck · lsBootRecover ·
  lsPullAndRender · lsTodayEntryCount · lsEntryIsOld · lsIsProtectedKey · LS_MEM · LS_GC)
  · v27 재연결 알약·배너 · v26 카톡 인라인 · v25 CS 확인 보드 · v24 원클릭전송 마커 보존 · 검사용 훅 없음
· 운영 Firestore(dream-karrot-shop shops/seori) 쓰기 차단(Write/:commit/PATCH/DELETE 요청 abort)
  + 앞뒤 문서 스냅샷(운영 전체) 그대로인지 JS SDK 읽기 전용으로 확인 (쓰기 0)
· 390×844 라이브 ?v=28 — 비밀번호 1515 로 열어 읽기만:
    · 정상 저장공간: [🔄 ● 실시간] · [ls-gc] 복구 로그(오늘 entries 로컬 0건 → netPullFromServer → renderAll)
      · 1번 탭 오늘 N줄 · 합계 ≠ 0원 (0원 멈춤 없음) · 2번 탭 카드 N장 · 스크린샷
    · 5MB 꽉 찬 저장공간(다른 앱 filler + archives·옛 entries 찌꺼기): 부팅 자동 정리 → archives 정리 ·
      서버 오늘 entries 저장·렌더(오늘 N줄 · 합계) · 다른 앱 filler 그대로 · 스크린샷
· 320×568 라이브 ?v=28 — 실시간 · 넘침/잘림 0 → 스크린샷
· 콘솔 오류 0

실행:
  LD_LIBRARY_PATH=/workspace/.pwlibs/root/usr/lib/x86_64-linux-gnu:/workspace/.pwlibs/root/usr/lib \\
    python3 tests/test_v28_live_readonly.py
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
PREVIEW = os.path.join(ROOT, "_test", "v28_live")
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
    # set_offline·일시 오류로 브라우저가 남기는 자원 실패 로그는 제외 (그 밖의 오류는 0이어야 한다)
    return not any(x in str(e) for x in ("favicon", "Quota", "quota", "429", "ERR_INTERNET_DISCONNECTED",
                                          "ERR_NETWORK_CHANGED", "Failed to load resource: net::ERR",
                                          "Could not reach Cloud Firestore backend", "Failed to load resource: the server responded with a status of 400"))


def tab(page, name, wait=800):
    page.click(f".tabbar .tb[data-tab='{name}']")
    page.wait_for_timeout(wait)


def wait_log(page, logs, marker="복구 — 서버에서 다시 읽어", timeout=60000):
    """[ls-gc] 콘솔 로그가 들어올 때까지 — Playwright 이벤트를 펌프하려고 page.wait_for_timeout 을 섞는다"""
    end = time.time() + timeout / 1000
    while time.time() < end:
        if any(marker in x for x in logs):
            return True
        page.wait_for_timeout(400)
    return False


def on_console(m, errs, logs):
    txt = m.text or ""
    if "[ls-gc]" in txt:
        logs.append(txt)
    if m.type == "error" and "Quota" not in txt:
        errs.append(txt)


NET_JS = r"""
() => {
  const t = (el) => el ? (el.textContent || '').replace(/\s+/g, ' ').trim() : '';
  const de = document.documentElement;
  const keys = [];
  for (let i = 0; i < localStorage.length; i++) keys.push(localStorage.key(i));
  let all = 0; keys.forEach(k => all += k.length + (localStorage.getItem(k) || '').length);
  return {
    vw: innerWidth, docOverflowX: de.scrollWidth > de.clientWidth,
    ver: de.getAttribute('data-ver'),
    pillText: t(document.getElementById('netPillTx')), barHidden: document.getElementById('netBar').hidden,
    bodyCls: document.body.className,
    dateText: t(document.getElementById('topDate')), sumText: t(document.getElementById('topSum')),
    rows: document.querySelectorAll('#todayList .trow:not(.thead)').length,
    cards: document.querySelectorAll('#stmtList .stmt').length,
    toastOn: !!document.querySelector('#toast.on'),
    arch: keys.filter(k => k.indexOf('seori.archives.v1.') === 0).length,
    unus: keys.filter(k => k.indexOf('other_app_') === 0).length,
    entLocal: keys.filter(k => k.indexOf('seori.entry.v1.') === 0).length,
    lsAll: all,
    hasPin: keys.indexOf('seori.pin.v1') >= 0, hasPinOk: keys.indexOf('seori.pinok.v1') >= 0,
    hasUi: keys.indexOf('seori.ui_state.v1') >= 0,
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


def full_seed(pin_hash, guard):
    data = json.dumps({"pin": pin_hash, "today": TODAY}, ensure_ascii=False)
    return ("(function(){\n"
            f"  try {{ if (sessionStorage.getItem('{guard}')) return; sessionStorage.setItem('{guard}', '1'); }} catch (e) {{}}\n"
            "  try { localStorage.clear(); } catch (e) {}\n"
            f"  var S = {data};\n"
            "  localStorage.setItem('seori.pin.v1', S.pin);\n"
            "  localStorage.setItem('seori.pinok.v1', S.pin);\n"
            "  localStorage.setItem('seori.dev.v1', '1');\n"
            "  localStorage.setItem('seori.ui_state.v1', JSON.stringify({ v: 1, tab: 'input' }));\n"
            "  for (var a = 1; a <= 3; a++){ localStorage.setItem('seori.archives.v1.junk' + a, JSON.stringify({ id: 'junk' + a, name: '보관' + a, ids: [], at: 1, updatedAt: a, pad: new Array(40001).join('q') })); }\n"
            + FILL_EXACT +
            "})();")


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
        prod_sum = sum(int((before[k] or {}).get("price") or 0) for k in prod_today)
        st["prod_before_n"] = len(before)
        st["prod_today_entries"] = len(prod_today)
        st["prod_today_sum"] = prod_sum
        print("운영 오늘 entries:", len(prod_today), "합계:", prod_sum)
        ok("운영 오늘 entries 가 서버에 있음 (v28 복구 검사 대상)", len(prod_today) > 0, len(prod_today))

        # ══════════ 1. 라이브 ?v=28 390×844 — 정상 저장공간 (읽기 전용) ══════════
        ctx = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                            locale="ko-KR", timezone_id="Asia/Seoul", service_workers="block")
        page = ctx.new_page()
        page.route("**/*", guard)
        page.on("console", lambda m: on_console(m, errs, logs))
        page.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
        page.goto(URL + "?v=28&livecheck=" + str(int(time.time())), wait_until="load", timeout=60000)
        page.wait_for_timeout(1500)

        src = page.evaluate("""async () => {
            const r = await fetch('./index.html?livecheck=' + Date.now(), {cache: 'no-store'});
            return r.ok ? await r.text() : ('HTTP ' + r.status);
        }""") or ""
        sw_txt = page.evaluate("""async () => {
            const r = await fetch('./sw.js?livecheck=' + Date.now(), {cache: 'no-store'});
            return r.ok ? await r.text() : ('HTTP ' + r.status);
        }""") or ""
        ok("★ GitHub Pages index.html md5 = 로컬 index.html md5 (v28 그대로 서빙)",
           hashlib.md5(src.encode("utf-8")).hexdigest() == md5_local_index,
           {"live": hashlib.md5(src.encode("utf-8")).hexdigest(), "local": md5_local_index})
        ok("★ GitHub Pages sw.js md5 = 로컬 sw.js md5",
           hashlib.md5(sw_txt.encode("utf-8")).hexdigest() == md5_local_sw,
           {"live": hashlib.md5(sw_txt.encode("utf-8")).hexdigest(), "local": md5_local_sw})
        ok("라이브 sw.js 캐시 = seori-sales-v28 · 옛 v27~v14 캐시 없음 · 아이콘 ?v=14 ASSETS 유지",
           "const CACHE = 'seori-sales-v28';" in sw_txt
           and all(f"seori-sales-v{n}" not in sw_txt for n in range(14, 28))
           and all((f"'./{f}?v=14'") in sw_txt for f in
                   ["manifest.webmanifest", "icon-192.png", "icon-512.png", "icon-512-maskable.png", "icon-180.png"]),
           sw_txt[:300])
        ok("★ 라이브 index.html 이 v28 — data-ver · app-version · 주석 · 저장공간 자동 정리 JS 마커",
           all(s in src for s in [
               'data-ver="v28"', '<meta name="app-version" content="v28">', "서리놀이터 정산서 v28",
               "function gcLocalStorage(mode, probeK, probeV){", "function lsBootCheck(reason){",
               "function lsBootRecover(){", "function lsPullAndRender(){", "function lsTodayEntryCount(){",
               "function lsEntryIsOld(date){", "function lsIsProtectedKey(k){", "function lsAllKeys(){",
               "var LS_MEM = {};", "var LS_GC = {", "var LS_QUOTA_CHARS = 5242880;", "var LS_HIGH_ALL = 4200000;",
               "lsBootCheck('init');", "lsBootCheck('boot');", "lsBootCheck('reconnect');", "lsBootRecover();",
               "gcLocalStorage('safe')", "gcLocalStorage('hard', k, v)", "netPullFromServer()",
               "k.indexOf(K.archives) !== 0", "k.indexOf('seori.photo_items') !== 0 && k.indexOf('seori.photos.cache') !== 0",
           ]) and "__setNet" not in src and "window.__v28" not in src and "seori_preview" not in src, "")
        ok("★ 라이브 v28 — v27 재연결 알약·배너 · v26 카톡 인라인·후보 칩·📅 미니 달력 · v25 CS 확인 보드 · v24 원클릭전송 마커 유지",
           all(s in src for s in ["function netReconnect(){", "function netAutoReconnect(){", "function netPullFromServer(){",
                                  "function netClearCaches(){", 'id="btnNet"', 'id="netBar"',
                                  "function kk26CandsOf(", "function kkcalBuild(", 'id="csBoard"', "var CS_COL = 'cs_items';",
                                  "setTimeout(step, 650)", 'data-act="photo-download"']))

        opened = unlock(page)
        ok("운영 비밀번호 1515 로 열린다 (읽기만 — 데이터를 바꾸는 버튼은 누르지 않음)", opened,
           page.text_content("#pinMsg") if not opened else "")
        if opened:
            live = wait_until(lambda: page.evaluate(NET_JS)["pillText"] == "실시간", 30000, 300)
            m = page.evaluate(NET_JS)
            ok("★ 390 라이브 ?v=28 — [🔄 ● 실시간] · 배너 숨김 · data-ver=v28 · 넘침 0",
               live and m["pillText"] == "실시간" and m["barHidden"] and m["ver"] == "v28" and not m["docOverflowX"]
               and "net-" not in m["bodyCls"], (m["pillText"], m["ver"], m["bodyCls"]))
            # 서버 강제 복구: 오늘 entries 가 로컬 0건이던 기기에 서버 데이터를 채워 렌더링
            rows_ok = wait_until(lambda: (lambda x: x if x["rows"] > 0 and x["sumText"] != "0원" else None)(page.evaluate(NET_JS)), 25000, 300)
            m2 = page.evaluate(NET_JS)
            st["prod_live_rows"] = m2["rows"]; st["prod_live_sum"] = m2["sumText"]; st["prod_live_cards"] = 0
            ok("★ 390 운영 — 오늘 entries 로컬 0건 → 서버 강제 복구(netPullFromServer → renderAll): 오늘 %d줄(서버 %d건) · 합계 %s (0원 멈춤 없음)"
               % (m2["rows"], len(prod_today), m2["sumText"]),
               bool(rows_ok) and m2["rows"] >= max(1, len(prod_today) - 5) and m2["entLocal"] >= 1,
               (m2["rows"], len(prod_today), m2["sumText"], m2["entLocal"]))
            ok("★ 390 운영 — [ls-gc] 복구 로그에 '서버에서 다시 읽어 오늘 entries' 기록",
               wait_log(page, logs),
               [x for x in logs if "[ls-gc]" in x][:5])
            p1 = os.path.join(PREVIEW, "live_v28_390_prod_recovered.png")
            page.screenshot(path=p1); print("SHOT", p1)
            tab(page, "statement", 900)
            wait_until(lambda: page.evaluate(NET_JS)["cards"] > 0, 20000, 300)
            page.wait_for_timeout(200)
            s2 = page.evaluate(NET_JS)
            st["prod_live_cards"] = s2["cards"]
            ok("★ 390 라이브 2번 탭 — 운영 오늘 정산서 카드 %d장 · 알약 실시간" % s2["cards"],
               s2["cards"] > 0 and s2["pillText"] == "실시간", (s2["cards"], s2["pillText"]))
            tab(page, "input", 400)
            ok("390 운영 콘솔 오류 0", not [e for e in errs if clean_err(e)], errs[:4])
        ctx.close()

        # ══════════ 2. 라이브 ?v=28 390×844 — 5MB 꽉 찬 저장공간 (읽기 전용) ══════════
        errs2, logs2 = [], []
        ctx2 = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                             locale="ko-KR", timezone_id="Asia/Seoul", service_workers="block")
        if key:
            ctx2.add_init_script(full_seed(before.get("config|auth", {}).get("pinHash", ""), "__v28live_full"))
        page2 = ctx2.new_page()
        page2.route("**/*", guard)
        page2.on("console", lambda m: on_console(m, errs2, logs2))
        page2.on("pageerror", lambda e: errs2.append("pageerror: " + str(e)))
        page2.goto(URL + "?v=28&livecheck=" + str(int(time.time())), wait_until="load", timeout=60000)
        page2.wait_for_timeout(1500)
        opened2 = unlock(page2)
        ok("꽉 찬 저장공간 라이브 ?v=28 — 비밀번호 1515 로 열림(로컬 해시)", opened2)
        if opened2:
            live2 = wait_until(lambda: page2.evaluate(NET_JS)["pillText"] == "실시간", 30000, 300)
            rows2 = wait_until(lambda: (lambda x: x if x["rows"] > 0 and x["sumText"] != "0원" else None)(page2.evaluate(NET_JS)), 25000, 300)
            wait_log(page2, logs2)
            m3 = page2.evaluate(NET_JS)
            ok("★ 390 운영(5MB 꽉 참) — 부팅 자동 정리로 archives 찌꺼기 삭제 · 다른 앱 filler 유지 · [ls-gc] init·복구 로그",
               live2 and m3["arch"] == 0 and m3["unus"] >= 30 and any("[ls-gc] init" in x for x in logs2)
               and any("복구 — 서버에서 다시 읽어" in x for x in logs2),
               (m3["arch"], m3["unus"], [x for x in logs2 if "[ls-gc]" in x][:5]))
            ok("★ 390 운영(5MB 꽉 참) — 자동 정리 뒤 서버 오늘 entries 저장·렌더: 오늘 %d줄(서버 %d건) · 합계 %s · 보호 키 유지"
               % (m3["rows"], len(prod_today), m3["sumText"]),
               bool(rows2) and m3["rows"] >= max(1, len(prod_today) - 5) and m3["hasPin"] and m3["hasPinOk"] and m3["hasUi"],
               (m3["rows"], len(prod_today), m3["sumText"], m3["hasPin"], m3["hasPinOk"], m3["hasUi"]))
            p2 = os.path.join(PREVIEW, "live_v28_390_prod_fullgc.png")
            page2.screenshot(path=p2); print("SHOT", p2)
            ok("390 운영(꽉 참) 콘솔 오류 0", not [e for e in errs2 if clean_err(e)], errs2[:4])
        ctx2.close()

        # ══════════ 3. 라이브 ?v=28 320×568 — 읽기 전용 ══════════
        errs3 = []
        ctx3 = b.new_context(viewport={"width": 320, "height": 568}, device_scale_factor=2,
                             locale="ko-KR", timezone_id="Asia/Seoul", service_workers="block")
        p3p = ctx3.new_page()
        p3p.route("**/*", guard)
        p3p.on("console", lambda m: on_console(m, errs3, logs))
        p3p.on("pageerror", lambda e: errs3.append("pageerror: " + str(e)))
        p3p.goto(URL + "?v=28&livecheck=" + str(int(time.time())), wait_until="load", timeout=60000)
        p3p.wait_for_timeout(1200)
        ok("320 라이브 ?v=28 비밀번호 1515 로 열림", unlock(p3p))
        live3 = wait_until(lambda: p3p.evaluate(NET_JS)["pillText"] == "실시간", 30000, 300)
        wait_until(lambda: p3p.evaluate(NET_JS)["rows"] > 0, 25000, 300)
        m4 = p3p.evaluate(NET_JS)
        ok("★ 320×568 라이브 — 실시간 · 가로 넘침 0 · 오늘 %d줄" % m4["rows"],
           live3 and not m4["docOverflowX"] and m4["rows"] > 0, (m4["pillText"], m4["docOverflowX"], m4["rows"]))
        q1 = os.path.join(PREVIEW, "live_v28_320_prod.png")
        p3p.screenshot(path=q1); print("SHOT", q1)
        ok("320 라이브 콘솔 오류 0", not [e for e in errs3 if clean_err(e)], errs3[:4])
        ctx3.close()

        # ══════════ 4. 운영 무변경 확인 ══════════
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
               "requests_seen": sorted(set(requests_seen))[:60],
               "ls_gc_logs": logs[:20] + logs2[:20]},
              open(os.path.join(LOGS, "test_v28_live_result.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    bad = [r for r in results if not r[1]]
    print(f"\n=== {len(results) - len(bad)}/{len(results)} 통과 ===")
    if bad:
        print("실패:")
        for n, _, d in bad:
            print(" -", n, "—", str(d)[:400])
        raise SystemExit(1)


if __name__ == "__main__":
    main()
