#!/usr/bin/env python3
"""서리놀이터 정산서 v11 — 통합 개편 (1번 탭 인라인 수정 · 2번 탭 통합 안내문구·택배비 · 3번 탭 슬림·주소록·보관함)

지원님 최종 승인(#24850, #24860) — `work/_seori_tab3_slim_preview/` 시안 + 추가 지시 반영:
  ① 1번 탭: 번호·틱톡·카톡·가격 칸을 탭하면 그 자리에서 인라인 수정(Enter/저장/다른 칸=저장, Esc/취소=취소)
             · 저장 즉시 오늘 합계·개인정산서·고객분류표 반영 · 6자리 가격 말줄임 없음(390/320)
  ② 2번 탭: 입금 안내 문구 큰 통합 1칸(textarea) 보드 — 기존 은행/계좌/예금주/안내문구 자연 합침
             · 택배비 자동(기본 4,000원 · 50,000원 이상 무료배송) → 최종 입금액·복사 문구 반영
  ③ 3번 탭: 주소 입력 폼 제거 슬림 카드 · 큰 산 상품 · 주소 자동 연결 요약/배지
             · 📒 고객 주소록 1칸 통합(붙여넣기 자동 파싱·자동 연결·개별 수정) · addrs → addrdb 병합
             · 💾 보관/🗑️ 삭제/↩️ 복구/📂 보관함 · CJ 송장 엑셀(주소록 주소)
  ④ 회귀: 판매 등록·천원 단위·카톡 양자택일·단골 칩/초기화·가격 편집·저장 후 초기화·매출 탭·검색
  ⑤ sw.js seori-sales-v11 · hub.html 한·태·영 I18N 누락 0 · 390/320 넘침 0 · 콘솔 오류 0

`?mock=1` (클라우드 접속 0). 실행:
  LD_LIBRARY_PATH=/workspace/.pwlibs/root/usr/lib/x86_64-linux-gnu:/workspace/.pwlibs/root/usr/lib \\
    python3 tests/test_v11.py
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
PREVIEW = os.path.join(ROOT, "_test", "v11")
PORT = 8862
BASE = f"http://127.0.0.1:{PORT}"
URL = BASE + "/index.html?mock=1"
results = []

WD = ["월요일", "화요일", "수요일", "목요일", "금요일", "토요일", "일요일"]
_t = datetime.date.today()
TODAY_PRETTY = f"{_t.month}월 {_t.day}일 {WD[_t.weekday()]}"

SEED_HEAD = r"""
(function(){
  try { if (sessionStorage.getItem('__seori_seeded_v11')) return; sessionStorage.setItem('__seori_seeded_v11', '1'); } catch (e) {}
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
  function db(name, phone, a, kakao){
    localStorage.setItem('seori.addrdb.v1.' + docId('n:' + nm(name)), JSON.stringify({
      name: name, phone: phone, addr: a, kakao: kakao || '',
      ts: TODAY + 'T09:00:00', updatedAt: Date.now()
    }));
  }
  function addr(tk, name, phone, a, confirmed){
    var alias = 't:' + String(tk).trim().toLowerCase();
    localStorage.setItem('seori.addr.v1.' + docId(alias), JSON.stringify({
      alias: alias, name: name, phone: phone, addr: a,
      confirmed: confirmed !== false, src: 'manual', updatedAt: Date.now()
    }));
  }
"""

# ── A. 1번 탭 씨앗: 오늘 12건 (#14~#25) — 지원님 캡처와 비슷, 6자리 가격 포함
SEED_T1 = SEED_HEAD + r"""
  ent(14, '유리',  'yuri',   10000, '01:02');
  ent(15, '하늘',  '',        5000, '01:05');
  ent(16, '플로라', 'flora',  135000, '01:09');
  ent(17, '모란',  '',        7000, '01:12');
  ent(18, '라미',  'rami',    15000, '01:18');
  ent(19, '율무',  '',        10000, '01:20');
  ent(20, '아이',  'aik',     8000, '01:24');
  ent(21, '메이',  'mayk',    13000, '01:27');
  ent(22, '남탄',  '',        5000, '01:31');
  ent(23, '올무',  'olmu',    15000, '01:38');
  ent(24, '스텔라', '',      120000, '01:44');
  ent(25, '올무',  'olmu',    12000, '01:50');
})();
"""

# ── B. 2번 탭 씨앗: 상품 합계 184,000원 · 택배비 12,000원 · 최종 입금 196,000원
SEED_T2 = SEED_HEAD + r"""
  ent(10, '왕자',  '공주',  5000, '01:04');
  ent(13, '왕자',  '',      8000, '01:28');
  ent(14, '왕자',  '공주',  5000, '01:41');
  ent(11, 'ชมพู',  '서리', 25000, '01:12');
  ent(15, 'ชมพู',  '서리', 30000, '01:50');
  ent(12, 'แตงโม', '',     12000, '01:20');
  ent(16, '정확',  '',     20000, '02:00');
  ent(17, '정확',  '',     30000, '02:05');
  ent(18, '경계',  '',     49000, '02:10');
  localStorage.setItem('seori.shopinfo.v1', JSON.stringify({
    bank: '토스', acct: '1001-7004-5923', owner: '김미희',
    notice: '네 구매 감사합니다 -!\n5만원 이상 무배, 택배비는 0.4 추가입니당 !',
    updatedAt: 1700000000000
  }));
})();
"""

# ── C. 3번 탭 씨앗: 11건 · 손님 9명 · 📒 주소록 7명 (왕자 · ชมพู 만 이름이 맞아 자동 연결)
SEED_T3 = SEED_HEAD + r"""
  ent(10, '왕자',   '공주', 5000,  '01:04');
  ent(11, 'ชมพู',   '서리', 15000, '01:12');
  ent(12, 'แตงโม',  '',     12000, '01:20');
  ent(13, '왕자',   '',     8000,  '01:28');
  ent(14, '왕자',   '공주', 5000,  '01:41');
  ent(15, 'kanya.n','',     12000, '01:50');
  ent(16, '루루숑', '',      9000, '02:01');
  ent(17, '올무',   '',      8000, '02:04');
  ent(18, '스텔라', '',      7000, '02:08');
  ent(19, '싱글벙글','',     6000, '02:11');
  ent(20, '로망',   '',      5000, '02:15');

  reg('r01', '남탄', '남탄k');
  reg('r02', '왕자', '공주');
  reg('r03', 'แตงโม', '');
  reg('r04', 'ชมพู', '서리');

  db('김순자', '010-4200-7788', '(01015) 서울 강북구 도봉로 100 3층 302호');
  db('이정숙', '010-5555-1234', '(04123) 서울 마포구 월드컵북로 12 2층');
  db('정미경', '010-7777-2020', '');
  db('박영수', '010-8888-1313', '(48058) 부산 해운대구 센텀중앙로 79');
  db('최민수', '010-9999-1212', '(06234) 서울 강남구 테헤란로 123 4층');
  db('왕자',   '010-8842-1190', '(13561) 경기 성남시 분당구 판교역로 235 8층', '공주');
  db('ชมพู',   '010-7712-4455', '(04312) 서울 용산구 한강대로 405 1203호', '서리');
})();
"""

# ── D. 옛 addrs → addrdb 병합 씨앗
SEED_LEGACY = SEED_HEAD + r"""
  ent(30, '민지', '', 13000, '03:00');
  ent(31, '도윤', '', 7000, '03:05');
  addr('민지', '민지', '010-1234-5678', '(06234) 서울 강남구 테헤란로 123 4층', true);
})();

"""

ORIG_T3 = {
    "왕자": {"name": "왕자", "phone": "010-8842-1190",
             "addr": "(13561) 경기 성남시 분당구 판교역로 235 8층"},
    "ชมพู": {"name": "ชมพู", "phone": "010-7712-4455",
             "addr": "(04312) 서울 용산구 한강대로 405 1203호"},
}
SUM_T3 = 92000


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
    page.wait_for_timeout(300)


def open_app(browser, width=390, height=844, seed=None):
    ctx = browser.new_context(viewport={"width": width, "height": height}, device_scale_factor=2,
                              locale="ko-KR", timezone_id="Asia/Seoul", service_workers="block",
                              permissions=["clipboard-read", "clipboard-write"])
    if seed:
        ctx.add_init_script(seed)
    page = ctx.new_page()
    page.goto(URL, wait_until="load")
    page.wait_for_timeout(150)
    unlock(page)
    return ctx, page


def goto_tab(page, name, wait=380):
    page.click(f'.tabbar .tb[data-tab="{name}"]')
    page.wait_for_timeout(wait)


def reload_to(page, tab):
    page.reload(wait_until="load")
    page.wait_for_timeout(250)
    unlock(page)
    goto_tab(page, tab)


def no_overflow(page, label):
    m = page.evaluate("() => ({sw: document.documentElement.scrollWidth, iw: window.innerWidth})")
    ok(f"가로 넘침 없음 · {label}", m["sw"] <= m["iw"] + 1, m)


def clip(page):
    try:
        return page.evaluate("() => navigator.clipboard.readText()")
    except Exception as e:  # noqa: BLE001
        return f"<clipboard read failed: {e}>"


def copy_stmt(page, idx=0):
    page.evaluate("() => navigator.clipboard.writeText('__init__')")
    page.eval_on_selector_all('.stmt [data-act="copy-stmt"]', f"(els) => els[{idx}].click()")
    page.wait_for_timeout(350)
    return clip(page)


def store(page):
    return page.evaluate(r"""() => {
      const out = { addrs: {}, addrdb: {}, entries: {}, regulars: {}, hiddenCards: {}, archives: {}, shopinfo: null };
      for (let i = 0; i < localStorage.length; i++){
        const k = localStorage.key(i);
        let v = null;
        try { v = JSON.parse(localStorage.getItem(k)); } catch (e) { v = localStorage.getItem(k); }
        if (k.indexOf('seori.addr.v1.') === 0) out.addrs[v.alias || k.slice('seori.addr.v1.'.length)] = v;
        else if (k.indexOf('seori.addrdb.v1.') === 0) out.addrdb[v.name || k] = v;
        else if (k.indexOf('seori.entry.v1.') === 0) out.entries[k.slice('seori.entry.v1.'.length)] = v;
        else if (k.indexOf('seori.regular.v1.') === 0) out.regulars[k.slice('seori.regular.v1.'.length)] = v;
        else if (k.indexOf('seori.hiddenCards.v1.') === 0) out.hiddenCards[v.id || k.slice('seori.hiddenCards.v1.'.length)] = v;
        else if (k.indexOf('seori.archives.v1.') === 0) out.archives[v.id || k.slice('seori.archives.v1.'.length)] = v;
        else if (k === 'seori.shopinfo.v1') out.shopinfo = v;
      }
      return out;
    }""")


def read_xlsx(path):
    wb = openpyxl.load_workbook(path)
    ws = wb[wb.sheetnames[0]]
    return wb.sheetnames, [[(c.value if c.value is not None else "") for c in row] for row in ws.iter_rows()]


def i18n_missing():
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


# ══════════════════════════════════════════════════════════════════
# 1번 탭 도우미
# ══════════════════════════════════════════════════════════════════
ROWS_JS = r"""() => Array.from(document.querySelectorAll('#todayList .entry')).map(r => {
  const cells = (cls) => r.querySelector('.' + cls);
  const box = (el) => { if (!el) return null; const b = el.getBoundingClientRect();
    return {x: Math.round(b.x), y: Math.round(b.y), w: Math.round(b.width), h: Math.round(b.height), right: Math.round(b.right)}; };
  return {
    id: r.getAttribute('data-id'),
    no: cells('tc-no') ? cells('tc-no').textContent.trim() : '',
    tt: cells('tc-tt') ? cells('tc-tt').textContent.trim() : '',
    kk: cells('tc-kk') ? cells('tc-kk').textContent.trim() : '',
    pr: cells('tc-pr') ? cells('tc-pr').textContent.trim() : '',
    cellBtns: r.querySelectorAll('button.tc.cellbtn').length,
    editIcons: r.querySelectorAll('.mini.ed').length,
    delBtns: r.querySelectorAll('.mini.del').length,
    editing: r.classList.contains('editing'),
    editField: r.querySelector('.cell-in') ? r.querySelector('.cell-in').getAttribute('data-ed') : '',
    editVal: r.querySelector('.cell-in') ? r.querySelector('.cell-in').value : '',
    editbar: r.querySelector('.editbar') ? r.querySelector('.editbar').textContent.replace(/\s+/g, ' ').trim() : '',
    priceBox: box(cells('tc-pr')),
    priceSW: cells('tc-pr') ? cells('tc-pr').scrollWidth : 0,
    priceCW: cells('tc-pr') ? cells('tc-pr').clientWidth : 0,
    rowSW: r.scrollWidth, rowCW: r.clientWidth
  };
})"""


def rows_of(page):
    return page.evaluate(ROWS_JS)


def tab1_cell_click(page, no, field):
    page.evaluate(r"""([no, field]) => {
      const rows = Array.from(document.querySelectorAll('#todayList .entry'));
      const r = rows.find(x => x.querySelector('.tc-no').textContent.trim() === String(no));
      if (!r) throw new Error('no row ' + no);
      const b = r.querySelector('[data-act="edit"][data-field="' + field + '"]');
      if (!b) throw new Error('no cell ' + field);
      b.click();
    }""", [no, field])
    page.wait_for_timeout(260)


# ══════════════════════════════════════════════════════════════════
# 3번 탭 도우미
# ══════════════════════════════════════════════════════════════════
CARDS_JS = r"""() => Array.from(document.querySelectorAll('#custList .cust')).map(c => {
  const q = (s) => c.querySelector(s);
  const nmEl = q('.cust-name');
  const rect = (el) => { if (!el) return null; const b = el.getBoundingClientRect();
    return {x: Math.round(b.x), y: Math.round(b.y), w: Math.round(b.width), h: Math.round(b.height),
            right: Math.round(b.right), top: Math.round(b.top), bottom: Math.round(b.bottom)}; };
  const badge = q('.linkbadge');
  const keep = q('[data-act="keep-card"]');
  const del = q('[data-act="del-card"]');
  const addrBtn = q('.slim-addr');
  const nosEl = q('.slim-nos');
  const cnB = nosEl ? nosEl.querySelector('.cn b') : null;
  const cnI = nosEl ? nosEl.querySelector('.cn i') : null;
  return {
    key: c.getAttribute('data-key'), name: nmEl ? nmEl.textContent.trim() : '',
    linked: c.getAttribute('data-linked'),
    badge: badge ? badge.textContent.trim() : '', badgeCls: badge ? badge.className : '',
    ck: !!q('.ckin') && q('.ckin').checked,
    keepTxt: keep ? keep.textContent.trim() : '', delTxt: del ? del.textContent.trim() : '',
    keepBox: rect(keep), delBox: rect(del), nmBox: rect(nmEl), card: rect(c),
    topOverflow: (q('.slim-top') ? q('.slim-top').scrollWidth - q('.slim-top').clientWidth : 0),
    tags: Array.from(c.querySelectorAll('.stag')).map(x => x.textContent.trim()),
    kakaoBtn: q('[data-act="kakao"]') ? q('[data-act="kakao"]').textContent.replace(/\s+/g, ' ').trim() : '',
    stats: q('.slim-stats') ? q('.slim-stats').textContent.replace(/\s+/g, ' ').trim() : '',
    nosLab: q('.slim-nos .cn-lab') ? q('.slim-nos .cn-lab').textContent.trim() : '',
    nosCount: c.querySelectorAll('.slim-nos .cn').length,
    nosTxt: Array.from(c.querySelectorAll('.slim-nos .cn')).map(x => x.textContent.replace(/\s+/g, ' ').trim()).join(' | '),
    nosFontB: cnB ? parseFloat(getComputedStyle(cnB).fontSize) : 0,
    nosFontI: cnI ? parseFloat(getComputedStyle(cnI).fontSize) : 0,
    nosPillH: nosEl && nosEl.querySelector('.cn') ? Math.round(nosEl.querySelector('.cn').getBoundingClientRect().height) : 0,
    nosOverflow: nosEl ? (nosEl.scrollWidth - nosEl.clientWidth) : 0,
    addrTxt: addrBtn ? addrBtn.textContent.replace(/\s+/g, ' ').trim() : '',
    addrBox: rect(addrBtn), addrDbid: addrBtn ? addrBtn.getAttribute('data-dbid') : '',
    inputs: c.querySelectorAll('input:not(.ckin), textarea').length,
    addrFormBtns: c.querySelectorAll('[data-act="save-addr"], [data-act="copy-addr"], [data-act="del-addr"], [data-act="undo-addr"], [data-act="ok-addr"]').length,
    ckDisabled: !!q('.ckin') && q('.ckin').disabled
  };
})"""


def cards(page):
    return page.evaluate(CARDS_JS)


def card(page, name):
    for c in cards(page):
        if c["name"] == name:
            return c
    return None


def click_card_btn(page, name, act):
    page.evaluate(r"""([name, act]) => {
      const cs = Array.from(document.querySelectorAll('#custList .cust'));
      const c = cs.find(x => x.querySelector('.cust-name').textContent.trim() === name);
      if (!c) throw new Error('no card ' + name);
      const b = c.querySelector('[data-act="' + act + '"]');
      if (!b) throw new Error('no btn ' + act);
      b.click();
    }""", [name, act])
    page.wait_for_timeout(360)


def click_card_check(page, name):
    page.evaluate(r"""(name) => {
      const cs = Array.from(document.querySelectorAll('#custList .cust'));
      const c = cs.find(x => x.querySelector('.cust-name').textContent.trim() === name);
      if (!c) throw new Error('no card ' + name);
      c.querySelector('.ckin').click();
    }""", name)
    page.wait_for_timeout(220)


BAR_JS = r"""() => {
  const q = (s) => document.querySelector(s);
  const r = (el) => { if (!el) return null; const b = el.getBoundingClientRect();
    return {x: Math.round(b.x), right: Math.round(b.right), y: Math.round(b.y), h: Math.round(b.height),
            w: Math.round(b.width), sw: el.scrollWidth, cw: el.clientWidth}; };
  const txt = (el) => el ? el.textContent.replace(/\s+/g, ' ').trim() : '';
  const keep = q('#cjSelKeep'), del = q('#cjSelDel'), undo = q('#cjCardUndo'), arc = q('#cjArchive');
  const all = q('#cjAll'), go = q('#cjGo'), bar = q('#cjBar');
  return {
    bar: r(bar), allTxt: txt(all), pressed: all ? all.getAttribute('aria-pressed') : null,
    keep: r(keep), keepDis: keep.disabled, keepTxt: txt(keep),
    del: r(del), delDis: del.disabled, delTxt: txt(del),
    undo: r(undo), undoDis: undo.disabled, undoTxt: txt(undo),
    undoBg: undo ? getComputedStyle(undo).backgroundColor : '',
    arc: r(arc), arcTxt: txt(arc),
    arcBadge: q('#arcCount') ? q('#arcCount').textContent.trim() : '', arcBadgeHidden: q('#arcCount') ? q('#arcCount').hidden : null,
    go: r(go), goDis: go.disabled, goTxt: txt(go),
    toast: txt(q('#cjToast')), toastOn: !!q('#cjToast') && q('#cjToast').classList.contains('on'),
    count: txt(q('#custCount')), dbCount: txt(q('#dbCount')),
    empty: q('#custList .empty') ? txt(q('#custList .empty')) : ''
  };
}"""


def bar(page):
    return page.evaluate(BAR_JS)


def tab_toast(page):
    return page.evaluate("""() => { const el = document.querySelector('#toast');
      return { on: el.classList.contains('on'), text: el.textContent }; }""")


def db_sheet_state(page):
    return page.evaluate(r"""() => {
      const q = (s) => document.querySelector(s);
      const txt = (el) => el ? el.textContent.replace(/\s+/g, ' ').trim() : '';
      const items = Array.from(document.querySelectorAll('#dbList .ab-item')).map(x => ({
        id: x.getAttribute('data-abid'), txt: txt(x), on: x.classList.contains('on'), sel: x.classList.contains('sel')
      }));
      const sheet = q('#dbSheet .sheet');
      const b = sheet ? sheet.getBoundingClientRect() : null;
      return {
        hidden: q('#dbSheet').hidden,
        count: txt(q('#dbSheetCount')), listCount: txt(q('#dbListCount')),
        text: q('#abText') ? q('#abText').value : '',
        textas: document.querySelectorAll('#dbSheet textarea').length,
        inputs: document.querySelectorAll('#dbSheet input').length,
        saveTxt: txt(q('#abSave')),
        okHidden: q('#abOk').hidden, okTxt: txt(q('#abOk')),
        items: items,
        sheetBox: b ? {x: Math.round(b.x), right: Math.round(b.right), w: Math.round(b.width), h: Math.round(b.height)} : null
      };
    }""")


def arc_sheet_state(page):
    return page.evaluate(r"""() => {
      const q = (s) => document.querySelector(s);
      const txt = (el) => el ? el.textContent.replace(/\s+/g, ' ').trim() : '';
      return {
        hidden: q('#arcSheet').hidden,
        items: Array.from(document.querySelectorAll('#arcList .arc-item')).map(x => txt(x)),
        backs: Array.from(document.querySelectorAll('#arcList .arc-back')).map(x => x.getAttribute('data-arcid'))
      };
    }""")


def addrdb_sig(st):
    return {n: [v.get("phone", ""), v.get("addr", ""), v.get("kakao", "")]
            for n, v in st["addrdb"].items()}


def main():
    for d in (SHOTS, LOGS, PREVIEW):
        os.makedirs(d, exist_ok=True)
    srv = serve()
    errs = []
    tmpdl = tempfile.mkdtemp(prefix="seori_v11_")
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()

            # ══════════════════════════════════════════════════════════
            # 정적 검사
            # ══════════════════════════════════════════════════════════
            src = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()
            sw = open(os.path.join(ROOT, "sw.js"), encoding="utf-8").read()
            ok("정적 — sw.js 캐시 버전이 seori-sales-v11", "const CACHE = 'seori-sales-v11';" in sw, "")
            ok("정적 — 1번 탭 인라인 수정(cell-in · editbar · tbl-hint · cellbtn)",
               'class="cell-in' in src and 'class="editbar"' in src and 'id="tblHint"' in src and 'cellbtn' in src, "")
            ok("정적 — 1번 탭 6자리 가격 열 너비(--tbl-cols ... 84px 42px · 320 72px 36px)",
               "34px minmax(0,1fr) minmax(0,0.9fr) 84px 42px" in src
               and "26px minmax(0,1fr) minmax(0,0.85fr) 72px 36px" in src, "")
            ok("정적 — 2번 탭 통합 1칸(#acctText textarea) · 4칸 폼(acctBank 등) 없음",
               'id="acctText"' in src and 'id="acctBank"' not in src and 'id="acctNo"' not in src
               and 'id="acctOwner"' not in src and 'id="acctNotice"' not in src, "")
            ok("정적 — 택배비 상수(SHIP_FEE 4000 · SHIP_FREE_FROM 50000) · 최종 입금액(#stmtFinal)",
               "var SHIP_FEE = 4000;" in src and "var SHIP_FREE_FROM = 50000;" in src and 'id="stmtFinal"' in src, "")
            ok("정적 — 3번 탭 주소 입력 폼 없음(afield · save-addr · del-addr · copy-addr 0)",
               'class="afield' not in src and 'data-act="save-addr"' not in src
               and 'data-act="del-addr"' not in src and 'data-act="copy-addr"' not in src, "")
            ok("정적 — 슬림 카드 · 큰 산 상품(.slim-nos .cn b 16px) · 주소록 자동 연결(dbFindByGroup)",
               'class="card cust slim"' in src and ".slim-nos .cn b{font-size:16px" in src
               and "function dbFindByGroup(g){" in src and 'class="linkbadge' in src, "")
            ok("정적 — 📒 고객 주소록 1칸(#abText textarea · abSave) · 📂 보관함(#arcSheet)",
               'id="abText"' in src and 'id="abSave"' in src and 'id="arcSheet"' in src, "")
            ok("정적 — archives 동기화(seori.archives.v1. · 'archives' · cleanDoc · watchColl)",
               "archives: 'seori.archives.v1.'" in src and "'archives'" in src
               and "seori.hiddenCards.v1." in src and "if (!CL.pending[kind][id]) return;" in src, "")
            ok("정적 — 하단 바 1줄(전체 선택·CJ) 2줄(선택 보관·선택 삭제·복구·보관함)",
               'id="cjSelKeep"' in src and 'id="cjSelDel"' in src and 'id="cjCardUndo"' in src
               and 'id="cjArchive"' in src and 'id="cjAll"' in src and 'id="cjGo"' in src, "")
            ok("정적 — 안전장치: confirmSheet · removeLocal entries 가드 · cloudDelete 가드 · 서버 빈 스냅샷 전체삭제 차단",
               'id="confirmSheet"' in src and "function removeLocal(kind, id, allowEntryDel){" in src
               and "entries 삭제 차단" in src and "entries 서버 삭제 차단" in src
               and "서버 entries 가 비어 보여도 이 기기 entries 를 동기화로 지우지 않음" in src
               and src.count("removeLocal('entries', ") == 4, src.count("removeLocal('entries', "))
            miss = i18n_missing()
            ok("정적 — 한·태·영 사전 누락 0건 (hub.html I18N)", not miss, miss)

            # ══════════════════════════════════════════════════════════
            # A. 1번 탭 — 인라인 수정 · 6자리 가격 (390)
            # ══════════════════════════════════════════════════════════
            ctxA, A = open_app(browser, seed=SEED_T1)
            A.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
            A.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
            A.wait_for_timeout(300)
            r0 = rows_of(A)
            ok("A 씨앗 — 오늘 12건 · 합계 355,000원",
               12 == len(r0) and "355,000원" in A.text_content("#topSum"),
               (len(r0), A.text_content("#topSum")))
            ok("A — 표 안내 한 줄 '칸을 누르면 그 자리에서 바로 고쳐요 · Enter 로 저장'",
               "칸을 누르면" in A.text_content("#tblHint") and "Enter 로 저장" in A.text_content("#tblHint"),
               A.text_content("#tblHint"))
            ok("A — 행마다 칸 수정 버튼 4개(번호·틱톡·카톡·가격) · ✏️ 수정 아이콘(.mini.ed) 0개 · 삭제 버튼은 남음",
               all(r["cellBtns"] == 4 and r["editIcons"] == 0 and r["delBtns"] == 1 for r in r0),
               [(r["no"], r["cellBtns"], r["editIcons"], r["delBtns"]) for r in r0[:3]])
            byNo = {r["no"]: r for r in r0}
            ok("A — 6자리 가격 #24 스텔라 120,000 · #16 플로라 135,000 이 말줄임 없이 온전히 (390)",
               byNo["24"]["pr"] == "120,000" and byNo["16"]["pr"] == "135,000"
               and all(r["priceSW"] <= r["priceCW"] + 1 for r in r0)
               and all(r["rowSW"] <= r["rowCW"] + 1 for r in r0),
               [(r["no"], r["pr"], r["priceSW"], r["priceCW"], r["rowSW"], r["rowCW"]) for r in r0 if r["priceSW"] > r["priceCW"] + 1])
            no_overflow(A, "390 1번 탭 처음")
            A.screenshot(path=os.path.join(PREVIEW, "v11_390_tab1_default.png"))
            A.screenshot(path=os.path.join(SHOTS, "v11_390_tab1.png"))

            # 인라인 수정 — 가격
            tab1_cell_click(A, "25", "price")
            e1 = next(r for r in rows_of(A) if r["no"] == "25")
            ok("★ #25 가격 칸을 탭하면 그 자리에서 입력칸(초록 테두리) · 값 12000 전체 선택 · 편집 바",
               e1["editing"] and e1["editField"] == "price" and e1["editVal"] == "12000"
               and "25번 가격 고치는 중" in e1["editbar"] and "저장" in e1["editbar"] and "취소" in e1["editbar"],
               e1)
            foc = A.evaluate("""() => { const i = document.querySelector('#todayList .cell-in');
              return i ? {focus: document.activeElement === i, sel: i.selectionStart === 0 && i.selectionEnd === i.value.length} : null; }""")
            ok("인라인 입력칸에 포커스 + 글자 전체 선택(바로 덮어쓰기)", foc and foc["focus"] and foc["sel"], foc)
            A.keyboard.type("13000")
            A.keyboard.press("Enter")
            A.wait_for_timeout(320)
            e2 = next(r for r in rows_of(A) if r["no"] == "25")
            top1 = A.text_content("#topSum")
            ok("★ 13000 → Enter 저장: #25 가격 13,000 으로 바뀌고 인라인 종료",
               e2["pr"] == "13,000" and not e2["editing"] and e2["editbar"] == "", e2)
            ok("저장 즉시 오늘 합계 반영 (355,000 → 356,000원)",
               "356,000원" in top1, top1)
            st = store(A)
            ok("저장소 entries.e25.price == 13000",
               st["entries"].get("e25", {}).get("price") == 13000, st["entries"].get("e25"))
            ok("저장 안내 메시지 '✏️ 25번 가격을 13,000원 으로 고쳤어요'",
               "25번 가격을 13,000원" in A.text_content("#inputMsg"), A.text_content("#inputMsg"))

            # 가격을 실제로 바꾸면 합계·정산서·고객분류표가 즉시 따라온다
            tab1_cell_click(A, "25", "price")
            A.keyboard.type("20000")
            A.keyboard.press("Enter")
            A.wait_for_timeout(320)
            ok("★ #25 가격 20,000 저장 → 오늘 합계 363,000원",
               "363,000원" in A.text_content("#topSum"), A.text_content("#topSum"))
            goto_tab(A, "statement")
            s_card = A.evaluate("""() => { const c = Array.from(document.querySelectorAll('#stmtList .stmt'))
              .find(x => x.querySelector('.cust-name').textContent.trim() === '올무');
              return c ? c.innerText.replace(/\\s+/g, ' ') : ''; }""")
            ok("저장 즉시 개인정산서 반영 — 올무 합계 35,000원 (15,000+20,000)",
               "35,000원" in s_card and "20,000원" in s_card, s_card)
            goto_tab(A, "customers")
            c_olmu = card(A, "올무")
            ok("저장 즉시 고객분류표 반영 — 올무 총 금액 35,000원 · 산 상품 #23·#25",
               c_olmu and "35,000원" in c_olmu["stats"] and "#23" in c_olmu["nosTxt"] and "(20,000)" in c_olmu["nosTxt"],
               c_olmu)
            goto_tab(A, "input")

            # Esc 취소
            tab1_cell_click(A, "24", "price")
            A.keyboard.type("999")
            A.keyboard.press("Escape")
            A.wait_for_timeout(300)
            e3 = next(r for r in rows_of(A) if r["no"] == "24")
            ok("★ 가격 칸에 999 치다가 Esc → 취소, 원래 120,000 그대로",
               e3["pr"] == "120,000" and not e3["editing"] and store(A)["entries"].get("e24", {}).get("price") == 120000, e3)

            # 취소 버튼
            tab1_cell_click(A, "24", "price")
            A.keyboard.type("555")
            A.evaluate("""() => document.querySelector('#todayList [data-act="edit-cancel"]').click()""")
            A.wait_for_timeout(260)
            e4 = next(r for r in rows_of(A) if r["no"] == "24")
            ok("취소 버튼 → 원래 값 유지", e4["pr"] == "120,000" and store(A)["entries"].get("e24", {}).get("price") == 120000, e4)

            # 틱톡 인라인 수정 (저장 버튼으로 저장)
            tab1_cell_click(A, "23", "tiktok")
            A.keyboard.type("올무2")
            A.evaluate("""() => document.querySelector('#todayList [data-act="edit-save"]').click()""")
            A.wait_for_timeout(320)
            e5 = next(r for r in rows_of(A) if r["no"] == "23")
            ok("★ #23 틱톡 '올무' → '올무2' 저장 버튼으로 저장 (한 행만 바뀜 · #25 올무는 그대로)",
               e5["tt"] == "올무2" and next(r for r in rows_of(A) if r["no"] == "25")["tt"] == "올무",
               (e5["tt"], next(r for r in rows_of(A) if r["no"] == "25")["tt"]))
            st = store(A)
            ok("저장소 — e23.tiktok == '올무2'",
               st["entries"].get("e23", {}).get("tiktok") == "올무2", st["entries"].get("e23"))

            # 카톡 인라인 수정 — 칸에서 바로 입력 (틱톡만 있는 고객에 카톡 등록)
            tab1_cell_click(A, "24", "kakao")
            A.keyboard.type("stella_k")
            A.keyboard.press("Enter")
            A.wait_for_timeout(360)
            r24k = next(r for r in rows_of(A) if r["no"] == "24")
            ok("★ #24 카톡 칸에 stella_k 입력 → Enter 저장 (인라인 종료 · 칸에 표시)",
               r24k["kk"] == "stella_k" and not r24k["editing"], r24k)
            st = store(A)
            ok("저장소 — e24.kakao == 'stella_k'",
               st["entries"].get("e24", {}).get("kakao") == "stella_k", st["entries"].get("e24"))

            # 번호 인라인 수정
            tab1_cell_click(A, "25", "no")
            A.keyboard.type("26")
            A.keyboard.press("Enter")
            A.wait_for_timeout(320)
            e7 = rows_of(A)
            ok("★ #25 번호 → 26 저장 · 다음 자동 번호도 27 로",
               any(r["no"] == "26" for r in e7) and not any(r["no"] == "25" for r in e7)
               and A.input_value("#inpNo") == "27",
               ([r["no"] for r in e7], A.input_value("#inpNo")))

            # ★ 번호 정렬 (#25000) — 표는 always 번호 내림차순: #14 를 99 로 고치면 맨 위로
            tab1_cell_click(A, "14", "no")
            A.keyboard.type("99")
            A.keyboard.press("Enter")
            A.wait_for_timeout(320)
            e7b = rows_of(A)
            ok("★ 번호를 99 로 고치면 번호 내림차순으로 맨 위에 제자리 정렬 (제일 오래된 등록이어도)",
               e7b[0]["no"] == "99" and [r["no"] for r in e7b][1:] == ["26", "24", "23", "22", "21", "20", "19", "18", "17", "16", "15"],
               [r["no"] for r in e7b])
            ok("번호 99 로 바꿔도 오늘 합계 그대로 (363,000원) · 저장소 반영",
               "363,000원" in A.text_content("#topSum") and store(A)["entries"].get("e14", {}).get("no") == 99,
               (A.text_content("#topSum"), store(A)["entries"].get("e14")))
            tab1_cell_click(A, "99", "no")
            A.keyboard.type("14")
            A.keyboard.press("Enter")
            A.wait_for_timeout(320)
            ok("번호 99 → 14 로 되돌리면 다시 원래 자리(맨 아래)",
               [r["no"] for r in rows_of(A)] == ["26", "24", "23", "22", "21", "20", "19", "18", "17", "16", "15", "14"],
               [r["no"] for r in rows_of(A)])

            # 다른 칸 탭 → 먼저 저장
            tab1_cell_click(A, "24", "price")
            A.keyboard.type("130000")
            tab1_cell_click(A, "24", "tiktok")
            A.wait_for_timeout(360)
            e8 = rows_of(A)
            r24 = next(r for r in e8 if r["no"] == "24")
            ok("★ 가격 입력 중 다른 칸(틱톡)을 탭하면 → 가격 먼저 저장(130,000)되고 틱톡 칸이 열린다",
               r24["pr"] == "130,000" and r24["editing"] and r24["editField"] == "tiktok"
               and store(A)["entries"].get("e24", {}).get("price") == 130000,
               (r24["pr"], r24["editing"], r24["editField"]))
            A.keyboard.press("Escape")
            A.wait_for_timeout(200)

            # 숫자 칸은 숫자만
            tab1_cell_click(A, "24", "price")
            A.keyboard.type("12a3b")
            v_in = A.evaluate("""() => document.querySelector('#todayList .cell-in').value""")
            ok("가격 칸은 숫자만 들어간다 (12a3b → 123)", v_in == "123", v_in)
            A.keyboard.press("Escape")
            A.wait_for_timeout(200)

            # 잘못된 값은 저장하지 않고 그대로
            tab1_cell_click(A, "24", "price")
            A.keyboard.type("0")
            A.keyboard.press("Enter")
            A.wait_for_timeout(260)
            e9 = next(r for r in rows_of(A) if r["no"] == "24")
            ok("가격 0 은 저장하지 않고 오류 안내 + 편집 유지",
               e9["editing"] and "1원 이상" in A.text_content("#inputMsg")
               and store(A)["entries"].get("e24", {}).get("price") == 130000,
               (e9["editing"], A.text_content("#inputMsg")))
            A.keyboard.press("Escape")
            A.wait_for_timeout(200)
            no_overflow(A, "390 1번 탭 인라인 수정 뒤")
            A.screenshot(path=os.path.join(PREVIEW, "v11_390_tab1_after.png"))
            ok("A 콘솔 오류 0", not [e for e in errs if "favicon" not in e],
               [e for e in errs if "favicon" not in e][:5])
            ctxA.close()

            # 320px — 6자리 가격 잘림 없음 · 넘침 0
            ctxA2, A2 = open_app(browser, width=320, height=720, seed=SEED_T1)
            A2.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
            A2.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
            A2.wait_for_timeout(300)
            r320 = rows_of(A2)
            b320 = {r["no"]: r for r in r320}
            ok("★ 320 — 120,000 · 135,000 6자리 가격 말줄임 없음 (가격 칸 scrollWidth ≤ clientWidth)",
               b320["24"]["pr"] == "120,000" and b320["16"]["pr"] == "135,000"
               and all(r["priceSW"] <= r["priceCW"] + 1 for r in r320)
               and all(r["rowSW"] <= r["rowCW"] + 1 for r in r320),
               [(r["no"], r["pr"], r["priceSW"], r["priceCW"]) for r in r320 if r["priceSW"] > r["priceCW"] + 1])
            no_overflow(A2, "320 1번 탭")
            ok("320 — '오늘 등록 내역' 제목 줄에 🔢 번호 정리 버튼이 넘침 없이 들어간다",
               A2.evaluate("""() => { const h = document.querySelector('#secToday .sec-h');
                 const b = document.querySelector('#btnNoSort');
                 return h.scrollWidth <= h.clientWidth + 1 && b && b.textContent.trim().indexOf('🔢') === 0
                   && b.getBoundingClientRect().right <= 320; }""")
               and [r["no"] for r in rows_of(A2)][0] == "25"
               and [r["no"] for r in rows_of(A2)][-1] == "14",
               A2.evaluate("""() => { const h = document.querySelector('#secToday .sec-h'); return {sw:h.scrollWidth, cw:h.clientWidth}; }"""))
            A2.screenshot(path=os.path.join(PREVIEW, "v11_320_tab1.png"))
            tab1_cell_click(A2, "24", "price")
            e320 = next(r for r in rows_of(A2) if r["no"] == "24")
            ok("320 — 인라인 수정칸도 잘림 없음 (편집 바·저장/취소 화면 안)",
               e320["editing"] and e320["editField"] == "price"
               and A2.evaluate("""() => { const b = document.querySelector('#todayList .editbar'); const r = b.getBoundingClientRect();
                 return r.right <= 320 && b.scrollWidth <= b.clientWidth + 1; }"""), e320)
            A2.screenshot(path=os.path.join(PREVIEW, "v11_320_tab1_edit.png"))
            A2.keyboard.press("Escape")
            ok("A2 콘솔 오류 0", not [e for e in errs if "favicon" not in e],
               [e for e in errs if "favicon" not in e][:5])
            ctxA2.close()

            # ══════════════════════════════════════════════════════════
            # B. 2번 탭 — 통합 안내문구 1칸 · 택배비 자동 (390)
            # ══════════════════════════════════════════════════════════
            ctxB, B = open_app(browser, seed=SEED_T2)
            B.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
            B.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
            goto_tab(B, "statement")
            B.wait_for_timeout(300)
            legacy_txt = "토스 1001-7004-5923\n예금주 김미희\n\n네 구매 감사합니다 -!\n5만원 이상 무배, 택배비는 0.4 추가입니당 !"
            ac0 = B.evaluate("""() => ({
              set: document.querySelector('#acctBar').classList.contains('set'),
              val: document.querySelector('#acctVal').textContent,
              sub: document.querySelector('#acctSub').textContent,
              expanded: document.querySelector('#acctBar').getAttribute('aria-expanded'),
              panelHidden: document.querySelector('#acctPanel').hidden,
              text: document.querySelector('#acctText').value
            })""")
            ok("★ 기존 은행·계좌·예금주·안내문구 → 통합 1칸 기본값으로 자연스럽게 마이그레이션",
               ac0["set"] and ac0["val"] == "토스 1001-7004-5923" and ac0["text"] == legacy_txt,
               ac0)
            ok("2번 탭 맨 위 통합 줄 — 접혀 있고 '정산서 복사에 그대로 붙어요' 안내",
               ac0["panelHidden"] and ac0["expanded"] == "false" and "그대로" in ac0["sub"], ac0)
            B.click("#acctBar")
            B.wait_for_timeout(280)
            ac1 = B.evaluate("""() => ({
              panelHidden: document.querySelector('#acctPanel').hidden,
              area: document.querySelector('#acctText').getBoundingClientRect().height,
              rows: document.querySelector('#acctText').getAttribute('rows'),
              inputs: document.querySelectorAll('#acctPanel input').length,
              areas: document.querySelectorAll('#acctPanel textarea').length,
              prev: document.querySelector('#acctPrev').textContent,
              right: Math.round(document.querySelector('#acctPanel').getBoundingClientRect().right)
            })""")
            ok("★ 줄을 누르면 큰 통합 textarea 1칸만 펼쳐진다 (다른 입력칸 0 · 높이 ≥ 150 · 미리보기 = 저장 문구 전체)",
               ac1["panelHidden"] is False and ac1["areas"] == 1 and ac1["inputs"] == 0
               and ac1["area"] >= 150 and ac1["prev"] == legacy_txt and ac1["right"] <= 390, ac1)
            B.screenshot(path=os.path.join(PREVIEW, "v11_390_tab2_acct_open.png"))
            B.click("#acctCancel")
            B.wait_for_timeout(200)

            st = B.evaluate("""() => ({
              total: document.querySelector('#stmtTotal').textContent,
              final: document.querySelector('#stmtFinal').textContent,
              count: document.querySelector('#stmtCount').textContent,
              people: document.querySelector('#stmtPeople').textContent
            })""")
            ok("★ 2번 탭 합계 — 상품 합계 184,000원 · 택배비 포함 입금 합계 196,000원 · 9건 · 5명",
               st["total"].replace(" ", "") == "184,000원" and st["final"].replace(" ", "") == "196,000원"
               and st["count"] == "9건" and st["people"] == "5명", st)

            sc = B.evaluate(r"""() => Array.from(document.querySelectorAll('#stmtList .stmt')).map(c => ({
              name: c.querySelector('.cust-name').textContent.trim(),
              totals: Array.from(c.querySelectorAll('.stmt-total')).map(x => x.innerText.replace(/\s+/g, ' ').trim()),
              ship: c.querySelector('.stmt-ship') ? c.querySelector('.stmt-ship').innerText.replace(/\s+/g, ' ').trim() : '',
              shipFree: c.querySelector('.stmt-ship') ? c.querySelector('.stmt-ship').classList.contains('free') : null,
              lines: Array.from(c.querySelectorAll('.lines li')).map(x => x.innerText.replace(/\s+/g, ' ').trim())
            }))""")
            byn = {c["name"]: c for c in sc}
            ok("★ 왕자(18,000) — 상품 합계 18,000원 · 택배비 + 4,000원 · 최종 입금액 22,000원",
               byn["왕자"]["totals"][0].endswith("18,000원") and "+ 4,000원" in byn["왕자"]["ship"]
               and byn["왕자"]["totals"][1].endswith("22,000원") and byn["왕자"]["shipFree"] is False, byn["왕자"])
            ok("★ ชมพู(55,000) — 무료배송 (0원) · 최종 입금액 55,000원",
               byn["ชมพู"]["ship"] == "📦 택배비 무료배송 (0원)" and byn["ชมพู"]["shipFree"] is True
               and byn["ชมพู"]["totals"][1].endswith("55,000원"), byn["ชมพู"])
            ok("★ 경계값 — 정확(50,000)은 무료배송 · 경계(49,000)는 + 4,000원 → 53,000원",
               byn["정확"]["ship"] == "📦 택배비 무료배송 (0원)" and byn["정확"]["totals"][1].endswith("50,000원")
               and "+ 4,000원" in byn["경계"]["ship"] and byn["경계"]["totals"][1].endswith("53,000원"),
               (byn["정확"], byn["경계"]))
            no_overflow(B, "390 2번 탭")
            B.screenshot(path=os.path.join(PREVIEW, "v11_390_tab2_default.png"), full_page=True)
            B.screenshot(path=os.path.join(SHOTS, "v11_390_tab2.png"), full_page=True)

            # 복사 문구 — 택배비 + 기존 안내문구 전체가 그대로
            t_wang = copy_stmt(B, 0)
            ok("★ 정산서 복사 — 상품 합계 · + 택배비 4,000원 · 최종 입금액 22,000원",
               "[왕자 정산서]" in t_wang and "상품 합계 18,000원 (3건)" in t_wang
               and "+ 택배비 4,000원" in t_wang and "최종 입금액 22,000원" in t_wang, t_wang)
            ok("★ 복사 문구 끝에 마이그레이션된 안내문구 전체가 그대로 붙는다 (※·🏦 없이)",
               t_wang.endswith(legacy_txt) and "※" not in t_wang and "🏦" not in t_wang, t_wang)
            B.wait_for_timeout(1800)
            t_free = copy_stmt(B, 1)
            ok("무료배송 고객 복사 문구 — 무료배송 (0원) · 최종 입금액 55,000원",
               "무료배송 (0원)" in t_free and "최종 입금액 55,000원" in t_free
               and "상품 합계 55,000원 (2건)" in t_free, t_free)

            # 통합 1칸 문구 수정·저장 → 그대로 복사에 붙는다
            B.click("#acctBar")
            B.wait_for_timeout(240)
            custom = "토스 1001-7004-5923 김미희\n택배비 4,000원 · 5만원 이상 무료배송\n입금 후 카톡으로 입금자명 남겨주세요 🙏"
            B.fill("#acctText", custom)
            B.wait_for_timeout(200)
            ok("입력하면 미리보기(=복사에 붙는 문구)가 그대로 따라온다",
               B.text_content("#acctPrev") == custom, B.text_content("#acctPrev"))
            B.click("#acctSave")
            B.wait_for_timeout(360)
            sv = B.evaluate("""() => ({
              panelHidden: document.querySelector('#acctPanel').hidden,
              set: document.querySelector('#acctBar').classList.contains('set'),
              val: document.querySelector('#acctVal').textContent,
              sub: document.querySelector('#acctSub').textContent,
              ls: JSON.parse(localStorage.getItem('seori.shopinfo.v1') || 'null'),
              toast: document.querySelector('#toast').textContent
            })""")
            ok("★ 수정 저장 — 이 기기에 text 하나로 저장 · 칸 접힘 · 첫 줄 요약 · 토스트",
               sv["panelHidden"] and sv["set"] and sv["val"] == "토스 1001-7004-5923 김미희"
               and sv["ls"] and sv["ls"].get("text") == custom
               and sv["toast"] == "입금 안내 문구 저장됨", sv)
            B.wait_for_timeout(1800)
            t_new = copy_stmt(B, 0)
            ok("★ 저장된 문구 전체가 정산서 복사에 그대로 붙는다",
               t_new.endswith(custom) and "최종 입금액 22,000원" in t_new, t_new)

            reload_to(B, "statement")
            B.wait_for_timeout(300)
            kept = B.evaluate("""() => ({val: document.querySelector('#acctVal').textContent,
              set: document.querySelector('#acctBar').classList.contains('set'),
              text: document.querySelector('#acctText').value})""")
            ok("새로고침해도 통합 문구 그대로",
               kept["set"] and kept["val"] == "토스 1001-7004-5923 김미희" and kept["text"] == custom, kept)

            # 비우기 — 마이그레이션된 옛 값이 되살아나지 않는다
            B.click("#acctBar")
            B.wait_for_timeout(240)
            B.fill("#acctText", "")
            B.click("#acctSave")
            B.wait_for_timeout(360)
            B.wait_for_timeout(1500)
            t_empty = copy_stmt(B, 0)
            ok("문구를 비우고 저장 → 복사에 다시 안 붙는다 (옛 4칸 값 부활 없음)",
               t_empty.endswith("최종 입금액 22,000원") and "토스" not in t_empty
               and not B.evaluate("() => document.querySelector('#acctBar').classList.contains('set')"),
               t_empty)
            t2st = tab_toast(B)
            ok("빈 문구 저장 토스트 '입금 안내 문구를 비웠어요'", t2st["text"] == "입금 안내 문구를 비웠어요", t2st)
            ok("B 콘솔 오류 0", not [e for e in errs if "favicon" not in e],
               [e for e in errs if "favicon" not in e][:5])
            ctxB.close()

            # ══════════════════════════════════════════════════════════
            # C. 3번 탭 — 슬림 카드 · 큰 산 상품 · 주소록 1칸 · 보관/삭제/복구 (390)
            # ══════════════════════════════════════════════════════════
            ctxC, C = open_app(browser, seed=SEED_T3)
            C.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
            C.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
            goto_tab(C, "customers")
            C.wait_for_timeout(300)

            c0 = cards(C)
            by0 = {c["name"]: c for c in c0}
            ok("C 씨앗 — 고객 카드 9명 (많이 산 순: 왕자 · ชมพู · แตงโม · kanya.n · 루루숑 · 올무 · 스텔라 · 싱글벙글 · 로망)",
               [c["name"] for c in c0] == ["왕자", "ชมพู", "แตงโม", "kanya.n", "루루숑", "올무", "스텔라", "싱글벙글", "로망"]
               and "92,000원" in C.text_content("#topSum"), [c["name"] for c in c0])
            ok("★ 카드 안 주소 입력 폼 완전 제거 — input/textarea 0개 · 주소 저장/복사/비우기 버튼 0개",
               all(c["inputs"] == 0 and c["addrFormBtns"] == 0 for c in c0),
               [(c["name"], c["inputs"], c["addrFormBtns"]) for c in c0[:3]])
            ok("★ 주소록 자동 연결 배지 — 왕자·ชมพู '✓ 주소 연결됨' 2명 / 나머지 7명 '주소록 미등록'",
               by0["왕자"]["badge"] == "✓ 주소 연결됨" and "ok" in by0["왕자"]["badgeCls"]
               and by0["ชมพู"]["badge"] == "✓ 주소 연결됨"
               and all(by0[n]["badge"] == "주소록 미등록" and "no" in by0[n]["badgeCls"]
                       for n in ("แตงโม", "kanya.n", "루루숑", "올무", "스텔라", "싱글벙글", "로망")),
               [(c["name"], c["badge"]) for c in c0])
            ok("★ 연결 카드에만 한 줄 요약 '📮 받는분 · 연락처 · 도로명주소' (왕자)",
               by0["왕자"]["addrTxt"].startswith("📮왕자 · 010-8842-1190 · (13561) 경기 성남시 분당구 판교역로 235 8층")
               and by0["왕자"]["addrTxt"].endswith("›") and by0["แตงโม"]["addrTxt"] == "", by0["왕자"]["addrTxt"])
            ok("★ 산 상품 크게 — 번호 16px · 금액 12.5px · 알약 높이 ≥ 24 (#24847)",
               all(c["nosFontB"] >= 15.5 and c["nosFontI"] >= 12 and c["nosPillH"] >= 24 for c in c0),
               [(c["name"], c["nosFontB"], c["nosFontI"], c["nosPillH"]) for c in c0[:3]])
            ok("산 상품 번호·금액 표시 — 왕자 '#10(5,000) | #13(8,000) | #14(5,000)'",
               by0["왕자"]["nosTxt"] == "#10(5,000) | #13(8,000) | #14(5,000)"
               and by0["왕자"]["nosLab"] == "산 상품" and by0["왕자"]["nosCount"] == 3, by0["왕자"]["nosTxt"])
            ok("★ 슬림 카드 — 왕자 카드 높이 ≤ 230px (예전 559px 의 1/3 수준) · 카드마다 💾 보관 · 🗑️ 삭제",
               by0["왕자"]["card"]["h"] <= 230 and all(c["keepTxt"] == "💾 보관" and c["delTxt"] == "🗑️ 삭제" for c in c0)
               and all(c["keepBox"]["right"] <= c["card"]["right"] and c["delBox"]["right"] <= c["card"]["right"]
                       and c["topOverflow"] <= 1 for c in c0),
               (by0["왕자"]["card"], by0["왕자"]["keepBox"], by0["왕자"]["delBox"]))
            ok("카드 안 카톡 버튼은 '✏️ 카톡 수정' (왕자) / '✏️ 카톡 등록' (แตงโม)",
               by0["왕자"]["kakaoBtn"] == "✏️ 카톡 수정" and by0["แตงโม"]["kakaoBtn"] == "✏️ 카톡 등록",
               (by0["왕자"]["kakaoBtn"], by0["แตงโม"]["kakaoBtn"]))

            b0 = bar(C)
            ok("★ 하단 바 첫 화면 — 전체 선택 · CJ (0건) 잠김 · 2줄 4버튼(선택 보관 · 선택 삭제 · 복구 · 보관함) 잠김",
               b0["allTxt"].endswith("전체 선택") and b0["goDis"] and "(0건)" in b0["goTxt"]
               and b0["keepDis"] and b0["keepTxt"] == "💾 선택 보관"
               and b0["delDis"] and b0["delTxt"] == "🗑️ 선택 삭제"
               and b0["undoDis"] and b0["undoTxt"] == "↩️ 복구"
               and b0["arcTxt"].startswith("📂 보관함") and b0["arcBadgeHidden"] is True,
               b0)
            ok("주소록 버튼 — '📒 고객 주소록 7명 ›'", "7명" in b0["dbCount"] and "고객 주소록" in C.text_content("#btnAddrDB"),
               (b0["dbCount"], C.text_content("#btnAddrDB")))
            no_overflow(C, "390 3번 탭 처음")
            C.screenshot(path=os.path.join(PREVIEW, "v11_390_tab3_default.png"), full_page=True)
            C.screenshot(path=os.path.join(SHOTS, "v11_390_tab3.png"), full_page=True)

            stC0 = store(C)
            sigDB0 = addrdb_sig(stC0)
            sigE0 = {k: (v.get("no"), v.get("tiktok"), v.get("kakao"), v.get("price")) for k, v in stC0["entries"].items()}
            ok("씨앗 — entries 11건 · addrdb 7명 · addrs 0 · hiddenCards 0 · archives 0",
               len(stC0["entries"]) == 11 and len(stC0["addrdb"]) == 7 and len(stC0["addrs"]) == 0
               and len(stC0["hiddenCards"]) == 0 and len(stC0["archives"]) == 0,
               (len(stC0["entries"]), len(stC0["addrdb"]), len(stC0["addrs"])))

            # ── 📮 요약 줄 탭 → 그 고객 주소록 열기 ─────────────────────────
            click_card_btn(C, "왕자", "open-addr")
            ds0 = db_sheet_state(C)
            ok("★ 📮 주소 요약 줄을 누르면 그 고객의 📒 고객 주소록이 열리고 주소가 칸에 올라온다",
               ds0["hidden"] is False and "왕자 010-8842-1190 (13561) 경기 성남시 분당구 판교역로 235 8층" == ds0["text"]
               and ds0["saveTxt"] == "💾 수정 저장",
               ds0)
            ok("📒 고객 주소록 — 큰 textarea 1칸만 (다른 input 0개) · 7명 목록",
               ds0["textas"] == 1 and ds0["inputs"] == 0 and len(ds0["items"]) == 7
               and any("왕자" in x["txt"] and "카드 연결됨" in x["txt"] for x in ds0["items"]), ds0)
            C.screenshot(path=os.path.join(PREVIEW, "v11_390_tab3_addrbook_edit.png"))
            C.click("#dbSheetX")
            C.wait_for_timeout(220)

            # ── 📒 주소록 1칸 붙여넣기 → 자동 파싱 · kanya.n 카드 자동 연결 ──
            C.click("#btnAddrDB")
            C.wait_for_timeout(250)
            C.fill("#abText", "kanya.n 010-9999-0000 (06234) 서울 강남구 테헤란로 123 4층")
            C.wait_for_timeout(150)
            C.click("#abSave")
            C.wait_for_timeout(400)
            ds1 = db_sheet_state(C)
            ok("★ 한 줄 붙여넣기 → 저장 배너 '✅ 저장했어요 · kanya.n 고객 카드에 주소가 자동 연결됐어요'",
               ds1["okHidden"] is False
               and ds1["okTxt"] == "✅ 저장했어요 · kanya.n 고객 카드에 주소가 자동 연결됐어요", ds1)
            ok("주소록 목록 맨 위 — 'kanya.n ✓ kanya.n 카드 연결됨' · 8명",
               ds1["count"] == "8명" and "kanya.n" in ds1["items"][0]["txt"]
               and "카드 연결됨" in ds1["items"][0]["txt"] and ds1["items"][0]["on"], ds1["items"][0])
            stC1 = store(C)
            kd = stC1["addrdb"].get("kanya.n")
            ok("저장소 addrdb — kanya.n 010-9999-0000 (06234) 서울 강남구 테헤란로 123 4층 (이름·전화·우편번호·주소 자동 분리)",
               kd and kd.get("phone") == "010-9999-0000"
               and kd.get("addr") == "(06234) 서울 강남구 테헤란로 123 4층"
               and kd.get("ts"), kd)
            C.screenshot(path=os.path.join(PREVIEW, "v11_390_tab3_addrbook_saved.png"))
            C.click("#dbSheetX")
            C.wait_for_timeout(250)
            ck = card(C, "kanya.n")
            ok("★ 시트를 닫으면 kanya.n 카드가 '✓ 주소 연결됨' + 📮 한 줄 요약으로 바뀌어 있다",
               ck["badge"] == "✓ 주소 연결됨" and ck["linked"] == "1"
               and ck["addrTxt"].startswith("📮kanya.n · 010-9999-0000 · (06234) 서울 강남구 테헤란로 123 4층")
               and ck["addrTxt"].endswith("›"), ck)
            ok("주소록 8명으로 카운트 갱신 · entries 11건·판매 내역 그대로",
               "8명" in bar(C)["dbCount"] and len(store(C)["entries"]) == 11, bar(C)["dbCount"])

            # ── 여러 명 한 번에(줄바꿈·탭) → 자동 파싱 저장 ─────────────────
            C.click("#btnAddrDB")
            C.wait_for_timeout(250)
            C.fill("#abText", "새손님 010-1111-2222 (06234) 서울 강남구 테헤란로 9\n탭손님\t010-3333-4444\t(04123) 서울 마포구 월드컵북로 12 2층")
            C.click("#abSave")
            C.wait_for_timeout(420)
            stC2 = store(C)
            ok("여러 명 줄바꿈·탭 붙여넣기도 자동 파싱 저장 (새손님 · 탭손님 추가 → 주소록 10명)",
               stC2["addrdb"].get("새손님", {}).get("phone") == "010-1111-2222"
               and stC2["addrdb"].get("새손님", {}).get("addr") == "(06234) 서울 강남구 테헤란로 9"
               and stC2["addrdb"].get("탭손님", {}).get("phone") == "010-3333-4444"
               and stC2["addrdb"].get("탭손님", {}).get("addr") == "(04123) 서울 마포구 월드컵북로 12 2층"
               and db_sheet_state(C)["count"] == "10명",
               (stC2["addrdb"].get("새손님"), stC2["addrdb"].get("탭손님"), db_sheet_state(C)["count"]))

            # ── 저장된 목록에서 개별 수정 ────────────────────────────────
            C.evaluate(r"""() => {
              const b = Array.from(document.querySelectorAll('#dbList .ab-item'))
                .find(x => x.querySelector('.abi-n').textContent.trim() === 'kanya.n');
              b.click();
            }""")
            C.wait_for_timeout(250)
            ds2 = db_sheet_state(C)
            ok("목록에서 kanya.n 을 누르면 칸에 올라오고 '💾 수정 저장' 으로 바뀐다",
               ds2["text"].startswith("kanya.n 010-9999-0000") and ds2["saveTxt"] == "💾 수정 저장", ds2["text"])
            C.fill("#abText", "kanya.n 010-7777-8888 (06234) 서울 강남구 테헤란로 123 4층")
            C.click("#abSave")
            C.wait_for_timeout(400)
            stC3 = store(C)
            ok("★ 개별 수정 저장 — kanya.n 연락처가 010-7777-8888 로 바뀌고 카드 요약도 즉시 갱신",
               stC3["addrdb"].get("kanya.n", {}).get("phone") == "010-7777-8888"
               and "010-7777-8888" in card(C, "kanya.n")["addrTxt"]
               and len(stC3["addrdb"]) == 10,
               (stC3["addrdb"].get("kanya.n"), card(C, "kanya.n")["addrTxt"]))
            C.click("#dbSheetX")
            C.wait_for_timeout(250)

            # ── 💾 보관 → 📂 보관함 → 꺼내기 ──────────────────────────────
            click_card_btn(C, "로망", "keep-card")
            c_k1 = cards(C)
            b_k1 = bar(C)
            ok("★ 💾 보관 → 로망 카드가 목록에서 빠지고(8명) 보관함 배지 1",
               [c["name"] for c in c_k1] == ["왕자", "ชมพู", "แตงโม", "kanya.n", "루루숑", "올무", "스텔라", "싱글벙글"]
               and b_k1["arcBadge"] == "1" and b_k1["arcBadgeHidden"] is False, (b_k1["arcBadge"], [c["name"] for c in c_k1]))
            ts = tab_toast(C)
            ok("보관 토스트 '로망 카드를 보관함에 넣었어요 · 📂 보관함에서 꺼낼 수 있어요'",
               "로망 카드를 보관함에 넣었어요" in ts["text"] and ts["on"], ts)
            stK1 = store(C)
            arcs1 = list(stK1["archives"].values())
            ok("저장소 archives 1건 (로망 · ids [e20] · t 로망) · entries 11건 그대로",
               len(arcs1) == 1 and arcs1[0].get("name") == "로망" and arcs1[0].get("ids") == ["e20"]
               and len(stK1["entries"]) == 11, arcs1)
            C.click("#cjArchive")
            C.wait_for_timeout(280)
            as1 = arc_sheet_state(C)
            ok("★ 📂 보관함 시트 — '로망 총 구매 1건 · 5,000원' + 꺼내기",
               as1["hidden"] is False and len(as1["items"]) == 1
               and "로망" in as1["items"][0] and "총 구매 1건 · 5,000원" in as1["items"][0]
               and "꺼내기" in as1["items"][0], as1)
            C.screenshot(path=os.path.join(PREVIEW, "v11_390_tab3_archive.png"))
            C.click("#arcList .arc-back")
            C.wait_for_timeout(380)
            ok("★ 꺼내기 → 로망 카드가 고객분류표 맨 아래에 다시 (9명) · 보관함 배지 숨김 · archives 0",
               [c["name"] for c in cards(C)][-1] == "로망" and len(cards(C)) == 9
               and bar(C)["arcBadgeHidden"] is True and len(store(C)["archives"]) == 0,
               ([c["name"] for c in cards(C)], bar(C)["arcBadgeHidden"]))
            C.click("#arcSheetX")
            C.wait_for_timeout(200)

            # ── 보관은 새 판매가 들어와도 그대로 (시안 규칙) ─────────────────
            click_card_btn(C, "스텔라", "keep-card")
            goto_tab(C, "input")
            C.fill("#inpTikTok", "스텔라")
            C.click("#priceBtns .price[data-price='5000']")
            C.click("#btnSubmit")
            C.wait_for_timeout(420)
            goto_tab(C, "customers")
            ok("보관한 스텔라로 새 판매가 들어와도 보관 유지 (카드 8명 · archives 1)",
               card(C, "스텔라") is None and len(cards(C)) == 8 and len(store(C)["archives"]) == 1,
               ([c["name"] for c in cards(C)], len(store(C)["archives"])))

            # ── 🗑️ 삭제 · ↩️ 복구 (개별 & 선택) ───────────────────────────
            click_card_btn(C, "올무", "del-card")
            ok("★ 🗑️ 삭제 → 올무 카드 사라짐(7명) · ↩️ 복구 활성 · hiddenCards 1",
               card(C, "올무") is None and len(cards(C)) == 7
               and bar(C)["undoDis"] is False and len(store(C)["hiddenCards"]) == 1,
               ([c["name"] for c in cards(C)], bar(C)["undoDis"]))
            C.click("#cjCardUndo")
            C.wait_for_timeout(380)
            ok("★ ↩️ 복구 → 올무 카드가 원래 자리로 돌아온다 (8명) · hiddenCards 0",
               [c["name"] for c in cards(C)] == ["왕자", "ชมพู", "แตงโม", "kanya.n", "루루숑", "올무", "싱글벙글", "로망"]
               and len(store(C)["hiddenCards"]) == 0 and bar(C)["undoDis"] is True,
               [c["name"] for c in cards(C)])

            # ── 전체 선택 → CJ 송장 엑셀 (주소 완성: 왕자 · ชมพู · kanya.n = 3건) ──
            C.click("#cjAll")
            C.wait_for_timeout(280)
            b_all = bar(C)
            ok("★ 전체 선택 → CJ 송장 엑셀 (3건) — 📒 주소록에서 주소가 연결된 완성 주소만 · 선택 보관/선택 삭제 활성",
               b_all["pressed"] == "true" and b_all["goDis"] is False and "(3건)" in b_all["goTxt"]
               and b_all["keepDis"] is False and b_all["delDis"] is False
               and b_all["keepTxt"] == "💾 선택 보관" and b_all["delTxt"] == "🗑️ 선택 삭제",
               b_all)
            no_overflow(C, "390 전체 선택")
            C.screenshot(path=os.path.join(PREVIEW, "v11_390_tab3_all_selected.png"), full_page=True)
            with C.expect_download() as di:
                C.click("#cjGo")
            dl = di.value
            dl_path = os.path.join(tmpdl, "v11_cj.xlsx")
            dl.save_as(dl_path)
            C.wait_for_timeout(300)
            _, rows = read_xlsx(dl_path)
            ok("★ CJ 송장 엑셀 — 머리글 + 3줄 (왕자 · ชมพู · kanya.n) · 주소록 주소 사용",
               len(rows) == 4 and [r[21] for r in rows[1:]] == ["왕자", "ชมพู", "kanya.n"]
               and rows[1][23] == "13561" and rows[3][24] == "서울 강남구 테헤란로 123 4층",
               ([r[21] for r in rows[1:]], rows[1][23:25], rows[3][23:25]))
            ok("CJ 내려받기 안내 — '3장 내려받았어요' · 덜 찬 5명은 빼고",
               "3장 내려받았어요" in bar(C)["toast"] and "5명은 빼고" in bar(C)["toast"], bar(C)["toast"])

            # ── 선택 보관 (싱글벙글 · 루루숑) ───────────────────────────────
            C.click("#cjAll")   # 전체 해제
            C.wait_for_timeout(240)
            click_card_check(C, "싱글벙글")
            click_card_check(C, "루루숑")
            b_sel = bar(C)
            ok("2명 체크 — 선택 보관 · 선택 삭제 활성",
               b_sel["keepDis"] is False and b_sel["delDis"] is False, b_sel)
            C.click("#cjSelKeep")
            C.wait_for_timeout(400)
            ok("★ 💾 선택 보관 → 싱글벙글 · 루루숑이 보관함으로 (카드 6명 · archives 3)",
               sorted(c["name"] for c in cards(C)) == sorted(["왕자", "ชมพู", "แตงโม", "kanya.n", "올무", "로망"])
               and len(store(C)["archives"]) == 3 and bar(C)["arcBadge"] == "3",
               ([c["name"] for c in cards(C)], len(store(C)["archives"]), bar(C)["arcBadge"]))

            # ── 새로고침 후 유지 (보관 · 삭제 · 보관함) ─────────────────────
            click_card_btn(C, "올무", "del-card")
            reload_to(C, "customers")
            C.wait_for_timeout(300)
            ok("★ 새로고침 뒤에도 보관(3명)·삭제(1명) 유지 — 카드 5명 · 보관함 배지 3 · ↩️ 복구 활성",
               sorted(c["name"] for c in cards(C)) == sorted(["왕자", "ชมพู", "แตงโม", "kanya.n", "로망"])
               and bar(C)["arcBadge"] == "3" and bar(C)["undoDis"] is False
               and len(store(C)["archives"]) == 3 and len(store(C)["hiddenCards"]) == 1,
               ([c["name"] for c in cards(C)], bar(C)["arcBadge"], bar(C)["undoDis"]))

            # ── 삭제된 고객으로 새 판매 → 카드 다시 등장 (v10 회귀) ─────────
            goto_tab(C, "input")
            C.fill("#inpTikTok", "올무")
            C.click("#priceBtns .price[data-price='5000']")
            C.click("#btnSubmit")
            C.wait_for_timeout(420)
            goto_tab(C, "customers")
            ok("삭제한 올무로 새 판매를 넣으면 카드가 다시 보인다 (hiddenCards 0 · 카드 6명)",
               card(C, "올무") is not None and len(store(C)["hiddenCards"]) == 0 and len(cards(C)) == 6,
               (card(C, "올무") is not None, len(store(C)["hiddenCards"]), [c["name"] for c in cards(C)]))

            # ── 선택 삭제 → ↩️ 복구 ────────────────────────────────────────
            click_card_check(C, "ชมพู")
            click_card_check(C, "올무")
            C.click("#cjSelDel")
            C.wait_for_timeout(400)
            ok("★ 🗑️ 선택 삭제 → 체크한 2명(ชมพู · 올무)이 사라진다 (카드 4명 · hiddenCards 2)",
               sorted(c["name"] for c in cards(C)) == sorted(["왕자", "แตงโม", "kanya.n", "로망"])
               and len(store(C)["hiddenCards"]) == 2, [c["name"] for c in cards(C)])
            C.click("#cjCardUndo")
            C.wait_for_timeout(400)
            ok("★ ↩️ 복구 → 2명 모두 되살아난다 (카드 6명 · hiddenCards 0)",
               sorted(c["name"] for c in cards(C)) == sorted(["왕자", "ชมพู", "แตงโม", "kanya.n", "올무", "로망"])
               and len(store(C)["hiddenCards"]) == 0, [c["name"] for c in cards(C)])

            # 판매 내역은 그대로
            stC9 = store(C)
            ok("보관·삭제를 해도 판매 내역(entries)은 그대로 13건 (스텔라·올무 추가분 포함) · 오늘 합계 102,000원",
               len(stC9["entries"]) == 13 and "102,000원" in C.text_content("#topSum"),
               (len(stC9["entries"]), C.text_content("#topSum")))
            ok("고객 주소록(addrdb)은 보관·삭제로 바뀌지 않는다",
               stC9["addrdb"].get("왕자", {}).get("addr") == ORIG_T3["왕자"]["addr"]
               and stC9["addrdb"].get("ชมพู", {}).get("addr") == ORIG_T3["ชมพู"]["addr"]
               and len([v for v in stC9["addrdb"].values()
                        if str(v.get("addr") or "").strip() or str(v.get("phone") or "").strip()]) == 10, "")
            ok("C 콘솔 오류 0", not [e for e in errs if "favicon" not in e],
               [e for e in errs if "favicon" not in e][:5])
            ctxC.close()

            # ══════════════════════════════════════════════════════════
            # D. 옛 addrs → addrdb 병합 (호환 유지)
            # ══════════════════════════════════════════════════════════
            ctxD, D = open_app(browser, seed=SEED_LEGACY)
            D.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
            D.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
            goto_tab(D, "customers")
            D.wait_for_timeout(350)
            cmin = card(D, "민지")
            stD = store(D)
            ok("★ 옛 addrs 주소가 addrdb 로 병합 — 민지 카드가 '✓ 주소 연결됨' + 📮 요약",
               cmin and cmin["badge"] == "✓ 주소 연결됨" and cmin["linked"] == "1"
               and "010-1234-5678" in cmin["addrTxt"], cmin)
            ok("병합 결과 — addrdb 에 민지 (phone·addr) · addrs 원본은 그대로 남아 있다",
               stD["addrdb"].get("민지", {}).get("phone") == "010-1234-5678"
               and stD["addrdb"].get("민지", {}).get("addr") == "(06234) 서울 강남구 테헤란로 123 4층"
               and "t:민지" in stD["addrs"], (stD["addrdb"].get("민지"), list(stD["addrs"].keys())))
            ok("주소 없는 도윤은 '주소록 미등록' 그대로",
               card(D, "도윤")["badge"] == "주소록 미등록" and card(D, "도윤")["linked"] == "0",
               card(D, "도윤"))
            ok("D 콘솔 오류 0", not [e for e in errs if "favicon" not in e],
               [e for e in errs if "favicon" not in e][:5])
            ctxD.close()

            # ══════════════════════════════════════════════════════════
            # E. 320px — 3번 탭 · 주소록 시트 · 보관함
            # ══════════════════════════════════════════════════════════
            ctxE, E = open_app(browser, width=320, height=720, seed=SEED_T3)
            E.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
            E.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
            goto_tab(E, "customers")
            E.wait_for_timeout(300)
            no_overflow(E, "320 3번 탭 처음")
            c320 = cards(E)
            ok("320 — 카드 9명 · 모든 카드 버튼·산 상품 알약 카드 안에 (넘침 0 · 제목 줄 넘침 0)",
               len(c320) == 9 and all(c["nosOverflow"] <= 1 and c["topOverflow"] <= 1
                                      and c["keepBox"]["right"] <= c["card"]["right"]
                                      and c["delBox"]["right"] <= c["card"]["right"] and c["card"]["right"] <= 320
                                      for c in c320),
               [(c["name"], c["nosOverflow"], c["topOverflow"], c["keepBox"], c["card"]) for c in c320[:3]])
            ok("320 — 산 상품 글자 크기 유지 (번호 ≥ 15px)",
               all(c["nosFontB"] >= 14.5 for c in c320), [(c["name"], c["nosFontB"]) for c in c320[:2]])
            E.screenshot(path=os.path.join(PREVIEW, "v11_320_tab3_default.png"), full_page=True)

            E.click("#cjAll")
            E.wait_for_timeout(260)
            b320 = bar(E)
            ok("320 — 하단 바 4버튼(선택 보관·선택 삭제·복구·보관함) 한 줄에 안에 들어옴 (넘침 0)",
               b320["keep"]["right"] <= b320["bar"]["right"] and b320["del"]["right"] <= b320["bar"]["right"]
               and b320["undo"]["right"] <= b320["bar"]["right"] and b320["arc"]["right"] <= b320["bar"]["right"]
               and b320["keep"]["sw"] <= b320["keep"]["cw"] + 1 and b320["del"]["sw"] <= b320["del"]["cw"] + 1
               and b320["undo"]["sw"] <= b320["undo"]["cw"] + 1 and b320["arc"]["sw"] <= b320["arc"]["cw"] + 1,
               b320)
            no_overflow(E, "320 전체 선택")
            E.screenshot(path=os.path.join(PREVIEW, "v11_320_tab3_selected.png"), full_page=True)

            E.click("#btnAddrDB")
            E.wait_for_timeout(280)
            ds320 = db_sheet_state(E)
            ok("320 — 📒 고객 주소록 시트가 화면 폭 안 (넘침 0) · textarea 1칸",
               ds320["hidden"] is False and ds320["sheetBox"]["x"] >= 0 and ds320["sheetBox"]["right"] <= 320
               and ds320["textas"] == 1, ds320["sheetBox"])
            no_overflow(E, "320 주소록 시트")
            E.screenshot(path=os.path.join(PREVIEW, "v11_320_tab3_addrbook.png"))
            E.click("#dbSheetX")
            E.wait_for_timeout(200)

            # 2번 탭 320
            goto_tab(E, "statement")
            E.wait_for_timeout(300)
            no_overflow(E, "320 2번 탭")
            E.screenshot(path=os.path.join(PREVIEW, "v11_320_tab2.png"), full_page=True)
            ok("E 콘솔 오류 0", not [e for e in errs if "favicon" not in e],
               [e for e in errs if "favicon" not in e][:5])
            ctxE.close()

            # ══════════════════════════════════════════════════════════
            # F. 회귀 — 판매 등록·천원 단위·카톡 양자택일·단골·가격·마감·매출 탭·검색
            # ══════════════════════════════════════════════════════════
            ctxF, F = open_app(browser, seed=SEED_T3)
            F.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
            F.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
            F.wait_for_timeout(300)
            ok("F 씨앗 — 단골 칩(많이 산 순) · 순번 자동 21",
               ["왕자", "ชมพู", "kanya.n", "แตงโม", "루루숑", "올무", "스텔라", "싱글벙글", "로망", "남탄"] == F.evaluate(
                   """() => Array.from(document.querySelectorAll('#regChips .chip .nm')).map(x => x.textContent.trim())""")
               and F.input_value("#inpNo") == "21",
               F.evaluate("""() => Array.from(document.querySelectorAll('#regChips .chip .nm')).map(x => x.textContent.trim())"""))

            # 한 줄 판매 등록 — 천원 단위(5 → 5,000) · 순번 +1
            F.evaluate("""() => { const c = Array.from(document.querySelectorAll('#regChips .chip'))
              .find(x => x.querySelector('.nm').textContent.trim() === '남탄'); c.click(); }""")
            F.wait_for_timeout(200)
            F.fill("#inpPrice", "5")
            F.click("#btnSubmit")
            F.wait_for_timeout(420)
            ok("회귀 — 등록: 천원 단위 5 → 5,000원 · 남탄 · 21번 · 오늘 합계 97,000원 · 다음 번호 22",
               "등록됐어요" in F.text_content("#inputMsg") and "5,000원" in F.text_content("#inputMsg")
               and "97,000원" in F.text_content("#topSum") and F.input_value("#inpNo") == "22",
               (F.text_content("#inputMsg"), F.text_content("#topSum"), F.input_value("#inpNo")))
            r_new = rows_of(F)[0]
            ok("등록한 행이 맨 위에 — 21번 남탄 5,000", r_new["no"] == "21" and r_new["tt"] == "남탄" and r_new["pr"] == "5,000", r_new)

            # 카톡 중복 — 양자택일 시트
            F.fill("#inpTikTok", "왕자")
            F.fill("#inpKakao", "다른카톡")
            F.click("#priceBtns .price[data-price='10000']")
            F.click("#btnSubmit")
            F.wait_for_timeout(380)
            dup = F.evaluate("""() => ({hidden: document.querySelector('#dupSheet').hidden,
              title: document.querySelector('#dupTitle').textContent, a: document.querySelector('#dupAK').textContent,
              b: document.querySelector('#dupBK').textContent})""")
            ok("회귀 — 카톡이 2개면 양자택일 시트(기존 공주 vs 새로 다른카톡)",
               dup["hidden"] is False and "왕자" in dup["title"]
               and dup["a"] == "공주" and dup["b"] == "다른카톡", dup)
            F.click("#dupA")
            F.wait_for_timeout(380)
            ok("기존 유지 선택 → 시트 닫힘 · 왕자 새 행도 카톡 공주로",
               F.evaluate("() => document.querySelector('#dupSheet').hidden"), "")
            F.wait_for_timeout(200)
            stF = store(F)
            w_rows = [v for v in stF["entries"].values() if v.get("tiktok") == "왕자"]
            ok("왕자 entries 4건 모두 카톡 '공주' · 합계 28,000원",
               len(w_rows) == 4 and all(v.get("kakao") == "공주" for v in w_rows)
               and sum(int(v.get("price", 0)) for v in w_rows) == 28000,
               [(v.get("no"), v.get("kakao"), v.get("price")) for v in w_rows])

            # 단골 초기화 (v8) — 칩 0개 · 판매 내역 그대로
            F.click("#btnRegReset")
            F.wait_for_timeout(400)
            chip_n = F.evaluate("() => document.querySelectorAll('#regChips .chip').length")
            ok("회귀 — 단골 초기화 → 칩 0개 · 판매 내역 그대로(13건)",
               chip_n == 0 and len(store(F)["entries"]) == 13 and "단골" in tab_toast(F)["text"],
               (chip_n, len(store(F)["entries"]), tab_toast(F)))

            # 자주 쓰는 가격 편집
            F.click("#btnPriceEdit")
            F.wait_for_timeout(250)
            F.evaluate("""() => { const ins = document.querySelectorAll('#priceBtns .price-in');
              ins[0].value = '4'; ins[1].value = '12000'; ins[0].dispatchEvent(new Event('input', {bubbles: true}));
              ins[1].dispatchEvent(new Event('input', {bubbles: true})); }""")
            F.click("#btnPriceSave")
            F.wait_for_timeout(300)
            prices = F.evaluate("""() => Array.from(document.querySelectorAll('#priceBtns .price')).map(x => x.textContent.trim())""")
            ok("회귀 — 자주 쓰는 가격 편집 저장 (4 → 4,000 · 12,000)",
               prices[0] == "4,000" and prices[1] == "12,000", prices)

            # 고객분류표 검색
            goto_tab(F, "customers")
            F.wait_for_timeout(300)
            F.fill("#custSearch", "kanya")
            F.wait_for_timeout(250)
            shown = F.evaluate("""() => Array.from(document.querySelectorAll('#custList .cust')).filter(c => !c.hidden)
              .map(c => c.querySelector('.cust-name').textContent.trim())""")
            ok("회귀 — 3번 탭 검색 'kanya' → kanya.n 한 명만 · '1명 찾음'",
               shown == ["kanya.n"] and "1명 찾음" in F.text_content("#custCount"), (shown, F.text_content("#custCount")))
            F.fill("#custSearch", "010-7712-4455")
            F.wait_for_timeout(250)
            shown2 = F.evaluate("""() => Array.from(document.querySelectorAll('#custList .cust')).filter(c => !c.hidden)
              .map(c => c.querySelector('.cust-name').textContent.trim())""")
            ok("회귀 — 주소록 전화번호로도 검색 (010-7712-4455 → ชมพู)",
               shown2 == ["ชมพู"], shown2)
            F.fill("#custSearch", "")
            F.wait_for_timeout(200)
            goto_tab(F, "input")

            # 저장 후 초기화 → 매출 탭 → 삭제/복구
            F.click("#btnCloseSave")
            F.wait_for_timeout(220)
            F.click("#btnCloseSaveYes")
            F.wait_for_timeout(160)
            cf_pre = F.evaluate("""() => ({hidden: document.querySelector('#confirmSheet').hidden,
              title: document.querySelector('#cfTitle').textContent,
              okDis: document.querySelector('#cfOk').disabled,
              entries: document.querySelectorAll('#todayList .entry').length})""")
            ok("★ 💾 저장 후 초기화 → 한 번 더 안전 확인 창('오늘 내역을 저장하고 비울까요?') · 확인 전에는 안 비워진다",
               cf_pre["hidden"] is False and "저장하고 비울까요" in cf_pre["title"]
               and cf_pre["entries"] == 13, cf_pre)
            F.wait_for_timeout(420)
            F.click("#cfOk")
            F.wait_for_timeout(450)
            ok("★ 확인을 누르면 💾 저장 후 초기화 → 오늘 내역 0건 · 오늘 합계 0원",
               0 == F.evaluate("() => document.querySelectorAll('#todayList .entry').length")
               and "0원" in F.text_content("#topSum"), F.text_content("#topSum"))
            goto_tab(F, "sales")
            dc = F.evaluate("""() => ({meta: document.querySelector('#dcMeta').textContent,
              total: document.querySelector('#dcTotal').textContent,
              rows: document.querySelectorAll('#dcList .dcrow').length})""")
            ok("회귀 — 📊 매출 탭에 마감 1회 저장 (13건 · 107,000원)",
               "1회 · 13건" in dc["meta"] and "107,000원" in dc["total"] and dc["rows"] == 1, dc)
            F.click("#dcList .dcdel")
            F.wait_for_timeout(350)
            ok("매출 회차 🗑️ 삭제 → 목록 비고 ↩️ 복구 활성",
               False == F.evaluate("() => document.querySelector('#btnDcRestore').disabled")
               and "아직 저장한 일매출이 없어요" in F.text_content("#dcList"), F.text_content("#dcList"))
            F.click("#btnDcRestore")
            F.wait_for_timeout(350)
            ok("↩️ 복구 → 매출 회차 돌아온다",
               F.evaluate("() => document.querySelectorAll('#dcList .dcrow').length") == 1, "")

            ok("F 콘솔 오류 0", not [e for e in errs if "favicon" not in e],
               [e for e in errs if "favicon" not in e][:5])
            ctxF.close()

            # ══════════════════════════════════════════════════════════
            # G. 안전장치 (#24884 · #24949) — 초기화는 직접 확인해야만 · 새로고침/탭 이동으로 절대 안 지워짐
            # ══════════════════════════════════════════════════════════
            ctxG, G = open_app(browser, seed=SEED_T2)
            G.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
            G.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
            G.wait_for_timeout(300)
            n_seed = len(store(G)["entries"])
            ok("G 씨앗 — entries 9건", n_seed == 9, n_seed)

            # 새로고침·탭 이동·재진입으로는 절대 지워지지 않는다
            for tab in ("statement", "customers", "sales", "input"):
                goto_tab(G, tab, 200)
            reload_to(G, "input")
            goto_tab(G, "statement", 200)
            goto_tab(G, "customers", 200)
            goto_tab(G, "input", 200)
            ok("★ 새로고침·탭 이동 여러 번에도 entries 9건 그대로",
               len(store(G)["entries"]) == 9 and len(rows_of(G)) == 9, len(store(G)["entries"]))

            # ── 🔢 번호 정리 (#25000) — 확인 창 → 1..N 재정렬 ─────────────────
            nos_before = [r["no"] for r in rows_of(G)]
            ok("G — 씨앗 번호는 내림차순 자동 정렬 (18 → 10 · 중간 빠진 번호 그대로)",
               nos_before == ["18", "17", "16", "15", "14", "13", "12", "11", "10"], nos_before)
            G.click("#btnNoSort")
            G.wait_for_timeout(160)
            cfr = G.evaluate("""() => ({hidden: document.querySelector('#confirmSheet').hidden,
              title: document.querySelector('#cfTitle').textContent,
              body: document.querySelector('#cfBody').textContent,
              okTxt: document.querySelector('#cfOk').textContent,
              okDis: document.querySelector('#cfOk').disabled})""")
            ok("★ 🔢 번호 정리 → 안전 확인 창('번호를 1부터 차례대로 다시 매길까요?') · 확인 전에는 번호 그대로",
               cfr["hidden"] is False and "번호를 1부터 차례대로" in cfr["title"]
               and "9건" in cfr["body"] and "1, 2, 3 … 9" in cfr["body"]
               and cfr["okTxt"] == "확인 — 번호 정리" and cfr["okDis"] is True
               and [r["no"] for r in rows_of(G)] == nos_before, cfr)
            G.screenshot(path=os.path.join(PREVIEW, "v11_390_confirm_renumber.png"))
            G.click("#cfCancel")
            G.wait_for_timeout(220)
            ok("번호 정리 취소 → 번호 그대로 (18→10)",
               G.evaluate("() => document.querySelector('#confirmSheet').hidden")
               and [r["no"] for r in rows_of(G)] == nos_before, [r["no"] for r in rows_of(G)])
            G.click("#btnNoSort")
            G.wait_for_timeout(520)
            G.evaluate("() => document.querySelector('#cfOk').click()")
            G.wait_for_timeout(420)
            re_rows = rows_of(G)
            stR = store(G)
            re_pairs = sorted((v.get("no"), v.get("tiktok"), v.get("price")) for v in stR["entries"].values())
            ok("★ 확인 → 번호가 1~9 로 차례대로 재정렬 (원래 번호 순서대로: 10→1 … 18→9) · 표는 9→1 자동 정렬",
               [r["no"] for r in re_rows] == ["9", "8", "7", "6", "5", "4", "3", "2", "1"]
               and re_pairs == [(1, "왕자", 5000), (2, "ชมพู", 25000), (3, "แตงโม", 12000), (4, "왕자", 8000),
                                (5, "왕자", 5000), (6, "ชมพู", 30000), (7, "정확", 20000), (8, "정확", 30000), (9, "경계", 49000)],
               (re_rows, re_pairs))
            ok("번호 정리 뒤 — 다음 순번 10 · 오늘 합계 184,000원 그대로 · 안내 메시지",
               G.input_value("#inpNo") == "10" and "184,000원" in G.text_content("#topSum")
               and "1~9" in G.text_content("#inputMsg"),
               (G.input_value("#inpNo"), G.text_content("#topSum"), G.text_content("#inputMsg")))
            G.click("#btnNoSort")
            G.wait_for_timeout(260)
            ok("이미 1부터 차례대로면 확인 창 없이 '이미 1부터 차례대로' 안내",
               G.evaluate("() => document.querySelector('#confirmSheet').hidden")
               and "이미 1부터" in tab_toast(G)["text"], tab_toast(G))

            # 오늘 등록 내역 초기화 → 안전 확인 창을 띄운다 (바로 안 비워진다)
            G.click("#btnTodayReset")
            G.wait_for_timeout(160)
            cf0 = G.evaluate("""() => ({hidden: document.querySelector('#confirmSheet').hidden,
              title: document.querySelector('#cfTitle').textContent,
              body: document.querySelector('#cfBody').textContent,
              okTxt: document.querySelector('#cfOk').textContent,
              okDis: document.querySelector('#cfOk').disabled,
              cancelTxt: document.querySelector('#cfCancel').textContent,
              entries: Object.keys(JSON.parse(JSON.stringify(localStorage))).filter(k => k.indexOf('seori.entry.v1.') === 0).length})""")
            ok("★ 초기화 버튼 → 안전 확인 창 '오늘 등록 내역을 정말 비울까요?' · 확인 버튼은 잠깐 잠김 · 아직 안 비워진다",
               cf0["hidden"] is False and "오늘 등록 내역을 정말 비울까요" in cf0["title"]
               and "9건" in cf0["body"] and "184,000원" in cf0["body"]
               and "복구" in cf0["body"] and cf0["okTxt"] == "확인 — 비우기" and cf0["okDis"] is True
               and cf0["cancelTxt"] == "취소" and cf0["entries"] == 9 and len(rows_of(G)) == 9, cf0)
            G.screenshot(path=os.path.join(PREVIEW, "v11_390_confirm_reset.png"))

            # 확인 버튼이 잠긴 동안(450ms 전) 눌러도 비워지지 않는다
            G.evaluate("() => document.querySelector('#cfOk').click()")
            G.wait_for_timeout(120)
            ok("확인 버튼이 잠긴 동안은 눌러도 비워지지 않는다 (실수로 바로 한 번 더 닿아도 안전)",
               G.evaluate("() => !document.querySelector('#confirmSheet').hidden") and len(store(G)["entries"]) == 9,
               len(store(G)["entries"]))

            # 취소 → 그대로
            G.wait_for_timeout(420)
            G.click("#cfCancel")
            G.wait_for_timeout(240)
            ok("취소를 누르면 창이 닫히고 entries 9건 그대로",
               G.evaluate("() => document.querySelector('#confirmSheet').hidden") and len(store(G)["entries"]) == 9
               and len(rows_of(G)) == 9, len(store(G)["entries"]))

            # Esc 로도 닫히고 그대로
            G.click("#btnTodayReset")
            G.wait_for_timeout(520)
            G.keyboard.press("Escape")
            G.wait_for_timeout(220)
            ok("Esc 로 닫아도 entries 9건 그대로",
               G.evaluate("() => document.querySelector('#confirmSheet').hidden") and len(store(G)["entries"]) == 9, "")

            # 확인 → 그때만 비워진다 (백업 남아 ↩️ 복구 가능)
            G.click("#btnTodayReset")
            G.wait_for_timeout(520)
            G.evaluate("() => document.querySelector('#cfOk').click()")
            G.wait_for_timeout(420)
            stG1 = store(G)
            ok("★ 확인을 누른 그때만 entries 0건 · 0원 · '9건을 비웠어요' · ↩️ 복구 가능",
               len(rows_of(G)) == 0 and len(stG1["entries"]) == 0 and "0원" in G.text_content("#topSum")
               and "비웠어요" in G.text_content("#inputMsg")
               and G.evaluate("() => !document.querySelector('#btnTodayRestore').disabled"),
               (len(stG1["entries"]), G.text_content("#inputMsg")))
            G.screenshot(path=os.path.join(PREVIEW, "v11_390_after_confirm_reset.png"))

            # 복구 → 다시 10건
            G.click("#btnTodayRestore")
            G.wait_for_timeout(420)
            ok("↩️ 복구 → 9건 다시 살아난다", len(store(G)["entries"]) == 9 and len(rows_of(G)) == 9,
               len(store(G)["entries"]))

            # 💾 저장·초기화 → 그냥 초기화 → 안전 확인 창 (한 번 더)
            G.click("#btnCloseSave")
            G.wait_for_timeout(220)
            G.click("#btnCloseWipeYes")
            G.wait_for_timeout(160)
            cfw = G.evaluate("""() => ({hidden: document.querySelector('#confirmSheet').hidden,
              title: document.querySelector('#cfTitle').textContent,
              okTxt: document.querySelector('#cfOk').textContent})""")
            ok("★ 그냥 초기화 → 안전 확인 창('저장하지 않고 정말 비울까요?') · 확인 전에는 entries 9건 그대로",
               cfw["hidden"] is False and "저장하지 않고 정말 비울까요" in cfw["title"]
               and cfw["okTxt"] == "확인 — 그냥 비우기" and len(store(G)["entries"]) == 9, cfw)
            G.wait_for_timeout(480)
            G.click("#cfOk")
            G.wait_for_timeout(420)
            ok("확인 → 그냥 초기화 실행 (entries 0건 · 매출 탭에 안 쌓임)",
               len(store(G)["entries"]) == 0 and len(rows_of(G)) == 0, len(store(G)["entries"]))
            G.click("#btnTodayRestore") if False else None

            # 한 줄 삭제(✕ → 지우기)도 사용자가 그 줄에서 확인해야만 지워진다
            G.click("#btnCloseRestore") if False else None
            G.evaluate("() => { if (!document.querySelector('#btnTodayRestore').disabled) document.querySelector('#btnTodayRestore').click(); }")
            G.wait_for_timeout(400)
            n_now = len(store(G)["entries"])
            if n_now > 0:
                G.evaluate("() => document.querySelector('#todayList .entry .mini.del').click()")
                G.wait_for_timeout(200)
                n_before_yes = len(store(G)["entries"])
                G.evaluate("() => document.querySelector('#todayList [data-act='del-yes']').click()")
                G.wait_for_timeout(350)
                ok("한 줄 ✕ → 지우기를 눌러야만 그 한 건이 지워진다 (나머지 유지)",
                   n_before_yes == n_now and len(store(G)["entries"]) == n_now - 1,
                   (n_now, n_before_yes, len(store(G)["entries"])))
            ok("G 콘솔 오류 0", not [e for e in errs if "favicon" not in e],
               [e for e in errs if "favicon" not in e][:5])
            ctxG.close()

            ok("콘솔 오류 0 (전체)", not [e for e in errs if "favicon" not in e],
               [e for e in errs if "favicon" not in e][:8])
            browser.close()
    finally:
        srv.shutdown()

    json.dump({"results": results}, open(os.path.join(LOGS, "test_v11_result.json"), "w"),
              ensure_ascii=False, indent=1)
    bad = [r for r in results if not r[1]]
    print(f"\n=== {len(results) - len(bad)}/{len(results)} 통과 ===")
    if bad:
        print("실패:", [b[0] for b in bad])
        raise SystemExit(1)


if __name__ == "__main__":
    main()
