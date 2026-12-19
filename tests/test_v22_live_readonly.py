#!/usr/bin/env python3
"""서리놀이터 v22 — 배포 주소 읽기 전용 검사

· 라이브 index.html · sw.js md5 = 로컬 파일 md5 (v22 그대로 서빙되는지)
· 라이브 sw.js 캐시 seori-sales-v22 · v22 마커 (⚡ 원클릭전송 · 🤖 AI대행발송 · photo_items · ai_send_queue ·
  960px JPEG 0.72 · window.open(business.kakao.com) · onSnapshot) · v21/v20/v19/v18 이하 기능 마커 유지
· 비밀번호 1515 로 열어 읽기만 — 데이터를 바꾸는 버튼(등록·초기화·삭제·복구·AI대행발송·사진 추가·원클릭전송)은
  누르지 않는다 (원클릭전송은 Firestore 쓰기는 없지만 다운로드·새 탭이 열리므로 라이브에서는 누르지 않는다)
· 운영 Firestore(dream-karrot-shop shops/seori) 쓰기 차단(Write/:commit/PATCH/DELETE 요청 abort)
  + 앞뒤 문서 개수·id·지문(md5) 그대로인지 GET 으로만 확인 (쓰기 0)
· 390px — 2번 탭 카드마다 `.sendrow` 1줄 2버튼(⚡ 원클릭전송 | 🤖 AI대행발송) · 글자 잘림/줄바꿈 0 · 가로 넘침 0 · 스크린샷 2장
· 320px — 같은 버튼 잘림/줄바꿈 0 · 가로 넘침 0 · 콘솔 오류 0

실행:
  LD_LIBRARY_PATH=/workspace/.pwlibs/root/usr/lib/x86_64-linux-gnu:/workspace/.pwlibs/root/usr/lib \\
    python3 tests/test_v22_live_readonly.py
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
PREVIEW = os.path.join(ROOT, "_test", "v22_live")
LOGS = os.path.join(ROOT, "tests", "logs")
results = []
COLS = ["entries", "regulars", "addrs", "addrdb", "hiddenCards", "archives", "photo_items", "ai_send_queue"]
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
        if (r.right > window.innerWidth + 1.5 && !el.closest('.tabbar') && !el.closest('.photo-strip')) over.push((el.id ? '#' + el.id : el.className || el.tagName) + ':' + Math.round(r.right));
      });
      return { sw: de.scrollWidth, iw: window.innerWidth, over: over.slice(0, 8) };
    }""")


def tab(page, name, wait=800):
    page.click(f".tabbar .tb[data-tab='{name}']")
    page.wait_for_timeout(wait)


BUTTONS_JS = r"""() => {
  const t = (el) => el ? el.textContent.replace(/\s+/g, ' ').trim() : '';
  const out = [];
  document.querySelectorAll('#stmtList .stmt').forEach(c => {
    const row = c.querySelector('.sendrow');
    const bs = row ? Array.from(row.querySelectorAll('button')) : [];
    bs.forEach(b => {
      const cs = getComputedStyle(b);
      const pad = parseFloat(cs.paddingLeft) + parseFloat(cs.paddingRight);
      const contentW = b.clientWidth - pad;
      const rng = document.createRange(); rng.selectNodeContents(b);
      const tw = rng.getBoundingClientRect().width;
      const rect = b.getBoundingClientRect();
      out.push({ name: t(c.querySelector('.cust-name')), act: b.getAttribute('data-act'), text: t(b),
        x: Math.round(rect.x), y: Math.round(rect.y), w: Math.round(rect.width), h: Math.round(rect.height),
        contentW: Math.round(contentW), textW: Math.round(tw), whiteSpace: cs.whiteSpace,
        fits: tw <= contentW + 0.5, sw: b.scrollWidth, cw: b.clientWidth,
        old: b.getAttribute('data-act') === 'copy-stmt' || b.getAttribute('data-act') === 'share-stmt' });
    });
  });
  return { buttons: out, cards: document.querySelectorAll('#stmtList .stmt').length };
}"""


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
    requests_seen = []
    before_docs = rest_docs()
    before_counts = rest_counts()
    fp_before = {"md5": docs_md5(before_docs), "n": len(before_docs)} if isinstance(before_docs, dict) and "error" not in before_docs else before_docs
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
        page.goto(URL + "?v=22&livecheck=" + str(int(time.time())), wait_until="load", timeout=60000)
        page.wait_for_timeout(1500)

        src = page.evaluate("""async () => {
            const r = await fetch('./index.html?livecheck=' + Date.now(), {cache: 'no-store'});
            return r.ok ? await r.text() : ('HTTP ' + r.status);
        }""") or ""
        sw_txt = page.evaluate("""async () => {
            const r = await fetch('./sw.js?livecheck=' + Date.now(), {cache: 'no-store'});
            return r.ok ? await r.text() : ('HTTP ' + r.status);
        }""") or ""
        ok("★ GitHub Pages index.html md5 = 로컬 index.html md5 (v22 그대로 서빙)",
           hashlib.md5(src.encode("utf-8")).hexdigest() == md5_local_index,
           {"live": hashlib.md5(src.encode("utf-8")).hexdigest(), "local": md5_local_index})
        ok("★ GitHub Pages sw.js md5 = 로컬 sw.js md5",
           hashlib.md5(sw_txt.encode("utf-8")).hexdigest() == md5_local_sw,
           {"live": hashlib.md5(sw_txt.encode("utf-8")).hexdigest(), "local": md5_local_sw})
        ok("라이브 sw.js 캐시 = seori-sales-v22 · 옛 v21~v14 캐시 없음 · 아이콘 ?v=14 ASSETS 유지",
           "const CACHE = 'seori-sales-v22';" in sw_txt
           and all(f"seori-sales-v{n}" not in sw_txt for n in (21, 20, 19, 18, 17, 16, 15, 14))
           and all((f"'./{f}?v=14'") in sw_txt for f in
                   ["manifest.webmanifest", "icon-192.png", "icon-512.png", "icon-512-maskable.png", "icon-180.png"]),
           sw_txt[:300])
        ok("★ 라이브 index.html 이 v22 — data-ver · app-version · ⚡ 원클릭전송 · 🤖 AI대행발송 마커",
           all(s in src for s in [
               'data-ver="v22"', '<meta name="app-version" content="v22">', "서리놀이터 정산서 v22",
               'data-act="oneclick-send"', "⚡ 원클릭전송", 'data-act="ai-send"', "🤖 AI대행발송",
               "⏳ AI대행 요청됨", "✅ AI대행 발송완료", "AI대행발송 요청을 취소할까요?",
               "📋 글 복사 + 사진 저장 완료! 비즈파트너 채팅방에 붙여넣기 하세요",
           ]), "")
        ok("★ 라이브 v22 — 원클릭전송 window.open('https://business.kakao.com', '_blank', 'noopener') · 링크 토스트",
           all(s in src for s in ["var BIZ_URL = 'https://business.kakao.com';",
                                  "window.open(BIZ_URL, '_blank', 'noopener')",
                                  "function toastLinkToast(", "function oneClickSend(g, btn)", "function sendRowHtml(g, n)"]), "")
        ok("★ 라이브 v22 — 사진 이중 저장 (photo_items · 960px · JPEG 0.72 · onSnapshot · 삭제 동기화)",
           all(s in src for s in ["var PH_CLOUD_COL = 'photo_items';", "var PH_MAX_SIDE = 960;", "var PH_JPEG_Q = 0.72;",
                                  "toDataURL('image/jpeg', PH_JPEG_Q)", "function phCompressFile(file)",
                                  "function photoWatch()", "function applyPhotoRemote(", "function phCloudDeleteItem(",
                                  "phCloudDeleteItems(allItems)", "seori.photos.del.v1"]), "")
        ok("★ 라이브 v22 — AI대행발송 큐 shops/seori/ai_send_queue · 요청/취소/발송완료 · onSnapshot",
           all(s in src for s in ["var AI_COL = 'ai_send_queue';", "function aiRequest(g, pk)", "function aiAskCancel(g, pk)",
                                  "function aiCancel(g, pk)", "function aiWatch()", "function aiPayloadOf(g, pk, dateStr)",
                                  "status: 'requested'", "key: pk,", "photoCount: n,"]), "")
        ok("★ 라이브 index.html 이 v21~v18 기능 유지 (화면·스크롤 유지 · 검색바 · 사진 영구 저장 · 복구 보호)",
           all(s in src for s in [
               "var UI_KEY = 'seori.ui_state.v1';", "function uiApplySaved(saved){", "function uiBootScroll(tab){",
               "position:-webkit-sticky;position:sticky;top:0;z-index:16;", 'id="stmtSbar"',
               "var PH_DB_NAME = 'seori_photos_v1';", "function phRestoreFromIDB()",
               "var RESTORE_GUARD_UNTIL = 0;", "function refreshPhotosForDate(ds, rebuild)",
               "function noNormMap(rows)", 'id="calGrid"', 'id="confirmSheet"', 'id="todayActs"']), "")

        opened = unlock(page)
        ok("비밀번호 1515 로 열린다 (읽기만 — 데이터를 바꾸는 버튼은 누르지 않음)", opened,
           page.text_content("#pinMsg") if not opened else "")
        if opened:
            page.wait_for_timeout(2500)
            tab(page, "statement", 1100)
            info = page.evaluate(BUTTONS_JS)
            btns = info["buttons"]
            ok("390 2번 탭 — 손님 카드마다 `.sendrow` 버튼 2개 (⚡ 원클릭전송 | 🤖 AI대행발송)",
               info["cards"] >= 1 and len(btns) == info["cards"] * 2 and
               all(btns[i]["act"] == "oneclick-send" and btns[i]["text"] == "⚡ 원클릭전송" and
                   btns[i + 1]["act"] == "ai-send" and btns[i + 1]["text"] == "🤖 AI대행발송"
                   for i in range(0, len(btns), 2)),
               (info["cards"], btns[:4]))
            ok("390 — 옛 📋 복사 · 📤 공유 버튼 없음 (sendrow 안)",
               all(not x["old"] for x in btns) and
               page.evaluate("() => !document.querySelector('#stmtList [data-act=\"copy-stmt\"], #stmtList [data-act=\"share-stmt\"]')"))
            pairs = [btns[i:i + 2] for i in range(0, len(btns), 2)]
            ok("390 — 카드마다 1줄 2버튼 (같은 y · 나란히) · 글자 잘림/줄바꿈 0",
               btns and all(p[0]["y"] == p[1]["y"] and p[0]["x"] < p[1]["x"] for p in pairs)
               and all(x["fits"] and x["whiteSpace"] == "nowrap" and x["sw"] <= x["cw"] for x in btns), btns[:4])
            f = fit(page)
            ok("390 2번 탭 가로 넘침 0", f["sw"] <= 390 and not f["over"], f)
            page.evaluate("() => { const b = document.querySelector('#stmtList .sendrow'); if (b) window.scrollTo(0, Math.max(0, b.getBoundingClientRect().top + window.scrollY - 430)); }")
            page.wait_for_timeout(450)
            page.screenshot(path=os.path.join(PREVIEW, "live_v22_390_tab2_buttons.png"))
            print("SHOT", os.path.join(PREVIEW, "live_v22_390_tab2_buttons.png"))
            # 두 번째 390 스크린샷 — 다음 손님 카드의 같은 버튼 줄 (스크롤을 더 내려서)
            page.evaluate("() => { const b = document.querySelectorAll('#stmtList .sendrow')[1]; if (b) window.scrollTo(0, Math.max(0, b.getBoundingClientRect().top + window.scrollY - 430)); }")
            page.wait_for_timeout(450)
            page.screenshot(path=os.path.join(PREVIEW, "live_v22_390_tab2_sendrow_close.png"))
            print("SHOT", os.path.join(PREVIEW, "live_v22_390_tab2_sendrow_close.png"))
            ok("390 콘솔 오류 0", not [e for e in errs if "favicon" not in e], errs[:5])
            st["cards"] = info["cards"]
            st["buttons_sample"] = btns[:4]
        ctx.close()

        # ── 320px ─────────────────────────────────────────────
        errs2 = []
        ctx2 = b.new_context(viewport={"width": 320, "height": 740}, device_scale_factor=2,
                             locale="ko-KR", timezone_id="Asia/Seoul", service_workers="block")
        p2 = ctx2.new_page()
        p2.route("**/*", guard)
        p2.on("console", lambda m: errs2.append(m.text) if m.type == "error" else None)
        p2.on("pageerror", lambda e: errs2.append("pageerror: " + str(e)))
        p2.goto(URL + "?v=22&livecheck=" + str(int(time.time())), wait_until="load", timeout=60000)
        p2.wait_for_timeout(1500)
        if unlock(p2):
            p2.wait_for_timeout(2500)
            tab(p2, "statement", 1100)
            i2 = p2.evaluate(BUTTONS_JS)
            b2 = i2["buttons"]
            pairs2 = [b2[i:i + 2] for i in range(0, len(b2), 2)]
            ok("320 — 카드마다 1줄 2버튼 · 글자 잘림/줄바꿈 0 · 가로 넘침 0",
               i2["cards"] >= 1 and all(p[0]["y"] == p[1]["y"] and p[0]["x"] < p[1]["x"] for p in pairs2)
               and all(x["fits"] and x["whiteSpace"] == "nowrap" and x["sw"] <= x["cw"] for x in b2), b2[:4])
            f2 = fit(p2)
            ok("320 2번 탭 가로 넘침 0", f2["sw"] <= 320 and not f2["over"], f2)
            p2.screenshot(path=os.path.join(PREVIEW, "live_v22_320_tab2_buttons.png"))
            print("SHOT", os.path.join(PREVIEW, "live_v22_320_tab2_buttons.png"))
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
        ok("운영 shops/seori 스냅샷 읽기", False, {"before": before_docs, "after": after_docs})

    json.dump({"results": results, "state": st, "blocked": blocked,
               "requests_seen": sorted(set(requests_seen))[:60]},
              open(os.path.join(LOGS, "test_v22_live_result.json"), "w"), ensure_ascii=False, indent=1)
    bad = [r for r in results if not r[1]]
    print(f"\n=== {len(results) - len(bad)}/{len(results)} 통과 ===")
    if bad:
        print("실패:")
        for n, _, d in bad:
            print(" -", n, "—", str(d)[:300])
        raise SystemExit(1)


if __name__ == "__main__":
    main()
