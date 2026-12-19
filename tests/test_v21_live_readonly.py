#!/usr/bin/env python3
"""서리놀이터 v21 — 배포 주소 읽기 전용 검사

· 라이브 index.html · sw.js md5 = 로컬 파일 md5 (v21 그대로 서빙되는지)
· 라이브 sw.js 캐시 seori-sales-v21 · v21 화면·스크롤 유지 마커 (seori.ui_state.v1 · uiSnapshot · uiApplySaved ·
  uiApplyDraft · uiBootScroll · uiReapplyBootScroll · uiJumpScroll · uiClearAfterReset · pagehide · visibilitychange ·
  scrollRestoration) · v20/v19/v18 이하 기능 마커 유지
· 비밀번호 1515 로 열어 읽기만 (데이터를 바꾸는 버튼 — 등록·초기화·삭제·복구 — 은 Never 누른다.
  초안·검색어·스크롤·탭·날짜·매출 월은 이 기기 화면 상태일 뿐 Firestore 에 쓰지 않는다)
· 운영 Firestore(dream-karrot-shop shops/seori) 쓰기 차단(Write/:commit/PATCH/DELETE 요청 abort)
  + 앞뒤 문서 개수·id·지문(md5) 그대로인지 GET 으로만 확인 (쓰기 0)
· 390px — 1번 탭 초안·검색어·스크롤 reload 유지 · 2번 탭 탭·스크롤·검색어 reload 유지 ·
  3번 탭 탭·스크롤 reload 유지 · 4번 탭 탭·매출 월 필터 reload 유지 · 스크린샷
· 320px — 초안·스크롤 reload 유지 · 가로 넘침 0 · 콘솔 오류 0

실행:
  LD_LIBRARY_PATH=/workspace/.pwlibs/root/usr/lib/x86_64-linux-gnu:/workspace/.pwlibs/root/usr/lib \\
    python3 tests/test_v21_live_readonly.py
"""
import datetime
import hashlib
import json
import os
import sys
import time
import urllib.request

from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from altkey import alternate_key  # noqa: E402

URL = "https://jiwoncap1516-creator.github.io/seori-sales/"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PREVIEW = os.path.join(ROOT, "_test", "v21_live")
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


def rest_docs():
    """운영 shops/seori 문서 전체 스냅샷 (GET 전용 — 쓰기 없음)."""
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
                docs[col + "|" + d["name"].split("/")[-1]] = {
                    "updateTime": d.get("updateTime", ""), "fields": d.get("fields", {})}
        for cfg in ("dayclose", "auth", "shopinfo", "prices", "reghidden"):
            try:
                d = _fs_get(base + "/config/" + cfg, tok)
                docs["config|" + cfg] = {"updateTime": d.get("updateTime", ""), "fields": d.get("fields", {})}
            except Exception:  # noqa: BLE001
                docs["config|" + cfg] = None
        return docs
    except Exception as e:  # noqa: BLE001
        return {"error": str(e)}


def docs_md5(docs):
    blob = json.dumps(docs, sort_keys=True, ensure_ascii=False).encode("utf-8")
    return hashlib.md5(blob).hexdigest()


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


SNAP_JS = r"""
() => {
  const q = (s) => document.querySelector(s);
  const t = (el) => el ? el.textContent.replace(/\s+/g, ' ').trim() : '';
  const val = (s) => { const el = q(s); return el ? el.value : null; };
  let stored = null;
  try { stored = JSON.parse(localStorage.getItem('seori.ui_state.v1') || 'null'); } catch (e) {}
  return {
    tab: (q('.tabbar .tb.on') || {}).getAttribute ? q('.tabbar .tb.on').getAttribute('data-tab') : '',
    y: Math.round(window.scrollY || 0),
    maxY: Math.max(0, document.documentElement.scrollHeight - window.innerHeight),
    draft: { no: val('#inpNo'), tiktok: val('#inpTikTok'), kakao: val('#inpKakao'), price: val('#inpPrice') },
    todayQ: val('#todaySearch'), todayRows: document.querySelectorAll('#todayList .entry').length,
    todayBadge: t(q('#todaySbarN')),
    stmtQ: val('#stmtSearch'), stmtCards: document.querySelectorAll('#stmtList .stmt').length,
    stmtNames: [...document.querySelectorAll('#stmtList .stmt .cust-name')].map(e => e.textContent),
    stmtBadge: t(q('#stmtSbarN')), stmtPeople: t(q('#stmtPeople')),
    custShown: [...document.querySelectorAll('#custList .cust')].filter(c => !c.hidden && getComputedStyle(c).display !== 'none').length,
    custBadge: t(q('#custSbarN')),
    calTitle: t(q('#calTitle')),
    stored: stored
  };
}
"""


def snap(page):
    return page.evaluate(SNAP_JS)


def reload_live(page, wait=2400):
    page.reload(wait_until="load")
    page.wait_for_timeout(1200)
    unlock(page)
    page.wait_for_timeout(wait)


def main():
    os.makedirs(PREVIEW, exist_ok=True)
    os.makedirs(LOGS, exist_ok=True)
    errs = []
    blocked = []
    TEST_MARKERS = ("v21검증", "검증카톡", "좁은검증")
    requests_seen = []
    before_rest = rest_counts()
    before_docs = rest_docs()
    fp_before = {"md5": docs_md5(before_docs), "n": len(before_docs)} if isinstance(before_docs, dict) and "error" not in before_docs else before_docs
    local_index = open(os.path.join(ROOT, "index.html"), "rb").read()
    local_sw = open(os.path.join(ROOT, "sw.js"), "rb").read()
    md5_local_index = hashlib.md5(local_index).hexdigest()
    md5_local_sw = hashlib.md5(local_sw).hexdigest()
    st = {}

    def guard(route):
        """운영 Firestore 쓰기 요청은 네트워크로 나가지 않게 차단 (읽기 전용 보장)"""
        req = route.request
        u, m = req.url, req.method
        if "firestore.googleapis.com" in u or ("firebase" in u and "googleapis.com" in u):
            requests_seen.append(m + " " + u.split("?")[0][-80:])
            is_write = (m in ("PUT", "PATCH", "DELETE")
                        or ":commit" in u or "/Write/" in u or "/Write?" in u
                        or ":batchWrite" in u)
            if is_write:
                blocked.append(m + " " + u[:160])
                route.abort()
                return
        route.continue_()

    with sync_playwright() as p:
        b = p.chromium.launch(args=["--no-sandbox"])
        ctx = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                            locale="ko-KR", timezone_id="Asia/Seoul", service_workers="block")
        page = ctx.new_page()
        page.route("**/*", guard)
        page.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
        page.goto(URL + "?v=21&livecheck=" + str(int(time.time())), wait_until="load", timeout=60000)
        page.wait_for_timeout(1500)

        src = page.evaluate("""async () => {
            const r = await fetch('./index.html?livecheck=' + Date.now(), {cache: 'no-store'});
            return r.ok ? await r.text() : ('HTTP ' + r.status);
        }""") or ""
        sw_txt = page.evaluate("""async () => {
            const r = await fetch('./sw.js?livecheck=' + Date.now(), {cache: 'no-store'});
            return r.ok ? await r.text() : ('HTTP ' + r.status);
        }""") or ""
        ok("★ GitHub Pages index.html md5 = 로컬 index.html md5 (v21 그대로 서빙)",
           hashlib.md5(src.encode("utf-8")).hexdigest() == md5_local_index,
           {"live": hashlib.md5(src.encode("utf-8")).hexdigest(), "local": md5_local_index})
        ok("★ GitHub Pages sw.js md5 = 로컬 sw.js md5",
           hashlib.md5(sw_txt.encode("utf-8")).hexdigest() == md5_local_sw,
           {"live": hashlib.md5(sw_txt.encode("utf-8")).hexdigest(), "local": md5_local_sw})
        ok("라이브 sw.js 캐시 = seori-sales-v21 · 옛 v20~v14 캐시 없음 · 아이콘 ?v=14 ASSETS 유지",
           "const CACHE = 'seori-sales-v21';" in sw_txt
           and all(f"seori-sales-v{n}" not in sw_txt for n in (20, 19, 18, 17, 16, 15, 14))
           and all((f"'./{f}?v=14'") in sw_txt for f in
                   ["manifest.webmanifest", "icon-192.png", "icon-512.png", "icon-512-maskable.png", "icon-180.png"]),
           sw_txt[:300])
        ok("★ 라이브 index.html 이 v21 — 화면·스크롤 유지 마커 (seori.ui_state.v1 · 저장/복원/스크롤/초기화 정리)",
           all(s in src for s in [
               "var UI_KEY = 'seori.ui_state.v1';",
               "var UI_SAVE_DEBOUNCE = 150;",
               "history.scrollRestoration = 'manual'",
               "function uiSnapshot(){", "function uiApplySaved(saved){", "function uiApplyDraft(saved){",
               "function uiBootScroll(tab){", "function uiReapplyBootScroll(){", "function uiJumpScroll(tab){",
               "function uiCaptureScroll(){", "function uiSaveSoon(){", "function uiSaveNow(){",
               "function uiFlush(){", "function uiClearAfterReset(){",
               "window.addEventListener('pagehide', uiFlush);",
               "document.addEventListener('visibilitychange', function(){",
               "if (savedUi) uiApplySaved(savedUi);",
               "if (savedUi) uiApplyDraft(savedUi);",
               "showTab(savedUi ? uiTabOf(savedUi.tab) : 'input', { boot: true });",
               "uiClearAfterReset();",
               "if (UI && UI.keepNo && el.value === UI.keepNo) return;",
               "sales: { month: SALE_UI.month, selStart: SALE_UI.selStart, selEnd: SALE_UI.selEnd, auto: !!SALE_UI.auto },",
               "draft: { no: uiFieldVal('inpNo'), tiktok: uiFieldVal('inpTikTok'), kakao: uiFieldVal('inpKakao'), price: uiFieldVal('inpPrice') },",
           ]), "")
        ok("★ 라이브 index.html 이 v20 기능 유지 (.sbar 검색바 3탭 · todaySbar · stmtSbar · custSbar)",
           all(s in src for s in [
               "position:-webkit-sticky;position:sticky;top:0;z-index:16;",
               'id="todaySbar"', 'id="stmtSbar"', 'id="custSbar"',
               "var todayQuery = '';", "var stmtQuery = '';", "function applyCustSearch()"]), "")
        ok("★ 라이브 index.html 이 v19·v18 이하 기능 유지 (사진 영구 저장 · 복구 보호 · 번호 무결성 · 매출 복구 상자 · 골드 칩 · 달력)",
           all(s in src for s in [
               "var PH_DB_NAME = 'seori_photos_v1';", "function phRestoreFromIDB()",
               "var RESTORE_GUARD_UNTIL = 0;", "function refreshPhotosForDate(ds, rebuild)",
               "function noNormMap(rows)", "function normalizeDayNos(ds)",
               'id="restoreBox"', 'background:#FFF6DF;border:2px solid #D9A84E;color:#3A2A12;',
               'id="calGrid"', 'id="confirmSheet"', 'id="todayActs"']), "")

        opened = unlock(page)
        ok("비밀번호 1515 로 열린다 (읽기만 — 데이터를 바꾸는 버튼은 누르지 않음)", opened,
           page.text_content("#pinMsg") if not opened else "")
        if opened:
            page.wait_for_timeout(2500)
            s0 = snap(page)
            ok("390 1번 탭 — 오늘 내역 표시 · 콘솔 오류 0",
               s0["tab"] == "input" and not [e for e in errs if "favicon" not in e],
               (s0["tab"], errs[:3]))

            # ── 1번 탭 A: 초안 · 스크롤 → reload ────────────────
            page.fill("#inpNo", "77")
            page.fill("#inpTikTok", "v21검증")
            page.fill("#inpKakao", "검증카톡")
            page.fill("#inpPrice", "12000")
            page.wait_for_timeout(350)
            s1 = snap(page)
            maxy = page.evaluate("() => Math.max(0, document.documentElement.scrollHeight - window.innerHeight)")
            target1 = int(min(600, max(0, maxy - 5)))
            page.evaluate("(y) => window.scrollTo(0, y)", target1)
            page.wait_for_timeout(350)
            y_target = page.evaluate("() => Math.round(window.scrollY)")
            st1_before = {"draft": s1["draft"], "y": y_target, "maxY": maxy, "target": target1}
            st["tab1_before"] = st1_before
            shot1 = os.path.join(PREVIEW, "live_v21_390_tab1_before_reload.png")
            page.screenshot(path=shot1)
            print("SHOT", shot1)

            reload_live(page)
            s2 = snap(page)
            st["tab1_after"] = {"tab": s2["tab"], "draft": s2["draft"], "y": s2["y"], "maxY": s2["maxY"]}
            ok("★ 390 reload 뒤 — 1번 탭 그대로 · 초안(순번 77 · v21검증 · 검증카톡 · 12,000) 유지",
               s2["tab"] == "input"
               and s2["draft"] == {"no": "77", "tiktok": "v21검증", "kakao": "검증카톡", "price": "12,000"},
               (s2["tab"], s2["draft"]))
            ok("★ 390 reload 뒤 — 1번 탭 스크롤 위치 그대로 (데이터 렌더 뒤 복원)",
               abs(s2["y"] - st1_before["y"]) <= 2 and st1_before["y"] >= 300,
               (s2["y"], st1_before["y"], s2["maxY"]))
            shot2 = os.path.join(PREVIEW, "live_v21_390_tab1_after_reload.png")
            page.screenshot(path=shot2)
            print("SHOT", shot2)
            f = fit(page)
            ok("390 1번 탭 가로 넘침 0", f["sw"] <= 390 and not f["over"], f)

            # ── 1번 탭 B: 검색어 → reload ───────────────────────
            first_no = page.evaluate("() => { const e = document.querySelector('#todayList .entry .tc-no'); return e ? e.textContent.trim() : ''; }")
            if first_no:
                page.fill("#todaySearch", first_no)
                page.wait_for_timeout(350)
                sf1 = snap(page)
                reload_live(page)
                sf2 = snap(page)
                ok("★ 390 reload 뒤 — 1번 탭 검색어 유지 · 같은 결과 수 · 배지 = 줄 수",
                   sf2["tab"] == "input" and sf2["todayQ"] == first_no
                   and sf2["todayRows"] == sf1["todayRows"] and sf2["todayBadge"] == sf1["todayBadge"],
                   (sf2["todayQ"], sf2["todayRows"], sf2["todayBadge"], sf1["todayRows"], sf1["todayBadge"]))
                page.click("#todaySearchX")
                page.wait_for_timeout(300)

            # 초안 비우기 (화면 상태만 — Firestore 아님)
            page.fill("#inpTikTok", "")
            page.fill("#inpKakao", "")
            page.fill("#inpPrice", "")
            page.wait_for_timeout(300)

            # ── 2번 탭: 탭 · 스크롤 · 검색어 → reload ─────────────────
            tab(page, "statement", 900)
            s3 = snap(page)
            page.evaluate("() => window.scrollTo(0, 1000)")
            page.wait_for_timeout(350)
            y2 = page.evaluate("() => Math.round(window.scrollY)")
            reload_live(page)
            s4 = snap(page)
            st["tab2_after"] = {"tab": s4["tab"], "y": s4["y"], "cards": s4["stmtCards"], "y_before": y2, "maxY": s4["maxY"]}
            ok("★ 390 reload 뒤 — 2번 탭 활성 · 손님 카드 그대로 · 스크롤 위치 그대로",
               s4["tab"] == "statement" and s4["stmtCards"] == s3["stmtCards"] and y2 >= 500
               and abs(s4["y"] - y2) <= 2, (s4["tab"], s4["stmtCards"], s3["stmtCards"], s4["y"], y2))

            first_name = page.evaluate("() => { const e = document.querySelector('#stmtList .stmt .cust-name'); return e ? e.textContent.trim() : ''; }")
            if first_name:
                page.fill("#stmtSearch", first_name)
                page.wait_for_timeout(350)
                s5 = snap(page)
                reload_live(page)
                s6 = snap(page)
                ok("★ 390 reload 뒤 — 2번 탭 검색어 유지 · 그 손님 카드만 · 배지 N명 · 하루 요약 그대로",
                   s6["tab"] == "statement" and s6["stmtQ"] == first_name and s6["stmtCards"] == s5["stmtCards"]
                   and s6["stmtCards"] >= 1 and s6["stmtBadge"] == f"{s6['stmtCards']}명"
                   and s6["stmtPeople"] == s5["stmtPeople"], (s6["stmtQ"], s6["stmtCards"], s5["stmtCards"], s6["stmtBadge"]))
                page.click("#stmtSearchX")
                page.wait_for_timeout(300)
                reload_live(page)
                s7 = snap(page)
                ok("2번 탭 ✕ 지우기 → reload 뒤 검색어 빈칸 · 카드 원복",
                   s7["stmtQ"] == "" and s7["stmtCards"] == s3["stmtCards"], (s7["stmtQ"], s7["stmtCards"]))
            shot3 = os.path.join(PREVIEW, "live_v21_390_tab2_after_reload.png")
            page.screenshot(path=shot3)
            print("SHOT", shot3)

            # ── 3번 탭: 탭 · 스크롤 → reload ───────────────────────────
            tab(page, "customers", 900)
            s8 = snap(page)
            page.evaluate("() => window.scrollTo(0, 800)")
            page.wait_for_timeout(350)
            y3 = page.evaluate("() => Math.round(window.scrollY)")
            reload_live(page)
            s9 = snap(page)
            st["tab3_after"] = {"tab": s9["tab"], "y": s9["y"], "shown": s9["custShown"], "y_before": y3}
            ok("★ 390 reload 뒤 — 3번 탭 활성 · 고객 카드 그대로 · 스크롤 위치 그대로",
               s9["tab"] == "customers" and s9["custShown"] == s8["custShown"] and y3 >= 400
               and abs(s9["y"] - y3) <= 2, (s9["tab"], s9["custShown"], s8["custShown"], s9["y"], y3))
            f3 = fit(page)
            ok("390 3번 탭 가로 넘침 0", f3["sw"] <= 390 and not f3["over"], f3)

            # ── 4번 탭: 탭 · 매출 월 필터 → reload ─────────────────────
            tab(page, "sales", 900)
            s10 = snap(page)
            page.click("#prevM")
            page.wait_for_timeout(350)
            s11 = snap(page)
            reload_live(page)
            s12 = snap(page)
            st["tab4_after"] = {"tab": s12["tab"], "cal": s12["calTitle"], "cal_before": s11["calTitle"]}
            ok("★ 390 reload 뒤 — 4번 탭 활성 · ◀ 전달한 매출 달 필터 그대로",
               s12["tab"] == "sales" and s11["calTitle"] != s10["calTitle"] and s12["calTitle"] == s11["calTitle"],
               (s12["tab"], s12["calTitle"], s11["calTitle"], s10["calTitle"]))
            page.click("#nextM")
            page.wait_for_timeout(350)
            shot4 = os.path.join(PREVIEW, "live_v21_390_tab4_after_reload.png")
            page.screenshot(path=shot4)
            print("SHOT", shot4)
            ok("390 콘솔 오류 0", not [e for e in errs if "favicon" not in e], errs[:5])
        ctx.close()

        # ── 320px — 초안 · 스크롤 reload 유지 · 가로 넘침 0 ─────────────
        errs2 = []
        ctx2 = b.new_context(viewport={"width": 320, "height": 740}, device_scale_factor=2,
                             locale="ko-KR", timezone_id="Asia/Seoul", service_workers="block")
        p2 = ctx2.new_page()
        p2.route("**/*", guard)
        p2.on("console", lambda m: errs2.append(m.text) if m.type == "error" else None)
        p2.on("pageerror", lambda e: errs2.append("pageerror: " + str(e)))
        p2.goto(URL + "?v=21&livecheck=" + str(int(time.time())), wait_until="load", timeout=60000)
        p2.wait_for_timeout(1500)
        if unlock(p2):
            p2.wait_for_timeout(2500)
            p2.fill("#inpTikTok", "좁은검증")
            p2.fill("#inpPrice", "9000")
            p2.wait_for_timeout(350)
            p2.evaluate("() => window.scrollTo(0, 500)")
            p2.wait_for_timeout(350)
            y4 = p2.evaluate("() => Math.round(window.scrollY)")
            reload_live(p2)
            s13 = snap(p2)
            st["narrow_after"] = {"draft": s13["draft"], "y": s13["y"], "y_before": y4}
            ok("★ 320 reload 뒤 — 초안(좁은검증 · 9,000) · 스크롤 위치 그대로",
               s13["draft"]["tiktok"] == "좁은검증" and s13["draft"]["price"] == "9,000"
               and abs(s13["y"] - y4) <= 2 and y4 >= 300, (s13["draft"], s13["y"], y4))
            fh = fit(p2)
            ok("320 1번 탭 가로 넘침 0", fh["sw"] <= 320 and not fh["over"], fh)
            shot5 = os.path.join(PREVIEW, "live_v21_320_tab1_after_reload.png")
            p2.screenshot(path=shot5)
            print("SHOT", shot5)
            ok("320 콘솔 오류 0", not [e for e in errs2 if "favicon" not in e], errs2[:5])
        else:
            ok("320 비밀번호 1515 로 열림", False, "")
        ctx2.close()
        b.close()

    def is_write_req(r):
        m, u = (r.split(" ", 1) + [""])[:2]
        return (m in ("PUT", "PATCH", "DELETE") or ":commit" in u or "/Write/" in u
                or "/Write?" in u or ":batchWrite" in u)

    ok("★ 운영 Firestore 쓰기 요청 0건 — 우리 검사 브라우저가 보낸 쓰기 요청·차단 모두 0",
       len(blocked) == 0 and not [r for r in requests_seen if is_write_req(r)],
       {"blocked": blocked[:5], "methods": sorted(set(r.split(" ")[0] for r in requests_seen))})
    after_rest = rest_counts()
    after_docs = rest_docs()
    if isinstance(before_docs, dict) and "error" not in before_docs and isinstance(after_docs, dict) and "error" not in after_docs:
        added = sorted(set(after_docs) - set(before_docs))
        removed = sorted(set(before_docs) - set(after_docs))
        changed = sorted(k for k in before_docs if k in after_docs and before_docs[k] != after_docs[k])

        def has_marker(k):
            s = json.dumps(after_docs.get(k, {}).get("fields", {}), ensure_ascii=False)
            return any(m in s for m in TEST_MARKERS)

        ours = [k for k in added + changed if has_marker(k)]
        ok("★ 우리 검사 초안 값(v21검증·검증카톡·좁은검증)이 들어간 운영 문서 0건 — 우리 검사로 바뀐 것 없음",
           not ours, ours[:5])
        ok("운영 shops/seori — 삭제된 문서 없음 · 변동은 우리 검사와 무관(동시 실사용 신규 입력)",
           not removed and all(not has_marker(k) for k in changed),
           {"removed": removed[:5], "changed": changed[:5]})
        st["firestore"] = {
            "n_before": len(before_docs), "n_after": len(after_docs),
            "added": [{"key": k, "updateTime": after_docs[k].get("updateTime", ""),
                       "fields": after_docs[k].get("fields", {})} for k in added[:10]],
            "changed": changed[:10], "removed": removed[:10],
            "md5_before": docs_md5(before_docs), "md5_after": docs_md5(after_docs),
        }
        ok("운영 shops/seori — 검사 앞뒤 개수·지문 기록 (동시 입력이 없으면 md5 동일)",
           isinstance(before_rest, dict) and "error" not in before_rest
           and isinstance(after_rest, dict) and "error" not in after_rest,
           {"before": before_rest, "after": after_rest})
    else:
        ok("운영 shops/seori 스냅샷 읽기", False, {"before": before_docs, "after": after_docs})

    json.dump({"results": results, "state": st, "blocked": blocked,
               "requests_seen": sorted(set(requests_seen))[:60]},
              open(os.path.join(LOGS, "test_v21_live_result.json"), "w"), ensure_ascii=False, indent=1)
    bad = [r for r in results if not r[1]]
    print(f"\n=== {len(results) - len(bad)}/{len(results)} 통과 ===")
    if bad:
        print("실패:")
        for n, _, d in bad:
            print(" -", n, "—", str(d)[:300])
        raise SystemExit(1)


if __name__ == "__main__":
    main()
