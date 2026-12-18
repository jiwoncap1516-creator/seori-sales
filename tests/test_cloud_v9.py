#!/usr/bin/env python3
"""서리놀이터 v9 — 주소 삭제·복구 클라우드 동기화 검사 (기기 두 대 · 실제 Firestore)

운영 경로(`shops/seori`)는 건드리지 않는다. index.html 을 임시 폴더로 복사하면서
매장 경로만 `shops/seori-test` 로 바꿔 두 기기(A·B)로 확인하고, 끝나면 지운다.

확인
  · A 에서 고객 카드 `🗑️ 삭제` → `shops/seori-test/addrs` 문서에 cleared:true · 빈 값으로 올라간다
  · B(다른 폰) 의 같은 고객 카드 주소도 실시간으로 빈칸이 된다 (공용 주소록 addrdb 는 그대로)
  · A 에서 `↩️ 복구` → B 화면에도 원래 주소와 ✅ 확인됨 태그가 돌아온다
  · 끝나면 `shops/seori-test` 가 비어 있다

실행:
  LD_LIBRARY_PATH=/workspace/.pwlibs/root/usr/lib/x86_64-linux-gnu:/workspace/.pwlibs/root/usr/lib \\
    python3 tests/test_cloud_v9.py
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
PORT = 8869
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


REST_JS = r"""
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
    const docs = ((await r.json()).documents || []);
    out[col] = docs.map(d => ({id: d.name.split('/').pop(), fields: d.fields || {}}));
    if (args.cleanup) for (const d of docs) {
      await fetch(base + '/' + col + '/' + d.name.split('/').pop(), {method: 'DELETE', headers: H});
    }
  }
  if (args.cleanup) {
    await fetch(base + '/config/auth', {method: 'DELETE', headers: H});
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
  try { if (sessionStorage.getItem('__seori_c9')) return; sessionStorage.setItem('__seori_c9', '1'); } catch (e) {}
  try { localStorage.clear(); } catch (e) {}
  function p2(n){ return (n < 10 ? '0' : '') + n; }
  var d = new Date();
  var T = d.getFullYear() + '-' + p2(d.getMonth() + 1) + '-' + p2(d.getDate());
  function docId(alias){
    var b = btoa(unescape(encodeURIComponent(alias)));
    return 'a' + b.replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
  }
  function nm(s){ return String(s || '').replace(/\s+/g, '').toLowerCase(); }
  function ent(no, tk, kk, price, hhmm){
    var id = 'e' + p2(no);
    localStorage.setItem('seori.entry.v1.' + id, JSON.stringify({
      id: id, no: no, date: T, tiktok: tk, kakao: kk, price: price,
      ts: T + 'T' + hhmm + ':00', updatedAt: no }));
  }
  var alias = 't:왕자';
  localStorage.setItem('seori.addr.v1.' + docId(alias), JSON.stringify({
    alias: alias, name: '왕자', phone: '010-8842-1190',
    addr: '(13561) 경기 성남시 분당구 판교역로 235 8층',
    confirmed: true, src: 'manual', updatedAt: Date.now()
  }));
  localStorage.setItem('seori.addrdb.v1.' + docId('n:왕자'), JSON.stringify({
    name: '왕자', phone: '010-8842-1190', addr: '(13561) 경기 성남시 분당구 판교역로 235 8층',
    kakao: '공주', ts: T + 'T09:00:00', updatedAt: Date.now()
  }));
  ent(41, '왕자', '공주', 5000, '03:01');
  ent(42, 'แตงโม', '', 12000, '03:02');
  /* v10 부터는 pending 인 로컬 저장만 클라우드로 올린다 — 씨앗을 아직 못 올린 로컬 저장으로 표시 */
  var pend = { entries: { e41: true, e42: true }, addrs: {}, addrdb: {} };
  pend.addrs[docId(alias)] = true;
  pend.addrdb[docId('n:왕자')] = true;
  localStorage.setItem('seori.pending.v1', JSON.stringify(pend));
})();
"""

CARD_JS = r"""(name) => {
  const cs = Array.from(document.querySelectorAll('#custList .cust'));
  const c = cs.find(x => x.querySelector('.cust-name').textContent.trim() === name);
  if (!c) return null;
  return { nameVal: (c.querySelector('[data-f="name"]') || {}).value || '',
           phoneVal: (c.querySelector('[data-f="phone"]') || {}).value || '',
           addrVal: (c.querySelector('[data-f="addr"]') || {}).value || '',
           tag: ((c.querySelector('.addr-tt .ad-tag') || {}).textContent || '').trim(),
           cleared: c.getAttribute('data-cleared'),
           undoDis: c.querySelector('[data-act="undo-addr"]').disabled,
           delDis: c.querySelector('[data-act="del-addr"]').disabled };
}"""


def card(page, name):
    return page.evaluate(CARD_JS, name)


def click_card(page, name, act):
    page.evaluate(r"""([name, act]) => {
      const cs = Array.from(document.querySelectorAll('#custList .cust'));
      const c = cs.find(x => x.querySelector('.cust-name').textContent.trim() === name);
      c.querySelector('[data-act="' + act + '"]').click();
    }""", [name, act])
    page.wait_for_timeout(300)


def goto_tab(page, name):
    page.click(f'.tabbar .tb[data-tab="{name}"]')
    page.wait_for_timeout(400)


def addrs_doc(up, alias="t:왕자"):
    """REST 결과에서 alias 가 왕자인 addrs 문서의 필드(간단히 평탄화)"""
    for d in up.get("addrs", []):
        f = d["fields"]
        a = (f.get("alias") or {}).get("stringValue", "")
        if a == alias:
            return {
                "cleared": (f.get("cleared") or {}).get("booleanValue"),
                "name": (f.get("name") or {}).get("stringValue", ""),
                "phone": (f.get("phone") or {}).get("stringValue", ""),
                "addr": (f.get("addr") or {}).get("stringValue", ""),
            }
    return None


def addrdb_ok(up):
    for d in up.get("addrdb", []):
        f = d["fields"]
        if (f.get("name") or {}).get("stringValue", "") == "왕자":
            return ((f.get("addr") or {}).get("stringValue", "") == "(13561) 경기 성남시 분당구 판교역로 235 8층"
                    and (f.get("kakao") or {}).get("stringValue", "") == "공주")
    return False


def main():
    if not alternate_key():
        print("검사용 키가 없어 건너뜁니다")
        raise SystemExit(1)
    tmp = tempfile.mkdtemp(prefix="seori_cloud_v9_")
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
            goto_tab(pa, "customers")

            B = b.new_context(viewport={"width": 390, "height": 844}, locale="ko-KR",
                              timezone_id="Asia/Seoul", service_workers="block")
            B.add_init_script(SEED)
            pb = B.new_page()
            pb.on("pageerror", lambda e: errs.append("B: " + str(e)))
            pb.goto(url + "?b=1", wait_until="load")
            unlock(pb)
            pb.wait_for_timeout(1000)
            goto_tab(pb, "customers")

            ok("A — 왕자 카드 주소 · ✅ 확인됨", (card(pa, "왕자") or {}).get("tag") == "✅ 확인됨"
               and "판교역로" in card(pa, "왕자")["addrVal"], card(pa, "왕자"))
            ok("B — 왕자 카드 주소가 실시간으로 채워진다",
               wait_until(lambda: "판교역로" in card(pb, "왕자")["addrVal"], 20000), card(pb, "왕자"))

            # A — 개별 삭제
            click_card(pa, "왕자", "del-addr")
            up = rest(pa)
            ad = addrs_doc(up)
            ok("A 삭제 → 클라우드 addrs 문서 cleared:true · 빈 값",
               ad and ad["cleared"] is True and ad["addr"] == "" and ad["phone"] == "" and ad["name"] == "", ad)
            ok("클라우드 공용 주소록(addrdb)의 왕자 주소·카톡 기억은 그대로", addrdb_ok(up), up.get("addrdb"))
            gone = wait_until(lambda: card(pb, "왕자")["addrVal"] == "" and card(pb, "왕자")["cleared"] == "1", 25000)
            ok("★ B(다른 폰) — A 가 지운 왕자 주소가 여기서도 빈칸으로 유지된다", gone, card(pb, "왕자"))
            ok("B — 지운 상태가 공용 주소록 자동 채움을 이긴다 (태그 없음 · cleared)",
               card(pb, "왕자")["tag"] == "" and card(pb, "왕자")["cleared"] == "1"
               and card(pb, "왕자")["delDis"] is True, card(pb, "왕자"))

            # A — 복구
            click_card(pa, "왕자", "undo-addr")
            up2 = rest(pa)
            ad2 = addrs_doc(up2)
            ok("A 복구 → 클라우드 addrs 문서 cleared:false · 원래 주소",
               ad2 and ad2["cleared"] is False and ad2["addr"] == "(13561) 경기 성남시 분당구 판교역로 235 8층", ad2)
            back = wait_until(lambda: card(pb, "왕자")["addrVal"] == "(13561) 경기 성남시 분당구 판교역로 235 8층"
                              and card(pb, "왕자")["tag"] == "✅ 확인됨", 25000)
            ok("★ B(다른 폰) — A 가 복구한 왕자 주소·✅ 확인됨 태그가 돌아온다", back, card(pb, "왕자"))

            after = rest(pa, cleanup=True)
            ok("끝나면 shops/seori-test 가 비어 있다",
               all(after.get("after_" + c) == 0 for c in COLS), after)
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
