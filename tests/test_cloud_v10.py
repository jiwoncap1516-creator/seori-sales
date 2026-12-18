#!/usr/bin/env python3
"""서리놀이터 v10 — 카드 삭제(숨김)·복구 클라우드 동기화 + 서버 삭제 전파 검사 (기기 두 대)

운영 경로(`shops/seori`)는 건드리지 않는다. index.html 을 임시 폴더로 복사하면서
매장 경로만 `shops/seori-test` 로 바꿔 두 기기(A·B)로 확인하고, 끝나면 지운다.

확인
  · A 에서 `🗑️ 카드 삭제` → `shops/seori-test/hiddenCards` 문서가 올라간다 (t·k·name·ids)
  · B(다른 폰) 도 같은 고객 카드가 실시간으로 숨겨진다 (배너 '방금 지운 고객' · ↩️ 카드 복구)
  · A 에서 `↩️ 카드 복구` → B 에도 카드가 돌아오고 hiddenCards 가 비워진다
  · ★ v10 동기화 수정: 서버에서 `entries·addrs·addrdb` 를 지우면, 새로 연 폰(A·B reload)의
    localStorage 에서도 사라지고 다시 Firestore 로 올라가지 않는다 (v9 재업로드 버그 회귀 검사)
  · 끝나면 `shops/seori-test` 가 비어 있다

실행:
  LD_LIBRARY_PATH=/workspace/.pwlibs/root/usr/lib/x86_64-linux-gnu:/workspace/.pwlibs/root/usr/lib \\
    python3 tests/test_cloud_v10.py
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
PORT = 8871
TEST_SHOP = "seori-test"
KEY = "AIzaSyBCHp7YWGhFD3lV7tHjDM5MMXDvDSv_nP4"
PROJECT = "dream-karrot-shop"
COLS = ["entries", "regulars", "addrs", "addrdb", "hiddenCards"]
results = []


def ok(name, cond, detail=""):
    results.append((name, bool(cond), detail))
    print(("PASS " if cond else "FAIL ") + name + (("  — " + str(detail)[:500]) if detail and not cond else ""))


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


# 씨앗: A 기기에 로컬 저장 + pending(아직 못 올린 것) — v10 부터 pending 인 로컬 문서만 업로드한다
SEED = r"""
(function(){
  try { if (sessionStorage.getItem('__seori_c10')) return; sessionStorage.setItem('__seori_c10', '1'); } catch (e) {}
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
    return id;
  }
  var kWang = docId('t:왕자'), kDB = docId('n:' + nm('왕자'));
  localStorage.setItem('seori.addr.v1.' + kWang, JSON.stringify({
    alias: 't:왕자', name: '왕자', phone: '010-8842-1190',
    addr: '(13561) 경기 성남시 분당구 판교역로 235 8층',
    confirmed: true, src: 'manual', updatedAt: Date.now()
  }));
  localStorage.setItem('seori.addrdb.v1.' + kDB, JSON.stringify({
    name: '왕자', phone: '010-8842-1190', addr: '(13561) 경기 성남시 분당구 판교역로 235 8층',
    kakao: '공주', ts: T + 'T09:00:00', updatedAt: Date.now()
  }));
  var e1 = ent(41, '왕자', '공주', 5000, '03:01');
  var e2 = ent(42, 'แตงโม', '', 12000, '03:02');
  /* 아직 클라우드로 못 올라간 로컬 저장(pending) — bootCloud 의 flushPending 이 올린다 */
  var pend = { entries: {}, addrs: {}, addrdb: {} };
  pend.entries[e1] = true; pend.entries[e2] = true;
  pend.addrs[kWang] = true; pend.addrdb[kDB] = true;
  localStorage.setItem('seori.pending.v1', JSON.stringify(pend));
})();
"""

CARDS_JS = r"""() => Array.from(document.querySelectorAll('#custList .cust')).map(c => ({
  name: c.querySelector('.cust-name').textContent.trim(),
  key: c.getAttribute('data-key')
}))"""


def names(page):
    return [c["name"] for c in page.evaluate(CARDS_JS)]


def hidden_state(page):
    return page.evaluate(r"""() => {
      const q = (s) => document.querySelector(s);
      const du = q('#custDelUndo'), cu = q('#cjCardUndo');
      const count = q('#custCount');
      return {
        duHidden: du ? du.hidden : null,
        duTxt: q('#custDelTxt') ? q('#custDelTxt').textContent.trim() : '',
        cardUndoDis: cu ? cu.disabled : null,
        cardUndoTxt: cu ? cu.textContent.replace(/\s+/g, ' ').trim() : '',
        count: count ? count.textContent.trim() : '',
        hiddenLocal: (function(){
          let n = 0;
          for (let i = 0; i < localStorage.length; i++){
            if ((localStorage.key(i) || '').indexOf('seori.hiddenCards.v1.') === 0) n++;
          }
          return n;
        })()
      };
    }""")


def local_counts(page):
    return page.evaluate(r"""() => {
      const out = { entries: 0, addrs: 0, addrdb: 0, hiddenCards: 0 };
      for (let i = 0; i < localStorage.length; i++){
        const k = localStorage.key(i) || '';
        if (k.indexOf('seori.entry.v1.') === 0) out.entries++;
        else if (k.indexOf('seori.addr.v1.') === 0) out.addrs++;
        else if (k.indexOf('seori.addrdb.v1.') === 0) out.addrdb++;
        else if (k.indexOf('seori.hiddenCards.v1.') === 0) out.hiddenCards++;
      }
      return out;
    }""")


def click_card(page, name, act):
    page.evaluate(r"""([name, act]) => {
      const cs = Array.from(document.querySelectorAll('#custList .cust'));
      const c = cs.find(x => x.querySelector('.cust-name').textContent.trim() === name);
      if (!c) throw new Error('no card ' + name);
      c.querySelector('[data-act="' + act + '"]').click();
    }""", [name, act])
    page.wait_for_timeout(350)


def goto_tab(page, name):
    page.click(f'.tabbar .tb[data-tab="{name}"]')
    page.wait_for_timeout(400)


def hidden_docs(up):
    out = []
    for d in up.get("hiddenCards", []):
        f = d["fields"]
        out.append({
            "id": d["id"],
            "t": (f.get("t") or {}).get("stringValue", ""),
            "k": (f.get("k") or {}).get("stringValue", ""),
            "name": (f.get("name") or {}).get("stringValue", ""),
            "ids": [v.get("stringValue", "") for v in ((f.get("ids") or {}).get("arrayValue") or {}).get("values", [])],
        })
    return out


def main():
    if not alternate_key():
        print("검사용 키가 없어 건너뜁니다")
        raise SystemExit(1)
    tmp = tempfile.mkdtemp(prefix="seori_cloud_v10_")
    prepare(tmp)
    srv = serve(tmp)
    url = f"http://127.0.0.1:{PORT}/index.html"
    errs = []
    try:
        with sync_playwright() as p:
            b = p.chromium.launch()
            # 먼저 seori-test 비우기 — 씨앗 없는 임시 페이지에서 (씨앗이 먼저 올라가 지워지는 일 방지)
            P0 = b.new_context(viewport={"width": 390, "height": 844}, locale="ko-KR",
                               timezone_id="Asia/Seoul", service_workers="block")
            p0 = P0.new_page()
            p0.goto(url, wait_until="load")
            p0.wait_for_timeout(800)
            rest(p0, cleanup=True)
            P0.close()

            A = b.new_context(viewport={"width": 390, "height": 844}, locale="ko-KR",
                              timezone_id="Asia/Seoul", service_workers="block")
            A.add_init_script(SEED)
            pa = A.new_page()
            pa.on("pageerror", lambda e: errs.append("A: " + str(e)))
            pa.goto(url, wait_until="load")
            unlock(pa)
            pa.wait_for_timeout(2500)
            goto_tab(pa, "customers")

            ok("A — 씨앗 왕자·แตงโม 카드가 뜬다", wait_until(lambda: sorted(names(pa)) == sorted(["왕자", "แตงโม"]), 15000), names(pa))
            up0 = rest(pa)
            ok("A — pending 으로 표시한 로컬 저장이 클라우드로 올라간다 (entries 2 · addrs 1 · addrdb 1)",
               len(up0.get("entries", [])) == 2 and len(up0.get("addrs", [])) == 1
               and len(up0.get("addrdb", [])) == 1, {k: len(v) for k, v in up0.items()})
            wait_until(lambda: pa.evaluate(
                "() => { try { const p = JSON.parse(localStorage.getItem('seori.pending.v1') || '{}'); return Object.keys(p.entries || {}).length === 0 && Object.keys(p.addrs || {}).length === 0 && Object.keys(p.addrdb || {}).length === 0; } catch (e) { return false; } }"), 15000)

            # B — 다른 폰 (localStorage 비어 있음 · 클라우드에서 받는다)
            B = b.new_context(viewport={"width": 390, "height": 844}, locale="ko-KR",
                              timezone_id="Asia/Seoul", service_workers="block")
            pb = B.new_page()
            pb.on("pageerror", lambda e: errs.append("B: " + str(e)))
            pb.goto(url, wait_until="load")
            unlock(pb)
            pb.wait_for_timeout(1200)
            goto_tab(pb, "customers")
            ok("B(새 폰) — 클라우드에서 왕자·แตงโม 카드를 받는다",
               wait_until(lambda: sorted(names(pb)) == sorted(["왕자", "แตงโม"]), 20000), names(pb))

            # ── 1) A 에서 카드 삭제 → 클라우드 hiddenCards + B 실시간 반영 ──
            click_card(pa, "왕자", "del-card")
            ok("A — 왕자 카드 숨김 (목록 แตงโม만)", wait_until(lambda: names(pa) == ["แตงโม"], 8000), names(pa))
            up1 = rest(pa)
            hd = hidden_docs(up1)
            ok("★ A 삭제 → 클라우드 shops/seori-test/hiddenCards 문서 1건 (왕자 · ids 1개)",
               len(hd) == 1 and hd[0]["name"] == "왕자" and hd[0]["t"] == "왕자"
               and hd[0]["k"] == "공주" and hd[0]["ids"] == ["e41"], hd)
            ok("hiddenCards 에도 판매(entries 2)·주소(addrs 1)·주소록(addrdb 1)은 그대로",
               len(up1.get("entries", [])) == 2 and len(up1.get("addrs", [])) == 1
               and len(up1.get("addrdb", [])) == 1, {k: len(v) for k, v in up1.items()})
            gone = wait_until(lambda: names(pb) == ["แตงโม"], 25000)
            hb = hidden_state(pb)
            ok("★ B(다른 폰) — A 가 지운 왕자 카드가 실시간으로 사라진다 · 배너 '방금 지운 고객: 왕자'",
               gone and hb["duHidden"] is False and hb["duTxt"] == "방금 지운 고객: 왕자"
               and hb["cardUndoDis"] is False and "카드 복구 (1명)" in hb["cardUndoTxt"], (names(pb), hb))

            # B 새로고침 — hiddenCards 가 이 기기에도 남아 유지된다
            pb.reload(wait_until="load")
            unlock(pb)
            pb.wait_for_timeout(1500)
            goto_tab(pb, "customers")
            ok("B — 새로고침 후에도 왕자 카드 숨김 유지 (hiddenCards 로컬 저장)",
               wait_until(lambda: names(pb) == ["แตงโม"], 15000)
               and hidden_state(pb)["hiddenLocal"] == 1, hidden_state(pb))

            # ── 2) A 복구 → 클라우드 hiddenCards 삭제 → B 카드 돌아옴 ─────────
            pa.click("#cjCardUndo")
            pa.wait_for_timeout(400)
            ok("A — ↩️ 카드 복구 → 왕자 카드 복귀", wait_until(lambda: sorted(names(pa)) == sorted(["왕자", "แตงโม"]), 8000), names(pa))
            ok("A 복구 → 클라우드 hiddenCards 0건",
               wait_until(lambda: len(rest(pa).get("hiddenCards", [])) == 0, 15000), rest(pa).get("hiddenCards"))
            back = wait_until(lambda: sorted(names(pb)) == sorted(["왕자", "แตงโม"]), 25000)
            ok("★ B(다른 폰) — A 복구로 왕자 카드가 돌아오고 배너가 사라진다",
               back and hidden_state(pb)["duHidden"] is True and hidden_state(pb)["hiddenLocal"] == 0,
               (names(pb), hidden_state(pb)))

            # ── 3) ★ 동기화 수정 — 서버에서 지운 문서를 새로 연 폰이 되살리지 않는다 ──
            def pending_empty(page):
                return page.evaluate("() => { try { const p = JSON.parse(localStorage.getItem('seori.pending.v1') || '{}'); return ['entries','addrs','addrdb','hiddenCards'].every(k => Object.keys(p[k] || {}).length === 0); } catch (e) { return false; } }")
            wait_until(lambda: pending_empty(pa) and pending_empty(pb), 15000)
            lc_a = local_counts(pa)
            lc_b = local_counts(pb)
            ok("전제 — A·B 모두 로컬에 entries 2 · addrs 1 · addrdb 1 보유",
               lc_a["entries"] == 2 and lc_a["addrs"] == 1 and lc_a["addrdb"] == 1
               and lc_b["entries"] == 2 and lc_b["addrs"] == 1 and lc_b["addrdb"] == 1, (lc_a, lc_b))

            after_del = rest(pa, cleanup=True)    # 서버에서 entries·addrs·addrdb·hiddenCards 삭제 (초기화와 같은 상황)
            ok("서버에서 지운 직후 — seori-test 전부 0건",
               all(after_del.get("after_" + c) == 0 for c in COLS),
               {c: after_del.get("after_" + c) for c in COLS})

            # A 를 새로 연다 (v9 였다면 이 순간 로컬 문서를 다시 올렸을 상황)
            pa.reload(wait_until="load")
            unlock(pa)
            pa.wait_for_timeout(1200)
            goto_tab(pa, "customers")
            ok("★ A 새로고침 — 서버에서 지운 entries·addrs·addrdb 가 로컬에서도 사라진다 (고객분류표 0명)",
               wait_until(lambda: names(pa) == [] and local_counts(pa)["entries"] == 0
                          and local_counts(pa)["addrs"] == 0 and local_counts(pa)["addrdb"] == 0, 20000),
               (names(pa), local_counts(pa)))
            pa.wait_for_timeout(1800)
            after_reload_a = rest(pa)
            ok("★ A 새로고침 뒤 — Firestore 가 다시 채워지지 않는다 (entries·addrs·addrdb 0건 유지)",
               all(len(after_reload_a.get(c, [])) == 0 for c in COLS),
               {c: len(after_reload_a.get(c, [])) for c in COLS})

            # B 도 새로고침 — 같은 결과
            pb.reload(wait_until="load")
            unlock(pb)
            pb.wait_for_timeout(1200)
            goto_tab(pb, "customers")
            ok("★ B 새로고침 — 로컬 entries·addrs·addrdb 0 · 고객분류표 0명 · 재업로드 없음",
               wait_until(lambda: names(pb) == [] and local_counts(pb)["entries"] == 0
                          and local_counts(pb)["addrs"] == 0 and local_counts(pb)["addrdb"] == 0, 20000)
               and all(len(rest(pb).get(c, [])) == 0 for c in COLS),
               (names(pb), local_counts(pb), {c: len(rest(pb).get(c, [])) for c in COLS}))

            final = rest(pa, cleanup=True)
            ok("끝나면 shops/seori-test 가 비어 있다",
               all(final.get("after_" + c) == 0 for c in COLS), {c: final.get("after_" + c) for c in COLS})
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
