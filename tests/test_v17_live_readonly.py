#!/usr/bin/env python3
"""서리놀이터 v17 — 배포 주소 읽기 전용 검사 (📊 매출 탭 ↩️ 복구 · 번호 무결성 마커 · 실제 shops/seori 는 절대 건드리지 않는다)

하는 일
  · 라이브 index.html · sw.js 가 v17 인지 (캐시 seori-sales-v17 · 아이콘 ?v=14 그대로) + 로컬 파일과 md5 일치 확인
  · 라이브 index.html 에 v17 매출 ↩️ 복구 상자(#restoreBox · salesRestoreHtml · askSalesRestore · dr-b) · 번호 무결성
    (noNormMap · normalizeDayNos · syncNextNo · dayRolloverIfNeeded) · v16 골드 칩 · v15 매출 · v14 아이콘 · v13 기능 100% 유지 확인
  · v14 아이콘 4종(?v=14) HTTP 200 · md5 = 로컬 확인 · manifest · index link 그대로
  · 비밀번호 1515 로 열어 1·2·3·4번 탭 화면을 읽기만 한다
    (초기화·저장·복구·삭제·보관·공유·사진 첨부·선택 삭제 등 데이터를 바꾸는 버튼은 절대 누르지 않는다.
     2번 탭 날짜 입력(#stmtDate) 변경 · 사진 영역 접기/펴기 · 4번 탭 달력 날짜 클릭은 이 화면 안에서만 바뀌는 UI라 확인 후 되돌린다)
  · v17: 4번 탭 ↩️ 복구 상자 UI 를 확인하기 위해, 운영 GET 으로 읽은 최근 판매 날짜의 내역을 이 브라우저 localStorage 에만
    '저장 시점 스냅샷(seori.dayclose.v1.last)' · '초기화 직전 백업(seori.entry.bak.v1.last)' 으로 넣는다
    (이 두 키는 Firestore 로 올라가지 않는 이 기기 전용 값 · 확인 창은 Escape 로 닫고 '확인'은 누르지 않는다)
  · 390px 스크린샷 — 📊 매출 탭 ↩️ 복구 상자 · 복구 확인 창 · 1·2·3·4번 탭
  · 가로 넘침 0 · 콘솔 오류 0 · 운영 데이터(Firestore shops/seori) 앞뒤 지문(md5) · 개수가 검사 전후 그대로인지 GET 으로만 확인

실행:
  LD_LIBRARY_PATH=/workspace/.pwlibs/root/usr/lib/x86_64-linux-gnu:/workspace/.pwlibs/root/usr/lib \
    python3 tests/test_v17_live_readonly.py
"""
import datetime
import hashlib
import json
import os
import re
import sys
import time
import urllib.request

from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from altkey import alternate_key  # noqa: E402

URL = "https://jiwoncap1516-creator.github.io/seori-sales/"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PREVIEW = os.path.join(ROOT, "_test", "v17_live")
LOGS = os.path.join(ROOT, "tests", "logs")
results = []
COLS = ["entries", "regulars", "addrs", "addrdb", "hiddenCards", "archives"]
KST = datetime.timezone(datetime.timedelta(hours=9))
TODAY = datetime.datetime.now(KST).date().strftime("%Y-%m-%d")


def ok(name, cond, detail=""):
    results.append((name, bool(cond), detail))
    print(("PASS " if cond else "FAIL ") + name + (("  — " + str(detail)[:500]) if detail and not cond else ""))


def wait_until(fn, timeout=20000, step=300):
    end = time.time() + timeout / 1000
    while time.time() < end:
        try:
            if fn():
                return True
        except Exception:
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


def rest_counts():
    """운영 shops/seori 는 읽기(GET)만 한다 — 개수·id 확인용."""
    key = alternate_key(ROOT)
    if not key:
        return None
    try:
        tok = _token(key)
        base = "https://firestore.googleapis.com/v1/projects/dream-karrot-shop/databases/(default)/documents/shops/seori"
        out = {}
        for col in COLS:
            r = urllib.request.Request(base + "/" + col + "?pageSize=300",
                                       headers={"Authorization": "Bearer " + tok})
            docs = json.loads(urllib.request.urlopen(r, timeout=15).read()).get("documents", [])
            out[col] = len(docs)
            out[col + "_ids"] = sorted(d["name"].split("/")[-1] for d in docs)
        return out
    except Exception as e:  # noqa: BLE001
        return {"error": str(e)}


def rest_entries_dates():
    """entries 의 날짜별 손님 이름만 GET 으로 읽는다 (쓰기 없음)."""
    key = alternate_key(ROOT)
    if not key:
        return None
    try:
        tok = _token(key)
        base = "https://firestore.googleapis.com/v1/projects/dream-karrot-shop/databases/(default)/documents/shops/seori/entries"
        docs, page = [], None
        while True:
            u = base + "?pageSize=300" + (("&pageToken=" + page) if page else "")
            r = urllib.request.Request(u, headers={"Authorization": "Bearer " + tok})
            j = json.loads(urllib.request.urlopen(r, timeout=15).read())
            docs += j.get("documents", [])
            page = j.get("nextPageToken")
            if not page:
                break
        out = []
        for d in docs:
            f = d.get("fields", {})
            out.append({
                "id": d["name"].split("/")[-1],
                "no": int((f.get("no", {}) or {}).get("integerValue", 0) or 0),
                "date": (f.get("date", {}) or {}).get("stringValue", ""),
                "tiktok": (f.get("tiktok", {}) or {}).get("stringValue", ""),
                "kakao": (f.get("kakao", {}) or {}).get("stringValue", ""),
                "price": int((f.get("price", {}) or {}).get("integerValue", 0) or 0),
                "ts": (f.get("ts", {}) or {}).get("stringValue", ""),
            })
        return out
    except Exception as e:  # noqa: BLE001
        return {"error": str(e)}


def rest_dayclose():
    """shops/seori/config/dayclose 의 recs 맵만 GET 으로 읽는다 (쓰기 없음)."""
    key = alternate_key(ROOT)
    if not key:
        return None
    try:
        tok = _token(key)
        u = "https://firestore.googleapis.com/v1/projects/dream-karrot-shop/databases/(default)/documents/shops/seori/config/dayclose"
        r = urllib.request.Request(u, headers={"Authorization": "Bearer " + tok})
        j = json.loads(urllib.request.urlopen(r, timeout=15).read())
        f = j.get("fields", {})
        mp = (f.get("recs", {}) or {}).get("mapValue", {}).get("fields", {}) or {}
        out = []
        for k, v in mp.items():
            vf = (v or {}).get("mapValue", {}).get("fields", {}) or {}
            its = []
            for iv in ((vf.get("items", {}) or {}).get("arrayValue", {}) or {}).get("values", []) or []:
                inf = (iv or {}).get("mapValue", {}).get("fields", {}) or {}
                its.append({"ts": (inf.get("ts", {}) or {}).get("stringValue", ""),
                            "price": int((inf.get("price", {}) or {}).get("integerValue", 0) or 0)})
            out.append({
                "id": k,
                "date": (vf.get("date", {}) or {}).get("stringValue", ""),
                "total": int((vf.get("total", {}) or {}).get("integerValue", 0) or 0),
                "count": int((vf.get("count", {}) or {}).get("integerValue", 0) or 0),
                "del": (int((vf.get("del", {}) or {}).get("integerValue", 0) or 0)
                        or (1 if (vf.get("del", {}) or {}).get("booleanValue", False) else 0)),
                "items": its,
            })
        return out
    except Exception as e:  # noqa: BLE001
        return {"error": str(e)}


def _fs_get(u, tok):
    r = urllib.request.Request(u, headers={"Authorization": "Bearer " + tok})
    return json.loads(urllib.request.urlopen(r, timeout=15).read())


def rest_fingerprint():
    """운영 shops/seori 전체 문서(컬렉션 6 + config 5)의 이름·updateTime·필드를 md5 로 묶은 지문 — GET 만."""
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


def ln_styles(page):
    """2번 탭 정산서 줄(.lines li)의 상품 번호 칩·금액 스타일을 읽는다 (v16 B안 검증용 · 읽기만)."""
    return page.evaluate(r"""() => {
      const out = [];
      document.querySelectorAll('#stmtList .stmt').forEach(c => {
        const name = c.querySelector('.cust-name') ? c.querySelector('.cust-name').textContent.trim() : '';
        const cbox = c.getBoundingClientRect();
        c.querySelectorAll('.lines li').forEach(li => {
          const no = li.querySelector('.ln-no'), b = li.querySelector('.ln-no b'), i = li.querySelector('.ln-no i'), amt = li.querySelector('.ln-amt');
          if (!no || !amt) { out.push({ name, bad: 'missing' }); return; }
          const cs = getComputedStyle(no), cb2 = b ? getComputedStyle(b) : null, ci = i ? getComputedStyle(i) : null;
          const ca = getComputedStyle(amt), cl = getComputedStyle(li);
          const nbox = no.getBoundingClientRect(), abox = amt.getBoundingClientRect();
          const lbox = li.getBoundingClientRect();
          out.push({
            name, no: no.textContent.trim(), b: b ? b.textContent.trim() : '', i: i ? i.textContent.trim() : '',
            amt: amt.textContent.trim(),
            noSize: parseFloat(cs.fontSize), noWeight: cs.fontWeight, noColor: cs.color, noBg: cs.backgroundColor,
            noBorderW: cs.borderTopWidth, noBorderStyle: cs.borderTopStyle, noBorderColor: cs.borderTopColor,
            noRadius: cs.borderTopLeftRadius, noShadow: cs.boxShadow,
            noW: Math.round(nbox.width), noH: Math.round(nbox.height),
            bSize: b ? parseFloat(cb2.fontSize) : 0, bWeight: b ? cb2.fontWeight : '',
            iSize: i ? parseFloat(ci.fontSize) : 0, iStyle: i ? ci.fontStyle : '', iColor: i ? ci.color : '',
            amtSize: parseFloat(ca.fontSize), amtWeight: ca.fontWeight, amtColor: ca.color,
            padTop: cl.paddingTop, padBottom: cl.paddingBottom, gap: cl.columnGap,
            liH: Math.round(lbox.height),
            noInLi: nbox.left >= lbox.left - 1 && nbox.right <= lbox.right + 1 && nbox.top >= lbox.top - 1 && nbox.bottom <= lbox.bottom + 1,
            amtInLi: abox.left >= lbox.left - 1 && abox.right <= lbox.right + 1 && abox.top >= lbox.top - 1 && abox.bottom <= lbox.bottom + 1,
            inCard: nbox.right <= cbox.right + 1 && abox.right <= cbox.right + 1 && nbox.left >= cbox.left - 1,
            gapPx: Math.round(abox.left - nbox.right),
            noClip: no.scrollWidth <= no.clientWidth + 1 && no.scrollHeight <= no.clientHeight + 1,
            bClip: b ? (b.scrollWidth <= b.clientWidth + 1 && b.scrollHeight <= b.clientHeight + 1) : false,
            iClip: i ? (i.scrollWidth <= i.clientWidth + 1 && i.scrollHeight <= i.clientHeight + 1) : false,
            amtClip: amt.scrollWidth <= amt.clientWidth + 1 && amt.scrollHeight <= amt.clientHeight + 1,
            sw: document.documentElement.scrollWidth, iw: window.innerWidth
          });
        });
      });
      return out;
    }""")



def main():
    os.makedirs(PREVIEW, exist_ok=True)
    os.makedirs(LOGS, exist_ok=True)
    errs = []
    before_rest = rest_counts()
    fp_before = rest_fingerprint()
    entries_dates = rest_entries_dates()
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
        page.goto(URL + "?v=17&livecheck=" + str(int(time.time())), wait_until="load", timeout=60000)
        page.wait_for_timeout(1500)

        src = page.evaluate("""async () => {
            const r = await fetch('./index.html?livecheck=' + Date.now(), {cache: 'no-store'});
            return r.ok ? await r.text() : ('HTTP ' + r.status);
        }""") or ""
        sw_txt = page.evaluate("""async () => {
            const r = await fetch('./sw.js?livecheck=' + Date.now(), {cache: 'no-store'});
            return r.ok ? await r.text() : ('HTTP ' + r.status);
        }""") or ""

        md5_live_index = hashlib.md5(src.encode("utf-8")).hexdigest()
        md5_live_sw = hashlib.md5(sw_txt.encode("utf-8")).hexdigest()
        ok("★ GitHub Pages index.html md5 = 로컬 index.html md5 (v17 그대로 서빙)",
           md5_live_index == md5_local_index, {"live": md5_live_index, "local": md5_local_index})
        ok("★ GitHub Pages sw.js md5 = 로컬 sw.js md5",
           md5_live_sw == md5_local_sw, {"live": md5_live_sw, "local": md5_local_sw})
        ok("라이브 sw.js 캐시 이름이 seori-sales-v17 · v16/v15/v14 캐시 없음 · 아이콘 ?v=14 ASSETS 유지",
           "const CACHE = 'seori-sales-v17';" in sw_txt and "seori-sales-v16" not in sw_txt and "seori-sales-v15" not in sw_txt and "seori-sales-v14" not in sw_txt
           and all(("'./%s?v=14'" % f) in sw_txt for f in ['manifest.webmanifest', 'icon-192.png', 'icon-512.png', 'icon-512-maskable.png', 'icon-180.png']),
           sw_txt[:400])
        ok("★ 라이브 index.html 이 v17 — 📊 매출 탭 ↩️ 복구 상자(restoreBox · 초기화 직전/저장 시점/삭제한 회차 · 확인 창) · 번호 무결성 · 안정화",
           all(s in src for s in ['id="restoreBox"', 'function salesRestoreHtml(ds)', 'function askSalesRestore(kind, ds)',
                                  'function saleTrashOf(ds)', 'data-dr-act="bak"', 'data-dr-act="snap"', 'data-dr-act="trash"',
                                  'function restoreEntrySnapshot(src, opts)', 'okClass: \'primary\'',
                                  'function noNormMap(rows)', 'function normalizeDayNos(ds)', 'function syncNextNo()',
                                  'function rawEntriesOn(ds)', 'function applyTodayBackup(src, ds)', 'function dayRolloverIfNeeded()',
                                  'function scheduleFlushRetry()', 'var WRITE_SEQ = {};', '.drbox{', '.drrow{', '.dr-b{'])
           and all(x not in src for x in ['id="btnDcRestore"', 'function doCloseRestore()', 'function doCloseSave()',
                                          'function paintCloseActs()', 'function askCloseSave()']),
           "")
        ok("라이브 index.html 이 v15 — 📊 매출 달력·기간·주별/월 · v14 아이콘 링크 ?v=14 · v13/v12 기능 100% 유지",
           all(s in src for s in ['data-act="cam"', 'id="rowCamIn"', 'var ICON_CAM', 'function phSort(list)',
                                  'function colBadgeOf(p, i)', 'class="colbtn"', 'data-act="collage"',
                                  'data-act="collage-save"', 'data-act="collage-share"', 'function buildCollage(g)',
                                  'function saveCollage(g)', 'function shareCollage(g)', 'class="colres"',
                                  'class="chipw"', 'class="chipx"', 'id="todayActs"', 'id="btnTodaySave"',
                                  'class="photo-toggle"', 'class="photo-body"', 'data-act="share-stmt"',
                                  'capture="environment"', 'id="custDateLab"', 'function custDate()',
                                  '!last.recId && !last.v12)', 'id="confirmSheet"',
                                  "if (kind === 'entries' && allowEntryDel !== true)", 'v13 (#25359',
                                  'id="todayCard"', 'id="calGrid"', 'id="prevM"', 'id="nextM"', 'id="detailCard"',
                                  'id="wkCard"', 'id="wkList"', 'id="wkTotal"', 'position:sticky;top:0;z-index:30',
                                  'function saleDayStat(ds)', 'function saleWeeksOf(ym)', 'function saleRangeStat(lo, hi)',
                                  'function paintWeekCard()', 'id="clearRange"', 'data-wk="', 'class="d-tbl"',
                                  './manifest.webmanifest?v=14', './icon-180.png?v=14', './icon-192.png?v=14']),
           src[:160])
        ok("★ 라이브 index.html 이 v16 — 2번 탭 상품 번호 B안(골드 테두리 칩 #FFF6DF · 2px #D9A84E · #3A2A12) CSS · <b>숫자</b><i>번</i> 마크업 · 340px 이하 규칙",
           all(s in src for s in [
               "background:#FFF6DF;border:2px solid #D9A84E;color:#3A2A12;",
               "min-width:66px;height:44px;padding:0 12px 0 13px;border-radius:12px;",
               ".ln-no b{font-size:25px;font-weight:900;letter-spacing:-.03em;line-height:1;font-variant-numeric:tabular-nums;align-self:center;}",
               ".ln-no i{font-style:normal;font-size:18px;font-weight:900;line-height:1;margin-left:2px;align-self:center;}",
               ".ln-amt{font-size:22px;font-weight:900;color:var(--ink);white-space:nowrap;font-variant-numeric:tabular-nums;letter-spacing:-.01em;}",
               ".lines li{display:flex;justify-content:space-between;align-items:center;gap:10px;padding:9px 2px;border-bottom:1px dashed var(--line);}",
               "@media (max-width:340px){",
               ".ln-no{min-width:58px;height:40px;padding:0 10px 0 11px;border-radius:11px;}",
               ".ln-no b{font-size:21px;}", ".ln-no i{font-size:15px;}", ".ln-amt{font-size:20px;}",
               "return '<li><span class=\"ln-no\"><b>' + esc(e.no) + '</b><i>번</i></span><span class=\"ln-amt\">' + won(e.price) + '</span></li>';"])
           and '.ln-no{color:var(--sub);font-size:16px;font-weight:800;white-space:nowrap;}' not in src
           and "'<span class=\"ln-no\">' + esc(e.no) + '번</span>" not in src
           and "return '· ' + e.no + '번  ' + won(e.price);" in src,
           "")
        ok("라이브 index.html 이 v15 — 셀러 선택기·수수료 계산기 없음(서리놀이터 단일 매장)",
           all(x not in src for x in ['id="pickBtn"', 'fee-card', 'feeList', 'id="dcMeta"', 'id="dcTotal"']), "")

        # ── v14 아이콘 (A안: 에메랄드 + 24K 골드 왕관 영수증) 서빙 확인 ──────────
        icon_files = {"icon-180.png": 180, "icon-192.png": 192, "icon-512.png": 512, "icon-512-maskable.png": 512}
        for f, sz in icon_files.items():
            url = URL + f + "?v=14"
            status, ctype, data = "", "", b""
            try:
                req = urllib.request.Request(url, headers={"Cache-Control": "no-cache", "Pragma": "no-cache"})
                with urllib.request.urlopen(req, timeout=20) as r:
                    status, ctype, data = r.status, r.headers.get("Content-Type", ""), r.read()
            except Exception as e:  # noqa: BLE001
                status, ctype, data = "ERR " + str(e), "", b""
            md5_live = hashlib.md5(data).hexdigest() if data else ""
            md5_loc = hashlib.md5(open(os.path.join(ROOT, f), "rb").read()).hexdigest()
            dims = None
            if len(data) > 24 and data[:8] == b"\x89PNG\r\n\x1a\n":
                import struct
                w, h = struct.unpack(">II", data[16:24])
                dims = "%dx%d" % (w, h)
            ok(f"★ GitHub Pages {f}?v=14 HTTP 200 · image/png · {sz}x{sz} · md5 = 로컬",
               status == 200 and "image/png" in ctype and dims == f"{sz}x{sz}" and md5_live == md5_loc,
               {"status": status, "type": ctype, "dims": dims, "live": md5_live, "local": md5_loc})

        live_manifest = page.evaluate("""async () => {
            const r = await fetch('./manifest.webmanifest?v=14&livecheck=' + Date.now(), {cache: 'no-store'});
            return r.ok ? await r.text() : ('HTTP ' + r.status);
        }""") or ""
        local_manifest = open(os.path.join(ROOT, "manifest.webmanifest"), "rb").read()
        ok("★ GitHub Pages manifest.webmanifest md5 = 로컬 md5 · 아이콘 4곳 모두 ?v=14",
           hashlib.md5(live_manifest.encode("utf-8")).hexdigest() == hashlib.md5(local_manifest).hexdigest()
           and all(('"%s?v=14"' % s) in live_manifest for s in ["./icon-192.png", "./icon-512.png", "./icon-512-maskable.png"]),
           live_manifest[:300])

        icon_ui = page.evaluate("""async () => {
            const links = Array.from(document.querySelectorAll('link[rel="icon"],link[rel="apple-touch-icon"],link[rel="manifest"]'))
              .map(l => (l.getAttribute('rel') || '') + '=' + (l.getAttribute('href') || ''));
            const out = {links, loaded: {}};
            for (const l of document.querySelectorAll('link[rel="icon"],link[rel="apple-touch-icon"]')) {
              const h = l.getAttribute('href');
              out.loaded[h] = await new Promise((res) => { const im = new Image(); im.onload = () => res(im.naturalWidth + 'x' + im.naturalHeight); im.onerror = () => res('ERR'); im.src = h; });
            }
            return out;
        }""")
        ok("★ index.html link 3종 모두 ?v=14 · icon-192.png?v=14 → 192x192 · icon-180.png?v=14 → 180x180 로 실제 로드",
           icon_ui and all('?v=14' in l for l in icon_ui.get("links", []))
           and icon_ui.get("loaded", {}).get("./icon-192.png?v=14") == "192x192"
           and icon_ui.get("loaded", {}).get("./icon-180.png?v=14") == "180x180",
           icon_ui)

        opened = unlock(page)
        ok("비밀번호 1515 로 열린다 (읽기만 — 데이터를 바꾸는 버튼은 누르지 않음)", opened,
           page.text_content("#pinMsg") if not opened else "")
        if opened:
            page.wait_for_timeout(2500)

            # ── 1번 탭 (읽기만) ──────────────────────────────────────────
            page.evaluate("() => window.scrollTo(0, 0)")
            page.wait_for_timeout(250)
            st["tab1"] = page.evaluate(r"""() => {
              const q = (s) => document.querySelector(s);
              const t = (el) => el ? el.textContent.replace(/\s+/g, ' ').trim() : '';
              const w = Array.from(document.querySelectorAll('#regChips .chipw'));
              const rows = Array.from(document.querySelectorAll('#todayList .entry'));
              const prices = Array.from(document.querySelectorAll('#todayList .tc-pr'));
              return {
                chips: w.length,
                chipsWithX: w.filter(x => x.querySelector('.chipx[data-act="reg-x"]')).length,
                regReset: t(q('#btnRegReset')),
                saveTxt: t(q('#btnTodaySave')), resetTxt: t(q('#btnTodayReset')), restoreTxt: t(q('#btnTodayRestore')),
                restoreDis: q('#btnTodayRestore').disabled,
                metaTxt: t(q('#taMeta')),
                hasCloseBar: !!q('#closeBar') || !!q('#closeAltBar'),
                rows: rows.length, count: t(q('#todayCount')), topSum: t(q('#topSum')),
                cellBtns: rows[0] ? rows[0].querySelectorAll('button.tc.cellbtn').length : 0,
                priceClipped: prices.filter(el => el.scrollWidth > el.clientWidth + 1).length,
                hintTxt: t(q('#tblHint')),
                cams: rows.filter(r => r.querySelector('.mini.cam[data-act="cam"]')).length,
                dels: rows.filter(r => r.querySelector('.mini.del[data-act="del"]')).length,
                camSide: rows.length === 0 || rows.every(r => {
                  const c = r.querySelector('.mini.cam'), d = r.querySelector('.mini.del'), m = r.querySelector('.tc-mg');
                  if (!c || !d || !m) return false;
                  const cb = c.getBoundingClientRect(), db = d.getBoundingClientRect(), mb = m.getBoundingClientRect();
                  return cb.right <= db.left + 1 && cb.left >= mb.left - 1 && db.right <= mb.right + 1;
                }),
                camBadges: rows.filter(r => r.querySelector('.mini.cam b')).length,
                mgW: rows[0] && rows[0].querySelector('.tc-mg') ? Math.round(rows[0].querySelector('.tc-mg').getBoundingClientRect().width) : 0,
                rowCamIn: (() => { const i = q('#rowCamIn'); return i ? (i.type + '|' + i.getAttribute('accept') + '|' + i.getAttribute('capture') + '|' + i.hasAttribute('multiple') + '|' + i.hidden) : ''; })(),
                dupReset: document.querySelectorAll('#btnTodayReset').length,
                dupRestore: document.querySelectorAll('#btnTodayRestore').length,
                sw: document.documentElement.scrollWidth, iw: window.innerWidth
              };
            }""")
            t1 = st["tab1"]
            ok("1번 탭 — 단골 칩마다 ✕ · 단골 제목줄 '비우기' · 가로 넘침 0",
               t1["chips"] == 0 or (t1["chipsWithX"] == t1["chips"] and t1["regReset"] == "비우기")
               and t1["sw"] <= t1["iw"] + 1, t1)
            ok("1번 탭 — 💾 저장 · 초기화 · ↩️ 복구 3버튼(중복 0) · v11 minibar 없음 · 안내 줄",
               t1["saveTxt"] == "💾 저장" and t1["resetTxt"] == "초기화" and t1["restoreTxt"] == "↩️ 복구"
               and t1["dupReset"] == 1 and t1["dupRestore"] == 1 and t1["hasCloseBar"] is False
               and ("최근 저장" in t1["metaTxt"] or "아직 저장 전" in t1["metaTxt"]), t1)
            ok("1번 탭 — 오늘 등록 내역 표(칸 수정 버튼 4개 · 6자리 가격 말줄임 0)",
               t1["count"] == f"{t1['rows']}건" and (t1["rows"] == 0 or (t1["cellBtns"] == 4 and t1["priceClipped"] == 0)), t1)
            ok("★ v13 1번 탭 — 줄마다 📷+❌ 나란히(관리 칸 74px · 왼쪽 📷 오른쪽 ❌ · 칸 안) · 사진 배지 없음(새 화면·세션 메모리)",
               (t1["rows"] == 0 or (t1["cams"] == t1["rows"] and t1["dels"] == t1["rows"] and t1["camSide"]
                                    and t1["camBadges"] == 0 and t1["mgW"] >= 72))
               and t1["sw"] <= t1["iw"] + 1, t1)
            ok("v13 1번 탭 — 힌트 줄 '👆 칸을 누르면 수정 · 📷 누르면 그 손님 정산서 사진' · 숨은 #rowCamIn(file image/* capture=environment multiple hidden)",
               t1["hintTxt"] == "👆 칸을 누르면 수정 · 📷 누르면 그 손님 정산서 사진"
               and t1["rowCamIn"] == "file|image/*|environment|true|true", (t1["hintTxt"], t1["rowCamIn"]))
            # v13 이 바뀐 자리(오늘 등록 내역 표)가 보이도록 스크롤해서 저장
            page.evaluate("() => { const h = document.querySelector('#todayList .thead') || document.querySelector('#todayCount'); if (h) h.scrollIntoView({block: 'start'}); }")
            page.wait_for_timeout(350)
            shot1 = os.path.join(PREVIEW, "live_v14_390_tab1.png")
            page.screenshot(path=shot1)
            print("SHOT", shot1)

            # ── 2번 탭 (읽기만 + 사진 영역 접기/펴기 UI만) ─────────────────
            page.click(".tabbar .tb[data-tab='statement']")
            page.wait_for_timeout(800)
            # 오늘 판매가 아직 없으면(자정 직후) 가장 최근 판매 날짜로 화면 날짜만 바꿔 읽는다 — 로컬 UI 상태만 바뀜(쓰기 0)
            if page.evaluate("() => document.querySelectorAll('#stmtList .stmt').length") == 0 and isinstance(entries_dates, list):
                _dates = sorted(set(e["date"] for e in entries_dates if e.get("date")))
                _pick = TODAY if TODAY in _dates else (_dates[-1] if _dates else "")
                if _pick:
                    page.evaluate("""(d) => { const i = document.querySelector('#stmtDate'); i.value = d; i.dispatchEvent(new Event('change', {bubbles: true})); }""", _pick)
                    page.wait_for_timeout(700)
                    st["tab2_date"] = _pick
                    print("NOTE today had no cards — read date switched (UI only):", _pick)
            st["tab2"] = page.evaluate(r"""() => {
              const q = (s) => document.querySelector(s);
              const t = (el) => el ? el.textContent.replace(/\s+/g, ' ').trim() : '';
              const cards = Array.from(document.querySelectorAll('#stmtList .stmt'));
              return {
                acctVal: t(q('#acctVal')), acctSet: q('#acctBar').classList.contains('set'),
                acctText: q('#acctText') ? q('#acctText').value : '',
                total: t(q('#stmtTotal')), final: t(q('#stmtFinal')),
                count: t(q('#stmtCount')), people: t(q('#stmtPeople')),
                cards: cards.length,
                photoBoxes: cards.filter(c => c.querySelector('.photo-box')).length,
                collapsed: cards.filter(c => c.querySelector('.photo-toggle') &&
                  c.querySelector('.photo-toggle').getAttribute('aria-expanded') === 'false' &&
                  c.querySelector('.photo-body').hidden === true).length,
                toggleTxt: cards[0] ? t(cards[0].querySelector('.photo-toggle')) : '',
                copyTxt: cards[0] ? t(cards[0].querySelector('[data-act="copy-stmt"]')) : '',
                shareTxt: cards[0] ? t(cards[0].querySelector('[data-act="share-stmt"]')) : '',
                shareN: cards[0] && cards[0].querySelector('[data-act="share-stmt"] .n') ? true : false,
                hasOldCopy: cards.some(c => /📋 정산서 복사/.test(c.textContent)),
                camOk: cards.every(c => {
                  const i = c.querySelector('.photo-in.cam');
                  return i && i.getAttribute('accept') === 'image/*' && i.getAttribute('capture') === 'environment' && i.hasAttribute('multiple');
                }),
                pickOk: cards.every(c => {
                  const i = c.querySelector('.photo-in.pick');
                  return i && i.getAttribute('accept') === 'image/*' && !i.hasAttribute('capture') && i.hasAttribute('multiple');
                }),
                colBtns: cards.filter(c => c.querySelector('.colbtn')).length,
                colRes: cards.filter(c => c.querySelector('.colres')).length,
                hint: t(q('.sec-h.stmt-h .hint')),
                sw: document.documentElement.scrollWidth, iw: window.innerWidth
              };
            }""")
            t2 = st["tab2"]
            ok("2번 탭 — 사진 영역이 카드마다 있고 기본은 접힘(aria-expanded=false · body hidden) · 넘침 0",
               t2["photoBoxes"] == t2["cards"] and t2["collapsed"] == t2["cards"]
               and t2["sw"] <= t2["iw"] + 1, t2)
            ok("2번 탭 — 카드 하단 📋 복사 | 📤 공유 (사진 없으면 장수 없음) · 옛 '정산서 복사' 없음",
               (t2["cards"] == 0 or (t2["copyTxt"] == "📋 복사" and t2["shareTxt"] == "📤 공유" and t2["shareN"] is False))
               and t2["hasOldCopy"] is False
               and (t2["cards"] == 0 or (t2["camOk"] and t2["pickOk"])), t2)
            ok("2번 탭 — 입금 안내 통합 1칸(문구 들어 있음) · 상품 합계·최종 입금액 표시",
               t2["acctText"].strip() != "" and "원" in t2["total"] and "원" in t2["final"], t2)
            ok("v13 2번 탭 — 사진 없는 화면이라 합치기 버튼·합본 카드 0(사진 2장 이상일 때만) · 안내 '사진 붙여 복사·공유' 그대로",
               t2["colBtns"] == 0 and t2["colRes"] == 0 and t2["hint"] == "사진 붙여 복사·공유", t2)
            # ── v16 390 — 상품 번호 골드 테두리 칩(읽기만) ──────────────────
            lns = ln_styles(page)
            ok("★ v16 라이브 390 — 2번 탭 모든 줄의 상품 번호가 골드 테두리 칩: 배경 rgb(255,246,223) · 2px solid rgb(217,168,78) · 글씨 rgb(58,42,18) · 그림자 none · radius 12px",
               len(lns) >= 1 and all(not x.get("bad") and x["noBg"] == "rgb(255, 246, 223)" and x["noBorderW"] == "2px"
                                      and x["noBorderStyle"] == "solid" and x["noBorderColor"] == "rgb(217, 168, 78)"
                                      and x["noColor"] == "rgb(58, 42, 18)" and x["iColor"] == "rgb(58, 42, 18)"
                                      and x["noShadow"] == "none" and x["noRadius"] == "12px" for x in lns),
               lns[:2])
            ok("★ v16 라이브 390 — 칩 ≥66×44 · 숫자 25px 900 · '번' 18px 900(기울임 없음) · 금액 22px 900 rgb(31,44,37) · 줄 여백 9px 2px · gap 10px",
               all(x["noW"] >= 66 and x["noH"] == 44 and x["noSize"] == 25 and x["noWeight"] == "900"
                   and x["bSize"] == 25 and x["bWeight"] == "900" and x["iSize"] == 18 and x["iStyle"] == "normal"
                   and x["amtSize"] == 22 and x["amtWeight"] == "900" and x["amtColor"] == "rgb(31, 44, 37)"
                   and x["padTop"] == "9px" and x["padBottom"] == "9px" and x["gap"] == "10px" for x in lns),
               lns[:2])
            ok("★ v16 라이브 390 — 마크업 <b>숫자</b><i>번</i> · 칩/금액이 줄·카드 안에 들어감 · 글자 잘림 0 · 가로 넘침 0",
               all(x["b"].isdigit() and x["i"] == "번" and x["no"].endswith("번") and x["amt"].endswith("원")
                   and x["noInLi"] and x["amtInLi"] and x["inCard"] and x["gapPx"] >= 1
                   and x["noClip"] and x["bClip"] and x["iClip"] and x["amtClip"]
                   and x["sw"] <= x["iw"] + 1 for x in lns),
               lns[:3])
            page.evaluate("() => { const el = document.querySelector('#stmtList .stmt .lines'); if (el) el.scrollIntoView({block: 'center'}); }")
            page.wait_for_timeout(350)
            shot16 = os.path.join(PREVIEW, "live_v16_390_tab2_gold.png")
            page.screenshot(path=shot16)
            print("SHOT", shot16)
            st["tab2_ln16"] = lns[:6]
            page.evaluate("() => window.scrollTo(0, 0)")
            page.wait_for_timeout(200)
            shot2c = os.path.join(PREVIEW, "live_v14_390_tab2_collapsed.png")
            page.screenshot(path=shot2c)
            print("SHOT", shot2c)

            # 사진 영역 펴기(이 화면 안에서만) → 버튼 2개 확인 → 다시 접기
            if t2["cards"] > 0:
                st["tab2_open"] = page.evaluate(r"""() => {
                  const t = (el) => el ? el.textContent.replace(/\s+/g, ' ').trim() : '';
                  const c = document.querySelector('#stmtList .stmt');
                  c.querySelector('.photo-toggle').click();
                  return { exp: c.querySelector('.photo-toggle').getAttribute('aria-expanded'),
                           hidden: c.querySelector('.photo-body').hidden,
                           btns: Array.from(c.querySelectorAll('.photo-btns .pbtn')).map(x => t(x)),
                           bodyOpen: !c.querySelector('.photo-body').hidden };
                }""")
                # 클릭 뒤 다시 그려진 DOM 에서 확인
                page.wait_for_timeout(250)
                o2 = page.evaluate(r"""() => {
                  const t = (el) => el ? el.textContent.replace(/\s+/g, ' ').trim() : '';
                  const c = document.querySelector('#stmtList .stmt');
                  return { exp: c.querySelector('.photo-toggle').getAttribute('aria-expanded'),
                           hidden: c.querySelector('.photo-body').hidden,
                           btns: Array.from(c.querySelectorAll('.photo-btns .pbtn')).map(x => t(x)),
                           colbtn: !!c.querySelector('.colbtn'), colres: !!c.querySelector('.colres'),
                           sw: document.documentElement.scrollWidth, iw: window.innerWidth };
                }""")
                ok("사진 영역 누르면 펴짐 — 📸 연속 찍기 · 🖼️ 여러 장 올리기 버튼 보임 · 사진 0장이라 합치기 버튼 없음 · 넘침 0",
                   o2["exp"] == "true" and o2["hidden"] is False
                   and o2["btns"] == ["📸 연속 찍기", "🖼️ 여러 장 올리기"]
                   and o2["colbtn"] is False and o2["colres"] is False
                   and o2["sw"] <= o2["iw"] + 1, o2)
                page.evaluate("() => { const b = document.querySelector('#stmtList .stmt .photo-box'); if (b) b.scrollIntoView({block: 'center'}); }")
                page.wait_for_timeout(350)
                shot2 = os.path.join(PREVIEW, "live_v14_390_tab2.png")
                page.screenshot(path=shot2)
                print("SHOT", shot2)
                page.evaluate("() => document.querySelector('#stmtList .stmt .photo-toggle').click()")
                page.wait_for_timeout(250)
                o3 = page.evaluate("""() => { const c = document.querySelector('#stmtList .stmt');
                  return { exp: c.querySelector('.photo-toggle').getAttribute('aria-expanded'), hidden: c.querySelector('.photo-body').hidden }; }""")
                ok("다시 누르면 접힘 (데이터 변경 없음 · 화면 상태만)",
                   o3["exp"] == "false" and o3["hidden"] is True, o3)
            else:
                shot2 = os.path.join(PREVIEW, "live_v12_390_tab2.png")
                page.screenshot(path=shot2)
                print("SHOT", shot2)

            # v16: 2번 탭 날짜를 읽기용으로 바꿨다면 '오늘' 버튼으로 되돌린다 (화면 상태만 · 저장/쓰기 없음)
            if st.get("tab2_date"):
                page.click("#btnToday")
                page.wait_for_timeout(500)
                ok("2번 탭 날짜를 오늘로 되돌림(화면 상태만 · 읽기 전용) — 3번 탭은 오늘 정산 기준",
                   page.evaluate("() => document.querySelector('#stmtDate').value") == TODAY, "")

            # ── 3번 탭 (읽기만) — 오늘 정산서 손님만 ──────────────────────
            page.click(".tabbar .tb[data-tab='customers']")
            page.wait_for_timeout(900)
            page.evaluate("() => window.scrollTo(0, 0)")
            page.wait_for_timeout(250)
            st["tab3"] = page.evaluate(r"""() => {
              const q = (s) => document.querySelector(s);
              const t = (el) => el ? el.textContent.replace(/\s+/g, ' ').trim() : '';
              const cards = Array.from(document.querySelectorAll('#custList .cust'));
              return {
                cards: cards.length, count: t(q('#custCount')), dbCount: t(q('#dbCount')),
                dateLab: t(q('#custDateLab')),
                names: cards.map(c => t(c.querySelector('.cust-name'))),
                tiks: cards.map(c => { const el = c.querySelector('.stag.tik'); return el ? el.textContent.replace('틱톡', '').trim() : ''; }),
                kaks: cards.map(c => { const el = c.querySelector('.stag.kak'); return el ? el.textContent.replace('카톡', '').trim() : ''; }),
                linked: cards.filter(c => c.getAttribute('data-linked') === '1').length,
                nosFont: cards[0] && cards[0].querySelector('.slim-nos .cn b') ? parseFloat(getComputedStyle(cards[0].querySelector('.slim-nos .cn b')).fontSize) : 0,
                allTxt: t(q('#cjAll')), keepTxt: t(q('#cjSelKeep')), delTxt: t(q('#cjSelDel')),
                arcTxt: t(q('#cjArchive')),
                sw: document.documentElement.scrollWidth, iw: window.innerWidth
              };
            }""")
            t3 = st["tab3"]
            ok("3번 탭 — 정산 날짜 알약 '오늘 정산' · 가로 넘침 0 · 하단 바 4버튼",
               t3["dateLab"] == "오늘 정산" and t3["sw"] <= t3["iw"] + 1
               and t3["keepTxt"] == "💾 선택 보관" and t3["delTxt"] == "🗑️ 선택 삭제"
               and t3["arcTxt"].startswith("📂 보관함"), t3)
            ok("3번 탭 — 카드 수와 'N명' 표시 일치 · 큰 산 상품 글자(≥16px)",
               t3["count"] == f"{t3['cards']}명" and (t3["cards"] == 0 or t3["nosFont"] >= 15.5), t3)
            if isinstance(entries_dates, list):
                today_names = set()
                older_only = set()
                today_names_l = set()
                older_names_l = set()
                for e in entries_dates:
                    keys = []
                    if e["tiktok"].strip():
                        keys.append(e["tiktok"].strip())
                    if e["kakao"].strip():
                        keys.append(e["kakao"].strip())
                    low = [k.lower() for k in keys]
                    if e["date"] == TODAY:
                        today_names.update(keys); today_names_l.update(low)
                    elif e["date"] and e["date"] < TODAY:
                        older_names_l.update(low); older_only.update(keys)
                # 화면 카드의 틱톡·카톡은 오늘 entries 의 이름에 모두 있어야 한다
                bad = []
                for nm, tk, kk in zip(t3["names"], t3["tiks"], t3["kaks"]):
                    vals = [v.strip() for v in (tk, kk) if v and v.strip()]
                    if not vals:
                        continue
                    if not any(v.lower() in today_names_l for v in vals):
                        bad.append({"name": nm, "tiktok": tk, "kakao": kk})
                ok(f"★ 3번 탭 — 표시된 손님은 모두 오늘({TODAY}) entries 에서만 나왔다 (과거 날짜 전용 손님 0명)",
                   not bad, {"bad": bad, "today": sorted(today_names), "older_only": sorted(older_only)})
                st["tab3_rest"] = {"today_names": sorted(today_names), "older_only": sorted(older_only),
                                   "entries_total": len(entries_dates)}
            else:
                print("NOTE entries_dates unavailable", entries_dates)
            shot3 = os.path.join(PREVIEW, "live_v14_390_tab3.png")
            page.screenshot(path=shot3, full_page=True)
            print("SHOT", shot3)

            # ── 4번 탭 📊 매출 (읽기 전용 — 달력 날짜 클릭은 이 화면 안에서만 바뀌는 UI라 데이터 변경 없음) ──
            page.click(".tabbar .tb[data-tab='sales']")
            page.wait_for_timeout(900)
            page.evaluate("() => window.scrollTo(0, 0)")
            page.wait_for_timeout(250)
            st["tab4"] = page.evaluate(r"""() => {
              const q = (s) => document.querySelector(s);
              const t = (el) => el ? el.textContent.replace(/\s+/g, ' ').trim() : '';
              const cT = q('#calGrid .cell.today');
              const cs = getComputedStyle(q('#todayCard'));
              window.scrollTo(0, document.documentElement.scrollHeight);
              const stickTop = Math.round(q('#todayCard').getBoundingClientRect().top);
              window.scrollTo(0, 0);
              return {
                todayDate: t(q('#todayDate')), todayAmt: t(q('#todayAmt')), todaySub: t(q('#todaySub')),
                calTitle: t(q('#calTitle')), wd: Array.from(document.querySelectorAll('.cal-wd span')).map(x => x.textContent.trim()),
                cells: document.querySelectorAll('#calGrid .cell[data-date]').length,
                todayCls: cT ? cT.className : '', todayDa: cT ? t(cT.querySelector('.da')) : '',
                dDate: t(q('#detailCard .d-date')), dAmt: t(q('#detailCard .d-amt')), dSub: t(q('#detailCard .d-sub')),
                eRows: document.querySelectorAll('#detailCard .d-tbl tbody tr').length,
                dcRows: document.querySelectorAll('#dcList .dcrow').length,
                wkTtl: t(q('#wkTtl')), wkTotal: t(q('#wkTotal')),
                wkRows: Array.from(document.querySelectorAll('#wkList .wk-row')).map(x => t(x)),
                wkNow: Array.from(document.querySelectorAll('#wkList .wk-now')).length,
                pos: cs.position, stickTop,
                hasSmooth: !!q('#pickBtn'),
                sw: document.documentElement.scrollWidth, iw: window.innerWidth
              };
            }""")
            t4 = st["tab4"]
            ok("★ 4번 탭 📊 매출(v15) — 오늘 매출 카드 sticky · 날짜 · 금액 · 건수/회수/손님 · 가로 넘침 0",
               t4["pos"] == "sticky" and abs(t4["stickTop"]) <= 1 and t4["todayDate"] != ""
               and t4["todayAmt"].endswith("원") and ("건" in t4["todaySub"] and "회" in t4["todaySub"] and "손님" in t4["todaySub"])
               and t4["sw"] <= t4["iw"] + 1, t4)
            ok("4번 탭 📊 매출(v15) — 큰 달력(월~일 · 오늘 셀) · 선택 날짜 상세 · 주별/월 매출 · 셀러 선택기 없음",
               t4["calTitle"].endswith("월") and t4["wd"] == ["월", "화", "수", "목", "금", "토", "일"]
               and t4["cells"] >= 28 and "today" in t4["todayCls"] and t4["dDate"] != ""
               and t4["dAmt"].endswith("원") and t4["wkTtl"].endswith("월 매출") and t4["wkTotal"].endswith("원")
               and len(t4["wkRows"]) >= 4 and t4["hasSmooth"] is False, t4)
            if isinstance(entries_dates, list):
                # 운영 entries + config/dayclose(recs) 로 오늘 매출을 GET 만으로 계산해 화면과 대조
                try:
                    today_entries = [e for e in entries_dates if e.get("date") == TODAY]
                    today_entries_sum = sum(int(e.get("price") or 0) for e in today_entries)
                    seen_ts = set(e.get("ts", "") for e in today_entries if e.get("ts"))
                    dc_recs = rest_dayclose()
                    recs_today = []
                    if isinstance(dc_recs, list):
                        recs_today = [r for r in dc_recs if r.get("date") == TODAY and not r.get("del")]
                    # 앱과 같은 이중 집계 방지: 입력 내역과 같은 판매(ts)를 담은 마감 회차는 다시 더하지 않는다
                    exp_today = today_entries_sum
                    recs_info = []
                    for r in recs_today:
                        its = r.get("items") or []
                        if its and all(it.get("ts") in seen_ts for it in its):
                            add = 0
                            recs_info.append((r.get("id"), r.get("total"), len(its), "중복 스냅샷 — 안 더함"))
                        elif its and any(it.get("ts") in seen_ts for it in its):
                            add = sum(int(it.get("price") or 0) for it in its if it.get("ts") not in seen_ts)
                            seen_ts.update(it.get("ts") for it in its if it.get("ts") not in seen_ts)
                            recs_info.append((r.get("id"), r.get("total"), len(its), f"겹친 품목 빼고 {add}"))
                        else:
                            add = int(r.get("total") or 0)
                            seen_ts.update(it.get("ts") for it in its if it.get("ts"))
                            recs_info.append((r.get("id"), r.get("total"), len(its), "전부 더함"))
                        exp_today += add
                    ok("★ 4번 탭 오늘 매출 = 운영 entries(오늘) + config/dayclose(오늘 · del 아님) 합계 (중복 스냅샷은 한 번만 · GET 대조)",
                       t4["todayAmt"] == f"{exp_today:,}원",
                       {"screen": t4["todayAmt"], "entries_today": today_entries_sum,
                        "recs_today": recs_info, "expected": exp_today})
                    st["tab4_rest"] = {"entries_today_sum": today_entries_sum,
                                       "recs_today": recs_info, "exp_today": exp_today}
                except Exception as e:  # noqa: BLE001
                    print("NOTE today rest compare skipped", e)
            page.screenshot(path=os.path.join(PREVIEW, "live_v15_390_tab4_sales_today.png"), full_page=True)
            print("SHOT", os.path.join(PREVIEW, "live_v15_390_tab4_sales_today.png"))

            # 어제 칸을 눌러(화면 안 선택만) 그 날 상세를 읽는다 — 저장 회차가 있으면 목록·삭제 버튼(안 누름)도 보인다
            y_tmp = (datetime.datetime.now(KST).date() - datetime.timedelta(days=1)).strftime("%Y-%m-%d")
            y_cell = page.query_selector(f'#calGrid .cell[data-date="{y_tmp}"]')
            if y_cell:
                y_cell.click()
                page.wait_for_timeout(400)
                st["tab4_y"] = page.evaluate(r"""() => {
                  const q = (s) => document.querySelector(s);
                  const t = (el) => el ? el.textContent.replace(/\s+/g, ' ').trim() : '';
                  return {
                    dDate: t(q('#detailCard .d-date')), dTag: t(q('#detailCard .d-tag')),
                    dAmt: t(q('#detailCard .d-amt')), dSub: t(q('#detailCard .d-sub')),
                    eRows: document.querySelectorAll('#detailCard .d-tbl tbody tr').length,
                    dcRows: document.querySelectorAll('#dcList .dcrow').length,
                    dcDel: document.querySelectorAll('#dcList .dcdel').length,
                    dcChk: document.querySelectorAll('#dcList .dcchk').length,
                    rb: !!q('#restoreBox'),
                    selCells: document.querySelectorAll('#calGrid .cell.sel').length,
                    sw: document.documentElement.scrollWidth, iw: window.innerWidth
                  };
                }""")
                ty = st["tab4_y"]
                ok("4번 탭 어제 칸 클릭(읽기만) — 어제 하루 상세 표시 · 입력/저장 내역 · 셀 1개 선택 · 넘침 0 (삭제·복구 버튼은 누르지 않음 · 복구 상자 없음)",
                   ty["dDate"] != "" and ty["dAmt"].endswith("원") and ty["dTag"] == ""
                   and ty["rb"] is False
                   and ty["selCells"] == 1 and ty["sw"] <= ty["iw"] + 1, ty)
                page.evaluate("() => window.scrollTo(0, 0)")
                page.wait_for_timeout(150)
                page.screenshot(path=os.path.join(PREVIEW, "live_v15_390_tab4_sales_yesterday.png"))
                print("SHOT", os.path.join(PREVIEW, "live_v15_390_tab4_sales_yesterday.png"))
                # 다른 날을 한 번 더 눌러 기간(음영) → ✕ 기간 해제 (둘 다 화면 상태만)
                d2 = None
                for c in page.query_selector_all('#calGrid .cell[data-date]'):
                    ds = c.get_attribute('data-date')
                    if ds and ds < y_tmp and c.query_selector('.da') and c.query_selector('.da').text_content().strip():
                        d2 = ds
                        break
                if d2:
                    page.click(f'#calGrid .cell[data-date="{d2}"]')
                    page.wait_for_timeout(350)
                    st["tab4_range"] = page.evaluate(r"""() => {
                      const q = (s) => document.querySelector(s);
                      const t = (el) => el ? el.textContent.replace(/\s+/g, ' ').trim() : '';
                      return { dDate: t(q('#detailCard .d-date')), dTag: t(q('#detailCard .d-tag')),
                               dAmt: t(q('#detailCard .d-amt')), clear: !!q('#clearRange'),
                               inCells: document.querySelectorAll('#calGrid .cell.inrange').length,
                               rows: document.querySelectorAll('#detailCard .rng-row').length,
                               sw: document.documentElement.scrollWidth, iw: window.innerWidth };
                    }""")
                    tr = st["tab4_range"]
                    ok("4번 탭 기간 선택(읽기만) — 기간 태그 · ✕ 기간 해제 · 기간 음영 · 일자별 내역 · 넘침 0",
                       tr["dTag"] == "기간" and tr["clear"] is True and tr["inCells"] >= 2
                       and tr["rows"] >= 2 and tr["sw"] <= tr["iw"] + 1, tr)
                    page.evaluate("() => window.scrollTo(0, 0)")
                    page.wait_for_timeout(150)
                    page.screenshot(path=os.path.join(PREVIEW, "live_v15_390_tab4_sales_range.png"))
                    print("SHOT", os.path.join(PREVIEW, "live_v15_390_tab4_sales_range.png"))
                    page.click("#clearRange")
                    page.wait_for_timeout(300)
                    ok("4번 탭 ✕ 기간 해제(읽기만) → 시작일 하루로 · 기간 해제 버튼 사라짐",
                       page.evaluate("() => !document.querySelector('#clearRange') && document.querySelector('#detailCard .d-tag').textContent.trim() === ''"), "")

            # ── v17: 📊 매출 탭 ↩️ 복구 상자 (읽기 전용 — 이 브라우저 localStorage 에만 스냅샷·백업을 넣어 UI 확인) ──
            latest = None
            if isinstance(entries_dates, list):
                _ds = sorted(set(e["date"] for e in entries_dates if e.get("date")))
                latest = _ds[-1] if _ds else None
            latest_cell = page.query_selector(f'#calGrid .cell[data-date="{latest}"]') if latest else None
            if latest and latest_cell:
                latest_items = [e for e in entries_dates if e["date"] == latest]
                l_total = sum(int(e.get("price") or 0) for e in latest_items)
                l_n = len(latest_items)
                # 이 기기(localStorage)에만 넣는 값 — Firestore 로 올라가지 않는다 (seori.dayclose.v1.last · seori.entry.bak.v1.last)
                page.evaluate(r"""([ds, items, total]) => {
                  const clean = items.map(e => ({ no: Number(e.no) || 0, date: ds, tiktok: e.tiktok || '',
                    kakao: e.kakao || '', price: Number(e.price) || 0, ts: e.ts || (ds + 'T00:00:00') }))
                    .sort((a, b) => a.no - b.no);
                  localStorage.setItem('seori.dayclose.v1.last', JSON.stringify({
                    date: ds, at: ds + 'T20:00:00', total: total, count: clean.length, saved: true, v12: true, items: clean }));
                  localStorage.setItem('seori.entry.bak.v1.last', JSON.stringify({
                    date: ds, at: ds + 'T20:10:00', total: total, count: clean.length,
                    items: clean.map((x, i) => ({ id: 'lbak' + i, no: x.no, date: x.date, tiktok: x.tiktok, kakao: x.kakao, price: x.price, ts: x.ts })) }));
                }""", [latest, latest_items, l_total])
                # 달력에서 그 날을 고른다 (화면 안 선택만)
                page.click(f'#calGrid .cell[data-date="{latest}"]')
                page.wait_for_timeout(260)
                _tag = page.evaluate("() => { const e = document.querySelector('#detailCard .d-tag'); return e ? e.textContent.trim() : ''; }")
                if _tag == "기간":
                    page.click(f'#calGrid .cell[data-date="{latest}"]')
                    page.wait_for_timeout(260)
                page.wait_for_timeout(260)
                st["tab4_restore"] = page.evaluate(r"""() => {
                  const q = (s) => document.querySelector(s);
                  const t = (el) => el ? el.textContent.replace(/\s+/g, ' ').trim() : '';
                  const box = q('#restoreBox');
                  const rows = {};
                  if (box) box.querySelectorAll('.drrow').forEach(r => {
                    rows[r.getAttribute('data-dr')] = { t: t(r.querySelector('.dr-t')), i: t(r.querySelector('.dr-i')),
                      btn: t(r.querySelector('.dr-b')), date: r.querySelector('.dr-b').getAttribute('data-dr-date') };
                  });
                  return { hasBox: !!box, rows, boxOver: box ? box.scrollWidth - box.clientWidth : 0,
                           title: box ? t(box.querySelector('.drbox-h')) : '',
                           dDate: t(q('#detailCard .d-date')), dAmt: t(q('#detailCard .d-amt')),
                           sw: document.documentElement.scrollWidth, iw: window.innerWidth };
                }""")
                rbox = st["tab4_restore"]
                ok("★ v17 라이브 390 — 📊 매출 상세 ↩️ 복구 상자: '초기화 직전' · '저장 시점' 줄 (이 브라우저에만 넣은 스냅샷·백업 기준) · '확인 창을 거쳐 되살려요' · 넘침 0",
                   rbox["hasBox"] and set(rbox["rows"].keys()) == {"bak", "snap"}
                   and rbox["rows"]["bak"]["t"] == "초기화 직전" and rbox["rows"]["bak"]["i"] == f"{l_n}건 · {l_total:,}원"
                   and rbox["rows"]["snap"]["t"] == "저장 시점" and rbox["rows"]["snap"]["i"] == f"{l_n}건 · {l_total:,}원"
                   and rbox["rows"]["snap"]["btn"] == "↩️ 복구" and rbox["rows"]["snap"]["date"] == latest
                   and "확인 창을 거쳐 되살려요" in rbox["title"]
                   and rbox["boxOver"] <= 1 and rbox["sw"] <= rbox["iw"] + 1, rbox)
                page.evaluate("() => { const el = document.querySelector('#restoreBox'); if (el) el.scrollIntoView({block: 'center'}); }")
                page.wait_for_timeout(300)
                shot17 = os.path.join(PREVIEW, "live_v17_390_sales_restore_box.png")
                page.screenshot(path=shot17)
                print("SHOT", shot17)
                page.evaluate("() => window.scrollTo(0, 0)")
                page.wait_for_timeout(150)
                page.screenshot(path=os.path.join(PREVIEW, "live_v17_390_sales_restore_page.png"), full_page=True)
                print("SHOT", os.path.join(PREVIEW, "live_v17_390_sales_restore_page.png"))
                # 복구 확인 창 — 열기만 하고 **확인은 누르지 않는다** → Escape 로 닫기
                page.click('#restoreBox [data-dr-act="snap"]')
                page.wait_for_timeout(200)
                rc = page.evaluate(r"""() => {
                  const q = (s) => document.querySelector(s);
                  const t = (el) => el ? el.textContent.replace(/\s+/g, ' ').trim() : '';
                  return { hidden: q('#confirmSheet').hidden, title: t(q('#cfTitle')), body: t(q('#cfBody')),
                           okTxt: t(q('#cfOk')), okCls: q('#cfOk').className, okDis: q('#cfOk').disabled,
                           sw: document.documentElement.scrollWidth, iw: window.innerWidth };
                }""")
                ok("★ v17 라이브 390 — ↩️ 복구 확인 창: '저장 시점으로 되돌릴까요?' · '확인 — 되살리기' 초록 버튼 · 0.45초 잠김 · '확인'은 누르지 않음",
                   rc["hidden"] is False and rc["title"] == "저장 시점으로 되돌릴까요?"
                   and f"저장 시점 스냅샷 {l_n}건({l_total:,}원)" in rc["body"]
                   and "번호는 겹치지 않게 정리돼요" in rc["body"]
                   and rc["okTxt"] == "확인 — 되살리기" and rc["okCls"] == "btn primary" and rc["okDis"] is True
                   and rc["sw"] <= rc["iw"] + 1, rc)
                page.screenshot(path=os.path.join(PREVIEW, "live_v17_390_sales_restore_confirm.png"))
                print("SHOT", os.path.join(PREVIEW, "live_v17_390_sales_restore_confirm.png"))
                page.keyboard.press("Escape")
                page.wait_for_timeout(250)
                ok("v17 — 복구 확인 창 Escape 로 닫힘 · '확인'을 누르지 않아 운영 데이터 변경 0",
                   page.evaluate("() => document.querySelector('#confirmSheet').hidden") is True, "")
                # 이 브라우저에만 넣었던 값 정리 (기기 localStorage 만 — 서버 아님)
                page.evaluate("() => { localStorage.removeItem('seori.dayclose.v1.last'); localStorage.removeItem('seori.entry.bak.v1.last'); }")
            else:
                print("NOTE v17 restore box live check skipped — latest date cell not in this month view:", latest)
        try:
            from PIL import Image as _Image
            import numpy as _np
            ma = _np.array(_Image.open(os.path.join(ROOT, "icon-512-maskable.png")).convert("RGB")).astype(int)
            lum = ma[:, :, 0] * 0.3 + ma[:, :, 1] * 0.4 + ma[:, :, 2] * 0.3
            ys, xs = _np.where(lum > 90)
            rmax = float(_np.sqrt((xs - 255.5) ** 2 + (ys - 255.5) ** 2).max())
            ok("v14 icon-512-maskable — 풀블리드 배경 · 왕관·영수증이 안전원(반지름 204.8px) 안에 들어옴",
               rmax <= 204.8 and ma[0, 0].sum() > 0 and ma[-1, -1].sum() > 0,
               {"max_radius_px": round(rmax, 1), "safe_radius_px": 204.8})
            anya = _np.array(_Image.open(os.path.join(ROOT, "icon-512.png")).convert("RGB")).astype(int)
            ok("v14 icon-512 — 풀블리드 정사각형(모서리 투명 0 · 모서리에도 초록 배경)",
               anya[0, 0].sum() > 0 and anya[-1, -1].sum() > 0 and anya[0, -1].sum() > 0 and anya[-1, 0].sum() > 0,
               [any([[int(v) for v in anya[y, x]] for x, y in [(0, 0), (511, 0), (0, 511), (511, 511)]])])
        except Exception as e:  # noqa: BLE001
            print("NOTE maskable pixel check skipped", e)
        ok("콘솔 오류 0", not [e for e in errs if "favicon" not in e],
           [e for e in errs if "favicon" not in e][:5])
        b.close()

    after_rest = rest_counts()
    fp_after = rest_fingerprint()
    ok("★ 운영 shops/seori 앞뒤 지문(md5 · 문서 6컬렉션+config 5) 동일 — 검사는 GET 읽기만 했다",
       bool(fp_before) and bool(fp_after) and "error" not in fp_before and "error" not in fp_after
       and fp_before.get("md5") == fp_after.get("md5"), {"before": fp_before, "after": fp_after})
    if before_rest and after_rest and "error" not in before_rest and "error" not in after_rest:
        missing = {}
        for col in COLS:
            miss = sorted(set(before_rest.get(col + "_ids", [])) - set(after_rest.get(col + "_ids", [])))
            if miss:
                missing[col] = miss
        ok("★ 운영 shops/seori 는 읽기만 — 검사 전에 있던 문서가 하나도 사라지지 않았다",
           not missing,
           {"missing": missing,
            "before": {c: before_rest.get(c) for c in COLS},
            "after": {c: after_rest.get(c) for c in COLS}})
        if any(before_rest.get(c) != after_rest.get(c) for c in COLS):
            print("NOTE 운영 데이터 개수가 바뀜 (사용자 입력 등 — 삭제는 없음):",
                  {c: (before_rest.get(c), after_rest.get(c)) for c in COLS})
    else:
        print("NOTE rest counts unavailable", before_rest, after_rest)

    json.dump({"results": results, "state": st, "md5": {"index": md5_live_index, "sw": md5_live_sw},
               "rest_before": before_rest, "rest_after": after_rest,
               "fp_before": fp_before, "fp_after": fp_after},
              open(os.path.join(LOGS, "test_v17_live_result.json"), "w"), ensure_ascii=False, indent=1)
    bad = [r for r in results if not r[1]]
    print(f"\n=== {len(results) - len(bad)}/{len(results)} 통과 ===")
    if bad:
        print("실패:", [b[0] for b in bad])
        raise SystemExit(1)


if __name__ == "__main__":
    main()
