#!/usr/bin/env python3
"""서리놀이터 정산서 v17 — 📊 매출 탭 ↩️ 복구 · 복구 시 번호 무결성 · 전체 안정화

v17 변경(사용자 요청: "서리전산서 매출에서도 복구하게 해주고 복구시 전체 번호 꼬이는거 확인해주고 버그및 안정화시켜줘")
  ① 📊 매출 탭에도 ↩️ 복구 — 선택한 날짜 상세의 `#restoreBox`(↩️ 복구 상자):
       · 초기화 직전 백업(BAK) → 그 날 판매 입력 내역을 그 시점으로 복구 (1번 탭 ↩️ 복구와 같은 실행기)
       · 저장 시점 스냅샷(CLOSE_KEY) → 그 날 판매 입력 내역을 그 시점으로 되돌리기
       · 삭제한 회차(del=1) → 그 날짜 회차만 저장 내역으로 되살리기 (예전엔 모든 날짜 trash 를 한꺼번에 되살렸다)
       모두 안전 확인 창(0.45초 잠금 · 초록 확인 버튼)을 거치고 토스트를 띄운다. 복구할 게 없으면 상자를 안 보여준다.
  ② 복구 시 번호(no) 꼬임 근본 수정:
       · applyTodayBackup(src, ds) — 날짜 인자(과거 날짜 백업 포함), 복구 뒤 normalizeDayNos 로 중복·0번 번호를 빈 번호로 정리
       · submitEntry — 이미 쓰는 번호면 자동으로 다음 번호로(안내 문구) · #inpNo 숫자 4자리만
       · 인라인 번호 수정 — 이미 있는 번호면 저장 거부(안내) · 🔢 번호 정리는 인라인 수정을 접고 진행
       · 다음 순번 동기화(syncNextNo) — renderAll · afterRemoteChange · 자정 넘김(dayRolloverIfNeeded)
  ③ 안정화:
       · 인라인 수정 중 표가 다시 그려져도 입력하던 글자·커서 유지
       · 동기화 경쟁 — 쓰기/삭제 순번(WRITE_SEQ), 3초 유예 삭제 시 pending 확인, 실패 시 12초 재시도, dayclose recs 덮어쓰기 방지
       · 줄 📷 사진은 entryId 로 현재 번호를 다시 찾음(번호 정리 뒤에도 콜라주 배지·순서 정확)
       · 자정 넘김 — 2·3번 탭 날짜·매출 달력 선택·첫 순번을 새 날짜로 · 죽은 v6 close 저장/복구 코드 제거 · 중복 input 리스너 정리
  ④ 검증: 390/320 넘침·잘림 0 · 콘솔 오류 0 · v16 회귀 전체(골드 칩 · 매출 달력 · 개인정산서 · 고객분류표 · 사진/콜라주 · 안전장치)
       + v17 매출 복구·번호 무결성 신규 검사

`?mock=1` (클라우드 접속 0). 실행:
  LD_LIBRARY_PATH=/workspace/.pwlibs/root/usr/lib/x86_64-linux-gnu:/workspace/.pwlibs/root/usr/lib \
    python3 tests/test_v17.py
"""
import datetime
import http.server
import json
import os
import re
import shutil
import tempfile
import threading

from PIL import Image
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHOTS = os.path.join(ROOT, "tests", "shots")
LOGS = os.path.join(ROOT, "tests", "logs")
PREVIEW = os.path.join(ROOT, "_test", "v17")
PORT = 8871
BASE = f"http://127.0.0.1:{PORT}"
URL = BASE + "/index.html?mock=1"
results = []

WD = ["월요일", "화요일", "수요일", "목요일", "금요일", "토요일", "일요일"]
_t = datetime.date.today()
YEST = _t - datetime.timedelta(days=1)
YEST_STR = YEST.strftime("%Y-%m-%d")
YEST_LABEL = f"{YEST.month}월 {YEST.day}일 정산"
DATEKO = f"{_t.month}월 {_t.day}일"
WD_S = ["월", "화", "수", "목", "금", "토", "일"]
D1 = _t.replace(day=1)                      # 이번 달 1일 (주별 1주차 씨앗)
D3 = D1 + datetime.timedelta(days=2)        # 이번 달 3일 (같은 1주차)
D1_STR = D1.strftime("%Y-%m-%d")
D3_STR = D3.strftime("%Y-%m-%d")
T_STR = _t.strftime("%Y-%m-%d")
assert D1 < YEST and D3 < YEST, "월초(1~3일)에는 씨앗 날짜가 오늘/어제와 겹칩니다"


def weeks_of(y, m):
    """월요일 시작 주(월~일) 목록 — 앱 saleWeeksOf 와 같은 계산."""
    import calendar
    first_wd = datetime.date(y, m, 1).weekday()          # 0=월
    dim = calendar.monthrange(y, m)[1]
    cells = [None] * first_wd + [f"{y:04d}-{m:02d}-{d:02d}" for d in range(1, dim + 1)]
    while len(cells) % 7:
        cells.append(None)
    out = []
    for i in range(0, len(cells), 7):
        row = cells[i:i + 7]
        real = [c for c in row if c]
        out.append((real[0], real[-1]))
    return out


def mmdd(ds):
    p = ds.split("-")
    return f"{int(p[1])}/{int(p[2])}"


import calendar as _calmod
_DIM = _calmod.monthrange(_t.year, _t.month)[1]
CUR_WEEKS = weeks_of(_t.year, _t.month)
PREV_M = (_t.year - 1, 12) if _t.month == 1 else (_t.year, _t.month - 1)
PREV_WEEKS = weeks_of(*PREV_M)

SEED_HEAD = r"""
(function(){
  try { if (sessionStorage.getItem('__seori_seeded_v17')) return; sessionStorage.setItem('__seori_seeded_v17', '1'); } catch (e) {}
  try { localStorage.clear(); } catch (e) {}
  function p2(n){ return (n < 10 ? '0' : '') + n; }
  var d = new Date();
  var TODAY = d.getFullYear() + '-' + p2(d.getMonth() + 1) + '-' + p2(d.getDate());
  var y = new Date(d.getTime() - 86400000);
  var YESTERDAY = y.getFullYear() + '-' + p2(y.getMonth() + 1) + '-' + p2(y.getDate());
  function docId(alias){
    var b = btoa(unescape(encodeURIComponent(alias)));
    return 'a' + b.replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
  }
  function nm(s){ return String(s || '').replace(/\s+/g, '').toLowerCase(); }
  function ent(no, tk, kk, price, hhmm, date){
    date = date || TODAY;
    var id = 'e' + p2(no) + (date === TODAY ? '' : 'y');
    localStorage.setItem('seori.entry.v1.' + id, JSON.stringify({
      id: id, no: no, date: date, tiktok: tk, kakao: kk, price: price,
      ts: date + 'T' + hhmm + ':00', updatedAt: Date.now()
    }));
  }
  function db(name, phone, a, kakao){
    localStorage.setItem('seori.addrdb.v1.' + docId('n:' + nm(name)), JSON.stringify({
      name: name, phone: phone, addr: a, kakao: kakao || '',
      ts: TODAY + 'T09:00:00', updatedAt: Date.now()
    }));
  }
"""

# ── 씨앗: 오늘 10건(83,000원 · 손님 6명) + 어제 1건(옛테스트) + 주소록 1명 + 옛 4칸 입금안내 + 매출 기록 1회
SEED_A = SEED_HEAD + r"""
  ent(18, '스텔라', '스텔라', 8000, '01:02');
  ent(19, '스텔라', '스텔라', 6000, '01:05');
  ent(20, '스텔라', '스텔라', 7000, '01:09');
  ent(21, '왕자', '공주', 5000, '01:12');
  ent(22, '왕자', '공주', 8000, '01:14');
  ent(23, '왕자', '공주', 5000, '01:16');
  ent(24, 'kanya.n', '', 12000, '01:20');
  ent(25, 'ชมพู', '서리', 15000, '01:24');
  ent(26, 'แตงโม', '', 10000, '01:28');
  ent(27, '로망', '', 7000, '01:31');
  ent(1, '옛테스트', '', 5000, '10:00', YESTERDAY);
  db('스텔라', '010-1111-2222', '(06234) 서울 강남구 테헤란로 1 3층', '스텔라');
  localStorage.setItem('seori.shopinfo.v1', JSON.stringify({
    bank: '토스', acct: '1001-7004-5923', owner: '김미희',
    notice: '5만원 이상 무배, 택배비는 0.4 추가입니당 !',
    updatedAt: 1700000000000
  }));
  localStorage.setItem('seori.dayclose.v1.recs', JSON.stringify([
    { id: 'dcold', date: YESTERDAY, at: YESTERDAY + 'T20:00:00', total: 20000, count: 2,
      items: [ { no: 1, date: YESTERDAY, tiktok: '옛손님', kakao: '', price: 20000, ts: YESTERDAY + 'T19:00:00' } ],
      del: false, delAt: '' },
    { id: 'dcm1', date: '__D1__', at: '__D1__T14:00:00', total: 30000, count: 1,
      items: [ { no: 5, date: '__D1__', tiktok: '첫손님', kakao: '', price: 30000, ts: '__D1__T13:30:00' } ],
      del: false, delAt: '' },
    { id: 'dcm3', date: '__D3__', at: '__D3__T16:00:00', total: 45000, count: 1,
      items: [ { no: 9, date: '__D3__', tiktok: '셋손님', kakao: '', price: 45000, ts: '__D3__T15:30:00' } ],
      del: false, delAt: '' }
  ]));
  localStorage.setItem('seori.dayclose.v1.recsUp', '1000');
})();
"""
SEED_A = SEED_A.replace("__D1__", D1_STR).replace("__D3__", D3_STR)

# ── v17 320 복구 상자 검사용 추가 씨앗: 저장 스냅샷 · 초기화 직전 백업 · 삭제한 회차(오늘 1회) ──
EXTRA_I = r"""
(function(){
  try {
    var items = [];
    for (var i = 0; i < localStorage.length; i++){
      var k = localStorage.key(i);
      if (k && k.indexOf('seori.entry.v1.') === 0){
        var o = JSON.parse(localStorage.getItem(k));
        if (o && o.date === '__T__' && o.price > 0)
          items.push({ no: o.no, date: o.date, tiktok: o.tiktok, kakao: o.kakao, price: o.price, ts: o.ts });
      }
    }
    var total = items.reduce(function(a, x){ return a + x.price; }, 0);
    localStorage.setItem('seori.dayclose.v1.last', JSON.stringify({ date: '__T__', at: new Date().toISOString(),
      total: total, count: items.length, saved: true, v12: true, items: items }));
    localStorage.setItem('seori.entry.bak.v1.last', JSON.stringify({ date: '__T__', at: new Date().toISOString(),
      total: total, count: items.length,
      items: items.map(function(x, i){ return { id: 'bk' + i, no: x.no, date: x.date, tiktok: x.tiktok, kakao: x.kakao, price: x.price, ts: x.ts }; }) }));
    var recs = JSON.parse(localStorage.getItem('seori.dayclose.v1.recs') || '[]');
    recs.push({ id: 'dct17', date: '__T__', at: '__T__T21:00:00', total: 5000, count: 1,
      items: [{ no: 99, date: '__T__', tiktok: '삭제손', kakao: '', price: 5000, ts: '__T__T20:50:00' }],
      del: true, delAt: '__T__T21:05:00' });
    localStorage.setItem('seori.dayclose.v1.recs', JSON.stringify(recs));
    localStorage.setItem('seori.dayclose.v1.recsUp', String(Date.now()));
  } catch (e) {}
})();
""".replace("__T__", T_STR)


def ok(name, cond, detail=""):
    results.append((name, bool(cond), detail))
    print(("PASS " if cond else "FAIL ") + name + (("  — " + str(detail)[:700]) if detail and not cond else ""))


class Quiet(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **k):
        super().__init__(*a, directory=ROOT, **k)

    def log_message(self, *a):
        pass


def serve():
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", PORT), Quiet)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def unlock(page, pin="1515"):
    page.wait_for_timeout(350)
    if page.evaluate("() => !document.querySelector('#pinGate') || document.querySelector('#pinGate').hidden"):
        return
    for d in pin:
        page.click(f'#keypad .key[data-k="{d}"]')
    page.click("#pinOk")
    page.wait_for_function("() => document.querySelector('#pinGate').hidden", timeout=6000)
    page.wait_for_timeout(300)


def open_app(browser, width=390, height=844, seed=SEED_A, errs=None):
    ctx = browser.new_context(viewport={"width": width, "height": height}, device_scale_factor=2,
                              locale="ko-KR", timezone_id="Asia/Seoul", service_workers="block",
                              permissions=["clipboard-read", "clipboard-write"])
    if seed:
        ctx.add_init_script(seed)
    page = ctx.new_page()
    if errs is not None:
        page.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
    page.goto(URL, wait_until="load")
    page.wait_for_timeout(150)
    unlock(page)
    return ctx, page


def goto_tab(page, name, wait=400):
    page.click(f'.tabbar .tb[data-tab="{name}"]')
    page.wait_for_timeout(wait)


def reload_to(page, tab="input"):
    page.reload(wait_until="load")
    page.wait_for_timeout(250)
    unlock(page)
    goto_tab(page, tab)


def clip(page):
    try:
        return page.evaluate("() => navigator.clipboard.readText()")
    except Exception as e:  # noqa: BLE001
        return f"<clipboard read failed: {e}>"


def tab_toast(page):
    return page.evaluate("""() => { const el = document.querySelector('#toast');
      return { on: el.classList.contains('on'), text: el.textContent }; }""")


def ls_json(page, key):
    return page.evaluate("""(k) => { try { const v = localStorage.getItem(k); return v ? JSON.parse(v) : null; } catch (e) { return null; } }""", key)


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


def no_overflow(page, label):
    m = page.evaluate("() => ({sw: document.documentElement.scrollWidth, iw: window.innerWidth})")
    ok(f"가로 넘침 없음 · {label}", m["sw"] <= m["iw"] + 1, m)


def rows_of(page):
    return page.evaluate(r"""() => Array.from(document.querySelectorAll('#todayList .entry')).map(r => ({
      id: r.getAttribute('data-id'),
      no: (r.querySelector('.tc-no') || {}).textContent ? r.querySelector('.tc-no').textContent.trim() : '',
      tt: (r.querySelector('.tc-tt') || {}).textContent ? r.querySelector('.tc-tt').textContent.trim() : '',
      kk: (r.querySelector('.tc-kk') || {}).textContent ? r.querySelector('.tc-kk').textContent.trim() : '',
      pr: (r.querySelector('.tc-pr') || {}).textContent ? r.querySelector('.tc-pr').textContent.trim() : '',
      prSW: r.querySelector('.tc-pr') ? r.querySelector('.tc-pr').scrollWidth : 0,
      prCW: r.querySelector('.tc-pr') ? r.querySelector('.tc-pr').clientWidth : 0
    }))""")


def stmt_cards(page):
    return page.evaluate(r"""() => Array.from(document.querySelectorAll('#stmtList .stmt')).map(c => {
      const t = (el) => el ? el.textContent.replace(/\s+/g, ' ').trim() : '';
      const box = (el) => { if (!el) return null; const b = el.getBoundingClientRect();
        return {x: Math.round(b.x), y: Math.round(b.y), w: Math.round(b.width), h: Math.round(b.height),
                right: Math.round(b.right), bottom: Math.round(b.bottom)}; };
      const pb = c.querySelector('.photo-box');
      const tg = c.querySelector('.photo-toggle');
      const body = c.querySelector('.photo-body');
      const strip = c.querySelector('.photo-strip');
      return {
        key: c.getAttribute('data-key'), name: t(c.querySelector('.cust-name')),
        box: box(c), photoBox: box(pb), hasPhotoBox: !!pb,
        toggleTxt: t(tg), expanded: tg ? tg.getAttribute('aria-expanded') : null,
        bodyHidden: body ? body.hidden : null,
        camAria: tg ? tg.getAttribute('aria-controls') : '',
        bodyId: body ? body.id : '',
        btns: Array.from(c.querySelectorAll('.photo-btns .pbtn')).map(x => t(x)),
        thumbs: Array.from(c.querySelectorAll('.photo-strip .pthumb')).map(x => ({
          pid: x.getAttribute('data-pid'),
          hasImg: !!x.querySelector('img'),
          src: x.querySelector('img') ? x.querySelector('img').getAttribute('src').slice(0, 5) : '',
          imgOk: !!x.querySelector('img') && x.querySelector('img').complete && x.querySelector('img').naturalWidth > 0,
          xBox: box(x.querySelector('.px')), box: box(x)
        })),
        padd: !!c.querySelector('.photo-strip .padd'),
        stripSW: strip ? strip.scrollWidth : 0, stripCW: strip ? strip.clientWidth : 0,
        camIn: c.querySelector('.photo-in.cam') ? {
          accept: c.querySelector('.photo-in.cam').getAttribute('accept'),
          capture: c.querySelector('.photo-in.cam').getAttribute('capture'),
          multiple: c.querySelector('.photo-in.cam').hasAttribute('multiple')
        } : null,
        pickIn: c.querySelector('.photo-in.pick') ? {
          accept: c.querySelector('.photo-in.pick').getAttribute('accept'),
          capture: c.querySelector('.photo-in.pick').getAttribute('capture'),
          multiple: c.querySelector('.photo-in.pick').hasAttribute('multiple')
        } : null,
        copyTxt: t(c.querySelector('[data-act="copy-stmt"]')),
        shareTxt: t(c.querySelector('[data-act="share-stmt"]')),
        shareN: c.querySelector('[data-act="share-stmt"] .n') ? t(c.querySelector('[data-act="share-stmt"] .n')) : '',
        shareDisabled: c.querySelector('[data-act="share-stmt"]') ? c.querySelector('[data-act="share-stmt"]').disabled : null,
        sendRow: box(c.querySelector('.sendrow')),
        copyBox: box(c.querySelector('[data-act="copy-stmt"]')),
        shareBox: box(c.querySelector('[data-act="share-stmt"]')),
        finalTxt: t(c.querySelector('.stmt-total.final')),
        shipTxt: t(c.querySelector('.stmt-ship')),
        totalTxt: t(c.querySelector('.stmt-total'))
      };
    })""")


def card_named(cards, name):
    for c in cards:
        if c["name"] == name:
            return c
    return None


def stmt_click(page, name, act, wait=320):
    page.evaluate(r"""([name, act]) => {
      const cs = Array.from(document.querySelectorAll('#stmtList .stmt'));
      const c = cs.find(x => x.querySelector('.cust-name').textContent.trim() === name);
      if (!c) throw new Error('no card ' + name);
      const b = c.querySelector('[data-act="' + act + '"]');
      if (!b) throw new Error('no btn ' + act);
      b.click();
    }""", [name, act])
    page.wait_for_timeout(wait)


def install_share_stub(page, mode="files"):
    """navigator.share stub — mode: files(canShare true) · textonly(canShare false) · none(share 없음)"""
    page.evaluate(r"""(mode) => {
      window.__shared = [];
      const rec = (data) => {
        window.__shared.push({
          hasFiles: !!(data && data.files),
          n: (data && data.files) ? data.files.length : 0,
          names: (data && data.files) ? Array.from(data.files).map(f => f.name) : [],
          types: (data && data.files) ? Array.from(data.files).map(f => f.type) : [],
          sizes: (data && data.files) ? Array.from(data.files).map(f => f.size) : [],
          text: (data && data.text) || ''
        });
      };
      if (mode === 'none'){
        try { Object.defineProperty(navigator, 'share', { configurable: true, value: undefined }); } catch (e) {}
        try { Object.defineProperty(navigator, 'canShare', { configurable: true, value: undefined }); } catch (e) {}
        return;
      }
      Object.defineProperty(navigator, 'share', {
        configurable: true,
        value: (data) => { rec(data); return Promise.resolve(); }
      });
      Object.defineProperty(navigator, 'canShare', {
        configurable: true,
        value: mode === 'textonly' ? () => false : (data) => !!(data && data.files && data.files.length)
      });
    }""", mode)
    page.wait_for_timeout(80)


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


def make_test_images(tmp):
    specs = [("a.png", "PNG", (220, 90, 90)),
             ("b.jpg", "JPEG", (90, 140, 220)),
             ("c.png", "PNG", (90, 190, 120)),
             ("d.jpg", "JPEG", (230, 190, 80))]
    out = []
    for name, fmt, color in specs:
        p = os.path.join(tmp, name)
        Image.new("RGB", (120, 120), color).save(p, fmt)
        out.append(p)
    return out



# ── v13 도우미 ─────────────────────────────────────────────────────────────
SEED_320 = SEED_HEAD + r"""
  ent(42, '라미', '라미', 30000, '01:02');
  ent(41, '모란', '', 20000, '01:05');
  ent(40, '냥냥펀치', '', 10000, '01:09');
  ent(38, '싱글벙글', '', 120000, '01:12');
  ent(37, '라미', '라미', 30000, '01:14');
  ent(36, '미민들레', '', 10000, '01:16');
})();
"""


def row_cams(page):
    return page.evaluate(r"""() => Array.from(document.querySelectorAll('#todayList .entry')).map(r => {
      const q = (s) => r.querySelector(s);
      const cam = q('.mini.cam'), del = q('.mini.del'), mg = q('.tc-mg');
      const b = (el) => { if (!el) return null; const x = el.getBoundingClientRect();
        return {x: Math.round(x.x), y: Math.round(x.y), left: Math.round(x.left), right: Math.round(x.right),
                top: Math.round(x.top), bottom: Math.round(x.bottom), w: Math.round(x.width), h: Math.round(x.height)}; };
      const cs = (el) => el ? getComputedStyle(el) : null;
      return {
        id: r.getAttribute('data-id'), no: q('.tc-no') ? q('.tc-no').textContent.trim() : '',
        tt: q('.tc-tt') ? q('.tc-tt').textContent.trim() : '',
        pr: q('.tc-pr') ? q('.tc-pr').textContent.trim() : '',
        ttSW: q('.tc-tt') ? q('.tc-tt').scrollWidth : 0, ttCW: q('.tc-tt') ? q('.tc-tt').clientWidth : 0,
        prSW: q('.tc-pr') ? q('.tc-pr').scrollWidth : 0, prCW: q('.tc-pr') ? q('.tc-pr').clientWidth : 0,
        hasCam: !!cam, hasDel: !!del,
        camHas: cam ? cam.classList.contains('has') : null,
        camN: cam && cam.querySelector('b') ? cam.querySelector('b').textContent.trim() : '',
        camAria: cam ? (cam.getAttribute('aria-label') || '') : '',
        camBox: b(cam), delBox: b(del), mgBox: b(mg),
        mgSW: mg ? mg.scrollWidth : 0, mgCW: mg ? mg.clientWidth : 0,
        camSW: cam ? cam.scrollWidth : 0, camCW: cam ? cam.clientWidth : 0,
        camBg: cam ? cs(cam).backgroundImage.slice(0, 90) : '', camBgC: cam ? cs(cam).backgroundColor : '',
        camColor: cam ? cs(cam).color : '', delBg: del ? cs(del).backgroundColor : ''
      };
    })""")


def row_click_cam(page, no, files, wait=480):
    with page.expect_file_chooser() as fc:
        page.evaluate(r"""(no) => {
          const r = Array.from(document.querySelectorAll('#todayList .entry'))
            .find(x => x.querySelector('.tc-no').textContent.trim() === String(no));
          if (!r) throw new Error('no row ' + no);
          r.querySelector('.mini.cam').click();
        }""", str(no))
    fc.value.set_files(files)
    page.wait_for_timeout(wait)


def stmt_btn_js(page, name, act):
    page.evaluate(r"""([name, act]) => {
      const cs = Array.from(document.querySelectorAll('#stmtList .stmt'));
      const c = cs.find(x => x.querySelector('.cust-name').textContent.trim() === name);
      if (!c) throw new Error('no card ' + name);
      const b = c.querySelector('[data-act="' + act + '"]');
      if (!b) throw new Error('no btn ' + act);
      b.click();
    }""", [name, act])


def stmt_file(page, name, act, files, wait=520):
    with page.expect_file_chooser() as fc:
        stmt_btn_js(page, name, act)
    fc.value.set_files(files)
    page.wait_for_timeout(wait)


def collage_info(page, name):
    return page.evaluate(r"""(name) => {
      const t = (el) => el ? el.textContent.replace(/\s+/g, ' ').trim() : '';
      const cs = Array.from(document.querySelectorAll('#stmtList .stmt'));
      const c = cs.find(x => x.querySelector('.cust-name').textContent.trim() === name);
      if (!c) return null;
      const btn = c.querySelector('.colbtn'), res = c.querySelector('.colres'), img = c.querySelector('.colimg');
      const b = (el) => { if (!el) return null; const x = el.getBoundingClientRect();
        return {x: Math.round(x.x), y: Math.round(x.y), w: Math.round(x.width), h: Math.round(x.height),
                right: Math.round(x.right), bottom: Math.round(x.bottom)}; };
      const sv = c.querySelector('.cbtn2.save'), sh = c.querySelector('.cbtn2.share');
      const cb = res && res.querySelector('.colhead b') ? res.querySelector('.colhead b') : null;
      const tg = c.querySelector('.photo-toggle'), body = c.querySelector('.photo-body');
      return {
        hasBtn: !!btn, btnTxt: t(btn), btnN: btn && btn.querySelector('.cb-n') ? t(btn.querySelector('.cb-n')) : '',
        btnBox: b(btn), btnSW: btn ? btn.scrollWidth : 0, btnCW: btn ? btn.clientWidth : 0,
        hasRes: !!res, resTxt: t(res), head: res && res.querySelector('.colhead') ? t(res.querySelector('.colhead')) : '',
        headBSW: cb ? cb.scrollWidth : 0, headBCW: cb ? cb.clientWidth : 0,
        img: img ? { src: (img.getAttribute('src') || '').slice(0, 5), ok: img.complete && img.naturalWidth > 0,
                     w: img.naturalWidth, h: img.naturalHeight, box: b(img) } : null,
        saveTxt: t(sv), shareTxt: t(sh),
        saveBg: sv ? getComputedStyle(sv).backgroundColor : '', saveColor: sv ? getComputedStyle(sv).color : '',
        shareBg: sh ? getComputedStyle(sh).backgroundImage.slice(0, 90) : '', shareColor: sh ? getComputedStyle(sh).color : '',
        saveOver: sv ? sv.scrollWidth - sv.clientWidth : 0, shareOver: sh ? sh.scrollWidth - sh.clientWidth : 0,
        hint: res ? t(res.querySelector('.colhint')) : '',
        thumbs: c.querySelectorAll('.photo-strip .pthumb').length,
        toggleTxt: t(tg), expanded: tg ? tg.getAttribute('aria-expanded') : null,
        bodyHidden: body ? body.hidden : null,
        shareStmtTxt: t(c.querySelector('[data-act="share-stmt"]')),
        cardBox: b(c), sw: document.documentElement.scrollWidth, iw: window.innerWidth
      };
    }""", name)


def thumb_seqs(page, name):
    return page.evaluate(r"""(name) => {
      const cs = Array.from(document.querySelectorAll('#stmtList .stmt'));
      const c = cs.find(x => x.querySelector('.cust-name').textContent.trim() === name);
      if (!c) return null;
      return Array.from(c.querySelectorAll('.photo-strip .pthumb')).map(t => {
        const pid = t.getAttribute('data-pid') || '';
        const m = pid.match(/_(\d+)$/);
        return m ? m[1] : pid;
      });
    }""", name)


def thumb_del(page, name, idx=-1, wait=420):
    page.evaluate(r"""([name, idx]) => {
      const cs = Array.from(document.querySelectorAll('#stmtList .stmt'));
      const c = cs.find(x => x.querySelector('.cust-name').textContent.trim() === name);
      if (!c) throw new Error('no card ' + name);
      const xs = c.querySelectorAll('.pthumb .px');
      (idx < 0 ? xs[xs.length + idx] : xs[idx]).click();
    }""", [name, idx])
    page.wait_for_timeout(wait)


def fills_now(page):
    return page.evaluate("() => (window.__fills || []).slice()")


def fills_reset(page):
    page.evaluate("() => { window.__fills = []; }")


def install_filltext_hook(page):
    page.evaluate(r"""() => {
      if (window.__fillHook) return;
      window.__fillHook = true;
      window.__fills = [];
      const orig = CanvasRenderingContext2D.prototype.fillText;
      CanvasRenderingContext2D.prototype.fillText = function(t, x, y){
        window.__fills.push(String(t));
        return orig.apply(this, arguments);
      };
    }""")


def bg_like(rgb, bg=(255, 253, 246), tol=6):
    return all(abs(rgb[i] - bg[i]) <= tol for i in range(3))


def ln_styles(page):
    """2번 탭 정산서 줄(.lines li)의 상품 번호 칩·금액 스타일을 읽는다 (v16 B안 검증용)."""
    return page.evaluate(r"""() => {
      const out = [];
      document.querySelectorAll('#stmtList .stmt').forEach(c => {
        const name = c.querySelector('.cust-name') ? c.querySelector('.cust-name').textContent.trim() : '';
        const cbox = c.getBoundingClientRect();
        c.querySelectorAll('.lines li').forEach(li => {
          const no = li.querySelector('.ln-no'), b = li.querySelector('.ln-no b'), i = li.querySelector('.ln-no i'), amt = li.querySelector('.ln-amt');
          if (!no || !amt) { out.push({ name, bad: 'missing' }); return; }
          const cs = getComputedStyle(no), cb2 = b ? getComputedStyle(b) : null, ci = i ? getComputedStyle(i) : null;
          const ca = getComputedStyle(amt), cl = getComputedStyle(li);
          const nbox = no.getBoundingClientRect(), abox = amt.getBoundingClientRect();
          const lbox = li.getBoundingClientRect();
          out.push({
            name, no: no.textContent.trim(), b: b ? b.textContent.trim() : '', i: i ? i.textContent.trim() : '',
            amt: amt.textContent.trim(),
            noSize: parseFloat(cs.fontSize), noWeight: cs.fontWeight, noColor: cs.color, noBg: cs.backgroundColor,
            noBorderW: cs.borderTopWidth, noBorderStyle: cs.borderTopStyle, noBorderColor: cs.borderTopColor,
            noRadius: cs.borderTopLeftRadius, noShadow: cs.boxShadow,
            noW: Math.round(nbox.width), noH: Math.round(nbox.height),
            bSize: b ? parseFloat(cb2.fontSize) : 0, bWeight: b ? cb2.fontWeight : '',
            iSize: i ? parseFloat(ci.fontSize) : 0, iStyle: i ? ci.fontStyle : '', iColor: i ? ci.color : '',
            amtSize: parseFloat(ca.fontSize), amtWeight: ca.fontWeight, amtColor: ca.color,
            padTop: cl.paddingTop, padBottom: cl.paddingBottom, gap: cl.columnGap,
            liH: Math.round(lbox.height),
            noInLi: nbox.left >= lbox.left - 1 && nbox.right <= lbox.right + 1 && nbox.top >= lbox.top - 1 && nbox.bottom <= lbox.bottom + 1,
            amtInLi: abox.left >= lbox.left - 1 && abox.right <= lbox.right + 1 && abox.top >= lbox.top - 1 && abox.bottom <= lbox.bottom + 1,
            inCard: nbox.right <= cbox.right + 1 && abox.right <= cbox.right + 1 && nbox.left >= cbox.left - 1,
            gapPx: Math.round(abox.left - nbox.right),
            noClip: no.scrollWidth <= no.clientWidth + 1 && no.scrollHeight <= no.clientHeight + 1,
            bClip: b ? (b.scrollWidth <= b.clientWidth + 1 && b.scrollHeight <= b.clientHeight + 1) : false,
            iClip: i ? (i.scrollWidth <= i.clientWidth + 1 && i.scrollHeight <= i.clientHeight + 1) : false,
            amtClip: amt.scrollWidth <= amt.clientWidth + 1 && amt.scrollHeight <= amt.clientHeight + 1,
            sw: document.documentElement.scrollWidth, iw: window.innerWidth
          });
        });
      });
      return out;
    }""")



def main():
    for d in (SHOTS, LOGS, PREVIEW):
        os.makedirs(d, exist_ok=True)
    template = os.path.join(ROOT, "tests", "logs")
    os.makedirs(template, exist_ok=True)
    tmp = tempfile.mkdtemp(prefix="seori_v17_")
    img_a, img_b, img_c, img_d = make_test_images(tmp)
    srv = serve()
    errs = []
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()

            # ═══════════════════════════════════════════════════════════════
            # 정적 검사
            # ═══════════════════════════════════════════════════════════════
            src = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()
            sw = open(os.path.join(ROOT, "sw.js"), encoding="utf-8").read()
            ok("정적 — sw.js 캐시 버전이 seori-sales-v17 · v16/v15/v14 캐시 없음 · v14 아이콘 ?v=14 ASSETS 유지",
               "const CACHE = 'seori-sales-v17';" in sw and "seori-sales-v16" not in sw and "seori-sales-v15" not in sw and "seori-sales-v14" not in sw
               and all(("'./%s?v=14'" % f) in sw for f in ['manifest.webmanifest', 'icon-192.png', 'icon-512.png', 'icon-512-maskable.png', 'icon-180.png']), "")
            ok("정적 — v17 📊 매출 탭 ↩️ 복구 상자 마커(restoreBox · 초기화 직전/저장 시점/삭제한 회차 · 확인 창 · 공유 실행기)",
               all(x in src for x in ['id="restoreBox"', 'function salesRestoreHtml(ds)', 'function askSalesRestore(kind, ds)',
                                      'function saleTrashOf(ds)', 'data-dr-act="bak"', 'data-dr-act="snap"', 'data-dr-act="trash"',
                                      'function restoreEntrySnapshot(src, opts)', 'okClass: \'primary\'']), "")
            ok("정적 — v17 번호 무결성 마커(noNormMap · normalizeDayNos · syncNextNo · rawEntriesOn · 번호 겹침 정리 · 0번·이중 번호 가드)",
               all(x in src for x in ['function noNormMap(rows)', 'function normalizeDayNos(ds)', 'function syncNextNo()',
                                      'function rawEntriesOn(ds)', 'function applyTodayBackup(src, ds)',
                                      '번은 이미 있어요 · 다른 번호로 넣어 주세요', '번은 이미 있어서 ', 'var fixed = normalizeDayNos(date)',
                                      'function dayRolloverIfNeeded()', 'function scheduleFlushRetry()', 'var WRITE_SEQ = {};',
                                      'function writeSeqOf(kind, id)']), "")
            ok("정적 — v17 옛 v6 close 저장/복구 죽은 코드 제거(doCloseSave · doCloseWipe · doCloseRestore · paintCloseActs 없음) · #btnDcRestore 제거",
               all(x not in src for x in ['function doCloseSave()', 'function doCloseWipe()', 'function doCloseRestore()',
                                          'function paintCloseActs()', 'function askCloseSave()', 'function paintCloseAlt(',
                                          'id="btnDcRestore"']), "")
            ok("정적 — v17 복구 상자 CSS(.drbox · .drrow · .dr-b) · 340px 이하 규칙",
               all(x in src for x in ['.drbox{', '.drbox-h{', '.drrow{', '.dr-t{', '.dr-i{', '.dr-b{', '.dr-b:active{']), "")
            ok("정적 — v16 2번 탭 상품 번호 B안(골드 테두리 칩) CSS + 줄 마크업 <b>숫자</b><i>번</i> · 옛 회색 16px 규칙 없음",
               all(s in src for s in [
                   'background:#FFF6DF;border:2px solid #D9A84E;color:#3A2A12;',
                   'min-width:66px;height:44px;padding:0 12px 0 13px;border-radius:12px;',
                   '.ln-no b{font-size:25px;font-weight:900;letter-spacing:-.03em;line-height:1;font-variant-numeric:tabular-nums;align-self:center;}',
                   '.ln-no i{font-style:normal;font-size:18px;font-weight:900;line-height:1;margin-left:2px;align-self:center;}',
                   '.ln-amt{font-size:22px;font-weight:900;color:var(--ink);white-space:nowrap;font-variant-numeric:tabular-nums;letter-spacing:-.01em;}',
                   '.lines li{display:flex;justify-content:space-between;align-items:center;gap:10px;padding:9px 2px;border-bottom:1px dashed var(--line);}',
                   '@media (max-width:340px){',
                   '.ln-no{min-width:58px;height:40px;padding:0 10px 0 11px;border-radius:11px;}',
                   '.ln-no b{font-size:21px;}', '.ln-no i{font-size:15px;}', '.ln-amt{font-size:20px;}',
                   "return '<li><span class=\"ln-no\"><b>' + esc(e.no) + '</b><i>번</i></span><span class=\"ln-amt\">' + won(e.price) + '</span></li>';"])
               and '.ln-no{color:var(--sub);font-size:16px;font-weight:800;white-space:nowrap;}' not in src
               and "'<span class=\"ln-no\">' + esc(e.no) + '번</span>" not in src, "")
            ok("정적 — v16 복사 문구는 그대로(· 번호  두 칸  금액) · 상품 합계/택배비/최종 입금액 로직 그대로",
               "return '· ' + e.no + '번  ' + won(e.price);" in src
               and 'var lines = g.entries.map(function(e){ return' in src, "")
            ok("정적 — v15 매출 마커(오늘 카드 sticky · 큰 달력 · 기간 · 주별/월 · 저장 회차 삭제/복구)",
               all(x in src for x in ['id="todayCard"', 'id="todayAmt"', 'id="todaySub"', 'id="calCard"',
                                      'id="prevM"', 'id="nextM"', 'id="calTitle"', 'id="calGrid"',
                                      'id="detailCard"', 'id="wkCard"', 'id="wkList"', 'id="wkTotal"',
                                      'position:sticky;top:0;z-index:30', 'function saleDayStat(ds)',
                                      'function saleShortAmt(n)', 'function saleWeeksOf(ym)', 'function saleRangeStat(lo, hi)',
                                      'function paintTodayCard()', 'function paintCal()', 'function paintDetail()',
                                      'function paintWeekCard()', 'function saleRecRow(r)', 'id="clearRange"',
                                      'data-wk="', 'class="d-tbl"', 'salePickDate(', 'saleMoveMonth(']), "")
            ok("정적 — v15 서리놀이터 단일 매장(셀러 선택기·수수료 계산기 없음 · 옛 저장된 매출 카드 제거)",
               all(x not in src for x in ['id="pickBtn"', 'fee-card', 'feeList', 'id="dcMeta"', 'id="dcTotal"',
                                          'id="dcMonth"', 'id="dcToday"', 'class="sumcard dccard"']), "")
            ok("정적 — v14 아이콘 링크 ?v=14 그대로(index head 3곳)",
               all(x in src for x in ['./manifest.webmanifest?v=14', './icon-180.png?v=14', './icon-192.png?v=14']), "")
            ok("정적 — v15 옛 매출 카드 CSS 제거(.dcgh · .dccard 없음)", '.dcgh{' not in src and '.dccard{' not in src, "")
            ok("정적 — v13 1번 탭 마커(관리 칸 📷 + ❌ · 줄 📷 숨은 입력칸 #rowCamIn · ICON_CAM · entryNo · phSort)",
               all(s in src for s in ['data-act="cam"', 'id="rowCamIn"', 'var ICON_CAM', 'capture="environment" multiple hidden',
                                      'photo.entryNo', 'function phSort(list)', 'function colBadgeOf(p, i)',
                                      'function entryPhotoCountMap(list)', 'function rowGroupOfEntry(e)']), "")
            ok("정적 — v13 2번 탭 마커(한 장으로 합치기 · 콜라주 buildCollage · 저장/공유 · 무효화)",
               all(s in src for s in ['class="colbtn"', 'data-act="collage"', 'data-act="collage-save"',
                                      'data-act="collage-share"', 'function buildCollage(g)', 'function saveCollage(g)',
                                      'function shareCollage(g)', 'function collageBtnHtml(g, n)', 'function collageResultHtml(g)',
                                      'function collageOf(g)', 'function colInvalidate(pk)', 'colInvalidate(pk)',
                                      'class="colres"', '한 장으로 합치기']), "")
            ok("정적 — v13 CSS 규칙(.mini.cam · .has · .colbtn · .colres · .cbtn2 · .colhint) · 관리 칸 74px/62px",
               all(s in src for s in [".mini.cam{", ".mini.cam.has{", ".colbtn{", ".colres{", ".cbtn2{", ".colhint{",
                                      "84px 74px;", "70px 62px;"]) and '--tbl-cols:26px' in src, "")
            ok("정적 — v13 목업 훅이 실제 앱에 없음(시안 전용 __v13 · __PH_MOCK · mockRowCamAdd 제거)",
               all(s not in src for s in ['__v13', '__PH_MOCK', 'mockRowCamAdd', 'phMockAdd']), "")
            ok("정적 — v12 회귀 마커 유지(sw 캐시만 v17)", "const CACHE = 'seori-sales-v12';" not in sw, "")
            ok("정적 — v12 1번 탭 마커(칩 ✕ · 3버튼 · 스냅샷 v12)",
               all(s in src for s in ['class="chipw"', 'class="chipx"', 'data-act="reg-x"', 'id="todayActs"',
                                      'id="btnTodaySave"', 'id="taMeta"', 'v12: true', 'data-act="reg-x"']), "")
            ok("정적 — v12 2번 탭 마커(접는 사진 영역 · 연속 찍기 capture=environment · 공유)",
               all(s in src for s in ['class="photo-box"', 'class="photo-toggle"', 'class="photo-body"',
                                      'data-act="photo-toggle"', 'capture="environment"', 'accept="image/*" multiple',
                                      'data-act="share-stmt"', 'navigator.share', 'navigator.canShare',
                                      'data-act="photo-del"', 'class="padd"']), "")
            ok("정적 — v12 3번 탭 마커(오늘 정산 날짜 알약 · 날짜 필터)",
               'id="custDateLab"' in src and 'function custDate()' in src and 'custEntriesOn(cdate)' in src, "")
            ok("정적 — v11 minibar/altbar · 중복 버튼 · 옛 복사 버튼 제거 (id 중복 0)",
               'id="closeBar"' not in src and 'id="closeAltBar"' not in src
               and src.count('id="btnTodayReset"') == 1 and src.count('id="btnTodayRestore"') == 1
               and '📋 정산서 복사' not in src and "btnCloseSave')\n    .addEventListener" not in src, "")
            ok("정적 — 3버튼 라벨/문구(비우기 · 💾 저장 · 초기화 · ↩️ 복구 · 확인 — 초기화)",
               '>비우기</button>' in src and '>초기화</button>' in src and '저장' in src
               and "'확인 — 초기화'" in src and '초기화할까요?' in src, "")
            ok("정적 — v11 안전장치 유지(entries 삭제 가드 · 동기화 가드 · 0.45초 확인 잠금)",
               "if (kind === 'entries' && allowEntryDel !== true)" in src
               and "if (kind === 'entries' && Date.now() > ENTRY_DEL_UNTIL)" in src
               and "if (Object.keys(remote).length === 0)" in src
               and "}, 450);" in src and "function openConfirm(o){" in src, "")
            ok("정적 — v12 스냅샷은 매출 회차로 옮기지 않음(dcLoad !last.v12)",
               "!last.recId && !last.v12)" in src, "")
            ok("정적 — hub.html 한·태·영 I18N 누락 0", len(i18n_missing()) == 0, i18n_missing())
            ok("정적 — CSS v12 규칙(.chipx · .ta-btn · .photo-toggle · .sendrow · .cust-date)",
               all(s in src for s in [".chipx{", ".ta-btn{", ".photo-toggle{", ".sendrow .btn.share{", ".cust-date{"]), "")

            # ═══════════════════════════════════════════════════════════════
            # A. 1번 탭 — 390 (단골 ✕ · 💾 저장 · 초기화 확인 창 · ↩️ 복구 · 매출 탭 비공유)
            # ═══════════════════════════════════════════════════════════════
            ctxA, A = open_app(browser, seed=SEED_A, errs=errs)
            A.wait_for_timeout(300)

            # 새로고침 · 탭 이동으로는 지워지지 않는다 (v11 회귀)
            for tab in ("statement", "customers", "sales", "input"):
                goto_tab(A, tab, 200)
            reload_to(A, "input")
            ok("★ A 새로고침·탭 이동 여러 번에도 오늘 10건 · 83,000원 그대로 (어제 자료 1건은 그대로 보존)",
               len(store(A)["entries"]) == 11 and len(rows_of(A)) == 10 and "83,000원" in A.text_content("#topSum"),
               (len(store(A)["entries"]), A.text_content("#topSum")))

            dup = A.evaluate("""() => {
              const seen = {}, dups = [];
              document.querySelectorAll('[id]').forEach(el => {
                if (seen[el.id]) dups.push(el.id); seen[el.id] = 1;
              });
              return dups;
            }""")
            ok("DOM id 중복 0", not dup, dup)

            t1 = A.evaluate(r"""() => {
              const q = (s) => document.querySelector(s);
              const t = (el) => el ? el.textContent.replace(/\s+/g, ' ').trim() : '';
              const cs = (el) => el ? getComputedStyle(el) : null;
              const sv = q('#btnTodaySave'), rs = q('#btnTodayReset'), rc = q('#btnTodayRestore');
              const w = Array.from(document.querySelectorAll('#regChips .chipw'));
              const box = (el) => { if (!el) return null; const b = el.getBoundingClientRect();
                return {x: Math.round(b.x), y: Math.round(b.y), w: Math.round(b.width), h: Math.round(b.height),
                        right: Math.round(b.right), bottom: Math.round(b.bottom)}; };
              const secActs = q('#secToday .sec-acts');
              return {
                chips: w.length,
                labels: Array.from(document.querySelectorAll('#regChips .chip .nm')).map(x => x.textContent.trim()),
                chipw: w.map(x => ({ chip: box(x.querySelector('.chip')), x: box(x.querySelector('.chipx')), wr: box(x),
                                     hasX: !!x.querySelector('.chipx[data-act="reg-x"]') })),
                regReset: t(q('#btnRegReset')), regResetAria: q('#btnRegReset').getAttribute('aria-label'),
                saveTxt: t(sv), resetTxt: t(rs), restoreTxt: t(rc),
                saveBg: cs(sv).backgroundImage, saveColor: cs(sv).color,
                resetBg: cs(rs).backgroundColor, resetColor: cs(rs).color,
                restoreBg: cs(rc).backgroundColor, restoreColor: cs(rc).color,
                restoreDis: rc.disabled, saveDis: sv.disabled, resetDis: rs.disabled,
                metaTxt: t(q('#taMeta')), metaNone: q('#taMeta').classList.contains('none'),
                taBtns: [box(sv), box(rs), box(rc)],
                todayActs: box(q('#todayActs')),
                secActsKids: Array.from(secActs.children).map(x => x.id || x.className),
                secActsBtns: Array.from(secActs.querySelectorAll('button')).map(x => t(x)),
                hasCloseBar: !!q('#closeBar'), hasCloseAlt: !!q('#closeAltBar'),
                hasOldButtons: Array.from(document.querySelectorAll('button')).some(b => /저장 후 초기화|그냥 초기화|저장·초기화/.test(b.textContent)),
                rows: document.querySelectorAll('#todayList .entry').length,
                count: t(q('#todayCount')), topSum: t(q('#topSum')), inpNo: q('#inpNo').value,
                sw: document.documentElement.scrollWidth, iw: window.innerWidth
              };
            }""")
            ok("★ 1번 탭 — 단골 칩마다 .chipw 래퍼 안에 작은 ✕ (칩 안쪽에 들어감)",
               t1["chips"] == 7 and all(c["hasX"] for c in t1["chipw"])
               and all(c["x"]["x"] >= c["chip"]["x"] and c["x"]["right"] <= c["chip"]["right"] + 1
                       and c["x"]["y"] >= c["chip"]["y"] and c["x"]["bottom"] <= c["chip"]["bottom"] + 1
                       for c in t1["chipw"]), t1["chipw"][:2])
            ok("단골 제목줄 라벨이 '비우기' (초기화 아님 · aria 단골 비우기)",
               t1["regReset"] == "비우기" and t1["regResetAria"] == "단골 비우기", (t1["regReset"], t1["regResetAria"]))
            ok("★ 3버튼 라벨 '💾 저장 · 초기화 · ↩️ 복구' + 색(저장 초록 그라디언트 · 초기화 연코랄 · 복구는 저장 전 회색 비활성)",
               t1["saveTxt"] == "💾 저장" and t1["resetTxt"] == "초기화" and t1["restoreTxt"] == "↩️ 복구"
               and "linear-gradient" in t1["saveBg"] and t1["saveColor"] == "rgb(255, 255, 255)"
               and t1["resetBg"] == "rgb(251, 233, 225)" and t1["resetColor"] == "rgb(156, 54, 25)"
               and t1["restoreDis"] is True, t1)
            ok("3버튼 한 줄에 390 안에 들어감 · 저장 활성 / 복구 비활성(저장 전)",
               t1["taBtns"][0]["h"] >= 44 and t1["taBtns"][2]["right"] <= t1["todayActs"]["right"] + 1
               and t1["saveDis"] is False and t1["resetDis"] is False and t1["restoreDis"] is True, t1["taBtns"])
            ok("버튼 아래 안내 '아직 저장 전 · 💾 저장을 누르면 안 지우고 백업해 둬요'",
               t1["metaTxt"] == "아직 저장 전 · 💾 저장을 누르면 안 지우고 백업해 둬요" and t1["metaNone"] is True,
               t1["metaTxt"])
            ok("오늘 등록 내역 제목 줄은 건수·🔢 번호 정리만 (중복 초기화·복구 제거) · v11 minibar 없음",
               t1["count"] == "10건" and t1["secActsKids"] == ["todayCount", "btnNoSort"]
               and t1["hasCloseBar"] is False and t1["hasCloseAlt"] is False and t1["hasOldButtons"] is False,
               (t1["secActsKids"], t1["secActsBtns"]))
            ok("1번 탭 — 오늘 10건 · 83,000원 · 다음 순번 28 · 가로 넘침 0",
               t1["rows"] == 10 and t1["topSum"] == "83,000원" and t1["inpNo"] == "28"
               and t1["sw"] <= t1["iw"] + 1, t1)
            A.screenshot(path=os.path.join(PREVIEW, "v13_390_tab1_default.png"))

            # ── 단골 칩 ✕ — 스텔라만 삭제 (판매 내역·카톡 기억 유지) ──
            A.evaluate("""() => {
              const w = Array.from(document.querySelectorAll('#regChips .chipw'))
                .find(x => x.querySelector('.nm').textContent.trim() === '스텔라');
              w.querySelector('.chipx').click();
            }""")
            A.wait_for_timeout(420)
            after_x = A.evaluate("""() => {
              const t = (el) => el ? el.textContent.replace(/\s+/g, ' ').trim() : '';
              return { labels: Array.from(document.querySelectorAll('#regChips .chip .nm')).map(x => x.textContent.trim()),
                       xcount: document.querySelectorAll('#regChips .chipx').length,
                       toast: t(document.querySelector('#toast')),
                       rows: document.querySelectorAll('#todayList .entry').length,
                       topSum: t(document.querySelector('#topSum')) };
            }""")
            stA = store(A)
            hid = ls_json(A, "seori.regular.hidden.v1") or []
            ok("★ 단골 칩 ✕ → 스텔라만 칩에서 사라짐(6개) · 판매 내역 10건·83,000원 그대로 · 나머지 칩 ✕ 유지",
               "스텔라" not in after_x["labels"] and len(after_x["labels"]) == 6 and after_x["xcount"] == 6
               and after_x["rows"] == 10 and after_x["topSum"] == "83,000원",
               after_x)
            ok("단골 ✕ 안내 토스트 · 숨김 기록(reghidden)에 스텔라 · 카톡 기억(주소록)까지 유지",
               "스텔라 단골에서 지웠어요" in after_x["toast"] and "판매 내역·카톡 기억은 그대로" in after_x["toast"]
               and any((x.get("t") == "스텔라" or x.get("k") == "스텔라") for x in hid)
               and "스텔라" in stA["addrdb"] and stA["addrdb"]["스텔라"].get("addr", "").startswith("(06234)"),
               (after_x["toast"], hid, list(stA["addrdb"].keys())))
            A.screenshot(path=os.path.join(PREVIEW, "v13_390_tab1_after_chipx.png"))

            # 칩 선택은 그대로 동작
            A.evaluate("""() => {
              const c = Array.from(document.querySelectorAll('#regChips .chip'))
                .find(x => x.querySelector('.nm').textContent.trim() === '왕자');
              c.click();
            }""")
            A.wait_for_timeout(200)
            ok("남은 단골 칩을 누르면 입력칸에 틱톡·카톡이 채워진다 (왕자 · 공주)",
               A.input_value("#inpTikTok") == "왕자" and A.input_value("#inpKakao") == "공주", "")

            # 새로고침 뒤에도 숨김 유지 (v8 숨김 기록)
            reload_to(A, "input")
            ok("새로고침 뒤에도 스텔라 칩은 숨겨진 채 6개 · entries 10건 그대로",
               A.evaluate("() => Array.from(document.querySelectorAll('#regChips .chip .nm')).map(x => x.textContent.trim())")
               == ["왕자", "ชมพู", "kanya.n", "แตงโม", "로망", "옛테스트"]
               and len(store(A)["entries"]) == 11 and len(rows_of(A)) == 10, A.evaluate("() => Array.from(document.querySelectorAll('#regChips .chip .nm')).map(x => x.textContent.trim())"))

            # ── 💾 저장 — 비우지 않고 스냅샷 백업 ──
            A.click("#btnTodaySave")
            A.wait_for_timeout(420)
            sv = A.evaluate(r"""() => ({
              meta: document.querySelector('#taMeta').textContent.replace(/\s+/g, ' ').trim(),
              metaNone: document.querySelector('#taMeta').classList.contains('none'),
              msg: document.querySelector('#inputMsg').textContent,
              toast: document.querySelector('#toast').textContent,
              entries: document.querySelectorAll('#todayList .entry').length,
              topSum: document.querySelector('#topSum').textContent,
              restoreDis: document.querySelector('#btnTodayRestore').disabled,
              saveDis: document.querySelector('#btnTodaySave').disabled,
              inpNo: document.querySelector('#inpNo').value
            })""")
            snap = ls_json(A, "seori.dayclose.v1.last") or {}
            ok("★ 💾 저장 — 오늘 내역을 비우지 않고 그대로 (10건 · 83,000원 유지) · 토스트/안내",
               sv["entries"] == 10 and sv["topSum"] == "83,000원" and "💾 저장했어요 · 10건 · 83,000원" in sv["toast"]
               and "10건을 저장했어요" in sv["msg"] and "내역은 그대로예요" in sv["msg"], sv)
            rc_col = A.evaluate("""() => { const cs = getComputedStyle(document.querySelector('#btnTodayRestore'));
              return { bg: cs.backgroundColor, color: cs.color }; }""")
            ok("💾 저장 뒤 복구 버튼 활성 색 = 연초록(rgb(227, 241, 231)) · 진초록 글자(rgb(15, 75, 52))",
               rc_col["bg"] == "rgb(227, 241, 231)" and rc_col["color"] == "rgb(15, 75, 52)", rc_col)
            ok("💾 저장 — 스냅샷 localStorage(saved:true · v12 · 10건 · 83,000원 · 오늘 날짜) · 복구 활성 · 최근 저장 안내",
               snap.get("saved") is True and snap.get("v12") is True and snap.get("count") == 10
               and snap.get("total") == 83000 and len(snap.get("items") or []) == 10
               and re.search(r"최근 저장 \d{2}:\d{2} · 10건 · 83,000원 · ↩️ 복구로 되돌려요", sv["meta"]) is not None
               and sv["metaNone"] is False and sv["restoreDis"] is False, (sv["meta"], {k: snap.get(k) for k in ("saved", "v12", "count", "total")}))
            A.screenshot(path=os.path.join(PREVIEW, "v13_390_tab1_after_save.png"))

            # 새로고침: 스냅샷 유지 + 매출 회차로 쌓이지 않음
            reload_to(A, "input")
            rl = A.evaluate(r"""() => ({
              meta: document.querySelector('#taMeta').textContent.replace(/\s+/g, ' ').trim(),
              rows: document.querySelectorAll('#todayList .entry').length,
              topSum: document.querySelector('#topSum').textContent
            })""")
            recs = ls_json(A, "seori.dayclose.v1.recs") or []
            ok("새로고침 — entries 10건 유지 · '최근 저장' 안내 유지 · 매출 기록은 씨앗 3회 그대로 (저장이 회차로 쌓이지 않음)",
               rl["rows"] == 10 and "최근 저장" in rl["meta"] and len(recs) == 3 and recs[0].get("id") == "dcold", (rl, recs))

            # ── 저장 스냅샷으로 대체 복구: 한 줄 삭제(9건) → ↩️ 복구 → 10건 (중복 없음) ──
            A.evaluate("""() => {
              const r = Array.from(document.querySelectorAll('#todayList .entry'))
                .find(x => x.querySelector('.tc-no').textContent.trim() === '27');
              r.querySelector('.mini.del').click();
            }""")
            A.wait_for_timeout(200)
            A.evaluate("""() => document.querySelector('#todayList [data-act="del-yes"]').click()""")
            A.wait_for_timeout(380)
            ok("한 줄 ✕ → 지우기 → 9건 · 76,000원",
               len(rows_of(A)) == 9 and "76,000원" in A.text_content("#topSum"),
               (len(rows_of(A)), A.text_content("#topSum")))
            A.click("#btnTodayRestore")
            A.wait_for_timeout(500)
            rs = rows_of(A)
            nos = sorted(int(r["no"]) for r in rs)
            ok("★ ↩️ 복구(스냅샷) — 10건 · 83,000원으로 대체 복구 · 번호 18~27 각 1건(중복 없음)",
               len(rs) == 10 and "83,000원" in A.text_content("#topSum") and nos == list(range(18, 28))
               and "저장 시점으로 되돌렸어요" in A.text_content("#inputMsg")
               and ls_json(A, "seori.entry.bak.v1.last") is None,
               (len(rs), nos, A.text_content("#inputMsg")))
            ok("스냅샷 복구 뒤에도 스냅샷은 남아 다음에 또 되돌릴 수 있다 · 최근 저장 안내 유지",
               (ls_json(A, "seori.dayclose.v1.last") or {}).get("count") == 10
               and "최근 저장" in A.text_content("#taMeta")
               and A.evaluate("() => !document.querySelector('#btnTodayRestore').disabled"), "")

            # ── 초기화 — 안전 확인 창(0.45초 잠금) → 비우고 1번부터 ──
            A.click("#btnTodayReset")
            A.wait_for_timeout(150)
            cf = A.evaluate("""() => ({
              hidden: document.querySelector('#confirmSheet').hidden,
              title: document.querySelector('#cfTitle').textContent,
              body: document.querySelector('#cfBody').textContent,
              okTxt: document.querySelector('#cfOk').textContent,
              okDis: document.querySelector('#cfOk').disabled,
              cancelTxt: document.querySelector('#cfCancel').textContent,
              entries: document.querySelectorAll('#todayList .entry').length
            })""")
            ok("★ 초기화 버튼 → 안전 확인 창 '오늘 등록 내역을 초기화할까요?' · 0.45초 잠김 · 확인 전에는 그대로 10건",
               cf["hidden"] is False and cf["title"] == "오늘 등록 내역을 초기화할까요?"
               and "10건" in cf["body"] and "83,000원" in cf["body"]
               and "새로 시작해요" in cf["body"] and "복구" in cf["body"]
               and cf["okTxt"] == "확인 — 초기화" and cf["okDis"] is True and cf["cancelTxt"] == "취소"
               and cf["entries"] == 10, cf)
            A.screenshot(path=os.path.join(PREVIEW, "v13_390_confirm_reset.png"))
            A.evaluate("() => document.querySelector('#cfOk').click()")
            A.wait_for_timeout(100)
            ok("확인 버튼이 잠긴 동안은 눌러도 비워지지 않는다",
               A.evaluate("() => !document.querySelector('#confirmSheet').hidden") and len(rows_of(A)) == 10, "")
            A.wait_for_timeout(400)
            A.click("#cfCancel")
            A.wait_for_timeout(220)
            ok("취소 → 창이 닫히고 entries 10건 그대로",
               A.evaluate("() => document.querySelector('#confirmSheet').hidden") and len(rows_of(A)) == 10, "")
            A.click("#btnTodayReset")
            A.wait_for_timeout(520)
            A.keyboard.press("Escape")
            A.wait_for_timeout(220)
            ok("Esc 로 닫아도 entries 10건 그대로",
               A.evaluate("() => document.querySelector('#confirmSheet').hidden") and len(rows_of(A)) == 10, "")

            A.click("#btnTodayReset")
            A.wait_for_timeout(520)
            A.click("#cfOk")
            A.wait_for_timeout(500)
            rst = A.evaluate("""() => ({
              rows: document.querySelectorAll('#todayList .entry').length,
              topSum: document.querySelector('#topSum').textContent,
              inpNo: document.querySelector('#inpNo').value,
              msg: document.querySelector('#inputMsg').textContent,
              saveDis: document.querySelector('#btnTodaySave').disabled,
              resetDis: document.querySelector('#btnTodayReset').disabled,
              restoreDis: document.querySelector('#btnTodayRestore').disabled
            })""")
            bak = ls_json(A, "seori.entry.bak.v1.last") or {}
            ok("★ 확인 → 오늘 등록 내역 0건 · 0원 · 다음 순번 1번부터 · 저장/초기화 비활성 · 복구 활성",
               rst["rows"] == 0 and rst["topSum"] == "0원" and rst["inpNo"] == "1"
               and rst["saveDis"] is True and rst["resetDis"] is True and rst["restoreDis"] is False
               and "10건을 비웠어요" in rst["msg"] and bak.get("items") and len(bak["items"]) == 10, rst)
            A.screenshot(path=os.path.join(PREVIEW, "v13_390_after_reset.png"))
            A.click("#btnTodayRestore")
            A.wait_for_timeout(500)
            rs2 = rows_of(A)
            ok("↩️ 복구(초기화 직전) → 10건 · 83,000원 되살아남 · 백업 소진 · 스냅샷 남아 복구는 계속 활성",
               len(rs2) == 10 and "83,000원" in A.text_content("#topSum")
               and sorted(int(r["no"]) for r in rs2) == list(range(18, 28))
               and ls_json(A, "seori.entry.bak.v1.last") is None
               and "10건을 되살렸어요" in A.text_content("#inputMsg")
               and A.evaluate("() => !document.querySelector('#btnTodayRestore').disabled"), len(rs2))

            # ═══════════════════════════════════════════════════════════════
            # A-매출 v15 — 📊 매출 탭: 오늘 매출 상단 고정 · 큰 달력 · 기간 · 주별/월 · 선택 삭제/복구
            # ═══════════════════════════════════════════════════════════════
            goto_tab(A, "sales", 500)
            A.wait_for_timeout(200)
            no_overflow(A, "390 매출 탭(오늘)")
            st0 = A.evaluate(r"""() => {
              const q = (s) => document.querySelector(s);
              const t = (el) => el ? el.textContent.replace(/\s+/g, ' ').trim() : '';
              const cells = Array.from(document.querySelectorAll('#calGrid .cell[data-date]'));
              const wd = Array.from(document.querySelectorAll('.cal-wd span')).map(x => x.textContent.trim());
              const cT = q('#calGrid .cell[data-date="__T__"]');
              const r0 = q('#detailCard .d-tbl tbody tr');
              return {
                todayDate: t(q('#todayDate')), todayAmt: t(q('#todayAmt')), todaySub: t(q('#todaySub')),
                calTitle: t(q('#calTitle')), wd, cells: cells.length,
                todayCls: cT ? cT.className : '', todayDa: cT ? t(cT.querySelector('.da')) : '',
                dDate: t(q('#detailCard .d-date')), dTag: t(q('#detailCard .d-tag')),
                dAmt: t(q('#detailCard .d-amt')), dSub: t(q('#detailCard .d-sub')),
                eRows: document.querySelectorAll('#detailCard .d-tbl tbody tr').length,
                eFirst: r0 ? Array.from(r0.children).map(x => x.textContent.trim()) : [],
                eFoot: t(q('#detailCard .d-tbl tfoot')),
                none: Array.from(document.querySelectorAll('#detailCard .d-none')).map(x => t(x)),
                dcap: Array.from(document.querySelectorAll('#detailCard .d-tcap')).map(x => t(x)),
                dcList: !!q('#dcList'),
                wkTtl: t(q('#wkTtl')), wkTotal: t(q('#wkTotal')),
                wkRows: Array.from(document.querySelectorAll('#wkList .wk-row')).map(x => ({ wk: x.getAttribute('data-wk'), cls: x.className, txt: t(x) })),
                hint: t(q('.cal-hint')),
                sw: document.documentElement.scrollWidth, iw: window.innerWidth
              };
            }""".replace("__T__", T_STR))
            ok("★ v15 매출 탭 — 오늘 카드: '83,000원' · 10건 · 1회 · 손님 6명 · 날짜 12/18 (금)",
               st0["todayDate"] == f"{_t.month}/{_t.day} ({WD_S[_t.weekday()]})"
               and st0["todayAmt"] == "83,000원" and st0["todaySub"] == "10건 · 1회 · 손님 6명", st0)
            ok("★ v15 큰 달력 — 2026년 12월 · 월~일 7칸 · 날짜 칸마다 금액 · 오늘 셀 '8.3만' · 오늘 선택 표시 · 넘침 0",
               st0["calTitle"] == f"{_t.year}년 {_t.month}월" and st0["wd"] == ["월", "화", "수", "목", "금", "토", "일"]
               and st0["cells"] == _DIM and st0["todayDa"] == "8.3만"
               and "today" in st0["todayCls"] and "sel" in st0["todayCls"]
               and st0["sw"] <= st0["iw"] + 1, st0)
            ok("★ v15 기본 상세(오늘) — 12월 18일 (금) · 오늘 태그 · 83,000원 · 10건 · 1회 · 손님 6명",
               st0["dDate"] == f"{_t.month}월 {_t.day}일 ({WD_S[_t.weekday()]})" and st0["dTag"] == "오늘"
               and st0["dAmt"] == "83,000원" and st0["dSub"] == "10건 · 1회 · 손님 6명", st0)
            ok("★ v15 오늘 입력 내역(시간별) — 10줄 표(시간·번호·손님·금액) · 첫 줄 01:02 / 18 / 스텔라 / 8,000 · 합계 10건 83,000",
               st0["eRows"] == 10 and st0["eFirst"] == ["01:02", "18", "스텔라", "8,000"]
               and "합계 10건" in st0["eFoot"] and "83,000" in st0["eFoot"], st0["eFirst"])
            ok("v15 오늘 저장 내역 없음 — '이 날 저장된 마감 내역은 없어요' · dcList 없음 · 캡션 입력 10건 / 저장 0회 · 0건",
               st0["none"] == ["이 날 저장된 마감 내역은 없어요"] and st0["dcList"] is False
               and st0["dcap"][0].startswith("📝 입력 내역") and "10건" in st0["dcap"][0]
               and "💾 저장 내역" in st0["dcap"][1] and "0회 · 0건" in st0["dcap"][1], st0["dcap"])
            ok("v15 달력 힌트 — '날짜를 누르면 정산표 · 날짜 두 번 누르면 기간 매출'",
               st0["hint"] == "날짜를 누르면 정산표 · 날짜 두 번 누르면 기간 매출", st0["hint"])

            # 달력 칸 금액 (어제 2.5만 = 어제 입력 5,000 + 마감 20,000 · 1일 3만 · 3일 4.5만 · 빈 날 빈칸)
            Z_STR = f"{_t.year:04d}-{_t.month:02d}-05"
            st1 = A.evaluate(r"""(arg) => {
              const q = (ds) => document.querySelector('#calGrid .cell[data-date="' + ds + '"]');
              const t = (el) => el ? el.textContent.replace(/\s+/g, ' ').trim() : '';
              const g = (ds) => { const c = q(ds); return c ? t(c.querySelector('.da')) : null; };
              return { y: g(arg.y), d1: g(arg.d1), d3: g(arg.d3), z: g(arg.z) };
            }""", {"y": YEST_STR, "d1": D1_STR, "d3": D3_STR, "z": Z_STR})
            ok("★ v15 달력 칸 매출 — 어제 '2.5만'(입력 5,000+마감 20,000) · 1일 '3만' · 3일 '4.5만' · 빈 날 빈칸",
               st1["y"] == "2.5만" and st1["d1"] == "3만" and st1["d3"] == "4.5만" and st1["z"] == "", st1)

            # 주별(월~일 1~5주차) · 월 매출
            def _exp_week_sums():
                import calendar as _cal
                per = {T_STR: (83000, 10, 1, 6), YEST_STR: (25000, 3, 2, 2),
                       D1_STR: (30000, 1, 1, 1), D3_STR: (45000, 1, 1, 1)}
                out = []
                for (f, t2) in CUR_WEEKS:
                    tot = cnt = rnd = days = 0
                    cur = f
                    while cur <= t2:
                        days += 1
                        v = per.get(cur, (0, 0, 0, 0))
                        tot += v[0]; cnt += v[1]; rnd += v[2]
                        y2, m2, d2 = [int(x) for x in cur.split("-")]
                        cur = (datetime.date(y2, m2, d2) + datetime.timedelta(days=1)).strftime("%Y-%m-%d")
                    out.append({"from": f, "to": t2, "total": tot, "count": cnt, "rounds": rnd, "days": days})
                return out
            EXP_W = _exp_week_sums()
            exp_wk_total = sum(w["total"] for w in EXP_W)
            cur_wk_idx = next(i for i, w in enumerate(CUR_WEEKS) if w[0] <= T_STR <= w[1])
            wk_ok = st0["wkTtl"] == f"{_t.month}월 매출" and st0["wkTotal"] == f"{exp_wk_total:,}원" \
                and len(st0["wkRows"]) == len(CUR_WEEKS)
            wk_bad = []
            for i, w in enumerate(EXP_W):
                row = st0["wkRows"][i] if i < len(st0["wkRows"]) else {"txt": "", "cls": ""}
                rng = mmdd(w["from"]) + ("" if w["from"] == w["to"] else "~" + mmdd(w["to"]))
                amt = f"{w['total']:,}원" if w["total"] else "—"
                if not (row["txt"].startswith(f"{i + 1}주차") and rng in row["txt"] and row["txt"].endswith(amt)):
                    wk_bad.append((i, row["txt"], rng, amt))
                if i == cur_wk_idx and not ("이번 주" in row["txt"] and " on" in (" " + row["cls"])):
                    wk_bad.append((i, "이번 주/on", row))
                if i != cur_wk_idx and ("이번 주" in row["txt"] or " on" in (" " + row["cls"])):
                    wk_bad.append((i, "이번 주 아님", row))
                if w["total"] == 0 and "zero" not in row["cls"]:
                    wk_bad.append((i, "zero 아님", row))
            ok("★ v15 주별(월~일 1~5주차) · 월 매출 — 12월 매출 183,000원 · 주차별 금액 · 이번 주 배지 · 0원 주차 '—'",
               wk_ok and not wk_bad, {"wkTtl": st0["wkTtl"], "wkTotal": st0["wkTotal"], "bad": wk_bad,
                                      "rows": [r["txt"] for r in st0["wkRows"]]})

            # sticky — 스크롤해도 오늘 카드가 맨 위에 붙어 있다
            stk = A.evaluate(r"""() => {
              const c = document.querySelector('#todayCard');
              const cs = getComputedStyle(c);
              window.scrollTo(0, 0);
              const top0 = Math.round(c.getBoundingClientRect().top);
              window.scrollTo(0, document.documentElement.scrollHeight);
              const r = c.getBoundingClientRect();
              const out = { pos: cs.position, top: cs.top, top0, after: Math.round(r.top),
                            bottom: Math.round(r.bottom), scrollY: Math.round(window.scrollY) };
              window.scrollTo(0, 0);
              return out;
            }""")
            ok("★ v15 오늘 매출 sticky — position:sticky top:0 · 스크롤해도 화면 맨 위(top=0)에 붙어 있다",
               stk["pos"] == "sticky" and stk["top"] == "0px" and stk["scrollY"] > 100
               and abs(stk["after"]) <= 1 and stk["bottom"] > 40, stk)
            A.evaluate("() => window.scrollTo(0, 0)")
            A.wait_for_timeout(150)
            A.screenshot(path=os.path.join(PREVIEW, "v15_390_sales_today.png"), full_page=True)

            # ── 날짜 1번 클릭 → 어제 상세 (입력 1건 + 저장 회차 1회) ──
            A.click(f'#calGrid .cell[data-date="{YEST_STR}"]')
            A.wait_for_timeout(300)
            no_overflow(A, "390 매출 탭(어제 상세)")
            sy = A.evaluate(r"""() => {
              const q = (s) => document.querySelector(s);
              const t = (el) => el ? el.textContent.replace(/\s+/g, ' ').trim() : '';
              const row = q('#dcList .dcrow');
              const r0 = q('#detailCard .d-tbl tbody tr');
              return {
                dDate: t(q('#detailCard .d-date')), dTag: t(q('#detailCard .d-tag')),
                dAmt: t(q('#detailCard .d-amt')), dSub: t(q('#detailCard .d-sub')),
                eRows: document.querySelectorAll('#detailCard .d-tbl tbody tr').length,
                eFirst: r0 ? Array.from(r0.children).map(x => x.textContent.trim()) : [],
                dcRows: document.querySelectorAll('#dcList .dcrow').length,
                rowT: row ? t(row.querySelector('.dct')) : '', rowSub: row ? t(row.querySelector('.dcsub')) : '',
                rowAmt: row ? t(row.querySelector('.dcamt')) : '',
                allDis: q('#dcAll') ? q('#dcAll').disabled : null,
                allChk: q('#dcAll') ? q('#dcAll').checked : null,
                delDis: q('#btnDcDel') ? q('#btnDcDel').disabled : null,
                rb: !!q('#restoreBox'),
                selCells: document.querySelectorAll('#calGrid .cell.sel').length,
                inCells: document.querySelectorAll('#calGrid .cell.inrange').length,
                wkOn: Array.from(document.querySelectorAll('#wkList .wk-row.on')).map(x => x.getAttribute('data-wk')),
                cap: Array.from(document.querySelectorAll('#detailCard .d-tcap')).map(x => t(x))
              };
            }""")
            exp_y_wk = next(i for i, w in enumerate(CUR_WEEKS) if w[0] <= YEST_STR <= w[1])
            ok("★ v15 날짜 1번 클릭(어제) — 12월 17일 (목) · 25,000원 · 3건 · 2회 · 손님 2명 (입력 5,000 + 저장 20,000)",
               sy["dDate"] == f"{YEST.month}월 {YEST.day}일 ({WD_S[YEST.weekday()]})" and sy["dTag"] == ""
               and sy["dAmt"] == "25,000원" and sy["dSub"] == "3건 · 2회 · 손님 2명", sy)
            ok("v15 어제 입력 내역 — 1줄(10:00 · 1번 · 옛테스트 · 5,000) · 저장 내역 캡션 1회 · 2건",
               sy["eRows"] == 1 and sy["eFirst"] == ["10:00", "1", "옛테스트", "5,000"]
               and "💾 저장 내역" in sy["cap"][1] and "1회 · 2건" in sy["cap"][1], (sy["eFirst"], sy["cap"]))
            ok("★ v15 저장 내역(마감별 회차) — 20:00 · 2건 · 20,000원 한 줄 · 체크박스/선택삭제/복구 상태 · 셀 1개 선택 · 이번 주 아님",
               sy["dcRows"] == 1 and sy["rowT"] == "20:00" and sy["rowSub"] == "· 2건" and sy["rowAmt"] == "20,000원"
               and sy["allDis"] is False and sy["allChk"] is False and sy["delDis"] is True and sy["rb"] is False
               and sy["selCells"] == 1 and sy["inCells"] == 1 and sy["wkOn"] == [str(exp_y_wk)], sy)
            # 회차 줄 펼침 → 품목 내역 → 다시 접기
            A.click('#dcList .dcmain')
            A.wait_for_timeout(250)
            ex1 = A.evaluate(r"""() => {
              const t = (el) => el ? el.textContent.replace(/\s+/g, ' ').trim() : '';
              const it = Array.from(document.querySelectorAll('#dcList .dcitems .dcit')).map(x => Array.from(x.children).map(y => t(y)));
              return { open: document.querySelectorAll('#dcList .dcrow.open').length, items: it,
                       aria: document.querySelector('#dcList .dcmain').getAttribute('aria-expanded') };
            }""")
            ok("★ v15 저장 회차 펼침 — ▾ 누르면 품목 내역 '1번 옛손님 20,000원' · aria-expanded=true",
               ex1["open"] == 1 and ex1["aria"] == "true" and len(ex1["items"]) == 1
               and ex1["items"][0] == ["1번", "옛손님", "20,000원"], ex1)
            A.click('#dcList .dcmain')
            A.wait_for_timeout(250)
            ex2 = A.evaluate("() => ({ open: document.querySelectorAll('#dcList .dcrow.open').length, items: document.querySelectorAll('#dcList .dcitems').length })")
            ok("v15 저장 회차 다시 누르면 접힘", ex2["open"] == 0 and ex2["items"] == 0, ex2)
            A.evaluate("() => window.scrollTo(0, 0)")
            A.wait_for_timeout(150)
            A.screenshot(path=os.path.join(PREVIEW, "v15_390_sales_yesterday.png"), full_page=True)

            # ── 다른 날 1번 더 → 기간 매출 (1일 ~ 어제) ──
            A.click(f'#calGrid .cell[data-date="{D1_STR}"]')
            A.wait_for_timeout(300)
            rng_day_n = (YEST - D1).days + 1
            sr = A.evaluate(r"""() => {
              const q = (s) => document.querySelector(s);
              const t = (el) => el ? el.textContent.replace(/\s+/g, ' ').trim() : '';
              const rows = Array.from(document.querySelectorAll('#detailCard .rng-row'));
              const dr = rows.filter(x => !x.classList.contains('total'));
              const tot = q('#detailCard .rng-row.total');
              return {
                dDate: t(q('#detailCard .d-date')), dTag: t(q('#detailCard .d-tag')),
                dAmt: t(q('#detailCard .d-amt')), dSub: t(q('#detailCard .d-sub')),
                clearTxt: t(q('#clearRange')),
                rows: dr.length,
                first: dr.length ? Array.from(dr[0].children).map(x => x.textContent.trim()) : [],
                last: dr.length ? Array.from(dr[dr.length - 1].children).map(x => x.textContent.trim()) : [],
                tot: tot ? Array.from(tot.children).map(x => x.textContent.trim()) : [],
                inCells: document.querySelectorAll('#calGrid .cell.inrange').length,
                selCells: document.querySelectorAll('#calGrid .cell.sel').length,
                wkOn: document.querySelectorAll('#wkList .wk-row.on').length,
                dcList: !!q('#dcList'),
                sw: document.documentElement.scrollWidth, iw: window.innerWidth
              };
            }""")
            ok("★ v15 다른 날 1번 더 → 기간 매출 — '12월 1일 ~ 17일' · 기간 태그 · ✕ 기간 해제 · 100,000원",
               sr["dDate"] == f"{D1.month}월 {D1.day}일 ~ {YEST.day}일" and sr["dTag"] == "기간"
               and sr["clearTxt"] == "✕ 기간 해제" and sr["dAmt"] == "100,000원", sr)
            ok("v15 기간 요약 — 17일 · 5건 · 4회 · 손님 4명 · 일자별 17줄 + 합계 · 1일 30,000 / 17일 3건 25,000 / 합계 100,000원",
               sr["dSub"] == f"{rng_day_n}일 · 5건 · 4회 · 손님 4명"
               and sr["rows"] == rng_day_n
               and sr["first"] == [f"{mmdd(D1_STR)} ({WD_S[D1.weekday()]})", "1건", "30,000원"]
               and sr["last"] == [f"{mmdd(YEST_STR)} ({WD_S[YEST.weekday()]})", "3건", "25,000원"]
               and sr["tot"] == ["합계", "5건", "100,000원"], sr)
            ok("v15 기간 음영 — 달력에 기간 칸 17개(.inrange) · 시작·끝 2칸(.sel) · 기간 상세엔 저장 회차 목록 없음 · 넘침 0",
               sr["inCells"] == rng_day_n and sr["selCells"] == 2 and sr["dcList"] is False
               and sr["sw"] <= sr["iw"] + 1 and sr["wkOn"] == 0, sr)
            A.screenshot(path=os.path.join(PREVIEW, "v15_390_sales_range.png"), full_page=True)

            # ✕ 기간 해제 → 시작일(1일) 하루로
            A.click("#clearRange")
            A.wait_for_timeout(300)
            sc1 = A.evaluate(r"""() => {
              const q = (s) => document.querySelector(s);
              const t = (el) => el ? el.textContent.replace(/\s+/g, ' ').trim() : '';
              return {
                dDate: t(q('#detailCard .d-date')), dTag: t(q('#detailCard .d-tag')),
                dAmt: t(q('#detailCard .d-amt')), dSub: t(q('#detailCard .d-sub')),
                clear: !!q('#clearRange'), selCells: document.querySelectorAll('#calGrid .cell.sel').length,
                inCells: document.querySelectorAll('#calGrid .cell.inrange').length,
                wkOn: Array.from(document.querySelectorAll('#wkList .wk-row.on')).map(x => x.getAttribute('data-wk')),
                dcRows: document.querySelectorAll('#dcList .dcrow').length,
                none: Array.from(document.querySelectorAll('#detailCard .d-none')).map(x => t(x)),
                rowT: q('#dcList .dct') ? t(q('#dcList .dct')) : ''
              };
            }""")
            exp_d1_wk = next(i for i, w in enumerate(CUR_WEEKS) if w[0] <= D1_STR <= w[1])
            ok("★ v15 ✕ 기간 해제 → 1일 하루 — 12월 1일 (화) · 30,000원 · 1건 · 1회 · 손님 1명 · 저장 회차 14:00 30,000원",
               sc1["dDate"] == f"{D1.month}월 {D1.day}일 ({WD_S[D1.weekday()]})" and sc1["dTag"] == ""
               and sc1["dAmt"] == "30,000원" and sc1["dSub"] == "1건 · 1회 · 손님 1명" and sc1["clear"] is False
               and sc1["dcRows"] == 1 and sc1["rowT"] == "14:00"
               and sc1["none"] == ["이 날 입력 내역은 없어요"], sc1)
            ok("v15 기간 해제 뒤 달력 — 선택 1칸 · 음영 1칸 · 그 주(1주차) 골드 강조",
               sc1["selCells"] == 1 and sc1["inCells"] == 1 and sc1["wkOn"] == [str(exp_d1_wk)], sc1)

            # 1일 → 3일 기간 (3일짜리)
            A.click(f'#calGrid .cell[data-date="{D3_STR}"]')
            A.wait_for_timeout(300)
            sr3 = A.evaluate(r"""() => {
              const t = (el) => el ? el.textContent.replace(/\s+/g, ' ').trim() : '';
              return { dDate: t(document.querySelector('#detailCard .d-date')), dAmt: t(document.querySelector('#detailCard .d-amt')),
                       dSub: t(document.querySelector('#detailCard .d-sub')),
                       rows: document.querySelectorAll('#detailCard .rng-row').length };
            }""")
            ok("v15 기간(1일~3일) — '12월 1일 ~ 3일' · 75,000원 · 3일 · 2건 · 2회 · 손님 2명 · 3줄 + 합계",
               sr3["dDate"] == f"{D1.month}월 {D1.day}일 ~ {D3.day}일" and sr3["dAmt"] == "75,000원"
               and sr3["dSub"] == "3일 · 2건 · 2회 · 손님 2명" and sr3["rows"] == 4, sr3)

            # ── 주차 줄 클릭 → 그 주가 기간 선택 ──
            A.click('#wkList .wk-row[data-wk="0"]')
            A.wait_for_timeout(350)
            w0 = EXP_W[0]
            w0_days = w0["days"]
            w0_label = (f"{_t.month}월 {int(w0['from'].split('-')[2])}일 ~ {int(w0['to'].split('-')[2])}일"
                        if w0["from"] != w0["to"] else f"{_t.month}월 {int(w0['from'].split('-')[2])}일 ({WD_S[D1.weekday()]})")
            swk = A.evaluate(r"""() => {
              const q = (s) => document.querySelector(s);
              const t = (el) => el ? el.textContent.replace(/\s+/g, ' ').trim() : '';
              return { dDate: t(q('#detailCard .d-date')), dAmt: t(q('#detailCard .d-amt')), dSub: t(q('#detailCard .d-sub')),
                       wkOn: Array.from(document.querySelectorAll('#wkList .wk-row.on')).map(x => x.getAttribute('data-wk')),
                       inCells: document.querySelectorAll('#calGrid .cell.inrange').length,
                       clear: !!q('#clearRange') };
            }""")
            ok("★ v15 주차 줄 클릭 → 그 주가 기간 선택 — 1주차(12/1~12/6) 기간 · 75,000원 · 6일 · 2건 · 2회 · 손님 2명 · 골드 강조",
               swk["dDate"] == w0_label and swk["dAmt"] == f"{w0['total']:,}원"
               and swk["dSub"] == f"{w0_days}일 · {w0['count']}건 · {w0['rounds']}회 · 손님 2명"
               and swk["wkOn"] == ["0"] and swk["inCells"] == w0_days, swk)
            A.click("#clearRange")
            A.wait_for_timeout(250)

            # ── ◀ 전달 / ▶ 다음달 — 선택 해제 · 그 달 매출 ──
            A.click("#prevM")
            A.wait_for_timeout(300)
            sp = A.evaluate(r"""() => {
              const q = (s) => document.querySelector(s);
              const t = (el) => el ? el.textContent.replace(/\s+/g, ' ').trim() : '';
              return { calTitle: t(q('#calTitle')), empty: t(q('#detailCard .d-empty')),
                       wkTtl: t(q('#wkTtl')), wkTotal: t(q('#wkTotal')),
                       wkRows: document.querySelectorAll('#wkList .wk-row').length,
                       wkAmts: Array.from(document.querySelectorAll('#wkList .wk-a')).map(x => x.textContent.trim()),
                       selCells: document.querySelectorAll('#calGrid .cell.sel').length,
                       wkOn: document.querySelectorAll('#wkList .wk-row.on').length,
                       sw: document.documentElement.scrollWidth, iw: window.innerWidth };
            }""")
            ok("★ v15 ◀ 전달 — 2026년 11월 달력 · 선택 해제(안내 문구) · 11월 매출 0원 · 주차 전부 '—' · 넘침 0",
               sp["calTitle"] == f"{PREV_M[0]}년 {PREV_M[1]}월"
               and "달력에서 날짜를 누르면" in sp["empty"]
               and sp["wkTtl"] == f"{PREV_M[1]}월 매출" and sp["wkTotal"] == "0원"
               and sp["wkRows"] == len(PREV_WEEKS) and all(x == "—" for x in sp["wkAmts"])
               and sp["selCells"] == 0 and sp["wkOn"] == 0 and sp["sw"] <= sp["iw"] + 1, sp)
            prev_pick = f"{PREV_M[0]:04d}-{PREV_M[1]:02d}-10"
            A.click(f'#calGrid .cell[data-date="{prev_pick}"]')
            A.wait_for_timeout(250)
            pd = A.evaluate(r"""() => {
              const t = (el) => el ? el.textContent.replace(/\s+/g, ' ').trim() : '';
              return { dDate: t(document.querySelector('#detailCard .d-date')), dAmt: t(document.querySelector('#detailCard .d-amt')) };
            }""")
            pd_date = datetime.date(PREV_M[0], PREV_M[1], 10)
            ok("v15 전달 달 날짜 클릭 — 11월 10일 (화) · 0원",
               pd["dDate"] == f"11월 10일 ({WD_S[pd_date.weekday()]})" and pd["dAmt"] == "0원", pd)
            A.click("#nextM")
            A.wait_for_timeout(300)
            sn = A.evaluate(r"""() => {
              const q = (s) => document.querySelector(s);
              const t = (el) => el ? el.textContent.replace(/\s+/g, ' ').trim() : '';
              return { calTitle: t(q('#calTitle')), wkTtl: t(q('#wkTtl')), wkTotal: t(q('#wkTotal')),
                       empty: t(q('#detailCard .d-empty')) };
            }""")
            ok("★ v15 ▶ 다음달 — 2026년 12월 복귀 · 선택 해제 · 12월 매출 183,000원 그대로",
               sn["calTitle"] == f"{_t.year}년 {_t.month}월" and sn["wkTtl"] == f"{_t.month}월 매출"
               and sn["wkTotal"] == f"{exp_wk_total:,}원" and "달력에서 날짜를 누르면" in sn["empty"], sn)

            # ── 선택 삭제 · 복구 (v7 기능 유지) — 어제 저장 회차 1회 ──
            A.click(f'#calGrid .cell[data-date="{YEST_STR}"]')
            A.wait_for_timeout(250)
            A.click("#dcList .dcdel")
            A.wait_for_timeout(400)
            sd1 = A.evaluate(r"""() => {
              const q = (s) => document.querySelector(s);
              const t = (el) => el ? el.textContent.replace(/\s+/g, ' ').trim() : '';
              const recs = JSON.parse(localStorage.getItem('seori.dayclose.v1.recs') || '[]');
              const old = recs.find(r => r.id === 'dcold') || {};
              return { dcRows: document.querySelectorAll('#dcList .dcrow').length,
                       dAmt: t(q('#detailCard .d-amt')), dSub: t(q('#detailCard .d-sub')),
                       rb: !!q('#restoreBox'), rbTxt: q('#restoreBox') ? t(q('#restoreBox')) : '',
                       rbBtn: q('#restoreBox [data-dr-act="trash"]') ? t(q('#restoreBox [data-dr-act="trash"]')) : '',
                       delDis: q('#btnDcDel') ? q('#btnDcDel').disabled : null,
                       allDis: q('#dcAll') ? q('#dcAll').disabled : null,
                       none: Array.from(document.querySelectorAll('#detailCard .d-none')).map(x => t(x)),
                       cellY: t(q('#calGrid .cell[data-date="__Y__"] .da')),
                       del: !!old.del, toast: t(q('#toast')) };
            }""".replace("__Y__", YEST_STR))
            ok("★ v15 회차 🗑️ 삭제 — 어제 매출 5,000원(입력 1건)으로 줄고 · 달력 칸 '0.5만' · 목록 없음 · ↩️ 복구 1 활성 · del=true",
               sd1["dcRows"] == 0 and sd1["dAmt"] == "5,000원" and sd1["dSub"] == "1건 · 1회 · 손님 1명"
               and sd1["rb"] is True and sd1["rbBtn"] == "↩️ 복구 1" and "삭제한 회차1회 · 20,000원" in sd1["rbTxt"]
               and (sd1["delDis"] in (True, None)) and (sd1["allDis"] in (True, None))
               and any("이 날 저장된 마감 내역은 없어요" in x for x in sd1["none"])
               and sd1["cellY"] == "0.5만" and sd1["del"] is True
               and "1건 삭제했어요" in sd1["toast"], sd1)
            A.click('#restoreBox [data-dr-act="trash"]')
            A.wait_for_timeout(200)
            sdc = A.evaluate("""() => ({ hidden: document.querySelector('#confirmSheet').hidden,
              title: document.querySelector('#cfTitle').textContent, body: document.querySelector('#cfBody').textContent,
              okTxt: document.querySelector('#cfOk').textContent, okCls: document.querySelector('#cfOk').className,
              okDis: document.querySelector('#cfOk').disabled }) """)
            ok("★ v17 회차 ↩️ 복구 확인 창 — '삭제한 저장 회차를 되살릴까요?' · 0.45초 잠김 · 초록 확인 버튼 · 확인 전에는 그대로",
               sdc["hidden"] is False and sdc["title"] == "삭제한 저장 회차를 되살릴까요?"
               and "1회" in sdc["body"] and "매출 합계에 다시 더해져요" in sdc["body"]
               and sdc["okTxt"] == "확인 — 되살리기" and sdc["okCls"] == "btn primary" and sdc["okDis"] is True
               and A.evaluate("() => JSON.parse(localStorage.getItem('seori.dayclose.v1.recs')||'[]').filter(r=>r.del).length") >= 1,
               sdc)
            A.wait_for_timeout(460)
            A.evaluate("() => document.querySelector('#cfOk').click()")
            A.wait_for_timeout(450)
            sd2 = A.evaluate(r"""() => {
              const q = (s) => document.querySelector(s);
              const t = (el) => el ? el.textContent.replace(/\s+/g, ' ').trim() : '';
              const recs = JSON.parse(localStorage.getItem('seori.dayclose.v1.recs') || '[]');
              const old = recs.find(r => r.id === 'dcold') || {};
              return { dcRows: document.querySelectorAll('#dcList .dcrow').length,
                       dAmt: t(q('#detailCard .d-amt')),
                       rb: !!q('#restoreBox'),
                       cellY: t(q('#calGrid .cell[data-date="__Y__"] .da')),
                       del: !!old.del, toast: t(q('#toast')) };
            }""".replace("__Y__", YEST_STR))
            ok("★ v15 ↩️ 복구 — 어제 저장 회차 되살아나 25,000원 · 달력 '2.5만' · 복구 상자 사라짐 · del=false",
               sd2["dcRows"] == 1 and sd2["dAmt"] == "25,000원" and sd2["rb"] is False
               and sd2["cellY"] == "2.5만" and sd2["del"] is False and "1건을 되살렸어요" in sd2["toast"], sd2)
            # 체크박스로 고르고 '선택 삭제 N'
            A.click("#dcList .dcchk")
            A.wait_for_timeout(250)
            sd3 = A.evaluate(r"""() => {
              const t = (el) => el ? el.textContent.replace(/\s+/g, ' ').trim() : '';
              const del = document.querySelector('#btnDcDel');
              return { txt: t(del), dis: del.disabled };
            }""")
            ok("v15 저장 회차 체크박스 → '선택 삭제 1' 활성", sd3["txt"] == "선택 삭제 1" and sd3["dis"] is False, sd3)
            A.click("#btnDcDel")
            A.wait_for_timeout(400)
            sd4 = A.evaluate("() => ({ rows: document.querySelectorAll('#dcList .dcrow').length, toast: document.querySelector('#toast').textContent })")
            ok("★ v15 선택 삭제 1 → 회차 사라짐 · 토스트 '1건 삭제했어요'", sd4["rows"] == 0 and "1건 삭제했어요" in sd4["toast"], sd4)
            A.click('#restoreBox [data-dr-act="trash"]')
            A.wait_for_timeout(560)
            A.evaluate("() => document.querySelector('#cfOk').click()")
            A.wait_for_timeout(420)
            A.click("#dcAll")
            A.wait_for_timeout(200)
            sd5 = A.evaluate("""() => { const a = document.querySelector('#dcAll'); return { chk: a.checked, dis: a.disabled }; }""")
            ok("v15 전체 선택(#dcAll) → 체크 상태", sd5["chk"] is True and sd5["dis"] is False, sd5)
            A.click("#dcAll")
            A.wait_for_timeout(200)
            ok("v15 전체 선택 해제 → 선택 삭제 비활성",
               A.evaluate("() => document.querySelector('#btnDcDel').disabled") is True, "")
            # v12 💾 저장 스냅샷은 매출 회차/합계에 더해지지 않는다
            recs_now = ls_json(A, "seori.dayclose.v1.recs") or []
            ok("v15 회귀 — v12 💾 저장 스냅샷은 매출 회차로 쌓이지 않음 (저장 회차 3회 그대로 · 오늘 0회 · 83,000원)",
               len(recs_now) == 3 and [r.get("id") for r in recs_now] == ["dcold", "dcm1", "dcm3"]
               and not any(r.get("date") == T_STR for r in recs_now), [r.get("id") for r in recs_now])
            # 오늘 선택으로 되돌림
            A.click(f'#calGrid .cell[data-date="{T_STR}"]')
            A.wait_for_timeout(250)
            A.evaluate("() => window.scrollTo(0, 0)")
            A.wait_for_timeout(100)

            # ── 오늘 입력 내역과 같은 판매를 저장한 마감 회차(중복 스냅샷)는 두 번 세지 않는다 ──
            dup_n = A.evaluate(r"""() => {
              const items = [];
              for (let i = 0; i < localStorage.length; i++){
                const k = localStorage.key(i);
                if (k && k.indexOf('seori.entry.v1.') === 0){
                  const e = JSON.parse(localStorage.getItem(k));
                  if (e && e.date === '__T__') items.push({ no: e.no, date: e.date, tiktok: e.tiktok, kakao: e.kakao, price: e.price, ts: e.ts });
                }
              }
              const recs = JSON.parse(localStorage.getItem('seori.dayclose.v1.recs') || '[]');
              recs.push({ id: 'dcdup', date: '__T__', at: '__T__T20:30:00', total: 83000, count: items.length, items: items, del: false, delAt: '' });
              localStorage.setItem('seori.dayclose.v1.recs', JSON.stringify(recs));
              localStorage.setItem('seori.dayclose.v1.recsUp', String(Date.now()));
              return items.length;
            }""".replace("__T__", T_STR))
            reload_to(A, "sales")
            A.wait_for_timeout(400)
            sdup = A.evaluate(r"""() => {
              const q = (s) => document.querySelector(s);
              const t = (el) => el ? el.textContent.replace(/\s+/g, ' ').trim() : '';
              return { todayAmt: t(q('#todayAmt')), todaySub: t(q('#todaySub')),
                       dAmt: t(q('#detailCard .d-amt')), dSub: t(q('#detailCard .d-sub')),
                       dcRows: document.querySelectorAll('#dcList .dcrow').length,
                       dcAmt: q('#dcList .dcamt') ? t(q('#dcList .dcamt')) : '',
                       cap: Array.from(document.querySelectorAll('#detailCard .d-tcap')).map(x => t(x)),
                       cellT: t(q('#calGrid .cell[data-date="__T__"] .da')) };
            }""".replace("__T__", T_STR))
            ok("★ v15 중복 방지 — 오늘 입력 내역을 그대로 저장한 마감 회차(스냅샷)가 있어도 오늘 매출은 한 번만 센다 (83,000원 · 10건 · 1회 · 8.3만)",
               dup_n == 10 and sdup["todayAmt"] == "83,000원" and sdup["todaySub"] == "10건 · 1회 · 손님 6명"
               and sdup["dAmt"] == "83,000원" and sdup["dSub"] == "10건 · 1회 · 손님 6명"
               and sdup["dcRows"] == 1 and sdup["dcAmt"] == "83,000원"
               and "1회 · 10건" in sdup["cap"][1] and sdup["cellT"] == "8.3만", (dup_n, sdup))
            A.click("#dcList .dcdel")
            A.wait_for_timeout(400)
            sdup2 = A.evaluate("""() => ({ amt: document.querySelector('#todayAmt').textContent.replace(/\\s+/g,' ').trim(),
                                           sub: document.querySelector('#todaySub').textContent.replace(/\\s+/g,' ').trim(),
                                           rows: document.querySelectorAll('#dcList .dcrow').length })""")
            ok("v15 중복 회차 🗑️ 삭제 — 오늘 매출은 그대로 83,000원 · 10건 · 1회 (입력 내역이 남아 있으니 변하지 않음)",
               sdup2["amt"] == "83,000원" and sdup2["sub"] == "10건 · 1회 · 손님 6명" and sdup2["rows"] == 0, sdup2)
            A.click('#restoreBox [data-dr-act="trash"]')
            A.wait_for_timeout(560)
            A.evaluate("() => document.querySelector('#cfOk').click()")
            A.wait_for_timeout(420)
            sdup3 = A.evaluate("""() => ({ amt: document.querySelector('#todayAmt').textContent.replace(/\\s+/g,' ').trim(),
                                           rows: document.querySelectorAll('#dcList .dcrow').length })""")
            ok("v15 중복 회차 ↩️ 복구 — 저장 회차 돌아오고 오늘 매출 83,000원 그대로",
               sdup3["amt"] == "83,000원" and sdup3["rows"] == 1, sdup3)
            ok("A 콘솔 오류 0", not [e for e in errs if "favicon" not in e],
               [e for e in errs if "favicon" not in e][:5])
            ctxA.close()

            # ═══════════════════════════════════════════════════════════════
            # B. 새 기기(저장 전) — 초기화 → 새 판매 → 복구(대체) · 번호 정리 · 인라인 수정 · 택배비/안내문구
            # ═══════════════════════════════════════════════════════════════
            ctxB, B = open_app(browser, seed=SEED_A, errs=errs)
            B.wait_for_timeout(300)
            b0 = B.evaluate(r"""() => ({ meta: document.querySelector('#taMeta').textContent.replace(/\s+/g, ' ').trim(),
              restoreDis: document.querySelector('#btnTodayRestore').disabled,
              saveDis: document.querySelector('#btnTodaySave').disabled })""")
            ok("B 저장 전 — 복구 비활성 · 안내 '아직 저장 전'",
               b0["restoreDis"] is True and b0["saveDis"] is False
               and "아직 저장 전" in b0["meta"], b0)

            B.click("#btnTodayReset")
            B.wait_for_timeout(520)
            B.click("#cfOk")
            B.wait_for_timeout(450)
            ok("B 초기화 → 0건 · 다음 순번 1 · 복구 활성(직전 백업)",
               len(rows_of(B)) == 0 and B.input_value("#inpNo") == "1"
               and B.evaluate("() => !document.querySelector('#btnTodayRestore').disabled")
               and B.evaluate("() => document.querySelector('#btnTodaySave').disabled"), "")

            # 초기화 뒤 새 판매 1건 등록 (1번)
            B.fill("#inpTikTok", "새손님")
            B.fill("#inpPrice", "5000")
            B.click("#btnSubmit")
            B.wait_for_timeout(420)
            ok("초기화 뒤 새 판매 등록 → 1건 · 1번 · 5,000원",
               len(rows_of(B)) == 1 and rows_of(B)[0]["no"] == "1"
               and "5,000원" in B.text_content("#topSum"), rows_of(B))

            # ↩️ 복구 → 직전 초기화 상태 10건으로 '대체' (새로 넣은 1건은 사라짐 · 중복 없음)
            B.click("#btnTodayRestore")
            B.wait_for_timeout(500)
            rb = rows_of(B)
            ok("★ ↩️ 복구 — 초기화 직전 10건(18~27)으로 대체 (그 뒤 넣은 새손님 1건은 사라지고 11건이 되지 않음)",
               len(rb) == 10 and sorted(int(r["no"]) for r in rb) == list(range(18, 28))
               and "83,000원" in B.text_content("#topSum")
               and all(r["tt"] != "새손님" for r in rb)
               and B.evaluate("() => document.querySelector('#btnTodayRestore').disabled"), rb)
            ok("B 백업 소진 + 스냅샷 없음 → 복구 버튼 비활성 · '아직 저장 전'",
               ls_json(B, "seori.entry.bak.v1.last") is None
               and "아직 저장 전" in B.text_content("#taMeta"), "")

            # 🔢 번호 정리 회귀 — 확인 창 → 1..10
            B.click("#btnNoSort")
            B.wait_for_timeout(150)
            cfr = B.evaluate("""() => ({ hidden: document.querySelector('#confirmSheet').hidden,
              title: document.querySelector('#cfTitle').textContent,
              body: document.querySelector('#cfBody').textContent,
              okTxt: document.querySelector('#cfOk').textContent, okDis: document.querySelector('#cfOk').disabled })""")
            ok("회귀 — 🔢 번호 정리 확인 창('번호를 1부터 차례대로 다시 매길까요?') · 잠김",
               cfr["hidden"] is False and "번호를 1부터 차례대로" in cfr["title"]
               and "10건" in cfr["body"] and "1, 2, 3 … 10" in cfr["body"]
               and cfr["okTxt"] == "확인 — 번호 정리" and cfr["okDis"] is True, cfr)
            B.wait_for_timeout(420)
            B.click("#cfOk")
            B.wait_for_timeout(420)
            rn = rows_of(B)
            ok("번호 정리 → 표는 10→1 내림차순 · 다음 순번 11 · 합계 83,000원 그대로",
               [r["no"] for r in rn] == [str(i) for i in range(10, 0, -1)]
               and B.input_value("#inpNo") == "11" and "83,000원" in B.text_content("#topSum"), [r["no"] for r in rn])

            # 인라인 수정 회귀 — 로망 가격 7,000 → 120,000 (6자리)
            B.evaluate("""() => {
              const r = Array.from(document.querySelectorAll('#todayList .entry'))
                .find(x => x.querySelector('.tc-tt').textContent.trim() === '로망');
              r.querySelector('[data-act="edit"][data-field="price"]').click();
            }""")
            B.wait_for_timeout(260)
            B.fill(".cell-in-price", "120000")
            B.keyboard.press("Enter")
            B.wait_for_timeout(420)
            ed = B.evaluate("""() => {
              const r = Array.from(document.querySelectorAll('#todayList .entry'))
                .find(x => x.querySelector('.tc-tt').textContent.trim() === '로망');
              const pr = r.querySelector('.tc-pr');
              return { pr: pr.textContent.trim(), sw: pr.scrollWidth, cw: pr.clientWidth,
                       topSum: document.querySelector('#topSum').textContent,
                       msg: document.querySelector('#inputMsg').textContent };
            }""")
            ok("회귀 — 인라인 수정: 로망 가격 → 120,000원 (6자리 말줄임 없음) · 오늘 합계 196,000원",
               ed["pr"] == "120,000" and ed["sw"] <= ed["cw"] + 1 and ed["topSum"] == "196,000원"
               and "고" in ed["msg"], ed)

            # 2번 탭 — 통합 입금 안내 1칸 · 택배비 자동(4,000 / 50,000 이상 무료) · 정산서 복사
            goto_tab(B, "statement", 600)
            acct = B.evaluate("""() => ({ text: document.querySelector('#acctText').value,
              total: document.querySelector('#stmtTotal').textContent,
              final: document.querySelector('#stmtFinal').textContent,
              cards: document.querySelectorAll('#stmtList .stmt').length })""")
            ok("회귀 — 2번 탭: 옛 4칸 입금안내가 통합 1칸(#acctText)으로 합쳐짐 · 상품 196,000원 · 카드 6명",
               acct["total"] == "196,000원" and acct["cards"] == 6
               and "토스 1001-7004-5923" in acct["text"] and "예금주 김미희" in acct["text"]
               and "5만원 이상 무배" in acct["text"], acct)

            cardsB = stmt_cards(B)
            se = card_named(cardsB, "스텔라")
            ro = card_named(cardsB, "로망")
            ok("회귀 — 택배비 자동: 스텔라(21,000) + 4,000 → 최종 25,000 / 로망(120,000) 무료배송 → 최종 120,000",
               se and "+ 4,000원" in se["shipTxt"] and "25,000원" in se["finalTxt"]
               and ro and "무료배송 (0원)" in ro["shipTxt"] and "120,000원" in ro["finalTxt"], (se, ro))

            B.evaluate("() => navigator.clipboard.writeText('__init__')")
            stmt_click(B, "로망", "copy-stmt", 380)
            c_ro = clip(B)
            ok("회귀 — 📋 복사: 로망 정산서 글(최종 입금액 120,000원 · 무료배송 (0원) · 입금 안내 문구 포함)",
               c_ro.startswith("[로망 정산서]") and "최종 입금액 120,000원" in c_ro
               and "무료배송 (0원)" in c_ro and "토스 1001-7004-5923" in c_ro
               and "5만원 이상 무배" in c_ro, c_ro)
            B.evaluate("() => navigator.clipboard.writeText('__init__')")
            stmt_click(B, "스텔라", "copy-stmt", 380)
            c_st = clip(B)
            ok("회귀 — 스텔라 정산서 복사: + 택배비 4,000원 · 최종 입금액 25,000원",
               c_st.startswith("[스텔라 정산서]") and "+ 택배비 4,000원" in c_st
               and "최종 입금액 25,000원" in c_st, c_st)

            # 3번 탭 — 로망 총 금액 120,000원 · 오늘 정산 라벨
            goto_tab(B, "customers", 500)
            ok("회귀 — 인라인 수정 값이 고객분류표에도 반영 (로망 총 금액 120,000원) · '오늘 정산' 라벨",
               "120,000원" in B.evaluate("""() => {
                 const c = Array.from(document.querySelectorAll('#custList .cust'))
                   .find(x => x.querySelector('.cust-name').textContent.trim() === '로망');
                 return c ? c.textContent.replace(/\\s+/g, ' ') : '';
               }""") and B.text_content("#custDateLab") == "오늘 정산", "")
            ok("B 콘솔 오류 0", not [e for e in errs if "favicon" not in e],
               [e for e in errs if "favicon" not in e][:5])
            ctxB.close()

            # ═══════════════════════════════════════════════════════════════
            # C. 2번 탭 사진(접었다 펴기 · 연속 찍기 · 여러 장 · ✕ · ＋ · 공유/복사 폴백) + 3번 탭 오늘 정산만
            # ═══════════════════════════════════════════════════════════════
            ctxC, C = open_app(browser, seed=SEED_A, errs=errs)
            C.wait_for_timeout(300)
            goto_tab(C, "statement", 600)
            cardsC = stmt_cards(C)
            ok("2번 탭 — 카드 6장 · 모든 카드에 접힌 사진 영역(기본 접힘: aria-expanded=false · body hidden)",
               len(cardsC) == 6 and all(c["hasPhotoBox"] for c in cardsC)
               and all(c["expanded"] == "false" and c["bodyHidden"] is True for c in cardsC)
               and all(c["toggleTxt"].startswith("📷 사진 추가") and "정산서와 함께 보내요" in c["toggleTxt"] for c in cardsC),
               cardsC[:2])
            ok("2번 탭 — 카드마다 하단 📋 복사 | 📤 공유 (사진 없으면 장수 없음) · 사진 버튼은 접힌 몸통 안",
               all(c["copyTxt"] == "📋 복사" and c["shareTxt"] == "📤 공유" and c["shareN"] == "" for c in cardsC), cardsC[0])
            st0 = card_named(cardsC, "스텔라")
            ok("2번 탭 — 사진 버튼은 접힌 상태에선 보이지 않고(몸통 hidden), 입력 속성은 그대로 준비",
               st0["camIn"] == {"accept": "image/*", "capture": "environment", "multiple": True}
               and st0["pickIn"] == {"accept": "image/*", "capture": None, "multiple": True}
               and st0["btns"] == ["📸 연속 찍기", "🖼️ 여러 장 올리기"], st0)

            # ── v16 390 — 상품 번호 B안(골드 테두리 칩) · 금액 22px · 줄 여백 9px ──
            lns = ln_styles(C)
            ok("★ v16 390 — 2번 탭 모든 줄의 상품 번호가 골드 테두리 칩: 배경 rgb(255,246,223) · 2px solid rgb(217,168,78) · 글씨 rgb(58,42,18) · 그림자 none",
               len(lns) >= 10 and all(not x.get("bad") and x["noBg"] == "rgb(255, 246, 223)" and x["noBorderW"] == "2px"
                                      and x["noBorderStyle"] == "solid" and x["noBorderColor"] == "rgb(217, 168, 78)"
                                      and x["noColor"] == "rgb(58, 42, 18)" and x["iColor"] == "rgb(58, 42, 18)"
                                      and x["noShadow"] == "none" and x["noRadius"] == "12px" for x in lns),
               lns[:2])
            ok("★ v16 390 — 칩 66×44(최소) · 숫자 25px 900 · '번' 18px 900(기울임 없음) · 금액 22px 900 rgb(31,44,37)",
               all(x["noW"] >= 66 and x["noH"] == 44 and x["noSize"] == 25 and x["noWeight"] == "900"
                   and x["bSize"] == 25 and x["bWeight"] == "900" and x["iSize"] == 18 and x["iStyle"] == "normal"
                   and x["amtSize"] == 22 and x["amtWeight"] == "900" and x["amtColor"] == "rgb(31, 44, 37)" for x in lns),
               lns[:2])
            ok("★ v16 390 — 마크업 <b>숫자</b><i>번</i> (예: b='18' i='번') · 줄 여백 9px 2px · gap 10px · 칩/금액이 줄·카드 안에 들어감",
               all(x["b"].isdigit() and x["i"] == "번" and x["no"].endswith("번") and x["amt"].endswith("원")
                   and x["padTop"] == "9px" and x["padBottom"] == "9px" and x["gap"] == "10px"
                   and x["noInLi"] and x["amtInLi"] and x["inCard"] and x["gapPx"] >= 1 for x in lns),
               lns[:3])
            ok("★ v16 390 — 번호·금액 글자 잘림 0 · 가로 넘침 0",
               all(x["noClip"] and x["bClip"] and x["iClip"] and x["amtClip"] and x["sw"] <= x["iw"] + 1 for x in lns[:1])
               and C.evaluate("() => document.documentElement.scrollWidth <= window.innerWidth + 1"),
               lns[:2])
            # 복사 문구는 그대로 (화면 마크업이 바뀌어도 글은 '· 18번  8,000원')
            C.evaluate("() => navigator.clipboard.writeText('__init__')")
            stmt_click(C, "스텔라", "copy-stmt", 380)
            c16 = clip(C)
            ok("★ v16 복사 문구 그대로 — '· 18번  8,000원 · 19번  6,000원 · 20번  7,000원' (번 태그 없음 · 두 칸 띄어쓰기 유지)",
               "· 18번  8,000원\n· 19번  6,000원\n· 20번  7,000원" in c16 and "· 18번 8,000원" not in c16, c16)
            C.screenshot(path=os.path.join(PREVIEW, "v16_390_tab2_gold.png"))

            # 펼치기
            stmt_click(C, "스텔라", "photo-toggle", 350)
            st1 = card_named(stmt_cards(C), "스텔라")
            ok("사진 영역 누르면 펴짐 — aria-expanded=true · body 보임 · 📸 연속 찍기 / 🖼️ 여러 장 올리기 버튼",
               st1["expanded"] == "true" and st1["bodyHidden"] is False
               and st1["btns"] == ["📸 연속 찍기", "🖼️ 여러 장 올리기"]
               and st1["camIn"] == {"accept": "image/*", "capture": "environment", "multiple": True}
               and st1["pickIn"] == {"accept": "image/*", "capture": None, "multiple": True}
               and st1["thumbs"] == [] and st1["padd"] is False, st1)
            C.screenshot(path=os.path.join(PREVIEW, "v13_390_tab2_open_empty.png"))

            # 🖼️ 여러 장 올리기 → 파일 선택창 → 2장
            first_stmt = C.locator("#stmtList .stmt").nth(0)
            with C.expect_file_chooser() as fc:
                first_stmt.locator('[data-act="photo-pick"]').click()
            fc.value.set_files([img_a, img_b])
            C.wait_for_timeout(500)
            st2 = card_named(stmt_cards(C), "스텔라")
            ok("🖼️ 여러 장 올리기 → 2장 첨부 · 썸네일 2 + ＋ 추가 타일 · '📷 사진 2장' · '📤 공유 (2장)'",
               len(st2["thumbs"]) == 2 and st2["padd"] is True and st2["toggleTxt"].startswith("📷 사진 2장")
               and st2["shareTxt"] == "📤 공유 (2장)" and st2["shareN"] == "(2장)"
               and all(t["hasImg"] and t["src"] == "blob:" and t["imgOk"] for t in st2["thumbs"])
               and st2["expanded"] == "true" and st2["bodyHidden"] is False, st2)
            ok("썸네일마다 우상단 ✕ 삭제 버튼(22px) · 안내 토스트",
               all(t["xBox"] and t["xBox"]["w"] >= 20 and t["xBox"]["right"] <= t["box"]["right"] + 1 for t in st2["thumbs"])
               and "2장 붙였어요" in tab_toast(C)["text"], tab_toast(C))
            C.screenshot(path=os.path.join(PREVIEW, "v13_390_tab2_photos.png"))

            # 📸 연속 찍기 → 1장 더
            with C.expect_file_chooser() as fc:
                first_stmt.locator('[data-act="photo-cam"]').click()
            fc.value.set_files([img_d])
            C.wait_for_timeout(450)
            st3 = card_named(stmt_cards(C), "스텔라")
            ok("📸 연속 찍기 → 1장 붙어 3장 · '📤 공유 (3장)'",
               len(st3["thumbs"]) == 3 and st3["toggleTxt"].startswith("📷 사진 3장")
               and st3["shareTxt"] == "📤 공유 (3장)", st3["toggleTxt"])

            # ＋ 추가 타일 → 1장 더 (4장)
            with C.expect_file_chooser() as fc:
                first_stmt.locator('[data-act="photo-add"]').click()
            fc.value.set_files([img_c])
            C.wait_for_timeout(450)
            st4 = card_named(stmt_cards(C), "스텔라")
            ok("＋ 추가 타일 → 1장 더 붙어 4장 · '📷 사진 4장' · '📤 공유 (4장)'",
               len(st4["thumbs"]) == 4 and st4["toggleTxt"].startswith("📷 사진 4장")
               and st4["shareTxt"] == "📤 공유 (4장)", st4["toggleTxt"])

            # 두 번째 썸네일 ✕ → 3장 남음 (png1 · jpg2 · png2)
            C.evaluate("""() => {
              const cs = Array.from(document.querySelectorAll('#stmtList .stmt'));
              const c = cs.find(x => x.querySelector('.cust-name').textContent.trim() === '스텔라');
              c.querySelectorAll('.pthumb .px')[1].click();
            }""")
            C.wait_for_timeout(400)
            st5 = card_named(stmt_cards(C), "스텔라")
            ok("썸네일 ✕ → 그 사진만 빠져 3장 · '📷 사진 3장' · '📤 공유 (3장)' · 토스트",
               len(st5["thumbs"]) == 3 and st5["toggleTxt"].startswith("📷 사진 3장")
               and st5["shareTxt"] == "📤 공유 (3장)"
               and "사진을 뺐어요 · 3장 남았어요" in tab_toast(C)["text"], (st5["toggleTxt"], tab_toast(C)))

            # 접기 — 사진이 있어도 접히고, 공유는 바로 가능
            stmt_click(C, "스텔라", "photo-toggle", 350)
            st6 = card_named(stmt_cards(C), "스텔라")
            ok("★ 다시 누르면 접힘 — aria-expanded=false · body hidden · '📷 사진 3장' · '📤 공유 (3장)' 버튼은 그대로 보여 바로 공유 가능",
               st6["expanded"] == "false" and st6["bodyHidden"] is True
               and st6["toggleTxt"].startswith("📷 사진 3장")
               and st6["shareTxt"] == "📤 공유 (3장)" and st6["shareDisabled"] is False, st6)
            C.screenshot(path=os.path.join(PREVIEW, "v13_390_tab2_collapsed_3.png"))

            # ── 공유 mock 검증 ──
            install_share_stub(C, "files")
            stmt_click(C, "스텔라", "share-stmt", 450)
            sh = C.evaluate("() => window.__shared || []")
            ok("★ 📤 공유 (3장) — navigator.share({ files: 3장, text: 정산서 글 }) 한 번에",
               len(sh) == 1 and sh[0]["hasFiles"] is True and sh[0]["n"] == 3
               and sh[0]["names"] == ["정산서_스텔라_1.png", "정산서_스텔라_2.jpg", "정산서_스텔라_3.png"]
               and sh[0]["types"][0] == "image/png" and sh[0]["types"][1] == "image/jpeg"
               and all(s > 0 for s in sh[0]["sizes"])
               and "[스텔라 정산서]" in sh[0]["text"] and "최종 입금액 25,000원" in sh[0]["text"]
               and "+ 택배비 4,000원" in sh[0]["text"]
               and "📤 정산서와 사진 3장을 공유했어요" in tab_toast(C)["text"], (sh, tab_toast(C)))

            # 사진 없는 카드 — 글만 공유
            install_share_stub(C, "files")
            stmt_click(C, "왕자", "share-stmt", 450)
            sh2 = C.evaluate("() => window.__shared || []")
            wz = card_named(stmt_cards(C), "왕자")
            ok("사진 없는 왕자 카드 — 📤 공유(장수 없음) → 글만 공유 · 사진 영역은 여전히 기본 접힘",
               wz["shareTxt"] == "📤 공유" and wz["expanded"] == "false" and wz["bodyHidden"] is True
               and len(sh2) == 1 and sh2[0]["hasFiles"] is False and sh2[0]["n"] == 0
               and "[왕자 정산서]" in sh2[0]["text"] and "최종 입금액 22,000원" in sh2[0]["text"]
               and "📤 정산서를 공유했어요" in tab_toast(C)["text"], (wz, sh2))

            # canShare({files}) 미지원 → 글만 공유 폴백
            install_share_stub(C, "textonly")
            stmt_click(C, "스텔라", "share-stmt", 450)
            sh3 = C.evaluate("() => window.__shared || []")
            ok("canShare({files}) false → 텍스트만 공유 폴백 · 안내 토스트",
               len(sh3) == 1 and sh3[0]["hasFiles"] is False and sh3[0]["n"] == 0
               and "[스텔라 정산서]" in sh3[0]["text"]
               and "사진 공유가 안 돼서 정산서 글만 공유했어요" in tab_toast(C)["text"], (sh3, tab_toast(C)))

            # navigator.share 자체가 없는 기기 → 글만 복사 폴백
            install_share_stub(C, "none")
            C.evaluate("() => navigator.clipboard.writeText('__init__')")
            stmt_click(C, "스텔라", "share-stmt", 450)
            cfb = clip(C)
            ok("공유 미지원 기기 — 정산서 글만 자동 복사 + 안내 토스트",
               cfb.startswith("[스텔라 정산서]") and "최종 입금액 25,000원" in cfb
               and "이 기기에서는 공유가 안 돼서 정산서 글만 복사했어요" in tab_toast(C)["text"],
               (cfb[:40], tab_toast(C)))

            # 📋 복사 — 정산서 글만 클립보드 · 버튼 잠깐 '✅ 복사됨'
            C.evaluate("() => navigator.clipboard.writeText('__init__')")
            stmt_click(C, "스텔라", "copy-stmt", 300)
            ccopy = clip(C)
            copied_lbl = C.evaluate("""() => {
              const c = Array.from(document.querySelectorAll('#stmtList .stmt'))
                .find(x => x.querySelector('.cust-name').textContent.trim() === '스텔라');
              return c.querySelector('[data-act="copy-stmt"]').textContent.trim();
            }""")
            ok("📋 복사 → 정산서 글만 클립보드에 (사진 없음) · 잠깐 '✅ 복사됨'",
               ccopy.startswith("[스텔라 정산서]") and "최종 입금액 25,000원" in ccopy
               and "사진" not in ccopy.split("최종 입금액")[0] and copied_lbl == "✅ 복사됨",
               (ccopy[:50], copied_lbl))
            C.wait_for_timeout(1700)
            re_lbl = C.evaluate("""() => {
              const c = Array.from(document.querySelectorAll('#stmtList .stmt'))
                .find(x => x.querySelector('.cust-name').textContent.trim() === '스텔라');
              return c.querySelector('[data-act="copy-stmt"]').textContent.trim();
            }""")
            ok("복사 버튼 라벨 원복 → '📋 복사'", re_lbl == "📋 복사", re_lbl)

            # ── 3번 탭 — 고객분류표 오늘 정산서만 (#25253) ──
            goto_tab(C, "customers", 550)
            c3 = C.evaluate(r"""() => {
              const t = (el) => el ? el.textContent.replace(/\s+/g, ' ').trim() : '';
              const cards = Array.from(document.querySelectorAll('#custList .cust'));
              return {
                names: cards.map(c => c.querySelector('.cust-name').textContent.trim()),
                count: t(document.querySelector('#custCount')),
                dateLab: t(document.querySelector('#custDateLab')),
                firstTxt: cards[0] ? cards[0].textContent.replace(/\s+/g, ' ') : '',
                linked: cards.filter(c => c.getAttribute('data-linked') === '1').length,
                badge: cards[0] && cards[0].querySelector('.linkbadge') ? t(cards[0].querySelector('.linkbadge')) : '',
                addrTxt: cards[0] && cards[0].querySelector('.slim-addr') ? t(cards[0].querySelector('.slim-addr')) : '',
                sw: document.documentElement.scrollWidth, iw: window.innerWidth
              };
            }""")
            ok("★ 3번 탭 — 고객분류표에 오늘 정산서 손님 6명만 (어제 '옛테스트'는 섞이지 않음) · '오늘 정산' 날짜 알약",
               c3["names"] == ["스텔라", "왕자", "ชมพู", "kanya.n", "แตงโม", "로망"]
               and "옛테스트" not in c3["names"] and c3["count"] == "6명"
               and c3["dateLab"] == "오늘 정산" and c3["sw"] <= c3["iw"] + 1, c3)
            ok("3번 탭 — 스텔라 카드 오늘 3건(21,000원) · 주소록 자동 연결 ✓ + 주소 요약 · 고객 주소록 1명",
               "총 구매 3건" in c3["firstTxt"] and "21,000원" in c3["firstTxt"]
               and c3["linked"] == 1 and c3["badge"] == "✓ 주소 연결됨"
               and "서울 강남구" in c3["addrTxt"], c3)
            C.screenshot(path=os.path.join(PREVIEW, "v13_390_tab3_today.png"))

            # 2번 탭 날짜를 어제로 → 3번 탭도 그 날짜만
            goto_tab(C, "statement", 400)
            C.evaluate("""(d) => {
              const el = document.querySelector('#stmtDate');
              el.value = d; el.dispatchEvent(new Event('change', {bubbles: true}));
            }""", YEST_STR)
            C.wait_for_timeout(500)
            y_stmt = C.evaluate("""() => ({
              cards: Array.from(document.querySelectorAll('#stmtList .stmt')).map(c => c.querySelector('.cust-name').textContent.trim()),
              count: document.querySelector('#stmtCount').textContent
            })""")
            goto_tab(C, "customers", 500)
            y_cust = C.evaluate(r"""() => ({
              names: Array.from(document.querySelectorAll('#custList .cust')).map(c => c.querySelector('.cust-name').textContent.trim()),
              dateLab: document.querySelector('#custDateLab').textContent.trim(),
              count: document.querySelector('#custCount').textContent.trim()
            })""")
            ok("★ 2번 탭 날짜를 어제로 바꾸면 3번 탭도 그 날 정산서 손님만 (옛테스트 1명 · '12월 17일 정산')",
               y_stmt["cards"] == ["옛테스트"] and y_cust["names"] == ["옛테스트"]
               and y_cust["count"] == "1명" and y_cust["dateLab"] == YEST_LABEL, (y_stmt, y_cust))

            # 오늘로 되돌리면 다시 오늘 6명
            goto_tab(C, "statement", 350)
            C.click("#btnToday")
            C.wait_for_timeout(450)
            goto_tab(C, "customers", 500)
            back3 = C.evaluate("""() => ({ names: Array.from(document.querySelectorAll('#custList .cust')).map(c => c.querySelector('.cust-name').textContent.trim()),
              dateLab: document.querySelector('#custDateLab').textContent.trim() })""")
            ok("'오늘' 버튼 → 고객분류표도 오늘 6명으로 복귀",
               back3["names"] == ["스텔라", "왕자", "ชมพู", "kanya.n", "แตงโม", "로망"]
               and back3["dateLab"] == "오늘 정산", back3)

            # 검색 회귀
            C.fill("#custSearch", "kanya")
            C.wait_for_timeout(280)
            ok("회귀 — 고객분류표 검색 'kanya' → kanya.n 한 명 · '1명 찾음'",
               C.evaluate("""() => Array.from(document.querySelectorAll('#custList .cust')).filter(c => !c.hidden).map(c => c.querySelector('.cust-name').textContent.trim())""") == ["kanya.n"]
               and "1명 찾음" in C.text_content("#custCount"), C.text_content("#custCount"))
            C.click("#custSearchX")
            C.wait_for_timeout(260)
            ok("검색어 지우기 → 다시 6명", "6명" == C.text_content("#custCount").strip(), C.text_content("#custCount"))

            # 카드 삭제 → ↩️ 복구 회귀 (v10)
            C.evaluate("""() => {
              const c = Array.from(document.querySelectorAll('#custList .cust'))
                .find(x => x.querySelector('.cust-name').textContent.trim() === '왕자');
              c.querySelector('[data-act="del-card"]').click();
            }""")
            C.wait_for_timeout(420)
            del1 = C.evaluate("""() => ({ n: document.querySelectorAll('#custList .cust').length,
              undoDis: document.querySelector('#cjCardUndo').disabled,
              entries: Object.keys(JSON.parse(JSON.stringify(localStorage))).filter(k => k.indexOf('seori.entry.v1.') === 0).length })""")
            ok("회귀 — 고객 카드 삭제 → 카드 5명 · 판매 내역은 그대로(11건: 오늘10+어제1) · ↩️ 복구 활성",
               del1["n"] == 5 and del1["undoDis"] is False and del1["entries"] == 11, del1)
            C.click("#cjCardUndo")
            C.wait_for_timeout(420)
            ok("↩️ 카드 복구 → 다시 6명", C.evaluate("() => document.querySelectorAll('#custList .cust').length") == 6, "")

            # 보관 → 📂 보관함 → 꺼내기 회귀 (v11)
            C.evaluate("""() => {
              const c = Array.from(document.querySelectorAll('#custList .cust'))
                .find(x => x.querySelector('.cust-name').textContent.trim() === '스텔라');
              c.querySelector('[data-act="keep-card"]').click();
            }""")
            C.wait_for_timeout(420)
            arc_open = C.evaluate("""() => ({ n: document.querySelectorAll('#custList .cust').length,
              arcHidden: document.querySelector('#arcSheet').hidden })""")
            C.click("#cjArchive")
            C.wait_for_timeout(350)
            arc_rows = C.evaluate("""() => Array.from(document.querySelectorAll('#arcList .arc-item')).map(x => x.textContent.replace(/\\s+/g, ' ').trim())""")
            C.evaluate("() => document.querySelector('#arcList .arc-back').click()")
            C.wait_for_timeout(420)
            C.evaluate("() => { const b = document.querySelector('#arcSheetX'); if (b) b.click(); }")
            C.wait_for_timeout(200)
            ok("회귀 — 💾 보관 → 카드 5명 · 📂 보관함에 스텔라 → 꺼내기 → 다시 6명",
               arc_open["n"] == 5 and len(arc_rows) == 1 and "스텔라" in arc_rows[0]
               and C.evaluate("() => document.querySelectorAll('#custList .cust').length") == 6,
               (arc_open, arc_rows))
            no_overflow(C, "390 3번 탭(오늘 정산)")
            ok("C 콘솔 오류 0", not [e for e in errs if "favicon" not in e],
               [e for e in errs if "favicon" not in e][:5])
            ctxC.close()

            # ═══════════════════════════════════════════════════════════════
            # E. 320px 좁은 폰 — 넘침 0 · 3버튼/사진/날짜 알약 클리핑 0
            # ═══════════════════════════════════════════════════════════════
            ctxE, E = open_app(browser, width=320, height=740, seed=SEED_A, errs=errs)
            E.wait_for_timeout(300)
            no_overflow(E, "320 1번 탭")
            e1 = E.evaluate(r"""() => {
              const t = (el) => el ? el.textContent.replace(/\s+/g, ' ').trim() : '';
              const over = (el) => el ? el.scrollWidth - el.clientWidth : 0;
              const btns = ['#btnTodaySave', '#btnTodayReset', '#btnTodayRestore'].map(s => {
                const el = document.querySelector(s); const b = el.getBoundingClientRect();
                return { txt: t(el), over: over(el), w: Math.round(b.width), h: Math.round(b.height), right: Math.round(b.right) };
              });
              const visibleChips = Array.from(document.querySelectorAll('#regChips .chipw')).filter(x => !x.classList.contains('chip-hide'));
              const more = document.querySelector('#chipMore');
              return {
                btns, todayacts: Math.round(document.querySelector('#todayActs').getBoundingClientRect().right),
                visibleChips: visibleChips.length,
                visLabels: visibleChips.map(x => x.querySelector('.nm').textContent.trim()),
                chipOver: visibleChips.reduce((n, x) => n + over(x.querySelector('.chip')), 0),
                xOutside: visibleChips.filter(x => { const c = x.querySelector('.chip').getBoundingClientRect(), b = x.querySelector('.chipx').getBoundingClientRect(); return b.left < c.left || b.right > c.right + 1; }).length,
                moreTxt: more && !more.hidden ? t(more) : '',
                metaOver: over(document.querySelector('#taMeta'))
              };
            }""")
            ok("320 1번 탭 — 3버튼 라벨 안 잘리고 한 줄 들어감(overflow 0) · 글자 넘침 0",
               all(b["over"] <= 1 for b in e1["btns"]) and e1["btns"][2]["right"] <= e1["todayacts"] + 1
               and all(b["h"] >= 40 for b in e1["btns"]), e1["btns"])
            ok("320 — 단골 칩 3줄 접힘(6개 보임 · ✕ 칩 안쪽) · '＋ 1명 더 보기' → 펼치면 7개",
               e1["visibleChips"] == 6 and e1["chipOver"] <= 1 and e1["xOutside"] == 0
               and "1명 더 보기" in e1["moreTxt"], e1)
            E.evaluate("() => document.querySelector('#chipMore').click()")
            E.wait_for_timeout(250)
            no_overflow(E, "320 1번 탭 칩 펼침")
            E.screenshot(path=os.path.join(PREVIEW, "v13_320_tab1.png"))

            goto_tab(E, "statement", 500)
            no_overflow(E, "320 2번 탭(접힘)")
            ln320 = ln_styles(E)
            ok("★ v16 320 — 상품 번호 칩 58×40 · radius 11px · 숫자 21px · '번' 15px · 금액 20px · 줄 여백 8px 2px · gap 8px",
               len(ln320) >= 10 and all(not x.get("bad") and x["noW"] >= 58 and x["noW"] <= 70 and x["noH"] == 40
                                        and x["noRadius"] == "11px" and x["bSize"] == 21 and x["iSize"] == 15
                                        and x["amtSize"] == 20 and x["padTop"] == "8px" and x["padBottom"] == "8px"
                                        and x["gap"] == "8px" and x["noBg"] == "rgb(255, 246, 223)"
                                        and x["noBorderColor"] == "rgb(217, 168, 78)" for x in ln320),
               ln320[:2])
            ok("★ v16 320 — 칩·금액이 줄·카드 안에 들어감 · 글자 잘림 0 · 가로 넘침 0",
               all(x["noInLi"] and x["amtInLi"] and x["inCard"] and x["noClip"] and x["bClip"] and x["iClip"]
                   and x["amtClip"] and x["gapPx"] >= 1 and x["sw"] <= x["iw"] + 1 for x in ln320)
               and E.evaluate("() => document.documentElement.scrollWidth <= window.innerWidth + 1"),
               ln320[:3])
            E.screenshot(path=os.path.join(PREVIEW, "v16_320_tab2_gold.png"))
            E.evaluate("() => { const c = document.querySelector('#stmtList .stmt .photo-toggle'); c.click(); }")
            E.wait_for_timeout(300)
            E.locator("#stmtList .stmt").nth(0).locator('.photo-in.pick').set_input_files([img_a, img_b, img_c])
            E.wait_for_timeout(550)
            e2 = E.evaluate(r"""() => {
              const t = (el) => el ? el.textContent.replace(/\s+/g, ' ').trim() : '';
              const over = (el) => el ? el.scrollWidth - el.clientWidth : 0;
              const c = document.querySelector('#stmtList .stmt');
              const tg = c.querySelector('.photo-toggle');
              const sh = c.querySelector('[data-act="share-stmt"]');
              const cp = c.querySelector('[data-act="copy-stmt"]');
              const row = c.querySelector('.sendrow').getBoundingClientRect();
              const box = c.querySelector('.photo-box').getBoundingClientRect();
              const strip = c.querySelector('.photo-strip');
              return {
                toggle: t(tg), toggleOver: over(tg), expanded: tg.getAttribute('aria-expanded'),
                thumbs: c.querySelectorAll('.pthumb').length, padd: !!c.querySelector('.padd'),
                shareTxt: t(sh), shareOver: over(sh), copyTxt: t(cp), copyOver: over(cp),
                rowIn: Math.round(row.right) <= Math.round(c.getBoundingClientRect().right) + 1,
                boxIn: Math.round(box.right) <= Math.round(c.getBoundingClientRect().right) + 1,
                stripScrolls: strip ? strip.scrollWidth > strip.clientWidth : false
              };
            }""")
            no_overflow(E, "320 2번 탭(사진 3장 펼침)")
            ok("320 — 사진 3장 펼침: '📷 사진 3장' · 썸네일 3 + ＋ · '📤 공유 (3장)' · 버튼/토글 넘침 0",
               e2["expanded"] == "true" and "📷 사진 3장" in e2["toggle"] and e2["thumbs"] == 3 and e2["padd"] is True
               and e2["shareTxt"] == "📤 공유 (3장)" and e2["toggleOver"] <= 1
               and e2["shareOver"] <= 1 and e2["copyOver"] <= 1
               and e2["rowIn"] and e2["boxIn"], e2)
            E.screenshot(path=os.path.join(PREVIEW, "v13_320_tab2_photos.png"))

            # 접으면 다시 짧아짐
            E.evaluate("() => document.querySelector('#stmtList .stmt .photo-toggle').click()")
            E.wait_for_timeout(300)
            e2b = E.evaluate("""() => ({ exp: document.querySelector('#stmtList .stmt .photo-toggle').getAttribute('aria-expanded'),
              hidden: document.querySelector('#stmtList .stmt .photo-body').hidden,
              toggle: document.querySelector('#stmtList .stmt .photo-toggle').textContent.replace(/\\s+/g, ' ').trim() })""")
            no_overflow(E, "320 2번 탭(사진 접힘)")
            ok("320 — 접으면 몸통 숨김 · '📷 사진 3장' · 공유 (3장) 유지",
               e2b["exp"] == "false" and e2b["hidden"] is True and "📷 사진 3장" in e2b["toggle"], e2b)

            goto_tab(E, "customers", 500)
            no_overflow(E, "320 3번 탭(오늘 정산)")
            e3 = E.evaluate(r"""() => {
              const t = (el) => el ? el.textContent.replace(/\s+/g, ' ').trim() : '';
              const lab = document.querySelector('#custDateLab');
              const h2 = document.querySelector('.sec-h.cust-h h2');
              return { lab: t(lab), labOver: lab.scrollWidth - lab.clientWidth, h2Over: h2.scrollWidth - h2.clientWidth,
                       names: Array.from(document.querySelectorAll('#custList .cust-name')).map(x => x.textContent.trim()) };
            }""")
            ok("320 3번 탭 — 날짜 알약 '오늘 정산' · 제목 줄 넘침 0 · 오늘 6명만",
               e3["lab"] == "오늘 정산" and e3["labOver"] <= 1 and e3["h2Over"] <= 1
               and e3["names"] == ["스텔라", "왕자", "ชมพู", "kanya.n", "แตงโม", "로망"], e3)
            E.screenshot(path=os.path.join(PREVIEW, "v13_320_tab3_today.png"))
            # ── 320 v15 매출 탭 ──
            goto_tab(E, "sales", 500)
            no_overflow(E, "320 매출 탭(오늘)")
            es0 = E.evaluate(r"""() => {
              const t = (el) => el ? el.textContent.replace(/\s+/g, ' ').trim() : '';
              const over = (el) => el ? el.scrollWidth - el.clientWidth : 0;
              window.scrollTo(0, 0);
              return {
                todayAmtOver: over(document.querySelector('#todayAmt')),
                todaySubOver: over(document.querySelector('#todaySub')),
                calTitleOver: over(document.querySelector('#calTitle')),
                daClip: Array.from(document.querySelectorAll('#calGrid .da')).filter(el => over(el) > 1).map(el => t(el)),
                cells: document.querySelectorAll('#calGrid .cell[data-date]').length,
                hintOver: over(document.querySelector('.cal-hint')),
                wkTotalOver: over(document.querySelector('#wkTotal')),
                wkRowOver: Array.from(document.querySelectorAll('#wkList .wk-row')).filter(el => over(el) > 1).map(el => t(el)),
                wkPartsOver: Array.from(document.querySelectorAll('#wkList .wk-n, #wkList .wk-r, #wkList .wk-a')).filter(el => over(el) > 1).map(el => t(el)),
                dDateOver: over(document.querySelector('#detailCard .d-date')),
                dAmtOver: over(document.querySelector('#detailCard .d-amt')),
                tdClip: Array.from(document.querySelectorAll('#detailCard .d-tbl tbody td')).filter(el => over(el) > 1).map(el => t(el)),
                sw: document.documentElement.scrollWidth, iw: window.innerWidth
              };
            }""")
            ok("v15 320 — 오늘 카드·달력 제목·힌트·주별/월 금액·글자 잘림 0 · 가로 넘침 0",
               es0["todayAmtOver"] <= 1 and es0["todaySubOver"] <= 1 and es0["calTitleOver"] <= 1
               and not es0["daClip"] and es0["cells"] == _DIM and es0["hintOver"] <= 1
               and es0["wkTotalOver"] <= 1 and not es0["wkRowOver"] and not es0["wkPartsOver"]
               and es0["dDateOver"] <= 1 and es0["dAmtOver"] <= 1 and not es0["tdClip"]
               and es0["sw"] <= es0["iw"] + 1, es0)
            E.screenshot(path=os.path.join(PREVIEW, "v15_320_sales_today.png"), full_page=True)
            E.click(f'#calGrid .cell[data-date="{YEST_STR}"]')
            E.wait_for_timeout(300)
            no_overflow(E, "320 매출 탭(어제)")
            es1 = E.evaluate(r"""() => {
              const t = (el) => el ? el.textContent.replace(/\s+/g, ' ').trim() : '';
              const over = (el) => el ? el.scrollWidth - el.clientWidth : 0;
              const row = document.querySelector('#dcList .dcrow');
              const tools = document.querySelector('#detailCard .dctools');
              return { dcRows: document.querySelectorAll('#dcList .dcrow').length,
                       rowOver: over(row),
                       toolsOver: over(tools), delOver: over(document.querySelector('#btnDcDel')),
                       rb: !!document.querySelector('#restoreBox'),
                       dHeadOver: over(document.querySelector('#detailCard .d-head')),
                       dSubOver: over(document.querySelector('#detailCard .d-sub')),
                       sw: document.documentElement.scrollWidth, iw: window.innerWidth };
            }""")
            ok("v15 320 — 어제 상세: 저장 회차 줄·도구줄·날짜 줄 안 넘침 · dcrow 1줄",
               es1["dcRows"] == 1 and es1["rowOver"] <= 1 and es1["toolsOver"] <= 1 and es1["delOver"] <= 1
               and es1["dHeadOver"] <= 1 and es1["dSubOver"] <= 1 and es1["sw"] <= es1["iw"] + 1, es1)
            E.click(f'#calGrid .cell[data-date="{D1_STR}"]')
            E.wait_for_timeout(300)
            no_overflow(E, "320 매출 탭(기간)")
            es2 = E.evaluate(r"""() => {
              const t = (el) => el ? el.textContent.replace(/\s+/g, ' ').trim() : '';
              const over = (el) => el ? el.scrollWidth - el.clientWidth : 0;
              const head = document.querySelector('#detailCard .d-head');
              return { headOver: over(head), clearOver: over(document.querySelector('#clearRange')),
                       clearTxt: t(document.querySelector('#clearRange')),
                       dAmtOver: over(document.querySelector('#detailCard .d-amt')),
                       rowOver: Array.from(document.querySelectorAll('#detailCard .rng-row')).filter(x => over(x) > 1).length,
                       sw: document.documentElement.scrollWidth, iw: window.innerWidth };
            }""")
            ok("v15 320 — 기간 상세: 날짜 줄 + ✕ 기간 해제 안 넘침 · 일자별 줄 넘침 0",
               es2["clearTxt"] == "✕ 기간 해제" and es2["headOver"] <= 1 and es2["clearOver"] <= 1
               and es2["dAmtOver"] <= 1 and es2["rowOver"] == 0 and es2["sw"] <= es2["iw"] + 1, es2)
            E.screenshot(path=os.path.join(PREVIEW, "v15_320_sales_range.png"), full_page=True)
            ok("E 콘솔 오류 0", not [e for e in errs if "favicon" not in e],
               [e for e in errs if "favicon" not in e][:5])
            ctxE.close()

            # ═══════════════════════════════════════════════════════════════
            # F. v13 390 — 1번 탭 줄 📷 → 2번 탭 자동 등록 · 배지 · 번호순 · 안 찍은 상품 생략 · 콜라주 · 저장/공유
            # ═══════════════════════════════════════════════════════════════
            ctxF, F = open_app(browser, seed=SEED_A, errs=errs)
            F.wait_for_timeout(300)
            install_filltext_hook(F)

            rin = F.evaluate(r"""() => {
              const i = document.querySelector('#rowCamIn');
              if (!i) return null;
              const b = i.getBoundingClientRect();
              return { accept: i.getAttribute('accept'), capture: i.getAttribute('capture'), multiple: i.multiple,
                       hidden: i.hidden, w: Math.round(b.width), h: Math.round(b.height), inSecToday: !!i.closest('#secToday') };
            }""")
            ok("v13 — 1번 탭에 숨은 #rowCamIn (accept=image/* · capture=environment · multiple · 안 보임 · #secToday 안)",
               rin == {"accept": "image/*", "capture": "environment", "multiple": True,
                       "hidden": True, "w": 0, "h": 0, "inSecToday": True}, rin)
            ok("v13 — 1번 탭 힌트 줄 '칸을 누르면 수정 · 📷 누르면 그 손님 정산서 사진'",
               F.text_content("#tblHint").strip() == "👆 칸을 누르면 수정 · 📷 누르면 그 손님 정산서 사진",
               F.text_content("#tblHint"))

            rc0 = row_cams(F)
            no_first = [r for r in rc0 if not r["camHas"]]
            ok("★ v13 — 1번 탭 모든 줄에 📷 + ❌ 나란히 (📷 왼쪽 · ❌ 오른쪽 · 관리 칸 안에 들어감 · 넘침 0)",
               len(rc0) == 10 and all(r["hasCam"] and r["hasDel"] for r in rc0)
               and all(r["camBox"]["right"] <= r["delBox"]["left"] + 1 for r in rc0)
               and all(r["camBox"]["left"] >= r["mgBox"]["left"] - 1 and r["delBox"]["right"] <= r["mgBox"]["right"] + 1 for r in rc0)
               and all(r["mgSW"] <= r["mgCW"] + 1 for r in rc0)
               and all(abs(r["camBox"]["y"] + r["camBox"]["h"] / 2 - (r["delBox"]["y"] + r["delBox"]["h"] / 2)) <= 2 for r in rc0),
               rc0[:2])
            ok("v13 — 관리 칸 폭 390 에서 74px (v12 42px → 확장) · 사진 없는 줄은 연초록 📷 (배지 숫자 없음) · ❌ 연코랄 그대로",
               all(abs(r["mgBox"]["w"] - 74) <= 2 for r in rc0)
               and all(r["camBgC"] == "rgb(227, 241, 231)" and r["camColor"] == "rgb(15, 75, 52)" and r["camN"] == "" for r in no_first)
               and all(r["delBg"] == "rgb(251, 233, 225)" for r in rc0),
               (rc0[0]["mgBox"]["w"], rc0[0]["camBgC"], rc0[0]["delBg"]))

            # 줄 20 스텔라 📷 (먼저 — seq 1) → 1장
            row_click_cam(F, 20, [img_d])
            rc_20 = {r["no"]: r for r in row_cams(F)}
            ok("★ v13 — 줄 20 📷 → 사진 선택창(file chooser) → 그 손님(스텔라) 줄 18·19·20 모두 배지 1 (초록 그라디언트 · 흰 글자)",
               all(rc_20[n]["camHas"] and rc_20[n]["camN"] == "1" and "linear-gradient" in rc_20[n]["camBg"]
                   and rc_20[n]["camColor"] == "rgb(255, 255, 255)" for n in ("18", "19", "20"))
               and all(not rc_20[n]["camHas"] and rc_20[n]["camN"] == "" for n in ("21", "22", "23", "24", "25", "26", "27")),
               {n: (rc_20[n]["camN"], rc_20[n]["camHas"]) for n in rc_20})
            ok("줄 📷 토스트 · aria-label '1장 찍힘, 더 찍기'", "스텔라 정산서에 사진 1장을 붙였어요" in tab_toast(F)["text"]
               and "1장 찍힘" in rc_20["20"]["camAria"], (tab_toast(F), rc_20["20"]["camAria"]))

            # 줄 18 스텔라 📷 2장 (seq 2·3) → 스텔라 3장 (삽입 순서 20 → 18 이지만 정렬은 18 → 20)
            row_click_cam(F, 18, [img_a, img_b], wait=560)
            rc_18 = {r["no"]: r for r in row_cams(F)}
            ok("v13 — 줄 18 📷 로 2장 더 → 스텔라 줄 18·19·20 배지 3 · 다른 손님 그대로 · 토스트 '지금 3장'",
               all(rc_18[n]["camN"] == "3" for n in ("18", "19", "20"))
               and all(rc_18[n]["camN"] == "" for n in ("21", "22", "23", "24", "25", "26", "27"))
               and "스텔라 정산서에 사진 2장을 붙였어요 · 지금 3장" in tab_toast(F)["text"],
               {n: rc_18[n]["camN"] for n in rc_18})

            # 줄 25 ชมพู 📷 1장 (seq 4)
            row_click_cam(F, 25, [img_c])
            rc_25 = {r["no"]: r for r in row_cams(F)}
            ok("v13 — 줄 25 ชมพู 📷 1장 → 25 줄만 배지 1 · 스텔라 3 유지",
               rc_25["25"]["camN"] == "1" and all(rc_25[n]["camN"] == "3" for n in ("18", "19", "20")), {n: rc_25[n]["camN"] for n in rc_25})

            # 2번 탭 — 자동 등록 확인
            goto_tab(F, "statement", 700)
            st_ram = collage_info(F, "스텔라")
            st_mo = collage_info(F, "ชมพู")
            st_wz = collage_info(F, "왕자")
            ok("★ v13 — 2번 탭 스텔라 카드: 자동 등록 3장 · 펼쳐진 상태(📷 사진 3장) · 썸네일 3장 · 합치기 버튼 보임",
               st_ram["thumbs"] == 3 and st_ram["toggleTxt"].startswith("📷 사진 3장")
               and st_ram["expanded"] == "true" and st_ram["bodyHidden"] is False
               and st_ram["hasBtn"] is True and "한 장으로 합치기" in st_ram["btnTxt"] and st_ram["btnN"] == "3장 → 1장"
               and st_ram["shareStmtTxt"] == "📤 공유 (3장)", st_ram)
            ok("★ v13 — 번호 오름차순 정렬 — 삽입 순서(20→18)와 무관하게 썸네일 순서 = 18번 사진(2,3) → 20번 사진(1)",
               thumb_seqs(F, "스텔라") == ["2", "3", "1"], thumb_seqs(F, "스텔라"))
            ok("v13 — ชมพู(1장)은 합치기 버튼 없음 · 왕자(0장)·로망(0장)도 없음 (2장 이상만)",
               st_mo["hasBtn"] is False and st_mo["thumbs"] == 1 and st_mo["hasRes"] is False
               and st_wz["hasBtn"] is False and st_wz["thumbs"] == 0, (st_mo, st_wz))
            no_overflow(F, "v13 390 2번 탭(합치기 버튼)")
            F.screenshot(path=os.path.join(PREVIEW, "v13_390_tab2_before_collage.png"))

            # 🖼️ 한 장으로 합치기 → 3컷(홀수) 콜라주
            fills_reset(F)
            stmt_click(F, "스텔라", "collage", 1100)
            ci3 = collage_info(F, "스텔라")
            fills3 = fills_now(F)
            ok("★ v13 — 🖼️ 한 장으로 합치기 → 3컷 홀수 콜라주 1080×1054 · 결과 카드 '✅ 한 장으로 합쳤어요 · 3컷 · 1080×1054' · 버튼 사라짐",
               ci3["hasRes"] is True and ci3["hasBtn"] is False
               and "✅ 한 장으로 합쳤어요" in ci3["head"] and "3컷 · 1080×1054" in ci3["head"]
               and ci3["img"] and ci3["img"]["ok"] and ci3["img"]["src"] == "blob:"
               and ci3["img"]["w"] == 1080 and ci3["img"]["h"] == 1054,
               (ci3, fills3[:20]))
            ok("v13 — 합본 미리보기 아래 💾 저장(연초록) | 📤 공유(초록 그라디언트 흰 글자) · 안내 줄 · 390 넘침 0",
               ci3["saveTxt"] == "💾 저장" and ci3["shareTxt"] == "📤 공유"
               and ci3["saveBg"] == "rgb(227, 241, 231)" and ci3["shareColor"] == "rgb(255, 255, 255)"
               and "linear-gradient" in ci3["shareBg"] and "합친 사진 1장을 폰에 저장하거나" in ci3["hint"]
               and ci3["sw"] <= ci3["iw"] + 1, ci3)
            ok("★ v13 — 합본 글자: '스텔라 · 3건' · '" + DATEKO + " · 서리놀이터 정산서' · '사진 3장' · '서리놀이터 정산서 · 사진 3컷' · '최종 입금액 25,000원'",
               "스텔라 · 3건" in fills3 and (DATEKO + " · 서리놀이터 정산서") in fills3 and "사진 3장" in fills3
               and "서리놀이터 정산서 · 사진 3컷" in fills3 and "최종 입금액 25,000원" in fills3, fills3)
            badge3 = [x for x in fills3 if x.startswith("#") or x in ("1", "2", "3")]
            ok("★ v13 — 각 컷 좌상단 배지: 해당 상품 번호(entryNo) 있으면 '#번호' — 순서대로 '#18' '#18' '#20'",
               badge3 == ["#18", "#18", "#20"], badge3)
            F.screenshot(path=os.path.join(PREVIEW, "v13_390_tab2_collage_3cut.png"))

            # 💾 저장 → 실제 PNG 다운로드
            with F.expect_download() as dl_info:
                stmt_btn_js(F, "스텔라", "collage-save")
            dl = dl_info.value
            save_path = os.path.join(tmp, "collage_save_3.png")
            dl.save_as(save_path)
            F.wait_for_timeout(250)
            dims3 = Image.open(save_path).size
            ok("★ v13 — 💾 저장 → '정산서_스텔라_합본.png' PNG 1장 다운로드 (실물 1080×1054) · 토스트",
               dl.suggested_filename == "정산서_스텔라_합본.png" and dims3 == (1080, 1054)
               and os.path.getsize(save_path) > 1000
               and "💾 합친 사진 1장을 저장했어요" in tab_toast(F)["text"],
               (dl.suggested_filename, dims3, tab_toast(F)))

            # 📤 공유 (files 지원 기기)
            install_share_stub(F, "files")
            stmt_click(F, "스텔라", "collage-share", 420)
            sh1 = F.evaluate("() => window.__shared || []")
            ok("★ v13 — 📤 공유 → navigator.share({ files:[합본 1장 PNG], text: 정산서 글 }) · 토스트",
               len(sh1) == 1 and sh1[0]["hasFiles"] is True and sh1[0]["n"] == 1
               and sh1[0]["names"] == ["정산서_스텔라_합본.png"] and sh1[0]["types"] == ["image/png"]
               and sh1[0]["sizes"][0] > 1000
               and "[스텔라 정산서]" in sh1[0]["text"] and "최종 입금액 25,000원" in sh1[0]["text"]
               and "18번" in sh1[0]["text"]
               and "📤 합친 사진 1장과 정산서 글을 공유했어요" in tab_toast(F)["text"], (sh1, tab_toast(F)))

            # 📤 공유 — 파일 공유 미지원 기기(canShare false) → 글만 공유
            install_share_stub(F, "textonly")
            stmt_click(F, "스텔라", "collage-share", 420)
            sh2 = F.evaluate("() => window.__shared || []")
            ok("v13 — canShare({files}) false → 합본 대신 정산서 글만 공유 · 안내 토스트",
               len(sh2) == 1 and sh2[0]["hasFiles"] is False and sh2[0]["n"] == 0
               and "[스텔라 정산서]" in sh2[0]["text"]
               and "사진 공유가 안 돼서 정산서 글만 공유했어요" in tab_toast(F)["text"], (sh2, tab_toast(F)))

            # 📤 공유 — navigator.share 없는 기기 → 글만 복사
            install_share_stub(F, "none")
            F.evaluate("() => navigator.clipboard.writeText('__init__')")
            stmt_click(F, "스텔라", "collage-share", 420)
            clipv = clip(F)
            ok("v13 — 공유 미지원 기기 → 합본 대신 정산서 글만 자동 복사 · 안내 토스트",
               clipv.startswith("[스텔라 정산서]") and "최종 입금액 25,000원" in clipv
               and "이 기기에서는 공유가 안 돼서 정산서 글만 복사했어요" in tab_toast(F)["text"],
               (clipv[:40], tab_toast(F)))
            install_share_stub(F, "files")

            # 사진 추가 → 합본 자동 무효화 → 다시 4장 → 1장 버튼
            stmt_file(F, "스텔라", "photo-add", [img_a])
            ci4 = collage_info(F, "스텔라")
            ok("★ v13 — 사진 추가(3→4장) → 합본 자동 무효화(결과 카드 사라짐) · 다시 '4장 → 1장' 버튼 · '📷 사진 4장' · '📤 공유 (4장)'",
               ci4["hasRes"] is False and ci4["hasBtn"] is True and ci4["btnN"] == "4장 → 1장"
               and ci4["thumbs"] == 4 and ci4["toggleTxt"].startswith("📷 사진 4장")
               and ci4["shareStmtTxt"] == "📤 공유 (4장)", ci4)

            # 다시 합치기 → 4컷(짝수) 1080×1268 · 번호 없는 사진은 1..N 자리(4)
            fills_reset(F)
            stmt_click(F, "스텔라", "collage", 1100)
            ci4b = collage_info(F, "스텔라")
            fills4 = fills_now(F)
            ok("v13 — 4컷 짝수 콜라주 1080×1268 · 머리 '4컷 · 1080×1268' · 사진 4장",
               ci4b["hasRes"] is True and "4컷 · 1080×1268" in ci4b["head"]
               and ci4b["img"] and ci4b["img"]["w"] == 1080 and ci4b["img"]["h"] == 1268
               and "사진 4장" in fills4, (ci4b["head"], fills4))
            ok("v13 — 번호 있는 사진 3장은 '#18' '#18' '#20' · 2번 탭에서 붙인(entryNo 없는) 사진은 자리 번호 '4'",
               [x for x in fills4 if x.startswith("#") or x.isdigit()] == ["#18", "#18", "#20", "4"],
               [x for x in fills4 if x.startswith("#") or x.isdigit()])

            # 썸네일 ✕ 빼기 → 합본 자동 무효화 → 다시 3장 → 1장
            thumb_del(F, "스텔라", -1)
            ci_del = collage_info(F, "스텔라")
            ok("★ v13 — 썸네일 ✕(4→3장) → 합본 자동 무효화 · 다시 '3장 → 1장' 버튼 · '📷 사진 3장'",
               ci_del["hasRes"] is False and ci_del["hasBtn"] is True and ci_del["btnN"] == "3장 → 1장"
               and ci_del["thumbs"] == 3 and ci_del["toggleTxt"].startswith("📷 사진 3장"),
               ci_del)

            # 5컷 홀수 — 카드에서 2장 더 붙여 5장 → 1080×1577 · 마지막 컷 가로 전체 폭
            stmt_file(F, "스텔라", "photo-pick", [img_b, img_c])
            ci5a = collage_info(F, "스텔라")
            fills_reset(F)
            stmt_click(F, "스텔라", "collage", 1200)
            ci5 = collage_info(F, "스텔라")
            with F.expect_download() as dl5_info:
                stmt_btn_js(F, "스텔라", "collage-save")
            dl5 = dl5_info.value
            p5 = os.path.join(tmp, "collage_save_5.png")
            dl5.save_as(p5)
            F.wait_for_timeout(250)
            im5 = Image.open(p5).convert("RGB")
            px = im5.load()
            # 5컷: row0 y172..681 · row1 y695..1204 · row2(마지막 홀수 가로 전체 폭) y1218..1513 x24..1056 · footer 1513..1577
            last_left = px[40, 1250]
            last_right = px[1050, 1250]
            outside = px[1070, 1250]
            gap_mid = px[540, 1200]      # row1·row2 사이 GAP(14px) 배경
            ok("★ v13 — 5컷 홀수 콜라주 1080×1577 · 머리 '5컷 · 1080×1577' · '사진 5장'",
               ci5a["hasBtn"] and ci5a["btnN"] == "5장 → 1장" and ci5["hasRes"]
               and "5컷 · 1080×1577" in ci5["head"]
               and ci5["img"] and ci5["img"]["w"] == 1080 and ci5["img"]["h"] == 1577
               and Image.open(p5).size == (1080, 1577)
               and "사진 5장" in fills_now(F), (ci5["head"], ci5["img"], Image.open(p5).size))
            ok("★ v13 — 홀수 5컷: 마지막 컷이 가로 전체 폭(왼쪽·오른쪽 모두 사진) · 바깥 여백은 배경색 · 컷 사이 간격 배경색",
               (not bg_like(last_left)) and (not bg_like(last_right)) and bg_like(outside) and bg_like(gap_mid),
               {"left": last_left, "right": last_right, "outside": outside, "gap": gap_mid})
            F.screenshot(path=os.path.join(PREVIEW, "v13_390_tab2_collage_5cut.png"))

            # ── 왕자 — 3건 중 1개 상품(22번)만 사진 2장 → 안 찍은 상품(21·23) 생략, 2컷 합본 ──
            goto_tab(F, "input", 400)
            row_click_cam(F, 22, [img_a, img_b], wait=560)
            goto_tab(F, "statement", 650)
            w_info = collage_info(F, "왕자")
            fills_reset(F)
            stmt_click(F, "왕자", "collage", 1100)
            w_after = collage_info(F, "왕자")
            fills_w = fills_now(F)
            ok("★ v13 — 왕자는 3건이지만 22번 사진 2장만 있어 2컷 합본 — 머리 '왕자 · 3건' · '2컷 · 1080×745' · 최종 입금액 22,000원",
               w_info["hasBtn"] and w_info["btnN"] == "2장 → 1장" and w_info["thumbs"] == 2
               and "왕자 · 3건" in fills_w and "서리놀이터 정산서 · 사진 2컷" in fills_w
               and "최종 입금액 22,000원" in fills_w and "2컷 · 1080×745" in w_after["head"]
               and w_after["img"]["w"] == 1080 and w_after["img"]["h"] == 745,
               (w_info, w_after["head"], fills_w))
            ok("v13 — 왕자 합본 배지 두 컷 모두 '#22' (안 찍은 21·23번은 컷에 없음 — 찍힌 사진만 모음)",
               [x for x in fills_w if x.startswith("#") or x.isdigit()] == ["#22", "#22"],
               [x for x in fills_w if x.startswith("#") or x.isdigit()])

            # ── แตงโม — 2번 탭 카드에서만 사진 2장(entryNo 없음) → 배지 1..N ──
            stmt_click(F, "แตงโม", "photo-toggle", 350)
            stmt_file(F, "แตงโม", "photo-pick", [img_c, img_d])
            tm0 = collage_info(F, "แตงโม")
            fills_reset(F)
            stmt_click(F, "แตงโม", "collage", 1100)
            tm1 = collage_info(F, "แตงโม")
            fills_t = fills_now(F)
            ok("★ v13 — 2번 탭 카드에서만 붙인 사진(entryNo 없음) 2장 → 배지 '1' '2' (1..N) · 머리 'แตงโม · 1건' · 2컷 · 1080×745",
               tm0["hasBtn"] and tm0["btnN"] == "2장 → 1장"
               and [x for x in fills_t if x.isdigit()] == ["1", "2"]
               and not any(x.startswith("#") for x in fills_t)
               and "แตงโม · 1건" in fills_t and "2컷 · 1080×745" in tm1["head"]
               and "최종 입금액 14,000원" in fills_t, (tm0, tm1["head"], fills_t))

            # 1번 탭 배지가 2번 탭 사진 추가/삭제를 따라간다
            goto_tab(F, "input", 450)
            rc_end = {r["no"]: r for r in row_cams(F)}
            ok("v13 — 1번 탭 배지가 2번 탭 사진과 동기화: 스텔라 5 · 왕자 2 · ชมพู 1 · แตงโม 2",
               all(rc_end[n]["camN"] == "5" for n in ("18", "19", "20"))
               and all(rc_end[n]["camN"] == "2" for n in ("21", "22", "23"))
               and rc_end["25"]["camN"] == "1" and rc_end["26"]["camN"] == "2",
               {n: rc_end[n]["camN"] for n in rc_end})
            goto_tab(F, "statement", 500)
            thumb_del(F, "แตงโม", 0)
            goto_tab(F, "input", 450)
            rc_end2 = {r["no"]: r for r in row_cams(F)}
            ok("v13 — 2번 탭에서 사진 한 장 빼면 1번 탭 줄 배지도 줄어든다 (แตงโม 2 → 1)",
               rc_end2["26"]["camN"] == "1", rc_end2["26"])

            # 기존 v12 사진 공유는 사진 있는 카드에서 그대로 (스텔라 5장 원본 공유)
            goto_tab(F, "statement", 500)
            install_share_stub(F, "files")
            stmt_click(F, "스텔라", "share-stmt", 450)
            sh5 = F.evaluate("() => window.__shared || []")
            ok("v12 회귀 — 📤 공유 (5장) 원본 사진 5장 + 정산서 글 그대로 (합본과 별개)",
               len(sh5) == 1 and sh5[0]["hasFiles"] and sh5[0]["n"] == 5
               and all(n.startswith("정산서_스텔라_") for n in sh5[0]["names"])
               and "📤 정산서와 사진 5장을 공유했어요" in tab_toast(F)["text"], (sh5, tab_toast(F)))
            ok("F 콘솔 오류 0", not [e for e in errs if "favicon" not in e],
               [e for e in errs if "favicon" not in e][:5])
            ctxF.close()

            # ═══════════════════════════════════════════════════════════════
            # G. v13 320px 좁은 폰 — 📷+❌ 나란히 · 배지 · 120,000 · 합치기/결과 넘침 0
            # ═══════════════════════════════════════════════════════════════
            ctxG, G = open_app(browser, width=320, height=740, seed=SEED_320, errs=errs)
            G.wait_for_timeout(300)
            no_overflow(G, "v13 320 1번 탭(기본)")
            rg0 = row_cams(G)
            ok("★ v13 320 — 관리 칸 62px · 모든 줄 📷 + ❌ 나란히 칸 안(버튼 ≥24px) · 넘침 0",
               len(rg0) == 6 and all(r["hasCam"] and r["hasDel"] for r in rg0)
               and all(abs(r["mgBox"]["w"] - 62) <= 2 for r in rg0)
               and all(r["camBox"]["right"] <= r["delBox"]["left"] + 1
                       and r["camBox"]["left"] >= r["mgBox"]["left"] - 1 and r["delBox"]["right"] <= r["mgBox"]["right"] + 1
                       for r in rg0)
               and all(r["camBox"]["w"] >= 24 and r["delBox"]["w"] >= 24 and r["camBox"]["h"] >= 24 for r in rg0)
               and all(r["mgSW"] <= r["mgCW"] + 1 for r in rg0),
               [(r["mgBox"]["w"], r["camBox"]["w"], r["delBox"]["w"]) for r in rg0[:2]])
            ok("v13 320 — 글자 잘림 0: '냥냥펀치' · '싱글벙글' · '미민들레' · 6자리 120,000 가격 말줄임 없음",
               all(r["ttSW"] <= r["ttCW"] + 1 for r in rg0) and all(r["prSW"] <= r["prCW"] + 1 for r in rg0)
               and any(r["pr"] == "120,000" for r in rg0)
               and any(r["tt"] == "싱글벙글" for r in rg0) and any(r["tt"] == "냥냥펀치" for r in rg0),
               [(r["tt"], r["ttSW"], r["ttCW"], r["pr"], r["prSW"], r["prCW"]) for r in rg0])

            row_click_cam(G, 38, [img_a, img_b, img_c, img_d], wait=600)
            rg1 = {r["no"]: r for r in row_cams(G)}
            ok("v13 320 — 줄 38 📷 4장 → 배지 '4' (칸 안 · 글자 넘침 0) · 싱글벙글 줄",
               rg1["38"]["camN"] == "4" and rg1["38"]["camHas"] and rg1["38"]["camSW"] <= rg1["38"]["camCW"] + 1
               and rg1["38"]["camBox"]["right"] <= rg1["38"]["delBox"]["left"] + 1
               and rg1["38"]["delBox"]["right"] <= rg1["38"]["mgBox"]["right"] + 1
               and all(rg1[n]["camN"] == "" for n in ("42", "41", "40", "37", "36")),
               rg1["38"])
            no_overflow(G, "v13 320 1번 탭(배지)")
            G.screenshot(path=os.path.join(PREVIEW, "v13_320_tab1_cam.png"))

            goto_tab(G, "statement", 650)
            g_btn = collage_info(G, "싱글벙글")
            ok("v13 320 — 2번 탭 합치기 버튼 '4장 → 1장' 안 잘림 · 320 넘침 0",
               g_btn["hasBtn"] and g_btn["btnN"] == "4장 → 1장" and g_btn["btnSW"] <= g_btn["btnCW"] + 1
               and g_btn["sw"] <= g_btn["iw"] + 1, g_btn)
            stmt_click(G, "싱글벙글", "collage", 1200)
            g_res = collage_info(G, "싱글벙글")
            no_overflow(G, "v13 320 2번 탭(합본 결과)")
            ok("★ v13 320 — 합본 결과 카드: 1080×1268 로드 · 머리·💾 저장·📤 공유 안 잘림 · 넘침 0",
               g_res["hasRes"] and g_res["img"] and g_res["img"]["ok"]
               and g_res["img"]["w"] == 1080 and g_res["img"]["h"] == 1268
               and g_res["headBSW"] <= g_res["headBCW"] + 1
               and g_res["saveOver"] <= 1 and g_res["shareOver"] <= 1
               and g_res["sw"] <= g_res["iw"] + 1, g_res)
            G.screenshot(path=os.path.join(PREVIEW, "v13_320_tab2_collage.png"))
            ok("G 콘솔 오류 0", not [e for e in errs if "favicon" not in e],
               [e for e in errs if "favicon" not in e][:5])
            ctxG.close()

            # ═══════════════════════════════════════════════════════════════
            # H. v17 — 📊 매출 탭 ↩️ 복구 · 복구 시 번호 무결성 · 채번 동기화 · 안정화
            # ═══════════════════════════════════════════════════════════════
            ctxH, H = open_app(browser, seed=SEED_A, errs=errs)
            H.wait_for_timeout(350)

            def h_entries(date=None):
                return H.evaluate(r"""(d) => {
                  const out = [];
                  for (let i = 0; i < localStorage.length; i++){
                    const k = localStorage.key(i);
                    if (!k || k.indexOf('seori.entry.v1.') !== 0) continue;
                    try {
                      const e = JSON.parse(localStorage.getItem(k));
                      if (e && (!d || e.date === d))
                        out.push({ id: k.slice(15), no: Number(e.no), date: e.date, tiktok: e.tiktok,
                                   kakao: e.kakao, price: Number(e.price), ts: e.ts || '' });
                    } catch (e0) {}
                  }
                  return out.sort((a, b) => (a.no - b.no) || String(a.ts).localeCompare(String(b.ts)));
                }""", date)

            def h_drbox():
                return H.evaluate(r"""() => {
                  const q = (s) => document.querySelector(s);
                  const t = (el) => el ? el.textContent.replace(/\s+/g, ' ').trim() : '';
                  const box = q('#restoreBox');
                  if (!box) return null;
                  const rows = {};
                  box.querySelectorAll('.drrow').forEach(r => {
                    const k = r.getAttribute('data-dr');
                    const b = r.querySelector('.dr-b');
                    const bx = b.getBoundingClientRect();
                    rows[k] = { t: t(r.querySelector('.dr-t')), i: t(r.querySelector('.dr-i')), btn: t(b),
                                act: b.getAttribute('data-dr-act'), date: b.getAttribute('data-dr-date'),
                                rowOver: r.scrollWidth - r.clientWidth, btnBox: { w: Math.round(bx.width), h: Math.round(bx.height) } };
                  });
                  return { rows, text: t(box), boxOver: box.scrollWidth - box.clientWidth,
                           sw: document.documentElement.scrollWidth, iw: window.innerWidth };
                }""")

            def h_confirm():
                return H.evaluate(r"""() => {
                  const q = (s) => document.querySelector(s);
                  const t = (el) => el ? el.textContent.replace(/\s+/g, ' ').trim() : '';
                  return { hidden: q('#confirmSheet').hidden, title: t(q('#cfTitle')), body: t(q('#cfBody')),
                           okTxt: t(q('#cfOk')), okCls: q('#cfOk').className, okDis: q('#cfOk').disabled };
                }""")

            def h_pick_day(ds):
                H.click(f'#calGrid .cell[data-date="{ds}"]')
                H.wait_for_timeout(140)
                tag = H.evaluate("() => { const e = document.querySelector('#detailCard .d-tag'); return e ? e.textContent.trim() : ''; }")
                if tag == "기간":
                    H.click(f'#calGrid .cell[data-date="{ds}"]')
                    H.wait_for_timeout(140)
                H.wait_for_timeout(260)

            goto_tab(H, "sales", 500)
            hb0 = h_drbox()
            ok("★ v17 매출 탭 — 복구할 게 없으면 ↩️ 복구 상자(#restoreBox)가 아예 없다", hb0 is None, hb0)

            # ── ① 저장 시점 복구 (매출 탭) — 💾 저장 → 내역 바꿈 → 저장 시점으로 되돌리기 ──
            goto_tab(H, "input", 350)
            H.click("#btnTodaySave")
            H.wait_for_timeout(400)
            goto_tab(H, "sales", 500)
            hb1 = h_drbox()
            ok("★ v17 매출 탭 ↩️ 복구 상자 — 💾 저장 뒤 '저장 시점 10건 · 83,000원' 한 줄 · '↩️ 복구' 버튼 · 오늘 날짜",
               hb1 and set(hb1["rows"].keys()) == {"snap"}
               and hb1["rows"]["snap"]["t"] == "저장 시점" and hb1["rows"]["snap"]["i"] == "10건 · 83,000원"
               and hb1["rows"]["snap"]["btn"] == "↩️ 복구" and hb1["rows"]["snap"]["date"] == T_STR
               and hb1["boxOver"] <= 1 and hb1["sw"] <= hb1["iw"] + 1, hb1)
            H.evaluate("() => { const el = document.querySelector('#restoreBox'); if (el) el.scrollIntoView({block: 'center'}); }")
            H.wait_for_timeout(300)
            H.screenshot(path=os.path.join(PREVIEW, "v17_390_sales_restore_snap.png"))

            # 내역 바꾸기 — 27번 삭제 → 다음 순번 27 로 내려옴(syncNextNo) → 새 손님 1건(27번) 추가
            goto_tab(H, "input", 350)
            H.evaluate(r"""() => {
              const r = Array.from(document.querySelectorAll('#todayList .entry'))
                .find(x => x.querySelector('.tc-no').textContent.trim() === '27');
              r.querySelector('.mini.del').click();
            }""")
            H.wait_for_timeout(200)
            H.evaluate("() => document.querySelector('#todayList [data-act=\"del-yes\"]').click()")
            H.wait_for_timeout(400)
            ok("v17 — 한 줄 삭제 뒤 다음 순번 즉시 맞춤(syncNextNo): 27번 지우면 #inpNo 27",
               H.input_value("#inpNo") == "27" and len(rows_of(H)) == 9, (H.input_value("#inpNo"), len(rows_of(H))))
            H.fill("#inpTikTok", "새손님")
            H.fill("#inpPrice", "5000")
            H.click("#btnSubmit")
            H.wait_for_timeout(420)
            he0 = h_entries(T_STR)
            ok("v17 — 바꾼 내역: 27번(새손님 5,000) 포함 10건 · 81,000원",
               len(he0) == 10 and [e["no"] for e in he0][-1] == 27
               and any(e["tiktok"] == "새손님" for e in he0) and sum(e["price"] for e in he0) == 81000, he0)

            goto_tab(H, "sales", 500)
            H.click('#restoreBox [data-dr-act="snap"]')
            H.wait_for_timeout(180)
            hc1 = h_confirm()
            ok("★ v17 저장 시점 복구 확인 창 — '저장 시점으로 되돌릴까요?' · '저장 시점 스냅샷 10건(83,000원)' · 대체·번호 정리 안내 · 0.45초 잠김(초록 버튼)",
               hc1["hidden"] is False and hc1["title"] == "저장 시점으로 되돌릴까요?"
               and "저장 시점 스냅샷 10건(83,000원)" in hc1["body"]
               and "지금 입력 내역에서 이 백업에 없는 줄은 지워지고" in hc1["body"]
               and "번호는 겹치지 않게 정리돼요" in hc1["body"]
               and hc1["okTxt"] == "확인 — 되살리기" and hc1["okCls"] == "btn primary" and hc1["okDis"] is True, hc1)
            H.wait_for_timeout(120)
            H.evaluate("() => document.querySelector('#cfOk').click()")   # 아직 잠김
            H.wait_for_timeout(150)
            hlock = H.evaluate("() => ({ hidden: document.querySelector('#confirmSheet').hidden })")
            ok("v17 복구 확인 버튼이 잠긴 동안(0.45초)은 눌러도 복구되지 않는다",
               hlock["hidden"] is False and len(h_entries(T_STR)) == 10
               and any(e["tiktok"] == "새손님" for e in h_entries(T_STR)), hlock)
            H.wait_for_timeout(360)
            H.evaluate("() => document.querySelector('#cfOk').click()")
            H.wait_for_timeout(520)
            he1 = h_entries(T_STR)
            ok("★ v17 매출 탭 저장 시점 복구 — 18~27번 10건(83,000원)으로 대체 · 새손님 사라짐 · 번호 중복 0 · 토스트 · 오늘 매출 83,000원",
               len(he1) == 10 and [e["no"] for e in he1] == list(range(18, 28))
               and sum(e["price"] for e in he1) == 83000 and all(e["tiktok"] != "새손님" for e in he1)
               and "↩️ 10건을 저장 시점으로 되돌렸어요" in H.text_content("#toast")
               and "10건을 저장 시점으로 되돌렸어요" in H.text_content("#inputMsg")
               and H.text_content("#todayAmt").replace(" ", "") == "83,000원"
               and "83,000원" in H.text_content("#detailCard .d-amt"),
               ([e["no"] for e in he1], H.text_content("#toast"), H.text_content("#todayAmt")))
            ok("v17 — 저장 스냅샷은 복구 뒤에도 남아 다시 되돌릴 수 있고, 상자에 '저장 시점' 줄 그대로",
               (h_drbox() or {}).get("rows", {}).get("snap", {}).get("i") == "10건 · 83,000원", h_drbox())
            goto_tab(H, "input", 350)
            ok("★ v17 복구 뒤 다음 순번 동기화 — #inpNo = 28 (최대 27 + 1)",
               H.input_value("#inpNo") == "28", H.input_value("#inpNo"))
            goto_tab(H, "sales", 500)

            # ── ② 초기화 직전 복구 + 번호 꼬임 시나리오 (초기화 → 1~3번 새 입력 → 복구) ──
            goto_tab(H, "input", 350)
            H.click("#btnTodayReset")
            H.wait_for_timeout(140)
            cfr0 = h_confirm()
            ok("v17 — 초기화 확인 창 그대로(확인 — 초기화 · 0.45초 잠김)",
               cfr0["hidden"] is False and cfr0["okTxt"] == "확인 — 초기화" and cfr0["okDis"] is True, cfr0)
            H.wait_for_timeout(420)
            H.evaluate("() => document.querySelector('#cfOk').click()")
            H.wait_for_timeout(450)
            for nm, pr in (("새1", "5000"), ("새2", "6000"), ("새3", "7000")):
                H.fill("#inpTikTok", nm)
                H.fill("#inpPrice", pr)
                H.click("#btnSubmit")
                H.wait_for_timeout(340)
            he_r = h_entries(T_STR)
            ok("v17 — 초기화 뒤 새 번호 1,2,3 으로 3건(18,000원) 입력 · #inpNo 4",
               [e["no"] for e in he_r] == [1, 2, 3] and sum(e["price"] for e in he_r) == 18000
               and H.input_value("#inpNo") == "4", ([e["no"] for e in he_r], H.input_value("#inpNo")))

            goto_tab(H, "sales", 500)
            hb2 = h_drbox()
            ok("★ v17 초기화 뒤 매출 탭 ↩️ 복구 상자 — '초기화 직전 10건 · 83,000원' + '저장 시점 10건 · 83,000원' 두 줄",
               hb2 and set(hb2["rows"].keys()) == {"bak", "snap"}
               and hb2["rows"]["bak"]["t"] == "초기화 직전" and hb2["rows"]["bak"]["i"] == "10건 · 83,000원"
               and hb2["rows"]["bak"]["btn"] == "↩️ 복구" and hb2["rows"]["bak"]["date"] == T_STR
               and hb2["rows"]["snap"]["i"] == "10건 · 83,000원" and hb2["boxOver"] <= 1, hb2)
            H.evaluate("() => { const el = document.querySelector('#restoreBox'); if (el) el.scrollIntoView({block: 'center'}); }")
            H.wait_for_timeout(250)
            H.screenshot(path=os.path.join(PREVIEW, "v17_390_sales_restore_bak_snap.png"))

            # Esc 로 닫으면 그대로 (3건 18,000원)
            H.click('#restoreBox [data-dr-act="bak"]')
            H.wait_for_timeout(180)
            H.keyboard.press("Escape")
            H.wait_for_timeout(220)
            ok("v17 복구 확인 창 Esc → 닫히고 내역 3건(18,000원) 그대로",
               H.evaluate("() => document.querySelector('#confirmSheet').hidden") is True
               and len(h_entries(T_STR)) == 3 and h_entries(T_STR)[0]["tiktok"] == "새1", h_entries(T_STR))

            H.click('#restoreBox [data-dr-act="bak"]')
            H.wait_for_timeout(180)
            hc2 = h_confirm()
            ok("★ v17 초기화 직전 복구 확인 창 — '초기화 직전 내역을 되살릴까요?' · '초기화 직전 백업 10건(83,000원)' · 번호 겹침 안내",
               hc2["hidden"] is False and hc2["title"] == "초기화 직전 내역을 되살릴까요?"
               and "초기화 직전 백업 10건(83,000원)" in hc2["body"]
               and "번호는 겹치지 않게 정리돼요" in hc2["body"]
               and hc2["okTxt"] == "확인 — 되살리기" and hc2["okCls"] == "btn primary", hc2)
            H.wait_for_timeout(480)
            H.evaluate("() => document.querySelector('#cfOk').click()")
            H.wait_for_timeout(520)
            he2 = h_entries(T_STR)
            ok("★ v17 매출 탭 초기화 직전 복구 — 18~27번 10건(83,000원)으로 대체 · 새1~3 사라짐 · 번호 18~27 각 1건(겹침 0) · BAK 소진 · 토스트",
               len(he2) == 10 and [e["no"] for e in he2] == list(range(18, 28))
               and sum(e["price"] for e in he2) == 83000
               and all(not e["tiktok"].startswith("새") for e in he2)
               and "↩️ 10건을 되살렸어요" in H.text_content("#toast")
               and ls_json(H, "seori.entry.bak.v1.last") is None,
               ([e["no"] for e in he2], H.text_content("#toast")))
            hb3 = h_drbox()
            ok("v17 초기화 직전 복구 뒤 — BAK 소진되어 상자는 '저장 시점' 한 줄만 · 오늘 매출 83,000원 · 달력 셀 8.3만",
               hb3 and set(hb3["rows"].keys()) == {"snap"}
               and H.text_content("#todayAmt").replace(" ", "") == "83,000원"
               and H.text_content(f'#calGrid .cell[data-date="{T_STR}"] .da') == "8.3만", hb3)
            goto_tab(H, "input", 350)
            ok("★ v17 복구 뒤 번호·채번 — 표는 27→18 내림차순 · #inpNo = 28 · 복구 버튼은 저장 스냅샷 남아 활성",
               [r["no"] for r in rows_of(H)] == [str(i) for i in range(27, 17, -1)]
               and H.input_value("#inpNo") == "28"
               and H.evaluate("() => !document.querySelector('#btnTodayRestore').disabled"),
               ([r["no"] for r in rows_of(H)], H.input_value("#inpNo")))
            H.fill("#inpTikTok", "후다")
            H.fill("#inpPrice", "5000")
            H.click("#btnSubmit")
            H.wait_for_timeout(420)
            he3 = h_entries(T_STR)
            ok("v17 복구 뒤 새 상품 등록 → 28번(겹침 0) · #inpNo 29",
               [e["no"] for e in he3] == list(range(18, 29)) and H.input_value("#inpNo") == "29"
               and he3[-1]["tiktok"] == "후다", ([e["no"] for e in he3], H.input_value("#inpNo")))

            # ── ③ 중복 번호 가드 — 제출(자동 다음 번호) · 인라인 수정(저장 거부) ──
            H.fill("#inpNo", "18")
            H.fill("#inpTikTok", "중복손")
            H.fill("#inpPrice", "5000")
            H.click("#btnSubmit")
            H.wait_for_timeout(420)
            he4 = h_entries(T_STR)
            ok("★ v17 중복 번호 제출 가드 — 이미 있는 18번 대신 29번으로 등록 · 안내 문구 · 번호 중복 0 · #inpNo 30",
               [e["no"] for e in he4] == list(range(18, 30))
               and "18번은 이미 있어서 29번으로 넣었어요" in H.text_content("#inputMsg")
               and H.input_value("#inpNo") == "30",
               (H.text_content("#inputMsg"), [e["no"] for e in he4]))
            H.evaluate(r"""() => {
              const r = Array.from(document.querySelectorAll('#todayList .entry'))
                .find(x => x.querySelector('.tc-tt').textContent.trim() === '중복손');
              r.querySelector('[data-act="edit"][data-field="no"]').click();
            }""")
            H.wait_for_timeout(250)
            H.fill(".cell-in-no", "18")
            H.keyboard.press("Enter")
            H.wait_for_timeout(320)
            sino = H.evaluate(r"""() => ({
              msg: document.querySelector('#inputMsg').textContent,
              editing: document.querySelectorAll('#todayList .entry.editing').length,
              val: document.querySelector('.cell-in-no') ? document.querySelector('.cell-in-no').value : '',
              nos: Array.from(document.querySelectorAll('#todayList .entry .tc-no')).map(x => x.textContent.trim()) })""")
            ok("★ v17 인라인 번호 수정 중복 가드 — 이미 있는 18번은 저장 거부 · 수정칸 유지 · 안내 문구 · 번호 18 은 1건만",
               "18번은 이미 있어요 · 다른 번호로 넣어 주세요" in sino["msg"] and sino["editing"] == 1
               and sino["val"] == "18" and sino["nos"].count("18") == 1, sino)
            H.fill(".cell-in-no", "33")
            H.keyboard.press("Enter")
            H.wait_for_timeout(420)
            sino2 = H.evaluate(r"""() => ({
              nos: Array.from(document.querySelectorAll('#todayList .entry .tc-no')).map(x => x.textContent.trim()),
              top: document.querySelector('#todayList .entry .tc-tt').textContent.trim(),
              inpNo: document.querySelector('#inpNo').value })""")
            ok("v17 인라인 번호 수정 — 빈 번호 33 으로 바꾸면 저장 · 맨 위로 이동 · 다음 순번 34",
               sino2["nos"][0] == "33" and sino2["top"] == "중복손" and sino2["inpNo"] == "34"
               and sino2["nos"].count("33") == 1, sino2)

            # ── ④ 인라인 수정 중 표가 다시 그려져도 입력 글자·포커스 유지 ──
            H.evaluate(r"""() => {
              const r = Array.from(document.querySelectorAll('#todayList .entry'))
                .find(x => x.querySelector('.tc-no').textContent.trim() === '18');
              r.querySelector('[data-act="edit"][data-field="price"]').click();
            }""")
            H.wait_for_timeout(260)
            H.keyboard.type("12")
            H.wait_for_timeout(120)
            H.evaluate("() => document.querySelector('#btnRegEdit').click()")   # 포커스 안 옮기는 programmatic click
            H.wait_for_timeout(300)
            H.evaluate("() => { const b = document.querySelector('#regChips .reg-edit [data-act=\"reg-row-save\"]'); if (b) b.click(); }")   # 이름 그대로 저장 → renderAll 호출
            H.wait_for_timeout(350)
            keep = H.evaluate(r"""() => ({
              val: document.querySelector('.cell-in-price') ? document.querySelector('.cell-in-price').value : null,
              focused: !!(document.activeElement && document.activeElement.classList.contains('cell-in-price')),
              editing: document.querySelectorAll('#todayList .entry.editing').length })""")
            ok("★ v17 인라인 수정 중 표가 다시 그려져도 입력하던 글자('12')·포커스 유지",
               keep["val"] == "12" and keep["focused"] is True and keep["editing"] == 1, keep)
            H.keyboard.press("Escape")
            H.wait_for_timeout(260)
            H.evaluate("() => document.querySelector('#btnRegEdit').click()")
            H.wait_for_timeout(200)

            # ── ⑤ 스냅샷에 중복 번호(5·5)·0번이 섞여 있을 때 복구 → 유일한 번호로 정규화 ──
            H.evaluate(r"""(t) => {
              localStorage.setItem('seori.dayclose.v1.last', JSON.stringify({
                date: t, at: new Date().toISOString(), total: 15000, count: 3, saved: true, v12: true,
                items: [
                  { no: 5, date: t, tiktok: '겹침A', kakao: '', price: 5000, ts: t + 'T01:00:00' },
                  { no: 5, date: t, tiktok: '겹침B', kakao: '', price: 7000, ts: t + 'T02:00:00' },
                  { no: 0, date: t, tiktok: '영번', kakao: '', price: 3000, ts: t + 'T03:00:00' }
                ]
              }));
            }""", T_STR)
            reload_to(H, "sales")
            H.wait_for_timeout(450)
            hb4 = h_drbox()
            ok("v17 — 스냅샷에 같은 번호 2개·0번이 섞여 있어도 복구 상자는 3건 · 15,000원 그대로 보인다",
               hb4 and hb4["rows"].get("snap", {}).get("i") == "3건 · 15,000원", hb4)
            H.evaluate("() => { const el = document.querySelector('#restoreBox'); if (el) el.scrollIntoView({block: 'center'}); }")
            H.wait_for_timeout(200)
            H.click('#restoreBox [data-dr-act="snap"]')
            H.wait_for_timeout(560)
            H.evaluate("() => document.querySelector('#cfOk').click()")
            H.wait_for_timeout(520)
            he5 = h_entries(T_STR)
            ok("★ v17 번호 꼬임 정규화 — 겹친 5·5·0번을 5·6·7 로 유일하게 정리 · 3건 15,000원 · '번호 겹침 2건 정리' 안내 · 중복 0",
               sorted(e["no"] for e in he5) == [5, 6, 7] and sum(e["price"] for e in he5) == 15000
               and sorted(e["tiktok"] for e in he5) == sorted(["겹침A", "겹침B", "영번"])
               and "번호 겹침 2건 정리" in H.text_content("#toast"),
               ([e["no"] for e in he5], H.text_content("#toast")))
            goto_tab(H, "input", 350)
            ok("v17 정규화 복구 뒤 다음 순번 = 8 (최대 7 + 1) · 표는 7→5 내림차순",
               H.input_value("#inpNo") == "8" and [r["no"] for r in rows_of(H)] == ["7", "6", "5"],
               (H.input_value("#inpNo"), [r["no"] for r in rows_of(H)]))
            # 🔢 번호 정리 상호작용 → 1~3 · 다음 순번 4
            H.click("#btnNoSort")
            H.wait_for_timeout(560)
            H.evaluate("() => document.querySelector('#cfOk').click()")
            H.wait_for_timeout(450)
            ren = H.evaluate(r"""() => ({
              nos: Array.from(document.querySelectorAll('#todayList .entry .tc-no')).map(x => x.textContent.trim()),
              inpNo: document.querySelector('#inpNo').value })""")
            ok("★ v17 🔢 번호 정리 상호작용 — 복구·정규화 뒤 번호 정리하면 1~3 · 다음 순번 4",
               ren["nos"] == ["3", "2", "1"] and ren["inpNo"] == "4", ren)

            # ── ⑥ 삭제한 회차 복구는 그 날짜 회차만 (다른 날짜 trash 섞임 방지) ──
            goto_tab(H, "sales", 500)
            h_pick_day(D1_STR)
            H.click("#dcList .dcdel")               # 12/1 dcm1 삭제
            H.wait_for_timeout(420)
            h_pick_day(YEST_STR)
            H.click("#dcList .dcdel")               # 어제 dcold 삭제
            H.wait_for_timeout(420)
            hb5 = h_drbox()
            recs_0 = ls_json(H, "seori.dayclose.v1.recs") or []
            ok("★ v17 삭제한 회차 복구 상자 — 어제 상세에는 어제 삭제분 '1회 · 20,000원' 만 (12/1 삭제분 섞이지 않음)",
               hb5 and hb5["rows"].get("trash", {}).get("i") == "1회 · 20,000원"
               and hb5["rows"]["trash"]["btn"] == "↩️ 복구 1"
               and len([r for r in recs_0 if r.get("del")]) == 2,
               (hb5, [r.get("id") for r in recs_0 if r.get("del")]))
            H.click('#restoreBox [data-dr-act="trash"]')
            H.wait_for_timeout(180)
            hc3 = h_confirm()
            ok("v17 회차 복구 확인 창 — '삭제한 저장 회차를 되살릴까요?' · 확인 — 되살리기 · 초록 버튼 · 잠김",
               hc3["hidden"] is False and hc3["title"] == "삭제한 저장 회차를 되살릴까요?"
               and "1회" in hc3["body"] and hc3["okTxt"] == "확인 — 되살리기"
               and hc3["okCls"] == "btn primary" and hc3["okDis"] is True, hc3)
            H.wait_for_timeout(480)
            H.evaluate("() => document.querySelector('#cfOk').click()")
            H.wait_for_timeout(450)
            recs_a = {r["id"]: r for r in (ls_json(H, "seori.dayclose.v1.recs") or [])}
            ok("v17 회차 복구 범위 — 어제 회차(dcold)만 되살아나고 12/1(dcm1)은 삭제 상태로 남는다 · 토스트 '1건을 되살렸어요' · 25,000원",
               (not recs_a.get("dcold", {}).get("del")) and recs_a.get("dcm1", {}).get("del")
               and "1건을 되살렸어요" in H.text_content("#toast")
               and "25,000원" in H.text_content("#detailCard .d-amt"),
               ({k: v.get("del") for k, v in recs_a.items()}, H.text_content("#toast")))
            h_pick_day(D1_STR)
            hb6 = h_drbox()
            ok("v17 — 12/1 상세에는 남아 있는 12/1 삭제분(1회 · 30,000원)만 보인다",
               hb6 and hb6["rows"].get("trash", {}).get("i") == "1회 · 30,000원", hb6)
            H.click('#restoreBox [data-dr-act="trash"]')
            H.wait_for_timeout(560)
            H.evaluate("() => document.querySelector('#cfOk').click()")
            H.wait_for_timeout(450)
            recs_b = {r["id"]: r for r in (ls_json(H, "seori.dayclose.v1.recs") or [])}
            ok("v17 — 12/1 삭제분 복구 → dcm1 되살아남 · 30,000원 · del 0건",
               (not recs_b.get("dcm1", {}).get("del")) and "30,000원" in H.text_content("#detailCard .d-amt")
               and not any(r.get("del") for r in recs_b.values()),
               {k: v.get("del") for k, v in recs_b.items()})

            # ── ⑦ 과거 날짜 스냅샷도 매출 탭에서 복구 (그 날짜·그 날짜 번호만 정리, 오늘은 그대로) ──
            he_today_before = h_entries(T_STR)
            H.evaluate(r"""(y) => {
              localStorage.setItem('seori.dayclose.v1.last', JSON.stringify({
                date: y, at: y + 'T20:00:00', total: 12000, count: 2, saved: true, v12: true,
                items: [
                  { no: 2, date: y, tiktok: '어제둘', kakao: '', price: 6000, ts: y + 'T09:00:00' },
                  { no: 2, date: y, tiktok: '어제둘둘', kakao: '', price: 6000, ts: y + 'T10:00:00' }
                ]
              }));
            }""", YEST_STR)
            reload_to(H, "sales")
            H.wait_for_timeout(450)
            h_pick_day(YEST_STR)
            hb7 = h_drbox()
            ok("★ v17 과거 날짜 스냅샷 — 어제 상세에 '저장 시점 2건 · 12,000원' 복구 줄 (날짜 = 어제)",
               hb7 and hb7["rows"].get("snap", {}).get("i") == "2건 · 12,000원"
               and hb7["rows"]["snap"]["date"] == YEST_STR, hb7)
            H.click('#restoreBox [data-dr-act="snap"]')
            H.wait_for_timeout(560)
            H.evaluate("() => document.querySelector('#cfOk').click()")
            H.wait_for_timeout(520)
            y_ent = h_entries(YEST_STR)
            t_ent = h_entries(T_STR)
            ok("★ v17 과거 날짜 스냅샷 복구 — 어제 내역이 2건(6,000+6,000 · 겹친 2번은 2·3번으로) 으로 대체 · 옛테스트 빠짐 · 날짜는 어제 그대로",
               len(y_ent) == 2 and sorted(e["no"] for e in y_ent) == [2, 3]
               and sum(e["price"] for e in y_ent) == 12000
               and all(e["date"] == YEST_STR for e in y_ent)
               and sorted(e["tiktok"] for e in y_ent) == sorted(["어제둘", "어제둘둘"])
               and "↩️ 2건을 저장 시점으로 되돌렸어요" in H.text_content("#toast")
               and "번호 겹침 1건 정리" in H.text_content("#toast"),
               (y_ent, H.text_content("#toast")))
            ok("v17 — 과거 날짜 복구는 오늘 내역·오늘 매출을 건드리지 않는다",
               sorted((e["id"], e["no"], e["price"]) for e in t_ent) == sorted((e["id"], e["no"], e["price"]) for e in he_today_before),
               (len(t_ent), len(he_today_before)))
            goto_tab(H, "input", 350)
            ok("v17 — 과거 날짜 복구 뒤에도 오늘 다음 순번은 오늘 기준 (1~3 정리한 뒤라 4)",
               H.input_value("#inpNo") == "4" and len(rows_of(H)) == 3, (H.input_value("#inpNo"), len(rows_of(H))))
            ok("H 콘솔 오류 0", not [e for e in errs if "favicon" not in e], [e for e in errs if "favicon" not in e][:5])
            ctxH.close()

            # ═══════════════════════════════════════════════════════════════
            # I. v17 320 — 📊 매출 탭 ↩️ 복구 상자 세 줄(초기화 직전 · 저장 시점 · 삭제한 회차) 넘침·잘림 0
            # ═══════════════════════════════════════════════════════════════
            ctxI, I = open_app(browser, width=320, height=740, seed=SEED_A + "\n" + EXTRA_I, errs=errs)
            I.wait_for_timeout(300)
            goto_tab(I, "sales", 550)
            no_overflow(I, "320 매출 탭(복구 상자)")
            ib = I.evaluate(r"""() => {
              const q = (s) => document.querySelector(s);
              const t = (el) => el ? el.textContent.replace(/\s+/g, ' ').trim() : '';
              const over = (el) => el ? el.scrollWidth - el.clientWidth : 0;
              const box = q('#restoreBox');
              const rows = box ? Array.from(box.querySelectorAll('.drrow')).map(r => ({
                dr: r.getAttribute('data-dr'), txt: t(r), over: over(r),
                tOver: over(r.querySelector('.dr-t')), iOver: over(r.querySelector('.dr-i')),
                bOver: over(r.querySelector('.dr-b')),
                bSize: parseFloat(getComputedStyle(r.querySelector('.dr-b')).fontSize),
                bH: Math.round(r.querySelector('.dr-b').getBoundingClientRect().height)
              })) : [];
              const card = q('#detailCard').getBoundingClientRect();
              return { hasBox: !!box, rows, boxOver: over(box),
                       boxIn: !box || (box.getBoundingClientRect().right <= card.right + 1 && box.getBoundingClientRect().left >= card.left - 1),
                       sw: document.documentElement.scrollWidth, iw: window.innerWidth };
            }""")
            ok("★ v17 320 — ↩️ 복구 상자에 초기화 직전 · 저장 시점 · 삭제한 회차 세 줄 · 안 넘침 · 버튼 26px/11px · 카드 안",
               ib["hasBox"] and [r["dr"] for r in ib["rows"]] == ["bak", "snap", "trash"]
               and all(r["over"] <= 1 and r["tOver"] <= 1 and r["iOver"] <= 1 and r["bOver"] <= 1
                       and r["bH"] >= 26 and r["bSize"] == 11 for r in ib["rows"])
               and ib["boxOver"] <= 1 and ib["boxIn"] and ib["sw"] <= ib["iw"] + 1, ib)
            I.evaluate("() => { const el = document.querySelector('#restoreBox'); if (el) el.scrollIntoView({block: 'center'}); }")
            I.wait_for_timeout(250)
            I.screenshot(path=os.path.join(PREVIEW, "v17_320_sales_restore_box.png"))
            I.click('#restoreBox [data-dr-act="bak"]')
            I.wait_for_timeout(180)
            ic = I.evaluate(r"""() => ({ hidden: document.querySelector('#confirmSheet').hidden,
              title: document.querySelector('#cfTitle').textContent,
              bodyOver: document.querySelector('#cfBody').scrollWidth - document.querySelector('#cfBody').clientWidth,
              sw: document.documentElement.scrollWidth, iw: window.innerWidth })""")
            ok("v17 320 — 복구 확인 창 넘침 0 ('초기화 직전 내역을 되살릴까요?') · Esc 로 닫기",
               ic["hidden"] is False and ic["title"] == "초기화 직전 내역을 되살릴까요?"
               and ic["bodyOver"] <= 1 and ic["sw"] <= ic["iw"] + 1, ic)
            I.keyboard.press("Escape")
            I.wait_for_timeout(200)
            ok("I 콘솔 오류 0", not [e for e in errs if "favicon" not in e], [e for e in errs if "favicon" not in e][:5])
            ctxI.close()

            ok("콘솔 오류 0 (전체)", not [e for e in errs if "favicon" not in e],
               [e for e in errs if "favicon" not in e][:8])
            browser.close()
    finally:
        srv.shutdown()
        shutil.rmtree(tmp, ignore_errors=True)

    json.dump({"results": results}, open(os.path.join(LOGS, "test_v17_result.json"), "w"),
              ensure_ascii=False, indent=1)
    bad = [r for r in results if not r[1]]
    print(f"\n=== {len(results) - len(bad)}/{len(results)} 통과 ===")
    if bad:
        print("실패:", [b[0] for b in bad])
        raise SystemExit(1)


if __name__ == "__main__":
    main()
