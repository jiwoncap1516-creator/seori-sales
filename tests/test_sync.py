#!/usr/bin/env python3
"""서리놀이터 정산서 — 클라우드(실시간) 검사

운영 경로(`shops/seori`)는 절대 건드리지 않는다.
index.html 을 임시 폴더로 복사하면서 매장 경로만 `shops/seori-test` 로 바꿔
두 개의 브라우저(기기 두 대)로 실제 Firestore 실시간 동기화를 확인하고,
끝나면 `shops/seori-test` 의 문서를 전부 지운다.

실행:
  LD_LIBRARY_PATH=/workspace/work/_libs/root/usr/lib/x86_64-linux-gnu \
    python3 tests/test_sync.py
"""
import functools
import http.server
import os
import re
import shutil
import sys
import tempfile
import threading
import traceback

from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from altkey import alternate_key  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PORT = 8821
BASE = f"http://127.0.0.1:{PORT}"
TEST_SHOP = "seori-test"
KEY = "AIzaSyBCHp7YWGhFD3lV7tHjDM5MMXDvDSv_nP4"
PROJECT = "dream-karrot-shop"

results = []


def ok(name, cond, detail=""):
    results.append((name, bool(cond), detail))
    print(("PASS " if cond else "FAIL ") + name + (("  — " + str(detail)) if detail and not cond else ""))


def prepare(tmp):
    for f in os.listdir(ROOT):
        src = os.path.join(ROOT, f)
        if os.path.isfile(src) and not f.startswith("."):
            shutil.copy(src, tmp)
    p = os.path.join(tmp, "index.html")
    html = open(p, encoding="utf-8").read()
    assert "var SHOP = ['shops', 'seori'];" in html
    html = html.replace("var SHOP = ['shops', 'seori'];", f"var SHOP = ['shops', '{TEST_SHOP}'];")
    alt = alternate_key(ROOT)          # 브라우저 키는 리퍼러 제한이 있어 127.0.0.1 에서는 403 → 검사용 키로
    if alt:
        html = re.sub(r"apiKey: 'AIza[A-Za-z0-9_\-]+'", f"apiKey: '{alt}'", html, count=1)
    open(p, "w", encoding="utf-8").write(html)


def serve(tmp):
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=tmp)
    handler.log_message = lambda *a, **k: None
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", PORT), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def rest_js():
    return """
async (shop) => {
  const KEY = '%(key)s';
  const base = 'https://firestore.googleapis.com/v1/projects/%(project)s/databases/(default)/documents/shops/' + shop;
  const su = await fetch('https://identitytoolkit.googleapis.com/v1/accounts:signUp?key=' + KEY,
    {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({returnSecureToken: true})});
  const tok = (await su.json()).idToken;
  const H = {Authorization: 'Bearer ' + tok};
  const out = {};
  for (const col of ['entries', 'regulars', 'addrs', 'addrdb']) {
    const r = await fetch(base + '/' + col + '?pageSize=200', {headers: H});
    const j = await r.json();
    out[col] = (j.documents || []).map(d => d.name.split('/').pop());
    for (const id of out[col]) {
      await fetch(base + '/' + col + '/' + id, {method: 'DELETE', headers: H});
    }
  }
  const cfg = await fetch(base + '/config/auth', {headers: H});
  out.auth = cfg.status === 200;
  return out;
}
""" % {"key": alternate_key(ROOT) or KEY, "project": PROJECT}


def rest(page, shop, delete=True, drop_auth=False):
    js = rest_js()
    if not delete:
        js = js.replace("await fetch(base + '/' + col + '/' + id, {method: 'DELETE', headers: H});", "")
    res = page.evaluate(js, shop)
    if drop_auth and res.get("auth"):
        page.evaluate(
            """async (shop) => {
              const KEY = '%s';
              const base = 'https://firestore.googleapis.com/v1/projects/%s/databases/(default)/documents/shops/' + shop;
              const su = await fetch('https://identitytoolkit.googleapis.com/v1/accounts:signUp?key=' + KEY,
                {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({returnSecureToken: true})});
              const tok = (await su.json()).idToken;
              await fetch(base + '/config/auth', {method: 'DELETE', headers: {Authorization: 'Bearer ' + tok}});
            }""" % (alternate_key(ROOT) or KEY, PROJECT), shop
        )
    return res


def unlock(page, pin):
    # 잠금 화면이 떠 있으면 풀고, 이미 열려 있으면 그냥 지나간다 (오프라인 새로고침 직후 등)
    page.wait_for_function(
        "() => !document.querySelector('#pinGate') || document.querySelector('#pinGate').hidden || true",
        timeout=20000,
    )
    page.wait_for_timeout(400)
    if page.evaluate("() => document.querySelector('#pinGate').hidden"):
        return
    for d in pin:
        page.click(f'#keypad .key[data-k="{d}"]')
    page.click("#pinOk")
    page.wait_for_function("() => document.querySelector('#pinGate').hidden", timeout=20000)


def wait_for(fn, timeout=15000, step=250):
    import time
    end = time.time() + timeout / 1000
    while time.time() < end:
        try:
            if fn():
                return True
        except Exception:
            pass
        time.sleep(step / 1000)
    return False


def counts(page):
    return page.evaluate("""() => ({
        entries: document.querySelectorAll('#todayList .entry').length,
        chips: document.querySelectorAll('#regChips .chip').length,
        customers: [...document.querySelectorAll('#custList .cust')].length,
        cloud: document.querySelector('#offBar').hidden ? 'live' : document.querySelector('#offBar').textContent.trim()
    })""")


def main():
    tmp = tempfile.mkdtemp(prefix="seori_sync_")
    prepare(tmp)
    srv = serve(tmp)
    errs_a, errs_b = [], []
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            ctxA = browser.new_context(viewport={"width": 390, "height": 844}, locale="ko-KR", timezone_id="Asia/Seoul")
            ctxB = browser.new_context(viewport={"width": 390, "height": 844}, locale="ko-KR", timezone_id="Asia/Seoul")
            A = ctxA.new_page()
            B = ctxB.new_page()
            A.on("pageerror", lambda e: errs_a.append(str(e)))
            B.on("pageerror", lambda e: errs_b.append(str(e)))
            A.on("console", lambda m: errs_a.append(m.text) if m.type == "error" else None)
            A.on("response", lambda r: errs_a.append(f"{r.status} {r.url[:90]}") if r.status >= 400 else None)

            # 시작 전 테스트 구역 정리
            A.goto(f"{BASE}/index.html")
            A.wait_for_timeout(1500)
            rest(A, TEST_SHOP, delete=True, drop_auth=True)

            A.reload()
            A.wait_for_timeout(1200)
            unlock(A, "1515")
            A.wait_for_timeout(2500)
            ok("기기 A: 클라우드 연결(배너 없음)", "live" in counts(A)["cloud"], counts(A)["cloud"])

            B.goto(f"{BASE}/index.html")
            B.wait_for_timeout(1200)
            unlock(B, "1515")
            B.wait_for_timeout(2500)

            # ── 1. A 에서 판매 등록 → B 에 실시간으로 ──
            A.fill("#inpTikTok", "클라우드A")
            A.fill("#inpKakao", "구름")
            A.click('#priceBtns .price[data-price="15000"]')
            A.click("#btnSubmit")
            ok("A: 판매 1건 등록", A.inner_text("#todayCount") == "1건", A.inner_text("#todayCount"))

            seen = wait_for(lambda: B.eval_on_selector_all("#todayList .entry", "e => e.length") == 1, 20000)
            ok("B: A 의 판매가 실시간으로 보임", seen, counts(B))
            ok("B: 오늘 합계도 같이", B.inner_text("#topSum") == "15,000원", B.inner_text("#topSum"))

            # ── 2. B 에서 고객 주소 저장 → A 에 ──
            B.click('.tabbar .tb[data-tab="customers"]')
            B.wait_for_timeout(600)
            card = B.locator("#custList .cust").first
            card.locator('[data-f="name"]').fill("클라우드A")
            card.locator('[data-f="phone"]').fill("010-9999-0000")
            card.locator('[data-f="addr"]').fill("서울시 마포구 월드컵로 1")
            card.locator('[data-act="save-addr"]').click()

            A.click('.tabbar .tb[data-tab="customers"]')
            A.wait_for_timeout(800)
            got = wait_for(lambda: A.locator("#custList .cust").first.locator('[data-f="phone"]').input_value() == "010-9999-0000", 20000)
            ok("A: B 가 저장한 주소가 보임", got, A.locator("#custList .cust").first.locator('[data-f="phone"]').input_value())

            # ── 3. B 에서 삭제 → A 에서도 사라짐 ──
            B.click('.tabbar .tb[data-tab="input"]')
            B.wait_for_timeout(400)
            B.click('#todayList .entry [data-act="del"]')
            B.wait_for_timeout(200)
            B.click('#todayList [data-act="del-yes"]')
            B.wait_for_timeout(600)
            ok("B: 판매 삭제", B.inner_text("#todayCount") == "0건", B.inner_text("#todayCount"))

            A.click('.tabbar .tb[data-tab="input"]')
            A.wait_for_timeout(400)
            gone = wait_for(lambda: A.inner_text("#todayCount") == "0건", 20000)
            ok("A: B 의 삭제가 여기에도 반영", gone, A.inner_text("#todayCount"))

            # ── 4. 오프라인에 넣은 것도 연결되면 올라간다 ──
            ctxA.set_offline(True)
            A.wait_for_timeout(800)
            A.fill("#inpTikTok", "오프라인")
            A.click('#priceBtns .price[data-price="5000"]')
            A.click("#btnSubmit")
            A.wait_for_timeout(400)
            ok("A: 오프라인에서도 입력됨", A.inner_text("#todayCount") == "1건", A.inner_text("#todayCount"))
            A.reload()
            A.wait_for_timeout(1500)
            ok("A: 오프라인 새로고침에도 남아 있음", A.inner_text("#todayCount") == "1건", A.inner_text("#todayCount"))
            unlock(A, "1515")
            ctxA.set_offline(False)
            A.wait_for_timeout(1200)

            up = wait_for(lambda: B.eval_on_selector_all("#todayList .entry", "e => e.length") == 1, 30000)
            ok("B: 오프라인 입력이 연결되며 올라옴", up, counts(B))

            # ── 5. 비번 변경이 다른 기기에도 ──
            A.click('.tabbar .tb[data-tab="statement"]')
            A.wait_for_timeout(700)
            A.click('#stmtList .stmt [data-act="copy-stmt"]') if A.locator('#stmtList .stmt').count() else None
            A.click("#btnPinChange")
            A.wait_for_timeout(500)
            A.fill("#pinCur", "1515")
            A.fill("#pinNew", "2468")
            A.fill("#pinNew2", "2468")
            A.click("#pinSheetSave")
            A.wait_for_timeout(2500)
            ok("A: 비번 변경 안내", "바꿨어요" in A.inner_text("#pinSheetMsg"), A.inner_text("#pinSheetMsg"))

            B.wait_for_timeout(1500)
            B.reload()
            B.wait_for_timeout(1500)
            ok("B: 비번을 바꾼 뒤 다시 잠금", B.is_visible("#pinGate"))
            for d in "1515":
                B.click(f'#keypad .key[data-k="{d}"]')
            B.click("#pinOk")
            B.wait_for_timeout(1200)
            ok("B: 옛 비번 1515 거절", B.is_visible("#pinGate") and "맞지 않아요" in B.inner_text("#pinMsg"), B.inner_text("#pinMsg"))
            for d in "2468":
                B.click(f'#keypad .key[data-k="{d}"]')
            B.click("#pinOk")
            B.wait_for_timeout(1500)
            ok("B: 새 비번 2468 로 열림", not B.is_visible("#pinGate"))

            # 일부러 끊었던 오프라인 구간의 네트워크 실패는 빼고 본다
            real_a = [e for e in errs_a if "ERR_INTERNET_DISCONNECTED" not in str(e)
                      and "Could not reach Cloud Firestore backend" not in str(e)]
            ok("콘솔/페이지 오류 0건 (A)", len(real_a) == 0, real_a[:6])
            ok("콘솔/페이지 오류 0건 (B)", len(errs_b) == 0, errs_b[:6])

            # ── 6. 테스트 구역 정리 후 확인 ──
            rest(A, TEST_SHOP, delete=True, drop_auth=True)
            A.wait_for_timeout(800)
            left = rest(A, TEST_SHOP, delete=False)
            ok("테스트 구역(seori-test) 비었음", not left["entries"] and not left["regulars"] and not left["addrs"]
               and not left["addrdb"] and not left["auth"], left)

            browser.close()
    except Exception:
        traceback.print_exc()
        ok("검사 실행", False, "예외 발생")
    finally:
        srv.shutdown()
        shutil.rmtree(tmp, ignore_errors=True)

    passed = sum(1 for _, c, _ in results if c)
    print(f"\n=== {passed}/{len(results)} 통과 ===")
    for n, c, d in results:
        if not c:
            print("  FAIL:", n, d)
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
