#!/usr/bin/env python3
"""서리놀이터 v8 — 배포 주소 읽기 전용 검사 (실제 shops/seori 는 건드리지 않는다)

하는 일
  · 라이브 index.html / sw.js 가 v8 인지 (복구 버튼 없음 · 캐시 seori-sales-v8)
  · 비밀번호 1515 로 열어 단골 줄이 `＋ 단골 추가 · ✏️ 수정 · 초기화 · ⌃` 인지 눈으로 확인
  · 초기화 버튼 상태가 화면에 뜬 단골 칩 수와 맞는지 (누르지는 않는다 — 실제 매장 데이터라서)
  · 가로 넘침 0 · 콘솔 오류 0 · 스크린샷 저장

실행:
  LD_LIBRARY_PATH=/workspace/.pwlibs/root/usr/lib/x86_64-linux-gnu:/workspace/.pwlibs/root/usr/lib \\
    python3 tests/test_v8_live_readonly.py
"""
import os
import time

from playwright.sync_api import sync_playwright

URL = "https://jiwoncap1516-creator.github.io/seori-sales/"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PREVIEW = os.path.join(ROOT, "_test", "v8_live")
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

        ok("열림 — v8 단골 줄에 복구 버튼이 없다",
           page.evaluate("() => !document.querySelector('#btnRegRestore')"), "")
        sw_txt = page.evaluate("""async () => {
            const r = await fetch('./sw.js?livecheck=' + Date.now(), {cache: 'no-store'});
            return r.ok ? await r.text() : ('HTTP ' + r.status);
        }""")
        ok("라이브 sw.js 캐시 이름이 seori-sales-v8", "const CACHE = 'seori-sales-v8';" in (sw_txt or ""),
           (sw_txt or "")[:120])

        opened = unlock(page)
        ok("비밀번호 1515 로 열린다 (읽기만)", opened,
           page.text_content("#pinMsg") if not opened else "")
        if opened:
            page.wait_for_timeout(2000)
            st = page.evaluate("""() => ({
              chips: Array.from(document.querySelectorAll('#regChips .chip .nm')).map(e => e.textContent.trim()),
              resetDis: document.querySelector('#btnRegReset').disabled,
              resetTitle: document.querySelector('#btnRegReset').title,
              edit: !!document.querySelector('#btnRegEdit'),
              add: !!document.querySelector('#btnAddReg'),
              fold: !!document.querySelector('#btnFoldReg'),
              restore: !!document.querySelector('#btnRegRestore'),
              today: document.querySelector('#todayCount').textContent,
              sw: document.documentElement.scrollWidth, iw: window.innerWidth
            })""")
            ok("단골 제목 줄은 ＋ 단골 추가 · ✏️ 수정 · 초기화 · ⌃ 네 개",
               st["add"] and st["edit"] and st["fold"] and not st["restore"], st)
            ok("초기화 버튼 상태가 화면의 단골 칩 수에 맞는다 (칩 0개면 잠김)",
               (len(st["chips"]) == 0) == st["resetDis"], st)
            ok("가로 넘침 0", st["sw"] <= st["iw"] + 1, st)
            page.screenshot(path=os.path.join(PREVIEW, "live_v8_390.png"))
            page.click(".tabbar .tb[data-tab='input']")
            page.wait_for_timeout(300)
            page.screenshot(path=os.path.join(PREVIEW, "live_v8_input_390.png"))
            ok("오늘 등록 내역이 정상으로 읽힌다", "건" in st["today"], st["today"])
        ok("콘솔 오류 0", not [e for e in errs if "favicon" not in e], [e for e in errs if "favicon" not in e][:5])
        b.close()

    bad = [r for r in results if not r[1]]
    print(f"\n=== {len(results) - len(bad)}/{len(results)} 통과 ===")
    if bad:
        print("실패:", [b[0] for b in bad])
        raise SystemExit(1)


if __name__ == "__main__":
    main()
