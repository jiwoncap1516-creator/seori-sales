#!/usr/bin/env python3
"""서리놀이터 v7 — 📊 매출(저장 목록) 클라우드 동기화 검사 (기기 두 대 · 실제 Firestore)

운영 경로(`shops/seori`)는 건드리지 않는다. index.html 을 임시 폴더로 복사하면서
매장 경로만 `shops/seori-test` 로 바꿔 두 기기(A·B)로 확인하고, 끝나면 지운다.

확인
  · A 에서 [💾 저장 후 초기화] → `shops/seori-test/config/dayclose` 의 `recs`(맵)에 회차가 올라간다
  · B 화면 📊 매출 탭에 그 회차가 실시간으로 보인다 (listUpdatedAt 최신 쪽을 따른다)
  · A 에서 개별 🗑️ → B 에서도 사라진다 · A 에서 ↩️ 복구 → B 에도 되살아난다
  · 끝나면 `shops/seori-test` 가 비어 있다

실행:
  LD_LIBRARY_PATH=/workspace/.pwlibs/root/usr/lib/x86_64-linux-gnu:/workspace/.pwlibs/root/usr/lib \\
    python3 tests/test_cloud_v7.py
"""
import functools
import http.server
import os
import re
import shutil
import sys
import tempfile
import threading
import time

from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from altkey import alternate_key as alt_key  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PORT = 8866
TEST_SHOP = "seori-test"
KEY = "AIzaSyBCHp7YWGhFD3lV7tHjDM5MMXDvDSv_nP4"
PROJECT = "dream-karrot-shop"
COLS = ["entries", "regulars", "addrs", "addrdb"]
results = []


def ok(name, cond, detail=""):
    results.append((name, bool(cond), detail))
    print(("PASS " if cond else "FAIL ") + name + (("  — " + str(detail)[:400]) if detail and not cond else ""))


def alternate_key():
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


REST_JS = """
async (args) => {
  const KEY = '%(key)s';
  const base = 'https://firestore.googleapis.com/v1/projects/%(project)s/databases/(default)/documents/shops/' + args.shop;
  const su = await fetch('https://identitytoolkit.googleapis.com/v1/accounts:signUp?key=' + KEY,
    {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({returnSecureToken: true})});
  const tok = (await su.json()).idToken;
  const H = {Authorization: 'Bearer ' + tok};
  const out = {};
  const cfg = await fetch(base + '/config/dayclose', {headers: H});
  out.dayclose = cfg.status === 200 ? (await cfg.json()).fields || {} : null;
  for (const col of args.cols) {
    const r = await fetch(base + '/' + col + '?pageSize=300', {headers: H});
    const docs = ((await r.json()).documents || []);
    if (args.cleanup) for (const d of docs) {
      await fetch(base + '/' + col + '/' + d.name.split('/').pop(), {method: 'DELETE', headers: H});
    }
    out['n_' + col] = docs.length;
  }
  if (args.cleanup) {
    const auth = await fetch(base + '/config/auth', {headers: H});
    if (auth.status === 200) await fetch(base + '/config/auth', {method: 'DELETE', headers: H});
    await fetch(base + '/config/dayclose', {method: 'DELETE', headers: H});
    const c2 = await fetch(base + '/config/dayclose', {headers: H});
    out.daycloseAfter = c2.status === 200;
    for (const col of args.cols) {
      const r2 = await fetch(base + '/' + col + '?pageSize=1', {headers: H});
      out['after_' + col] = ((await r2.json()).documents || []).length;
    }
  }
  return out;
}
""" % {"key": alternate_key() or KEY, "project": PROJECT}


def rest(page, cleanup=False):
    return page.evaluate(REST_JS, {"shop": TEST_SHOP, "cols": COLS, "cleanup": cleanup})


def unlock(page, pin="1515"):
    page.wait_for_timeout(1500)
    if page.evaluate("() => !document.querySelector('#pinGate') || document.querySelector('#pinGate').hidden"):
        return
    for d in pin:
        page.click(f'#keypad .key[data-k="{d}"]')
    page.click("#pinOk")
    page.wait_for_function("() => document.querySelector('#pinGate').hidden", timeout=20000)
    page.wait_for_timeout(300)


def wait_until(fn, timeout=25000, step=300):
    end = time.time() + timeout / 1000
    while time.time() < end:
        try:
            if fn():
                return True
        except Exception:
            pass
        time.sleep(step / 1000)
    return False


SEED = r"""
(function(){
  try { if (sessionStorage.getItem('__seori_c7')) return; sessionStorage.setItem('__seori_c7', '1'); } catch (e) {}
  try { localStorage.clear(); } catch (e) {}
  function p2(n){ return (n < 10 ? '0' : '') + n; }
  var d = new Date();
  var T = d.getFullYear() + '-' + p2(d.getMonth() + 1) + '-' + p2(d.getDate());
  function ent(no, tk, kk, price, hhmm){
    var id = 'e' + p2(no);
    localStorage.setItem('seori.entry.v1.' + id, JSON.stringify({
      id: id, no: no, date: T, tiktok: tk, kakao: kk, price: price,
      ts: T + 'T' + hhmm + ':00', updatedAt: no }));
  }
  ent(21, '왕자', '공주', 5000, '02:01');
  ent(22, 'แตงโม', '', 12000, '02:02');
  ent(23, '남탄', '남탄k', 8000, '02:03');
  /* v10 부터는 pending 인 로컬 저장만 클라우드로 올린다 */
  localStorage.setItem('seori.pending.v1', JSON.stringify({ entries: { e21: true, e22: true, e23: true } }));
})();
"""


def dc(page):
    return page.evaluate("""() => ({
      meta: document.querySelector('#dcMeta').textContent,
      total: document.querySelector('#dcTotal').textContent,
      rows: document.querySelectorAll('#dcList .dcrow').length,
      restDis: document.querySelector('#btnDcRestore').disabled
    })""")


def main():
    if not alternate_key():
        print("검사용 키가 없어 건너뜁니다 (API-KEY 문서 또는 DREAM_SERVER_KEY)")
        raise SystemExit(1)
    tmp = tempfile.mkdtemp(prefix="seori_cloud_v7_")
    prepare(tmp)
    srv = serve(tmp)
    url = f"http://127.0.0.1:{PORT}/index.html"
    errs = []
    try:
        with sync_playwright() as p:
            b = p.chromium.launch()
            A = b.new_context(viewport={"width": 390, "height": 844}, locale="ko-KR",
                              timezone_id="Asia/Seoul", service_workers="block")
            A.add_init_script(SEED)
            pa = A.new_page()
            pa.on("pageerror", lambda e: errs.append("A: " + str(e)))
            pa.goto(url, wait_until="load")
            unlock(pa)
            pa.wait_for_timeout(2500)

            before = rest(pa)
            ok("검사 구역(shops/seori-test)에 지난 마감 문서가 남아 있지 않다",
               before["dayclose"] is None, {"dayclose": before["dayclose"]})

            # A — 저장 후 초기화
            pa.click("#btnCloseSave")
            pa.wait_for_timeout(200)
            pa.click("#btnCloseSaveYes")
            pa.wait_for_timeout(400)
            ok("A — 저장 후 초기화로 오늘 0건 · 매출 목록 1회차",
               pa.text_content("#todayCount").strip() == "0건"
               and len(pa.evaluate("() => JSON.parse(localStorage.getItem('seori.dayclose.v1.recs') || '[]')")) == 1, "")

            up_a = rest(pa)
            fields = up_a["dayclose"] or {}
            recs = (fields.get("recs") or {}).get("mapValue", {}).get("fields", {})
            ok("클라우드 config/dayclose 에 recs 맵으로 회차가 올라갔다 (3건 · 25,000원)",
               len(recs) == 1 and any(
                   (v.get("mapValue", {}).get("fields", {}).get("total", {}) or {}).get("integerValue") == "25000"
                   and (v.get("mapValue", {}).get("fields", {}).get("count", {}) or {}).get("integerValue") == "3"
                   for v in recs.values()), fields)
            ok("클라우드 문서에 listUpdatedAt 이 있다",
               bool((fields.get("listUpdatedAt") or {}).get("integerValue")), fields)

            # B — 새 기기에서 실시간으로 보인다
            B = b.new_context(viewport={"width": 390, "height": 844}, locale="ko-KR",
                              timezone_id="Asia/Seoul", service_workers="block")
            pb = B.new_page()
            pb.on("pageerror", lambda e: errs.append("B: " + str(e)))
            pb.goto(url + "?b=1", wait_until="load")
            unlock(pb)
            pb.wait_for_timeout(1500)
            pb.click(".tabbar .tb[data-tab='sales']")
            seen = wait_until(lambda: dc(pb)["rows"] == 1, 25000)
            db_state = dc(pb)
            ok("B(다른 폰) — A 가 저장한 1회차가 매출 탭에 실시간으로 보인다",
               seen and db_state["meta"] == "1회 · 3건" and db_state["total"] == "25,000원", db_state)

            # A — 개별 삭제 → B 에서도 사라진다
            pa.click(".tabbar .tb[data-tab='sales']")
            pa.wait_for_timeout(250)
            pa.evaluate("() => document.querySelector('#dcList .dcrow .dcdel').click()")
            pa.wait_for_timeout(2000)
            gone = wait_until(lambda: dc(pb)["rows"] == 0, 25000)
            ok("A 에서 🗑️ 삭제 → B 화면에서도 사라진다", gone, dc(pb))
            ok("B — 삭제 뒤에도 [↩️ 복구] 가 살아 있다 (복구 여지 남김)", not dc(pb)["restDis"], dc(pb))

            # B — 복구 → A 에도 되살아난다
            pb.click("#btnDcRestore")
            pb.wait_for_timeout(2000)
            back = wait_until(lambda: dc(pa)["rows"] == 1, 25000)
            ok("B 에서 ↩️ 복구 → A 화면에도 회차가 되살아난다",
               back and dc(pa)["total"] == "25,000원", dc(pa))

            # 정리
            after = rest(pa, cleanup=True)
            ok("끝나면 shops/seori-test 가 비어 있다 (dayclose · 컬렉션)",
               after.get("daycloseAfter") is False and all(after.get("after_" + c) == 0 for c in COLS), after)
            ok("콘솔(pageerror) 0", not errs, errs[:4])
            A.close(); B.close(); b.close()
    finally:
        srv.shutdown()
        shutil.rmtree(tmp, ignore_errors=True)

    bad = [r for r in results if not r[1]]
    print(f"\n=== {len(results) - len(bad)}/{len(results)} 통과 ===")
    if bad:
        print("실패:", [b[0] for b in bad])
        raise SystemExit(1)


if __name__ == "__main__":
    main()
