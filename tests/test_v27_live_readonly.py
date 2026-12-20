#!/usr/bin/env python3
"""서리놀이터 v27 — 배포 주소 읽기 전용 검사 (🔄 서버 재연결·새로고침 알약 + 끊김 배너)

· 라이브 index.html · sw.js md5 = 로컬 파일 md5 (v27 그대로 서빙되는지)
· 라이브 sw.js 캐시 seori-sales-v27 · v27 마커 (알약 · 배너 · netReconnect · netAutoReconnect · getDocsFromServer)
  · v26 카톡 인라인 · v25 CS 확인 보드 · v24 원클릭전송 마커 보존 · 검사용 훅(__t · __setNet) 없음
· 운영 Firestore(dream-karrot-shop shops/seori) 쓰기 차단(Write/:commit/PATCH/DELETE 요청 abort)
  + 앞뒤 문서 스냅샷(운영 전체, cs_items 포함) 그대로인지 JS SDK 읽기 전용으로 확인 (쓰기 0)
· 390×844 라이브 ?v=27 — 비밀번호 1515 로 열어 읽기만:
    [🔄 ● 실시간] 알약(헤더 날짜 옆 · 매출 버튼 왼쪽 · 초록) · 배너 숨김
    · 오프라인(set_offline) → [🔄 ● 끊김] + 노란 배너 `⚠️ 끊김 → 🔄 누르면 바로 복구` → 스크린샷
    · 온라인 복귀 → [🔄 ● 실시간]
    · 알약 탭(지연 1.2초로 연결 중… 포착) → [🔄 ● 연결 중…] + `🔄 서버에서 다시 불러오는 중…` → 스크린샷
      → 성공 → [🔄 ● 실시간] · 배너 숨김 · 데이터 그대로(읽기만) → 스크린샷
· 320×568 라이브 ?v=27 — 실시간 · 끊김 배너 넘침/잘림 0 → 스크린샷
· 콘솔 오류 0

실행:
  LD_LIBRARY_PATH=/workspace/.pwlibs/root/usr/lib/x86_64-linux-gnu:/workspace/.pwlibs/root/usr/lib \\
    python3 tests/test_v27_live_readonly.py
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
PREVIEW = os.path.join(ROOT, "_test", "v27_live")
LOGS = os.path.join(ROOT, "tests", "logs")
COLS = ["entries", "regulars", "addrs", "addrdb", "hiddenCards", "archives", "photo_items", "ai_send_queue", "ai_cs_board", "cs_items"]
results = []
os.makedirs(PREVIEW, exist_ok=True)
os.makedirs(LOGS, exist_ok=True)

KST = datetime.timezone(datetime.timedelta(hours=9))
TODAY = datetime.datetime.now(KST).strftime("%Y-%m-%d")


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
    # set_offline(True) 로 일부러 끊은 동안 브라우저가 남기는 자원 실패 로그는 제외 (그 밖의 오류는 0이어야 한다)
    return not any(x in str(e) for x in ("favicon", "Quota", "quota", "429", "ERR_INTERNET_DISCONNECTED",
                                          "ERR_NETWORK_CHANGED", "Failed to load resource: net::ERR",
                                          "Could not reach Cloud Firestore backend"))


def tab(page, name, wait=800):
    page.click(f".tabbar .tb[data-tab='{name}']")
    page.wait_for_timeout(wait)


NET_JS = r"""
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
    if (b.width > 0 && (b.right > vw + 0.5 || b.left < -0.5)) overflow.push(el.tagName + '.' + String(el.className || '').slice(0, 30));
  });
  const clipped = [];
  document.querySelectorAll('header.top *, .netbar *').forEach((el) => {
    if (!vis(el) || el.children.length) return;
    const cs = getComputedStyle(el);
    if ((el.textContent || '').trim() && (cs.overflowX === 'hidden' || cs.overflowX === 'clip' || cs.textOverflow === 'ellipsis')
        && el.scrollWidth > el.clientWidth + 1) clipped.push(String(el.className || el.tagName).slice(0, 24));
  });
  const hdr = document.querySelector('header.top');
  const brand = document.querySelector('header.top .brand');
  const pill = document.getElementById('btnNet'), tx = document.getElementById('netPillTx');
  const ic = pill ? pill.querySelector('.netpill-ic') : null;
  const bar = document.getElementById('netBar');
  const sum = document.querySelector('.top-sum'), date = document.getElementById('topDate');
  const hr = hdr.getBoundingClientRect(), pr = pill.getBoundingClientRect(), mr = document.querySelector('.brand-meta').getBoundingClientRect();
  const sr = sum.getBoundingClientRect(), dr = date.getBoundingClientRect();
  const br = (bar && !bar.hidden) ? bar.getBoundingClientRect() : null;
  return {
    vw, docOverflowX: de.scrollWidth > de.clientWidth, overflow: overflow.slice(0, 8), clipped: clipped.slice(0, 8),
    pillText: t(tx), ariaBusy: pill.getAttribute('aria-busy'), pillBg: getComputedStyle(pill).backgroundColor,
    spin: ic ? getComputedStyle(ic).animationName : '', bodyCls: document.body.className,
    pill: rect(pill), pillInHeader: pr.top >= hr.top - 0.5 && pr.bottom <= hr.bottom + 0.5,
    pillRightOfDate: pr.left >= dr.right - 0.5, pillLeftOfSum: pr.right <= sr.left + 0.5,
    metaOneRow: Math.abs((pr.top + pr.height / 2) - (mr.top + mr.height / 2)) < 1.5,
    brandOverlapsSum: brand.getBoundingClientRect().right > sr.left + 0.5,
    barHidden: bar.hidden, barText: t(document.getElementById('netBarTx')),
    bar: br ? { x: px(br.x), y: px(br.y), w: px(br.width), h: px(br.height), bottom: px(br.bottom) } : null,
    barBelowHeader: br ? (br.y >= hr.bottom - 1 && br.y - hr.bottom < 14) : null,
    offHidden: document.getElementById('offBar').hidden,
    toastText: t(document.querySelector('#toast')), toastOn: !!document.querySelector('#toast.on'),
    dateText: t(date), sumText: t(document.getElementById('topSum')),
    cards: document.querySelectorAll('#stmtList .stmt').length,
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
        snap = pg.evaluate(SDK_SNAPSHOT_JS, [COLS, ["dayclose", "auth", "shopinfo", "prices", "reghidden"]])
        return snap
    finally:
        ctx.close()


def snap_md5(snap):
    return hashlib.md5(json.dumps(snap, sort_keys=True, ensure_ascii=False, default=str).encode("utf-8")).hexdigest()


def main():
    errs, blocked, requests_seen = [], [], []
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
        st["prod_before_n"] = len(before)
        st["prod_cs_items_before"] = sorted(k for k in before if k.startswith("cs_items|"))

        # ══════════ 1. 라이브 ?v=27 390×844 — 읽기 전용 ══════════
        ctx = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                            locale="ko-KR", timezone_id="Asia/Seoul", service_workers="block")
        page = ctx.new_page()
        page.route("**/*", guard)
        page.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
        page.goto(URL + "?v=27&livecheck=" + str(int(time.time())), wait_until="load", timeout=60000)
        page.wait_for_timeout(1500)

        src = page.evaluate("""async () => {
            const r = await fetch('./index.html?livecheck=' + Date.now(), {cache: 'no-store'});
            return r.ok ? await r.text() : ('HTTP ' + r.status);
        }""") or ""
        sw_txt = page.evaluate("""async () => {
            const r = await fetch('./sw.js?livecheck=' + Date.now(), {cache: 'no-store'});
            return r.ok ? await r.text() : ('HTTP ' + r.status);
        }""") or ""
        ok("★ GitHub Pages index.html md5 = 로컬 index.html md5 (v27 그대로 서빙)",
           hashlib.md5(src.encode("utf-8")).hexdigest() == md5_local_index,
           {"live": hashlib.md5(src.encode("utf-8")).hexdigest(), "local": md5_local_index})
        ok("★ GitHub Pages sw.js md5 = 로컬 sw.js md5",
           hashlib.md5(sw_txt.encode("utf-8")).hexdigest() == md5_local_sw,
           {"live": hashlib.md5(sw_txt.encode("utf-8")).hexdigest(), "local": md5_local_sw})
        ok("라이브 sw.js 캐시 = seori-sales-v27 · 옛 v26~v14 캐시 없음 · 아이콘 ?v=14 ASSETS 유지",
           "const CACHE = 'seori-sales-v27';" in sw_txt
           and all(f"seori-sales-v{n}" not in sw_txt for n in range(14, 27))
           and all((f"'./{f}?v=14'") in sw_txt for f in
                   ["manifest.webmanifest", "icon-192.png", "icon-512.png", "icon-512-maskable.png", "icon-180.png"]),
           sw_txt[:300])
        ok("★ 라이브 index.html 이 v27 — data-ver · app-version · 주석 · 알약·배너 CSS/JS 마커",
           all(s in src for s in [
               'data-ver="v27"', '<meta name="app-version" content="v27">', "서리놀이터 정산서 v27",
               ".netpill{", ".netpill-dot{width:6.5px;height:6.5px;border-radius:50%;background:#1E9A63;",
               "@keyframes netspin{to{transform:rotate(360deg);}}", "body.net-off .netpill{background:var(--gold-soft);",
               ".netbar[hidden]{display:none;}", ".offbar{display:none;}",
               "function netState(){", "function netPaint(){", "function netReconnect(){", "function netAutoReconnect(){",
               "function netPullFromServer(){", "function netClearCaches(){", "var NET_MS = 60000;",
               "fs.getDocsFromServer(fs.query(col))",
               'id="btnNet"', 'id="netPillTx">실시간</span>', 'id="netBar"', 'id="netBarTx">⚠️ 끊김 → 🔄 누르면 바로 복구</span>',
           ]) and "__setNet" not in src and "window.__t" not in src and "seori_preview" not in src, "")
        ok("★ 라이브 v27 — v26 카톡 인라인·후보 칩·📅 미니 달력 · v25 CS 확인 보드 · v24 원클릭전송 마커 유지",
           all(s in src for s in ["function kk26CandsOf(", "function kk26FieldHtml(", "function kkcalBuild(",
                                  'id="csBoard"', "var CS_COL = 'cs_items';", "function csWatch()",
                                  "setTimeout(step, 650)", 'data-act="photo-download"', "var AI_COL = 'ai_send_queue';"])
           and "+ collageBtnHtml(g, n)" not in src, "")

        opened = unlock(page)
        ok("운영 비밀번호 1515 로 열린다 (읽기만 — 데이터를 바꾸는 버튼은 누르지 않음)", opened,
           page.text_content("#pinMsg") if not opened else "")
        if opened:
            live = wait_until(lambda: page.evaluate(NET_JS)["pillText"] == "실시간", 30000, 300)
            m = page.evaluate(NET_JS)
            ok("★ 390 라이브 ?v=27 — 헤더 날짜 옆 [🔄 ● 실시간](초록) · 배너 숨김 · 헤더 안·날짜 오른쪽·매출 버튼 왼쪽·같은 줄 · #offBar 숨김",
               live and m["pillText"] == "실시간" and m["ariaBusy"] is None and m["barHidden"]
               and m["pillInHeader"] and m["pillRightOfDate"] and m["pillLeftOfSum"] and m["metaOneRow"]
               and not m["brandOverlapsSum"] and m["pillBg"] == "rgb(227, 241, 231)" and "net-" not in m["bodyCls"]
               and m["offHidden"] and not m["overflow"] and not m["clipped"] and not m["docOverflowX"],
               (m["pillText"], m["pill"], m["pillBg"], m["bodyCls"], m["overflow"], m["clipped"]))
            p1 = os.path.join(PREVIEW, "live_v27_390_prod_live.png")
            page.screenshot(path=p1); print("SHOT", p1)
            st["prod_live_pill"] = m["pillText"]

            tab(page, "statement", 900)
            wait_until(lambda: page.evaluate(NET_JS)["cards"] > 0, 20000, 300)
            page.wait_for_timeout(200)
            s2 = page.evaluate(NET_JS)
            st["prod_cards"] = s2["cards"]
            ok("★ 390 라이브 2번 탭 — 운영 오늘 정산서 카드 %d장 · 알약 실시간 · 넘침/잘림 0" % s2["cards"],
               s2["cards"] > 0 and s2["pillText"] == "실시간" and not s2["overflow"] and not s2["clipped"] and not s2["docOverflowX"],
               (s2["cards"], s2["overflow"], s2["clipped"]))
            ok("390 운영 실시간 상태 콘솔 오류 0 (오프라인 끊김 시뮬레이션 전)", not [e for e in errs if clean_err(e)], errs[:4])
            page.evaluate("() => window.scrollTo(0, 0)")

            # ── 오프라인 → 끊김 알약 + 노란 배너 ──
            ctx.set_offline(True)
            off = wait_until(lambda: (lambda s: s if s["pillText"] == "끊김" and not s["barHidden"] else None)(page.evaluate(NET_JS)), 10000, 200)
            page.wait_for_timeout(350)        # 색 전환(transition .15s)이 끝난 뒤 색 확인
            s3 = page.evaluate(NET_JS)
            ok("★ 390 라이브 오프라인 → [🔄 ● 끊김](노란) + 배너 `⚠️ 끊김 → 🔄 누르면 바로 복구` (헤더 바로 아래) · body.net-off · 넘침/잘림 0",
               bool(off) and s3["barText"] == "⚠️ 끊김 → 🔄 누르면 바로 복구" and "net-off" in s3["bodyCls"]
               and s3["pillBg"] == "rgb(252, 241, 216)" and s3["barBelowHeader"] and s3["bar"] and s3["bar"]["h"] >= 39
               and s3["pillInHeader"] and not s3["overflow"] and not s3["clipped"],
               (s3["pillText"], s3["barText"], s3["pillBg"], s3["bar"], s3["barBelowHeader"]))
            p2 = os.path.join(PREVIEW, "live_v27_390_prod_offline.png")
            page.screenshot(path=p2); print("SHOT", p2)

            ctx.set_offline(False)
            back = wait_until(lambda: page.evaluate(NET_JS)["pillText"] == "실시간", 20000, 250)
            s4 = page.evaluate(NET_JS)
            ok("★ 390 라이브 온라인 복귀 → [🔄 ● 실시간] · 배너 숨김 · body.net-off 해제",
               back and s4["barHidden"] and "net-off" not in s4["bodyCls"], (s4["pillText"], s4["barHidden"], s4["bodyCls"]))
            page.wait_for_timeout(600)

            # ── 알약 탭(읽기 전용 재연결) — 지연으로 '연결 중…' 포착 ──
            cdp = ctx.new_cdp_session(page)
            try:
                cdp.send("Network.enable")
                cdp.send("Network.emulateNetworkConditions", {"offline": False, "latency": 1200,
                                                              "downloadThroughput": -1, "uploadThroughput": -1})
            except Exception:  # noqa: BLE001
                pass
            page.evaluate("() => document.getElementById('btnNet').click()")
            busy = wait_until(lambda: (lambda s: s if s["pillText"] == "연결 중…" else None)(page.evaluate(NET_JS)), 5000, 80)
            s5 = page.evaluate(NET_JS)
            ok("★ 390 라이브 알약 탭 → [🔄 ● 연결 중…] (aria-busy · 🔄 회전 · body.net-busy) + 배너 '🔄 서버에서 다시 불러오는 중…'",
               bool(busy) and s5["ariaBusy"] == "true" and s5["spin"] == "netspin" and "net-busy" in s5["bodyCls"]
               and not s5["barHidden"] and s5["barText"] == "🔄 서버에서 다시 불러오는 중…",
               (s5["pillText"], s5["ariaBusy"], s5["spin"], s5["barText"]))
            p3 = os.path.join(PREVIEW, "live_v27_390_prod_reconnecting.png")
            page.screenshot(path=p3); print("SHOT", p3)
            try:
                cdp.send("Network.emulateNetworkConditions", {"offline": False, "latency": 0,
                                                              "downloadThroughput": -1, "uploadThroughput": -1})
            except Exception:  # noqa: BLE001
                pass
            done = wait_until(lambda: (lambda s: s if s["pillText"] == "실시간" and s["barHidden"] else None)(page.evaluate(NET_JS)), 30000, 250)
            s6 = page.evaluate(NET_JS)
            ok("★ 390 라이브 알약 탭 성공 — [🔄 ● 실시간] · 배너 숨김 · aria-busy 해제 · 토스트 없음 · 카드 %d장 그대로(읽기만)" % s6["cards"],
               bool(done) and s6["ariaBusy"] is None and "net-" not in s6["bodyCls"] and not s6["toastOn"]
               and s6["cards"] == st["prod_cards"] and not s6["overflow"] and not s6["clipped"],
               (s6["pillText"], s6["ariaBusy"], s6["toastText"], s6["cards"]))
            p4 = os.path.join(PREVIEW, "live_v27_390_prod_after_reconnect.png")
            page.evaluate("() => window.scrollTo(0, 0)")
            page.wait_for_timeout(150)
            page.screenshot(path=p4); print("SHOT", p4)
            ok("390 운영 콘솔 오류 0 (set_offline 로 일부러 끊은 동안의 자원 실패 로그 제외)",
               not [e for e in errs if clean_err(e)], [e for e in errs if clean_err(e)][:5])
        ctx.close()

        # ══════════ 2. 라이브 ?v=27 320×568 — 읽기 전용 ══════════
        errs3 = []
        ctx3 = b.new_context(viewport={"width": 320, "height": 568}, device_scale_factor=2,
                             locale="ko-KR", timezone_id="Asia/Seoul", service_workers="block")
        p3p = ctx3.new_page()
        p3p.route("**/*", guard)
        p3p.on("console", lambda m: errs3.append(m.text) if m.type == "error" else None)
        p3p.on("pageerror", lambda e: errs3.append("pageerror: " + str(e)))
        p3p.goto(URL + "?v=27&livecheck=" + str(int(time.time())), wait_until="load", timeout=60000)
        p3p.wait_for_timeout(1200)
        ok("320 라이브 ?v=27 비밀번호 1515 로 열림", unlock(p3p))
        live3 = wait_until(lambda: p3p.evaluate(NET_JS)["pillText"] == "실시간", 30000, 300)
        m3 = p3p.evaluate(NET_JS)
        ok("★ 320×568 라이브 — 알약 23px·글자 11px · 헤더 안 한 줄 · 넘침/잘림 0",
           live3 and abs(m3["pill"]["h"] - 23) < 1.2 and m3["pillInHeader"] and m3["pillRightOfDate"]
           and m3["pillLeftOfSum"] and m3["metaOneRow"] and not m3["overflow"] and not m3["clipped"] and not m3["docOverflowX"],
           (m3["pill"], m3["overflow"], m3["clipped"]))
        q1 = os.path.join(PREVIEW, "live_v27_320_prod_live.png")
        p3p.screenshot(path=q1); print("SHOT", q1)
        ctx3.set_offline(True)
        off3 = wait_until(lambda: (lambda s: s if s["pillText"] == "끊김" and not s["barHidden"] else None)(p3p.evaluate(NET_JS)), 10000, 200)
        p3p.wait_for_timeout(350)
        m4 = p3p.evaluate(NET_JS)
        ok("★ 320×568 라이브 오프라인 — 노란 알약 + 배너 · 헤더 바로 아래 · 넘침/잘림 0",
           bool(off3) and m4["barBelowHeader"] and not m4["overflow"] and not m4["clipped"] and not m4["docOverflowX"],
           (m4["pillText"], m4["bar"], m4["overflow"], m4["clipped"]))
        q2 = os.path.join(PREVIEW, "live_v27_320_prod_offline.png")
        p3p.screenshot(path=q2); print("SHOT", q2)
        ctx3.set_offline(False)
        p3p.wait_for_timeout(500)
        ok("320 라이브 콘솔 오류 0 (set_offline 로 일부러 끊은 동안의 자원 실패 로그 제외)",
           not [e for e in errs3 if clean_err(e)], [e for e in errs3 if clean_err(e)][:5])
        ctx3.close()

        # ══════════ 3. 운영 무변경 확인 ══════════
        after = snapshot_prod(b, key) if key else {}
        st["prod_after_n"] = len(after)
        st["prod_cs_items_after"] = sorted(k for k in after if k.startswith("cs_items|"))
        added = sorted(set(after) - set(before))
        removed = sorted(set(before) - set(after))
        changed = sorted(k for k in before if k in after and json.dumps(before[k], sort_keys=True, default=str) != json.dumps(after[k], sort_keys=True, default=str))
        ok("★ 운영 shops/seori — 검사로 추가·삭제된 문서 0건 (cs_items 포함 · 동시 실사용 변동만 있을 수 있음)",
           not added and not removed, {"added": added[:6], "removed": removed[:6]})
        st["changed"] = changed[:10]
        st["md5_before"] = snap_md5(before); st["md5_after"] = snap_md5(after)
        cs_changed = [k for k in changed if k.startswith("cs_items|")]
        ok("운영 shops/seori — 검사 앞뒤 지문 (cs_items 변경 0 · 다른 문서는 동시 실사용(다른 폰·스케줄) 변동만 가능)",
           st["md5_before"] == st["md5_after"] or not cs_changed,
           {"before": st["md5_before"], "after": st["md5_after"], "changed": changed[:6], "cs_changed": cs_changed[:6]})

        def is_write_req(r):
            mth, u = (r.split(" ", 1) + [""])[:2]
            return (mth in ("PUT", "PATCH", "DELETE") or ":commit" in u or "/Write/" in u
                    or "/Write?" in u or ":batchWrite" in u)
        ok("★ 운영 Firestore 쓰기 요청 0건 — 검사 브라우저가 보낸 쓰기 요청·차단 모두 0",
           len(blocked) == 0 and not [r for r in requests_seen if is_write_req(r)],
           {"blocked": blocked[:5], "methods": sorted(set(r.split(" ")[0] for r in requests_seen))})
        b.close()

    json.dump({"results": results, "state": st, "blocked": blocked,
               "requests_seen": sorted(set(requests_seen))[:60]},
              open(os.path.join(LOGS, "test_v27_live_result.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    bad = [r for r in results if not r[1]]
    print(f"\n=== {len(results) - len(bad)}/{len(results)} 통과 ===")
    if bad:
        print("실패:")
        for n, _, d in bad:
            print(" -", n, "—", str(d)[:400])
        raise SystemExit(1)


if __name__ == "__main__":
    main()
