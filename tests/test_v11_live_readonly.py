#!/usr/bin/env python3
"""서리놀이터 v11 — 배포 주소 읽기 전용 검사 (실제 shops/seori 는 절대 건드리지 않는다)

하는 일
  · 라이브 index.html · sw.js 가 v11 인지 (캐시 seori-sales-v11) + 로컬 파일과 md5 일치 확인
  · 비밀번호 1515 로 열어 1·2·3번 탭 화면을 읽기만 한다 (초기화·삭제·저장·보관 등 아무 버튼도 누르지 않는다)
  · 390px 스크린샷 3장(1·2·3번 탭) 저장
  · 가로 넘침 0 · 콘솔 오류 0 · 운영 데이터(Firestore shops/seori) 개수가 검사 전후 그대로인지 GET 으로만 확인

실행:
  LD_LIBRARY_PATH=/workspace/.pwlibs/root/usr/lib/x86_64-linux-gnu:/workspace/.pwlibs/root/usr/lib \\
    python3 tests/test_v11_live_readonly.py
"""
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
PREVIEW = os.path.join(ROOT, "_test", "v11_live")
LOGS = os.path.join(ROOT, "tests", "logs")
results = []
COLS = ["entries", "regulars", "addrs", "addrdb", "hiddenCards", "archives"]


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


def rest_counts():
    """운영 shops/seori 는 읽기(GET)만 한다 — 개수 확인용."""
    key = alternate_key(ROOT)
    if not key:
        return None
    try:
        req = urllib.request.Request(
            "https://identitytoolkit.googleapis.com/v1/accounts:signUp?key=" + key,
            data=json.dumps({"returnSecureToken": True}).encode(),
            headers={"Content-Type": "application/json"})
        tok = json.loads(urllib.request.urlopen(req, timeout=15).read())["idToken"]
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


def main():
    os.makedirs(PREVIEW, exist_ok=True)
    os.makedirs(LOGS, exist_ok=True)
    errs = []
    before_rest = rest_counts()
    local_index = open(os.path.join(ROOT, "index.html"), "rb").read()
    local_sw = open(os.path.join(ROOT, "sw.js"), "rb").read()
    md5_local_index = hashlib.md5(local_index).hexdigest()
    md5_local_sw = hashlib.md5(local_sw).hexdigest()

    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                            locale="ko-KR", timezone_id="Asia/Seoul", service_workers="block")
        page = ctx.new_page()
        page.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
        page.goto(URL + "?livecheck=" + str(int(time.time())), wait_until="load", timeout=60000)
        page.wait_for_timeout(1500)

        src = page.evaluate("""async () => {
            const r = await fetch('./index.html?livecheck=' + Date.now(), {cache: 'no-store'});
            return r.ok ? await r.text() : ('HTTP ' + r.status);
        }""")
        sw_txt = page.evaluate("""async () => {
            const r = await fetch('./sw.js?livecheck=' + Date.now(), {cache: 'no-store'});
            return r.ok ? await r.text() : ('HTTP ' + r.status);
        }""")
        src = src or ""
        sw_txt = sw_txt or ""

        md5_live_index = hashlib.md5(src.encode("utf-8")).hexdigest()
        md5_live_sw = hashlib.md5(sw_txt.encode("utf-8")).hexdigest()
        ok("★ GitHub Pages index.html md5 = 로컬 index.html md5 (v11 그대로 서빙)",
           md5_live_index == md5_local_index, {"live": md5_live_index, "local": md5_local_index})
        ok("★ GitHub Pages sw.js md5 = 로컬 sw.js md5",
           md5_live_sw == md5_local_sw, {"live": md5_live_sw, "local": md5_local_sw})
        ok("라이브 sw.js 캐시 이름이 seori-sales-v11", "const CACHE = 'seori-sales-v11';" in sw_txt, sw_txt[:120])
        ok("라이브 index.html 이 v11 — 1번 탭 인라인 수정 · 2번 탭 통합 1칸 · 3번 탭 슬림·주소록·보관함 · 안전 확인 창",
           'class="cell-in' in src and 'id="acctText"' in src and 'id="abText"' in src
           and 'class="card cust slim"' in src and 'id="cjSelKeep"' in src and 'id="cjArchive"' in src
           and 'id="confirmSheet"' in src and "archives: 'seori.archives.v1.'" in src
           and "function removeLocal(kind, id, allowEntryDel){" in src, src[:160])

        opened = unlock(page)
        ok("비밀번호 1515 로 열린다 (읽기만 — 아무 버튼도 누르지 않음)", opened,
           page.text_content("#pinMsg") if not opened else "")
        st = {}
        if opened:
            page.wait_for_timeout(2500)

            # ── 1번 탭 (읽기만) ──────────────────────────────────────────
            page.evaluate("() => window.scrollTo(0, 0)")
            page.wait_for_timeout(250)
            st["tab1"] = page.evaluate(r"""() => {
              const q = (s) => document.querySelector(s);
              const txt = (el) => el ? el.textContent.replace(/\s+/g, ' ').trim() : '';
              const rows = Array.from(document.querySelectorAll('#todayList .entry'));
              const first = rows[0] || null;
              const prices = Array.from(document.querySelectorAll('#todayList .tc-pr'));
              return {
                rows: rows.length,
                count: txt(q('#todayCount')),
                topSum: txt(q('#topSum')),
                hint: txt(q('#tblHint')),
                cellBtns: first ? first.querySelectorAll('button.tc.cellbtn').length : 0,
                editIcons: document.querySelectorAll('#todayList .mini.ed').length,
                firstPrice: prices[0] ? txt(prices[0]) : '',
                priceClipped: prices.filter(el => el.scrollWidth > el.clientWidth + 1).length,
                sw: document.documentElement.scrollWidth, iw: window.innerWidth
              };
            }""")
            t1 = st["tab1"]
            ok("1번 탭 — 오늘 등록 내역 표 · 안내 한 줄 · 가로 넘침 0",
               "칸을 누르면" in t1["hint"] and t1["sw"] <= t1["iw"] + 1
               and t1["count"] == f"{t1['rows']}건" and t1["editIcons"] == 0,
               t1)
            ok("1번 탭 — 행마다 칸 수정 버튼 4개 · 6자리 가격 말줄임 0 (운영 데이터 그대로)",
               t1["rows"] == 0 or (t1["cellBtns"] == 4 and t1["priceClipped"] == 0), t1)
            shot1 = os.path.join(PREVIEW, "live_v11_390_tab1.png")
            page.screenshot(path=shot1)
            print("SHOT", shot1)

            # ── 2번 탭 (읽기만) ──────────────────────────────────────────
            page.click(".tabbar .tb[data-tab='statement']")
            page.wait_for_timeout(700)
            st["tab2"] = page.evaluate(r"""() => {
              const q = (s) => document.querySelector(s);
              const txt = (el) => el ? el.textContent.replace(/\s+/g, ' ').trim() : '';
              const cards = Array.from(document.querySelectorAll('#stmtList .stmt'));
              const first = cards[0] || null;
              return {
                acctVal: txt(q('#acctVal')), acctSet: q('#acctBar').classList.contains('set'),
                acctText: q('#acctText') ? q('#acctText').value : '',
                total: txt(q('#stmtTotal')), final: txt(q('#stmtFinal')),
                count: txt(q('#stmtCount')), people: txt(q('#stmtPeople')),
                cards: cards.length,
                shipRows: document.querySelectorAll('#stmtList .stmt-ship').length,
                firstShip: first && first.querySelector('.stmt-ship') ? txt(first.querySelector('.stmt-ship')) : '',
                firstFinal: first && first.querySelector('.stmt-total.final') ? txt(first.querySelector('.stmt-total.final')) : '',
                sw: document.documentElement.scrollWidth, iw: window.innerWidth
              };
            }""")
            t2 = st["tab2"]
            ok("2번 탭 — 입금 안내 통합 1칸(저장된 문구가 칸에 들어 있음) · 상품 합계·최종 입금액 표시 · 넘침 0",
               t2["acctText"].strip() != "" and t2["sw"] <= t2["iw"] + 1
               and (t2["cards"] == 0 or (t2["shipRows"] == t2["cards"] and "택배비" in t2["firstShip"])),
               t2)
            shot2 = os.path.join(PREVIEW, "live_v11_390_tab2.png")
            page.screenshot(path=shot2, full_page=True)
            print("SHOT", shot2)

            # ── 3번 탭 (읽기만) ──────────────────────────────────────────
            page.click(".tabbar .tb[data-tab='customers']")
            page.wait_for_timeout(900)
            page.evaluate("() => window.scrollTo(0, 0)")
            page.wait_for_timeout(250)
            st["tab3"] = page.evaluate(r"""() => {
              const q = (s) => document.querySelector(s);
              const txt = (el) => el ? el.textContent.replace(/\s+/g, ' ').trim() : '';
              const cards = Array.from(document.querySelectorAll('#custList .cust'));
              const linked = cards.filter(c => c.getAttribute('data-linked') === '1');
              const unlinked = cards.filter(c => c.getAttribute('data-linked') !== '1');
              const first = cards[0] || null;
              return {
                cards: cards.length, count: txt(q('#custCount')), dbCount: txt(q('#dbCount')),
                linked: linked.length, unlinked: unlinked.length,
                okBadges: cards.filter(c => txt(c.querySelector('.linkbadge')) === '✓ 주소 연결됨').length,
                noBadges: cards.filter(c => txt(c.querySelector('.linkbadge')) === '주소록 미등록').length,
                addrSummaries: cards.filter(c => c.querySelector('.slim-addr')).length,
                cardInputs: cards.reduce((n, c) => n + c.querySelectorAll('input:not(.ckin), textarea').length, 0),
                nosFont: first && first.querySelector('.slim-nos .cn b') ? parseFloat(getComputedStyle(first.querySelector('.slim-nos .cn b')).fontSize) : 0,
                linkBadgeW: linked[0] && linked[0].querySelector('.linkbadge') ? getComputedStyle(linked[0].querySelector('.linkbadge')).fontSize : '',
                keepTxt: first ? txt(first.querySelector('[data-act="keep-card"]')) : '',
                delTxt: first ? txt(first.querySelector('[data-act="del-card"]')) : '',
                allTxt: txt(q('#cjAll')), goTxt: txt(q('#cjGo')),
                keepTxt2: txt(q('#cjSelKeep')), delTxt2: txt(q('#cjSelDel')),
                undoTxt: txt(q('#cjCardUndo')), arcTxt: txt(q('#cjArchive')),
                sw: document.documentElement.scrollWidth, iw: window.innerWidth,
                title: document.title
              };
            }""")
            t3 = st["tab3"]
            ok("3번 탭 — 카드마다 주소 입력칸 0개 · 슬림 카드(💾 보관 · 🗑️ 삭제) · 넘침 0",
               t3["cardInputs"] == 0 and t3["sw"] <= t3["iw"] + 1
               and (t3["cards"] == 0 or (t3["keepTxt"] == "💾 보관" and t3["delTxt"] == "🗑️ 삭제")),
               t3)
            ok("3번 탭 — 주소 연결 배지·요약(연결됨 N/미등록 N) · 큰 산 상품 글자(≥16px) · 하단 바 4버튼",
               t3["cards"] == 0 or (t3["okBadges"] == t3["linked"] and t3["noBadges"] == t3["unlinked"]
                                    and t3["addrSummaries"] == t3["linked"] and t3["nosFont"] >= 15.5
                                    and t3["keepTxt2"] == "💾 선택 보관" and t3["delTxt2"] == "🗑️ 선택 삭제"
                                    and t3["undoTxt"] == "↩️ 복구" and t3["arcTxt"].startswith("📂 보관함")),
               t3)
            shot3 = os.path.join(PREVIEW, "live_v11_390_tab3.png")
            page.screenshot(path=shot3, full_page=True)
            print("SHOT", shot3)
            page.evaluate("() => window.scrollTo(0, 0)")
            page.wait_for_timeout(200)
            page.screenshot(path=os.path.join(PREVIEW, "live_v11_390_tab3_top.png"))

        ok("콘솔 오류 0", not [e for e in errs if "favicon" not in e],
           [e for e in errs if "favicon" not in e][:5])
        b.close()

    after_rest = rest_counts()
    if before_rest and after_rest and "error" not in before_rest and "error" not in after_rest:
        missing = {}
        for col in COLS:
            miss = sorted(set(before_rest.get(col + "_ids", [])) - set(after_rest.get(col + "_ids", [])))
            if miss:
                missing[col] = miss
        ok("★ 운영 shops/seori 는 읽기만 — 검사 전에 있던 문서가 하나도 사라지지 않았다 (사용자 입력으로 새로 생기는 것은 허용)",
           not missing,
           {"missing": missing,
            "before": {c: before_rest.get(c) for c in COLS}, "after": {c: after_rest.get(c) for c in COLS}})
        if any(before_rest.get(c) != after_rest.get(c) for c in COLS):
            print("NOTE 운영 데이터 개수가 바뀜 (사용자 입력 등 — 삭제는 없음):",
                  {c: (before_rest.get(c), after_rest.get(c)) for c in COLS})
    else:
        print("NOTE rest counts unavailable", before_rest, after_rest)

    json.dump({"results": results, "state": st, "md5": {"index": md5_live_index, "sw": md5_live_sw},
               "rest_before": before_rest, "rest_after": after_rest},
              open(os.path.join(LOGS, "test_v11_live_result.json"), "w"), ensure_ascii=False, indent=1)
    bad = [r for r in results if not r[1]]
    print(f"\n=== {len(results) - len(bad)}/{len(results)} 통과 ===")
    if bad:
        print("실패:", [b[0] for b in bad])
        raise SystemExit(1)


if __name__ == "__main__":
    main()
