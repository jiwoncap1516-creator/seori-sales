#!/usr/bin/env python3
"""서리놀이터 정산서 v12 — 단골 칩 ✕ 삭제 · 💾 저장 / 초기화 / ↩️ 복구 · 접었다 펴는 정산서 사진 + 📋 복사 / 📤 공유 · 고객분류표 오늘 정산만

지원님 최종 승인(#25186) + 추가 요청(#25234 사진 영역 접었다 펴기 · #25253 고객분류표 오늘 정산서만)
 ① 1번 탭: 단골 칩마다 작은 ✕ (그 단골 하나만 삭제 · 판매 내역·카톡 기억은 유지) · 단골 제목줄 `비우기`
           판매 입력 제목 아래 💾 저장(안 지우고 스냅샷 백업) · 초기화(안전 확인 창 0.45초 잠금 → 비우고 1번부터) · ↩️ 복구(직전 초기화 또는 저장 스냅샷 시점으로 대체 복구)
           오늘 등록 내역 제목 줄의 중복 초기화·복구 제거 (v11 minibar/altbar 제거)
 ② 2번 탭: 카드 안 `📷 사진 추가` 영역은 기본 접힘 · 누르면 펴고 다시 누르면 접힘
           📸 연속 찍기(accept=image/* capture=environment multiple) · 🖼️ 여러 장 올리기(multiple)
           썸네일 ✕ 빼기 · ＋ 추가 타일 · 📋 복사(글만) | 📤 공유 (N장)(navigator.share({files,text}) · 미지원 시 글만 공유/복사 폴백)
 ③ 3번 탭: 고객분류표는 정산 대상 날짜(2번 탭 날짜 · 기본 오늘)의 판매 내역만 — 과거 날짜 테스트 자료 이름이 섞이지 않는다 (#25253)
 ④ 검증: sw.js seori-sales-v12 · hub.html 한·태·영 I18N 누락 0 · v11 안전장치 유지 · 390/320 넘침 0 · 콘솔 오류 0 · 콘텐츠 클리핑 0

`?mock=1` (클라우드 접속 0). 실행:
  LD_LIBRARY_PATH=/workspace/.pwlibs/root/usr/lib/x86_64-linux-gnu:/workspace/.pwlibs/root/usr/lib \
    python3 tests/test_v12.py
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
PREVIEW = os.path.join(ROOT, "_test", "v12")
PORT = 8864
BASE = f"http://127.0.0.1:{PORT}"
URL = BASE + "/index.html?mock=1"
results = []

WD = ["월요일", "화요일", "수요일", "목요일", "금요일", "토요일", "일요일"]
_t = datetime.date.today()
YEST = _t - datetime.timedelta(days=1)
YEST_STR = YEST.strftime("%Y-%m-%d")
YEST_LABEL = f"{YEST.month}월 {YEST.day}일 정산"

SEED_HEAD = r"""
(function(){
  try { if (sessionStorage.getItem('__seori_seeded_v12')) return; sessionStorage.setItem('__seori_seeded_v12', '1'); } catch (e) {}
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
      del: false, delAt: '' }
  ]));
  localStorage.setItem('seori.dayclose.v1.recsUp', '1000');
})();
"""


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


def main():
    for d in (SHOTS, LOGS, PREVIEW):
        os.makedirs(d, exist_ok=True)
    template = os.path.join(ROOT, "tests", "logs")
    os.makedirs(template, exist_ok=True)
    tmp = tempfile.mkdtemp(prefix="seori_v12_")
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
            ok("정적 — sw.js 캐시 버전이 seori-sales-v12", "const CACHE = 'seori-sales-v12';" in sw, "")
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
            A.screenshot(path=os.path.join(PREVIEW, "v12_390_tab1_default.png"))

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
            A.screenshot(path=os.path.join(PREVIEW, "v12_390_tab1_after_chipx.png"))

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
            A.screenshot(path=os.path.join(PREVIEW, "v12_390_tab1_after_save.png"))

            # 새로고침: 스냅샷 유지 + 매출 회차로 쌓이지 않음
            reload_to(A, "input")
            rl = A.evaluate(r"""() => ({
              meta: document.querySelector('#taMeta').textContent.replace(/\s+/g, ' ').trim(),
              rows: document.querySelectorAll('#todayList .entry').length,
              topSum: document.querySelector('#topSum').textContent
            })""")
            recs = ls_json(A, "seori.dayclose.v1.recs") or []
            ok("새로고침 — entries 10건 유지 · '최근 저장' 안내 유지 · 매출 기록은 씨앗 1회 그대로 (저장이 회차로 쌓이지 않음)",
               rl["rows"] == 10 and "최근 저장" in rl["meta"] and len(recs) == 1 and recs[0].get("id") == "dcold", (rl, recs))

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
            A.screenshot(path=os.path.join(PREVIEW, "v12_390_confirm_reset.png"))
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
            A.screenshot(path=os.path.join(PREVIEW, "v12_390_after_reset.png"))
            A.click("#btnTodayRestore")
            A.wait_for_timeout(500)
            rs2 = rows_of(A)
            ok("↩️ 복구(초기화 직전) → 10건 · 83,000원 되살아남 · 백업 소진 · 스냅샷 남아 복구는 계속 활성",
               len(rs2) == 10 and "83,000원" in A.text_content("#topSum")
               and sorted(int(r["no"]) for r in rs2) == list(range(18, 28))
               and ls_json(A, "seori.entry.bak.v1.last") is None
               and "10건을 되살렸어요" in A.text_content("#inputMsg")
               and A.evaluate("() => !document.querySelector('#btnTodayRestore').disabled"), len(rs2))

            # ── 매출 탭 회귀 — 씨앗 1회 유지 · 삭제/복구 그대로 ──
            goto_tab(A, "sales")
            s0 = A.evaluate("""() => ({ meta: document.querySelector('#dcMeta').textContent,
              total: document.querySelector('#dcTotal').textContent,
              rows: document.querySelectorAll('#dcList .dcrow').length })""")
            ok("회귀 — 매출 탭: 씨앗 1회 · 20,000원 (v12 저장 스냅샷은 더해지지 않음)",
               s0["meta"] == "1회 · 2건" and s0["total"] == "20,000원" and s0["rows"] == 1, s0)
            A.click("#dcList .dcdel")
            A.wait_for_timeout(350)
            ok("매출 회차 🗑️ 삭제 → 목록 비고 ↩️ 복구 활성",
               A.evaluate("() => document.querySelectorAll('#dcList .dcrow').length") == 0
               and A.evaluate("() => !document.querySelector('#btnDcRestore').disabled"), "")
            A.click("#btnDcRestore")
            A.wait_for_timeout(350)
            ok("↩️ 복구 → 매출 회차 되돌아온다",
               A.evaluate("() => document.querySelectorAll('#dcList .dcrow').length") == 1, "")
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

            # 펼치기
            stmt_click(C, "스텔라", "photo-toggle", 350)
            st1 = card_named(stmt_cards(C), "스텔라")
            ok("사진 영역 누르면 펴짐 — aria-expanded=true · body 보임 · 📸 연속 찍기 / 🖼️ 여러 장 올리기 버튼",
               st1["expanded"] == "true" and st1["bodyHidden"] is False
               and st1["btns"] == ["📸 연속 찍기", "🖼️ 여러 장 올리기"]
               and st1["camIn"] == {"accept": "image/*", "capture": "environment", "multiple": True}
               and st1["pickIn"] == {"accept": "image/*", "capture": None, "multiple": True}
               and st1["thumbs"] == [] and st1["padd"] is False, st1)
            C.screenshot(path=os.path.join(PREVIEW, "v12_390_tab2_open_empty.png"))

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
            C.screenshot(path=os.path.join(PREVIEW, "v12_390_tab2_photos.png"))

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
            C.screenshot(path=os.path.join(PREVIEW, "v12_390_tab2_collapsed_3.png"))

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
            C.screenshot(path=os.path.join(PREVIEW, "v12_390_tab3_today.png"))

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
            E.screenshot(path=os.path.join(PREVIEW, "v12_320_tab1.png"))

            goto_tab(E, "statement", 500)
            no_overflow(E, "320 2번 탭(접힘)")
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
            E.screenshot(path=os.path.join(PREVIEW, "v12_320_tab2_photos.png"))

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
            E.screenshot(path=os.path.join(PREVIEW, "v12_320_tab3_today.png"))
            ok("E 콘솔 오류 0", not [e for e in errs if "favicon" not in e],
               [e for e in errs if "favicon" not in e][:5])
            ctxE.close()

            ok("콘솔 오류 0 (전체)", not [e for e in errs if "favicon" not in e],
               [e for e in errs if "favicon" not in e][:8])
            browser.close()
    finally:
        srv.shutdown()
        shutil.rmtree(tmp, ignore_errors=True)

    json.dump({"results": results}, open(os.path.join(LOGS, "test_v12_result.json"), "w"),
              ensure_ascii=False, indent=1)
    bad = [r for r in results if not r[1]]
    print(f"\n=== {len(results) - len(bad)}/{len(results)} 통과 ===")
    if bad:
        print("실패:", [b[0] for b in bad])
        raise SystemExit(1)


if __name__ == "__main__":
    main()
