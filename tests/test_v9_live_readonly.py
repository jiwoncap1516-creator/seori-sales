#!/usr/bin/env python3
"""서리놀이터 v9 — 배포 주소 읽기 전용 검사 (실제 shops/seori 는 건드리지 않는다)

하는 일
  · 라이브 index.html / sw.js 가 v9 인지 (캐시 seori-sales-v9 · 주소 삭제·복구 버튼 · 선택 일괄 버튼)
  · 비밀번호 1515 로 열어 고객분류표 카드에 `🗑️ 삭제` · `↩️ 복구` 알약 버튼이 있는지 눈으로 확인
  · 하단 CJ 바에 `전체 선택` · `🗑️ 선택 주소 삭제 (N명)` · `↩️ 주소 복구` 가 있는지 확인
  · 아무것도 누르지 않는다 (실제 매장 데이터라서) · 가로 넘침 0 · 콘솔 오류 0 · 390 스크린샷 저장

실행:
  LD_LIBRARY_PATH=/workspace/.pwlibs/root/usr/lib/x86_64-linux-gnu:/workspace/.pwlibs/root/usr/lib \\
    python3 tests/test_v9_live_readonly.py
"""
import os
import time

from playwright.sync_api import sync_playwright

URL = "https://jiwoncap1516-creator.github.io/seori-sales/"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PREVIEW = os.path.join(ROOT, "_test", "v9_live")
results = []


def ok(name, cond, detail=""):
    results.append((name, bool(cond), detail))
    print(("PASS " if cond else "FAIL ") + name + (("  — " + str(detail)[:400]) if detail and not cond else ""))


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
        ok("라이브 index.html 이 v9 이상(v10) — 주소 비우기·복구 · 카드 삭제·복구 · 일괄 버튼 포함",
           'data-act="del-addr"' in (src or "") and 'data-act="undo-addr"' in (src or "")
           and 'data-act="del-card"' in (src or "")
           and 'id="cjSelDel"' in (src or "") and 'id="cjCardUndo"' in (src or "")
           and 'id="cjAddrDel"' in (src or "") and 'id="cjBatchUndo"' in (src or "")
           and "cleared: true" in (src or ""), (src or "")[:120])
        sw_txt = page.evaluate("""async () => {
            const r = await fetch('./sw.js?livecheck=' + Date.now(), {cache: 'no-store'});
            return r.ok ? await r.text() : ('HTTP ' + r.status);
        }""")
        ok("라이브 sw.js 캐시 이름이 seori-sales-v9 이상",
           bool(__import__("re").search(r"const CACHE = 'seori-sales-v(\d+)';", sw_txt or ""))
           and int(__import__("re").search(r"const CACHE = 'seori-sales-v(\d+)';", sw_txt or "").group(1)) >= 9,
           (sw_txt or "")[:120])

        opened = unlock(page)
        ok("비밀번호 1515 로 열린다 (읽기만)", opened,
           page.text_content("#pinMsg") if not opened else "")
        if opened:
            page.wait_for_timeout(1800)
            page.click(".tabbar .tb[data-tab='customers']")
            page.wait_for_timeout(900)
            page.evaluate("() => window.scrollTo(0, 0)")
            page.wait_for_timeout(200)

            st = page.evaluate("""() => {
              const q = (s) => document.querySelector(s);
              const cards = Array.from(document.querySelectorAll('#custList .cust'));
              const first = cards[0] || null;
              const del = first ? first.querySelector('[data-act="del-addr"]') : null;
              const undo = first ? first.querySelector('[data-act="undo-addr"]') : null;
              const carddel = first ? first.querySelector('[data-act="del-card"]') : null;
              const t = first ? first.querySelector('.addr-t') : null;
              const tt = first ? first.querySelector('.addr-tt') : null;
              const acts = first ? first.querySelector('.addr-acts') : null;
              const rect = (el) => { if (!el) return null; const b = el.getBoundingClientRect();
                return {x: Math.round(b.x), right: Math.round(b.right), h: Math.round(b.height)}; };
              return {
                cards: cards.length,
                first: first ? first.querySelector('.cust-name').textContent.trim() : '',
                del: !!del, delTxt: del ? del.textContent.trim() : '', delDis: del ? del.disabled : null,
                undo: !!undo, undoTxt: undo ? undo.textContent.trim() : '', undoDis: undo ? undo.disabled : null,
                carddel: !!carddel, carddelTxt: carddel ? carddel.textContent.replace(/\\s+/g, ' ').trim() : '',
                addrDelTxt: q('#cjAddrDel').textContent.replace(/\\s+/g, ' ').trim(),
                addrDelDis: q('#cjAddrDel').disabled,
                cardUndoTxt: q('#cjCardUndo').textContent.replace(/\\s+/g, ' ').trim(),
                cardUndoDis: q('#cjCardUndo').disabled,
                row: rect(t), tt: rect(tt), acts: rect(acts),
                rowOverflow: t ? (t.scrollWidth - t.clientWidth) : 0,
                allTxt: q('#cjAll').textContent.replace(/\\s+/g, ' ').trim(),
                selDel: !!q('#cjSelDel'), selDelTxt: q('#cjSelDel').textContent.replace(/\\s+/g, ' ').trim(),
                selDelDis: q('#cjSelDel').disabled,
                batchUndo: !!q('#cjBatchUndo'), batchUndoTxt: q('#cjBatchUndo').textContent.replace(/\\s+/g, ' ').trim(),
                batchUndoDis: q('#cjBatchUndo').disabled,
                sw: document.documentElement.scrollWidth, iw: window.innerWidth
              };
            }""")
            ok("고객 카드에 🗑️ 카드 삭제 · 주소 비우기 · ↩️ 복구 버튼이 있다",
               st["cards"] == 0 or (st["carddel"] and st["carddelTxt"] == "🗑️ 카드 삭제"
                                     and st["del"] and st["delTxt"] == "주소 비우기"
                                     and st["undo"] and st["undoTxt"] == "↩️ 복구"), st)
            ok("첫 카드 제목 줄이 한 줄 안에 (카드 삭제·주소 비우기 버튼이 화면 안)",
               st["cards"] == 0 or (st["row"]["h"] <= 34 and st["rowOverflow"] <= 1
                                    and st["tt"]["right"] <= st["acts"]["x"] + 1), st)
            ok("하단 바 — 전체 선택 · 선택 카드 삭제 · 카드 복구 · 주소만 비우기 · 주소 복구 버튼이 있다",
               st["allTxt"].endswith("전체 선택") and st["selDel"] and "선택 카드 삭제" in st["selDelTxt"]
               and "카드 복구" in st["cardUndoTxt"] and "주소만 비우기" in st["addrDelTxt"]
               and st["batchUndo"] and "주소 복구" in st["batchUndoTxt"], st)
            ok("아무것도 누르지 않은 첫 화면 — 선택 카드 삭제·카드 복구·주소만 비우기·주소 복구 모두 잠김 (실제 데이터 무변경)",
               st["selDelDis"] is True and st["cardUndoDis"] is True
               and st["addrDelDis"] is True and st["batchUndoDis"] is True, st)
            ok("가로 넘침 0 (390)", st["sw"] <= st["iw"] + 1, {"sw": st["sw"], "iw": st["iw"]})
            shot = os.path.join(PREVIEW, "live_v9_390.png")
            page.screenshot(path=shot)
            print("SHOT", shot)
        ok("콘솔 오류 0", not [e for e in errs if "favicon" not in e],
           [e for e in errs if "favicon" not in e][:5])
        b.close()

    bad = [r for r in results if not r[1]]
    print(f"\n=== {len(results) - len(bad)}/{len(results)} 통과 ===")
    if bad:
        print("실패:", [b[0] for b in bad])
        raise SystemExit(1)


if __name__ == "__main__":
    main()
