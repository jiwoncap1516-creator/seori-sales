#!/usr/bin/env python3
"""서리놀이터 정산서 — 로컬 검사 (Playwright)

`?mock=1` 로 열어 클라우드(Firestore)는 쓰지 않고 이 기기 저장만으로 화면·동작을 확인한다.
운영 데이터(shops/seori)는 이 검사에서 건드리지 않는다.

실행:
  LD_LIBRARY_PATH=/workspace/work/_libs/root/usr/lib/x86_64-linux-gnu \
    python3 tests/test_local.py
"""
import functools
import http.server
import os
import shutil
import sys
import threading
import traceback

from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PORT = 8811
BASE = f"http://127.0.0.1:{PORT}"
SHOTS = os.path.join(ROOT, "tests", "shots")

results = []


def ok(name, cond, detail=""):
    results.append((name, bool(cond), detail))
    print(("PASS " if cond else "FAIL ") + name + (("  — " + str(detail)) if detail and not cond else ""))


def serve():
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=ROOT)
    handler.log_message = lambda *a, **k: None
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", PORT), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def unlock(page, pin="1515"):
    page.wait_for_function("() => !document.querySelector('#pinGate').hidden", timeout=5000)
    for d in pin:
        page.click(f'#keypad .key[data-k="{d}"]')
    page.click("#pinOk")
    page.wait_for_function("() => document.querySelector('#pinGate').hidden", timeout=6000)
    page.wait_for_timeout(300)


def add_sale(page, tiktok, price, kakao=""):
    page.fill("#inpTikTok", tiktok)
    if kakao:
        page.fill("#inpKakao", kakao)
    page.click(f'#priceBtns .price[data-price="{price}"]')
    page.click("#btnSubmit")
    page.wait_for_timeout(120)


def no_overflow(page, label):
    m = page.evaluate("() => ({sw: document.documentElement.scrollWidth, iw: window.innerWidth})")
    ok(f"가로 넘침 없음 · {label}", m["sw"] <= m["iw"] + 1, m)
    return m


def main():
    os.makedirs(SHOTS, exist_ok=True)
    srv = serve()
    errs = []
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            ctx = browser.new_context(
                viewport={"width": 390, "height": 844},
                device_scale_factor=2,
                permissions=["clipboard-read", "clipboard-write"],
                locale="ko-KR",
                timezone_id="Asia/Seoul",
            )
            page = ctx.new_page()
            page.on("console", lambda m: errs.append((m.type, m.text)) if m.type == "error" else None)
            page.on("pageerror", lambda e: errs.append(("pageerror", str(e))))

            # ───────── 1. 잠금 화면 ─────────
            page.goto(f"{BASE}/index.html?mock=1")
            page.wait_for_timeout(700)
            ok("제목이 '서리놀이터 정산서'", page.title() == "서리놀이터 정산서", page.title())
            ok("처음 열면 잠금 화면", page.is_visible("#pinGate"))
            page.screenshot(path=os.path.join(SHOTS, "01_pin_gate_390.png"))

            for d in "9999":
                page.click(f'#keypad .key[data-k="{d}"]')
            page.click("#pinOk")
            page.wait_for_timeout(400)
            ok("틀린 비번은 잠금 유지", page.is_visible("#pinGate") and "맞지 않아요" in page.inner_text("#pinMsg"))

            unlock(page)
            page.wait_for_timeout(400)
            ok("1515 로 잠금 해제", not page.is_visible("#pinGate"))

            # ───────── 2. 판매 등록 ─────────
            add_sale(page, "김영희", 15000, "미소")
            ok("판매 1건 등록", page.inner_text("#todayCount") == "1건", page.inner_text("#todayCount"))
            ok("등록 후 순번 자동 증가", page.input_value("#inpNo") == "2", page.input_value("#inpNo"))
            ok("등록 후 입력칸 비움", page.input_value("#inpTikTok") == "" and page.input_value("#inpPrice") == "")

            add_sale(page, "박서리", 20000)
            add_sale(page, "박서리", 10000)
            add_sale(page, "이몽룡", 5000)
            ok("4건 등록", page.inner_text("#todayCount") == "4건", page.inner_text("#todayCount"))
            ok("오늘 합계 50,000원", page.inner_text("#topSum") == "50,000원", page.inner_text("#topSum"))

            # ───────── 3. 단골 칩: 자동 단골 · 많이 산 순 ─────────
            chips = page.eval_on_selector_all(
                "#regChips .chip", "els => els.map(e => e.querySelector('.nm').textContent + '|' + e.querySelector('.cnt').textContent)"
            )
            ok("판매 손님이 자동으로 단골 칩에 들어감", len(chips) == 3, chips)
            ok("많이 산 손님이 맨 앞", chips and chips[0].startswith("박서리|2건"), chips)
            ok("한 번 산 손님은 1건", chips and chips[1].endswith("1건") or chips and chips[2].endswith("1건"), chips)

            page.click('#regChips .chip[data-chip]')
            page.wait_for_timeout(150)
            ok("칩을 누르면 이름이 입력칸에 들어감", page.input_value("#inpTikTok") != "", page.input_value("#inpTikTok"))

            # ───────── 4. 단골 3줄 접기/펼치기 ─────────
            for i in range(10):
                page.click("#btnAddReg")
                page.fill("#regTikTok", f"단골{i:02d}")
                page.click("#btnRegSave")
                page.wait_for_timeout(60)
            # 단골을 추가하면 그 단골이 선택되며 자동으로 펼쳐질 수 있다 → 먼저 접어서 기본 상태로
            if "접기" in page.inner_text("#chipMore"):
                page.click("#chipMore")
                page.wait_for_timeout(220)
            rows = page.evaluate("""() => {
                const els = [...document.querySelectorAll('#regChips .chip')];
                const tops = [...new Set(els.map(e => Math.round(e.offsetTop)))];
                return {total: els.length, rows: tops.length,
                        visible: els.filter(e => !e.classList.contains('chip-hide')).length,
                        more: document.querySelector('#chipMore').hidden ? '' : document.querySelector('#chipMore').textContent};
            }""")
            ok("단골 13명", rows["total"] == 13, rows)
            ok("기본은 3줄까지만 보임", rows["rows"] >= 4 and rows["visible"] < rows["total"], rows)
            ok("'더 보기' 버튼 표시", "더 보기" in rows["more"], rows)
            page.screenshot(path=os.path.join(SHOTS, "02_tab1_input_390.png"))
            no_overflow(page, "탭1 · 390px")

            page.click("#chipMore")
            page.wait_for_timeout(200)
            exp = page.evaluate("""() => ({
                visible: [...document.querySelectorAll('#regChips .chip')].filter(e => !e.classList.contains('chip-hide')).length,
                label: document.querySelector('#chipMore').textContent})""")
            ok("펼치면 전부 보임", exp["visible"] == 13, exp)
            ok("펼치면 '접기'로 바뀜", "접기" in exp["label"], exp)
            page.click("#chipMore")
            page.wait_for_timeout(200)
            ok("다시 접힘", page.evaluate("() => [...document.querySelectorAll('#regChips .chip')].filter(e => !e.classList.contains('chip-hide')).length") < 13)

            # ───────── 5. 삭제 (확인 후) ─────────
            before = page.eval_on_selector_all("#todayList .entry", "e => e.length")
            page.click('#todayList .entry [data-act="del"]')
            page.wait_for_timeout(150)
            ok("삭제 확인 줄이 뜸", page.is_visible('#todayList .entry.confirm [data-act="del-yes"]'))
            page.click('#todayList [data-act="del-no"]')
            page.wait_for_timeout(150)
            ok("취소하면 그대로", page.eval_on_selector_all("#todayList .entry", "e => e.length") == before)

            page.click('#todayList .entry [data-act="del"]')
            page.wait_for_timeout(120)
            page.click('#todayList [data-act="del-yes"]')
            page.wait_for_timeout(250)
            ok("확인하면 1건 줄어듦", page.eval_on_selector_all("#todayList .entry", "e => e.length") == before - 1,
               page.eval_on_selector_all("#todayList .entry", "e => e.length"))

            # ───────── 6. 개인정산서 ─────────
            page.click('.tabbar .tb[data-tab="statement"]')
            page.wait_for_timeout(300)
            # 맨 위(가장 나중에 등록한 이몽룡 5,000원) 1건을 지웠다 → 45,000원
            ok("정산서 총액 45,000원", page.inner_text("#stmtTotal") == "45,000원", page.inner_text("#stmtTotal"))
            ok("정산서 손님 2명", page.inner_text("#stmtPeople") == "2명", page.inner_text("#stmtPeople"))
            cards = page.eval_on_selector_all("#stmtList .stmt", "e => e.length")
            ok("손님별 카드 2장", cards == 2, cards)
            page.screenshot(path=os.path.join(SHOTS, "03_tab2_statement_390.png"))
            no_overflow(page, "탭2 · 390px")

            page.click('#stmtList .stmt:first-child [data-act="copy-stmt"]')
            page.wait_for_timeout(500)
            clip = page.evaluate("() => navigator.clipboard.readText()")
            ok("정산서 복사 = 이름·번호·합계", "정산서]" in clip and "합계" in clip and "번" in clip, clip[:120])

            # ───────── 7. 고객분류표 · 주소 ─────────
            page.click('.tabbar .tb[data-tab="customers"]')
            page.wait_for_timeout(300)
            ok("고객분류표 2명", page.inner_text("#custCount") == "2명", page.inner_text("#custCount"))

            card = page.locator("#custList .cust").first
            card.locator('[data-f="name"]').fill("박서리")
            card.locator('[data-f="phone"]').fill("010-1234-5678")
            card.locator('[data-f="addr"]').fill("서울시 강서구 공항대로 123, 401호")
            card.locator('[data-act="save-addr"]').click()
            page.wait_for_timeout(300)
            ok("주소 저장 표시", "저장됐어요" in card.locator('[data-act="save-addr"]').inner_text())

            card.locator('[data-act="copy-addr"]').click()
            page.wait_for_timeout(400)
            clip2 = page.evaluate("() => navigator.clipboard.readText()")
            ok("주소 복사 = 이름·연락처·주소", "박서리" in clip2 and "010-1234-5678" in clip2 and "공항대로" in clip2, clip2)

            page.fill("#custSearch", "5678")
            page.wait_for_timeout(300)
            ok("전화번호로 검색", page.is_visible("#custList .cust") and page.inner_text('#custCount').endswith("찾음"),
               page.inner_text('#custCount'))
            page.fill("#custSearch", "")
            page.wait_for_timeout(200)
            page.screenshot(path=os.path.join(SHOTS, "04_tab3_customers_390.png"))
            no_overflow(page, "탭3 · 390px")

            # ───────── 8. 새로고침해도 남아 있음 ─────────
            page.reload()
            page.wait_for_timeout(900)
            ok("새로고침해도 잠금 해제 상태 유지", not page.is_visible("#pinGate"))
            ok("새로고침해도 판매 3건", page.inner_text("#todayCount") == "3건", page.inner_text("#todayCount"))
            page.click('.tabbar .tb[data-tab="customers"]')
            page.wait_for_timeout(300)
            ok("새로고침해도 주소 남아 있음",
               page.locator("#custList .cust").first.locator('[data-f="addr"]').input_value() != "")

            # ───────── 9. 비밀번호 변경 ─────────
            page.click('.tabbar .tb[data-tab="statement"]')
            page.wait_for_timeout(300)
            ok("개인정산서 맨 아래 비번 변경 버튼", page.is_visible("#btnPinChange"))
            ok("초기 비번 안내 문구", "1515" in page.inner_text("#pinNote"), page.inner_text("#pinNote"))
            page.click("#btnPinChange")
            page.wait_for_timeout(300)
            ok("비번 변경 시트 열림", page.is_visible("#pinSheet"))
            page.screenshot(path=os.path.join(SHOTS, "05_pin_change_390.png"))

            page.fill("#pinCur", "0000")
            page.fill("#pinNew", "1234")
            page.fill("#pinNew2", "1234")
            page.click("#pinSheetSave")
            page.wait_for_timeout(600)
            ok("지금 비번이 틀리면 거절", "맞지 않아요" in page.inner_text("#pinSheetMsg"), page.inner_text("#pinSheetMsg"))

            page.fill("#pinCur", "1515")
            page.fill("#pinNew", "1234")
            page.fill("#pinNew2", "4321")
            page.click("#pinSheetSave")
            page.wait_for_timeout(600)
            ok("새 비번 두 번이 다르면 거절", "달라요" in page.inner_text("#pinSheetMsg"), page.inner_text("#pinSheetMsg"))

            page.fill("#pinCur", "1515")
            page.fill("#pinNew", "1234")
            page.fill("#pinNew2", "1234")
            page.click("#pinSheetSave")
            page.wait_for_timeout(900)
            ok("비번 변경 성공 안내", ("바꿨어요" in page.inner_text("#pinSheetMsg")) or ("저장했어요" in page.inner_text("#pinSheetMsg")), page.inner_text("#pinSheetMsg"))
            page.wait_for_timeout(600)
            ok("변경 후 시트 닫힘", not page.is_visible("#pinSheet"))
            ok("안내 문구가 '바꿔서 쓰고 있어요'", "바꿔" in page.inner_text("#pinNote"), page.inner_text("#pinNote"))

            # 다른 기기 흉내: 이 기기의 열림 기억만 지우고 다시 열기
            page.evaluate("() => localStorage.removeItem('seori.pinok.v1')")
            page.reload()
            page.wait_for_timeout(900)
            ok("비번을 바꾼 뒤에는 다시 잠금", page.is_visible("#pinGate"))
            for d in "1515":
                page.click(f'#keypad .key[data-k="{d}"]')
            page.click("#pinOk")
            page.wait_for_timeout(500)
            ok("옛 비번 1515 는 안 열림", page.is_visible("#pinGate") and "맞지 않아요" in page.inner_text("#pinMsg"))
            for d in "1234":
                page.click(f'#keypad .key[data-k="{d}"]')
            page.click("#pinOk")
            page.wait_for_timeout(700)
            ok("새 비번 1234 로 열림", not page.is_visible("#pinGate"))

            # ───────── 10. 320px ─────────
            page.set_viewport_size({"width": 320, "height": 720})
            page.wait_for_timeout(400)
            no_overflow(page, "탭1 · 320px")
            page.screenshot(path=os.path.join(SHOTS, "06_tab1_input_320.png"))
            page.click('.tabbar .tb[data-tab="statement"]')
            page.wait_for_timeout(300)
            no_overflow(page, "탭2 · 320px")
            page.screenshot(path=os.path.join(SHOTS, "07_tab2_statement_320.png"))
            page.click('.tabbar .tb[data-tab="customers"]')
            page.wait_for_timeout(300)
            no_overflow(page, "탭3 · 320px")
            page.screenshot(path=os.path.join(SHOTS, "08_tab3_customers_320.png"))

            # ───────── 11. 콘솔 오류 ─────────
            real = [e for e in errs if "favicon" not in str(e).lower()]
            ok("콘솔 오류 0건", len(real) == 0, real[:5])

            browser.close()
    except Exception:
        traceback.print_exc()
        ok("검사 실행", False, "예외 발생")
    finally:
        srv.shutdown()

    passed = sum(1 for _, c, _ in results if c)
    print(f"\n=== {passed}/{len(results)} 통과 ===")
    for n, c, d in results:
        if not c:
            print("  FAIL:", n, d)
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
