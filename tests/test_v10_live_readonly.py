#!/usr/bin/env python3
"""서리놀이터 v10 — 배포 주소 읽기 전용 검사 (실제 shops/seori 는 건드리지 않는다)

하는 일
  · 라이브 index.html / sw.js 가 v10 인지 (캐시 seori-sales-v10 · 카드 삭제·복구 · 선택 카드 삭제 · 주소만 비우기)
  · 비밀번호 1515 로 열어 고객분류표 화면을 읽기만 한다 (아무것도 누르지 않는다)
  · 카드가 0명(운영 데이터 무변경)인지 · 하단 바 버튼 4개(선택 카드 삭제 · 카드 복구 · 주소만 비우기 · 주소 복구)가
    모두 잠겨 있는지 · 복구 배너가 숨겨져 있는지 확인
  · 가로 넘침 0 · 콘솔 오류 0 · 390 스크린샷 저장

실행:
  LD_LIBRARY_PATH=/workspace/.pwlibs/root/usr/lib/x86_64-linux-gnu:/workspace/.pwlibs/root/usr/lib \\
    python3 tests/test_v10_live_readonly.py
"""
import json
import os
import time

from playwright.sync_api import sync_playwright

URL = "https://jiwoncap1516-creator.github.io/seori-sales/"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PREVIEW = os.path.join(ROOT, "_test", "v10_live")
LOGS = os.path.join(ROOT, "tests", "logs")
results = []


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


def main():
    os.makedirs(PREVIEW, exist_ok=True)
    os.makedirs(LOGS, exist_ok=True)
    errs = []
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
        ok("라이브 index.html 이 v10 — 카드 삭제·복구 배너 · 선택 카드 삭제 · 주소만 비우기 · hiddenCards",
           'data-act="del-card"' in (src or "") and 'id="custDelUndo"' in (src or "")
           and 'id="cjSelDel"' in (src or "") and 'id="cjCardUndo"' in (src or "")
           and 'id="cjAddrDel"' in (src or "") and 'id="cjBatchUndo"' in (src or "")
           and "seori.hiddenCards.v1." in (src or ""), (src or "")[:120])
        ok("라이브 index.html 에 v10 동기화 수정 포함 (pending 만 push)",
           "if (!CL.pending[kind][id]) return;" in (src or ""), "")
        sw_txt = page.evaluate("""async () => {
            const r = await fetch('./sw.js?livecheck=' + Date.now(), {cache: 'no-store'});
            return r.ok ? await r.text() : ('HTTP ' + r.status);
        }""")
        ok("라이브 sw.js 캐시 이름이 seori-sales-v10",
           "const CACHE = 'seori-sales-v10';" in (sw_txt or ""), (sw_txt or "")[:120])

        opened = unlock(page)
        ok("비밀번호 1515 로 열린다 (읽기만)", opened,
           page.text_content("#pinMsg") if not opened else "")
        st = {}
        if opened:
            page.wait_for_timeout(2200)
            page.click(".tabbar .tb[data-tab='customers']")
            page.wait_for_timeout(1000)
            page.evaluate("() => window.scrollTo(0, 0)")
            page.wait_for_timeout(250)
            st = page.evaluate("""() => {
              const q = (s) => document.querySelector(s);
              const txt = (el) => el ? el.textContent.replace(/\\s+/g, ' ').trim() : '';
              const cards = Array.from(document.querySelectorAll('#custList .cust'));
              const first = cards[0] || null;
              const cardDel = first ? first.querySelector('[data-act="del-card"]') : null;
              const addrDel = first ? first.querySelector('[data-act="del-addr"]') : null;
              const addrUndo = first ? first.querySelector('[data-act="undo-addr"]') : null;
              const full = document.documentElement.scrollWidth, iw = window.innerWidth;
              return {
                cards: cards.length,
                first: first ? first.querySelector('.cust-name').textContent.trim() : '',
                cardDel: cardDel ? txt(cardDel) : '',
                addrDelTxt: addrDel ? txt(addrDel) : '',
                addrUndoTxt: addrUndo ? txt(addrUndo) : '',
                count: txt(q('#custCount')),
                dbCount: txt(q('#dbCount')),
                topSum: txt(q('#topSum')),
                duHidden: q('#custDelUndo') ? q('#custDelUndo').hidden : null,
                duTxt: txt(q('#custDelTxt')),
                allTxt: txt(q('#cjAll')),
                selDis: q('#cjSelDel').disabled, selTxt: txt(q('#cjSelDel')),
                cardUndoDis: q('#cjCardUndo').disabled, cardUndoTxt: txt(q('#cjCardUndo')),
                addrDelDis: q('#cjAddrDel').disabled, addrDelTxt: txt(q('#cjAddrDel')),
                batchUndoDis: q('#cjBatchUndo').disabled, batchUndoTxt: txt(q('#cjBatchUndo')),
                goDis: q('#cjGo').disabled, goTxt: txt(q('#cjGo')),
                sw: full, iw: iw
              };
            }""")
            ok("고객분류표 0명 유지 (운영 데이터 무변경 · 아무것도 누르지 않음)",
               st["cards"] == 0 and st["count"] == "0명", st)
            ok("복구 배너 숨김 · 하단 버튼 4개 모두 잠김 (선택 카드 삭제 · 카드 복구 · 주소만 비우기 · 주소 복구)",
               st["duHidden"] is True and st["selDis"] is True and st["cardUndoDis"] is True
               and st["addrDelDis"] is True and st["batchUndoDis"] is True and st["goDis"] is True
               and "선택 카드 삭제 (0명)" in st["selTxt"] and st["cardUndoTxt"] == "↩️ 카드 복구"
               and st["addrDelTxt"] == "주소만 비우기 (0명)" and st["batchUndoTxt"] == "↩️ 주소 복구", st)
            ok("전체 선택 라벨 '전체 선택' · CJ (0건)",
               st["allTxt"].endswith("전체 선택") and "(0건)" in st["goTxt"], (st["allTxt"], st["goTxt"]))
            ok("카드 없음 — 주소록 배지 0명 · 오늘 0원",
               st["dbCount"] == "0명" and st["topSum"] == "0원", (st["dbCount"], st["topSum"]))
            ok("가로 넘침 0 (390)", st["sw"] <= st["iw"] + 1, {"sw": st["sw"], "iw": st["iw"]})
            shot = os.path.join(PREVIEW, "live_v10_390.png")
            page.screenshot(path=shot)
            print("SHOT", shot)
        ok("콘솔 오류 0", not [e for e in errs if "favicon" not in e],
           [e for e in errs if "favicon" not in e][:5])
        b.close()

    json.dump({"results": results, "state": st}, open(os.path.join(LOGS, "test_v10_live_result.json"), "w"),
              ensure_ascii=False, indent=1)
    bad = [r for r in results if not r[1]]
    print(f"\n=== {len(results) - len(bad)}/{len(results)} 통과 ===")
    if bad:
        print("실패:", [b[0] for b in bad])
        raise SystemExit(1)


if __name__ == "__main__":
    main()
