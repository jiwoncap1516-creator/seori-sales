#!/usr/bin/env python3
"""서리놀이터 v8 — 단골 숨김(초기화) 클라우드 동기화 검사 (기기 두 대 · 실제 Firestore)

운영 경로(`shops/seori`)는 건드리지 않는다. index.html 을 임시 폴더로 복사하면서
매장 경로만 `shops/seori-test` 로 바꿔 두 기기(A·B)로 확인하고, 끝나면 지운다.

확인
  · A 에서 단골 `초기화` → `shops/seori-test/config/reghidden` 의 keys(맵)에 지운 단골이 올라간다
  · B(다른 폰) 화면의 단골 칩도 0개가 된다 (실시간 · hiddenUpdatedAt 최신 쪽을 따른다)
  · A 에서 그 손님을 다시 `＋ 단골 추가` → B 에도 다시 단골로 뜬다 (숨김 해제)
  · 판매 내역(entries)은 두 기기 모두 그대로
  · 끝나면 `shops/seori-test` 가 비어 있다

실행:
  LD_LIBRARY_PATH=/workspace/.pwlibs/root/usr/lib/x86_64-linux-gnu:/workspace/.pwlibs/root/usr/lib \\
    python3 tests/test_cloud_v8.py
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
PORT = 8867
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
  const cfg = await fetch(base + '/config/reghidden', {headers: H});
  out.reghidden = cfg.status === 200 ? (await cfg.json()).fields || {} : null;
  for (const col of args.cols) {
    const r = await fetch(base + '/' + col + '?pageSize=300', {headers: H});
    const docs = ((await r.json()).documents || []);
    if (args.cleanup) for (const d of docs) {
      await fetch(base + '/' + col + '/' + d.name.split('/').pop(), {method: 'DELETE', headers: H});
    }
    out['n_' + col] = docs.length;
  }
  if (args.cleanup) {
    for (const c of ['auth', 'reghidden', 'dayclose']) {
      await fetch(base + '/config/' + c, {method: 'DELETE', headers: H});
    }
    const c2 = await fetch(base + '/config/reghidden', {headers: H});
    out.reghiddenAfter = c2.status === 200;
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
  try { if (sessionStorage.getItem('__seori_c8')) return; sessionStorage.setItem('__seori_c8', '1'); } catch (e) {}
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
  function reg(id, tk, kk){
    localStorage.setItem('seori.regular.v1.' + id, JSON.stringify({
      id: id, tiktok: tk, kakao: kk, ts: T + 'T09:00:00', updatedAt: 1 }));
  }
  ent(31, '왕자', '공주', 5000, '03:01');
  ent(32, 'แตงโม', '', 12000, '03:02');
  ent(33, '남탄', '남탄k', 8000, '03:03');
  reg('r1', '왕자', '공주');
  reg('r2', '남탄', '남탄k');
  reg('r3', '아이', '아이k');
  /* v10 부터는 pending 인 로컬 저장만 클라우드로 올린다 */
  localStorage.setItem('seori.pending.v1', JSON.stringify({
    entries: { e31: true, e32: true, e33: true }, regulars: { r1: true, r2: true, r3: true }
  }));
})();
"""


def chips_of(page):
    return page.evaluate("""() => Array.from(document.querySelectorAll('#regChips .chip .nm')).map(e => e.textContent.trim())""")


def main():
    if not alternate_key():
        print("검사용 키가 없어 건너뜁니다 (API-KEY 문서 또는 DREAM_SERVER_KEY)")
        raise SystemExit(1)
    tmp = tempfile.mkdtemp(prefix="seori_cloud_v8_")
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
            ok("검사 구역(shops/seori-test)에 지난 숨김 문서가 남아 있지 않다",
               before["reghidden"] is None, {"reghidden": before["reghidden"]})
            ok("A — 단골 칩 4명 (왕자 · แตงโม · 남탄 · 아이)", len(chips_of(pa)) == 4, chips_of(pa))

            # A — 단골 초기화
            pa.click("#btnRegReset")
            pa.wait_for_timeout(400)
            ok("A — 초기화로 단골 칩 0개 · 오늘 판매 3건 그대로",
               chips_of(pa) == [] and pa.text_content("#todayCount").strip() == "3건",
               (chips_of(pa), pa.text_content("#todayCount")))

            up = rest(pa)
            fields = up["reghidden"] or {}
            keys = (fields.get("keys") or {}).get("mapValue", {}).get("fields", {})
            ok("클라우드 config/reghidden 에 keys 맵으로 4명이 올라갔다", len(keys) == 4, fields)
            ok("클라우드 문서에 hiddenUpdatedAt 이 있다",
               bool((fields.get("hiddenUpdatedAt") or {}).get("integerValue")), fields)

            # B — 새 기기에서도 단골 칩이 비워진다
            B = b.new_context(viewport={"width": 390, "height": 844}, locale="ko-KR",
                              timezone_id="Asia/Seoul", service_workers="block")
            B.add_init_script(SEED)
            pb = B.new_page()
            pb.on("pageerror", lambda e: errs.append("B: " + str(e)))
            pb.goto(url + "?b=1", wait_until="load")
            unlock(pb)
            pb.wait_for_timeout(1500)
            gone = wait_until(lambda: chips_of(pb) == [], 25000)
            ok("B(다른 폰) — A 가 비운 단골이 여기서도 0개로 보인다", gone, chips_of(pb))
            ok("B — 판매 내역 3건은 그대로", pb.text_content("#todayCount").strip() == "3건",
               pb.text_content("#todayCount"))

            # A — 그 손님을 다시 ＋ 단골 추가 → 숨김 해제가 B 에도 반영
            pa.click("#btnAddReg")
            pa.wait_for_timeout(250)
            pa.fill("#regTikTok", "아이")
            pa.fill("#regKakao", "아이k")
            pa.click("#btnRegSave")
            pa.wait_for_timeout(2500)
            back = wait_until(lambda: chips_of(pb) == ["아이"], 25000)
            ok("A 에서 다시 ＋ 단골 추가 → B 화면에도 '아이' 가 다시 단골로 뜬다", back, chips_of(pb))
            ok("B — 단골이 다시 뜨면 초기화 버튼도 같이 살아난다 (v8 칩 기준 상태 맞춤)",
               not pb.evaluate("() => document.querySelector('#btnRegReset').disabled"),
               pb.evaluate("() => document.querySelector('#btnRegReset').title"))
            ok("A 화면도 '아이' 한 명만 단골로 남는다", chips_of(pa) == ["아이"], chips_of(pa))

            # 정리
            after = rest(pa, cleanup=True)
            ok("끝나면 shops/seori-test 가 비어 있다 (reghidden · 컬렉션)",
               after.get("reghiddenAfter") is False and all(after.get("after_" + c) == 0 for c in COLS), after)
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
