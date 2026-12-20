#!/usr/bin/env python3
"""서리놀이터 v26 — 배포 주소 읽기 전용 검사

· 라이브 index.html · sw.js md5 = 로컬 파일 md5 (v26 그대로 서빙되는지)
· 라이브 sw.js 캐시 seori-sales-v26 · v26 마커 (💬 카톡 인라인 · 후보 칩 · 📅 미니 달력)
  · v25 CS 확인 보드 · v24 원클릭전송 · v23 AI 보드 코드 보존 마커
· 운영 Firestore(dream-karrot-shop shops/seori) 쓰기 차단(Write/:commit/PATCH/DELETE 요청 abort)
  + 앞뒤 문서 스냅샷(운영 전체, cs_items 포함) 그대로인지 JS SDK 읽기 전용으로 확인 (쓰기 0)
· 비밀번호 1515 로 열어 읽기만 — 데이터를 바꾸는 버튼(저장·등록·초기화·해결·삭제·전달용 복사·AI대행발송·재발송)은 누르지 않는다
· 390px 운영 — 1번 탭 📅 달력 토글 펼침(읽기만) · 2번 탭 카드 카톡 인라인 칸 · 📅 달력 펼침 · 넘침 0 · 스크린샷
· 390px · 320px 라이브 `?v=26&mock=1` (배포된 빌드에 검사 자료 6명 시드 — 운영 Firestore 무관) —
  후보 칩 탭 → 저장 칩 · 🔄 AI 재발송 강조 · 직접 입력 Enter · 📅 달력 날짜 이동 · 넘침/잘림 0 · 스크린샷

실행:
  LD_LIBRARY_PATH=/workspace/.pwlibs/root/usr/lib/x86_64-linux-gnu:/workspace/.pwlibs/root/usr/lib \\
    python3 tests/test_v26_live_readonly.py
"""
import base64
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
PREVIEW = os.path.join(ROOT, "_test", "v26_live")
LOGS = os.path.join(ROOT, "tests", "logs")
COLS = ["entries", "regulars", "addrs", "addrdb", "hiddenCards", "archives", "photo_items", "ai_send_queue", "ai_cs_board", "cs_items"]
results = []
os.makedirs(PREVIEW, exist_ok=True)
os.makedirs(LOGS, exist_ok=True)

KST = datetime.timezone(datetime.timedelta(hours=9))
TODAY = datetime.datetime.now(KST).strftime("%Y-%m-%d")
PIN_HASH = "3b63292c8999a662b5a4d827c750e05f121959b2327dea15a709b9b9999ae972"  # sha256('seori:1515')


def ok(name, cond, detail=""):
    results.append((name, bool(cond), detail))
    print(("PASS " if cond else "FAIL ") + name + (("  — " + str(detail)[:600]) if detail and not cond else ""))


def wait_until(fn, timeout=20000, step=300):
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


def tab(page, name, wait=800):
    page.click(f".tabbar .tb[data-tab='{name}']")
    page.wait_for_timeout(wait)


# ── 라이브 ?v=26&mock=1 검사 자료 (운영 Firestore 무관 · ?mock=1) ──────────────
CAND_STELLA = ["김승희콩타작 스텔라", "박명옥스텔라"]
CAND_HANEUL = ["율사랑❤️김하늘", "김하늘", "하늘쌤", "하늘맘", "하늘공방", "하늘별"]
OTHER_DATES = [
    ("2026-11-30", [("세라", "", 12000), ("나나", "", 18000)]),
    ("2026-12-12", [("서바이버", "서바이버이경옥", 33000), ("에스텔", "에스텔", 20000), ("지수", "", 12000)]),
    ("2026-12-18", [("별", "", 11000), ("초코", "", 14000), ("밀크", "밀크", 17000)]),
    ("2026-12-19", [("수빈", "", 29000), ("은지", "", 7000), ("아영", "", 33000)]),
]
# 오늘 기준 달(YYYY-MM) 에 맞춘 다른 날짜 (실제 오늘이 2026-12-20 이 아니어도 달력 검사가 되게)
YM = TODAY[:7]


def seed_script():
    d0 = datetime.date.fromisoformat(TODAY)
    def prev_month_day(n):
        y, m = (d0.year, d0.month - 1) if d0.month > 1 else (d0.year - 1, 12)
        return f"{y:04d}-{m:02d}-{n:02d}"
    other = [
        (prev_month_day(30) if d0.month in (1,) else prev_month_day(30), [("세라", "", 12000), ("나나", "", 18000)]),
        (f"{YM}-12" if TODAY > f"{YM}-12" else None, [("서바이버", "서바이버이경옥", 33000), ("에스텔", "에스텔", 20000), ("지수", "", 12000)]),
        (f"{YM}-18" if TODAY > f"{YM}-18" else None, [("별", "", 11000), ("초코", "", 14000), ("밀크", "밀크", 17000)]),
        (f"{YM}-19" if TODAY > f"{YM}-19" else None, [("수빈", "", 29000), ("은지", "", 7000), ("아영", "", 33000)]),
    ]
    other = [(ds, items) for ds, items in other if ds and ds != TODAY]
    pick18 = f"{YM}-18" if TODAY > f"{YM}-18" else (other[0][0] if other else TODAY)
    pick19 = f"{YM}-19" if TODAY > f"{YM}-19" else pick18
    entries = []
    for eid, no, tt, kk, price in [
            ("k26e10", 10, "스텔라", "", 13000), ("k26e20", 20, "하늘", "", 5000), ("k26e30", 30, "미애", "", 5000),
            ("k26e40", 40, "마미", "조혜경마미", 12000), ("k26e50", 50, "루나", "", 8000), ("k26e60", 60, "소라", "", 7000)]:
        entries.append({"id": eid, "no": no, "tiktok": tt, "kakao": kk, "price": price, "date": TODAY})
    for ds, items in other:
        for i, (tt, kk, price) in enumerate(items):
            entries.append({"id": "k26o" + ds.replace("-", "") + chr(97 + i), "no": i + 1,
                            "tiktok": tt, "kakao": kk, "price": price, "date": ds})
    def addr_id(name):
        b = base64.b64encode(("n:" + "".join(name.split()).lower()).encode("utf-8")).decode("ascii")
        return "a" + b.replace("+", "-").replace("/", "_").rstrip("=")
    addr = [{"id": addr_id("스텔라"), "name": "스텔라", "phone": "010-8821-3390", "addr": "인천 연수구 송도과학로 16 12층", "kakao": ""},
            {"id": addr_id("마미"), "name": "마미", "phone": "010-4471-2208", "addr": "서울 송파구 올림픽로 300 12층", "kakao": "조혜경마미"}]
    now = int(time.time() * 1000)
    def pk(eid):
        return f"{TODAY}|g:{eid}"
    aiq = [
        {"key": pk("k26e10"), "date": TODAY, "name": "스텔라", "tiktok": "스텔라", "kakao": "", "status": "failed",
         "failReason": "동명이인 후보 2개 방(김승희콩타작 스텔라 등)", "cand": CAND_STELLA,
         "requestedAt": now - 600000, "failedAt": now - 590000, "updatedAt": now - 590000},
        {"key": pk("k26e20"), "date": TODAY, "name": "하늘", "tiktok": "하늘", "kakao": "", "status": "failed",
         "failReason": "동명이인 후보 6개 방(율사랑❤️김하늘 등)", "cand": CAND_HANEUL,
         "requestedAt": now - 500000, "failedAt": now - 490000, "updatedAt": now - 490000},
        {"key": pk("k26e30"), "date": TODAY, "name": "미애", "tiktok": "미애", "kakao": "", "status": "failed",
         "failReason": "채널 대화방 없음", "cand": [],
         "requestedAt": now - 400000, "failedAt": now - 390000, "updatedAt": now - 390000},
        {"key": pk("k26e40"), "date": TODAY, "name": "마미", "tiktok": "마미", "kakao": "조혜경마미", "status": "sent",
         "requestedAt": now - 900000, "sentAt": now - 800000, "updatedAt": now - 800000},
        {"key": pk("k26e50"), "date": TODAY, "name": "루나", "tiktok": "루나", "kakao": "", "status": "failed",
         "failReason": "동명이인 후보 2개 방(박명옥루나, 루나공방)",
         "requestedAt": now - 300000, "failedAt": now - 290000, "updatedAt": now - 290000},
        {"key": pk("k26e60"), "date": TODAY, "name": "소라", "tiktok": "소라", "kakao": "", "status": "failed",
         "failReason": "동명이인 후보 2개 방(김소라 등)",
         "requestedAt": now - 200000, "failedAt": now - 190000, "updatedAt": now - 190000},
    ]
    data = {"pin": PIN_HASH, "today": TODAY, "entries": entries, "addr": addr, "aiq": aiq,
            "pick18": pick18, "pick19": pick19, "ym": YM}
    return r"""
(function(){
  try { if (sessionStorage.getItem('__v26_live_seeded')) return; sessionStorage.setItem('__v26_live_seeded', '1'); } catch (e) {}
  try { localStorage.clear(); } catch (e) {}
  var S = %s;
  localStorage.setItem('seori.pin.v1', S.pin);
  localStorage.setItem('seori.pinok.v1', S.pin);
  function p2(n){ return (n < 10 ? '0' : '') + n; }
  S.entries.forEach(function(e, i){
    var ds = e.date || S.today;
    var ts = ds + 'T' + p2(10 + (i %% 10)) + ':' + p2((i * 11) %% 60) + ':00';
    localStorage.setItem('seori.entry.v1.' + e.id, JSON.stringify({
      id: e.id, no: e.no, date: ds, tiktok: e.tiktok || '', kakao: e.kakao || '',
      price: e.price, ts: ts, updatedAt: e.no
    }));
  });
  S.addr.forEach(function(a){
    localStorage.setItem('seori.addrdb.v1.' + a.id, JSON.stringify({
      id: a.id, name: a.name, phone: a.phone, addr: a.addr, kakao: a.kakao || '',
      ts: S.today + 'T09:00:00', updatedAt: 1
    }));
  });
  localStorage.setItem('seori.aiq.mock.v1', JSON.stringify(S.aiq));
  localStorage.setItem('seori.dayclose.v1.recs', '[]');
})();
""" % json.dumps(data, ensure_ascii=False)


STATE_JS = r"""
() => {
  const t = (el) => el ? el.textContent.replace(/\s+/g, ' ').trim() : '';
  const px = (v) => Math.round(v * 10) / 10;
  const de = document.documentElement, vw = window.innerWidth;
  const vis = (el) => !!el && !el.closest('[hidden]') && el.getClientRects().length > 0;
  const overflow = [];
  document.querySelectorAll('body *').forEach((el) => {
    if (!vis(el)) return;
    const b = el.getBoundingClientRect();
    if (b.width > 0 && (b.right > vw + 0.5 || b.left < -0.5)) {
      const p = el.parentElement;
      if (!(p && getComputedStyle(p).overflowX !== 'visible')) overflow.push(el.tagName + '.' + String(el.className || '').slice(0, 30));
    }
  });
  const clipped = [];
  document.querySelectorAll('#stmtList *, .kkcal *, .kkcal-bar *, .datebar *').forEach((el) => {
    if (!vis(el) || el.children.length) return;
    if (el.closest('.aiq-l1')) return;
    const cs = getComputedStyle(el);
    if ((el.textContent || '').trim() && (cs.overflowX === 'hidden' || cs.overflowX === 'clip' || cs.textOverflow === 'ellipsis')
        && el.scrollWidth > el.clientWidth + 1) clipped.push(String(el.className || el.tagName).slice(0, 26) + ':' + t(el).slice(0, 18));
  });
  const cards = [...document.querySelectorAll('#stmtList .stmt')].map((c) => {
    const r = c.getBoundingClientRect();
    const fld = c.querySelector('.who .kk26, .who .kk26-saved');
    const cands = [...c.querySelectorAll('.kk26-cand')].map(b => ({ text: t(b), on: b.classList.contains('on'),
      inCard: b.getBoundingClientRect().right <= r.right + 0.5 }));
    const aiBtn = c.querySelector('.sendrow .btn.ai-send');
    const out = [];
    c.querySelectorAll('*').forEach((el) => { if (!vis(el)) return; const b = el.getBoundingClientRect();
      if (b.width > 0 && (b.right > r.right + 0.5 || b.left < r.left - 0.5)) out.push(String(el.className || el.tagName).slice(0, 24)); });
    return {
      key: c.getAttribute('data-key'), name: t(c.querySelector('.cust-name')),
      fieldCls: fld ? fld.className : '', fieldText: fld ? t(fld) : '',
      fieldInCard: fld ? (fld.getBoundingClientRect().right <= r.right + 0.5) : false,
      cands, out,
      badge: t(c.querySelector('.v23aistat')),
      ready: aiBtn ? aiBtn.classList.contains('kk26-ready') : false,
      aiBtnText: t(aiBtn),
    };
  });
  const calOf = (id) => {
    const box = document.getElementById(id); if (!box) return null;
    const cells = [...box.querySelectorAll('.kcell[data-kkcal]')];
    return { hidden: box.hidden, title: t(box.querySelector('.kkcal-title')), dayCount: cells.length,
      sel: cells.filter(c => c.classList.contains('sel')).map(c => c.getAttribute('data-kkcal')),
      withCount: cells.filter(c => { const k = c.querySelector('.kda'); return k && !k.classList.contains('off'); }).length,
      inView: box.getBoundingClientRect().right <= vw + 0.5 };
  };
  return {
    innerW: vw, docOverflowX: de.scrollWidth > de.clientWidth, overflow: overflow.slice(0, 8), clipped: clipped.slice(0, 8),
    currentTab: (document.querySelector('.tabbar .tb.on') || {}).getAttribute ? document.querySelector('.tabbar .tb.on').getAttribute('data-tab') : '',
    stmtDate: (document.getElementById('stmtDate') || {}).value || '',
    now2: t(document.getElementById('kkcalNow2')), today1: t(document.getElementById('kkcalToday1')),
    toggle1: (() => { const e = document.getElementById('kkcalToggle1'); return e ? { exp: e.getAttribute('aria-expanded'), vis: vis(e), text: t(e) } : null; })(),
    toggle2: (() => { const e = document.getElementById('kkcalToggle2'); return e ? { exp: e.getAttribute('aria-expanded'), vis: vis(e), text: t(e) } : null; })(),
    cal1: calOf('kkcal1'), cal2: calOf('kkcal2'),
    cards, toastText: t(document.querySelector('#toast')),
    todayRows: document.querySelectorAll('#todayList .trow:not(.thead)').length,
    csBoardExists: !!document.getElementById('csBoard'),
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
        if "firestore.googleapis.com" in u or ("firebase" in u and "googleapis.com" in u):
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

        # ══════════ 1. 라이브 운영 페이지 — 읽기 전용 ══════════
        ctx = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                            locale="ko-KR", timezone_id="Asia/Seoul", service_workers="block")
        page = ctx.new_page()
        page.route("**/*", guard)
        page.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
        page.goto(URL + "?v=26&livecheck=" + str(int(time.time())), wait_until="load", timeout=60000)
        page.wait_for_timeout(1500)

        src = page.evaluate("""async () => {
            const r = await fetch('./index.html?livecheck=' + Date.now(), {cache: 'no-store'});
            return r.ok ? await r.text() : ('HTTP ' + r.status);
        }""") or ""
        sw_txt = page.evaluate("""async () => {
            const r = await fetch('./sw.js?livecheck=' + Date.now(), {cache: 'no-store'});
            return r.ok ? await r.text() : ('HTTP ' + r.status);
        }""") or ""
        ok("★ GitHub Pages index.html md5 = 로컬 index.html md5 (v26 그대로 서빙)",
           hashlib.md5(src.encode("utf-8")).hexdigest() == md5_local_index,
           {"live": hashlib.md5(src.encode("utf-8")).hexdigest(), "local": md5_local_index})
        ok("★ GitHub Pages sw.js md5 = 로컬 sw.js md5",
           hashlib.md5(sw_txt.encode("utf-8")).hexdigest() == md5_local_sw,
           {"live": hashlib.md5(sw_txt.encode("utf-8")).hexdigest(), "local": md5_local_sw})
        ok("라이브 sw.js 캐시 = seori-sales-v26 · 옛 v25~v14 캐시 없음 · 아이콘 ?v=14 ASSETS 유지",
           "const CACHE = 'seori-sales-v26';" in sw_txt
           and all(f"seori-sales-v{n}" not in sw_txt for n in range(14, 26))
           and all((f"'./{f}?v=14'") in sw_txt for f in
                   ["manifest.webmanifest", "icon-192.png", "icon-512.png", "icon-512-maskable.png", "icon-180.png"]),
           sw_txt[:300])
        ok("★ 라이브 index.html 이 v26 — data-ver · app-version · 💬 카톡 인라인 · 후보 칩 · 📅 미니 달력 마커",
           all(s in src for s in [
               'data-ver="v26"', '<meta name="app-version" content="v26">', "서리놀이터 정산서 v26",
               ".who .kk26{flex:1 1 200px;}", ".kk26-cands{display:flex;flex-wrap:wrap;", ".sendrow .btn.ai-send.retry.kk26-ready{",
               "@keyframes kk26glow{", ".kkcal{", "function kk26CandsOf(", "function kk26FieldHtml(", "function kk26Save(",
               "function kkcalBuild(", "data-act=\"kk26-cand\"", "data-act=\"kk26-save\"", "data-act=\"kk26-edit\"",
               'id="kkcalToggle1"', 'id="kkcal1"', 'id="kkcalToday1"', 'id="kkcalToggle2"', 'id="kkcal2"', 'id="kkcalNow2"',
               "📅 달력", '<b>오늘 판매 입력</b>', "kk26-ready"
           ]) and "kk26-note" not in src and "kk26-shoot" not in src, "")
        ok("★ 라이브 v26 — v25 CS 확인 보드 마커 유지 (csBoard · cs_items · 아줌마 전달용 · csWatch · csOpenBoard)",
           all(s in src for s in ['id="csBoard"', 'id="csbTitle">서리놀이터 CS 확인', 'id="csbDelAll">🗑️ 전체 삭제',
                                  'id="csbShare">📤 아줌마 전달용', "var CS_COL = 'cs_items';", "function csWatch()", "function csOpenBoard()"]), "")
        ok("★ 라이브 v26 — v24·v23 마커 유지 (원클릭전송 650ms · ⬇️ 사진만 · 콜라주 UI 0 · AI_COL = 'ai_send_queue' · AI 재발송)",
           all(s in src for s in ["setTimeout(step, 650)", 'data-act="oneclick-send"', 'data-act="photo-download"',
                                  "function oneClickJobsOf(", "var AI_COL = 'ai_send_queue';", "function v23AiRetry(", "function aiReqStripHtml("])
           and "+ collageBtnHtml(g, n)" not in src and "+ collageResultHtml(g)" not in src, "")

        opened = unlock(page)
        ok("운영 비밀번호 1515 로 열린다 (읽기만 — 데이터를 바꾸는 버튼은 누르지 않음)", opened,
           page.text_content("#pinMsg") if not opened else "")
        if opened:
            page.wait_for_timeout(1800)
            # 1번 탭 — 📅 달력 토글 (읽기만)
            s1 = page.evaluate(STATE_JS)
            ok("★ 390 운영 1번 탭 — 📅 오늘 판매 입력 날짜 바 · 📅 달력 토글(접힘) · 달력은 숨김",
               s1["toggle1"] and s1["toggle1"]["vis"] and s1["toggle1"]["exp"] == "false"
               and "달력" in s1["toggle1"]["text"] and s1["cal1"]["hidden"]
               and "월" in s1["today1"] and "일" in s1["today1"],
               (s1["toggle1"], s1["today1"]))
            page.click("#kkcalToggle1")
            page.wait_for_timeout(350)
            c1 = page.evaluate(STATE_JS)
            ok("★ 390 운영 1번 탭 📅 달력 펼침 — 제목 'YYYY년 M월' · 날짜 칸 28~31 · 오늘 선택 · 넘침 0",
               (not c1["cal1"]["hidden"]) and "년" in c1["cal1"]["title"] and "월" in c1["cal1"]["title"]
               and 28 <= c1["cal1"]["dayCount"] <= 31 and c1["cal1"]["sel"] == [TODAY]
               and not c1["overflow"] and not c1["docOverflowX"] and c1["cal1"]["inView"],
               (c1["cal1"], c1["overflow"]))
            p1 = os.path.join(PREVIEW, "live_v26_390_prod_tab1_cal.png")
            page.evaluate("() => window.scrollTo(0, 0)")
            page.wait_for_timeout(150)
            page.screenshot(path=p1); print("SHOT", p1)
            page.click("#kkcalToggle1")
            page.wait_for_timeout(250)

            # 2번 탭 — 카톡 인라인 칸 · 📅 달력 토글 (읽기만)
            tab(page, "statement", 900)
            s2 = page.evaluate(STATE_JS)
            ok("★ 390 운영 2번 탭 — 날짜 줄 '날짜 YYYY년 … [📅 달력 ▾]' · 카드마다 카톡 인라인 칸(저장 칩/입력칸) · 넘침/잘림 0",
               s2["toggle2"]["vis"] and "달력" in s2["toggle2"]["text"] and s2["cal2"]["hidden"]
               and "년" in s2["now2"] and "월" in s2["now2"]
               and all((c["fieldCls"] != "" and c["fieldInCard"]) for c in s2["cards"])
               and not s2["overflow"] and not s2["clipped"] and not s2["docOverflowX"]
               and all(not c["out"] for c in s2["cards"]),
               (s2["toggle2"], s2["now2"], s2["cards"][:3], s2["overflow"], s2["clipped"]))
            st["prod_cards"] = len(s2["cards"])
            st["prod_cands"] = sum(len(c["cands"]) for c in s2["cards"])
            p2 = os.path.join(PREVIEW, "live_v26_390_prod_tab2.png")
            page.evaluate("() => window.scrollTo(0, 0)")
            page.wait_for_timeout(150)
            page.screenshot(path=p2); print("SHOT", p2)
            page.click("#kkcalToggle2")
            page.wait_for_timeout(350)
            c2 = page.evaluate(STATE_JS)
            ok("★ 390 운영 2번 탭 📅 달력 펼침 — 제목 'YYYY년 M월' · 날짜 칸 28~31 · 오늘 선택 · 넘침/잘림 0 · 화면 안",
               (not c2["cal2"]["hidden"]) and "년" in c2["cal2"]["title"] and 28 <= c2["cal2"]["dayCount"] <= 31
               and c2["cal2"]["sel"] == [TODAY] and not c2["overflow"] and not c2["clipped"]
               and not c2["docOverflowX"] and c2["cal2"]["inView"],
               (c2["cal2"], c2["overflow"], c2["clipped"]))
            p3 = os.path.join(PREVIEW, "live_v26_390_prod_tab2_cal.png")
            page.evaluate("() => window.scrollTo(0, 0)")
            page.wait_for_timeout(150)
            page.screenshot(path=p3); print("SHOT", p3)
            ok("390 운영 콘솔 오류 0", not [e for e in errs if not any(x in e for x in ("favicon", "Quota", "quota", "429"))], errs[:5])

            # 어제(전날) 정산서 보기 — 달력 날짜 탭은 이 기기 화면만 바꾼다(읽기 전용 · Firestore 쓰기 없음)
            yday = (datetime.datetime.now(KST).date() - datetime.timedelta(days=1)).strftime("%Y-%m-%d")
            has_y = page.evaluate("(d) => !!document.querySelector('#kkcal2 .kcell[data-kkcal=\"' + d + '\"]')", yday)
            if has_y:
                page.click(f"#kkcal2 .kcell[data-kkcal='{yday}']")
                page.wait_for_timeout(600)
                y = page.evaluate(STATE_JS)
                st["prod_yday"] = yday
                st["prod_yday_cards"] = len(y["cards"])
                st["prod_yday_saved"] = sum(1 for c in y["cards"] if "kk26-saved" in c["fieldCls"])
                st["prod_yday_cands"] = sum(len(c["cands"]) for c in y["cards"])
                ok("★ 390 운영 어제(%s) 정산서 — 카드 %d장 · 카드마다 카톡 인라인 칸/저장 칩(저장 %d · 후보 %d) · 넘침/잘림 0"
                   % (yday, len(y["cards"]), st["prod_yday_saved"], st["prod_yday_cands"]),
                   len(y["cards"]) > 0 and all((c["fieldCls"] != "" and c["fieldInCard"]) for c in y["cards"])
                   and not y["overflow"] and not y["clipped"] and not y["docOverflowX"]
                   and all(not c["out"] for c in y["cards"]),
                   (len(y["cards"]), y["cards"][:3], y["overflow"], y["clipped"]))
                py = os.path.join(PREVIEW, "live_v26_390_prod_tab2_yday.png")
                page.evaluate("() => window.scrollTo(0, 0)")
                page.wait_for_timeout(150)
                page.screenshot(path=py); print("SHOT", py)
        ctx.close()

        # ══════════ 2. 라이브 ?v=26&mock=1 — 6명 검사 자료 ══════════
        errs_m = []
        ctxm = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                             locale="ko-KR", timezone_id="Asia/Seoul", service_workers="block",
                             permissions=["clipboard-read", "clipboard-write"])
        ctxm.add_init_script(seed_script())
        pm = ctxm.new_page()
        pm.on("console", lambda m: errs_m.append(m.text) if m.type == "error" else None)
        pm.on("pageerror", lambda e: errs_m.append("pageerror: " + str(e)))
        pm.goto(URL + "?v=26&mock=1&livecheck=" + str(int(time.time())), wait_until="load", timeout=60000)
        pm.wait_for_timeout(1200)
        ok("라이브 mock 모드 비밀번호 1515 로 열림", unlock(pm))
        pm.wait_for_timeout(800)
        m0 = pm.evaluate(STATE_JS)
        ok("★ 390 라이브 mock 1번 탭 — 카드 준비 · 📅 달력 토글 접힘 · 오늘 날짜", m0["toggle1"] is not None and m0["cal1"]["hidden"]
           and m0["todayRows"] >= 6, (m0["todayRows"], m0["toggle1"]))
        tab(pm, "statement", 800)
        m1 = pm.evaluate(STATE_JS)
        cm = {c["name"]: c for c in m1["cards"]}
        ok("★ 390 라이브 mock 2번 탭 — 카드 6장 · 스텔라 cand[] 2칩 · 하늘 6칩(2줄) · 루나 fallback 2칩 · 소라 fallback 1칩 · 마미 저장 칩",
           len(m1["cards"]) == 6 and [x["text"] for x in cm["스텔라"]["cands"]] == CAND_STELLA
           and len(cm["하늘"]["cands"]) == 6 and [x["text"] for x in cm["루나"]["cands"]] == ["박명옥루나", "루나공방"]
           and [x["text"] for x in cm["소라"]["cands"]] == ["김소라"] and "kk26-saved" in cm["마미"]["fieldCls"]
           and not m1["overflow"] and not m1["clipped"], (list(cm), cm.get("루나", {}).get("cands")))

        pm.click("#stmtList .stmt[data-key='k26e10'] .kk26-cand[data-cand='김승희콩타작 스텔라']")
        pm.wait_for_timeout(350)
        pm.click("#stmtList .stmt[data-key='k26e30'] .kk26-in")
        pm.fill("#stmtList .stmt[data-key='k26e30'] .kk26-in", "김미애")
        pm.wait_for_timeout(300)
        m2 = pm.evaluate(STATE_JS)
        cm2 = {c["name"]: c for c in m2["cards"]}
        ok("★ 390 라이브 mock — 후보 탭 → 저장 칩 + 🔄 AI 재발송 강조 · 미애 직접 입력 중(저장 전) · 넘침/잘림 0",
           "kk26-saved" in cm2["스텔라"]["fieldCls"] and "김승희콩타작 스텔라" in cm2["스텔라"]["fieldText"]
           and cm2["스텔라"]["ready"] and cm2["미애"]["fieldCls"].strip() == "kk26"
           and not m2["overflow"] and not m2["clipped"], (cm2["스텔라"], cm2["미애"]))
        p4 = os.path.join(PREVIEW, "live_v26_390_kakao.png")
        pm.evaluate("() => window.scrollTo(0, 0)")
        pm.wait_for_timeout(150)
        pm.screenshot(path=p4); print("SHOT", p4)
        pm.screenshot(path=os.path.join(PREVIEW, "live_v26_390_kakao_full.png"), full_page=True)

        pm.keyboard.press("Escape")
        pm.wait_for_timeout(250)
        pm.click("#kkcalToggle2")
        pm.wait_for_timeout(350)
        m3 = pm.evaluate(STATE_JS)
        ok("★ 390 라이브 mock 2번 탭 📅 달력 펼침 — 날짜 칸 28~31 · 오늘 선택 · 매출 있는 날 건수 표시 · 넘침/잘림 0",
           (not m3["cal2"]["hidden"]) and 28 <= m3["cal2"]["dayCount"] <= 31 and m3["cal2"]["sel"] == [TODAY]
           and m3["cal2"]["withCount"] >= 1 and not m3["overflow"] and not m3["clipped"] and m3["cal2"]["inView"],
           m3["cal2"])
        p5 = os.path.join(PREVIEW, "live_v26_390_cal_tab2.png")
        pm.evaluate("() => window.scrollTo(0, 0)")
        pm.wait_for_timeout(120)
        pm.screenshot(path=p5); print("SHOT", p5)

        # 1번 탭 달력 → 다른 날짜 탭 → 2번 탭 그날 정산서
        tab(pm, "input", 500)
        pm.click("#kkcalToggle1")
        pm.wait_for_timeout(350)
        pick_sel = pm.evaluate("""() => { const c = [...document.querySelectorAll('#kkcal1 .kcell[data-kkcal]')].find(x => x.getAttribute('data-kkcal') !== document.getElementById('stmtDate').value); return c ? c.getAttribute('data-kkcal') : ''; }""")
        pm.click(f"#kkcal1 .kcell[data-kkcal='{pick_sel}']")
        pm.wait_for_timeout(450)
        m4 = pm.evaluate(STATE_JS)
        ok("★ 390 라이브 mock 1번 탭 달력에서 %s 탭 → 2번 탭 전환 · 날짜 %s · 달력 닫힘 · 토스트" % (pick_sel, pick_sel),
           m4["currentTab"] == "statement" and m4["stmtDate"] == pick_sel and m4["cal1"]["hidden"]
           and "정산서로 이동" in m4["toastText"], (m4["currentTab"], m4["stmtDate"], m4["toastText"]))
        p6 = os.path.join(PREVIEW, "live_v26_390_cal_tab1_pick.png")
        pm.evaluate("() => window.scrollTo(0, 0)")
        pm.wait_for_timeout(120)
        pm.screenshot(path=p6); print("SHOT", p6)
        ok("390 라이브 mock 콘솔 오류 0", not [e for e in errs_m if "favicon" not in e], errs_m[:5])
        ctxm.close()

        # ══════════ 3. 라이브 320×568 (mock 시드) ══════════
        errs_320 = []
        ctx3 = b.new_context(viewport={"width": 320, "height": 568}, device_scale_factor=2,
                             locale="ko-KR", timezone_id="Asia/Seoul", service_workers="block")
        ctx3.add_init_script(seed_script())
        p3p = ctx3.new_page()
        p3p.on("console", lambda m: errs_320.append(m.text) if m.type == "error" else None)
        p3p.on("pageerror", lambda e: errs_320.append("pageerror: " + str(e)))
        p3p.goto(URL + "?v=26&mock=1&livecheck=" + str(int(time.time())), wait_until="load", timeout=60000)
        p3p.wait_for_timeout(1200)
        ok("320 라이브 mock 비밀번호 1515 로 열림", unlock(p3p))
        p3p.wait_for_timeout(800)
        tab(p3p, "statement", 800)
        s320 = p3p.evaluate(STATE_JS)
        ok("★ 320×568 라이브 2번 탭 — 카드 6장 · 가로 넘침 0 · 글자 잘림 0 · 카드 안 · 후보 칩 잘림/밖 넘침 0",
           len(s320["cards"]) == 6 and not s320["overflow"] and not s320["clipped"] and not s320["docOverflowX"]
           and all(not c["out"] and c["fieldInCard"] and all(x["inCard"] for x in c["cands"]) for c in s320["cards"]),
           (s320["overflow"], s320["clipped"], [c["name"] for c in s320["cards"] if c["out"]]))
        p7 = os.path.join(PREVIEW, "live_v26_320_kakao.png")
        p3p.screenshot(path=p7); print("SHOT", p7)
        p3p.screenshot(path=os.path.join(PREVIEW, "live_v26_320_kakao_full.png"), full_page=True)
        p3p.click("#kkcalToggle2")
        p3p.wait_for_timeout(350)
        c320 = p3p.evaluate(STATE_JS)
        ok("★ 320×568 라이브 📅 달력 펼침 — 28~31칸 · 가로 넘침 0 · 잘림 0 · 화면 안",
           (not c320["cal2"]["hidden"]) and 28 <= c320["cal2"]["dayCount"] <= 31 and not c320["overflow"]
           and not c320["clipped"] and not c320["docOverflowX"] and c320["cal2"]["inView"], (c320["cal2"], c320["overflow"], c320["clipped"]))
        p8 = os.path.join(PREVIEW, "live_v26_320_cal_tab2.png")
        p3p.evaluate("() => window.scrollTo(0, 0)")
        p3p.wait_for_timeout(120)
        p3p.screenshot(path=p8); print("SHOT", p8)
        ok("320 라이브 mock 콘솔 오류 0", not [e for e in errs_320 if "favicon" not in e], errs_320[:5])
        ctx3.close()

        # ══════════ 4. 운영 무변경 확인 ══════════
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
              open(os.path.join(LOGS, "test_v26_live_result.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    bad = [r for r in results if not r[1]]
    print(f"\n=== {len(results) - len(bad)}/{len(results)} 통과 ===")
    if bad:
        print("실패:")
        for n, _, d in bad:
            print(" -", n, "—", str(d)[:400])
        raise SystemExit(1)


if __name__ == "__main__":
    main()
