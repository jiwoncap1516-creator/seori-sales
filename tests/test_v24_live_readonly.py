#!/usr/bin/env python3
"""서리놀이터 v24 — 배포 주소 읽기 전용 검사

· 라이브 index.html · sw.js md5 = 로컬 파일 md5 (v24 그대로 서빙되는지)
· 라이브 sw.js 캐시 seori-sales-v24 · v24 마커
  (원클릭전송 시분초 타임스탬프·650ms 순차 · ⬇️ 사진만 다운로드 3칸 레이아웃 · 2번 탭 콜라주 UI 제거 ·
   seori.ui_state.v1 phOpen·stmtSel·cjSel · 스크롤 보호·pageshow)
· 비밀번호 1515 로 열어 읽기만 — 데이터를 바꾸는 버튼(등록·초기화·삭제·복구·AI대행발송·원클릭전송·⬇️다운로드·사진 추가)은 누르지 않는다
  (탭 이동 · 날짜칸 값 변경만)
· 운영 Firestore(dream-karrot-shop shops/seori) 쓰기 차단(Write/:commit/PATCH/DELETE 요청 abort)
  + 앞뒤 문서 개수·id·지문(md5) 그대로인지 GET 으로만 확인 (쓰기 0)
· 390px — 2번 탭 카드 하단 1줄 3칸(⚡ 원클릭전송 | ⬇️ 48px | 🤖 AI대행발송) · 글자 잘림/줄바꿈 0 · 가로 넘침 0
  · 2번 탭 카드에 콜라주 버튼(.colbtn)·합본 미리보기(.colres) 0 · 사진 첨부 UI(연속 찍기·여러 장 올리기) 존재 · 스크린샷
· 320px — 같은 3칸 버튼 잘림/줄바꿈 0 · 가로 넘침 0 · 스크린샷 · 콘솔 오류 0

실행:
  LD_LIBRARY_PATH=/workspace/.pwlibs/root/usr/lib/x86_64-linux-gnu:/workspace/.pwlibs/root/usr/lib \\
    python3 tests/test_v24_live_readonly.py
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
PREVIEW = os.path.join(ROOT, "_test", "v24_live")
LOGS = os.path.join(ROOT, "tests", "logs")
results = []
COLS = ["entries", "regulars", "addrs", "addrdb", "hiddenCards", "archives", "photo_items", "ai_send_queue", "ai_cs_board"]
BIZ = "https://business.kakao.com/space/10180313/channel/_rxlxaxln/chats"
KST = datetime.timezone(datetime.timedelta(hours=9))
TODAY = datetime.datetime.now(KST).date().strftime("%Y-%m-%d")
YDAY = (datetime.datetime.now(KST).date() - datetime.timedelta(days=1)).strftime("%Y-%m-%d")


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


def measure_sendrow(page):
    return page.evaluate(r"""() => {
      const out = [];
      document.querySelectorAll('#stmtList .sendrow').forEach(row => {
        const card = row.closest('.stmt');
        const name = card && card.querySelector('.cust-name') ? card.querySelector('.cust-name').textContent.trim() : '';
        const bs = [...row.querySelectorAll('button')].map(b => {
          const cs = getComputedStyle(b), r = b.getBoundingClientRect();
          const pad = parseFloat(cs.paddingLeft) + parseFloat(cs.paddingRight);
          const contentW = b.clientWidth - pad;
          const range = document.createRange(); range.selectNodeContents(b);
          const tw = range.getBoundingClientRect().width;
          return { act: b.getAttribute('data-act'), text: b.textContent.trim(), x: Math.round(r.x), y: Math.round(r.y),
                   w: Math.round(r.width), h: Math.round(r.height), contentW: Math.round(contentW), textW: Math.round(tw),
                   fontSize: cs.fontSize, whiteSpace: cs.whiteSpace, fits: tw <= contentW + 0.6,
                   sw: b.scrollWidth, cw: b.clientWidth };
        });
        out.push({ name, buttons: bs });
      });
      const de = document.documentElement;
      const over = [];
      document.querySelectorAll('body *').forEach(el => {
        const r = el.getBoundingClientRect();
        if (r.width === 0 || r.height === 0) return;
        if (getComputedStyle(el).visibility === 'hidden') return;
        if (r.right > window.innerWidth + 1.5 && !el.closest('.tabbar') && !el.closest('.photo-strip')) over.push((el.id ? '#' + el.id : el.className || el.tagName) + ':' + Math.round(r.right));
      });
      const firstCard = document.querySelector('#stmtList .stmt');
      const photo = firstCard ? firstCard.querySelector('.photo-box') : null;
      return {
        rows: out, sw: de.scrollWidth, iw: window.innerWidth, over: over.slice(0, 8),
        cards: document.querySelectorAll('#stmtList .stmt').length,
        colbtn: document.querySelectorAll('#stmtList .colbtn').length,
        colres: document.querySelectorAll('#stmtList .colres').length,
        photoUi: photo ? {
          hasToggle: !!photo.querySelector('.photo-toggle'),
          cam: !!(photo.querySelector('[data-act="photo-cam"]')),
          pick: !!(photo.querySelector('[data-act="photo-pick"]')),
          camTxt: photo.querySelector('[data-act="photo-cam"]') ? photo.querySelector('[data-act="photo-cam"]').textContent.trim() : '',
          pickTxt: photo.querySelector('[data-act="photo-pick"]') ? photo.querySelector('[data-act="photo-pick"]').textContent.trim() : ''
        } : null
      };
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


def sendrow_good(m):
    rows = m["rows"]
    if not rows:
        return False, "no rows"
    for row in rows:
        bs = row["buttons"]
        if len(bs) != 3:
            return False, (row["name"], bs)
        acts = [b["act"] for b in bs]
        if acts[0] != "oneclick-send" or acts[1] != "photo-download" or acts[2] not in ("ai-send", "v23-ai-retry"):
            return False, (row["name"], acts)
        if bs[1]["text"] != "⬇️" or not (44 <= bs[1]["w"] <= 48):
            return False, (row["name"], bs[1])
        if not (bs[0]["y"] == bs[1]["y"] == bs[2]["y"] and bs[0]["x"] < bs[1]["x"] < bs[2]["x"]):
            return False, (row["name"], [(b["x"], b["y"]) for b in bs])
        if not (bs[0]["h"] == bs[1]["h"] == bs[2]["h"]):
            return False, (row["name"], [b["h"] for b in bs])
        if not all(b["fits"] and b["whiteSpace"] == "nowrap" and b["sw"] <= b["cw"] for b in bs):
            return False, (row["name"], [(b["text"], b["fits"], b["sw"], b["cw"], b["textSize"] if "textSize" in b else b["fontSize"]) for b in bs])
    return True, ""


def main():
    os.makedirs(PREVIEW, exist_ok=True)
    os.makedirs(LOGS, exist_ok=True)
    errs = []
    blocked = []
    requests_seen = []
    before_docs = rest_docs()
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
            is_write = (mth in ("PUT", "PATCH", "DELETE")
                        or ":commit" in u or "/Write/" in u or "/Write?" in u
                        or ":batchWrite" in u)
            if is_write:
                blocked.append(mth + " " + u[:160])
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
        page.goto(URL + "?v=24&livecheck=" + str(int(time.time())), wait_until="load", timeout=60000)
        page.wait_for_timeout(1500)

        src = page.evaluate("""async () => {
            const r = await fetch('./index.html?livecheck=' + Date.now(), {cache: 'no-store'});
            return r.ok ? await r.text() : ('HTTP ' + r.status);
        }""") or ""
        sw_txt = page.evaluate("""async () => {
            const r = await fetch('./sw.js?livecheck=' + Date.now(), {cache: 'no-store'});
            return r.ok ? await r.text() : ('HTTP ' + r.status);
        }""") or ""
        ok("★ GitHub Pages index.html md5 = 로컬 index.html md5 (v24 그대로 서빙)",
           hashlib.md5(src.encode("utf-8")).hexdigest() == md5_local_index,
           {"live": hashlib.md5(src.encode("utf-8")).hexdigest(), "local": md5_local_index})
        ok("★ GitHub Pages sw.js md5 = 로컬 sw.js md5",
           hashlib.md5(sw_txt.encode("utf-8")).hexdigest() == md5_local_sw,
           {"live": hashlib.md5(sw_txt.encode("utf-8")).hexdigest(), "local": md5_local_sw})
        ok("라이브 sw.js 캐시 = seori-sales-v24 · 옛 v23~v14 캐시 없음 · 아이콘 ?v=14 ASSETS 유지",
           "const CACHE = 'seori-sales-v24';" in sw_txt
           and all(f"seori-sales-v{n}" not in sw_txt for n in (23, 22, 21, 20, 19, 18, 17, 16, 15, 14))
           and all((f"'./{f}?v=14'") in sw_txt for f in
                   ["manifest.webmanifest", "icon-192.png", "icon-512.png", "icon-512-maskable.png", "icon-180.png"]),
           sw_txt[:300])
        ok("★ 라이브 index.html 이 v24 — data-ver · app-version · 원클릭전송 당근 구조(시분초·650ms·60초 blob)",
           all(s in src for s in [
               'data-ver="v24"', '<meta name="app-version" content="v24">', "서리놀이터 정산서 v24",
               "function dlTimeStamp()", "DL_STAMP_SEQ += 1", "function dlStampFileName(", "function downloadJobsSeq(",
               "setTimeout(step, 650)", "}, 60000);", "function oneClickJobsOf(", "ONE_CLICK_BUSY"
           ]), "")
        ok("★ 라이브 v24 — 2번 탭 카드 하단 1줄 3칸 (48px 가운데 ⬇️ 사진만 다운로드) · photoDownloadOnly · '첨부된 사진이 없어요'",
           all(s in src for s in [
               ".sendrow{display:grid;grid-template-columns:minmax(0,1fr) 48px minmax(0,1fr);gap:6px;",
               'data-act="photo-download"', 'aria-label="첨부 사진만 다운로드"',
               "function photoDownloadOnly(g, btn)", "첨부된 사진이 없어요"
           ]), "")
        ok("★ 라이브 v24 — 2번 탭 콜라주 UI 제거 (collageBtnHtml · collageResultHtml 미표시) · 사진 첨부 UI 유지 (연속 찍기·여러 장 올리기·＋추가·✕)",
           "+ collageBtnHtml(g, n)" not in src and "+ collageResultHtml(g)" not in src
           and all(s in src for s in ['data-act="photo-cam"', 'data-act="photo-pick"', 'data-act="photo-add"',
                                      'class="px" data-act="photo-del"', "📸 연속 찍기", "🖼️ 여러 장 올리기"]), "")
        ok("★ 라이브 v24 — 화면 상태 유지 확장 (phOpen·stmtSel·cjSel · 즉시 저장 uiSaveNowWithScroll · 스크롤 보호 · pageshow)",
           all(s in src for s in [
               "phOpen: uiTrueKeys(PH_OPEN)", "stmtSel: uiTrueKeys(stmtSel)", "cjSel: uiTrueKeys(cjSel)",
               "function uiApplySavedSelections(", "function uiSaveNowWithScroll(", "function uiKeepScrollStart(",
               "function uiKeepScrollEnd(", "window.addEventListener('pageshow'", "ev.persisted", "uiRestoreViewAfterReturn("
           ]), "")
        ok("★ 라이브 v24 — 이전 기능 마커 유지 (v23 고객분류표·AI CS 시트·일괄 AI대행발송 · v22 photo_items·ai_send_queue · v21 ui_state · v20 .sbar · v19 IndexedDB)",
           all(s in src for s in [
               'id="btnAiCs"', 'id="btnFoldAll"', 'id="aiCsSheet"', 'id="stmtTop"', 'data-aifilter="requested"',
               'data-act="v23-ai-retry"', f"var BIZ_URL = '{BIZ}';", "window.open(BIZ_URL, '_blank', 'noopener')",
               "var PH_CLOUD_COL = 'photo_items';", "var PH_MAX_SIDE = 960;", "var PH_JPEG_Q = 0.72;",
               "var AI_COL = 'ai_send_queue';", "var UI_KEY = 'seori.ui_state.v1';",
               "var PH_DB_NAME = 'seori_photos_v1';", 'id="calGrid"', 'id="confirmSheet"'
           ]), "")

        opened = unlock(page)
        ok("비밀번호 1515 로 열린다 (읽기만 — 데이터를 바꾸는 버튼은 누르지 않음)", opened,
           page.text_content("#pinMsg") if not opened else "")
        if opened:
            page.wait_for_timeout(2200)
            tab(page, "statement", 1200)
            m = measure_sendrow(page)
            used_date = TODAY
            if m["cards"] == 0:
                page.fill("#stmtDate", YDAY)
                page.wait_for_timeout(1200)
                m = measure_sendrow(page)
                used_date = YDAY
            ok("390 2번 탭 — 카드마다 1줄 3칸 (⚡ 원클릭전송 | ⬇️ 48px | 🤖 AI대행발송) · 높이 동일 · 글자 잘림/줄바꿈 0 · 가로 넘침 0",
               m["cards"] >= 1 and sendrow_good(m)[0] and m["sw"] <= 390 and not m["over"]
               and all(r["buttons"][1]["w"] == 48 for r in m["rows"]),
               (sendrow_good(m)[1], m["over"], m["cards"], [(r["name"], [(b["text"], b["w"], b["h"], b["fits"]) for b in r["buttons"]]) for r in m["rows"][:3]]))
            ok("390 2번 탭 — 콜라주 버튼(.colbtn)·합본 미리보기(.colres) 0 · 사진 영역은 연속 찍기·여러 장 올리기·추가·썸네일 ✕ 만",
               m["colbtn"] == 0 and m["colres"] == 0 and m["photoUi"] and m["photoUi"]["cam"] and m["photoUi"]["pick"]
               and "📸 연속 찍기" in m["photoUi"]["camTxt"] and "🖼️ 여러 장 올리기" in m["photoUi"]["pickTxt"],
               (m["colbtn"], m["colres"], m["photoUi"]))
            f2 = {"sw": m["sw"], "over": m["over"]}
            ok("390 2번 탭 가로 넘침 0 · 글자 잘림 0",
               f2["sw"] <= 390 and not f2["over"] and not clipped(page, [".sendrow .btn", ".v23aistat", ".v23fchip", "#stmtAll", "#stmtBulkAi"]), f2)
            page.evaluate("() => window.scrollTo(0, 0)")
            page.wait_for_timeout(300)
            page.screenshot(path=os.path.join(PREVIEW, "live_v24_390_tab2_3buttons.png"))
            print("SHOT", os.path.join(PREVIEW, "live_v24_390_tab2_3buttons.png"))
            st["tab2_390"] = {"date": used_date, "cards": m["cards"], "rows": len(m["rows"]),
                              "first": m["rows"][0] if m["rows"] else None}
            ok("390 콘솔 오류 0", not [e for e in errs if "favicon" not in e and "Quota" not in e and "quota" not in e and "429" not in e], errs[:5])
        ctx.close()

        # ── 320px ──
        errs2 = []
        ctx2 = b.new_context(viewport={"width": 320, "height": 740}, device_scale_factor=2,
                             locale="ko-KR", timezone_id="Asia/Seoul", service_workers="block")
        p2 = ctx2.new_page()
        p2.route("**/*", guard)
        p2.on("console", lambda m: errs2.append(m.text) if m.type == "error" else None)
        p2.on("pageerror", lambda e: errs2.append("pageerror: " + str(e)))
        p2.goto(URL + "?v=24&livecheck=" + str(int(time.time())), wait_until="load", timeout=60000)
        p2.wait_for_timeout(1500)
        if unlock(p2):
            p2.wait_for_timeout(2000)
            tab(p2, "statement", 1100)
            m2 = measure_sendrow(p2)
            if m2["cards"] == 0:
                p2.fill("#stmtDate", YDAY)
                p2.wait_for_timeout(1100)
                m2 = measure_sendrow(p2)
            ok("320 2번 탭 — 카드마다 1줄 3칸 (⬇️ 44~48px) · 높이 동일 · 글자 잘림/줄바꿈 0 · 가로 넘침 0",
               m2["cards"] >= 1 and sendrow_good(m2)[0] and m2["sw"] <= 320 and not m2["over"]
               and 44 <= m2["rows"][0]["buttons"][1]["w"] <= 48,
               (sendrow_good(m2)[1], m2["over"], m2["cards"], [(r["name"], [(b["text"], b["w"], b["h"], b["fits"], b["textW"], b["contentW"]) for b in r["buttons"]]) for r in m2["rows"][:3]]))
            ok("320 2번 탭 — 콜라주 버튼·합본 미리보기 0 · 글자 잘림 0 · 가로 넘침 0",
               m2["colbtn"] == 0 and m2["colres"] == 0
               and not clipped(p2, [".sendrow .btn", ".v23aistat", ".v23fchip"]), (m2["colbtn"], m2["colres"]))
            p2.evaluate("() => window.scrollTo(0, 0)")
            p2.wait_for_timeout(300)
            p2.screenshot(path=os.path.join(PREVIEW, "live_v24_320_tab2_3buttons.png"))
            print("SHOT", os.path.join(PREVIEW, "live_v24_320_tab2_3buttons.png"))
            ok("320 콘솔 오류 0", not [e for e in errs2 if "favicon" not in e and "Quota" not in e and "quota" not in e and "429" not in e], errs2[:5])
        else:
            ok("320 비밀번호 1515 로 열림", False, "")
        ctx2.close()
        b.close()

    def is_write_req(r):
        mth, u = (r.split(" ", 1) + [""])[:2]
        return (mth in ("PUT", "PATCH", "DELETE") or ":commit" in u or "/Write/" in u
                or "/Write?" in u or ":batchWrite" in u)

    ok("★ 운영 Firestore 쓰기 요청 0건 — 검사 브라우저가 보낸 쓰기 요청·차단 모두 0",
       len(blocked) == 0 and not [r for r in requests_seen if is_write_req(r)],
       {"blocked": blocked[:5], "methods": sorted(set(r.split(" ")[0] for r in requests_seen))})
    after_docs = rest_docs()
    if isinstance(before_docs, dict) and "error" not in before_docs and isinstance(after_docs, dict) and "error" not in after_docs:
        added = sorted(set(after_docs) - set(before_docs))
        removed = sorted(set(before_docs) - set(after_docs))
        changed = sorted(k for k in before_docs if k in after_docs and before_docs[k] != after_docs[k])
        ok("운영 shops/seori — 검사로 추가·삭제된 문서 0건 (동시 실사용 변동만 있을 수 있음)",
           not removed and not added, {"added": added[:5], "removed": removed[:5], "changed": changed[:5]})
        st["firestore"] = {"n_before": len(before_docs), "n_after": len(after_docs),
                           "added": added[:10], "removed": removed[:10], "changed": changed[:10],
                           "md5_before": docs_md5(before_docs), "md5_after": docs_md5(after_docs)}
        ok("운영 shops/seori — 검사 앞뒤 지문 기록 (동시 입력이 없으면 md5 동일)",
           docs_md5(before_docs) == docs_md5(after_docs),
           {"before": docs_md5(before_docs), "after": docs_md5(after_docs)})
    else:
        ok("운영 shops/seori 스냅샷 읽기 (GET 전용)", False,
           {"before": str(before_docs)[:200], "after": str(after_docs)[:200]})

    json.dump({"results": results, "state": st, "blocked": blocked,
               "requests_seen": sorted(set(requests_seen))[:60]},
              open(os.path.join(LOGS, "test_v24_live_result.json"), "w"), ensure_ascii=False, indent=1)
    bad = [r for r in results if not r[1]]
    print(f"\n=== {len(results) - len(bad)}/{len(results)} 통과 ===")
    if bad:
        print("실패:")
        for n, _, d in bad:
            print(" -", n, "—", str(d)[:400])
        raise SystemExit(1)


if __name__ == "__main__":
    main()
