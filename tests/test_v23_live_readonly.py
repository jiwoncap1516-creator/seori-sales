#!/usr/bin/env python3
"""서리놀이터 v23 — 배포 주소 읽기 전용 검사

· 라이브 index.html · sw.js md5 = 로컬 파일 md5 (v23 그대로 서빙되는지)
· 라이브 sw.js 캐시 seori-sales-v23 · v23 마커 (3번 탭 반 가르기 · 접힘 바 · AI 분류 카드 · 📋 복사 ·
  🤖 AI CS·발송요청 시트 · ai_cs_board/latest · 📤 카카오톡 공유하기 · 2번 탭 스티키 툴바 · 상태 필터 칩 ·
  ⚠️ 발송못함 · 🔄 AI 재발송 · BIZ_URL = 서리놀이터 1:1 채팅 목록 직통 · seori.ui_state.v1 stmtAiFilter·custAllOpen)
  · v22/v21/v20/v19/v18 이하 기능 마커 유지
· 비밀번호 1515 로 열어 읽기만 — 데이터를 바꾸는 버튼(등록·초기화·삭제·복구·AI대행발송·🔄 재발송·📋 복사·공유·사진 추가·원클릭전송)은
  누르지 않는다 (접힘 바 여닫기 · 🤖 AI CS·발송요청 시트 열고 닫기 · 탭 이동만 한다)
· 운영 Firestore(dream-karrot-shop shops/seori) 쓰기 차단(Write/:commit/PATCH/DELETE 요청 abort)
  + 앞뒤 문서 개수·id·지문(md5) 그대로인지 GET 으로만 확인 (쓰기 0)
· 390px — ① 3번 탭(고객분류표 개편) ② 🤖 AI CS·발송요청 시트 ③ 2번 탭(일괄 AI대행발송·상태 필터) 스크린샷 3장
  · 가로 넘침 0 · 라벨 잘림 0 · 콘솔 오류 0
· 320px — 같은 화면 가로 넘침 0

실행:
  LD_LIBRARY_PATH=/workspace/.pwlibs/root/usr/lib/x86_64-linux-gnu:/workspace/.pwlibs/root/usr/lib \\
    python3 tests/test_v23_live_readonly.py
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
PREVIEW = os.path.join(ROOT, "_test", "v23_live")
LOGS = os.path.join(ROOT, "tests", "logs")
results = []
COLS = ["entries", "regulars", "addrs", "addrdb", "hiddenCards", "archives", "photo_items", "ai_send_queue", "ai_cs_board"]
BIZ = "https://business.kakao.com/space/10180313/channel/_rxlxaxln/chats"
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


_TOKEN = {"t": "", "at": 0.0}


def token(key):
    if _TOKEN["t"] and time.time() - _TOKEN["at"] < 2400:
        return _TOKEN["t"]
    _TOKEN["t"] = _token(key)
    _TOKEN["at"] = time.time()
    return _TOKEN["t"]


def _fs_get(u, tok):
    r = urllib.request.Request(u, headers={"Authorization": "Bearer " + tok})
    return json.loads(urllib.request.urlopen(r, timeout=15).read())


def rest_counts():
    key = alternate_key(ROOT)
    if not key:
        return None
    try:
        tok = token(key)
        base = "https://firestore.googleapis.com/v1/projects/dream-karrot-shop/databases/(default)/documents/shops/seori"
        out = {}
        for col in COLS:
            try:
                docs = _fs_get(base + "/" + col + "?pageSize=300", tok).get("documents", [])
            except Exception:  # noqa: BLE001
                docs = []
            out[col] = len(docs)
            out[col + "_ids"] = sorted(d["name"].split("/")[-1] for d in docs)
        return out
    except Exception as e:  # noqa: BLE001
        return {"error": str(e)}


def rest_docs():
    """운영 shops/seori 문서 전체 스냅샷 (GET 전용 — 쓰기 없음)."""
    key = alternate_key(ROOT)
    if not key:
        return None
    try:
        tok = token(key)
        base = "https://firestore.googleapis.com/v1/projects/dream-karrot-shop/databases/(default)/documents/shops/seori"
        docs = {}
        for col in COLS:
            page_tok, items = None, []
            try:
                while True:
                    u = base + "/" + col + "?pageSize=300" + (("&pageToken=" + page_tok) if page_tok else "")
                    j = _fs_get(u, tok)
                    items += j.get("documents", [])
                    page_tok = j.get("nextPageToken")
                    if not page_tok:
                        break
            except Exception:  # noqa: BLE001
                items = []
            for d in items:
                docs[col + "|" + d["name"].split("/")[-1]] = {"updateTime": d.get("updateTime", ""), "fields": d.get("fields", {})}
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
        const sh = document.querySelector('#aiCsSheet');
        if (sh && !sh.hidden && el.closest('#aiCsSheet')) {
          if (r.right > window.innerWidth + 1.5 && !el.closest('#aiCsBody')) over.push((el.id ? '#' + el.id : el.className || el.tagName) + ':' + Math.round(r.right));
          return;
        }
        if (sh && !sh.hidden) return;
        if (r.right > window.innerWidth + 1.5 && !el.closest('.tabbar') && !el.closest('.photo-strip')) over.push((el.id ? '#' + el.id : el.className || el.tagName) + ':' + Math.round(r.right));
        if (r.left < -1.5 && !el.closest('.tabbar') && !el.closest('.photo-strip')) over.push('L:' + (el.id ? '#' + el.id : el.className || el.tagName) + ':' + Math.round(r.left));
      });
      return { sw: de.scrollWidth, iw: window.innerWidth, over: over.slice(0, 8) };
    }""")


def clipped(page, sels):
    return page.evaluate(r"""(sels) => {
      const out = [];
      sels.forEach(s => {
        document.querySelectorAll(s).forEach(el => {
          if (el.offsetParent === null) return;
          if (el.scrollWidth > el.clientWidth + 0.5)
            out.push({ sel: s, text: (el.textContent || '').trim().slice(0, 30), sw: el.scrollWidth, cw: el.clientWidth });
        });
      });
      return out.slice(0, 10);
    }""", sels)


def tab(page, name, wait=800):
    page.click(f".tabbar .tb[data-tab='{name}']")
    page.wait_for_timeout(wait)


def main():
    os.makedirs(PREVIEW, exist_ok=True)
    os.makedirs(LOGS, exist_ok=True)
    errs = []
    blocked = []
    requests_seen = []
    before_docs = rest_docs()
    before_counts = rest_counts()
    local_index = open(os.path.join(ROOT, "index.html"), "rb").read()
    local_sw = open(os.path.join(ROOT, "sw.js"), "rb").read()
    md5_local_index = hashlib.md5(local_index).hexdigest()
    md5_local_sw = hashlib.md5(local_sw).hexdigest()
    st = {}

    def guard(route):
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
        page.goto(URL + "?v=23&livecheck=" + str(int(time.time())), wait_until="load", timeout=60000)
        page.wait_for_timeout(1500)

        src = page.evaluate("""async () => {
            const r = await fetch('./index.html?livecheck=' + Date.now(), {cache: 'no-store'});
            return r.ok ? await r.text() : ('HTTP ' + r.status);
        }""") or ""
        sw_txt = page.evaluate("""async () => {
            const r = await fetch('./sw.js?livecheck=' + Date.now(), {cache: 'no-store'});
            return r.ok ? await r.text() : ('HTTP ' + r.status);
        }""") or ""
        ok("★ GitHub Pages index.html md5 = 로컬 index.html md5 (v23 그대로 서빙)",
           hashlib.md5(src.encode("utf-8")).hexdigest() == md5_local_index,
           {"live": hashlib.md5(src.encode("utf-8")).hexdigest(), "local": md5_local_index})
        ok("★ GitHub Pages sw.js md5 = 로컬 sw.js md5",
           hashlib.md5(sw_txt.encode("utf-8")).hexdigest() == md5_local_sw,
           {"live": hashlib.md5(sw_txt.encode("utf-8")).hexdigest(), "local": md5_local_sw})
        ok("라이브 sw.js 캐시 = seori-sales-v23 · 옛 v22~v14 캐시 없음 · 아이콘 ?v=14 ASSETS 유지",
           "const CACHE = 'seori-sales-v23';" in sw_txt
           and all(f"seori-sales-v{n}" not in sw_txt for n in (22, 21, 20, 19, 18, 17, 16, 15, 14))
           and all((f"'./{f}?v=14'") in sw_txt for f in
                   ["manifest.webmanifest", "icon-192.png", "icon-512.png", "icon-512-maskable.png", "icon-180.png"]),
           sw_txt[:300])
        ok("★ 라이브 index.html 이 v23 — data-ver · app-version · 3번 탭 반 가르기 · 접힘 바 · AI 분류 카드 · 📋 복사",
           all(s in src for s in [
               'data-ver="v23"', '<meta name="app-version" content="v23">', "서리놀이터 정산서 v23",
               'id="btnAiCs"', 'class="v23top"', 'id="btnFoldAll"', 'id="custAllWrap"', 'id="custAllList"',
               'id="aiCardCount"', 'id="foldAllN"', 'class="v23copy"', 'data-act="v23-copy"', "📋 복사",
               "function v23CopyText(g)", "function renderAiCards(groups)",
           ]), "")
        ok("★ 라이브 v23 — 🤖 AI CS·발송요청 시트 · ai_cs_board/latest 실시간 · 없으면 ai_send_queue + 안내 · 📤 카카오톡 공유하기",
           all(s in src for s in [
               'id="aiCsSheet"', 'id="aiCsBody"', 'id="aiShare"', "var AICS_COL = 'ai_cs_board';", "var AICS_DOC = 'latest';",
               "function aiBoardWatch()", "function renderAiCs()", "function aiBoardShareText()",
               "navigator.share({ title: '서리놀이터 AI CS·발송요청', text: text })", "📋 정리본 복사됨 · 카톡에 붙여넣어 공유하세요",
               "📤 카카오톡 공유하기", "오늘 CS 정리 문서가 아직 없어요",
           ]), "")
        ok("★ 라이브 v23 — 2번 탭 스티키 툴바 · 전체 선택 · 선택 AI대행발송 · 필터 칩 4칸 · 상태 배지 · ⚠️ 발송못함 → 🔄 AI 재발송",
           all(s in src for s in [
               'id="stmtTop"', 'class="v23stmt-sticky"', 'id="stmtAll"', 'id="stmtBulkAi"', 'id="stmtFilter"',
               'data-aifilter="all"', 'data-aifilter="sent"', 'data-aifilter="failed"', 'data-aifilter="requested"',
               'class="stmtck"', 'class="v23aistat', 'data-act="v23-ai-retry"', "🔄 AI 재발송", "⚠️ 발송못함 · ",
               "function v23AiRetry(g, pk, opts)", "function v23PaintFilterCounts(all)",
           ]), "")
        ok("★ 라이브 v23 — ⚡ 원클릭전송 주소 = 서리놀이터 1:1 채팅 목록 직통 · window.open(BIZ_URL, '_blank', 'noopener')",
           all(s in src for s in [f"var BIZ_URL = '{BIZ}';",
                                  "window.open(BIZ_URL, '_blank', 'noopener')",
                                  "function toastLinkToast(", "function oneClickSend(g, btn)", "function sendRowHtml(g, n)"]), "")
        ok("★ 라이브 v23 — seori.ui_state.v1 에 stmtAiFilter · custAllOpen 저장/복원",
           all(s in src for s in ["stmtAiFilter: V23_FILTER", "custAllOpen: !!CUST_ALL_OPEN", "saved.stmtAiFilter",
                                  "typeof saved.custAllOpen === 'boolean'"]), "")
        ok("★ 라이브 index.html 이 v22~v18 기능 유지 (원클릭전송 · AI대행발송 · photo_items · 960px/JPEG 0.72 · ui_state · .sbar · 사진 영구 저장 · 복구 보호)",
           all(s in src for s in [
               'data-act="oneclick-send"', "⚡ 원클릭전송", 'data-act="ai-send"', "🤖 AI대행발송",
               "⏳ AI대행 요청됨", "✅ AI대행 발송완료", "AI대행발송 요청을 취소할까요?",
               "var PH_CLOUD_COL = 'photo_items';", "var PH_MAX_SIDE = 960;", "var PH_JPEG_Q = 0.72;",
               "var AI_COL = 'ai_send_queue';", "var UI_KEY = 'seori.ui_state.v1';", "function uiApplySaved(saved){",
               "position:-webkit-sticky;position:sticky;top:0;z-index:16;", 'id="stmtSbar"',
               "var PH_DB_NAME = 'seori_photos_v1';", "var RESTORE_GUARD_UNTIL = 0;", 'id="calGrid"', 'id="confirmSheet"']), "")

        opened = unlock(page)
        ok("비밀번호 1515 로 열린다 (읽기만 — 데이터를 바꾸는 버튼은 누르지 않음)", opened,
           page.text_content("#pinMsg") if not opened else "")
        if opened:
            page.wait_for_timeout(2500)
            # ── ① 3번 탭 ───────────────────────────────────────────
            tab(page, "customers", 1100)
            s3 = page.evaluate(r"""() => {
              const t = (el) => el ? el.textContent.replace(/\s+/g, ' ').trim() : '';
              const q = (s) => document.querySelector(s);
              return {
                top: [...document.querySelectorAll('#tab-customers .v23top .dbopen')].map(b => ({ w: Math.round(b.getBoundingClientRect().width), txt: t(b) })),
                fold: t(q('#btnFoldAll')), foldExp: q('#btnFoldAll').getAttribute('aria-expanded'), foldN: t(q('#foldAllN')),
                allHidden: q('#custAllWrap').hidden, allN: document.querySelectorAll('#custAllList .cust').length,
                aiN: document.querySelectorAll('#custList .cust').length, aiCardCount: t(q('#aiCardCount')), aiCsCount: t(q('#aiCsCount')),
                dbCount: t(q('#dbCount')), empty: t(q('#custList .empty')),
                cjGo: t(q('#cjGo')), keep: t(q('#cjSelKeep'))
              };
            }""")
            st["tab3"] = s3
            ok("390 3번 탭 — 상단 반 가르기 두 칸 (📒 고객 주소록 N명 | 🤖 AI CS·발송요청 N건 · 같은 폭)",
               len(s3["top"]) == 2 and "고객 주소록" in s3["top"][0]["txt"] and "AI CS·발송요청" in s3["top"][1]["txt"]
               and abs(s3["top"][0]["w"] - s3["top"][1]["w"]) <= 1, s3["top"])
            ok("390 3번 탭 — 접힘 바 (전체 손님 보기 (N명) ▾) · 평소 전체 손님 숨김 · AI 분류 카드 N명 · 하단 바 전체 선택/CJ 송장 엑셀/선택 보관/보관함",
               "전체 손님 보기" in s3["fold"] and s3["foldExp"] == "false" and s3["allHidden"] is True
               and "전체 선택" in page.evaluate("() => document.querySelector('#cjAll').textContent")
               and "CJ 송장 엑셀" in s3["cjGo"] and "선택 보관" in s3["keep"] and "보관함" in page.evaluate("() => document.querySelector('#cjArchive').textContent"),
               s3)
            f3 = fit(page)
            ok("390 3번 탭 가로 넘침 0 · 라벨 잘림 0", f3["sw"] <= 390 and not f3["over"]
               and not clipped(page, ["#btnAddrDB .db-t", "#btnAiCs .db-t", ".v23fold-t", "#custList .cust-name", "#custList .v23copy"]), f3)
            page.screenshot(path=os.path.join(PREVIEW, "live_v23_390_tab3.png"))
            print("SHOT", os.path.join(PREVIEW, "live_v23_390_tab3.png"))

            # ── ② 🤖 AI CS·발송요청 시트 ───────────────────────────
            page.click("#btnAiCs")
            page.wait_for_timeout(700)
            sh = page.evaluate(r"""() => {
              const t = (el) => el ? el.textContent.replace(/\s+/g, ' ').trim() : '';
              const q = (s) => document.querySelector(s);
              const r = q('#aiShare').getBoundingClientRect();
              return { hidden: q('#aiCsSheet').hidden, cnt: t(q('#aiCsSheetCnt')), sub: t(q('#aiCsSub')),
                big: [...document.querySelectorAll('#aiCsBody .v23cs-big > div')].length,
                chips: [...document.querySelectorAll('#aiCsBody .v23cs-chip')].length,
                items: document.querySelectorAll('#aiCsBody .v23cs-item').length,
                note: !!q('#aiCsBody .v23cs-note'), secs: document.querySelectorAll('#aiCsBody .v23cs-sec-h').length,
                share: { txt: t(q('#aiShare')), top: Math.round(r.top), bottom: Math.round(r.bottom), w: Math.round(r.width) },
                sheetW: Math.round(q('#aiCsSheet .sheet').getBoundingClientRect().width) };
            }""")
            st["sheet"] = sh
            ok("390 🤖 AI CS·발송요청 시트 — 열림 · 큰 2칸 · (문서 있으면) CS 칩 5분류·항목 / (없으면) ai_send_queue 현황 + 안내",
               sh["hidden"] is False and sh["big"] == 2 and (sh["chips"] == 5 or sh["note"] or sh["items"] >= 0) and sh["sheetW"] == 390, sh)
            ok("390 시트 — 하단 고정 📤 카카오톡 공유하기 버튼이 뷰포트 안 · 가로 넘침 0",
               sh["share"]["txt"] == "📤 카카오톡 공유하기" and sh["share"]["bottom"] <= 844 and sh["share"]["top"] > 500
               and sh["share"]["w"] >= 330, sh["share"])
            f4 = fit(page)
            ok("390 시트 가로 넘침 0", f4["sw"] <= 390 and not f4["over"], f4)
            page.screenshot(path=os.path.join(PREVIEW, "live_v23_390_ai_cs_sheet.png"))
            print("SHOT", os.path.join(PREVIEW, "live_v23_390_ai_cs_sheet.png"))
            page.click("#aiCsX")
            page.wait_for_timeout(300)

            # ── ③ 2번 탭 ───────────────────────────────────────────
            tab(page, "statement", 1200)
            S2_JS = r"""() => {
              const t = (el) => el ? el.textContent.replace(/\s+/g, ' ').trim() : '';
              const q = (s) => document.querySelector(s);
              const top = q('#stmtTop');
              return {
                cards: document.querySelectorAll('#stmtList .stmt').length,
                inTop: !!(top && top.contains(q('#stmtSbar')) && top.contains(document.querySelector('.v23bulk')) && top.contains(q('#stmtFilter')) && top.contains(q('#aiBanner'))),
                sticky: top ? getComputedStyle(top).position : '', sbarPos: getComputedStyle(q('#stmtSbar')).position,
                sbarH: Math.round(q('#stmtSbar').getBoundingClientRect().height),
                allTxt: t(q('#stmtAll')), bulkTxt: t(q('#stmtBulkAi')), bulkDisabled: q('#stmtBulkAi').disabled,
                chips: [...document.querySelectorAll('#stmtFilter .v23fchip')].map(b => t(b)),
                ck: document.querySelectorAll('#stmtList .stmt .stmtck').length,
                badges: [...document.querySelectorAll('#stmtList .v23aistat')].map(b => t(b)),
                banner: q('#aiBanner').hidden ? '' : t(q('#aiBannerTitle')),
                sw: document.documentElement.scrollWidth
              };
            }"""
            s2 = page.evaluate(S2_JS)
            used_date = TODAY
            if s2["cards"] == 0:
                # 자정 직후 — 오늘 판매 내역이 아직 없으면 어제 날짜로 바꿔 실제 카드가 있는 화면을 확인한다 (읽기 전용 · 날짜 입력만)
                yday = (datetime.datetime.now(KST).date() - datetime.timedelta(days=1)).strftime("%Y-%m-%d")
                page.fill("#stmtDate", yday)
                page.wait_for_timeout(1200)
                s2 = page.evaluate(S2_JS)
                used_date = yday
            s2["date"] = used_date
            st["tab2"] = s2
            ok("390 2번 탭 — 스티키 툴바(#stmtTop) 안에 검색바(40px) · 전체 선택 · 🤖 선택 AI대행발송 · 필터 칩 · 배너 · 카드마다 체크박스(.stmtck)",
               s2["cards"] >= 1 and s2["inTop"] and s2["sticky"] == "sticky" and s2["sbarPos"] == "sticky" and s2["sbarH"] == 40
               and "전체 선택" in s2["allTxt"] and "선택 AI대행발송" in s2["bulkTxt"]
               and len(s2["chips"]) == 4 and "전체" in s2["chips"][0] and "성공" in s2["chips"][1]
               and "못함" in s2["chips"][2] and "대기" in s2["chips"][3]
               and s2["ck"] == s2["cards"], (s2["cards"], s2["inTop"], s2["chips"], s2["bulkTxt"]))
            f2 = fit(page)
            ok("390 2번 탭 가로 넘침 0 · 글자 잘림 0", f2["sw"] <= 390 and not f2["over"]
               and not clipped(page, ["#stmtAll", "#stmtBulkAi", ".v23fchip", "#aiBannerTitle", ".v23aistat", ".sendrow .btn"]), f2)
            page.evaluate("() => window.scrollTo(0, 0)")
            page.wait_for_timeout(300)
            page.screenshot(path=os.path.join(PREVIEW, "live_v23_390_tab2.png"))
            print("SHOT", os.path.join(PREVIEW, "live_v23_390_tab2.png"))
            ok("390 콘솔 오류 0", not [e for e in errs if "favicon" not in e and "Quota" not in e and "quota" not in e and "429" not in e], errs[:5])
        ctx.close()

        # ── 320px ─────────────────────────────────────────────
        errs2 = []
        ctx2 = b.new_context(viewport={"width": 320, "height": 740}, device_scale_factor=2,
                             locale="ko-KR", timezone_id="Asia/Seoul", service_workers="block")
        p2 = ctx2.new_page()
        p2.route("**/*", guard)
        p2.on("console", lambda m: errs2.append(m.text) if m.type == "error" else None)
        p2.on("pageerror", lambda e: errs2.append("pageerror: " + str(e)))
        p2.goto(URL + "?v=23&livecheck=" + str(int(time.time())), wait_until="load", timeout=60000)
        p2.wait_for_timeout(1500)
        if unlock(p2):
            p2.wait_for_timeout(2000)
            tab(p2, "customers", 900)
            f = fit(p2)
            ok("320 3번 탭 가로 넘침 0 · 두 칸 라벨 잘림 0",
               f["sw"] <= 320 and not f["over"] and not clipped(p2, ["#btnAddrDB .db-t", "#btnAiCs .db-t", ".v23fold-t"]), f)
            p2.click("#btnAiCs")
            p2.wait_for_timeout(500)
            f2 = fit(p2)
            ok("320 AI CS 시트 가로 넘침 0 · 시트 320폭", f2["sw"] <= 320 and not f2["over"]
               and p2.evaluate("() => Math.round(document.querySelector('#aiCsSheet .sheet').getBoundingClientRect().width)") == 320, f2)
            p2.click("#aiCsX")
            p2.wait_for_timeout(200)
            tab(p2, "statement", 900)
            f3 = fit(p2)
            ok("320 2번 탭 가로 넘침 0 · 툴바 글자 잘림 0", f3["sw"] <= 320 and not f3["over"]
               and not clipped(p2, ["#stmtAll", "#stmtBulkAi", ".v23fchip", ".v23aistat", ".sendrow .btn"]), f3)
            ok("320 콘솔 오류 0", not [e for e in errs2 if "favicon" not in e and "Quota" not in e and "quota" not in e and "429" not in e], errs2[:5])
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
    after_docs = rest_docs()
    after_counts = rest_counts()
    if isinstance(before_docs, dict) and "error" not in before_docs and isinstance(after_docs, dict) and "error" not in after_docs:
        added = sorted(set(after_docs) - set(before_docs))
        removed = sorted(set(before_docs) - set(after_docs))
        changed = sorted(k for k in before_docs if k in after_docs and before_docs[k] != after_docs[k])
        ok("운영 shops/seori — 검사로 추가·삭제된 문서 0건 (동시 실사용 변동만 있을 수 있음)",
           not removed and not added, {"added": added[:5], "removed": removed[:5], "changed": changed[:5]})
        st["firestore"] = {"n_before": len(before_docs), "n_after": len(after_docs),
                           "added": added[:10], "removed": removed[:10], "changed": changed[:10],
                           "md5_before": docs_md5(before_docs), "md5_after": docs_md5(after_docs)}
        ok("운영 shops/seori — 검사 앞뒤 개수·지문 기록 (동시 입력이 없으면 md5 동일)",
           before_counts == after_counts, {"before": before_counts, "after": after_counts})
    else:
        ok("운영 shops/seori 스냅샷 읽기 (GET 전용)", False,
           {"before": str(before_docs)[:200], "after": str(after_docs)[:200]})

    json.dump({"results": results, "state": st, "blocked": blocked,
               "requests_seen": sorted(set(requests_seen))[:60]},
              open(os.path.join(LOGS, "test_v23_live_result.json"), "w"), ensure_ascii=False, indent=1)
    bad = [r for r in results if not r[1]]
    print(f"\n=== {len(results) - len(bad)}/{len(results)} 통과 ===")
    if bad:
        print("실패:")
        for n, _, d in bad:
            print(" -", n, "—", str(d)[:300])
        raise SystemExit(1)


if __name__ == "__main__":
    main()
