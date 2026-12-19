#!/usr/bin/env python3
"""서리놀이터 v20 — 배포 주소 읽기 전용 검사

· 라이브 index.html · sw.js md5 = 로컬 파일 md5 (v20 그대로 서빙되는지)
· 라이브 sw.js 캐시 seori-sales-v20 · v20 슬림 검색바 마커 (.sbar · todaySbar · stmtSbar · custSbar ·
  todayQuery · stmtQuery · custSbarN) · v19/v18/v17/v16/v15/v13/v12 기능 마커 유지
· 비밀번호 1515 로 열어 1·2·3·4번 탭 읽기만 (데이터를 바꾸는 버튼은 Never 누른다 · 검색 입력은 로컬 필터만)
· 운영 Firestore(dream-karrot-shop shops/seori) 쓰기 차단(Write channel/:commit/PATCH/DELETE 요청 abort)
  + 앞뒤 문서 개수·id·지문(md5) 그대로인지 GET 으로만 확인 (쓰기 0)
· 390px — 3탭 검색바 40px·12px·sticky top 0 · 배지 = 목록 수 · 검색/✕ 원복 · 스크린샷
· 390/320 가로 넘침 0 · 콘솔 오류 0

실행:
  LD_LIBRARY_PATH=/workspace/.pwlibs/root/usr/lib/x86_64-linux-gnu:/workspace/.pwlibs/root/usr/lib \
    python3 tests/test_v20_live_readonly.py
"""
import datetime
import hashlib
import json
import os
import struct
import sys
import time
import urllib.request

from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from altkey import alternate_key  # noqa: E402

URL = "https://jiwoncap1516-creator.github.io/seori-sales/"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PREVIEW = os.path.join(ROOT, "_test", "v20_live")
LOGS = os.path.join(ROOT, "tests", "logs")
results = []
COLS = ["entries", "regulars", "addrs", "addrdb", "hiddenCards", "archives"]
KST = datetime.timezone(datetime.timedelta(hours=9))
TODAY = datetime.datetime.now(KST).date().strftime("%Y-%m-%d")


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


def _token(key):
    req = urllib.request.Request(
        "https://identitytoolkit.googleapis.com/v1/accounts:signUp?key=" + key,
        data=json.dumps({"returnSecureToken": True}).encode(),
        headers={"Content-Type": "application/json"})
    return json.loads(urllib.request.urlopen(req, timeout=15).read())["idToken"]


def _fs_get(u, tok):
    r = urllib.request.Request(u, headers={"Authorization": "Bearer " + tok})
    return json.loads(urllib.request.urlopen(r, timeout=15).read())


def rest_counts():
    key = alternate_key(ROOT)
    if not key:
        return None
    try:
        tok = _token(key)
        base = "https://firestore.googleapis.com/v1/projects/dream-karrot-shop/databases/(default)/documents/shops/seori"
        out = {}
        for col in COLS:
            docs = _fs_get(base + "/" + col + "?pageSize=300", tok).get("documents", [])
            out[col] = len(docs)
            out[col + "_ids"] = sorted(d["name"].split("/")[-1] for d in docs)
        return out
    except Exception as e:  # noqa: BLE001
        return {"error": str(e)}


def rest_fingerprint():
    key = alternate_key(ROOT)
    if not key:
        return None
    try:
        tok = _token(key)
        base = "https://firestore.googleapis.com/v1/projects/dream-karrot-shop/databases/(default)/documents/shops/seori"
        docs = {}
        for col in COLS:
            page_tok, items = None, []
            while True:
                u = base + "/" + col + "?pageSize=300" + (("&pageToken=" + page_tok) if page_tok else "")
                j = _fs_get(u, tok)
                items += j.get("documents", [])
                page_tok = j.get("nextPageToken")
                if not page_tok:
                    break
            for d in items:
                docs[col + "|" + d["name"].split("/")[-1]] = {"updateTime": d.get("updateTime", ""), "fields": d.get("fields", {})}
        for cfg in ("dayclose", "auth", "shopinfo", "prices", "reghidden"):
            try:
                d = _fs_get(base + "/config/" + cfg, tok)
                docs["config|" + cfg] = {"updateTime": d.get("updateTime", ""), "fields": d.get("fields", {})}
            except Exception:  # noqa: BLE001
                docs["config|" + cfg] = None
        blob = json.dumps(docs, sort_keys=True, ensure_ascii=False).encode("utf-8")
        return {"md5": hashlib.md5(blob).hexdigest(), "n": len(docs)}
    except Exception as e:  # noqa: BLE001
        return {"error": str(e)}


def fit(page):
    return page.evaluate(r"""() => {
      const de = document.documentElement;
      const over = [];
      document.querySelectorAll('body *').forEach(el => {
        const r = el.getBoundingClientRect();
        if (r.width === 0 || r.height === 0) return;
        if (getComputedStyle(el).visibility === 'hidden') return;
        if (r.right > window.innerWidth + 1.5 && !el.closest('.tabbar') && !el.closest('.photo-strip')) over.push((el.id ? '#' + el.id : el.className || el.tagName) + ':' + Math.round(r.right));
      });
      return { sw: de.scrollWidth, iw: window.innerWidth, over: over.slice(0, 8) };
    }""")


def tab(page, name, wait=700):
    page.click(f".tabbar .tb[data-tab='{name}']")
    page.wait_for_timeout(wait)


BAR_JS = r"""
(sel) => {
  const px = (v) => Math.round(v * 10) / 10;
  const bar = document.querySelector(sel);
  if (!bar) return null;
  const b = bar.getBoundingClientRect();
  const cs = getComputedStyle(bar);
  const inp = bar.querySelector('.sb-in');
  const nEl = bar.querySelector('.sb-n');
  const xEl = bar.querySelector('.sb-x');
  const ir = inp ? inp.getBoundingClientRect() : null;
  let phW = null;
  if (inp){
    const ics = getComputedStyle(inp);
    const c = document.createElement('canvas').getContext('2d');
    c.font = ics.fontWeight + ' ' + ics.fontSize + ' ' + ics.fontFamily;
    phW = Math.ceil(c.measureText(inp.getAttribute('placeholder') || '').width);
  }
  return {
    height: px(b.height), radius: cs.borderTopLeftRadius, position: cs.position, top: cs.top,
    zIndex: cs.zIndex, borderW: cs.borderTopWidth, borderC: cs.borderTopColor, bg: cs.backgroundColor,
    docTop: px(b.top + window.scrollY), boxTop: px(b.top), boxBottom: px(b.bottom),
    input: inp ? { id: inp.id, value: inp.value, placeholder: inp.getAttribute('placeholder'),
                   w: px(ir.width), phW: phW, fits: phW <= ir.width - 2 } : null,
    badge: nEl ? { id: nEl.id, text: nEl.textContent } : null,
    clearX: xEl ? { id: xEl.id, on: xEl.classList.contains('on') } : null
  };
}
"""


def sticky(page, sel):
    page.evaluate("""(sel) => { const bar = document.querySelector(sel);
      const r = bar.getBoundingClientRect(); window.scrollTo(0, Math.max(0, Math.ceil(r.top + window.scrollY))); }""", sel)
    page.wait_for_timeout(300)
    a = page.evaluate("""(sel) => { const r = document.querySelector(sel).getBoundingClientRect();
      return { top: Math.round(r.top * 10) / 10, y: Math.round(window.scrollY) }; }""", sel)
    ov = page.evaluate("""([sel, listSel]) => {
      const bar = document.querySelector(sel).getBoundingClientRect();
      const rows = [...document.querySelectorAll(listSel)].filter(el => {
        if (el.hidden) return false; const st = getComputedStyle(el); return st.display !== 'none';
      });
      const below = rows.filter(el => { const r = el.getBoundingClientRect(); return r.bottom > bar.bottom + 0.5 && r.top < window.innerHeight; });
      const first = below[0] ? below[0].getBoundingClientRect() : null;
      const under = rows.filter(el => { const r = el.getBoundingClientRect(); return r.top < bar.bottom - 0.5 && r.bottom > bar.top + 0.5; }).length;
      return { firstTop: first ? Math.round(first.top * 10) / 10 : null, barBottom: Math.round(bar.bottom * 10) / 10, under: under };
    }""", [sel, ["#todayList .entry", "#stmtList .stmt", "#custList .cust"][
        {"#todaySbar": 0, "#stmtSbar": 1, "#custSbar": 2}[sel]]])
    page.evaluate("(y) => window.scrollTo(0, y)", a["y"] + 160)
    page.wait_for_timeout(220)
    b = page.evaluate("""(sel) => { const r = document.querySelector(sel).getBoundingClientRect();
      return { top: Math.round(r.top * 10) / 10, y: Math.round(window.scrollY) }; }""", sel)
    page.evaluate("(y) => window.scrollTo(0, y)", a["y"])
    page.wait_for_timeout(220)
    return {"topAt": a["top"], "topAfter160": b["top"], "scrollY": a["y"], "overlap": ov,
            "stuck": abs(a["top"]) <= 0.5 and abs(b["top"]) <= 0.5}


def main():
    os.makedirs(PREVIEW, exist_ok=True)
    os.makedirs(LOGS, exist_ok=True)
    errs = []
    blocked = []
    before_rest = rest_counts()
    fp_before = rest_fingerprint()
    local_index = open(os.path.join(ROOT, "index.html"), "rb").read()
    local_sw = open(os.path.join(ROOT, "sw.js"), "rb").read()
    md5_local_index = hashlib.md5(local_index).hexdigest()
    md5_local_sw = hashlib.md5(local_sw).hexdigest()
    st = {}

    def guard(route):
        """운영 Firestore 쓰기 요청은 네트워크로 나가지 않게 차단 (읽기 전용 보장)"""
        req = route.request
        u, m = req.url, req.method
        if "firestore.googleapis.com" in u or "firebase" in u and "googleapis.com" in u:
            is_write = (m in ("PUT", "PATCH", "DELETE")
                        or ":commit" in u or "/Write/" in u or "/Write?" in u
                        or ":batchWrite" in u)
            if is_write:
                blocked.append(m + " " + u[:160])
                route.abort()
                return
        route.continue_()

    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                            locale="ko-KR", timezone_id="Asia/Seoul", service_workers="block")
        page = ctx.new_page()
        page.route("**/*", guard)
        page.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
        page.goto(URL + "?v=20&livecheck=" + str(int(time.time())), wait_until="load", timeout=60000)
        page.wait_for_timeout(1500)

        src = page.evaluate("""async () => {
            const r = await fetch('./index.html?livecheck=' + Date.now(), {cache: 'no-store'});
            return r.ok ? await r.text() : ('HTTP ' + r.status);
        }""") or ""
        sw_txt = page.evaluate("""async () => {
            const r = await fetch('./sw.js?livecheck=' + Date.now(), {cache: 'no-store'});
            return r.ok ? await r.text() : ('HTTP ' + r.status);
        }""") or ""
        ok("★ GitHub Pages index.html md5 = 로컬 index.html md5 (v20 그대로 서빙)",
           hashlib.md5(src.encode("utf-8")).hexdigest() == md5_local_index,
           {"live": hashlib.md5(src.encode("utf-8")).hexdigest(), "local": md5_local_index})
        ok("★ GitHub Pages sw.js md5 = 로컬 sw.js md5",
           hashlib.md5(sw_txt.encode("utf-8")).hexdigest() == md5_local_sw,
           {"live": hashlib.md5(sw_txt.encode("utf-8")).hexdigest(), "local": md5_local_sw})
        ok("라이브 sw.js 캐시 = seori-sales-v20 · 옛 v19~v14 캐시 없음 · 아이콘 ?v=14 ASSETS 유지",
           "const CACHE = 'seori-sales-v20';" in sw_txt
           and all(f"seori-sales-v{n}" not in sw_txt for n in (19, 18, 17, 16, 15, 14))
           and all((f"'./{f}?v=14'") in sw_txt for f in
                   ["manifest.webmanifest", "icon-192.png", "icon-512.png", "icon-512-maskable.png", "icon-180.png"]),
           sw_txt[:300])
        ok("★ 라이브 index.html 이 v20 — .sbar CSS · 3탭 마크업(todaySbar·stmtSbar·custSbar) · 필터(todayQuery·todayHit·stmtQuery·stmtHit·custSbarN)",
           all(s in src for s in [
               "position:-webkit-sticky;position:sticky;top:0;z-index:16;",
               "height:40px;margin:6px 0 8px;padding:0 5px 0 10px;",
               "border-radius:12px;border:1.5px solid var(--green);background:#fff;box-shadow:var(--shadow);",
               ".sbar{height:38px;padding:0 4px 0 8px;gap:4px;}",
               'id="todaySbar"', 'id="todaySearch"', 'id="todaySbarN"', 'id="todaySearchX"',
               'id="stmtSbar"', 'id="stmtSearch"', 'id="stmtSbarN"', 'id="stmtSearchX"',
               'id="custSbar"', 'id="custSearch"', 'id="custSbarN"', 'id="custSearchX"',
               'placeholder="이름 · 틱톡 · 카톡 · 번호 검색"',
               'placeholder="손님 이름 · 틱톡 · 카톡 검색"',
               "var todayQuery = '';", "function todayHit(e, q)", "var stmtQuery = '';", "function stmtHit(g, q)",
               "if ($('#todaySbarN')) $('#todaySbarN').textContent = list.length + '건';",
               "if ($('#stmtSbarN')) $('#stmtSbarN').textContent = groups.length + '명';",
               "if ($('#custSbarN')) $('#custSbarN').textContent = (q ? shown : custGroups.length) + '명';",
               "var allGroups = groupEntries(list).sort(function(a, b){",
               "$('#stmtPeople').textContent = allGroups.length + '명';"]), "")
        ok("★ 라이브 index.html 이 v19 기능 유지 (IndexedDB 사진 영구 저장 마커)",
           all(s in src for s in ["var PH_DB_NAME = 'seori_photos_v1';", "var PH_DB_STORE = 'buckets';",
                                  "function phDBOpen()", "function phPersistKeys()", "function phClearIDB()",
                                  "function phRestoreFromIDB()", "indexedDB.open(PH_DB_NAME, 1)",
                                  "createObjectStore(PH_DB_STORE, { keyPath: 'pk' })",
                                  "objectStore(PH_DB_STORE).getAll()", "objectStore(PH_DB_STORE).clear()"]), "")
        ok("★ 라이브 index.html 이 v18 기능 유지 (복구 보호 · g.key 사진 키 · refreshPhotosForDate · cleanupPhotosAfterDelete · remapPhotosAfterRestore · kUnit · ellipsizeCol · 320 헤더)",
           all(s in src for s in ["var RESTORE_GUARD_UNTIL = 0;", "function askSnapRestore(gone)",
                                  "function restoreRemovedBy(src, date)", "확인 — 되돌리기",
                                  "if (g && g.key) return d + '|g:' + String(g.key);", "function refreshPhotosForDate(ds, rebuild)",
                                  "function cleanupPhotosAfterDelete(de, gOld, oldPk)", "function clearSessionPhotos()",
                                  "function remapPhotosAfterRestore(ds, oldBuckets)", "var COL_SEQ = {};",
                                  "function entryKeyOf(e)", "var p = kUnit(rawP);", "if (n < 1000) return num(n) + '원';",
                                  "function ellipsizeCol(ctx, text, maxW)", "ellipsizeCol(ctx, headTxt, headMax)",
                                  ".brand-t h1{font-size:15.5px;}", ".top-sum b{font-size:14px;}"]), "")
        ok("라이브 index.html 이 기존 기능 유지(v17 매출 복구 상자·번호 무결성 · v16 골드 칩 · v15 달력 · v13 콜라주 · v12 사진/버튼)",
           all(s in src for s in ['id="restoreBox"', 'function restoreEntrySnapshot(src, opts)', 'function noNormMap(rows)',
                                  'function normalizeDayNos(ds)', 'function syncNextNo()', 'function applyTodayBackup(src, ds)',
                                  'background:#FFF6DF;border:2px solid #D9A84E;color:#3A2A12;', 'id="todayCard"', 'id="calGrid"',
                                  'function saleShortAmt(n)', 'function buildCollage(g)', 'function colInvalidate(pk)',
                                  'function phSort(list)', 'id="todayActs"', 'id="confirmSheet"', './manifest.webmanifest?v=14']), "")

        # 아이콘·manifest 서빙
        for f, sz in {"icon-180.png": 180, "icon-192.png": 192, "icon-512.png": 512}.items():
            url = URL + f + "?v=14"
            try:
                req = urllib.request.Request(url, headers={"Cache-Control": "no-cache"})
                with urllib.request.urlopen(req, timeout=20) as r:
                    status, ctype, data = r.status, r.headers.get("Content-Type", ""), r.read()
            except Exception as e:  # noqa: BLE001
                status, ctype, data = "ERR " + str(e), "", b""
            md5_live = hashlib.md5(data).hexdigest() if data else ""
            md5_loc = hashlib.md5(open(os.path.join(ROOT, f), "rb").read()).hexdigest()
            dims = None
            if len(data) > 24 and data[:8] == b"\x89PNG\r\n\x1a\n":
                w, h = struct.unpack(">II", data[16:24])
                dims = "%dx%d" % (w, h)
            ok(f"GitHub Pages {f}?v=14 HTTP 200 · image/png · {sz}x{sz} · md5 = 로컬",
               status == 200 and "image/png" in ctype and dims == f"{sz}x{sz}" and md5_live == md5_loc,
               {"status": status, "type": ctype, "dims": dims})

        opened = unlock(page)
        ok("비밀번호 1515 로 열린다 (읽기만 — 데이터를 바꾸는 버튼은 누르지 않음)", opened,
           page.text_content("#pinMsg") if not opened else "")
        if opened:
            page.wait_for_timeout(2500)
            page.evaluate("() => window.scrollTo(0, 0)")
            page.wait_for_timeout(250)

            # ── 1번 탭 ───────────────────────────────────────────────
            b1 = page.evaluate(BAR_JS, "#todaySbar")
            t1 = page.evaluate(r"""() => {
              const q = (s) => document.querySelector(s);
              const t = (el) => el ? el.textContent.replace(/\s+/g, ' ').trim() : '';
              return { rows: document.querySelectorAll('#todayList .entry').length,
                       count: t(q('#todayCount')), badge: t(q('#todaySbarN')), val: q('#todaySearch').value,
                       xOn: q('#todaySearchX').classList.contains('on'),
                       firstNo: (q('#todayList .entry .tc-no') || {}).textContent || '',
                       saveTxt: t(q('#btnTodaySave')), resetTxt: t(q('#btnTodayReset')), restoreTxt: t(q('#btnTodayRestore')) };
            }""")
            st["tab1"] = {"bar": b1, "state": t1}
            ok("390 1번 탭 — .sbar 40px · 12px · sticky top 0 z 16 · 진초록 테두리 · 흰 바탕",
               b1 and b1["height"] == 40 and b1["radius"] == "12px" and b1["position"] == "sticky"
               and b1["top"] == "0px" and b1["zIndex"] == "16" and b1["borderC"] == "rgb(28, 107, 76)"
               and b1["bg"] == "rgb(255, 255, 255)" and b1["borderW"] in ("1px", "1.5px"), b1)
            ok("390 1번 탭 — 배지 = 오늘 등록 건수 · 헤더 = N건 · 💾 저장/초기화/↩️ 복구 버튼 그대로 · 플레이스홀더 잘림 없음",
               b1["badge"]["text"] == f"{t1['rows']}건" and t1["count"] == f"{t1['rows']}건"
               and t1["saveTxt"] == "💾 저장" and t1["resetTxt"] == "초기화" and t1["restoreTxt"] == "↩️ 복구"
               and b1["input"]["placeholder"] == "이름 · 틱톡 · 카톡 · 번호 검색" and b1["input"]["fits"], (t1, b1["badge"]))
            s1 = sticky(page, "#todaySbar")
            st["tab1"]["sticky"] = s1
            ok("390 1번 탭 — 스크롤 시 상단 고정 (top 0 · 160px 더 내려도 top 0) · 붙은 뒤 첫 줄과 겹침 없음",
               s1["stuck"] and (s1["overlap"]["firstTop"] is None
                                or s1["overlap"]["firstTop"] >= s1["overlap"]["barBottom"] + 2), s1)
            page.screenshot(path=os.path.join(PREVIEW, "live_v20_390_tab1_sticky.png"))
            print("SHOT", os.path.join(PREVIEW, "live_v20_390_tab1_sticky.png"))
            if t1["rows"] > 0 and t1["firstNo"].strip():
                qr = t1["firstNo"].strip()
                page.fill("#todaySearch", qr)
                page.wait_for_timeout(300)
                sr = page.evaluate(r"""() => ({
                  rows: document.querySelectorAll('#todayList .entry').length,
                  badge: document.querySelector('#todaySbarN').textContent,
                  count: document.querySelector('#todayCount').textContent,
                  xOn: document.querySelector('#todaySearchX').classList.contains('on'),
                  nos: [...document.querySelectorAll('#todayList .entry .tc-no')].map(e => e.textContent.trim())
                })""")
                ok(f"390 1번 탭 검색 `{qr}` → 번호가 일치하는 줄만 · 배지 N건 · 헤더 `N건 찾음` · ✕ 초록",
                   sr["rows"] >= 1 and all(qr in n for n in sr["nos"]) and sr["badge"] == f"{sr['rows']}건"
                   and sr["count"] == f"{sr['rows']}건 찾음" and sr["xOn"], sr)
                page.evaluate("(y) => window.scrollTo(0, y)", s1["scrollY"])
                page.wait_for_timeout(200)
                page.screenshot(path=os.path.join(PREVIEW, "live_v20_390_tab1_search.png"))
                print("SHOT", os.path.join(PREVIEW, "live_v20_390_tab1_search.png"))
                page.evaluate("() => window.scrollTo(0, 0)")
            page.fill("#todaySearch", "zzzz")
            page.wait_for_timeout(300)
            sz = page.evaluate(r"""() => ({
              rows: document.querySelectorAll('#todayList .entry').length,
              badge: document.querySelector('#todaySbarN').textContent,
              empty: (document.querySelector('#todayList .empty') || {}).textContent || '' })""")
            ok("390 1번 탭 없는 말 `zzzz` → 0건 · 배지 0건 · 빈 안내 `찾는 내역이 없어요`",
               sz["rows"] == 0 and sz["badge"] == "0건" and "찾는 내역이 없어요" in sz["empty"], sz)
            page.click("#todaySearchX")
            page.wait_for_timeout(300)
            sx = page.evaluate(r"""() => ({
              rows: document.querySelectorAll('#todayList .entry').length,
              badge: document.querySelector('#todaySbarN').textContent,
              val: document.querySelector('#todaySearch').value,
              xOn: document.querySelector('#todaySearchX').classList.contains('on') })""")
            ok("390 1번 탭 ✕ → 입력 비움 · 오늘 건수 원복 · 배지 원복 · ✕ 꺼짐",
               sx["val"] == "" and sx["rows"] == t1["rows"] and sx["badge"] == f"{t1['rows']}건" and not sx["xOn"], sx)
            f1 = fit(page)
            ok("390 1번 탭 가로 넘침 0", f1["sw"] <= 390 and not f1["over"], f1)

            # ── 2번 탭 ───────────────────────────────────────────────
            tab(page, "statement")
            b2 = page.evaluate(BAR_JS, "#stmtSbar")
            t2 = page.evaluate(r"""() => {
              const q = (s) => document.querySelector(s);
              return { cards: document.querySelectorAll('#stmtList .stmt').length,
                       badge: q('#stmtSbarN').textContent, people: q('#stmtPeople').textContent,
                       count: q('#stmtCount').textContent, total: q('#stmtTotal').textContent,
                       final: q('#stmtFinal').textContent,
                       firstName: ((q('#stmtList .stmt .cust-name') || {}).textContent || '').trim() };
            }""")
            st["tab2"] = {"bar": b2, "state": t2}
            ok("390 2번 탭 — .sbar 40px · 12px · sticky · 배지 = 손님 수 · 배지/헤더 구성 동일 · 플레이스홀더 잘림 없음",
               b2 and b2["height"] == 40 and b2["radius"] == "12px" and b2["position"] == "sticky"
               and b2["badge"]["text"] == t2["people"] and b2["input"]["placeholder"] == "손님 이름 · 틱톡 · 카톡 검색"
               and b2["input"]["fits"], (b2, t2["people"]))
            s2 = sticky(page, "#stmtSbar")
            st["tab2"]["sticky"] = s2
            ok("390 2번 탭 — 스크롤 시 상단 고정 · 붙은 뒤 첫 카드와 겹침 없음",
               s2["stuck"] and (s2["overlap"]["firstTop"] is None
                                or s2["overlap"]["firstTop"] >= s2["overlap"]["barBottom"] + 2), s2)
            page.screenshot(path=os.path.join(PREVIEW, "live_v20_390_tab2_sticky.png"))
            print("SHOT", os.path.join(PREVIEW, "live_v20_390_tab2_sticky.png"))
            page.evaluate("() => window.scrollTo(0, 0)")
            if t2["cards"] > 0 and t2["firstName"]:
                qn = t2["firstName"]
                page.fill("#stmtSearch", qn)
                page.wait_for_timeout(300)
                sr = page.evaluate(r"""() => ({
                  cards: document.querySelectorAll('#stmtList .stmt').length,
                  names: [...document.querySelectorAll('#stmtList .stmt .cust-name')].map(e => e.textContent),
                  badge: document.querySelector('#stmtSbarN').textContent,
                  people: document.querySelector('#stmtPeople').textContent,
                  count: document.querySelector('#stmtCount').textContent,
                  total: document.querySelector('#stmtTotal').textContent,
                  final: document.querySelector('#stmtFinal').textContent,
                  xOn: document.querySelector('#stmtSearchX').classList.contains('on') })""")
                ok(f"390 2번 탭 검색 `{qn}` → 해당 손님 카드만 · 배지 N명 · 하루 요약 숫자(손님·건수·합계)는 전체 그대로 · ✕ 초록",
                   sr["cards"] >= 1 and all(qn.lower() in n.lower() for n in sr["names"])
                   and sr["badge"] == f"{sr['cards']}명" and sr["people"] == t2["people"]
                   and sr["count"] == t2["count"] and sr["total"] == t2["total"] and sr["final"] == t2["final"]
                   and sr["xOn"], sr)
                page.screenshot(path=os.path.join(PREVIEW, "live_v20_390_tab2_search.png"))
                print("SHOT", os.path.join(PREVIEW, "live_v20_390_tab2_search.png"))
            page.fill("#stmtSearch", "zzzz")
            page.wait_for_timeout(300)
            sz = page.evaluate(r"""() => ({
              cards: document.querySelectorAll('#stmtList .stmt').length,
              badge: document.querySelector('#stmtSbarN').textContent,
              people: document.querySelector('#stmtPeople').textContent,
              total: document.querySelector('#stmtTotal').textContent,
              empty: (document.querySelector('#stmtList .empty') || {}).textContent || '' })""")
            ok("390 2번 탭 없는 말 `zzzz` → 0명 · 배지 0명 · 빈 안내 `찾는 손님이 없어요` · 요약 그대로",
               sz["cards"] == 0 and sz["badge"] == "0명" and sz["people"] == t2["people"]
               and sz["total"] == t2["total"] and "찾는 손님이 없어요" in sz["empty"], sz)
            page.click("#stmtSearchX")
            page.wait_for_timeout(300)
            sx = page.evaluate(r"""() => ({
              cards: document.querySelectorAll('#stmtList .stmt').length,
              badge: document.querySelector('#stmtSbarN').textContent,
              val: document.querySelector('#stmtSearch').value,
              xOn: document.querySelector('#stmtSearchX').classList.contains('on') })""")
            ok("390 2번 탭 ✕ → 입력 비움 · 카드 원복 · 배지 원복 · ✕ 꺼짐",
               sx["val"] == "" and sx["cards"] == t2["cards"] and sx["badge"] == t2["people"] and not sx["xOn"], sx)
            f2 = fit(page)
            ok("390 2번 탭 가로 넘침 0", f2["sw"] <= 390 and not f2["over"], f2)

            # ── 3번 탭 ───────────────────────────────────────────────
            tab(page, "customers")
            b3 = page.evaluate(BAR_JS, "#custSbar")
            t3 = page.evaluate(r"""() => ({
              all: document.querySelectorAll('#custList .cust').length,
              shown: [...document.querySelectorAll('#custList .cust')].filter(c => !c.hidden).length,
              badge: document.querySelector('#custSbarN').textContent,
              head: document.querySelector('#custCount').textContent,
              oldWrap: !!document.querySelector('#tab-customers .searchwrap'),
              firstName: ((document.querySelector('#custList .cust:not([hidden]) .cust-name') || {}).textContent || '').trim()
            })""")
            st["tab3"] = {"bar": b3, "state": t3}
            ok("390 3번 탭 — 옛 searchwrap → .sbar (40px · 12px · sticky · custSearch/custSearchX 유지 · 배지 = 고객 수 · 문구 통일)",
               b3 and not t3["oldWrap"] and b3["height"] == 40 and b3["radius"] == "12px"
               and b3["position"] == "sticky" and b3["input"]["id"] == "custSearch"
               and b3["clearX"]["id"] == "custSearchX"
               and b3["input"]["placeholder"] == "손님 이름 · 틱톡 · 카톡 검색" and b3["input"]["fits"]
               and b3["badge"]["text"] == f"{t3['all']}명", (b3, t3))
            s3 = sticky(page, "#custSbar")
            st["tab3"]["sticky"] = s3
            ok("390 3번 탭 — 스크롤 시 상단 고정 (top 0 · 160px 더 내려도 top 0) · 첫 카드와 겹침 없음",
               s3["stuck"] and (s3["overlap"]["firstTop"] is None
                                or s3["overlap"]["firstTop"] >= s3["overlap"]["barBottom"] + 2), s3)
            page.screenshot(path=os.path.join(PREVIEW, "live_v20_390_tab3_sticky.png"))
            print("SHOT", os.path.join(PREVIEW, "live_v20_390_tab3_sticky.png"))
            page.evaluate("() => window.scrollTo(0, 0)")
            if t3["shown"] > 0 and t3["firstName"]:
                qc = t3["firstName"]
                page.fill("#custSearch", qc)
                page.wait_for_timeout(300)
                sr = page.evaluate(r"""() => ({
                  shown: [...document.querySelectorAll('#custList .cust')].filter(c => !c.hidden).length,
                  names: [...document.querySelectorAll('#custList .cust')].filter(c => !c.hidden).map(c => c.querySelector('.cust-name').textContent),
                  badge: document.querySelector('#custSbarN').textContent,
                  head: document.querySelector('#custCount').textContent,
                  xOn: document.querySelector('#custSearchX').classList.contains('on') })""")
                ok(f"390 3번 탭 검색 `{qc}` → 보이는 카드 = 배지 N명 · 헤더 `N명 찾음` · ✕ 초록",
                   sr["shown"] >= 1 and sr["badge"] == f"{sr['shown']}명" and sr["head"] == f"{sr['shown']}명 찾음"
                   and sr["xOn"], sr)
                page.screenshot(path=os.path.join(PREVIEW, "live_v20_390_tab3_search.png"))
                print("SHOT", os.path.join(PREVIEW, "live_v20_390_tab3_search.png"))
            page.fill("#custSearch", "zzzz")
            page.wait_for_timeout(300)
            sz = page.evaluate(r"""() => ({
              shown: [...document.querySelectorAll('#custList .cust')].filter(c => !c.hidden).length,
              badge: document.querySelector('#custSbarN').textContent,
              head: document.querySelector('#custCount').textContent,
              nohit: !!document.querySelector('#custNoHit') })""")
            ok("390 3번 탭 없는 말 `zzzz` → 0명 · 배지 0명 · 빈 안내 · 헤더 0명 찾음",
               sz["shown"] == 0 and sz["badge"] == "0명" and sz["head"] == "0명 찾음" and sz["nohit"], sz)
            page.click("#custSearchX")
            page.wait_for_timeout(300)
            sx = page.evaluate(r"""() => ({
              shown: [...document.querySelectorAll('#custList .cust')].filter(c => !c.hidden).length,
              badge: document.querySelector('#custSbarN').textContent,
              val: document.querySelector('#custSearch').value,
              xOn: document.querySelector('#custSearchX').classList.contains('on') })""")
            ok("390 3번 탭 ✕ → 입력 비움 · 고객 카드 원복 · 배지 원복 · ✕ 꺼짐",
               sx["val"] == "" and sx["shown"] == t3["all"] and sx["badge"] == f"{t3['all']}명" and not sx["xOn"], sx)
            f3 = fit(page)
            ok("390 3번 탭 가로 넘침 0", f3["sw"] <= 390 and not f3["over"], f3)

            # ── 4번 탭(매출) ────────────────────────────────────────
            tab(page, "sales")
            st["tab4"] = page.evaluate(r"""() => ({ amt: document.querySelector('#todayAmt').textContent.replace(/\s+/g, '') })""")
            f4 = fit(page)
            ok("390 4번 탭(매출) — 오늘 매출 표시 · 가로 넘침 0",
               f4["sw"] <= 390 and not f4["over"] and "원" in st["tab4"]["amt"], (st["tab4"], f4))

            # 새로고침 뒤에도 3탭 검색바 정상 (읽기만)
            page.reload(wait_until="load")
            page.wait_for_timeout(1500)
            unlock(page)
            page.wait_for_timeout(1500)
            rb = page.evaluate(BAR_JS, "#todaySbar")
            ok("라이브 reload 뒤 1번 탭 검색바 40px 그대로 · 콘솔 오류 없음",
               rb and rb["height"] == 40 and rb["position"] == "sticky"
               and not [e for e in errs if "favicon" not in e], errs[:5])
            ok("390 콘솔 오류 0", not [e for e in errs if "favicon" not in e], errs[:5])
        ctx.close()

        # ── 320px — 가로 넘침 0 · 검색바 38px ─────────────────────────
        errs2 = []
        ctx2 = b.new_context(viewport={"width": 320, "height": 740}, device_scale_factor=2,
                             locale="ko-KR", timezone_id="Asia/Seoul", service_workers="block")
        p2 = ctx2.new_page()
        p2.route("**/*", guard)
        p2.on("console", lambda m: errs2.append(m.text) if m.type == "error" else None)
        p2.on("pageerror", lambda e: errs2.append("pageerror: " + str(e)))
        p2.goto(URL + "?v=20&livecheck=" + str(int(time.time())), wait_until="load", timeout=60000)
        p2.wait_for_timeout(1500)
        if unlock(p2):
            p2.wait_for_timeout(2500)
            rb1 = p2.evaluate(BAR_JS, "#todaySbar")
            ok("320 1번 탭 — 검색바 38px · 12px · 플레이스홀더 잘림 없음", rb1 and rb1["height"] == 38
               and rb1["radius"] == "12px" and rb1["input"]["fits"], rb1)
            shot = os.path.join(PREVIEW, "live_v20_320_tab1.png")
            p2.screenshot(path=shot)
            print("SHOT", shot)
            fh = fit(p2)
            ok("320 1번 탭 가로 넘침 0", fh["sw"] <= 320 and not fh["over"], fh)
            for tname, bsel in (("statement", "#stmtSbar"), ("customers", "#custSbar"), ("sales", None)):
                tab(p2, tname, 800)
                fh = fit(p2)
                ok(f"320 탭 '{tname}' 가로 넘침 0", fh["sw"] <= 320 and not fh["over"], fh)
                if bsel:
                    rb = p2.evaluate(BAR_JS, bsel)
                    ok(f"320 탭 '{tname}' 검색바 38px · 플레이스홀더 잘림 없음",
                       rb and rb["height"] == 38 and rb["input"]["fits"], rb)
            ok("320 콘솔 오류 0", not [e for e in errs2 if "favicon" not in e], errs2[:5])
        else:
            ok("320 비밀번호 1515 로 열림", False, "")
        ctx2.close()
        b.close()

    ok("★ 운영 Firestore 쓰기 차단 — 이 검사에서 차단된 쓰기 요청 0건 (읽기 전용)",
       len(blocked) == 0, blocked[:5])
    after_rest = rest_counts()
    fp_after = rest_fingerprint()
    ok("★ 운영 Firestore shops/seori — 검사 앞뒤 문서 개수·id 그대로",
       before_rest == after_rest and isinstance(before_rest, dict) and "error" not in before_rest,
       {"before": before_rest and {k: v for k, v in before_rest.items() if not k.endswith("_ids")},
        "after": after_rest and {k: v for k, v in after_rest.items() if not k.endswith("_ids")}})
    ok("★ 운영 Firestore shops/seori — 검사 앞뒤 지문(md5) 동일 (쓰기 0)",
       fp_before == fp_after and isinstance(fp_before, dict) and "error" not in fp_before,
       {"before": fp_before, "after": fp_after})

    json.dump({"results": results, "state": st, "blocked": blocked},
              open(os.path.join(LOGS, "test_v20_live_result.json"), "w"), ensure_ascii=False, indent=1)
    bad = [r for r in results if not r[1]]
    print(f"\n=== {len(results) - len(bad)}/{len(results)} 통과 ===")
    if bad:
        print("실패:")
        for n, _, d in bad:
            print(" -", n, "—", str(d)[:300])
        raise SystemExit(1)


if __name__ == "__main__":
    main()
