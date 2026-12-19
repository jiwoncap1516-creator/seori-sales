#!/usr/bin/env python3
"""서리놀이터 v18 — 배포 주소 읽기 전용 검사

· 라이브 index.html · sw.js md5 = 로컬 파일 md5 (v18 그대로 서빙되는지)
· 라이브 sw.js 캐시 seori-sales-v18 · v18 마커 5가지(복구 보호 · 번호/콜라주 갱신 · 사진 키 g.key ·
  인라인 kUnit · 콜라주 말줄임 · 320px 헤더) · 기존 v17/v16/v15/v13/v12 기능 마커 유지
· 비밀번호 1515 로 열어 1·2·3·4번 탭 읽기만 (데이터를 바꾸는 버튼은 Never 누른다)
· 4번 탭 ↩️ 복구 상자 · 1번 탭 '저장 시점으로 되돌릴까요?' 확인 창은 이 브라우저 localStorage 에만
  들어 있는 '저장 시점 스냅샷'(기기 전용 키 · v12:true 라 Firestore 로 올라가지 않음)으로 띄우고
  Escape 로 닫는다 — '확인'은 절대 누르지 않는다
· 390/320 가로 넘침 0 · 320 헤더 제목 안 잘림 · 콘솔 오류 0
· 운영 Firestore(dream-karrot-shop shops/seori) 앞뒤 지문(md5)·개수가 그대로인지 GET 으로만 확인

실행:
  LD_LIBRARY_PATH=/workspace/.pwlibs/root/usr/lib/x86_64-linux-gnu:/workspace/.pwlibs/root/usr/lib \
    python3 tests/test_v18_live_readonly.py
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
PREVIEW = os.path.join(ROOT, "_test", "v18_live")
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
        if (r.right > window.innerWidth + 1.5 && !el.closest('.tabbar')) over.push((el.id ? '#' + el.id : el.className || el.tagName) + ':' + Math.round(r.right));
      });
      return { sw: de.scrollWidth, iw: window.innerWidth, over: over.slice(0, 8) };
    }""")


def header_info(page):
    return page.evaluate(r"""() => {
      const h = document.querySelector('.brand-t h1'), s = document.querySelector('.top-sum');
      const p = document.querySelector('#topDate');
      const hb = h.getBoundingClientRect(), sb = s.getBoundingClientRect();
      return { h1: h.textContent, hsw: h.scrollWidth, hcw: h.clientWidth,
               hright: Math.round(hb.right), sleft: Math.round(sb.left),
               pright: Math.round(p.getBoundingClientRect().right),
               sw: document.documentElement.scrollWidth, iw: window.innerWidth,
               sum: s.textContent.replace(/\s+/g, ' ').trim(), ssw: s.scrollWidth, scw: s.clientWidth };
    }""")


def tab(page, name, wait=600):
    page.click(f".tabbar .tb[data-tab='{name}']")
    page.wait_for_timeout(wait)


def main():
    os.makedirs(PREVIEW, exist_ok=True)
    os.makedirs(LOGS, exist_ok=True)
    errs = []
    before_rest = rest_counts()
    fp_before = rest_fingerprint()
    local_index = open(os.path.join(ROOT, "index.html"), "rb").read()
    local_sw = open(os.path.join(ROOT, "sw.js"), "rb").read()
    md5_local_index = hashlib.md5(local_index).hexdigest()
    md5_local_sw = hashlib.md5(local_sw).hexdigest()
    st = {}

    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                            locale="ko-KR", timezone_id="Asia/Seoul", service_workers="block")
        page = ctx.new_page()
        page.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
        page.goto(URL + "?v=18&livecheck=" + str(int(time.time())), wait_until="load", timeout=60000)
        page.wait_for_timeout(1500)

        src = page.evaluate("""async () => {
            const r = await fetch('./index.html?livecheck=' + Date.now(), {cache: 'no-store'});
            return r.ok ? await r.text() : ('HTTP ' + r.status);
        }""") or ""
        sw_txt = page.evaluate("""async () => {
            const r = await fetch('./sw.js?livecheck=' + Date.now(), {cache: 'no-store'});
            return r.ok ? await r.text() : ('HTTP ' + r.status);
        }""") or ""
        ok("★ GitHub Pages index.html md5 = 로컬 index.html md5 (v18 그대로 서빙)",
           hashlib.md5(src.encode("utf-8")).hexdigest() == md5_local_index,
           {"live": hashlib.md5(src.encode("utf-8")).hexdigest(), "local": md5_local_index})
        ok("★ GitHub Pages sw.js md5 = 로컬 sw.js md5",
           hashlib.md5(sw_txt.encode("utf-8")).hexdigest() == md5_local_sw,
           {"live": hashlib.md5(sw_txt.encode("utf-8")).hexdigest(), "local": md5_local_sw})
        ok("라이브 sw.js 캐시 = seori-sales-v18 · 옛 v17/v16/v15/v14 캐시 없음 · 아이콘 ?v=14 ASSETS 유지",
           "const CACHE = 'seori-sales-v18';" in sw_txt and "seori-sales-v17" not in sw_txt
           and "seori-sales-v16" not in sw_txt and "seori-sales-v15" not in sw_txt and "seori-sales-v14" not in sw_txt
           and all(("'./%s?v=14'" % f) in sw_txt for f in
                   ['manifest.webmanifest', 'icon-192.png', 'icon-512.png', 'icon-512-maskable.png', 'icon-180.png']),
           sw_txt[:300])
        ok("★ 라이브 index.html 이 v18 — ① 복구 보호(RESTORE_GUARD_UNTIL · askSnapRestore · restoreRemovedBy · 확인 — 되돌리기)",
           all(s in src for s in ["var RESTORE_GUARD_UNTIL = 0;", "function askSnapRestore(gone)",
                                  "function restoreRemovedBy(src, date)", "확인 — 되돌리기",
                                  "if (CF.open) return;", "if (Date.now() < RESTORE_GUARD_UNTIL) return;"]), "")
        ok("★ 라이브 index.html 이 v18 — ②③ 사진 키 g.key · refreshPhotosForDate · cleanupPhotosAfterDelete · clearSessionPhotos · remapPhotosAfterRestore",
           all(s in src for s in ["if (g && g.key) return d + '|g:' + String(g.key);", "function refreshPhotosForDate(ds, rebuild)",
                                  "function cleanupPhotosAfterDelete(de, gOld, oldPk)", "function clearSessionPhotos()",
                                  "clearSessionPhotos();", "function remapPhotosAfterRestore(ds, oldBuckets)",
                                  "var COL_SEQ = {};", "function entryKeyOf(e)"]), "")
        ok("★ 라이브 index.html 이 v18 — ④ 인라인 kUnit · 달력 400원 · ⑤ ellipsizeCol · 320 헤더 규칙",
           all(s in src for s in ["var p = kUnit(rawP);", "if (n < 1000) return num(n) + '원';",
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
            st["tab1"] = page.evaluate(r"""() => {
              const q = (s) => document.querySelector(s);
              const t = (el) => el ? el.textContent.replace(/\s+/g, ' ').trim() : '';
              return { rows: document.querySelectorAll('#todayList .entry').length,
                       count: t(q('#todayCount')), topSum: t(q('#topSum')),
                       saveTxt: t(q('#btnTodaySave')), resetTxt: t(q('#btnTodayReset')), restoreTxt: t(q('#btnTodayRestore')),
                       metaTxt: t(q('#taMeta')), h: (() => { const h = q('.brand-t h1'); return { sw: h.scrollWidth, cw: h.clientWidth }; })() };
            }""")
            t1 = st["tab1"]
            ok("1번 탭 — 💾 저장 · 초기화 · ↩️ 복구 3버튼 · 오늘 건수/합계 표시 · 390 헤더 제목 안 잘림",
               t1["saveTxt"] == "💾 저장" and t1["resetTxt"] == "초기화" and t1["restoreTxt"] == "↩️ 복구"
               and t1["count"] == f"{t1['rows']}건" and t1["h"]["sw"] <= t1["h"]["cw"] + 1, t1)
            f1 = fit(page)
            ok("390 1번 탭 가로 넘침 0", f1["sw"] <= 390 and not f1["over"], f1)
            shot = os.path.join(PREVIEW, "live_v18_390_tab1.png")
            page.screenshot(path=shot); print("SHOT", shot)

            tab(page, "statement")
            st["tab2"] = page.evaluate(r"""() => ({ cards: document.querySelectorAll('#stmtList .stmt').length,
              count: document.querySelector('#stmtCount').textContent, people: document.querySelector('#stmtPeople').textContent })""")
            f2 = fit(page)
            ok("390 2번 탭 — 손님별 정산서 카드 표시 · 가로 넘침 0", f2["sw"] <= 390 and not f2["over"], f2)
            shot = os.path.join(PREVIEW, "live_v18_390_tab2.png")
            page.screenshot(path=shot); print("SHOT", shot)

            tab(page, "customers")
            f3 = fit(page)
            ok("390 3번 탭 가로 넘침 0", f3["sw"] <= 390 and not f3["over"], f3)

            tab(page, "sales")
            st["tab4"] = page.evaluate(r"""() => ({ amt: document.querySelector('#todayAmt').textContent.replace(/\s+/g, ''),
              restoreRows: (() => { const b = document.querySelector('#restoreBox'); return b ? Array.from(b.querySelectorAll('.drrow')).map(r => r.getAttribute('data-dr')) : []; })() })""")
            f4 = fit(page)
            ok("390 4번 탭(매출) — 오늘 매출 표시 · 달력 · 가로 넘침 0", f4["sw"] <= 390 and not f4["over"] and "원" in st["tab4"]["amt"], (st["tab4"], f4))
            shot = os.path.join(PREVIEW, "live_v18_390_tab4.png")
            page.screenshot(path=shot); print("SHOT", shot)

            # ── 1번 탭 '저장 시점으로 되돌릴까요?' 확인 창 (이 브라우저 localStorage 에만 있는 스냅샷) ──
            todays = page.evaluate(r"""() => {
              const out = [];
              for (let i = 0; i < localStorage.length; i++){
                const k = localStorage.key(i);
                if (k.indexOf('seori.entry.v1.') === 0){
                  try { const o = JSON.parse(localStorage.getItem(k)); if (o && o.date) out.push(o); } catch(e){}
                }
              }
              return out;
            }""")
            tod = [e for e in todays if e.get("date") == TODAY]
            st["today_n"] = len(tod)
            if len(tod) >= 1:
                snap_items = [{"no": e.get("no", 0), "date": TODAY, "tiktok": e.get("tiktok", ""),
                               "kakao": e.get("kakao", ""), "price": e.get("price", 0), "ts": e.get("ts", "")} for e in tod[:-1]]
                snap = {"date": TODAY, "at": TODAY + "T00:00:00", "saved": True, "v12": True,
                        "total": sum(x["price"] for x in snap_items), "count": len(snap_items), "items": snap_items}
                page.evaluate(r"""(s) => { localStorage.setItem('seori.dayclose.v1.last', JSON.stringify(s)); }""", snap)
                page.reload(wait_until="load")
                page.wait_for_timeout(1200)
                unlock(page)
                page.wait_for_timeout(1500)
                page.evaluate("() => document.querySelector('#btnTodayRestore').click()")
                page.wait_for_timeout(250)
                cf = page.evaluate(r"""() => ({ hidden: document.querySelector('#confirmSheet').hidden,
                  title: document.querySelector('#cfTitle').textContent,
                  body: document.querySelector('#cfBody').textContent.replace(/\s+/g, ' ').trim(),
                  okTxt: document.querySelector('#cfOk').textContent, okDis: document.querySelector('#cfOk').disabled,
                  okCls: document.querySelector('#cfOk').className, sw: document.documentElement.scrollWidth, iw: window.innerWidth })""")
                ok("★ 라이브 1번 탭 ↩️ 복구 — 저장 시점 스냅샷이 지금 내역을 지우게 되면 확인 창('저장 시점으로 되돌릴까요?' · 0.45초 잠김 · 초록 확인 버튼)",
                   cf["hidden"] is False and cf["title"] == "저장 시점으로 되돌릴까요?"
                   and "지워져요" in cf["body"] and cf["okTxt"] == "확인 — 되돌리기"
                   and cf["okDis"] is True and "primary" in cf["okCls"] and cf["sw"] <= cf["iw"] + 1, cf)
                shot = os.path.join(PREVIEW, "live_v18_390_restore_confirm.png")
                page.screenshot(path=shot); print("SHOT", shot)
                page.keyboard.press("Escape")
                page.wait_for_timeout(300)
                ok("확인 창은 Escape 로만 닫음 — 확인(복구) 버튼은 누르지 않음 · 시트 닫힘",
                   page.evaluate("() => document.querySelector('#confirmSheet').hidden") is True, "")
                # 우리가 심은 기기 전용 스냅샷만 지운다 (Firestore 무관)
                page.evaluate("() => { localStorage.removeItem('seori.dayclose.v1.last'); }")
                page.reload(wait_until="load")
                page.wait_for_timeout(1000)
                unlock(page)
            else:
                ok("라이브 1번 탭 ↩️ 복구 확인 창 — 오늘 입력 내역이 0건이라 스냅샷 확인 창은 건너뜀(데이터 변경 0)", True, "")

            ok("390 콘솔 오류 0", not [e for e in errs if "favicon" not in e], errs[:5])
        ctx.close()

        # ── 320px — 헤더 제목 안 잘림 · 가로 넘침 0 ─────────────────────────
        errs2 = []
        ctx2 = b.new_context(viewport={"width": 320, "height": 740}, device_scale_factor=2,
                             locale="ko-KR", timezone_id="Asia/Seoul", service_workers="block")
        p2 = ctx2.new_page()
        p2.on("console", lambda m: errs2.append(m.text) if m.type == "error" else None)
        p2.on("pageerror", lambda e: errs2.append("pageerror: " + str(e)))
        p2.goto(URL + "?v=18&livecheck=" + str(int(time.time())), wait_until="load", timeout=60000)
        p2.wait_for_timeout(1500)
        if unlock(p2):
            p2.wait_for_timeout(2500)
            h3 = header_info(p2)
            st["hdr320"] = h3
            ok("★ 라이브 320px 헤더 — 제목 '서리놀이터 정산서' 안 잘림 · 오늘 금액과 안 겹침 · 가로 넘침 0",
               h3["hsw"] <= h3["hcw"] + 1 and h3["hright"] <= h3["sleft"] and h3["sw"] <= h3["iw"] + 1
               and h3["ssw"] <= h3["scw"] + 1 and h3["pright"] <= h3["sleft"], h3)
            shot = os.path.join(PREVIEW, "live_v18_320_header.png")
            p2.screenshot(path=shot); print("SHOT", shot)
            for tname in ("statement", "sales"):
                tab(p2, tname, 700)
                fh = fit(p2)
                ok(f"320 탭 '{tname}' 가로 넘침 0", fh["sw"] <= 320 and not fh["over"], fh)
            ok("320 콘솔 오류 0", not [e for e in errs2 if "favicon" not in e], errs2[:5])
        else:
            ok("320 비밀번호 1515 로 열림", False, "")
        ctx2.close()
        b.close()

    after_rest = rest_counts()
    fp_after = rest_fingerprint()
    ok("★ 운영 Firestore shops/seori — 검사 앞뒤 문서 개수·id 그대로",
       before_rest == after_rest and isinstance(before_rest, dict) and "error" not in before_rest,
       {"before": before_rest and {k: v for k, v in before_rest.items() if not k.endswith("_ids")},
        "after": after_rest and {k: v for k, v in after_rest.items() if not k.endswith("_ids")}})
    ok("★ 운영 Firestore shops/seori — 검사 앞뒤 지문(md5) 동일 (쓰기 0)",
       fp_before == fp_after and isinstance(fp_before, dict) and "error" not in fp_before,
       {"before": fp_before, "after": fp_after})

    json.dump({"results": results, "state": st}, open(os.path.join(LOGS, "test_v18_live_result.json"), "w"),
              ensure_ascii=False, indent=1)
    bad = [r for r in results if not r[1]]
    print(f"\n=== {len(results) - len(bad)}/{len(results)} 통과 ===")
    if bad:
        print("실패:")
        for n, _, d in bad:
            print(" -", n, "—", str(d)[:300])
        raise SystemExit(1)


if __name__ == "__main__":
    main()
