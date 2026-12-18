#!/usr/bin/env python3
"""서리놀이터 정산서 v10 — 🗑️ 고객 카드 삭제 · ↩️ 복구 (개별 · 선택 일괄 · 새 판매 재등장)

지원님 컨펌(#24683) — 시안(`work/_seori_cust_del_preview/`) 그대로 구현 + v9 회귀:
  ① 카드 제목 줄 오른쪽 `🗑️ 카드 삭제` (`data-act="del-card"`)
     · 카드를 고객분류표에서만 숨긴다 — 판매 내역(entries)·오늘 합계·공용 주소록(addrDB)은 그대로
     · 숨김 상태는 `seori.hiddenCards.v1.<id>` + Firestore `shops/seori/hiddenCards/{id}`
       → 새로고침·다른 폰에서도 유지
  ② 목록 위 복구 배너 `#custDelUndo` — `방금 지운 고객: {이름}` (여러 명이면 `{이름} 외 N명`) + `↩️ 복구`
  ③ 하단 바
     · 1줄 그대로: `전체 선택` (주소 글자 없는 고객 카드까지 체크 가능) · `📥 CJ 송장 엑셀 (N건)` (완성 주소만)
     · 2줄: `🗑️ 선택 카드 삭제 (N명)` · `↩️ 카드 복구 (N명)`
     · 3줄: `주소만 비우기 (N명)` · `↩️ 주소 복구`
     · 카드 안 주소 줄 버튼: `주소 비우기` · `↩️ 복구`
  ④ 숨긴 고객으로 새 판매가 들어오면 그 카드가 다시 보인다 (숨김 자동 해제)
  ⑤ v9 회귀: 개별 주소 비우기·복구, 선택 일괄 주소 비우기·복구, reload 유지, CJ 완성 주소만
  ⑥ 한·태·영 사전(hub.html I18N) 누락 0건 · 390/320 가로 넘침 0 · 콘솔 오류 0

`?mock=1` (클라우드 접속 0). 실행:
  LD_LIBRARY_PATH=/workspace/.pwlibs/root/usr/lib/x86_64-linux-gnu:/workspace/.pwlibs/root/usr/lib \\
    python3 tests/test_v10_card_del.py
"""
import datetime
import http.server
import json
import os
import re
import tempfile
import threading

import openpyxl
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHOTS = os.path.join(ROOT, "tests", "shots")
LOGS = os.path.join(ROOT, "tests", "logs")
PREVIEW = os.path.join(ROOT, "_test", "v10_card_del")
PORT = 8861
BASE = f"http://127.0.0.1:{PORT}"
URL = BASE + "/index.html?mock=1"
results = []

WD = ["월요일", "화요일", "수요일", "목요일", "금요일", "토요일", "일요일"]
_t = datetime.date.today()
TODAY_PRETTY = f"{_t.month}월 {_t.day}일 {WD[_t.weekday()]}"

# 오늘 판매 7건(손님 5명 · 62,000원) + 주소 4명 + 📒 주소록 7명
#   왕자 18,000(3건) · ชมพู 15,000 · แตงโม 12,000 · kanya.n 12,000(덜 찬 주소) · 민수 5,000(주소 글자 없음)
SEED = r"""
(function(){
  try { if (sessionStorage.getItem('__seori_seeded_v10')) return; sessionStorage.setItem('__seori_seeded_v10', '1'); } catch (e) {}
  try { localStorage.clear(); } catch (e) {}
  function p2(n){ return (n < 10 ? '0' : '') + n; }
  var d = new Date();
  var TODAY = d.getFullYear() + '-' + p2(d.getMonth() + 1) + '-' + p2(d.getDate());
  function docId(alias){
    var b = btoa(unescape(encodeURIComponent(alias)));
    return 'a' + b.replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
  }
  function nm(s){ return String(s || '').replace(/\s+/g, '').toLowerCase(); }
  function ent(no, tk, kk, price, hhmm){
    var id = 'e' + p2(no);
    localStorage.setItem('seori.entry.v1.' + id, JSON.stringify({
      id: id, no: no, date: TODAY, tiktok: tk, kakao: kk, price: price,
      ts: TODAY + 'T' + hhmm + ':00', updatedAt: no
    }));
  }
  function reg(id, tk, kk){
    localStorage.setItem('seori.regular.v1.' + id, JSON.stringify({
      id: id, tiktok: tk, kakao: kk, ts: TODAY + 'T09:00:00', updatedAt: 1
    }));
  }
  function addr(tk, name, phone, a, confirmed){
    var alias = 't:' + String(tk).trim().toLowerCase();
    localStorage.setItem('seori.addr.v1.' + docId(alias), JSON.stringify({
      alias: alias, name: name, phone: phone, addr: a,
      confirmed: confirmed !== false, src: 'manual', updatedAt: Date.now()
    }));
  }
  function db(name, phone, a, kakao){
    localStorage.setItem('seori.addrdb.v1.' + docId('n:' + nm(name)), JSON.stringify({
      name: name, phone: phone, addr: a, kakao: kakao || '',
      ts: TODAY + 'T09:00:00', updatedAt: Date.now()
    }));
  }

  ent(10, '왕자',   '공주', 5000,  '01:04');
  ent(11, 'แตงโม',  '',    12000, '01:12');
  ent(12, 'ชมพู',   '서리', 15000, '01:20');
  ent(13, '왕자',   '',     8000,  '01:28');
  ent(14, '왕자',   '공주', 5000,  '01:41');
  ent(15, 'kanya.n', '',   12000, '01:50');
  ent(16, '민수',   '',     5000,  '02:05');

  reg('r01', '남탄', '남탄k');
  reg('r02', '왕자', '공주');
  reg('r03', 'แตงโม', '');
  reg('r04', 'ชมพู', '서리');
  reg('r05', '아이', '아이k');
  reg('r06', '메이', '메이k');

  addr('왕자',   '왕자',   '010-8842-1190', '(13561) 경기 성남시 분당구 판교역로 235 8층', true);
  addr('ชมพู',   'ชมพู',   '010-7712-4455', '(04312) 서울 용산구 한강대로 405 1203호', true);
  addr('แตงโม',  'แตงโม',  '010-2345-6789', '(06234) 서울 강남구 테헤란로 123 4층', true);
  addr('kanya.n', 'kanya.n', '010-9999-0000', '', true);

  db('김순자', '010-4200-7788', '(01015) 서울 강북구 도봉로 100 3층 302호');
  db('이정숙', '010-5555-1234', '(04123) 서울 마포구 월드컵북로 12 2층');
  db('정미경', '010-7777-2020', '');
  db('박영수', '010-8888-1313', '(48058) 부산 해운대구 센텀중앙로 79');
  db('왕자',   '010-8842-1190', '(13561) 경기 성남시 분당구 판교역로 235 8층', '공주');
  db('ชมพู',   '010-7712-4455', '(04312) 서울 용산구 한강대로 405 1203호', '서리');
  db('แตงโม',  '010-2345-6789', '(06234) 서울 강남구 테헤란로 123 4층');
})();
"""

ORIGINAL = {
    "왕자": {"name": "왕자", "phone": "010-8842-1190",
             "addr": "(13561) 경기 성남시 분당구 판교역로 235 8층"},
    "ชมพู": {"name": "ชมพู", "phone": "010-7712-4455",
             "addr": "(04312) 서울 용산구 한강대로 405 1203호"},
    "แตงโม": {"name": "แตงโม", "phone": "010-2345-6789",
              "addr": "(06234) 서울 강남구 테헤란로 123 4층"},
    "kanya.n": {"name": "kanya.n", "phone": "010-9999-0000", "addr": ""},
}


def ok(name, cond, detail=""):
    results.append((name, bool(cond), detail))
    print(("PASS " if cond else "FAIL ") + name + (("  — " + str(detail)[:700]) if detail and not cond else ""))


def serve():
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *a, **k):
            super().__init__(*a, directory=ROOT, **k)

        def log_message(self, *a):
            pass

    srv = http.server.ThreadingHTTPServer(("127.0.0.1", PORT), Quiet)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def unlock(page, pin="1515"):
    page.wait_for_timeout(400)
    if page.evaluate("() => !document.querySelector('#pinGate') || document.querySelector('#pinGate').hidden"):
        return
    for d in pin:
        page.click(f'#keypad .key[data-k="{d}"]')
    page.click("#pinOk")
    page.wait_for_function("() => document.querySelector('#pinGate').hidden", timeout=6000)
    page.wait_for_timeout(350)


def fresh(page):
    page.goto(URL, wait_until="load")
    page.wait_for_timeout(150)
    unlock(page)


def reload_customers(page):
    page.reload(wait_until="load")
    page.wait_for_timeout(250)
    unlock(page)
    goto_tab(page, "customers")


def goto_tab(page, name, wait=360):
    page.click(f'.tabbar .tb[data-tab="{name}"]')
    page.wait_for_timeout(wait)


def no_overflow(page, label):
    m = page.evaluate("() => ({sw: document.documentElement.scrollWidth, iw: window.innerWidth})")
    ok(f"가로 넘침 없음 · {label}", m["sw"] <= m["iw"] + 1, m)


CARDS_JS = r"""() => Array.from(document.querySelectorAll('#custList .cust')).map(c => {
  const q = (s) => c.querySelector(s);
  const del = q('[data-act="del-addr"]');
  const undo = q('[data-act="undo-addr"]');
  const carddel = q('[data-act="del-card"]');
  const tagEl = q('.addr-tt .ad-tag');
  const row = q('.cust-titlerow');
  const nmEl = q('.cust-name');
  const rect = (el) => { if (!el) return null; const b = el.getBoundingClientRect();
    return {x: Math.round(b.x), y: Math.round(b.y), w: Math.round(b.width), h: Math.round(b.height),
            right: Math.round(b.right), top: Math.round(b.top), bottom: Math.round(b.bottom)}; };
  return {
    key: c.getAttribute('data-key'), name: nmEl.textContent.trim(),
    has: c.getAttribute('data-has'), full: c.getAttribute('data-full'), cleared: c.getAttribute('data-cleared'),
    ck: !!q('.ckin') && q('.ckin').checked, ckDisabled: !!q('.ckin') && q('.ckin').disabled,
    need: !!q('.ckneed'), tag: tagEl ? tagEl.textContent.trim() : '',
    nameVal: (q('[data-f="name"]') || {}).value || '',
    phoneVal: (q('[data-f="phone"]') || {}).value || '',
    addrVal: (q('[data-f="addr"]') || {}).value || '',
    delDis: del ? del.disabled : null, delTxt: del ? del.textContent.trim() : '',
    undoDis: undo ? undo.disabled : null, undoTxt: undo ? undo.textContent.trim() : '',
    undoBg: undo ? getComputedStyle(undo).backgroundColor : '',
    delH: del ? Math.round(del.getBoundingClientRect().height) : 0,
    cardDel: !!carddel, cardDelTxt: carddel ? carddel.textContent.replace(/\s+/g, ' ').trim() : '',
    cardDelH: carddel ? Math.round(carddel.getBoundingClientRect().height) : 0,
    cardDelBox: rect(carddel), rowBox: rect(row), nmBox: rect(nmEl), card: rect(c),
    rowOverflow: row ? (row.scrollWidth - row.clientWidth) : 0
  };
})"""


def cards(page):
    return page.evaluate(CARDS_JS)


def card(page, name):
    for c in cards(page):
        if c["name"] == name:
            return c
    return None


BAR_JS = r"""() => {
  const q = (s) => document.querySelector(s);
  const r = (el) => { if (!el) return null; const b = el.getBoundingClientRect();
    return {x: Math.round(b.x), right: Math.round(b.right), y: Math.round(b.y), h: Math.round(b.height),
            w: Math.round(b.width), sw: el.scrollWidth, cw: el.clientWidth}; };
  const sel = q('#cjSelDel'), cardUndo = q('#cjCardUndo'), addrDel = q('#cjAddrDel'), batchUndo = q('#cjBatchUndo');
  const all = q('#cjAll'), go = q('#cjGo'), bar = q('#cjBar');
  const du = q('#custDelUndo'), duT = q('#custDelTxt'), duBtn = q('#custDelUndoBtn');
  const txt = (el) => el ? el.textContent.replace(/\s+/g, ' ').trim() : '';
  return {
    bar: r(bar), allTxt: txt(all), pressed: all ? all.getAttribute('aria-pressed') : null,
    sel: r(sel), selDis: sel.disabled, selTxt: txt(sel),
    cardUndo: r(cardUndo), cardUndoDis: cardUndo.disabled, cardUndoTxt: txt(cardUndo),
    cardUndoBg: getComputedStyle(cardUndo).backgroundColor,
    addrDel: r(addrDel), addrDelDis: addrDel.disabled, addrDelTxt: txt(addrDel),
    batchUndo: r(batchUndo), batchUndoDis: batchUndo.disabled, batchUndoTxt: txt(batchUndo),
    go: r(go), goDis: go.disabled, goTxt: txt(go),
    duHidden: du ? du.hidden : null, duTxt: txt(duT), duBox: r(du), duBtn: r(duBtn),
    duTxtSW: duT ? duT.scrollWidth : 0, duTxtCW: duT ? duT.clientWidth : 0,
    toast: txt(q('#cjToast')), toastOn: !!q('#cjToast') && q('#cjToast').classList.contains('on'),
    count: txt(q('#custCount'))
  };
}"""


def bar(page):
    return page.evaluate(BAR_JS)


TABTOAST_JS = r"""() => { const el = document.querySelector('#toast');
  const b = el.getBoundingClientRect();
  return { text: el.textContent, on: el.classList.contains('on'), wrap: el.classList.contains('wrap'),
           left: Math.round(b.left), right: Math.round(b.right), top: Math.round(b.top), bottom: Math.round(b.bottom) }; }"""


def toast_state(page):
    return page.evaluate(TABTOAST_JS)


EMPTY_JS = r"""() => { const e = document.querySelector('#custList .empty');
  return e ? e.textContent.replace(/\s+/g, ' ').trim() : ''; }"""


STORE_JS = r"""() => {
  const out = { addrs: {}, addrdb: {}, entries: {}, regulars: {}, hiddenCards: {}, au: null, batch: null };
  for (let i = 0; i < localStorage.length; i++){
    const k = localStorage.key(i);
    let v = null;
    try { v = JSON.parse(localStorage.getItem(k)); } catch (e) { v = localStorage.getItem(k); }
    if (k.indexOf('seori.addr.v1.') === 0) out.addrs[v.alias || k.slice('seori.addr.v1.'.length)] = v;
    else if (k.indexOf('seori.addrdb.v1.') === 0) out.addrdb[v.name || k] = v;
    else if (k.indexOf('seori.entry.v1.') === 0) out.entries[k.slice('seori.entry.v1.'.length)] = v;
    else if (k.indexOf('seori.regular.v1.') === 0) out.regulars[k.slice('seori.regular.v1.'.length)] = v;
    else if (k.indexOf('seori.hiddenCards.v1.') === 0) out.hiddenCards[v.id || k.slice('seori.hiddenCards.v1.'.length)] = v;
    else if (k === 'seori.addru.v1') out.au = v;
    else if (k === 'seori.addru.batch.v1') out.batch = v;
  }
  return out;
}"""


def store(page):
    return page.evaluate(STORE_JS)


def click_card_btn(page, name, act):
    page.evaluate(r"""([name, act]) => {
      const cards = Array.from(document.querySelectorAll('#custList .cust'));
      const c = cards.find(x => x.querySelector('.cust-name').textContent.trim() === name);
      if (!c) throw new Error('no card ' + name);
      const b = c.querySelector('[data-act="' + act + '"]');
      if (!b) throw new Error('no btn ' + act);
      b.click();
    }""", [name, act])
    page.wait_for_timeout(340)


def click_card_check(page, name):
    page.evaluate(r"""(name) => {
      const cards = Array.from(document.querySelectorAll('#custList .cust'));
      const c = cards.find(x => x.querySelector('.cust-name').textContent.trim() === name);
      if (!c) throw new Error('no card ' + name);
      c.querySelector('.ckin').click();
    }""", name)
    page.wait_for_timeout(240)


def addrdb_sig(st):
    return {n: [v.get("phone", ""), v.get("addr", ""), v.get("kakao", "")]
            for n, v in st["addrdb"].items()}


def addrs_sig(st):
    return {k: [v.get("name", ""), v.get("phone", ""), v.get("addr", ""), bool(v.get("cleared"))]
            for k, v in st["addrs"].items()}


def read_xlsx(path):
    wb = openpyxl.load_workbook(path)
    ws = wb[wb.sheetnames[0]]
    return wb.sheetnames, [[(c.value if c.value is not None else "") for c in row] for row in ws.iter_rows()]


def i18n_missing():
    """hub.html 한·태·영 사전(I18N) — ko/th/en 키가 서로 같은지, data-k 가 세 언어에 다 있는지."""
    p = os.path.join(ROOT, "hub.html")
    if not os.path.isfile(p):
        return ["hub.html 없음"]
    src = open(p, encoding="utf-8").read()
    m = re.search(r"const I18N = \{(.*?)\n\};", src, re.S)
    if not m:
        return ["I18N 없음"]
    body = m.group(1)
    langs = {}
    for lang in ("ko", "th", "en"):
        mm = re.search(lang + r": \{(.*?)\n  \}", body, re.S)
        if not mm:
            return [f"{lang} 사전 없음"]
        langs[lang] = set(re.findall(r"(\w+)\s*:", mm.group(1)))
    miss = []
    base = langs["ko"]
    for lang in ("th", "en"):
        for k in sorted(base - langs[lang]):
            miss.append(f"{lang}.{k}")
        for k in sorted(langs[lang] - base):
            miss.append(f"{lang}.{k}(여분)")
    for dk in sorted(set(re.findall(r'data-k="([\w-]+)"', src))):
        for lang in ("ko", "th", "en"):
            if dk not in langs[lang]:
                miss.append(f"{lang}.{dk}(data-k)")
    return miss


def main():
    for d in (SHOTS, LOGS, PREVIEW):
        os.makedirs(d, exist_ok=True)
    srv = serve()
    errs = []
    tmpdl = tempfile.mkdtemp(prefix="seori_v10_")
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()

            # ══════════════════════════════════════════════════════════════
            # 정적 검사
            # ══════════════════════════════════════════════════════════════
            src = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()
            sw = open(os.path.join(ROOT, "sw.js"), encoding="utf-8").read()
            ok("정적 — sw.js 캐시 버전이 seori-sales-v10", "const CACHE = 'seori-sales-v10';" in sw, "")
            ok("정적 — 카드 삭제 버튼(data-act=\"del-card\" · .carddel) · 복구 배너(#custDelUndo · #custDelUndoBtn)",
               'data-act="del-card"' in src and 'class="carddel"' in src
               and 'id="custDelUndo"' in src and 'id="custDelUndoBtn"' in src, "")
            ok("정적 — 하단 바 카드 삭제·복구(#cjSelDel · #cjCardUndo) · 주소 비우기(#cjAddrDel · #cjBatchUndo)",
               'id="cjSelDel"' in src and 'id="cjCardUndo"' in src
               and 'id="cjAddrDel"' in src and 'id="cjBatchUndo"' in src, "")
            ok("정적 — hiddenCards 동기화(seori.hiddenCards.v1. · shops/seori/hiddenCards · watchColl)",
               "seori.hiddenCards.v1." in src and "'hiddenCards'" in src and "cleanDoc" in src, "")
            ok("정적 — 주소 줄 라벨 '주소 비우기' · 보조 줄 '주소만 비우기'",
               ">주소 비우기</button>" in src and "주소만 비우기 (' + am + '명)'" in src, "")
            ok("정적 — 서버에서 지운 문서 재업로드 방지(③ pending 만 push) · pushDoc pending 마킹",
               "if (!CL.pending[kind][id]) return;" in src and "/* v10: 올리는 중인 문서는 pending 으로 표시" in src, "")
            miss = i18n_missing()
            ok("정적 — 한·태·영 사전 누락 0건 (hub.html I18N)", not miss, miss)

            # ══════════════════════════════════════════════════════════════
            # A. 390px — 카드 삭제 → 새로고침 → 복구 → 선택 삭제 → 전체 삭제 → 새 판매 재등장
            # ══════════════════════════════════════════════════════════════
            ctxA = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                                       locale="ko-KR", timezone_id="Asia/Seoul", service_workers="block")
            ctxA.add_init_script(SEED)
            A = ctxA.new_page()
            A.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
            A.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
            fresh(A)
            goto_tab(A, "customers")

            c0 = cards(A)
            by0 = {c["name"]: c for c in c0}
            ok("씨앗 — 고객 카드 5명 (많이 산 순: 왕자 · ชมพู · แตงโม · kanya.n · 민수)",
               [c["name"] for c in c0] == ["왕자", "ชมพู", "แตงโม", "kanya.n", "민수"],
               [c["name"] for c in c0])
            ok("오늘 합계 62,000원 · 5명",
               "62,000원" in A.text_content("#topSum") and A.text_content("#custCount").strip() == "5명",
               (A.text_content("#topSum"), A.text_content("#custCount")))
            ok("주소 글자가 없는 민수도 체크박스 선택 가능 (ckDisabled False · has=0 · full=0)",
               by0["민수"]["ckDisabled"] is False and by0["민수"]["has"] == "0" and by0["민수"]["full"] == "0",
               by0["민수"])
            ok("모든 카드 제목 줄에 '🗑️ 카드 삭제' 버튼 (높이 30 · 카드 안 · 이름과 겹침 없음)",
               all(c["cardDel"] and c["cardDelTxt"] == "🗑️ 카드 삭제" and c["cardDelH"] == 30
                   and c["cardDelBox"]["right"] <= c["card"]["right"]
                   and c["cardDelBox"]["x"] >= c["nmBox"]["right"] - 1
                   and c["rowOverflow"] <= 1 for c in c0),
               [(c["name"], c["cardDelTxt"], c["cardDelH"], c["cardDelBox"], c["rowBox"], c["nmBox"], c["card"], c["rowOverflow"]) for c in c0])
            ok("카드 안 주소 줄 버튼 라벨이 '주소 비우기' · '↩️ 복구'",
               by0["왕자"]["delTxt"] == "주소 비우기" and by0["왕자"]["undoTxt"] == "↩️ 복구"
               and by0["왕자"]["delDis"] is False and by0["왕자"]["undoDis"] is True, by0["왕자"])

            b0 = bar(A)
            ok("하단 바 첫 화면 — 선택 카드 삭제 (0명) · 카드 복구 · 주소만 비우기 (0명) · 주소 복구 모두 잠김",
               b0["selDis"] and b0["selTxt"] == "🗑️ 선택 카드 삭제 (0명)"
               and b0["cardUndoDis"] and b0["cardUndoTxt"] == "↩️ 카드 복구"
               and b0["addrDelDis"] and b0["addrDelTxt"] == "주소만 비우기 (0명)"
               and b0["batchUndoDis"] and b0["batchUndoTxt"] == "↩️ 주소 복구"
               and b0["goDis"] and "(0건)" in b0["goTxt"], b0)
            ok("복구 배너는 처음에 숨김", b0["duHidden"] is True, b0["duHidden"])

            st0 = store(A)
            sigDB0 = addrdb_sig(st0)
            sigA0 = addrs_sig(st0)
            ok("씨앗 — 판매 7건 · 주소록 7명 · 주소 4명 · 단골 6명 · 숨김 0",
               len(st0["entries"]) == 7 and len(st0["addrdb"]) == 7 and len(st0["addrs"]) == 4
               and len(st0["regulars"]) == 6 and len(st0["hiddenCards"]) == 0,
               (len(st0["entries"]), len(st0["addrdb"]), len(st0["addrs"]), len(st0["regulars"])))
            no_overflow(A, "390 기본")
            A.screenshot(path=os.path.join(PREVIEW, "v10_390_01_default.png"))
            A.screenshot(path=os.path.join(SHOTS, "v10_390_default.png"))

            # ── 1) 개별 카드 삭제 (왕자) ──────────────────────────────────
            click_card_btn(A, "왕자", "del-card")
            c1 = cards(A)
            b1 = bar(A)
            ok("★ 🗑️ 카드 삭제 → 왕자 카드가 고객분류표에서 사라진다 (5명→4명)",
               [c["name"] for c in c1] == ["ชมพู", "แตงโม", "kanya.n", "민수"] and b1["count"] == "4명",
               ([c["name"] for c in c1], b1["count"]))
            ok("복구 배너 '방금 지운 고객: 왕자' · 안내문 · ↩️ 복구 버튼 표시",
               b1["duHidden"] is False and b1["duTxt"] == "방금 지운 고객: 왕자"
               and "고객분류표에서만 치워요" in A.text_content("#custDelUndo")
               and "매출 합계·공용 주소록은 그대로" in A.text_content("#custDelUndo")
               and A.text_content("#custDelUndoBtn").strip() == "↩️ 복구", b1)
            ok("하단 '↩️ 카드 복구 (1명)' 활성 · '선택 카드 삭제 (0명)' 잠김",
               b1["cardUndoDis"] is False and b1["cardUndoTxt"] == "↩️ 카드 복구 (1명)"
               and b1["selDis"] is True and b1["selTxt"] == "🗑️ 선택 카드 삭제 (0명)", b1)
            ts1 = toast_state(A)
            ok("토스트 '왕자 고객 카드를 지웠어요 · ↩️ 복구로 되돌릴 수 있어요'",
               ts1["on"] and "왕자 고객 카드를 지웠어요" in ts1["text"]
               and "복구로 되돌릴 수 있어요" in ts1["text"], ts1)
            st1 = store(A)
            h1 = list(st1["hiddenCards"].values())
            ok("★ 저장소 — hiddenCards 1건(왕자 · ids 3개) · entries 7건 · 주소 4명 · 주소록 7명 그대로",
               len(h1) == 1 and h1[0].get("name") == "왕자" and h1[0].get("t") == "왕자"
               and h1[0].get("k") == "공주" and sorted(h1[0].get("ids", [])) == ["e10", "e13", "e14"]
               and len(st1["entries"]) == 7 and addrs_sig(st1) == sigA0 and addrdb_sig(st1) == sigDB0,
               (h1, len(st1["entries"]), addrs_sig(st1) == sigA0, addrdb_sig(st1) == sigDB0))
            ok("오늘 합계 62,000원 그대로 (매출 내역은 건드리지 않는다)",
               "62,000원" in A.text_content("#topSum"), A.text_content("#topSum"))
            no_overflow(A, "390 카드 삭제 직후")
            A.screenshot(path=os.path.join(PREVIEW, "v10_390_02_deleted.png"))
            A.screenshot(path=os.path.join(SHOTS, "v10_390_deleted.png"))

            # ── 2) 새로고침해도 숨김 유지 → 배너 복구 ─────────────────────
            reload_customers(A)
            c2 = cards(A)
            b2 = bar(A)
            ok("★ 새로고침 후에도 왕자 카드는 숨김 유지 (4명 · 배너 · 카드 복구 (1명) 활성)",
               [c["name"] for c in c2] == ["ชมพู", "แตงโม", "kanya.n", "민수"]
               and b2["duHidden"] is False and b2["duTxt"] == "방금 지운 고객: 왕자"
               and b2["cardUndoDis"] is False and b2["cardUndoTxt"] == "↩️ 카드 복구 (1명)", (b2, [c["name"] for c in c2]))
            A.click("#custDelUndoBtn")
            A.wait_for_timeout(380)
            c3 = cards(A)
            b3 = bar(A)
            ok("★ 배너 ↩️ 복구 → 왕자 카드가 맨 위에 원래대로 돌아온다 (5명)",
               [c["name"] for c in c3] == ["왕자", "ชมพู", "แตงโม", "kanya.n", "민수"]
               and b3["duHidden"] is True and b3["cardUndoDis"] is True
               and b3["cardUndoTxt"] == "↩️ 카드 복구", (b3, [c["name"] for c in c3]))
            ok("복구 토스트 '고객 카드 1명을 되살렸어요' · 숨김 저장소 0건",
               "1명을 되살렸어요" in toast_state(A)["text"] and len(store(A)["hiddenCards"]) == 0,
               (toast_state(A), len(store(A)["hiddenCards"])))

            # ── 3) 선택 카드 삭제 (주소 없는 민수 + 주소 있는 ชมพู) ──────────
            click_card_check(A, "민수")
            click_card_check(A, "ชมพู")
            b4 = bar(A)
            ok("주소 없는 민수 + ชมพู 체크 → 선택 카드 삭제 (2명) 활성 · CJ 는 완성 1명만 (1건) · 주소만 비우기 (1명)",
               b4["selDis"] is False and b4["selTxt"] == "🗑️ 선택 카드 삭제 (2명)"
               and b4["goDis"] is False and "(1건)" in b4["goTxt"]
               and b4["addrDelDis"] is False and b4["addrDelTxt"] == "주소만 비우기 (1명)", b4)
            A.click("#cjSelDel")
            A.wait_for_timeout(380)
            c5 = cards(A)
            b5 = bar(A)
            ok("★ 선택 카드 삭제 (2명) → 민수 · ชมพู 카드가 사라지고 나머지 3명만 남는다",
               [c["name"] for c in c5] == ["왕자", "แตงโม", "kanya.n"] and b5["count"] == "3명",
               ([c["name"] for c in c5], b5["count"]))
            ok("배너 '방금 지운 고객: ชมพู 외 1명' · ↩️ 카드 복구 (2명) 활성",
               b5["duTxt"] == "방금 지운 고객: ชมพู 외 1명"
               and b5["cardUndoDis"] is False and b5["cardUndoTxt"] == "↩️ 카드 복구 (2명)", b5)
            ok("선택 삭제 뒤 체크 자동 해제 → 선택 카드 삭제 (0명) 잠김",
               b5["selDis"] is True and b5["selTxt"] == "🗑️ 선택 카드 삭제 (0명)", b5)
            A.click("#cjCardUndo")
            A.wait_for_timeout(380)
            c6 = cards(A)
            ok("↩️ 카드 복구 (2명) → 5명 모두 원래대로 · 배너 숨김 · 숨김 0건",
               [c["name"] for c in c6] == ["왕자", "ชมพู", "แตงโม", "kanya.n", "민수"]
               and bar(A)["duHidden"] is True and len(store(A)["hiddenCards"]) == 0,
               ([c["name"] for c in c6], len(store(A)["hiddenCards"])))
            ok("카드 복구 토스트 '고객 카드 2명을 되살렸어요'",
               "2명을 되살렸어요" in toast_state(A)["text"], toast_state(A))

            # ── 4) 전체 선택 (주소 없는 민수 포함 5명) → 전체 카드 삭제 → 새로고침 → 복구 ──
            A.click("#cjAll")
            A.wait_for_timeout(280)
            cs = cards(A)
            b7 = bar(A)
            ok("★ 전체 선택 → 주소 글자 없는 민수까지 5명 모두 체크 (aria-pressed true)",
               sum(1 for c in cs if c["ck"]) == 5 and all(c["ck"] for c in cs)
               and b7["pressed"] == "true" and "5명 선택했어요" in b7["toast"], (b7, [(c["name"], c["ck"]) for c in cs]))
            ok("전체 선택 뒤 — 선택 카드 삭제 (5명) 활성 · CJ 는 완성 주소 3명만 (3건) · 주소만 비우기 (4명)",
               b7["selDis"] is False and b7["selTxt"] == "🗑️ 선택 카드 삭제 (5명)"
               and b7["goDis"] is False and "(3건)" in b7["goTxt"]
               and b7["addrDelDis"] is False and b7["addrDelTxt"] == "주소만 비우기 (4명)", b7)
            no_overflow(A, "390 전체 선택")
            A.screenshot(path=os.path.join(PREVIEW, "v10_390_03_all_selected.png"))
            A.screenshot(path=os.path.join(SHOTS, "v10_390_selected.png"))

            A.click("#cjSelDel")
            A.wait_for_timeout(400)
            b8 = bar(A)
            empty8 = A.evaluate(EMPTY_JS)
            ok("★ 전체 카드 삭제 → 고객분류표 0명 · 빈 목록 문구 '지운 고객 카드 5명을 뺀 목록이에요'",
               b8["count"] == "0명" and len(cards(A)) == 0
               and "지운 고객 카드 5명을 뺀 목록이에요" in empty8
               and "복구로 되돌릴 수 있어요" in empty8, (b8["count"], empty8))
            ok("배너 '방금 지운 고객: 민수 외 4명' · ↩️ 카드 복구 (5명) 활성",
               b8["duTxt"] == "방금 지운 고객: 민수 외 4명"
               and b8["cardUndoDis"] is False and b8["cardUndoTxt"] == "↩️ 카드 복구 (5명)", b8)
            st8 = store(A)
            ok("전체 카드 삭제해도 판매 7건 · 주소 4명 · 주소록 7명 · 오늘 62,000원 그대로",
               len(st8["entries"]) == 7 and addrs_sig(st8) == sigA0 and addrdb_sig(st8) == sigDB0
               and "62,000원" in A.text_content("#topSum")
               and len(st8["hiddenCards"]) == 5, (len(st8["entries"]), len(st8["hiddenCards"])))
            no_overflow(A, "390 전체 카드 삭제 직후")
            A.screenshot(path=os.path.join(PREVIEW, "v10_390_04_all_deleted.png"))
            A.screenshot(path=os.path.join(SHOTS, "v10_390_all_deleted.png"))

            reload_customers(A)
            b9 = bar(A)
            ok("새로고침 후에도 0명 · 빈 목록 문구 · ↩️ 카드 복구 (5명) 활성",
               len(cards(A)) == 0 and "지운 고객 카드 5명" in A.evaluate(EMPTY_JS)
               and b9["cardUndoDis"] is False and b9["cardUndoTxt"] == "↩️ 카드 복구 (5명)", b9)
            A.click("#cjCardUndo")
            A.wait_for_timeout(400)
            c10 = cards(A)
            ok("새로고침 뒤 ↩️ 카드 복구 (5명) → 5명 모두 원래대로 · 숨김 0건",
               [c["name"] for c in c10] == ["왕자", "ชมพู", "แตงโม", "kanya.n", "민수"]
               and len(store(A)["hiddenCards"]) == 0, [c["name"] for c in c10])

            # ── 5) 숨긴 고객으로 새 판매 → 카드 다시 등장 ───────────────────
            click_card_btn(A, "왕자", "del-card")
            ok("왕자 카드 숨김 (4명)", len(cards(A)) == 4 and card(A, "왕자") is None, [c["name"] for c in cards(A)])
            goto_tab(A, "input")
            A.fill("#inpTikTok", "왕자")
            A.fill("#inpKakao", "공주")
            A.click("#priceBtns .price[data-price='5000']")
            A.click("#btnSubmit")
            A.wait_for_timeout(420)
            goto_tab(A, "customers")
            c11 = cards(A)
            w11 = next((c for c in c11 if c["name"] == "왕자"), None)
            b11 = bar(A)
            ok("★ 숨긴 왕자로 새 판매를 넣으면 왕자 카드가 다시 보인다 (5명 · 4건 · 23,000원)",
               w11 is not None and [c["name"] for c in c11] == ["왕자", "ชมพู", "แตงโม", "kanya.n", "민수"]
               and w11["cardDel"] is True, (w11, [c["name"] for c in c11]))
            st11 = store(A)
            wangRows = [v for v in st11["entries"].values() if v.get("tiktok") == "왕자"]
            wangTotal = sum(int(v.get("price", 0)) for v in wangRows)
            ok("저장소 — 왕자 entries 4건 합 23,000원 · hiddenCards 0건(자동 해제) · 전체 entries 8건",
               len(wangRows) == 4 and wangTotal == 23000 and len(st11["hiddenCards"]) == 0
               and len(st11["entries"]) == 8 and "67,000원" in A.text_content("#topSum")
               and b11["duHidden"] is True,
               (len(wangRows), wangTotal, len(st11["hiddenCards"]), len(st11["entries"]), A.text_content("#topSum")))
            ok("새 판매 등록 뒤에도 주소·주소록은 그대로",
               addrs_sig(st11) == sigA0 and addrdb_sig(st11) == sigDB0, (addrs_sig(st11) == sigA0, addrdb_sig(st11) == sigDB0))
            no_overflow(A, "390 새 판매 재등장 뒤")

            # ── 6) v9 회귀 — 개별 주소 비우기 · 새로고침 유지 · ↩️ 복구 ─────────
            click_card_btn(A, "왕자", "del-addr")
            w12 = card(A, "왕자")
            ok("v9 회귀 — 주소 비우기 → 왕자 주소 세 칸 빈칸 · cleared · 주소 비우기 잠김 · 복구 활성",
               w12["nameVal"] == "" and w12["phoneVal"] == "" and w12["addrVal"] == ""
               and w12["cleared"] == "1" and w12["delDis"] is True and w12["undoDis"] is False,
               w12)
            ok("v9 회귀 — 주소 비우기 토스트 '주소를 지웠어요 · ↩️ 복구로 되돌릴 수 있어요'",
               "주소를 지웠어요" in toast_state(A)["text"]
               and "복구로 되돌릴 수 있어요" in toast_state(A)["text"], toast_state(A))
            ok("v9 회귀 — 주소 비우기 뒤에도 공용 주소록 · entries 8건 그대로",
               addrdb_sig(store(A)) == sigDB0 and len(store(A)["entries"]) == 8, "")
            reload_customers(A)
            w13 = card(A, "왕자")
            ok("v9 회귀 — 새로고침 뒤에도 주소 빈칸 유지 (주소록 자동 채움 0) · 복구 활성",
               w13["nameVal"] == "" and w13["addrVal"] == "" and w13["cleared"] == "1"
               and w13["undoDis"] is False, w13)
            click_card_btn(A, "왕자", "undo-addr")
            w14 = card(A, "왕자")
            ok("v9 회귀 — ↩️ 복구 → 왕자 주소 원래대로 (✅ 확인됨 · cleared 해제)",
               w14["nameVal"] == ORIGINAL["왕자"]["name"] and w14["phoneVal"] == ORIGINAL["왕자"]["phone"]
               and w14["addrVal"] == ORIGINAL["왕자"]["addr"] and w14["tag"] == "✅ 확인됨"
               and w14["cleared"] is None and w14["delDis"] is False and w14["undoDis"] is True, w14)

            # ── 7) v9 회귀 — 전체 선택 → 주소만 비우기 (4명) → 새로고침 → 주소 복구 ──
            A.click("#cjAll")
            A.wait_for_timeout(280)
            b15 = bar(A)
            ok("전체 선택 — 주소 있는 4명 기준 주소만 비우기 (4명) 활성 · 선택 카드 삭제 (5명) 활성",
               b15["addrDelDis"] is False and b15["addrDelTxt"] == "주소만 비우기 (4명)"
               and b15["selDis"] is False and b15["selTxt"] == "🗑️ 선택 카드 삭제 (5명)", b15)
            no_overflow(A, "390 전체 선택 (주소 비우기)")
            A.screenshot(path=os.path.join(PREVIEW, "v10_390_05_all_selected_addr.png"))
            A.click("#cjAddrDel")
            A.wait_for_timeout(380)
            c16 = cards(A)
            by16 = {c["name"]: c for c in c16}
            ok("v9 회귀 — 주소만 비우기 → 주소 있던 4명 빈칸 · 민수는 그대로 · 카드 5장 유지",
               all(by16[n]["nameVal"] == "" and by16[n]["addrVal"] == "" and by16[n]["cleared"] == "1"
                   for n in ORIGINAL) and by16["민수"]["cleared"] is None and len(c16) == 5, c16)
            b16 = bar(A)
            ok("주소만 비우기 뒤 — ↩️ 주소 복구 (4명) 활성 · 주소만 비우기 (0명) 잠김 · 선택은 주소 없는 민수만 남음",
               b16["batchUndoDis"] is False and b16["batchUndoTxt"] == "↩️ 주소 복구 (4명)"
               and b16["addrDelDis"] is True and b16["addrDelTxt"] == "주소만 비우기 (0명)"
               and b16["selDis"] is False and b16["selTxt"] == "🗑️ 선택 카드 삭제 (1명)", b16)
            ok("주소 비우기 토스트 '주소 4명을 비웠어요 · ↩️ 주소 복구로 되돌릴 수 있어요'",
               "4명을 비웠어요" in toast_state(A)["text"] and "주소 복구로 되돌릴 수 있어요" in toast_state(A)["text"],
               toast_state(A))
            ok("주소만 비워도 카드·판매·주소록 그대로 (entries 8 · addrdb 7 · 숨김 0)",
               len(store(A)["entries"]) == 8 and addrdb_sig(store(A)) == sigDB0
               and len(store(A)["hiddenCards"]) == 0, "")
            reload_customers(A)
            ok("v9 회귀 — 새로고침 후에도 4명 주소 빈칸 · ↩️ 주소 복구 (4명) 활성",
               all(c["nameVal"] == "" and c["cleared"] == "1" for c in cards(A) if c["name"] in ORIGINAL)
               and bar(A)["batchUndoDis"] is False and bar(A)["batchUndoTxt"] == "↩️ 주소 복구 (4명)",
               bar(A))
            A.click("#cjBatchUndo")
            A.wait_for_timeout(400)
            by17 = {c["name"]: c for c in cards(A)}
            ok("v9 회귀 — ↩️ 주소 복구 → 4명 주소 원래대로 (✅ 확인됨 · cleared 해제)",
               all(by17[n]["nameVal"] == ORIGINAL[n]["name"] and by17[n]["phoneVal"] == ORIGINAL[n]["phone"]
                   and by17[n]["addrVal"] == ORIGINAL[n]["addr"] and by17[n]["cleared"] is None
                   for n in ORIGINAL)
               and all(by17[n]["tag"] == "✅ 확인됨" for n in ("왕자", "ชมพู", "แตงโม")),
               {n: (by17[n]["nameVal"], by17[n]["phoneVal"], by17[n]["addrVal"], by17[n]["tag"], by17[n]["cleared"])
                for n in by17})
            ok("v9 회귀 — 주소 복구 뒤 버튼 잠김 · 주소록 그대로",
               bar(A)["batchUndoDis"] is True and addrdb_sig(store(A)) == sigDB0, "")

            # ── 8) CJ 송장 엑셀 — 완성 주소 3명만 (주소 없는 민수·덜 찬 kanya.n 제외) ──
            A.click("#cjAll")
            A.wait_for_timeout(280)
            ok("전체 선택 — CJ 송장 (3건) · 주소만 비우기 (4명)",
               "(3건)" in bar(A)["goTxt"] and "주소만 비우기 (4명)" in bar(A)["addrDelTxt"], bar(A)["goTxt"])
            with A.expect_download() as di:
                A.click("#cjGo")
            dl = di.value
            dl_path = os.path.join(tmpdl, "v10_cj.xlsx")
            dl.save_as(dl_path)
            A.wait_for_timeout(300)
            cj_toast = bar(A)["toast"]
            ok("CJ 송장 — 완성 3명만 내려받고 덜 찬 2명은 뺐다고 안내",
               "3장 내려받았어요" in cj_toast and "2명은 빼고" in cj_toast, cj_toast)
            _, rows = read_xlsx(dl_path)
            ok("엑셀 — 머리글 + 3줄 (왕자 · ชมพู · แตงโม) · kanya.n·민수는 빠진다",
               len(rows) == 4 and [r[21] for r in rows[1:]] == ["왕자", "ชมพู", "แตงโม"],
               ([r[21] for r in rows[1:]], len(rows)))
            A.click("#cjAll")
            A.wait_for_timeout(240)
            ok("전체 선택 다시 누르면 모두 풀림 → CJ (0건) 잠김",
               bar(A)["goDis"] and "(0건)" in bar(A)["goTxt"], bar(A)["goTxt"])

            ok("A 콘솔 오류 0", not [e for e in errs if "favicon" not in e],
               [e for e in errs if "favicon" not in e][:5])
            ctxA.close()

            # ══════════════════════════════════════════════════════════════
            # B. 320px — 가로 넘침 0 · 카드 삭제 버튼 · 배너 · 선택 삭제/복구
            # ══════════════════════════════════════════════════════════════
            ctxB = browser.new_context(viewport={"width": 320, "height": 720}, device_scale_factor=2,
                                       locale="ko-KR", timezone_id="Asia/Seoul", service_workers="block")
            ctxB.add_init_script(SEED)
            B = ctxB.new_page()
            B.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
            B.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
            fresh(B)
            goto_tab(B, "customers")
            no_overflow(B, "320 기본")
            c320 = cards(B)
            ok("320 — 카드 5명 · 모든 카드에 '🗑️ 카드 삭제' (카드 안 · 이름과 겹침 없음 · 넘침 0)",
               len(c320) == 5 and all(c["cardDel"] and c["cardDelBox"]["right"] <= c["card"]["right"]
                                      and c["cardDelBox"]["right"] <= 320
                                      and c["cardDelBox"]["x"] >= c["nmBox"]["right"] - 1
                                      and c["rowOverflow"] <= 1 for c in c320),
               [(c["name"], c["cardDelBox"], c["nmBox"], c["card"], c["rowBox"], c["rowOverflow"]) for c in c320])
            B.screenshot(path=os.path.join(PREVIEW, "v10_320_01_default.png"))
            B.screenshot(path=os.path.join(SHOTS, "v10_320_default.png"))

            B.click("#cjAll")
            B.wait_for_timeout(260)
            b320 = bar(B)
            ok("320 — 선택 카드 삭제 (5명) · 카드 복구 버튼이 바 안에 (넘침 0 · 화면 안)",
               b320["selDis"] is False and "선택 카드 삭제 (5명)" in b320["selTxt"]
               and b320["sel"]["sw"] <= b320["sel"]["cw"] + 1
               and b320["sel"]["right"] <= b320["bar"]["right"] and b320["sel"]["right"] <= 320
               and b320["cardUndo"]["right"] <= b320["bar"]["right"]
               and b320["addrDel"]["right"] <= b320["bar"]["right"]
               and b320["batchUndo"]["right"] <= b320["bar"]["right"], b320)
            ok("320 — 주소만 비우기 (4명) 활성 · CJ (3건)",
               "주소만 비우기 (4명)" in b320["addrDelTxt"] and "(3건)" in b320["goTxt"], b320)
            no_overflow(B, "320 전체 선택")
            B.screenshot(path=os.path.join(PREVIEW, "v10_320_02_all_selected.png"))

            B.click("#cjSelDel")
            B.wait_for_timeout(400)
            b320b = bar(B)
            ok("320 — 전체 카드 삭제 → 0명 · 배너 화면 안(글자 잘림 없음) · ↩️ 카드 복구 (5명)",
               len(cards(B)) == 0 and b320b["duHidden"] is False and b320b["duBox"]["x"] >= 0
               and b320b["duBox"]["right"] <= 320 and b320b["duTxtSW"] <= b320b["duTxtCW"] + 1
               and b320b["duBtn"]["right"] <= 320
               and b320b["cardUndoDis"] is False and "카드 복구 (5명)" in b320b["cardUndoTxt"], b320b)
            ok("320 — 토스트가 줄바꿈되어 화면 밖으로 넘치지 않는다",
               toast_state(B)["wrap"] and toast_state(B)["left"] >= 0 and toast_state(B)["right"] <= 320,
               toast_state(B))
            no_overflow(B, "320 전체 카드 삭제 직후")
            B.screenshot(path=os.path.join(PREVIEW, "v10_320_03_all_deleted.png"))

            B.click("#cjCardUndo")
            B.wait_for_timeout(400)
            ok("320 — ↩️ 카드 복구 → 5명 원래대로 · 넘침 0",
               [c["name"] for c in cards(B)] == ["왕자", "ชมพู", "แตงโม", "kanya.n", "민수"], cards(B))
            no_overflow(B, "320 카드 복구 뒤")
            ok("B 콘솔 오류 0", not [e for e in errs if "favicon" not in e],
               [e for e in errs if "favicon" not in e][:5])
            ctxB.close()

            ok("콘솔 오류 0 (전체)", not [e for e in errs if "favicon" not in e],
               [e for e in errs if "favicon" not in e][:5])
            browser.close()
    finally:
        srv.shutdown()

    json.dump({"results": results}, open(os.path.join(LOGS, "test_v10_result.json"), "w"),
              ensure_ascii=False, indent=1)
    bad = [r for r in results if not r[1]]
    print(f"\n=== {len(results) - len(bad)}/{len(results)} 통과 ===")
    if bad:
        print("실패:", [b[0] for b in bad])
        raise SystemExit(1)


if __name__ == "__main__":
    main()
