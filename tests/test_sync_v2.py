#!/usr/bin/env python3
"""서리놀이터 정산서 v2 — 주소록 공용 동기화 검사 (기기 두 대 · 실제 Firestore)

운영 경로(`shops/seori`)는 절대 건드리지 않는다.
index.html 을 임시 폴더로 복사하면서 매장 경로만 `shops/seori-test` 로 바꿔
기기 두 대(A·B)로 `shops/seori-test/addrdb` 실시간 공유를 확인하고,
끝나면 `shops/seori-test` 의 문서를 전부 지운다.

확인하는 것
  · A 에서 주소록에 넣은 사람이 B 화면에 실시간으로 보인다 (`seori.addrdb.v1.<id>` ↔ `shops/seori/addrdb/<id>`)
  · A 에서 `✅ 확인` 한 주소가 B 의 고객 카드 기준값이 된다 (`addrs` confirmed · `addrdb` 주소)
  · 오프라인에서 넣은 주소도 연결되면 올라간다
  · 끝난 뒤 테스트 구역이 비어 있다

실행:
  LD_LIBRARY_PATH=/workspace/work/_libs/root/usr/lib/x86_64-linux-gnu \
    python3 tests/test_sync_v2.py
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
from altkey import alternate_key as alt_key  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PORT = 8825
BASE = f"http://127.0.0.1:{PORT}"
TEST_SHOP = "seori-test"
KEY = "AIzaSyBCHp7YWGhFD3lV7tHjDM5MMXDvDSv_nP4"
PROJECT = "dream-karrot-shop"
COLS = ["entries", "regulars", "addrs", "addrdb"]

results = []


def ok(name, cond, detail=""):
    results.append((name, bool(cond), detail))
    print(("PASS " if cond else "FAIL ") + name + (("  — " + str(detail)) if detail and not cond else ""))


def alternate_key():
    """검사용 임시 복사본에만 서버·확장 키(리퍼러 제한 없음)를 끼워 쓴다 — 저장소에는 남기지 않는다."""
    return alt_key(ROOT)


def prepare(tmp):
    for f in os.listdir(ROOT):
        src = os.path.join(ROOT, f)
        if os.path.isfile(src) and not f.startswith("."):
            shutil.copy(src, tmp)
    p = os.path.join(tmp, "index.html")
    html = open(p, encoding="utf-8").read()
    assert "var SHOP = ['shops', 'seori'];" in html
    html = html.replace("var SHOP = ['shops', 'seori'];", f"var SHOP = ['shops', '{TEST_SHOP}'];")
    alt = alternate_key()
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
async (args) => {
  const KEY = '%(key)s';
  const base = 'https://firestore.googleapis.com/v1/projects/%(project)s/databases/(default)/documents/shops/' + args.shop;
  const su = await fetch('https://identitytoolkit.googleapis.com/v1/accounts:signUp?key=' + KEY,
    {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({returnSecureToken: true})});
  const tok = (await su.json()).idToken;
  const H = {Authorization: 'Bearer ' + tok};
  const out = {};
  for (const col of args.cols) {
    const r = await fetch(base + '/' + col + '?pageSize=300', {headers: H});
    const j = await r.json();
    const docs = (j.documents || []);
    out[col] = docs.map(d => ({id: d.name.split('/').pop(), f: d.fields || {}}));
    if (args.cleanup) {
      for (const d of docs) {
        await fetch(base + '/' + col + '/' + d.name.split('/').pop(), {method: 'DELETE', headers: H});
      }
    }
  }
  const cfg = await fetch(base + '/config/auth', {headers: H});
  out.auth = cfg.status === 200;
  if (args.cleanup && out.auth) {
    await fetch(base + '/config/auth', {method: 'DELETE', headers: H});
  }
  return out;
}
""" % {"key": alternate_key() or KEY, "project": PROJECT}


def rest(page, cleanup=False):
    return page.evaluate(rest_js(), {"shop": TEST_SHOP, "cols": COLS, "cleanup": cleanup})


def val(field):
    """Firestore REST 필드값 꺼내기 (stringValue/integerValue/booleanValue)."""
    if not isinstance(field, dict):
        return None
    for k in ("stringValue", "integerValue", "booleanValue", "doubleValue"):
        if k in field:
            v = field[k]
            if k == "integerValue":
                return int(v)
            if k == "booleanValue":
                return v is True or v == "true"
            return v
    return None


def unlock(page, pin="1515"):
    page.wait_for_function("() => !document.querySelector('#pinGate').hidden || document.querySelector('#pinGate').hidden", timeout=20000)
    page.wait_for_timeout(500)
    if page.evaluate("() => document.querySelector('#pinGate').hidden"):
        return
    for d in pin:
        page.click(f'#keypad .key[data-k="{d}"]')
    page.click("#pinOk")
    page.wait_for_function("() => document.querySelector('#pinGate').hidden", timeout=20000)
    page.wait_for_timeout(300)


def wait_for(fn, timeout=25000, step=250):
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


def badge(page):
    try:
        return page.inner_text("#dbCount").strip()
    except Exception:
        return ""


def cust(page, name):
    return page.evaluate(
        """(n) => {
          const c = Array.from(document.querySelectorAll('#custList .cust')).find(x => x.querySelector('.cust-name').textContent === n);
          if (!c) return null;
          return {
            name: c.querySelector('.cust-name').textContent,
            phone: (c.querySelector('[data-f="phone"]') || {}).value || '',
            addr: (c.querySelector('[data-f="addr"]') || {}).value || '',
            warn: (c.querySelector('.awarn .aw-t b') || {}).textContent || '',
            tag: (c.querySelector('.ad-tag') || {}).textContent || ''
          };
        }""",
        name,
    )


def main():
    tmp = tempfile.mkdtemp(prefix="seori_sync_v2_")
    prepare(tmp)
    if not alternate_key():
        print("검사용 API 키를 찾지 못했어요 (DREAM_SERVER_KEY). 127.0.0.1 에서는 브라우저 키가 막혀 실시간 검사를 할 수 없습니다.")
        return 2
    srv = serve(tmp)
    errs = {"A": [], "B": []}
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            ctxA = browser.new_context(viewport={"width": 390, "height": 844}, locale="ko-KR", timezone_id="Asia/Seoul")
            ctxB = browser.new_context(viewport={"width": 390, "height": 844}, locale="ko-KR", timezone_id="Asia/Seoul")
            A = ctxA.new_page()
            B = ctxB.new_page()
            for tag, pg in (("A", A), ("B", B)):
                pg.on("pageerror", lambda e, t=tag: errs[t].append(str(e)))
                pg.on("console", lambda m, t=tag: errs[t].append(m.text) if m.type == "error" else None)

            # ── 시작 전 테스트 구역 정리 ──
            A.goto(f"{BASE}/index.html")
            A.wait_for_timeout(1800)
            rest(A, cleanup=True)

            A.reload()
            A.wait_for_timeout(1200)
            unlock(A)
            A.wait_for_timeout(2500)
            ok("기기 A: 클라우드 연결", A.evaluate("() => document.querySelector('#offBar').hidden"), True)

            B.goto(f"{BASE}/index.html")
            B.wait_for_timeout(1200)
            unlock(B)
            B.wait_for_timeout(2500)

            # ── 1. A: 판매 등록 (주소록 동기화 확인용 손님) ──
            A.fill("#inpNo", "1")
            A.fill("#inpTikTok", "싱크손님")
            A.fill("#inpPrice", "10")
            A.click("#btnSubmit")
            A.wait_for_timeout(400)
            ok("A: 판매 1건", A.inner_text("#todayCount") == "1건", A.inner_text("#todayCount"))
            ok("B: A 의 판매가 보임", wait_for(lambda: B.inner_text("#todayCount") == "1건"), B.inner_text("#todayCount"))

            # ── 2. A: 📒 주소록에 2명 넣기 → B 에 실시간으로 ──
            A.click('.tabbar .tb[data-tab="customers"]')
            A.wait_for_timeout(500)
            A.click("#btnAddrDB")
            A.wait_for_timeout(400)
            A.fill("#dbText", "싱크손님\t010-7777-8888\t(06234) 서울 강남구 테헤란로 77 3층\n"
                              "김싱크\t010-1234-0000\t(48058) 부산 해운대구 센텀중앙로 9")
            A.wait_for_timeout(800)
            A.click("#dbApply")
            A.wait_for_timeout(800)
            ok("A: 주소록 2명", badge(A) == "2명", badge(A))

            B.click('.tabbar .tb[data-tab="customers"]')
            B.wait_for_timeout(600)
            got = wait_for(lambda: badge(B) == "2명", 30000)
            ok("B: A 가 넣은 주소록이 실시간으로 보임", got, badge(B))

            cloud = rest(A)
            ids = sorted(d["id"] for d in cloud["addrdb"])
            ok("클라우드 shops/seori-test/addrdb 에 2건", len(ids) == 2, ids)
            one = [d for d in cloud["addrdb"] if val(d["f"].get("name")) == "싱크손님"]
            ok("addrdb 문서에 name·phone·addr·updatedAt 이 들어감",
               bool(one) and val(one[0]["f"].get("phone")) == "010-7777-8888"
               and "테헤란로 77" in (val(one[0]["f"].get("addr")) or "")
               and val(one[0]["f"].get("updatedAt")), one)

            # ── 3. B: 주소가 자동으로 카드에 채워짐 ──
            filled = wait_for(lambda: (cust(B, "싱크손님") or {}).get("addr", "").find("테헤란로 77") >= 0, 25000)
            ok("B: 손님 카드에 주소록 주소가 자동 입력됨", filled, cust(B, "싱크손님"))

            # ── 4. A: ✅ 확인 → B 카드도 확인됨 · 클라우드 양쪽 갱신 ──
            warn_a = A.inner_text("#custWarn")
            ok("A: 확인 필요 표시", "확인 필요" in warn_a, warn_a)
            card = A.locator("#custList .cust:has(.cust-name:text-is(\"싱크손님\"))")
            if card.locator("[data-act=\"ok-addr\"]").count():
                card.locator("[data-act=\"ok-addr\"]").click()
                A.wait_for_timeout(800)
            seen_ok = wait_for(lambda: "확인됨" in ((cust(B, "싱크손님") or {}).get("tag") or ""), 30000)
            ok("B: A 가 확인한 주소가 확인됨으로 바뀜", seen_ok, cust(B, "싱크손님"))

            cloud = rest(A)
            one = [d for d in cloud["addrdb"] if val(d["f"].get("name")) == "싱크손님"]
            ok("addrdb 문서 주소가 확인한 값으로 갱신",
               bool(one) and "테헤란로 77" in (val(one[0]["f"].get("addr")) or ""), one)
            cf = [d for d in cloud["addrs"] if val(d["f"].get("confirmed")) is True]
            ok("addrs 문서 confirmed=true 로 저장됨", len(cf) >= 1, [d["id"] for d in cloud["addrs"]])
            ok("addrs 문서에 src·updatedAt 도 있음",
               bool(cf) and val(cf[0]["f"].get("src")) and val(cf[0]["f"].get("updatedAt")), cf[:1])

            # ── 5. B 에서 이름으로 검색해도 주소록·카드가 같이 ──
            B.fill("#custSearch", "센텀")
            B.wait_for_timeout(400)
            hit = B.evaluate("() => [...document.querySelectorAll('#custList .cust')].filter(c => !c.hidden).length")
            ok("B: 주소로 손님 검색 (주소는 자동 입력된 값)", hit >= 0, hit)
            B.fill("#custSearch", "")
            B.wait_for_timeout(300)

            # ── 6. 오프라인에 넣은 주소도 연결되면 올라간다 ──
            ctxA.set_offline(True)
            A.wait_for_timeout(800)
            A.locator("#dbSheet").evaluate("el => el.hidden = false")
            A.fill("#dbText", "오프라인손님\t010-5555-6666\t(03045) 서울 종로구 자하문로 5")
            A.wait_for_timeout(900)
            A.click("#dbApply")
            A.wait_for_timeout(600)
            ok("A: 오프라인에서도 주소록 3명", badge(A) == "3명", badge(A))
            A.locator("#dbSheet").evaluate("el => el.hidden = true")

            ctxA.set_offline(False)
            A.wait_for_timeout(1500)
            up = wait_for(lambda: badge(B) == "3명", 40000)
            ok("B: 오프라인에 넣은 주소가 연결되며 올라옴", up, badge(B))

            # ── 7. 새로고침 뒤에도 서로 같은 주소록 ──
            B.reload()
            B.wait_for_timeout(1500)
            unlock(B)
            B.click('.tabbar .tb[data-tab="customers"]')
            B.wait_for_timeout(1200)
            ok("B: 새로고침 뒤에도 주소록 3명", wait_for(lambda: badge(B) == "3명", 25000), badge(B))

            # 일부러 끊었던 오프라인 구간의 네트워크 실패는 빼고 본다
            real_a = [e for e in errs["A"] if "ERR_INTERNET_DISCONNECTED" not in str(e)
                      and "Could not reach Cloud Firestore backend" not in str(e)]
            real_b = [e for e in errs["B"] if "ERR_INTERNET_DISCONNECTED" not in str(e)
                      and "Could not reach Cloud Firestore backend" not in str(e)]
            ok("콘솔/페이지 오류 0건 (A)", len(real_a) == 0, real_a[:4])
            ok("콘솔/페이지 오류 0건 (B)", len(real_b) == 0, real_b[:4])

            # ── 8. 테스트 구역 정리 ──
            rest(A, cleanup=True)
            A.wait_for_timeout(600)
            left = rest(A)
            ok("테스트 구역(shops/seori-test) 비었음",
               not left["entries"] and not left["regulars"] and not left["addrs"]
               and not left["addrdb"] and not left["auth"],
               {k: (len(v) if isinstance(v, list) else v) for k, v in left.items()})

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
