#!/usr/bin/env python3
"""서리놀이터 정산서 — 배포 주소 검사 (실제 shops/seori)

두 대의 기기(브라우저 두 개)로 라이브 주소에서 실제 실시간 공유를 확인한다.
검사 중 만든 판매·주소는 끝나기 전에 지우고, `shops/seori` 에 남은 것이
`config/auth`(비번 해시) 하나뿐인지, 그 비번이 다시 초기값 1515 인지까지 확인한다.

실행:
  LD_LIBRARY_PATH=/workspace/work/_libs/root/usr/lib/x86_64-linux-gnu \
    python3 tests/test_live.py
"""
import hashlib
import sys
import time
import traceback

from playwright.sync_api import sync_playwright

URL = "https://jiwoncap1516-creator.github.io/seori-sales/"
KEY = "AIzaSyBCHp7YWGhFD3lV7tHjDM5MMXDvDSv_nP4"
PROJECT = "dream-karrot-shop"
SHOP = "seori"

results = []


def ok(name, cond, detail=""):
    results.append((name, bool(cond), detail))
    print(("PASS " if cond else "FAIL ") + name + (("  — " + str(detail)) if detail and not cond else ""))


def wait_for(fn, timeout=25000, step=400):
    end = time.time() + timeout / 1000
    while time.time() < end:
        try:
            if fn():
                return True
        except Exception:
            pass
        time.sleep(step / 1000)
    return False


REST_JS = """
async (shop) => {
  const KEY = '%(key)s';
  const base = 'https://firestore.googleapis.com/v1/projects/%(project)s/databases/(default)/documents/shops/' + shop;
  const su = await fetch('https://identitytoolkit.googleapis.com/v1/accounts:signUp?key=' + KEY,
    {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({returnSecureToken: true})});
  const tok = (await su.json()).idToken;
  const H = {Authorization: 'Bearer ' + tok};
  const out = {ids: {}};
  for (const col of ['entries', 'regulars', 'addrs']) {
    const r = await fetch(base + '/' + col + '?pageSize=300', {headers: H});
    const j = await r.json();
    out.ids[col] = (j.documents || []).map(d => ({id: d.name.split('/').pop(), name: d.name, fields: d.fields}));
  }
  const cfg = await fetch(base + '/config/auth', {headers: H});
  if (cfg.status === 200) {
    const j = await cfg.json();
    out.pinHash = (j.fields && j.fields.pinHash && j.fields.pinHash.stringValue) || '';
  } else {
    out.pinHash = null;
  }
  return out;
}
""" % {"key": KEY, "project": PROJECT}


REST_CLEAN_JS = """
async () => {
  /* id 인코딩 문제를 피하려고 Firebase SDK 로 지운다 */
  const appMod = await import('https://www.gstatic.com/firebasejs/11.6.1/firebase-app.js');
  const authMod = await import('https://www.gstatic.com/firebasejs/11.6.1/firebase-auth.js');
  const fsMod = await import('https://www.gstatic.com/firebasejs/11.6.1/firebase-firestore.js');
  const cfg = {apiKey: '%(key)s', authDomain: '%(project)s.firebaseapp.com', projectId: '%(project)s'};
  const app = appMod.initializeApp(cfg, 'seori-cleaner-' + Date.now());
  const auth = authMod.getAuth(app);
  await authMod.signInAnonymously(auth);
  const db = fsMod.getFirestore(app);
  let deleted = 0;
  for (const col of ['entries', 'regulars', 'addrs']) {
    const snap = await fsMod.getDocs(fsMod.collection(db, 'shops', 'seori', col));
    for (const d of snap.docs) {
      await fsMod.deleteDoc(fsMod.doc(db, 'shops', 'seori', col, d.id));
      deleted++;
    }
  }
  return deleted;
}
""" % {"key": KEY, "project": PROJECT}


def unlock(page, pin, timeout=30000):
    page.wait_for_timeout(400)
    if not page.is_visible("#pinGate"):
        return
    page.wait_for_function("() => !document.querySelector('#pinGate').hidden", timeout=timeout)
    for d in pin:
        page.click(f'#keypad .key[data-k="{d}"]')
    page.click("#pinOk")
    page.wait_for_function("() => document.querySelector('#pinGate').hidden", timeout=timeout)
    page.wait_for_timeout(300)


def ensure_online(page, timeout=20000):
    page.wait_for_function("() => navigator.onLine !== false", timeout=timeout)
    page.wait_for_timeout(600)


def cloud_state(page):
    return page.evaluate("""() => ({bar: document.querySelector('#offBar').hidden ? '' : document.querySelector('#offBar').textContent.trim(),
                                   today: document.querySelector('#todayCount').textContent,
                                   sum: document.querySelector('#topSum').textContent})""")


def main():
    errs_a, errs_b = [], []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctxA = browser.new_context(viewport={"width": 390, "height": 844}, locale="ko-KR",
                                   timezone_id="Asia/Seoul", device_scale_factor=2,
                                   permissions=["clipboard-read", "clipboard-write"])
        ctxB = browser.new_context(viewport={"width": 390, "height": 844}, locale="ko-KR", timezone_id="Asia/Seoul")
        A = ctxA.new_page()
        B = ctxB.new_page()
        A.on("pageerror", lambda e: errs_a.append(str(e)))
        A.on("console", lambda m: errs_a.append(m.text) if m.type == "error" else None)
        B.on("pageerror", lambda e: errs_b.append(str(e)))

        try:
            # ───────── 0. 시작 상태 ─────────
            resp = A.goto(URL, wait_until="load")
            ok("라이브 주소 200 OK", resp.status == 200, resp.status if resp else "no response")
            A.wait_for_timeout(1500)
            ok("라이브 제목", A.title() == "서리놀이터 정산서", A.title())
            ok("라이브 잠금 화면 표시", A.is_visible("#pinGate"))
            for path, name in [("manifest.webmanifest", "manifest"), ("sw.js", "sw.js"),
                               ("icon-192.png", "icon-192"), ("icon-512.png", "icon-512"),
                               ("icon-180.png", "icon-180")]:
                r = A.request.get(URL + path)
                ok(f"{name} 200", r.status == 200, f"{r.status} {r.headers.get('content-type')}")
            man = A.request.get(URL + "manifest.webmanifest").json()
            ok("manifest 이름·아이콘", man.get("name") == "서리놀이터 정산서" and len(man.get("icons", [])) >= 3, man.get("name"))
            sw = A.request.get(URL + "sw.js").text()
            ok("서비스 워커 캐시 이름", "seori-sales-v1" in sw)

            before = A.evaluate(REST_JS, SHOP)
            leftovers = sum(len(v) for v in before["ids"].values())
            if leftovers:
                print(f"   (이전 검사 잔여물 {leftovers}건 정리)")
                A.evaluate(REST_CLEAN_JS, SHOP)
                A.wait_for_timeout(1200)
                before = A.evaluate(REST_JS, SHOP)
            ok("시작 시 shops/seori 판매·단골·주소 비어 있음",
               not before["ids"]["entries"] and not before["ids"]["regulars"] and not before["ids"]["addrs"],
               {k: len(v) for k, v in before["ids"].items()})

            # ───────── 1. 두 기기 열기 ─────────
            unlock(A, "1515")
            A.wait_for_timeout(3000)
            st = cloud_state(A)
            ok("기기 A 클라우드 연결", st["bar"] == "", st)

            B.goto(URL, wait_until="load")
            B.wait_for_timeout(1200)
            unlock(B, "1515")
            B.wait_for_timeout(3000)

            # ───────── 2. A 판매 → B 실시간 ─────────
            A.fill("#inpTikTok", "라이브검사")
            A.fill("#inpKakao", "구름검사")
            A.click('#priceBtns .price[data-price="15000"]')
            A.click("#btnSubmit")
            A.wait_for_timeout(600)
            ok("A: 판매 1건", A.inner_text("#todayCount") == "1건", A.inner_text("#todayCount"))
            ok("B: A 의 판매가 실시간으로 보임", wait_for(lambda: B.inner_text("#todayCount") == "1건"), cloud_state(B))
            ok("B: 오늘 합계 15,000원", wait_for(lambda: B.inner_text("#topSum") == "15,000원"), B.inner_text("#topSum"))

            mid = A.evaluate(REST_JS, SHOP)
            ok("Firestore shops/seori/entries 에 저장됨", len(mid["ids"]["entries"]) == 1, mid["ids"]["entries"])
            ok("config/auth pinHash 있음", bool(mid.get("pinHash")), mid.get("pinHash"))

            # ───────── 3. B 주소 저장 → A ─────────
            B.click('.tabbar .tb[data-tab="customers"]')
            B.wait_for_timeout(800)
            card = B.locator("#custList .cust").first
            card.locator('[data-f="name"]').fill("라이브검사")
            card.locator('[data-f="phone"]').fill("010-0000-1515")
            card.locator('[data-f="addr"]').fill("서울시 강서구 서리로 15")
            card.locator('[data-act="save-addr"]').click()
            B.wait_for_timeout(800)
            A.click('.tabbar .tb[data-tab="customers"]')
            A.wait_for_timeout(900)
            ok("A: B 가 저장한 주소가 보임",
               wait_for(lambda: A.locator("#custList .cust").first.locator('[data-f="phone"]').input_value() == "010-0000-1515"),
               A.locator("#custList .cust").first.locator('[data-f="phone"]').input_value())

            # ───────── 4. B 삭제 → A ─────────
            B.click('.tabbar .tb[data-tab="input"]')
            B.wait_for_timeout(500)
            B.click('#todayList .entry [data-act="del"]')
            B.wait_for_timeout(250)
            B.click('#todayList [data-act="del-yes"]')
            B.wait_for_timeout(800)
            ok("B: 판매 삭제", B.inner_text("#todayCount") == "0건", B.inner_text("#todayCount"))
            A.click('.tabbar .tb[data-tab="input"]')
            ok("A: B 의 삭제가 여기에도 반영", wait_for(lambda: A.inner_text("#todayCount") == "0건"), A.inner_text("#todayCount"))

            # ───────── 5. 오프라인 입력 → 연결되면 올라감 ─────────
            ctxA.set_offline(True)
            A.wait_for_timeout(1000)
            A.fill("#inpTikTok", "오프라인검사")
            A.click('#priceBtns .price[data-price="5000"]')
            A.click("#btnSubmit")
            A.wait_for_timeout(500)
            ok("A: 오프라인에서도 입력됨", A.inner_text("#todayCount") == "1건", A.inner_text("#todayCount"))
            A.reload()
            A.wait_for_timeout(1800)
            ok("A: 오프라인 새로고침에도 남아 있음", A.inner_text("#todayCount") == "1건", A.inner_text("#todayCount"))
            unlock(A, "1515")
            ctxA.set_offline(False)
            ensure_online(A)
            A.wait_for_timeout(1200)
            ok("B: 오프라인 입력이 연결되며 올라옴", wait_for(lambda: B.inner_text("#todayCount") == "1건", 30000), cloud_state(B))

            # ───────── 6. 비번 변경 → 다른 기기 ─────────
            A.click('.tabbar .tb[data-tab="statement"]')
            A.wait_for_timeout(800)
            A.click("#btnPinChange")
            A.wait_for_timeout(500)
            A.fill("#pinCur", "1515")
            A.fill("#pinNew", "2468")
            A.fill("#pinNew2", "2468")
            A.click("#pinSheetSave")
            A.wait_for_timeout(2500)
            ok("A: 비번 변경 완료", "바꿨어요" in A.inner_text("#pinSheetMsg"), A.inner_text("#pinSheetMsg"))
            mid2 = A.evaluate(REST_JS, SHOP)
            ok("Firestore 비번 해시가 새 비번으로",
               mid2.get("pinHash") == hashlib.sha256("seori:2468".encode()).hexdigest(), (mid2.get("pinHash") or "")[:12])

            B.reload()
            B.wait_for_timeout(1800)
            ok("B: 다시 잠금", B.is_visible("#pinGate"))
            for d in "1515":
                B.click(f'#keypad .key[data-k="{d}"]')
            B.click("#pinOk")
            B.wait_for_timeout(1500)
            ok("B: 옛 비번 1515 거절", B.is_visible("#pinGate") and "맞지 않아요" in B.inner_text("#pinMsg"), B.inner_text("#pinMsg"))
            for d in "2468":
                B.click(f'#keypad .key[data-k="{d}"]')
            B.click("#pinOk")
            B.wait_for_timeout(1800)
            ok("B: 새 비번 2468 로 열림", not B.is_visible("#pinGate"))

            # ───────── 7. 비번을 초기값 1515 로 되돌리기 ─────────
            A.click('.tabbar .tb[data-tab="statement"]')
            A.wait_for_timeout(500)
            A.click("#btnPinChange")
            A.wait_for_timeout(400)
            A.fill("#pinCur", "2468")
            A.fill("#pinNew", "1515")
            A.fill("#pinNew2", "1515")
            A.click("#pinSheetSave")
            A.wait_for_timeout(2500)
            back = A.evaluate(REST_JS, SHOP)
            ok("비번을 1515 로 되돌림", back.get("pinHash") == hashlib.sha256("seori:1515".encode()).hexdigest(),
               (back.get("pinHash") or "")[:12])

            # ───────── 8. 기기 앱을 닫고 검사 데이터 삭제 ─────────
            ok("콘솔/페이지 오류 0건 (A)",
               len([e for e in errs_a if "ERR_INTERNET_DISCONNECTED" not in e
                    and "Could not reach Cloud Firestore backend" not in e]) == 0,
               [e for e in errs_a if "ERR_INTERNET_DISCONNECTED" not in e
                and "Could not reach Cloud Firestore backend" not in e][:6])
            ok("콘솔/페이지 오류 0건 (B)", len(errs_b) == 0, errs_b[:4])

            ctxA.close()
            ctxB.close()

            ctxC = browser.new_context(viewport={"width": 390, "height": 844}, locale="ko-KR",
                                       timezone_id="Asia/Seoul", device_scale_factor=2)
            C = ctxC.new_page()
            C.goto(URL, wait_until="domcontentloaded")
            C.wait_for_timeout(1500)
            deleted = C.evaluate(REST_CLEAN_JS, SHOP)
            print(f"   (지운 검사 문서 {deleted}건)")
            C.wait_for_timeout(1500)
            left = C.evaluate(REST_JS, SHOP)
            if any(left["ids"][k] for k in left["ids"]):
                C.evaluate(REST_CLEAN_JS, SHOP)
                C.wait_for_timeout(1500)
                left = C.evaluate(REST_JS, SHOP)
            ok("shops/seori 에 판매·단골·주소 남지 않음",
               not left["ids"]["entries"] and not left["ids"]["regulars"] and not left["ids"]["addrs"],
               {k: [d["id"] for d in v] for k, v in left["ids"].items()})
            ok("config/auth 만 남음 (초기 비번 1515)",
               bool(left.get("pinHash")) and left["pinHash"] == hashlib.sha256("seori:1515".encode()).hexdigest())

            # ───────── 9. 새 기기(저장 없음)에서 1515 로 열리는지 ─────────
            C.reload()
            C.wait_for_timeout(1600)
            ok("새 기기: 잠금 화면", C.is_visible("#pinGate"))
            C.screenshot(path="tests/shots/11_live_fresh_gate_390.png")
            unlock(C, "1515")
            C.wait_for_timeout(2500)
            ok("새 기기: 1515 로 열림", not C.is_visible("#pinGate"))
            st2 = cloud_state(C)
            ok("새 기기: 클라우드 연결", st2["bar"] == "", st2)
            ok("새 기기: 오늘 내역 0건 (검사 데이터 없음)", st2["today"] == "0건", st2)

            # ───────── 10. 화면 (390 · 320) ─────────
            for tab, name in [("input", "tab1"), ("statement", "tab2"), ("customers", "tab3")]:
                C.click(f'.tabbar .tb[data-tab="{tab}"]')
                C.wait_for_timeout(400)
                m = C.evaluate("() => ({sw: document.documentElement.scrollWidth, iw: window.innerWidth})")
                ok(f"라이브 {name} 390px 넘침 없음", m["sw"] <= m["iw"] + 1, m)
                C.screenshot(path=f"tests/shots/12_live_{name}_390.png")
            C.set_viewport_size({"width": 320, "height": 720})
            C.wait_for_timeout(400)
            for tab, name in [("input", "tab1"), ("statement", "tab2"), ("customers", "tab3")]:
                C.click(f'.tabbar .tb[data-tab="{tab}"]')
                C.wait_for_timeout(400)
                m = C.evaluate("() => ({sw: document.documentElement.scrollWidth, iw: window.innerWidth})")
                ok(f"라이브 {name} 320px 넘침 없음", m["sw"] <= m["iw"] + 1, m)
            ctxC.close()
        except Exception:
            traceback.print_exc()
            ok("검사 실행", False, "예외 발생")
        finally:
            # 어떤 경우에도 남은 검사 데이터는 지운다 (네트워크는 새 창에서)
            try:
                ctxD = browser.new_context()
                D = ctxD.new_page()
                D.goto(URL, wait_until="domcontentloaded")
                D.wait_for_timeout(1500)
                D.evaluate(REST_CLEAN_JS, SHOP)
                D.wait_for_timeout(800)
                left = D.evaluate(REST_JS, SHOP)
                print("   (정리 후 남은 문서)", {k: [d['id'] for d in v] for k, v in left['ids'].items()},
                      "인증문서:", bool(left.get('pinHash')))
                ctxD.close()
            except Exception:
                traceback.print_exc()
            browser.close()

    passed = sum(1 for _, c, _ in results if c)
    print(f"\n=== {passed}/{len(results)} 통과 ===")
    for n, c, d in results:
        if not c:
            print("  FAIL:", n, d)
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
