#!/usr/bin/env python3
"""서리놀이터 v37 — 배포 주소 읽기 전용 검사 (🔍 검색 카드 🧾 구매기록 날짜별 묶음)

· 라이브 index.html · sw.js md5 = 로컬 파일 md5 (v37 그대로 서빙)
· 라이브 sw.js 캐시 seori-sales-v37 · 옛 캐시 없음
· 운영 Firestore(dream-karrot-shop shops/seori) 쓰기 차단(Write/:commit/PATCH/PUT/DELETE abort)
  + 앞뒤 운영 스냅샷 md5 동일 (쓰기 0) — 데이터를 바꾸는 버튼은 누르지 않음
· 390×844 @2x 라이브 ?v=37 — 비밀번호 1515 로 열어 읽기만:
    · 검색 '라미': 카드 머리(🔴 CS 답변 필요 · 구매 N건 · XXX,XXX원 · 틱톡→카톡 같은 21px 900 제목)
    · 🧾 구매기록 — 날짜별(MM월 DD일 · 최신순) 한 줄씩 전부 · '외 N건' 없음 · '택배비/배송비' 문구 0
      각 줄: 날짜 · 번호(가격) · 총 N개 X원 · 📷사진갯수(운영 photo_items 와 일치)
    · 하단 누적 합계 '총 N개 · XXX,XXX원' (구매 배지 금액과 일치)
    · 사진 있는 날짜 줄 탭 → 그날 사진 갯수만큼 썸네일 펼침 · 사진 탭 → 크게 보기
· 캡처: work/_seori_v37_1230/live_search_390.png (+ live_search_390_photos.png · live_search_390_zoom.png)

실행:
  LD_LIBRARY_PATH=/workspace/.pwlibs/root/usr/lib/x86_64-linux-gnu:/workspace/.pwlibs/root/usr/lib \\
    python3 tests/test_v37_live_readonly.py
"""
import datetime
import hashlib
import json
import os
import re
import sys
import time

from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from altkey import alternate_key  # noqa: E402

URL = "https://jiwoncap1516-creator.github.io/seori-sales/"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PREVIEW = "/workspace/work/_seori_v37_1230"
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
  const body = document.getElementById('v35rBody');
  const card = body ? body.querySelector('.v35rcard') : null;
  const hist = card ? card.querySelector('.v35rhist') : null;
  const days = hist ? Array.from(hist.querySelectorAll('.v37d-day')).map(d => {
    const btn = d.querySelector('.v37d-btn');
    const ph = d.querySelector('.v37ph');
    return {
      d: d.getAttribute('data-d'),
      date: t(d.querySelector('.v37d-date')),
      sum: t(d.querySelector('.v37d-sum')),
      items: Array.from(d.querySelectorAll('.v37d-it')).map(x => t(x)),
      cnt: t(d.querySelector('.v37d-cnt')),
      isBtn: btn.tagName === 'BUTTON',
      exp: btn.getAttribute('aria-expanded'),
      phHidden: ph ? ph.hidden : null,
      phImgs: ph ? ph.querySelectorAll('img').length : 0,
    };
  }) : [];
  const cardTxt = t(card);
  const zoom = document.getElementById('v35Zoom');
  return {
    ver: de.getAttribute('data-ver'), scrollW: de.scrollWidth, vw, overflowN: overflow.length, overflow: overflow.slice(0, 8),
    pill: t(document.getElementById('netPillTx')),
    resShown: !document.getElementById('v35Results').hidden,
    title: t(document.getElementById('v35rTitle')),
    cards: body ? body.querySelectorAll('.v35rcard').length : 0,
    pills: card ? Array.from(card.querySelectorAll('.v35rpill')).map(t) : [],
    names: card ? Array.from(card.querySelectorAll('.v35rnm')).map(e => t(e) + '|' + getComputedStyle(e).fontSize + '|' + getComputedStyle(e).fontWeight) : [],
    nameOrder: card ? Array.from(card.querySelectorAll('.v35rnrow')).map(r => t(r.querySelector('.tag')) + ':' + t(r.querySelector('.v35rnm'))) : [],
    contact: card ? t(card.querySelector('.v35rrow')) : '',
    histHead: t(hist ? hist.querySelector('.v35rh-h') : null),
    histTotal: t(hist ? hist.querySelector('.v35rh-total') : null),
    cardTxt: cardTxt.slice(0, 3000),
    days,
    outside: /외\s*\d+\s*건/.test(cardTxt),
    feeWord: /택배비|배송비/.test(cardTxt),
    zoomShown: zoom ? !zoom.hidden : false,
    zoomTitle: t(document.getElementById('v35zTitle')),
    zoomCnt: t(document.getElementById('v35zCnt')),
    zoomImgs: document.getElementById('v35zBody') ? document.getElementById('v35zBody').querySelectorAll('img').length : 0,
    oldRowN: document.querySelectorAll('#v35rBody .v35rh-row').length,
  };
}
"""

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


def nrm(v):
    return re.sub(r"\s+", "", str(v if v is not None else "")).lower()


def group_entries(ents):
    """index.html groupEntries 와 같은 규칙 (날짜 하나의 entries 만 넘긴다)"""
    ents = sorted(ents, key=lambda a: (a.get("ts") or "", int(a.get("no") or 0), a["id"]))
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
                g["total"] += x["price"]
            if gK in groups:
                groups.remove(gK)
            for k, v in list(byT.items()):
                if v is gK:
                    byT[k] = g
            for k, v in list(byK.items()):
                if v is gK:
                    byK[k] = g
        else:
            g = gT or gK
        if not g:
            g = {"key": e["id"], "tiktok": "", "kakao": "", "entries": [], "total": 0}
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
    return groups


def expected_for(snap, qn, exclude_forms=()):
    """검색어 qn 으로 판매기록 카드에 잡히는 구매를 날짜별로 계산 — 화면 v37CardDays 와 같은 기준"""
    by_date = {}
    for k, v in snap.items():
        if k.startswith("entries|") and v:
            e = dict(v)
            e["id"] = e.get("id") or k.split("|", 1)[1]
            e.setdefault("price", 0)
            e.setdefault("no", 0)
            by_date.setdefault(v.get("date"), []).append(e)
    # 날짜별 사진 버킷: pk -> photo_items 문서 수(dataUrl 있는 것)
    photo_n = {}
    for k, v in snap.items():
        if k.startswith("photo_items|") and v and v.get("pk") and v.get("dataUrl"):
            photo_n[v["pk"]] = photo_n.get(v["pk"], 0) + 1
    days = {}
    total = 0
    for ds in sorted(by_date.keys(), reverse=True):
        for g in group_entries(by_date[ds]):
            hit = qn in nrm(g["tiktok"]) or qn in nrm(g["kakao"])
            if not hit:
                continue
            pk = ds + "|g:" + g["key"]
            day = days.setdefault(ds, {"date": ds, "count": 0, "total": 0, "items": [], "photos": photo_n.get(pk, 0)})
            for e in sorted(g["entries"], key=lambda a: (int(a.get("no") or 0), a.get("ts") or "")):
                day["count"] += 1
                day["total"] += int(e.get("price") or 0)
                total += int(e.get("price") or 0)
                day["items"].append("%d번(%s)" % (int(e.get("no") or 0), format(int(e.get("price") or 0), ",")))
    out = [days[d] for d in sorted(days.keys(), reverse=True)]
    return {"count": sum(d["count"] for d in out), "total": total, "days": out}


def ko_date(ds):
    p = ds.split("-")
    return "%d월 %d일" % (int(p[1]), int(p[2]))


IDB_COUNT_JS = r"""() => new Promise(res => {
  try {
    const rq = indexedDB.open('seori_photos_v1', 1);
    rq.onupgradeneeded = () => { try { rq.result.createObjectStore('buckets', {keyPath: 'pk'}); } catch (e) {} };
    rq.onsuccess = () => {
      const db = rq.result;
      try {
        if (!db.objectStoreNames.contains('buckets')) { db.close(); res(0); return; }
        const tx = db.transaction('buckets', 'readonly');
        const r = tx.objectStore('buckets').count();
        r.onsuccess = () => { db.close(); res(r.result); };
        r.onerror = () => { db.close(); res(-1); };
      } catch (e) { db.close(); res(-2); }
    };
    rq.onerror = () => res(-3);
  } catch (e) { res(-4); }
})"""


def pick_day_photo(page, d):
    page.locator('#v35rBody .v37d-day[data-d="%s"] .v37d-btn' % d).click()
    page.wait_for_timeout(450)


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
        exp = expected_for(before, "라미")
        print("라미 기대값 — 구매 %d건 %s원 · 날짜 %d일 · 사진 있는 날짜 %d일" % (
            exp["count"], format(exp["total"], ","), len(exp["days"]), sum(1 for d in exp["days"] if d["photos"])))
        ok("운영 라미 — 구매 %d건 · 날짜 %d일 (다중 날짜 확인)" % (exp["count"], len(exp["days"])),
           exp["count"] >= 10 and len(exp["days"]) >= 4, (exp["count"], len(exp["days"])))

        ctx = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                            locale="ko-KR", timezone_id="Asia/Seoul", service_workers="block")
        page = ctx.new_page()
        page.route("**/*", guard)
        page.on("console", lambda m: errs.append(m.text + " @ " + str((m.location or {}).get("url", ""))[:160]) if m.type == "error" else None)
        page.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
        page.goto(URL + "?v=37&livecheck=" + str(int(time.time())), wait_until="load", timeout=60000)
        page.wait_for_timeout(1500)

        src = page.evaluate("""async () => { const r = await fetch('./index.html?livecheck=' + Date.now(), {cache: 'no-store'}); return r.ok ? await r.text() : ('HTTP ' + r.status); }""") or ""
        sw_txt = page.evaluate("""async () => { const r = await fetch('./sw.js?livecheck=' + Date.now(), {cache: 'no-store'}); return r.ok ? await r.text() : ('HTTP ' + r.status); }""") or ""
        ok("★ GitHub Pages index.html md5 = 로컬 index.html md5 (v37 그대로 서빙)",
           hashlib.md5(src.encode("utf-8")).hexdigest() == md5_local_index,
           {"live": hashlib.md5(src.encode("utf-8")).hexdigest(), "local": md5_local_index})
        ok("★ GitHub Pages sw.js md5 = 로컬 sw.js md5", hashlib.md5(sw_txt.encode("utf-8")).hexdigest() == md5_local_sw,
           {"live": hashlib.md5(sw_txt.encode("utf-8")).hexdigest(), "local": md5_local_sw})
        ok("라이브 sw.js 캐시 = seori-sales-v37 · 옛 캐시 없음",
           "const CACHE = 'seori-sales-v37';" in sw_txt and all(f"seori-sales-v{n}" not in sw_txt for n in range(14, 37)),
           sw_txt[:200])
        ok("★ 라이브 index.html 이 v37 — data-ver · app-version · v37 마커(날짜 묶음 · 사진 펼침)",
           all(s in src for s in [
               'data-ver="v37"', '<meta name="app-version" content="v37">', "서리놀이터 정산서 v37",
               "function v37DayKo(", "function v37PhotoMap(", "function v37CardDays(", "function v37DayPhotosLive(",
               "v37d-day", "v37d-btn", "v37d-cnt", "v37ph", "v37ZoomOpen", "function v35SearchCardHtml(",
               "id=\"v35Top\"", "id=\"v35A4Btn\"", "id=\"csTabList\"", "id=\"v35RosenBtn\"",
           ]))
        # 검색 카드 함수 안에 옛 '외 N건' · 택배비 문구가 없는지 (다른 탭/함수는 그대로)
        card_fn = src[src.find("function v35SearchCardHtml("):src.find("function v35SearchClear(")]
        ok("검색 카드 함수 — '외 N건' · '택배비 무료/별도' 없음 · v37d-day 있음 · 옛 v35rh-row 없음",
           card_fn and "v37d-day" in card_fn and ("택배비 무료" not in card_fn) and ("원 별도" not in card_fn)
           and ('class="fee"' not in card_fn) and ('class="free"' not in card_fn)
           and ("외 '" not in card_fn) and ("v35rh-row" not in card_fn), card_fn[:200])
        # 다른 탭 UI 는 그대로
        ok("다른 탭 · AI 로젠송장 · 셀러 · CS · A4 코드 그대로",
           all(s in src for s in ["function v36FailCardHtml(", 'id="v35RosenSheet"', "function v35RosSend(",
                                  "function v34PaintSellerUI(", "function v35A4Build(", "🏷️ v32", 'id="stmtAll"']))

        opened = unlock(page)
        ok("운영 비밀번호 1515 로 열린다 (읽기만 — 데이터를 바꾸는 버튼은 누르지 않음)", opened,
           page.text_content("#pinMsg") if not opened else "")
        if opened:
            live = wait_until(lambda: page.evaluate(MEASURE_JS)["pill"] == "실시간", 30000, 300)
            # entries · photo_items(IndexedDB 버킷에 저장됨) · cs_items 실시간 스냅샷이 도착할 때까지 기다린다
            loaded = wait_until(lambda: page.evaluate("() => Object.keys(localStorage).some(k => k.indexOf('seori.entry.v1.') === 0)"), 30000, 300)
            photos_ok = wait_until(lambda: page.evaluate(IDB_COUNT_JS) > 0, 30000, 300)
            page.wait_for_timeout(1200)
            m0 = page.evaluate(MEASURE_JS)
            ok("★ 390 라이브 로드 — [🔄 ● 실시간] · entries/사진 로드 · data-ver=v37 · 넘침 0 · scrollW %d" % m0["scrollW"],
               live and loaded and photos_ok and m0["pill"] == "실시간" and m0["ver"] == "v37" and m0["scrollW"] <= 390 and m0["overflowN"] == 0, m0["overflow"])

            # ── 🔍 검색 '라미' ──
            page.fill("#v35Search", "라미")
            page.wait_for_timeout(1100)
            m = page.evaluate(MEASURE_JS)
            for _ in range(6):
                if any("CS" in x for x in m["pills"]): break
                page.wait_for_timeout(900)
                page.fill("#v35Search", "")
                page.fill("#v35Search", "라미")
                page.wait_for_timeout(900)
                m = page.evaluate(MEASURE_JS)
            ok("★ 검색 '라미' — 결과 카드 있음 · '%s' · 카드 %d" % (m["title"], m["cards"]),
               m["resShown"] and m["cards"] >= 1 and "검색 결과" in m["title"], (m["title"], m["cards"]))
            want_pill = "구매 %d건 · %s원" % (exp["count"], format(exp["total"], ","))
            ok("★ 카드 머리 — CS 배지 + '%s' (운영 일치)" % want_pill,
               any("CS" in x for x in m["pills"]) and want_pill in m["pills"], (m["pills"], want_pill))
            ok("★ 틱톡 → 카톡 같은 큰 제목 21px 900 — %s" % m["nameOrder"],
               m["nameOrder"] and m["nameOrder"][0].startswith("틱톡:라미")
               and any(x.startswith("카톡:") for x in m["nameOrder"])
               and all(n.endswith("|21px|900") for n in m["names"]), (m["nameOrder"], m["names"]))
            ok("연락처 박스 유지 — '%s'" % m["contact"][:60],
               ("📞" in m["contact"] or "🏠" in m["contact"]) or "주소·전화번호가 아직 없어요" in m["contact"], m["contact"])

            days = m["days"]
            exp_dates = [d["date"] for d in exp["days"]]
            ok("★ 날짜 묶음 %d줄 = 운영 라미 구매 날짜 %d일 전부 (최신순) · '외 N건' 0" % (len(days), len(exp_dates)),
               [x["d"] for x in days] == exp_dates and not m["outside"] and m["oldRowN"] == 0,
               ([x["d"] for x in days], exp_dates, m["outside"], m["oldRowN"]))

            bad = []
            for got, want in zip(days, exp["days"]):
                if got["date"] != ko_date(want["date"]): bad.append(("date", got["date"], ko_date(want["date"])))
                if got["items"] != want["items"]: bad.append(("items", got["d"], got["items"], want["items"]))
                if got["sum"] != "총 %d개 %s원" % (want["count"], format(want["total"], ",")): bad.append(("sum", got["d"], got["sum"]))
                want_cnt = ("📷%d" % want["photos"]) if want["photos"] else ""
                if got["cnt"] != want_cnt: bad.append(("cnt", got["d"], got["cnt"], want_cnt))
                if bool(want["photos"]) != bool(got["isBtn"]): bad.append(("btn", got["d"], got["isBtn"], want["photos"]))
            ok("★ 모든 날짜 줄 — 날짜 · 번호(가격) · 총 N개 X원 · 📷사진갯수(운영 photo_items) 일치",
               len(days) == len(exp["days"]) and len(days) > 0 and not bad, (len(days), len(exp["days"]), bad[:6]))

            tot_txt = "총 %d개 · %s원" % (exp["count"], format(exp["total"], ","))
            ok("★ 하단 누적 합계 '%s' · 헤더 '%s'" % (m["histTotal"], m["histHead"]),
               m["histTotal"] == tot_txt and m["histHead"].startswith("🧾 구매기록"), (m["histTotal"], m["histHead"], tot_txt))
            ok("★ 택배비/배송비 문구 0건 (검색 카드 안)", not m["feeWord"], m["cardTxt"][:300])
            ok("390 검색 결과 넘침 0 · scrollW %d" % m["scrollW"], m["scrollW"] <= 390 and m["overflowN"] == 0, m["overflow"])

            page.evaluate("() => { const p = document.getElementById('v35Results'); p.scrollTop = 0; }")
            page.wait_for_timeout(200)
            page.screenshot(path=os.path.join(PREVIEW, "live_search_390.png"))

            # ── 사진 있는 날짜 줄 → 펼침 → 크게 보기 ──
            ph_day = next((d for d in days if d["cnt"].startswith("📷")), None)
            ok("운영 라미 날짜 중 사진 있는 날짜 있음 (%s)" % (ph_day or "-"), bool(ph_day), [d["cnt"] for d in days])
            if ph_day:
                n_exp = int(ph_day["cnt"].replace("📷", ""))
                page.locator('#v35rBody .v37d-day[data-d="%s"] .v37d-btn' % ph_day["d"]).scroll_into_view_if_needed()
                page.wait_for_timeout(200)
                pick_day_photo(page, ph_day["d"])
                e1 = page.evaluate(MEASURE_JS)
                gd = next((x for x in e1["days"] if x["d"] == ph_day["d"]), None)
                ok("★ %s 줄 탭 → 사진 %d장 썸네일 펼침 (aria-expanded=true · img %d)" % (ph_day["date"], n_exp, gd["phImgs"] if gd else 0),
                   gd and gd["exp"] == "true" and gd["phHidden"] is False and gd["phImgs"] == n_exp, gd)
                ok("썸네일 img src 로드됨 (data:/http)",
                   page.evaluate("""() => { const im = Array.from(document.querySelectorAll('#v35rBody .v37d-day[data-d="%s"] .v37ph img')); return im.length > 0 && im.every(i => /^(data:|https?:)/.test(i.getAttribute('src')||'') && i.complete && i.naturalWidth > 0); }""" % ph_day["d"]))
                page.wait_for_timeout(350)
                page.screenshot(path=os.path.join(PREVIEW, "live_search_390_photos.png"))
                page.locator('#v35rBody .v37d-day[data-d="%s"] .v37ph button' % ph_day["d"]).first.click()
                page.wait_for_timeout(450)
                z = page.evaluate(MEASURE_JS)
                ok("★ 사진 탭 → 크게 보기 ('%s' · 전체 %d장 · img %d)" % (z["zoomTitle"], n_exp, z["zoomImgs"]),
                   z["zoomShown"] and z["zoomTitle"].startswith(ph_day["date"] + " · ") and z["zoomCnt"] == "전체 %d장" % n_exp
                   and z["zoomImgs"] == n_exp, (z["zoomTitle"], z["zoomCnt"], z["zoomImgs"]))
                page.screenshot(path=os.path.join(PREVIEW, "live_search_390_zoom.png"))
                page.click("#v35zX")
                page.wait_for_timeout(250)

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
              open(os.path.join(LOGS, "v37_live_results.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    sys.exit(0 if npass == len(results) else 1)


if __name__ == "__main__":
    main()
