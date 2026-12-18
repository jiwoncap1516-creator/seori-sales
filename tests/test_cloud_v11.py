#!/usr/bin/env python3
"""서리놀이터 v11 — 클라우드 동기화 검사 (기기 두 대 · shops/seori-test 만 사용)

운영 경로(`shops/seori`)는 절대 건드리지 않는다. index.html 을 임시 폴더로 복사하면서
매장 경로만 `shops/seori-test` 로 바꿔 두 기기(A·B)로 확인하고, 끝나면 지운다.

확인
  · A pending 업로드 → entries 2 · addrdb 1 → B(새 폰) 가 왕자(✓ 주소 연결됨)·แตงโม 카드를 받는다
  · ★ v11 💾 보관: A `💾 보관` → `shops/seori-test/archives` 문서 · B 실시간 보관됨 · B 새로고침 유지
                  → A 📂 보관함 `꺼내기` → archives 0 → B 카드 복귀
  · 🗑️ 삭제: A `🗑️ 삭제` → hiddenCards 문서 · B 카드 숨김 · A ↩️ 복구 → B 카드 복귀
  · ★ v11 안전장치 (#24884 · #24949) — 서버가 비어도(또는 빈 새 기기가 열려도)
       · 서버에서 entries 를 모두 지운 뒤 새로고침해도 이 기기의 entries 는 동기화로 지워지지 않는다
       · 빈 로컬(새 기기)이 서버 entries 를 지우거나 다시 채우지 않는다
  · ★ 사용자가 직접 `초기화` → 안전 확인 창 → 확인을 누른 그때만 서버 entries 가 지워진다
  · 끝나면 `shops/seori-test` 가 비어 있다

실행:
  LD_LIBRARY_PATH=/workspace/.pwlibs/root/usr/lib/x86_64-linux-gnu:/workspace/.pwlibs/root/usr/lib \\
    python3 tests/test_cloud_v11.py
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
PORT = 8872
TEST_SHOP = "seori-test"
KEY = "AIzaSyBCHp7YWGhFD3lV7tHjDM5MMXDvDSv_nP4"
PROJECT = "dream-karrot-shop"
COLS = ["entries", "regulars", "addrs", "addrdb", "hiddenCards", "archives"]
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
    assert TEST_SHOP in html and "var SHOP = ['shops', 'seori'];" not in html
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


# 씨앗: A 기기에 로컬 저장 + pending(아직 못 올린 것) — pending 인 로컬 문서만 업로드한다
SEED = r"""
(function(){
  try { if (sessionStorage.getItem('__seori_c11')) return; sessionStorage.setItem('__seori_c11', '1'); } catch (e) {}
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
  var kDB = docId('n:' + nm('왕자'));
  localStorage.setItem('seori.addrdb.v1.' + kDB, JSON.stringify({
    name: '왕자', phone: '010-8842-1190', addr: '(13561) 경기 성남시 분당구 판교역로 235 8층',
    kakao: '공주', ts: T + 'T09:00:00', updatedAt: Date.now()
  }));
  var e1 = ent(41, '왕자', '공주', 5000, '03:01');
  var e2 = ent(42, 'แตงโม', '', 12000, '03:02');
  var pend = { entries: {}, addrs: {}, addrdb: {} };
  pend.entries[e1] = true; pend.entries[e2] = true; pend.addrdb[kDB] = true;
  localStorage.setItem('seori.pending.v1', JSON.stringify(pend));
})();
"""

CARDS_JS = r"""() => Array.from(document.querySelectorAll('#custList .cust')).map(c => ({
  name: c.querySelector('.cust-name').textContent.trim(),
  key: c.getAttribute('data-key'),
  linked: c.getAttribute('data-linked'),
  badge: c.querySelector('.linkbadge') ? c.querySelector('.linkbadge').textContent.trim() : '',
  badgeCls: c.querySelector('.linkbadge') ? c.querySelector('.linkbadge').className : ''
}))"""


def cards(page):
    return page.evaluate(CARDS_JS)


def names(page):
    return [c["name"] for c in cards(page)]


def local_counts(page):
    return page.evaluate(r"""() => {
      const out = { entries: 0, regulars: 0, addrs: 0, addrdb: 0, hiddenCards: 0, archives: 0 };
      for (let i = 0; i < localStorage.length; i++){
        const k = localStorage.key(i) || '';
        if (k.indexOf('seori.entry.v1.') === 0) out.entries++;
        else if (k.indexOf('seori.regular.v1.') === 0) out.regulars++;
        else if (k.indexOf('seori.addr.v1.') === 0) out.addrs++;
        else if (k.indexOf('seori.addrdb.v1.') === 0) out.addrdb++;
        else if (k.indexOf('seori.hiddenCards.v1.') === 0) out.hiddenCards++;
        else if (k.indexOf('seori.archives.v1.') === 0) out.archives++;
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


def bar_state(page):
    return page.evaluate(r"""() => {
      const q = (s) => document.querySelector(s);
      const txt = (el) => el ? el.textContent.replace(/\s+/g, ' ').trim() : '';
      return {
        undoDis: q('#cjCardUndo').disabled,
        arcBadge: q('#arcCount') ? q('#arcCount').textContent.trim() : '',
        arcBadgeHidden: q('#arcCount') ? q('#arcCount').hidden : null,
        count: txt(q('#custCount'))
      };
    }""")


def docs_summary(up):
    return {k: len(v) for k, v in up.items()}


def main():
    if not alternate_key():
        print("검사용 키가 없어 건너뜁니다")
        raise SystemExit(1)
    tmp = tempfile.mkdtemp(prefix="seori_cloud_v11_")
    prepare(tmp)
    srv = serve(tmp)
    url = f"http://127.0.0.1:{PORT}/index.html"
    errs = []
    try:
        with sync_playwright() as p:
            b = p.chromium.launch()
            # 먼저 seori-test 비우기 — 빈 임시 페이지에서 (ensureAuthDoc 이 seori-test 에 auth 를 만들 수 있음)
            P0 = b.new_context(viewport={"width": 390, "height": 844}, locale="ko-KR",
                               timezone_id="Asia/Seoul", service_workers="block")
            p0 = P0.new_page()
            p0.goto(url, wait_until="load")
            p0.wait_for_timeout(900)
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

            ok("A — 씨앗 왕자·แตง모 카드가 뜬다",
               wait_until(lambda: sorted(names(pa)) == sorted(["왕자", "แตงโม"]), 15000), names(pa))
            up0 = rest(pa)
            ok("A — pending 으로 표시한 로컬 저장이 클라우드로 올라간다 (entries 2 · addrdb 1)",
               len(up0.get("entries", [])) == 2 and len(up0.get("addrdb", [])) == 1,
               docs_summary(up0))
            wait_until(lambda: pa.evaluate(
                "() => { try { const p = JSON.parse(localStorage.getItem('seori.pending.v1') || '{}'); return Object.keys(p.entries || {}).length === 0 && Object.keys(p.addrdb || {}).length === 0; } catch (e) { return false; } }"), 15000)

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
            cb = {c["name"]: c for c in cards(pb)}
            ok("B — 왕자 카드는 📒 주소록 주소로 '✓ 주소 연결됨' (주소록 공유)",
               cb["왕자"]["badge"] == "✓ 주소 연결됨" and cb["왕자"]["linked"] == "1"
               and cb["แตงโม"]["badge"] == "주소록 미등록", cb)

            # ── 1) A 에서 💾 보관 → 클라우드 archives + B 실시간 반영 ────────────
            click_card(pa, "왕자", "keep-card")
            ok("A — 💾 보관 → 왕자 카드가 목록에서 빠짐 (แตงโม만)",
               wait_until(lambda: names(pa) == ["แตงโม"], 8000), names(pa))
            up1 = rest(pa)
            ar = up1.get("archives", [])
            ok("★ A 보관 → 클라우드 shops/seori-test/archives 문서 1건 (왕자 · ids [e41])",
               len(ar) == 1 and (ar[0]["fields"].get("name") or {}).get("stringValue") == "왕자"
               and (ar[0]["fields"].get("t") or {}).get("stringValue") == "왕자"
               and (ar[0]["fields"].get("k") or {}).get("stringValue") == "공주"
               and [v.get("stringValue") for v in ((ar[0]["fields"].get("ids") or {}).get("arrayValue") or {}).get("values", [])] == ["e41"],
               ar)
            ok("archives 에도 판매(entries 2)·주소록(addrdb 1)은 그대로",
               len(up1.get("entries", [])) == 2 and len(up1.get("addrdb", [])) == 1, docs_summary(up1))
            gone = wait_until(lambda: names(pb) == ["แตงโม"], 25000)
            ok("★ B(다른 폰) — A 가 보관한 왕자 카드가 실시간으로 사라진다 · 보관함 배지 1",
               gone and bar_state(pb)["arcBadge"] == "1" and bar_state(pb)["arcBadgeHidden"] is False,
               (names(pb), bar_state(pb)))
            pb.reload(wait_until="load")
            unlock(pb)
            pb.wait_for_timeout(1500)
            goto_tab(pb, "customers")
            ok("B — 새로고침 후에도 왕자 카드 보관 유지 (archives 로컬 1)",
               wait_until(lambda: names(pb) == ["แตงโม"], 15000) and local_counts(pb)["archives"] == 1,
               (names(pb), local_counts(pb)))

            # A 보관함 → 꺼내기 → archives 0 → B 카드 복귀
            pa.click("#cjArchive")
            pa.wait_for_timeout(350)
            arc_txt = pa.evaluate("""() => Array.from(document.querySelectorAll('#arcList .arc-item')).map(x => x.textContent.replace(/\\s+/g, ' ').trim())""")
            ok("A 📂 보관함에 '왕자 총 구매 1건 · 5,000원' + 꺼내기",
               len(arc_txt) == 1 and "왕자" in arc_txt[0] and "꺼내기" in arc_txt[0], arc_txt)
            pa.click("#arcList .arc-back")
            pa.wait_for_timeout(450)
            ok("A — 꺼내기 → 왕자 카드 복귀 · 클라우드 archives 0건",
               wait_until(lambda: sorted(names(pa)) == sorted(["왕자", "แตงโม"]), 8000)
               and wait_until(lambda: len(rest(pa).get("archives", [])) == 0, 15000),
               (names(pa), docs_summary(rest(pa))))
            back = wait_until(lambda: sorted(names(pb)) == sorted(["왕자", "แตงโม"]), 25000)
            ok("★ B(다른 폰) — A 꺼내기로 왕자 카드가 돌아오고 보관함 배지가 사라진다",
               back and bar_state(pb)["arcBadgeHidden"] is True, (names(pb), bar_state(pb)))
            pa.click("#arcSheetX")
            pa.wait_for_timeout(200)

            # ── 2) 🗑️ 삭제 · ↩️ 복구 (hiddenCards 공유) ──────────────────────────
            click_card(pa, "แตงโม", "del-card")
            ok("A — 🗑️ 삭제 → 폼·서버 hiddenCards 1건 · B 카드 숨김",
               wait_until(lambda: names(pa) == ["왕자"], 8000)
               and wait_until(lambda: len(rest(pa).get("hiddenCards", [])) == 1, 15000)
               and wait_until(lambda: names(pb) == ["왕자"], 25000),
               (names(pa), names(pb), docs_summary(rest(pa))))
            pa.click("#cjCardUndo")
            pa.wait_for_timeout(450)
            ok("A — ↩️ 복구 → แตงโม 카드 복귀 · hiddenCards 0 · B 복귀",
               wait_until(lambda: sorted(names(pa)) == sorted(["왕자", "แตงโม"]), 8000)
               and wait_until(lambda: len(rest(pa).get("hiddenCards", [])) == 0, 15000)
               and wait_until(lambda: sorted(names(pb)) == sorted(["왕자", "แตงโม"]), 25000),
               (names(pa), names(pb)))

            # ── 3) 빈 새 기기 C 가 열려도 서버를 지우거나 다시 채우지 않는다 ─────
            C = b.new_context(viewport={"width": 390, "height": 844}, locale="ko-KR",
                              timezone_id="Asia/Seoul", service_workers="block")
            pc = C.new_page()
            pc.on("pageerror", lambda e: errs.append("C: " + str(e)))
            pc.goto(url, wait_until="load")
            unlock(pc)
            pc.wait_for_timeout(2500)
            up_c = rest(pc)
            ok("★ 빈 새 기기 C — 서버 entries 2 · addrdb 1 그대로 (빈 로컬이 서버를 지우지 않는다)",
               len(up_c.get("entries", [])) == 2 and len(up_c.get("addrdb", [])) == 1, docs_summary(up_c))
            C.close()

            # ── 4) ★ 서버가 비어도(사고/초기화) 동기화가 이 기기 entries 를 지우지 않는다 ─
            def pending_empty(page):
                return page.evaluate("() => { try { const p = JSON.parse(localStorage.getItem('seori.pending.v1') || '{}'); return ['entries','addrdb','hiddenCards','archives'].every(k => Object.keys(p[k] || {}).length === 0); } catch (e) { return false; } }")
            wait_until(lambda: pending_empty(pa) and pending_empty(pb), 15000)

            after_del = rest(pa, cleanup=True)    # 서버에서 전부 삭제 (사고로 비워진 상황과 같은 서버 상태)
            ok("서버에서 지운 직후 — seori-test 전부 0건",
               all(after_del.get("after_" + c) == 0 for c in COLS),
               {c: after_del.get("after_" + c) for c in COLS})

            pa.reload(wait_until="load")
            unlock(pa)
            pa.wait_for_timeout(1500)
            goto_tab(pa, "customers")
            ok("★ v11 안전장치 — 서버 entries 가 비어도 새로고침한 A 의 entries 2건은 그대로 남는다 (동기화로 전체 삭제 0)",
               wait_until(lambda: local_counts(pa)["entries"] == 2, 15000)
               and sorted(names(pa)) == sorted(["왕자", "แตงโม"]),
               (local_counts(pa), names(pa)))
            pa.wait_for_timeout(1800)
            after_a = rest(pa)
            ok("★ A — 지워진 entries 를 Firestore 로 다시 올리지도 않는다 (서버 0 유지 · pending 만 업로드)",
               all(len(after_a.get(c, [])) == 0 for c in COLS), docs_summary(after_a))

            # B 도 같다
            pb.reload(wait_until="load")
            unlock(pb)
            pb.wait_for_timeout(1500)
            goto_tab(pb, "customers")
            ok("★ B — 새로고침해도 로컬 entries 2건 그대로 · 서버 0 유지",
               wait_until(lambda: local_counts(pb)["entries"] == 2, 15000)
               and sorted(names(pb)) == sorted(["왕자", "แตงโม"])
               and all(len(rest(pb).get(c, [])) == 0 for c in COLS),
               (local_counts(pb), names(pb), docs_summary(rest(pb))))

            # ── 5) ★ 사용자가 직접 초기화 → 안전 확인 창 → 확인을 누른 그때만 비워진다 ──
            # 먼저 서버에 다시 씨앗을 올려 둔다 (초기화 확인 시 서버 삭제까지 보기 위해)
            pa.evaluate("""() => {
              const d = new Date(); const p2 = n => (n < 10 ? '0' : '') + n;
              const T = d.getFullYear() + '-' + p2(d.getMonth() + 1) + '-' + p2(d.getDate());
              const id = 'e99';
              localStorage.setItem('seori.entry.v1.' + id, JSON.stringify({
                id: id, no: 99, date: T, tiktok: '왕자', kakao: '공주', price: 5000, ts: T + 'T09:59:00', updatedAt: Date.now() }));
              const pend = JSON.parse(localStorage.getItem('seori.pending.v1') || '{}');
              pend.entries = pend.entries || {}; pend.entries[id] = true;
              localStorage.setItem('seori.pending.v1', JSON.stringify(pend));
            }""")
            pa.reload(wait_until="load")
            unlock(pa)
            pa.wait_for_timeout(2000)
            goto_tab(pa, "input")
            ok("A — 초기화 전제: 서버에 entries 1건 (pending 으로 올린 e99) · 이 기기에는 e41·e42·e99 3건",
               wait_until(lambda: len(rest(pa).get("entries", [])) == 1, 15000) and local_counts(pa)["entries"] == 3,
               (docs_summary(rest(pa)), local_counts(pa)))
            pa.click("#btnTodayReset")
            pa.wait_for_timeout(180)
            pre = pa.evaluate("""() => ({hidden: document.querySelector('#confirmSheet').hidden,
              okDis: document.querySelector('#cfOk').disabled,
              entries: Object.keys(JSON.parse(JSON.stringify(localStorage))).filter(k => k.indexOf('seori.entry.v1.') === 0).length})""")
            ok("★ 초기화 버튼 → 안전 확인 창 · 확인 전에는 로컬도 서버도 그대로",
               pre["hidden"] is False and pre["okDis"] is True and pre["entries"] == 3
               and len(rest(pa).get("entries", [])) == 1, (pre, docs_summary(rest(pa))))
            pa.click("#cfCancel")
            pa.wait_for_timeout(250)
            ok("취소 → 로컬 3건 · 서버 1건 그대로", local_counts(pa)["entries"] == 3 and len(rest(pa).get("entries", [])) == 1,
               (local_counts(pa), docs_summary(rest(pa))))

            pa.click("#btnTodayReset")
            pa.wait_for_timeout(520)
            pa.evaluate("() => document.querySelector('#cfOk').click()")
            pa.wait_for_timeout(500)
            ok("★ 확인을 누른 그때만 — 로컬 entries 0 · 서버 entries 도 0 (사용자 확인 삭제만 서버로 나간다)",
               wait_until(lambda: local_counts(pa)["entries"] == 0, 8000)
               and wait_until(lambda: len(rest(pa).get("entries", [])) == 0, 20000),
               (local_counts(pa), docs_summary(rest(pa))))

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
