#!/usr/bin/env python3
"""서리놀이터 v36 — 배포 주소 읽기 전용 검사 (🎨 개인정산서 AI대행발송 결과 표시)

· 라이브 index.html · sw.js md5 = 로컬 파일 md5 (v36 그대로 서빙)
· 라이브 sw.js 캐시 seori-sales-v36 · 옛 캐시 없음
· 운영 Firestore(dream-karrot-shop shops/seori) 쓰기 차단(Write/:commit/PATCH/PUT/DELETE abort)
  + 앞뒤 운영 스냅샷 md5 동일 (쓰기 0) — 데이터를 바꾸는 버튼은 누르지 않음
· 390×844 @2x 라이브 ?v=36 — 비밀번호 1515 로 열어 읽기만:
    · 2번 탭 개인정산서 기본 보기:
        맨 위 발송 실패 카드(빨간 테두리 · 발송 실패 배지 · 방 못 찾음/카톡 채널에서 방을 찾지 못했어요
        · 틱톡→카톡 같은 큰 굵은 제목 · 🔄 다시 보내기 · 📋 카톡복사)
        → ⏳ 대기 중 (N명) → 🚫 취소됨 (N명) → ✅ 발송 완료 (N명) 접힘 바(기본 접힘) + 한 줄 요약
    · 12/25(발송 29 · 실패 2) — 실패 2명 맨 위 · 발송 완료 (29명) 접힘 · '위 2명만 먼저 처리하면 나머지 29명은 이미 발송 완료예요'
    · 12/24(취소 32 · 미요청 1) — 취소 32명은 ⏳ 대기와 섞이지 않고 🚫 취소됨 접힘 바
    · 오늘(12/26, 현재 상태 그대로) — 실패/대기/발송완료 개수가 운영 ai_send_queue 와 같다
    · ✅ 발송 완료 바 탭 → 펼침(접기 ▴) → 다시 탭 → 접힘 · 필터 칩 성공/못함/대기 → 그 상태 카드 바로 펼침
· 캡처: work/seori-result-ui/seori_live_390.png (12/25 실패 카드 + 발송 완료 접힘 바)

실행:
  LD_LIBRARY_PATH=/workspace/.pwlibs/root/usr/lib/x86_64-linux-gnu:/workspace/.pwlibs/root/usr/lib \\
    python3 tests/test_v36_live_readonly.py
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
PREVIEW = os.path.join(ROOT, "_test", "v36_live")
SHOTS = "/workspace/work/seori-result-ui"
LOGS = os.path.join(ROOT, "tests", "logs")
COLS = ["entries", "regulars", "addrs", "addrdb", "hiddenCards", "archives", "photo_items", "ai_send_queue", "ai_cs_board", "cs_items", "rosen_requests"]
CFGS = ["dayclose", "auth", "shopinfo", "prices", "reghidden", "sellers"]
results = []
os.makedirs(PREVIEW, exist_ok=True)
os.makedirs(SHOTS, exist_ok=True)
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
  const box = document.getElementById('stmtList');
  const kids = box ? Array.from(box.children).map(c => String(c.className || '').replace(/\s+/g, ' ').trim()) : [];
  const fails = box ? Array.from(box.querySelectorAll('.v36fail')) : [];
  const failInfo = fails.map(c => {
    const nms = Array.from(c.querySelectorAll('.v36f-nm')).map(e => t(e) + '|' + getComputedStyle(e).fontSize + '|' + getComputedStyle(e).fontWeight);
    return {
      names: nms, tags: Array.from(c.querySelectorAll('.v36f-tag')).map(e => t(e)),
      badge: t(c.querySelector('.v36f-badge')), chip: t(c.querySelector('.v36f-chip')), desc: t(c.querySelector('.v36f-desc')),
      amt: t(c.querySelector('.v36f-amt')), btns: Array.from(c.querySelectorAll('.v36f-btn')).map(e => t(e)),
      kkin: (() => { const i = c.querySelector('.kk26-in'); return i ? (i.placeholder + '|' + i.value) : ''; })(),
      cands: Array.from(c.querySelectorAll('.kk26-cand')).map(e => t(e)),
      border: getComputedStyle(c).borderTopColor,
    };
  });
  const bars = {};
  [['wait', '.v36-waitbar'], ['cancel', '.v36-cancelbar'], ['sent', '.v36-sentbar']].forEach(([k, sel]) => {
    const b = box ? box.querySelector(sel) : null;
    bars[k] = b ? { txt: t(b), exp: b.getAttribute('aria-expanded') } : null;
  });
  const hint = box ? box.querySelector('.v36-hint') : null;
  const stmtCards = box ? Array.from(box.querySelectorAll('.stmt:not(.v36fail)')).map(c => ({ badge: t(c.querySelector('.v23aistat')), cls: String(c.className || '') })) : [];
  const chip = f => { const b = document.querySelector('#stmtFilter [data-aifilter="' + f + '"]'); return b ? (b.classList.contains('on') ? '*' : '') + t(b) : ''; };
  return {
    ver: de.getAttribute('data-ver'), scrollW: de.scrollWidth, vw, overflowN: overflow.length, overflow: overflow.slice(0, 8),
    pill: t(document.getElementById('netPillTx')),
    curTab: (document.querySelector('.tabbar .tb.on') || {}).getAttribute ? document.querySelector('.tabbar .tb.on').getAttribute('data-tab') : '',
    topDate: t(document.getElementById('topDate')), topSumDate: t(document.getElementById('topSumDate')), topSum: t(document.getElementById('topSum')),
    stmtTotal: t(document.getElementById('stmtTotal')), stmtShip: t(document.getElementById('stmtShip')), stmtCount: t(document.getElementById('stmtCount')),
    stmtPeople: t(document.getElementById('stmtPeople')), a4btn: t(document.getElementById('v35A4Btn')),
    chips: ['all', 'sent', 'failed', 'requested'].map(chip),
    bannerHidden: document.getElementById('aiBanner').hidden, banner: t(document.getElementById('aiBannerTitle')),
    kidsCount: kids.length, kidsHead: kids.slice(0, 6), kidsTail: kids.slice(-2),
    failN: fails.length, failInfo, bars, hint: t(hint),
    stmtN: stmtCards.length, stmtBadges: stmtCards.slice(0, 4).map(c => c.badge),
    cancelCardN: stmtCards.filter(c => c.cls.indexOf('v36cancelled') >= 0).length,
    sentBarHidden: !box || !box.querySelector('.v36-sentbar'),
    hasIntegrationSearch: (document.getElementById('v35Search') || {}).placeholder || '',
    calShown: !document.getElementById('v35CalSheet').hidden,
    oldText: ['페북'].filter(x => (document.getElementById('stmtList') || {}).innerText ? document.getElementById('stmtList').innerText.indexOf(x) !== -1 : false),
    bodyHasOld: ['고객 주소록', 'CJ 송장'].filter(x => (document.body.innerText || '').indexOf(x) !== -1),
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


def groups_of(snap, ds):
    """그 날짜 entries → 손님 그룹(첫 줄 id = key) + ai_send_queue 상태"""
    ents = []
    for k, v in snap.items():
        if k.startswith("entries|") and v and v.get("date") == ds:
            ents.append(dict(v, id=v.get("id") or k.split("|", 1)[1]))
    ents.sort(key=lambda a: (a.get("ts") or "", a.get("no") or 0, a["id"]))
    groups, byT, byK = [], {}, {}
    for e in ents:
        tk = (e.get("tiktok") or "").strip().lower()
        kk = (e.get("kakao") or "").strip().lower()
        gT = byT.get(tk) if tk else None
        gK = byK.get(kk) if kk else None
        if gT and gK and gT is not gK:
            g = gT
            for x in gK["entries"]:
                g["entries"].append(x)
            if gK in groups:
                groups.remove(gK)
            for k2, v2 in list(byT.items()):
                if v2 is gK:
                    byT[k2] = g
            for k2, v2 in list(byK.items()):
                if v2 is gK:
                    byK[k2] = g
        else:
            g = gT or gK
        if not g:
            g = {"key": e["id"], "tiktok": "", "kakao": "", "entries": [], "total": 0, "firstNo": e.get("no") or 0}
            groups.append(g)
        g["entries"].append(e)
        g["total"] += int(e.get("price") or 0)
        if not g["tiktok"] and e.get("tiktok"):
            g["tiktok"] = e["tiktok"]
        if not g["kakao"] and e.get("kakao"):
            g["kakao"] = e["kakao"]
        if tk:
            byT[tk] = g
        if kk:
            byK[kk] = g
    for g in groups:
        g["name"] = g["tiktok"] or g["kakao"] or "이름 없음"
    groups.sort(key=lambda g: g["firstNo"])
    q = {}
    for k, v in snap.items():
        if k.startswith("ai_send_queue|") and v and v.get("date") == ds:
            q[v.get("key") or ""] = v
    out = {"fail": [], "wait": [], "sent": [], "cancel": []}
    for g in groups:
        r = q.get(ds + "|g:" + g["key"])
        st = str(r.get("status") or "requested") if r else ""
        if st == "failed":
            out["fail"].append(g)
        elif st == "sent":
            out["sent"].append(g)
        elif st == "cancelled":
            out["cancel"].append(g)
        else:
            out["wait"].append(g)
    return out


def pick_cal_date(page, ds):
    page.click("#v35CalBtn")
    page.wait_for_timeout(450)
    for _ in range(4):
        if page.locator(f'#v35CalBox [data-v35cal="{ds}"]').count():
            break
        page.click('#v35CalBox [data-v35nav="-1"]')
        page.wait_for_timeout(300)
    for _ in range(6):
        if page.locator(f'#v35CalBox [data-v35cal="{ds}"]').count():
            break
        page.click('#v35CalBox [data-v35nav="1"]')
        page.wait_for_timeout(300)
    page.locator(f'#v35CalBox [data-v35cal="{ds}"]').click()
    page.wait_for_timeout(1500)


def main():
    errs, blocked = [], []
    key = alternate_key(ROOT)
    md5_local_index = hashlib.md5(open(os.path.join(ROOT, "index.html"), "rb").read()).hexdigest()
    md5_local_sw = hashlib.md5(open(os.path.join(ROOT, "sw.js"), "rb").read()).hexdigest()

    def guard(route):
        req = route.request
        u, mth = req.url, req.method
        if "firestore.googleapis.com" in u or ("firebase" in u and "googleapis" in u):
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
        md5_before = snap_md5(before)
        g25 = groups_of(before, "2026-12-25")
        g24 = groups_of(before, "2026-12-24")
        gtoday = groups_of(before, TODAY)
        print("12/25 — fail %d wait %d sent %d cancel %d | 12/24 — cancel %d wait %d | today(%s) — fail %d wait %d sent %d cancel %d" % (
            len(g25["fail"]), len(g25["wait"]), len(g25["sent"]), len(g25["cancel"]),
            len(g24["cancel"]), len(g24["wait"]), TODAY, len(gtoday["fail"]), len(gtoday["wait"]), len(gtoday["sent"]), len(gtoday["cancel"])))
        ok("12/25 운영 상태 — 발송 실패 2명 · 발송 완료 29명 (섞임)", len(g25["fail"]) == 2 and len(g25["sent"]) == 29,
           (len(g25["fail"]), len(g25["sent"])))
        ok("12/24 운영 상태 — 취소 32명 (대기와 분리 확인용)", len(g24["cancel"]) == 32, len(g24["cancel"]))
        ok("rosen_requests 시작 상태 0건", sum(1 for k in before if k.startswith("rosen_requests|")) == 0)
        req_today = sum(1 for k, v in before.items() if k.startswith("ai_send_queue|") and v and v.get("date") == TODAY and str(v.get("status") or "requested") == "requested")

        ctx = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                            locale="ko-KR", timezone_id="Asia/Seoul", service_workers="block")
        page = ctx.new_page()
        page.route("**/*", guard)
        page.on("console", lambda m: errs.append(m.text + " @ " + str((m.location or {}).get("url", ""))[:160]) if m.type == "error" else None)
        page.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
        page.goto(URL + "?v=36&livecheck=" + str(int(time.time())), wait_until="load", timeout=60000)
        page.wait_for_timeout(1500)

        src = page.evaluate("""async () => { const r = await fetch('./index.html?livecheck=' + Date.now(), {cache: 'no-store'}); return r.ok ? await r.text() : ('HTTP ' + r.status); }""") or ""
        sw_txt = page.evaluate("""async () => { const r = await fetch('./sw.js?livecheck=' + Date.now(), {cache: 'no-store'}); return r.ok ? await r.text() : ('HTTP ' + r.status); }""") or ""
        ok("★ GitHub Pages index.html md5 = 로컬 index.html md5 (v36 그대로 서빙)",
           hashlib.md5(src.encode("utf-8")).hexdigest() == md5_local_index,
           {"live": hashlib.md5(src.encode("utf-8")).hexdigest(), "local": md5_local_index})
        ok("★ GitHub Pages sw.js md5 = 로컬 sw.js md5", hashlib.md5(sw_txt.encode("utf-8")).hexdigest() == md5_local_sw,
           {"live": hashlib.md5(sw_txt.encode("utf-8")).hexdigest(), "local": md5_local_sw})
        ok("라이브 sw.js 캐시 = seori-sales-v36 · 옛 캐시 없음",
           "const CACHE = 'seori-sales-v36';" in sw_txt and all(f"seori-sales-v{n}" not in sw_txt for n in range(14, 36)),
           sw_txt[:200])
        ok("★ 라이브 index.html 이 v36 — data-ver · app-version · v36 마커(실패 카드 · 닫힘 바 · 카톡복사)",
           all(s in src for s in [
               'data-ver="v36"', '<meta name="app-version" content="v36">', "서리놀이터 정산서 v36",
               "function v36FailCardHtml(", "function v36Plan(", "function v36Html(", "v36-sentbar", "v36-waitbar", "v36-cancelbar",
               "v36f-badge", "v36f-btn primary", "📋 카톡복사", "🔄 다시 보내기", "카톡 채널에서 방을 찾지 못했어요",
               "function stmtCardHtml(", "function stmtSelCards(", "id=\"v35Top\"", "id=\"v35A4Btn\"", "id=\"csTabList\"",
           ]) and "페북 채널" not in src)

        opened = unlock(page)
        ok("운영 비밀번호 1515 로 열린다 (읽기만 — 데이터를 바꾸는 버튼은 누르지 않음)", opened,
           page.text_content("#pinMsg") if not opened else "")
        if opened:
            live = wait_until(lambda: page.evaluate(MEASURE_JS)["pill"] == "실시간", 30000, 300)
            page.wait_for_timeout(800)
            m = page.evaluate(MEASURE_JS)
            ok("★ 390 라이브 로드 — [🔄 ● 실시간] · data-ver=v36 · 넘침 0 · scrollW %d" % m["scrollW"],
               live and m["pill"] == "실시간" and m["ver"] == "v36" and m["scrollW"] <= 390 and m["overflowN"] == 0, m)
            ok("공통 상단·기존 요소 유지 — '%s' · 📅 달력 · A4 '%s' · 통합 검색 '%s' · 페북 문구 0" %
               (m["topDate"], m["a4btn"], m["hasIntegrationSearch"]),
               "전 날짜 검색" in m["hasIntegrationSearch"] and "A4 한눈에" in m["a4btn"] and not m["oldText"] and not m["bodyHasOld"],
               (m["hasIntegrationSearch"], m["a4btn"], m["oldText"], m["bodyHasOld"]))

            # ── 2번 탭 개인정산서 — 오늘(12/26) 현재 상태 ──
            tab(page, "statement", 1000)
            # ai_send_queue 실시간 스냅샷이 도착할 때까지 기다린다 (그 전엔 전원 미요청으로 보인다)
            wait_until(lambda: page.evaluate("""() => { const g = id => Number((document.getElementById(id) || {}).textContent || 0); return g('fSent') + g('fFail') + g('fWait') > 0; }"""), 25000, 300)
            page.wait_for_timeout(700)
            mo = page.evaluate(MEASURE_JS)
            tf, tw, ts, tc = len(gtoday["fail"]), len(gtoday["wait"]), len(gtoday["sent"]), len(gtoday["cancel"])
            ok("★ 오늘(%s) 2번 탭 — 운영 상태(실패 %d · 대기 %d · 발송완료 %d · 취소 %d)와 화면 일치: 실패카드 %d · 대기바 %s · 취소바 %s · 발송바 %s" %
               (TODAY, tf, tw, ts, tc, mo["failN"],
                (mo["bars"]["wait"] or {}).get("txt"), (mo["bars"]["cancel"] or {}).get("txt"), (mo["bars"]["sent"] or {}).get("txt")),
               mo["failN"] == tf
               and ((tw == 0 and mo["bars"]["wait"] is None) or (tw > 0 and mo["bars"]["wait"] and ("%d명" % tw) in mo["bars"]["wait"]["txt"]))
               and ((tc == 0 and mo["bars"]["cancel"] is None) or (tc > 0 and mo["bars"]["cancel"] and ("%d명" % tc) in mo["bars"]["cancel"]["txt"]))
               and ((ts == 0 and mo["bars"]["sent"] is None) or (ts > 0 and mo["bars"]["sent"] and ("%d명" % ts) in mo["bars"]["sent"]["txt"]))
               and all(f["badge"] == "발송 실패" and f["btns"] == ["🔄 다시 보내기", "📋 카톡복사"] for f in mo["failInfo"]),
               (mo["failN"], mo["bars"], mo["chips"]))
            ok("오늘 칩 — %s" % mo["chips"], ("전체 %d" % (tf + tw + ts + tc)) in mo["chips"][0] and ("성공 %d" % ts) in mo["chips"][1]
               and ("못함 %d" % tf) in mo["chips"][2] and ("대기 %d" % req_today) in mo["chips"][3], mo["chips"])
            ok("오늘 화면 390 넘침 0 · 페북 문구 0", mo["scrollW"] <= 390 and mo["overflowN"] == 0 and not mo["oldText"], mo["overflow"])
            page.screenshot(path=os.path.join(SHOTS, "seori_live_390_today_1226.png"))
            page.screenshot(path=os.path.join(SHOTS, "seori_live_390_today_1226_full.png"), full_page=True)
            page.evaluate("() => window.scrollTo(0, 0)")
            page.wait_for_timeout(200)

            # ── 12/25 (발송 29 · 실패 2) ──
            pick_cal_date(page, "2026-12-25")
            m25 = page.evaluate(MEASURE_JS)
            ok("★ 12/25 — 상단 배지 '%s' '%s' · 상품 합계 '%s' · 칩 %s" % (m25["topSumDate"], m25["topSum"], m25["stmtTotal"], m25["chips"]),
               m25["topSumDate"] == "12/25 ▾" and m25["topSum"] == "1,073,000원" and m25["stmtTotal"] == "1,073,000원"
               and "전체 31" in m25["chips"][0] and "성공 29" in m25["chips"][1] and "못함 2" in m25["chips"][2] and "대기 0" in m25["chips"][3], m25["chips"])
            ok("★ 12/25 — 맨 위 발송 실패 카드 2장 (매니져 · 섹쉬한옷쌤) · 빨간 테두리 · 방 못 찾음 · 카톡 채널에서 방을 찾지 못했어요",
               m25["failN"] == 2 and [f["names"][0].split("|")[0] for f in m25["failInfo"]] == ["매니져", "섹쉬한옷쌤"]
               and all(f["badge"] == "발송 실패" and f["chip"] == "방 못 찾음" and f["desc"] == "카톡 채널에서 방을 찾지 못했어요"
                       and f["btns"] == ["🔄 다시 보내기", "📋 카톡복사"] for f in m25["failInfo"]),
               [(f["names"], f["chip"], f["desc"], f["btns"]) for f in m25["failInfo"]])
            ok("12/25 — 실패 카드 맨 앞 · 대기 없음 · 발송 완료 (29명) 접힘 바 · 힌트 '위 2명만 먼저 처리하면 나머지 29명은 이미 발송 완료예요'",
               len(m25["failInfo"]) == 2 and m25["bars"]["wait"] is None and m25["bars"]["cancel"] is None
               and m25["bars"]["sent"] and "✅ 발송 완료 (29명)" in m25["bars"]["sent"]["txt"] and "펼치기 ▾" in m25["bars"]["sent"]["txt"]
               and m25["bars"]["sent"]["exp"] == "false" and m25["stmtN"] == 0
               and m25["hint"] == "위 2명만 먼저 처리하면 나머지 29명은 이미 발송 완료예요"
               and m25["kidsHead"][0].startswith("card stmt v36fail") and m25["kidsHead"][1].startswith("card stmt v36fail")
               and m25["kidsHead"][2].startswith("v36-sentbar") and m25["kidsTail"][-1].startswith("v36-hint"),
               (m25["bars"], m25["hint"], m25["kidsHead"], m25["kidsTail"], m25["stmtN"]))
            ok("12/25 — 실패 카드 금액 (매니져 150,000원 · 섹쉬한옷쌤 55,000원)",
               [f["amt"] for f in m25["failInfo"]] == ["150,000원", "55,000원"], [f["amt"] for f in m25["failInfo"]])
            ok("12/25 — 390 넘침 0 · 페북 문구 0", m25["scrollW"] <= 390 and m25["overflowN"] == 0 and not m25["oldText"], m25["overflow"])
            # 캡처: 실패 카드가 화면 위에 보이도록 스크롤 (참고 스타일과 같은 뷰 · 토스트가 사라진 뒤)
            page.wait_for_function("() => { const t = document.getElementById('toast'); return !t || !t.classList.contains('on'); }", timeout=10000)
            page.evaluate("() => window.scrollTo(0, 0)")
            page.wait_for_timeout(250)
            page.screenshot(path=os.path.join(PREVIEW, "live_v36_390_1225_start.png"))
            page.evaluate("() => { const el = document.querySelector('#stmtList .v36fail'); if (el) el.scrollIntoView({block: 'start'}); window.scrollBy(0, -150); }")
            page.wait_for_timeout(500)
            page.screenshot(path=os.path.join(SHOTS, "seori_live_390.png"))
            page.screenshot(path=os.path.join(PREVIEW, "live_v36_390_1225_top.png"))
            page.screenshot(path=os.path.join(SHOTS, "seori_live_390_1225_full.png"), full_page=True)
            # 발송 완료 접힘 바 + 한 줄 요약이 보이게
            page.evaluate("() => { const el = document.querySelector('#stmtList .v36-sentbar'); if (el) el.scrollIntoView({block: 'center'}); }")
            page.wait_for_timeout(400)
            page.screenshot(path=os.path.join(SHOTS, "seori_live_390_sentbar.png"))

            # ✅ 발송 완료 펼침 → 접힘
            page.click(".v36-sentbar")
            page.wait_for_timeout(700)
            s1 = page.evaluate(MEASURE_JS)
            ok("★ 발송 완료 바 탭 → 펼침 — 카드 29장 · '접기 ▴' · 힌트 그대로",
               s1["bars"]["sent"]["txt"].endswith("접기 ▴") and s1["bars"]["sent"]["exp"] == "true" and s1["stmtN"] == 29
               and "발송완료" in s1["stmtBadges"][0] and s1["failN"] == 2, (s1["bars"]["sent"], s1["stmtN"], s1["stmtBadges"]))
            page.evaluate("() => { const el = document.querySelector('#stmtList .v36-sentbar'); if (el) el.scrollIntoView({block: 'start'}); window.scrollBy(0, -120); }")
            page.wait_for_timeout(300)
            page.screenshot(path=os.path.join(PREVIEW, "live_v36_390_1225_sent_open.png"))
            page.click(".v36-sentbar")
            page.wait_for_timeout(600)
            s2 = page.evaluate(MEASURE_JS)
            ok("발송 완료 바 다시 탭 → 접힘", s2["bars"]["sent"]["txt"].endswith("펼치기 ▾") and s2["stmtN"] == 0, s2["bars"]["sent"])

            # 필터 칩 — 성공 / 못함 / 대기 → 그 상태 카드 바로 펼침
            page.click('#stmtFilter [data-aifilter="sent"]')
            page.wait_for_timeout(600)
            f_sent = page.evaluate(MEASURE_JS)
            ok("칩 '성공' → 발송완료 카드 29장 바로 펼침", f_sent["stmtN"] == 29 and f_sent["failN"] == 0 and f_sent["bars"]["sent"] is None, (f_sent["stmtN"], f_sent["failN"]))
            page.click('#stmtFilter [data-aifilter="failed"]')
            page.wait_for_timeout(600)
            f_fail = page.evaluate(MEASURE_JS)
            ok("칩 '못함' → 발송 실패 카드 2장 바로 펼침 (다시 보내기 · 카톡복사)",
               f_fail["failN"] == 2 and f_fail["stmtN"] == 0 and all(f["btns"] == ["🔄 다시 보내기", "📋 카톡복사"] for f in f_fail["failInfo"]),
               (f_fail["failN"], f_fail["stmtN"]))
            page.click('#stmtFilter [data-aifilter="requested"]')
            page.wait_for_timeout(600)
            f_wait = page.evaluate(MEASURE_JS)
            ok("칩 '대기' (12/25 0명) → 빈 안내 · 실패 카드 없음", f_wait["stmtN"] == 0 and f_wait["failN"] == 0, (f_wait["stmtN"], f_wait["failN"]))
            page.click('#stmtFilter [data-aifilter="all"]')
            page.wait_for_timeout(600)
            f_all = page.evaluate(MEASURE_JS)
            ok("칩 '전체' → 실패 2 맨 위 · 발송 완료 접힘 기본 복귀",
               f_all["failN"] == 2 and f_all["bars"]["sent"]["exp"] == "false" and f_all["stmtN"] == 0, (f_all["failN"], f_all["bars"]["sent"], f_all["stmtN"]))

            # ── 12/24 (취소 32 · 미요청 1) ──
            pick_cal_date(page, "2026-12-24")
            m24 = page.evaluate(MEASURE_JS)
            ok("★ 12/24 — 실패 0 · ⏳ 대기 중 (1명) 펼침 · 🚫 취소됨 (32명) 접힘 바 (대기와 섞이지 않음) · 발송 완료 바 없음",
               m24["failN"] == 0 and m24["bars"]["wait"] and "⏳ 대기 중 (1명)" in m24["bars"]["wait"]["txt"]
               and m24["bars"]["cancel"] and "🚫 취소됨 (32명)" in m24["bars"]["cancel"]["txt"] and "펼치기 ▾" in m24["bars"]["cancel"]["txt"]
               and m24["bars"]["sent"] is None and m24["stmtN"] == 1 and m24["stmtBadges"] and "요청됨" not in m24["stmtBadges"][0],
               (m24["failN"], m24["bars"], m24["stmtN"], m24["stmtBadges"]))
            ok("12/24 — 칩 %s" % m24["chips"], "전체 33" in m24["chips"][0] and "성공 0" in m24["chips"][1] and "못함 0" in m24["chips"][2] and "대기 0" in m24["chips"][3], m24["chips"])
            page.click(".v36-cancelbar")
            page.wait_for_timeout(700)
            c24 = page.evaluate(MEASURE_JS)
            ok("🚫 취소됨 바 탭 → 취소 카드 32장 펼침 ('🚫 취소됨' 배지 · 요청됨 아님)",
               c24["cancelCardN"] == 32 and c24["stmtN"] == 33 and "접기 ▴" in c24["bars"]["cancel"]["txt"], (c24["cancelCardN"], c24["stmtN"]))
            page.evaluate("() => { const el = document.querySelector('#stmtList .v36-cancelbar'); if (el) el.scrollIntoView({block: 'start'}); window.scrollBy(0, -120); }")
            page.wait_for_timeout(300)
            page.screenshot(path=os.path.join(PREVIEW, "live_v36_390_1224_cancel_open.png"))
            page.click(".v36-cancelbar")
            page.wait_for_timeout(500)
            page.evaluate("() => window.scrollTo(0, 0)")
            page.wait_for_timeout(200)
            page.screenshot(path=os.path.join(PREVIEW, "live_v36_390_1224.png"))

        # ── 운영 스냅샷 앞뒤 동일 (쓰기 0) ──
        after = snapshot_prod(b, key) if key else {}
        md5_after = snap_md5(after)
        ok("★ 운영 Firestore 쓰기 0 — 앞뒤 스냅샷 md5 동일 · 요청 쓰기 차단 %d건" % len(blocked),
           md5_before == md5_after and len(blocked) == 0, {"before": md5_before, "after": md5_after, "blocked": blocked[:3]})
        real_errs = [e for e in errs if clean_err(e)]
        ok("콘솔 오류 0", len(real_errs) == 0, real_errs[:5])
        ctx.close()
        b.close()

    npass = sum(1 for _, c, _ in results if c)
    print("\n=== %d/%d PASS ===" % (npass, len(results)))
    json.dump({"pass": npass, "total": len(results), "results": [(n, c, str(d)[:500]) for n, c, d in results]},
              open(os.path.join(LOGS, "v36_live_results.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    sys.exit(0 if npass == len(results) else 1)


if __name__ == "__main__":
    main()
