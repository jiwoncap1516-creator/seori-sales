#!/usr/bin/env python3
"""서리놀이터 정산서 v9 — 📮 주소 삭제·복구 (개별 · 선택 일괄)

지원님 컨펌 #23796 · 추가 #23808 · #23819 —
  ① 고객 카드 `📮 주소 등록` 제목 줄 오른쪽에 작은 `🗑️ 삭제` · `↩️ 복구` 알약 버튼
     · 주소가 있으면 삭제 활성(코랄) · 복구 비활성 / 방금 지운 이력이 있으면 복구 초록 활성
     · 지우면 그 고객의 오늘 카드 주소(state.addrs)만 비우고 `cleared:true` 로 저장
       → 새로고침·다른 폰 동기화에도 공용 주소록(addrDB)에서 다시 채워지지 않는다
     · 공용 주소록(addrdb)의 주소·카톡 기억(kakao)은 그대로 보존
  ② 하단 CJ 바 두 번째 줄 — `🗑️ 선택 주소 삭제 (N명)` · `↩️ 주소 복구 (N명)`
     · `전체 선택` 은 주소 칸(받는분/연락처/주소) 중 하나라도 있는 고객을 모두 체크
     · 체크한 고객들의 주소만 배치 스냅샷에 넣고 한 번에 비운 뒤, `↩️ 주소 복구` 로 전부 원복
     · CJ 송장 엑셀은 여전히 완성 주소(addrComplete)만 내보낸다 (덜 찬 고객은 빼고 안내)
  ③ 입력칸에 글자를 치면 삭제 활성 · 세 칸이 다 비면 비활성
  + 390 · 320 가로 넘침 0 · 콘솔 오류 0

`?mock=1` (클라우드 접속 0). 실행:
  LD_LIBRARY_PATH=/workspace/.pwlibs/root/usr/lib/x86_64-linux-gnu:/workspace/.pwlibs/root/usr/lib \\
    python3 tests/test_v9_addr_del.py
"""
import datetime
import http.server
import json
import os
import tempfile
import threading

import openpyxl
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHOTS = os.path.join(ROOT, "tests", "shots")
LOGS = os.path.join(ROOT, "tests", "logs")
PREVIEW = os.path.join(ROOT, "_test", "v9_addr_del")
PORT = 8859
BASE = f"http://127.0.0.1:{PORT}"
URL = BASE + "/index.html?mock=1"
results = []

WD = ["월요일", "화요일", "수요일", "목요일", "금요일", "토요일", "일요일"]
_t = datetime.date.today()
TODAY_PRETTY = f"{_t.month}월 {_t.day}일 {WD[_t.weekday()]}"

# 오늘 판매 6건(손님 4명 · 57,000원) + 주소 4명 + 📒 주소록 7명(왕자·ชมพู·แตงโม 포함 → 자동 채움 함정)
#   왕자 18,000(3건) · ชมพู 15,000 · แตงโม 12,000 · kanya.n 12,000(주소는 받는분·연락처만 = 덜 찬 주소)
SEED = r"""
(function(){
  try { if (sessionStorage.getItem('__seori_seeded_v9')) return; sessionStorage.setItem('__seori_seeded_v9', '1'); } catch (e) {}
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
    print(("PASS " if cond else "FAIL ") + name + (("  — " + str(detail)[:600]) if detail and not cond else ""))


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
  const tagEl = q('.addr-tt .ad-tag');
  const t = q('.addr-t');
  const tt = q('.addr-tt');
  const acts = q('.addr-acts');
  const rect = (el) => { if (!el) return null; const b = el.getBoundingClientRect();
    return {x: Math.round(b.x), y: Math.round(b.y), w: Math.round(b.width), h: Math.round(b.height),
            right: Math.round(b.right), top: Math.round(b.top), bottom: Math.round(b.bottom)}; };
  return {
    key: c.getAttribute('data-key'), name: c.querySelector('.cust-name').textContent.trim(),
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
    row: rect(t), tt: rect(tt), acts: rect(acts), card: rect(c),
    rowOverflow: t ? (t.scrollWidth - t.clientWidth) : 0
  };
})"""


def cards(page):
    return page.evaluate(CARDS_JS)


def card(page, name):
    for c in cards(page):
        if c["name"] == name:
            return c
    return None


def bar(page):
    return page.evaluate(r"""() => {
      const q = (s) => document.querySelector(s);
      const r = (el) => { if (!el) return null; const b = el.getBoundingClientRect();
        return {x: Math.round(b.x), right: Math.round(b.right), y: Math.round(b.y), h: Math.round(b.height),
                w: Math.round(b.width), sw: el.scrollWidth, cw: el.clientWidth}; };
      const del = q('#cjAddrDel'), undo = q('#cjBatchUndo'), all = q('#cjAll'), go = q('#cjGo'), bar = q('#cjBar');
      return {
        bar: r(bar), allTxt: all.textContent.replace(/\s+/g, ' ').trim(),
        pressed: all.getAttribute('aria-pressed'),
        del: r(del), delDis: del.disabled, delTxt: del.textContent.replace(/\s+/g, ' ').trim(),
        undo: r(undo), undoDis: undo.disabled, undoTxt: undo.textContent.replace(/\s+/g, ' ').trim(),
        undoBg: getComputedStyle(undo).backgroundColor,
        go: r(go), goDis: go.disabled, goTxt: go.textContent.replace(/\s+/g, ' ').trim(),
        toast: (q('#cjToast') || {}).textContent || '',
        toastOn: !!q('#cjToast') && q('#cjToast').classList.contains('on')
      };
    }""")


TABTOAST_JS = r"""() => { const el = document.querySelector('#toast');
  const b = el.getBoundingClientRect();
  return { text: el.textContent, on: el.classList.contains('on'), wrap: el.classList.contains('wrap'),
           left: Math.round(b.left), right: Math.round(b.right), top: Math.round(b.top), bottom: Math.round(b.bottom) }; }"""


def toast_state(page):
    return page.evaluate(TABTOAST_JS)


STORE_JS = r"""() => {
  const out = { addrs: {}, addrdb: {}, entries: {}, regulars: {}, au: null, batch: null };
  for (let i = 0; i < localStorage.length; i++){
    const k = localStorage.key(i);
    let v = null;
    try { v = JSON.parse(localStorage.getItem(k)); } catch (e) { v = localStorage.getItem(k); }
    if (k.indexOf('seori.addr.v1.') === 0) out.addrs[v.alias || k.slice('seori.addr.v1.'.length)] = v;
    else if (k.indexOf('seori.addrdb.v1.') === 0) out.addrdb[v.name || k] = v;
    else if (k.indexOf('seori.entry.v1.') === 0) out.entries[k.slice('seori.entry.v1.'.length)] = v;
    else if (k.indexOf('seori.regular.v1.') === 0) out.regulars[k.slice('seori.regular.v1.'.length)] = v;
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
    page.wait_for_timeout(320)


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


def read_xlsx(path):
    wb = openpyxl.load_workbook(path)
    ws = wb[wb.sheetnames[0]]
    return wb.sheetnames, [[(c.value if c.value is not None else "") for c in row] for row in ws.iter_rows()]


def main():
    for d in (SHOTS, LOGS, PREVIEW):
        os.makedirs(d, exist_ok=True)
    srv = serve()
    errs = []
    tmpdl = tempfile.mkdtemp(prefix="seori_v9_")
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()

            # ══════════════════════════════════════════════════════════════
            # 정적 검사
            # ══════════════════════════════════════════════════════════════
            src = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()
            sw = open(os.path.join(ROOT, "sw.js"), encoding="utf-8").read()
            ok("정적 — sw.js 캐시 버전이 seori-sales-v9 이상 (v10 로 올림)",
               bool(__import__("re").search(r"const CACHE = 'seori-sales-v(\d+)';", sw))
               and int(__import__("re").search(r"const CACHE = 'seori-sales-v(\d+)';", sw).group(1)) >= 9, "")
            ok("정적 — 카드 주소 삭제·복구(data-act del-addr · undo-addr · cleared)",
               'data-act="del-addr"' in src and 'data-act="undo-addr"' in src
               and "cleared: true" in src and "cleared: !!v.cleared" in src, "")
            ok("정적 — 선택 일괄 주소 삭제·복구 버튼(#cjAddrDel · #cjBatchUndo · batchAddrUndo)",
               'id="cjAddrDel"' in src and 'id="cjBatchUndo"' in src and "batchAddrUndo" in src, "")
            ok("정적 — 전체 선택 라벨이 '전체 선택'", "<span>전체 선택</span>" in src, "")

            # ══════════════════════════════════════════════════════════════
            # A. 390px — 개별 삭제 → 새로고침 유지 → 개별 복구 → 전체 선택 일괄 → 부분 선택 일괄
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
            ok("씨앗 — 고객 카드 4명 (많이 산 순: 왕자 · ชมพู · แตงโม · kanya.n)",
               [c["name"] for c in c0] == ["왕자", "ชมพู", "แตงโม", "kanya.n"], [c["name"] for c in c0])
            ok("주소 있는 왕자 — 🗑️ 삭제 활성(코랄) · ↩️ 복구 비활성 · ✅ 확인됨",
               by0["왕자"]["delDis"] is False and by0["왕자"]["undoDis"] is True
               and by0["왕자"]["tag"] == "✅ 확인됨" and by0["왕자"]["delTxt"] == "주소 비우기"
               and by0["왕자"]["undoTxt"] == "↩️ 복구", by0["왕자"])
            ok("덜 찬 주소 kanya.n — 삭제 활성 · 체크 가능(has=1) · CJ 완성 아님(full=0)",
               by0["kanya.n"]["delDis"] is False and by0["kanya.n"]["has"] == "1"
               and by0["kanya.n"]["full"] == "0" and by0["kanya.n"]["ckDisabled"] is False,
               by0["kanya.n"])
            ok("카드 제목 줄 — 📮 주소 등록 · 버튼이 한 줄 안에 (390)",
               all(c["row"]["h"] <= 32 and c["tt"]["right"] <= c["acts"]["x"] + 1
                   and c["acts"]["right"] <= c["card"]["right"] and c["rowOverflow"] <= 1 for c in c0),
               [(c["name"], c["row"], c["tt"], c["acts"], c["card"], c["rowOverflow"]) for c in c0])
            ok("삭제 버튼은 작은 알약(.tinypill.sm 높이 24)", by0["왕자"]["delH"] == 24, by0["왕자"]["delH"])

            b0 = bar(A)
            ok("하단 바 — 전체 선택 라벨 · 주소만 비우기 (0명) 잠김 · 주소 복구 잠김 · CJ (0건) 잠김",
               b0["allTxt"].endswith("전체 선택") and b0["delDis"] and "주소만 비우기 (0명)" in b0["delTxt"]
               and b0["undoDis"] and b0["undoTxt"] == "↩️ 주소 복구" and b0["goDis"]
               and "(0건)" in b0["goTxt"], b0)
            st0 = store(A)
            sigDB0 = addrdb_sig(st0)
            ok("씨앗 — 주소록 7명(왕자 카톡 기억 '공주' 포함) · 판매 6건 · 단골 6명",
               len(st0["addrdb"]) == 7 and sigDB0["왕자"][2] == "공주" and len(st0["entries"]) == 6
               and len(st0["regulars"]) == 6, (len(st0["addrdb"]), len(st0["entries"]), len(st0["regulars"])))
            no_overflow(A, "390 기본")
            A.screenshot(path=os.path.join(PREVIEW, "v9_390_01_default.png"))
            A.screenshot(path=os.path.join(SHOTS, "v9_390_default.png"))

            # ── 1) 개별 삭제 (왕자) ─────────────────────────────────────
            click_card_btn(A, "왕자", "del-addr")
            w1 = card(A, "왕자")
            ok("★ 🗑️ 삭제 → 왕자 받는분·연락처·주소 세 칸이 빈다",
               w1["nameVal"] == "" and w1["phoneVal"] == "" and w1["addrVal"] == "", w1)
            ok("삭제 직후 — 삭제 비활성 · 복구 초록 활성 · ✅ 확인됨 태그 사라짐 · 주소 필요 표시",
               w1["delDis"] is True and w1["undoDis"] is False
               and w1["undoBg"] == "rgb(28, 107, 76)" and w1["tag"] == "" and w1["need"] is True
               and w1["cleared"] == "1" and w1["has"] == "0", w1)
            ts1 = toast_state(A)
            ok("하단 토스트 '주소를 지웠어요 · ↩️ 복구로 되돌릴 수 있어요'",
               ts1["on"] and "주소를 지웠어요" in ts1["text"] and "복구로 되돌릴 수 있어요" in ts1["text"], ts1)
            st1 = store(A)
            a1 = st1["addrs"].get("t:왕자")
            ok("★ 저장소 — 왕자 주소 문서 cleared:true · 빈 값 (공용 주소록 addrdb 는 그대로)",
               a1 and a1.get("cleared") is True and a1.get("addr") == "" and a1.get("phone") == ""
               and a1.get("name") == "" and addrdb_sig(st1) == sigDB0, (a1, addrdb_sig(st1) == sigDB0))
            ok("판매 6건 · 단골 6명 그대로 (주소만 지운다)",
               len(st1["entries"]) == 6 and len(st1["regulars"]) == 6,
               (len(st1["entries"]), len(st1["regulars"])))
            ok("옆 카드(ชมพู) 주소는 그대로",
               card(A, "ชมพู")["addrVal"] == ORIGINAL["ชมพู"]["addr"], card(A, "ชมพู"))
            ok("되돌리기 스냅샷이 기기에 저장된다 (seori.addru.v1 · t:왕자)",
               isinstance(st1["au"], dict) and "t:왕자" in st1["au"]
               and st1["au"]["t:왕자"].get("addr") == ORIGINAL["왕자"]["addr"], st1["au"])
            no_overflow(A, "390 개별 삭제 직후")
            A.screenshot(path=os.path.join(PREVIEW, "v9_390_02_deleted.png"))

            # ── 2) 새로고침해도 지운 상태 유지 (공용 주소록 자동 채움 차단) ──
            A.reload(wait_until="load")
            A.wait_for_timeout(250)
            unlock(A)
            goto_tab(A, "customers")
            w2 = card(A, "왕자")
            ok("★ 새로고침 후에도 왕자 주소는 빈칸 그대로 (addrDB 에서 다시 채우지 않는다)",
               w2["nameVal"] == "" and w2["phoneVal"] == "" and w2["addrVal"] == ""
               and w2["cleared"] == "1" and w2["tag"] == "", w2)
            ok("새로고침 후에도 ↩️ 복구 버튼은 초록 활성 (스냅샷 유지)",
               w2["undoDis"] is False and w2["delDis"] is True and w2["undoBg"] == "rgb(28, 107, 76)", w2)
            no_overflow(A, "390 새로고침 뒤 삭제 유지")

            # ── 3) ↩️ 복구 → 원래대로 (✅ 확인됨 포함) ────────────────────
            click_card_btn(A, "왕자", "undo-addr")
            w3 = card(A, "왕자")
            ok("★ ↩️ 복구 → 받는분·연락처·주소가 원래대로 되살아난다",
               w3["nameVal"] == ORIGINAL["왕자"]["name"] and w3["phoneVal"] == ORIGINAL["왕자"]["phone"]
               and w3["addrVal"] == ORIGINAL["왕자"]["addr"], w3)
            ok("복구 뒤 — ✅ 확인됨 태그 · 삭제 활성 · 복구 비활성 · cleared 해제",
               w3["tag"] == "✅ 확인됨" and w3["delDis"] is False and w3["undoDis"] is True
               and w3["cleared"] is None and w3["has"] == "1" and w3["full"] == "1", w3)
            ts3 = toast_state(A)
            ok("복구 토스트 '주소를 되살렸어요'", ts3["on"] and "되살렸어요" in ts3["text"], ts3)
            st3 = store(A)
            a3 = st3["addrs"].get("t:왕자")
            ok("저장소 — 왕자 주소 문서 cleared:false · 원래 주소 · 공용 주소록 그대로",
               a3 and a3.get("cleared") is False and a3.get("addr") == ORIGINAL["왕자"]["addr"]
               and addrdb_sig(st3) == sigDB0, (a3, addrdb_sig(st3) == sigDB0))
            ok("복구 뒤 되돌리기 스냅샷이 비워진다",
               not (st3["au"] or {}).get("t:왕자"), st3["au"])

            # ── 4) 입력칸 연동 — 세 칸이 다 비면 삭제 잠금, 치면 활성 ──
            def fill_field(card_name, f, v):
                A.evaluate(r"""([name, f, v]) => {
                  const cards = Array.from(document.querySelectorAll('#custList .cust'));
                  const c = cards.find(x => x.querySelector('.cust-name').textContent.trim() === name);
                  const el = c.querySelector('[data-f="' + f + '"]');
                  el.value = v;
                  el.dispatchEvent(new Event('input', {bubbles: true}));
                }""", [card_name, f, v])
                A.wait_for_timeout(160)

            fill_field("왕자", "name", "")
            fill_field("왕자", "phone", "")
            fill_field("왕자", "addr", "")
            ok("세 칸을 다 비우면 🗑️ 삭제가 잠긴다 (입력 연동)", card(A, "왕자")["delDis"] is True, card(A, "왕자"))
            fill_field("왕자", "name", "새")
            ok("한 칸에 글자를 치면 🗑️ 삭제가 다시 활성", card(A, "왕자")["delDis"] is False, card(A, "왕자"))
            fill_field("왕자", "name", "")
            ok("다시 비우면 삭제 잠금", card(A, "왕자")["delDis"] is True, card(A, "왕자"))
            A.reload(wait_until="load")
            A.wait_for_timeout(250)
            unlock(A)
            goto_tab(A, "customers")
            ok("저장하지 않은 입력은 새로고침으로 사라지고 저장된 왕자 주소는 그대로",
               card(A, "왕자")["addrVal"] == ORIGINAL["왕자"]["addr"], card(A, "왕자"))

            # ── 5) 전체 선택 → 선택 일괄 삭제 → 새로고침 유지 → 일괄 복구 ──
            A.click("#cjAll")
            A.wait_for_timeout(280)
            cs = cards(A)
            bsel = bar(A)
            ok("★ 전체 선택 → 주소 칸이 있는 4명 모두 체크 (kanya.n 포함)",
               sum(1 for c in cs if c["ck"]) == 4 and all(c["ck"] for c in cs)
               and bsel["pressed"] == "true" and "4명 선택했어요" in bsel["toast"], (bsel, cs))
            ok("선택 일괄 주소 삭제 버튼 활성 '주소만 비우기 (4명)'",
               bsel["delDis"] is False and "주소만 비우기 (4명)" in bsel["delTxt"], bsel)
            ok("CJ 송장 버튼은 완성 주소 3명만 '(3건)' (덜 찬 kanya.n 은 제외)",
               bsel["goDis"] is False and "(3건)" in bsel["goTxt"], bsel["goTxt"])
            no_overflow(A, "390 전체 선택")
            A.screenshot(path=os.path.join(PREVIEW, "v9_390_03_all_selected.png"))

            A.click("#cjAddrDel")
            A.wait_for_timeout(360)
            cs2 = cards(A)
            bdel = bar(A)
            ok("★ 선택 주소 삭제 → 4명 카드 주소가 모두 빈칸 · cleared 표시",
               all(c["nameVal"] == "" and c["phoneVal"] == "" and c["addrVal"] == "" and c["cleared"] == "1" for c in cs2),
               cs2)
            ok("일괄 비우기 뒤 — 주소만 비우기 (0명) 잠김 · ↩️ 주소 복구 (4명) 활성 · CJ (0건) 잠김",
               bdel["delDis"] is True and "주소만 비우기 (0명)" in bdel["delTxt"]
               and bdel["undoDis"] is False and "4명" in bdel["undoTxt"]
               and bdel["goDis"] and "(0건)" in bdel["goTxt"], bdel)
            ts2 = toast_state(A)
            ok("일괄 비우기 토스트 '주소 4명을 비웠어요 · ↩️ 주소 복구로 되돌릴 수 있어요'",
               ts2["on"] and "4명을 비웠어요" in ts2["text"] and "주소 복구로 되돌릴 수 있어요" in ts2["text"], ts2)
            st2 = store(A)
            ok("저장소 — 4명 주소 문서 모두 cleared:true · 배치 스냅샷 4명 저장",
               all((st2["addrs"].get("t:" + k) or {}).get("cleared") is True
                   for k in ("왕자", "ชมพู", "แตงโม", "kanya.n"))
               and isinstance(st2["batch"], list) and len(st2["batch"]) == 4, st2["batch"])
            ok("일괄 삭제해도 공용 주소록(주소·카톡 기억) · 판매 6건 · 단골 6명은 그대로",
               addrdb_sig(st2) == sigDB0 and len(st2["entries"]) == 6 and len(st2["regulars"]) == 6,
               (addrdb_sig(st2) == sigDB0, len(st2["entries"]), len(st2["regulars"])))
            ok("일괄 삭제된 카드마다 ↩️ 복구도 초록 활성",
               all(c["undoDis"] is False and c["undoBg"] == "rgb(28, 107, 76)" for c in cs2),
               [(c["name"], c["undoDis"]) for c in cs2])
            no_overflow(A, "390 일괄 삭제 직후")
            A.screenshot(path=os.path.join(PREVIEW, "v9_390_04_batch_deleted.png"))

            A.reload(wait_until="load")
            A.wait_for_timeout(250)
            unlock(A)
            goto_tab(A, "customers")
            cs3 = cards(A)
            b3 = bar(A)
            ok("★ 새로고침 후에도 4명 주소가 지워진 상태 그대로 (addrDB 자동 채움 0)",
               all(c["addrVal"] == "" and c["nameVal"] == "" and c["cleared"] == "1" for c in cs3), cs3)
            ok("새로고침 후에도 ↩️ 주소 복구 (4명) 버튼 활성",
               b3["undoDis"] is False and "4명" in b3["undoTxt"], b3)

            A.click("#cjBatchUndo")
            A.wait_for_timeout(360)
            cs4 = cards(A)
            by4 = {c["name"]: c for c in cs4}
            ok("★ ↩️ 주소 복구 → 4명 주소가 전부 원래대로 되살아난다",
               all(by4[n]["nameVal"] == ORIGINAL[n]["name"] and by4[n]["phoneVal"] == ORIGINAL[n]["phone"]
                   and by4[n]["addrVal"] == ORIGINAL[n]["addr"] for n in ORIGINAL),
               {n: (by4[n]["nameVal"], by4[n]["phoneVal"], by4[n]["addrVal"]) for n in ORIGINAL})
            ok("복구 뒤 왕자·ชมพู·แตงโม ✅ 확인됨 태그 · cleared 해제",
               all(by4[n]["tag"] == "✅ 확인됨" and by4[n]["cleared"] is None for n in ("왕자", "ชมพู", "แตงโม")),
               {n: (by4[n]["tag"], by4[n]["cleared"]) for n in ("왕자", "ชมพู", "แตงโม")})
            ok("복구 뒤 — ↩️ 주소 복구 잠김 · 선택 삭제 (0명) 잠김 · CJ (0건) 잠김",
               bar(A)["undoDis"] and bar(A)["undoTxt"] == "↩️ 주소 복구"
               and bar(A)["delDis"] and bar(A)["goDis"], bar(A))
            ts4 = toast_state(A)
            ok("일괄 복구 토스트 '주소 4명을 되살렸어요'", ts4["on"] and "4명을 되살렸어요" in ts4["text"], ts4)
            st4 = store(A)
            ok("저장소 — 4명 주소 문서 cleared:false · 원래 값 · 공용 주소록 그대로 · 배치 스냅샷 비움",
               all((st4["addrs"].get("t:" + k) or {}).get("cleared") is False
                   and (st4["addrs"].get("t:" + k) or {}).get("addr") == ORIGINAL[k]["addr"]
                   for k in ORIGINAL)
               and addrdb_sig(st4) == sigDB0 and (st4["batch"] in ([], None)), (st4["batch"], addrdb_sig(st4) == sigDB0))
            no_overflow(A, "390 일괄 복구 뒤")

            # ── 6) 부분 선택 (ชมพู + kanya.n) 일괄 삭제 · 복구 ────────────
            click_card_check(A, "ชมพู")
            click_card_check(A, "kanya.n")
            bp = bar(A)
            ok("부분 선택 2명 — 선택 삭제 (2명) 활성 · CJ 는 완성 1명만 (1건)",
               bp["delDis"] is False and "주소만 비우기 (2명)" in bp["delTxt"]
               and bp["goDis"] is False and "(1건)" in bp["goTxt"], bp)
            A.click("#cjAddrDel")
            A.wait_for_timeout(340)
            by5 = {c["name"]: c for c in cards(A)}
            ok("★ 부분 일괄 삭제 → ชมพู · kanya.n 만 빈칸, 왕자 · แตงโม 주소는 그대로",
               by5["ชมพู"]["addrVal"] == "" and by5["kanya.n"]["nameVal"] == ""
               and by5["왕자"]["addrVal"] == ORIGINAL["왕자"]["addr"]
               and by5["แตงโม"]["addrVal"] == ORIGINAL["แตงโม"]["addr"], by5)
            ok("배치 복구 버튼 (2명) 활성", bar(A)["undoDis"] is False and "2명" in bar(A)["undoTxt"], bar(A))
            A.click("#cjBatchUndo")
            A.wait_for_timeout(340)
            by6 = {c["name"]: c for c in cards(A)}
            ok("★ 부분 일괄 복구 → ชมพู · kanya.n 원래대로, 왕자 · แตงโม 는 처음 그대로",
               all(by6[n]["nameVal"] == ORIGINAL[n]["name"] and by6[n]["phoneVal"] == ORIGINAL[n]["phone"]
                   and by6[n]["addrVal"] == ORIGINAL[n]["addr"] for n in ORIGINAL), by6)
            ok("부분 복구 뒤 배치 복구 버튼 잠김 · 공용 주소록 그대로",
               bar(A)["undoDis"] is True and addrdb_sig(store(A)) == sigDB0, bar(A)["undoTxt"])
            no_overflow(A, "390 부분 일괄 복구 뒤")

            # ── 7) CJ 송장 엑셀 안전성 — 덜 찬 주소는 빼고 완성 주소만 ─────
            A.click("#cjAll")
            A.wait_for_timeout(280)
            ok("전체 선택 다시 → 4명 체크 · CJ (3건)", sum(1 for c in cards(A) if c["ck"]) == 4
               and "(3건)" in bar(A)["goTxt"], bar(A)["goTxt"])
            with A.expect_download() as di:
                A.click("#cjGo")
            dl = di.value
            dl_path = os.path.join(tmpdl, "v9_cj.xlsx")
            dl.save_as(dl_path)
            A.wait_for_timeout(300)
            cj_toast = bar(A)["toast"]
            ok("CJ 송장 — 완성 3명만 내려받고 덜 찬 1명은 뺐다고 안내",
               "3장 내려받았어요" in cj_toast and "1명은 빼고" in cj_toast, cj_toast)
            _, rows = read_xlsx(dl_path)
            ok("엑셀 — 머리글 + 3줄 (왕자 · ชมพู · แตงโม) · kanya.n 은 빠진다",
               len(rows) == 4 and [r[21] for r in rows[1:]] == ["왕자", "ชมพู", "แตงโม"],
               ([r[21] for r in rows[1:]], len(rows)))
            A.click("#cjAll")
            A.wait_for_timeout(240)
            ok("전체 선택 다시 누르면 모두 풀림 → CJ (0건) 잠김", bar(A)["goDis"] and "(0건)" in bar(A)["goTxt"],
               bar(A)["goTxt"])

            ok("A 콘솔 오류 0", not [e for e in errs if "favicon" not in e],
               [e for e in errs if "favicon" not in e][:5])
            ctxA.close()

            # ══════════════════════════════════════════════════════════════
            # B. 320px — 가로 넘침 0 · 버튼 한 줄 · 선택 일괄 삭제/복구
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
            ok("320 — 모든 카드 주소 제목 줄이 한 줄 안에 (넘침 0 · 버튼 화면 안)",
               all(c["row"]["h"] <= 32 and c["rowOverflow"] <= 1 and c["tt"]["right"] <= c["acts"]["x"] + 1
                   and c["acts"]["right"] <= c["card"]["right"] and c["acts"]["right"] <= 320
                   for c in c320),
               [(c["name"], c["row"], c["tt"], c["acts"], c["card"], c["rowOverflow"]) for c in c320])
            B.screenshot(path=os.path.join(PREVIEW, "v9_320_01_default.png"))

            B.click("#cjAll")
            B.wait_for_timeout(260)
            b320 = bar(B)
            ok("320 — 선택 일괄 버튼 두 개가 바 안에 한 줄로 (넘침 0)",
               b320["del"]["sw"] <= b320["del"]["cw"] + 1 and b320["undo"]["sw"] <= b320["undo"]["cw"] + 1
               and b320["del"]["right"] <= b320["bar"]["right"] and b320["undo"]["right"] <= b320["bar"]["right"]
               and b320["del"]["right"] <= 320 and "주소만 비우기 (4명)" in b320["delTxt"], b320)
            no_overflow(B, "320 전체 선택")
            B.screenshot(path=os.path.join(PREVIEW, "v9_320_02_all_selected.png"))

            B.click("#cjAddrDel")
            B.wait_for_timeout(340)
            ok("320 — 주소만 비우기 뒤 4명 빈칸 · 복구 버튼 활성 · 토스트가 화면 안",
               all(c["addrVal"] == "" and c["cleared"] == "1" for c in cards(B))
               and bar(B)["undoDis"] is False, bar(B))
            ts320 = toast_state(B)
            ok("320 — 긴 토스트가 줄바꿈되어 화면 밖으로 넘치지 않는다",
               ts320["wrap"] and ts320["left"] >= 0 and ts320["right"] <= 320, ts320)
            no_overflow(B, "320 일괄 삭제 직후")
            B.screenshot(path=os.path.join(PREVIEW, "v9_320_03_batch_deleted.png"))

            B.click("#cjBatchUndo")
            B.wait_for_timeout(340)
            ok("320 — ↩️ 주소 복구 → 4명 원래대로",
               all(c["addrVal"] == ORIGINAL[c["name"]]["addr"] and c["cleared"] is None for c in cards(B)),
               cards(B))
            no_overflow(B, "320 일괄 복구 뒤")
            ok("B 콘솔 오류 0", not [e for e in errs if "favicon" not in e],
               [e for e in errs if "favicon" not in e][:5])
            ctxB.close()

            ok("콘솔 오류 0 (전체)", not [e for e in errs if "favicon" not in e],
               [e for e in errs if "favicon" not in e][:5])
            browser.close()
    finally:
        srv.shutdown()

    json.dump({"results": results}, open(os.path.join(LOGS, "test_v9_result.json"), "w"),
              ensure_ascii=False, indent=1)
    bad = [r for r in results if not r[1]]
    print(f"\n=== {len(results) - len(bad)}/{len(results)} 통과 ===")
    if bad:
        print("실패:", [b[0] for b in bad])
        raise SystemExit(1)


if __name__ == "__main__":
    main()
