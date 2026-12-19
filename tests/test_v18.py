#!/usr/bin/env python3
"""서리놀이터 정산서 v18 — 테스트 피드백 5가지 수정 검증

v18 변경 (사용자 승인 #27392: v17 테스트에서 발견된 오류 5가지를 모두 고쳐 v18 배포)
  ① ↩️ 복구 연타·덮어쓰기 방지 (P1)
       · 1번 탭 ↩️ 복구: 초기화 직전 백업(BAK)은 바로 되살리고 1.2초 잔금(연타 무시)
       · 저장 시점 스냅샷(SNAP)이 지금 입력 내역을 지우게 되면 반드시 확인 창(0.45초 잠금)을 거친다
         (BAK 복구 직후 연타로 옛 스냅샷이 덮어쓰지 않는다)
       · 지우게 되는 줄이 없으면(v17 처럼) 바로 저장 시점으로 되돌린다
  ② 번호 수정·🔢 번호 정리 → 사진 순서(phSort)·콜라주 캐시(colInvalidate) 자동 갱신 (P1)
       · 번호를 바꾸면 그 날짜 손님 사진을 새 번호로 다시 정렬하고, 이미 합쳐 둔 콜라주는
         새 번호 배지(#5)로 다시 합성한다 (옛 #20 배지 캐시가 남지 않는다)
       · 줄 ❌ 삭제 → 그 줄에 묶인(entryId) 사진도 함께 정리, 첫 줄이 지워지면 남은 사진을 새 키로
  ③ 이름 수정 시 사진 유지 + 초기화 시 세션 사진 정리 (P2)
       · photoKeyOf 를 이름이 아니라 그 손님 그룹의 첫 판매 줄 id(g.key) 기준으로
         → 인라인 틱톡/카톡 수정 · 단골 수정으로 이름을 고쳐도 사진이 따라온다
       · 초기화(진짜 비우기) 때 PHOTOS·PH_OPEN·COLLAGE 를 비워 새 정산에 이전 사진이 섞이지 않는다
  ④ 인라인 가격 수정에도 kUnit(천원 단위) 적용 + 달력 1,000원 미만 '400원' 표시 (P2)
  ⑤ 콜라주 헤더 긴 이름 말줄임(…) + maxWidth · 320px 헤더 제목/금액 잘림 없음 (P2·P3)

`?mock=1` (클라우드 접속 0). 실행:
  LD_LIBRARY_PATH=/workspace/.pwlibs/root/usr/lib/x86_64-linux-gnu:/workspace/.pwlibs/root/usr/lib \
    python3 tests/test_v18.py
"""
import datetime
import http.server
import json
import os
import re
import shutil
import tempfile
import threading
import traceback

from PIL import Image
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHOTS = os.path.join(ROOT, "tests", "shots")
LOGS = os.path.join(ROOT, "tests", "logs")
PREVIEW = os.path.join(ROOT, "_test", "v18")
PORT = 8872
BASE = f"http://127.0.0.1:{PORT}"
URL = BASE + "/index.html?mock=1"
results = []

_t = datetime.date.today()
T = _t.strftime("%Y-%m-%d")
Y = (_t - datetime.timedelta(days=1)).strftime("%Y-%m-%d")


def ok(name, cond, detail=""):
    results.append((name, bool(cond), "" if cond else str(detail)[:1200]))
    print(("PASS " if cond else "FAIL ") + name + (("  — " + str(detail)[:1200]) if detail and not cond else ""))


def info(name, detail=""):
    print("INFO " + name + (("  — " + str(detail)[:900]) if detail else ""))


class Quiet(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **k):
        super().__init__(*a, directory=ROOT, **k)

    def log_message(self, *a):
        pass


def serve():
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", PORT), Quiet)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


SEED_HEAD = r"""
(function(){
  try { if (sessionStorage.getItem('__seori_seeded_v18')) return; sessionStorage.setItem('__seori_seeded_v18', '1'); } catch (e) {}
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
    notice: '5만원 이상 무배, 택배비는 0.4 추가입니당 !', updatedAt: 1700000000000
  }));
  localStorage.setItem('seori.dayclose.v1.recs', JSON.stringify([
    { id: 'dcold', date: YESTERDAY, at: YESTERDAY + 'T20:00:00', total: 20000, count: 2,
      items: [ { no: 1, date: YESTERDAY, tiktok: '옛손님', kakao: '', price: 20000, ts: YESTERDAY + 'T19:00:00' } ], del: false, delAt: '' }
  ]));
  localStorage.setItem('seori.dayclose.v1.recsUp', '1000');
})();
"""

SEED_EMPTY = SEED_HEAD + r"""
  localStorage.setItem('seori.shopinfo.v1', JSON.stringify({
    bank: '토스', acct: '1001-7004-5923', owner: '김미희',
    notice: '5만원 이상 무배', updatedAt: 1700000000000
  }));
})();
"""

SEED_SMALL = SEED_HEAD + r"""
  ent(1, '소액', '', 400, '09:00');
  localStorage.setItem('seori.dayclose.v1.recs', '[]');
  localStorage.setItem('seori.dayclose.v1.recsUp', '1000');
})();
"""

SEED_SMALL_999 = SEED_HEAD + r"""
  ent(1, '소액', '', 999, '09:00');
  localStorage.setItem('seori.dayclose.v1.recs', '[]');
  localStorage.setItem('seori.dayclose.v1.recsUp', '1000');
})();
"""

SEED_SMALL_1 = SEED_HEAD + r"""
  ent(1, '소액', '', 1, '09:00');
  localStorage.setItem('seori.dayclose.v1.recs', '[]');
  localStorage.setItem('seori.dayclose.v1.recsUp', '1000');
})();
"""


def seed_amt(amt):
    return SEED_HEAD + f"""
  ent(1, '손', '', {amt}, '09:00');
  localStorage.setItem('seori.dayclose.v1.recs', '[]');
  localStorage.setItem('seori.dayclose.v1.recsUp', '1000');
}})();
"""


def make_test_images(tmp):
    specs = [("a.png", "PNG", (220, 90, 90)), ("b.jpg", "JPEG", (90, 140, 220)),
             ("c.png", "PNG", (90, 190, 120)), ("d.jpg", "JPEG", (230, 190, 80)),
             ("e.png", "PNG", (150, 90, 200)), ("f.jpg", "JPEG", (60, 60, 60))]
    out = []
    for name, fmt, color in specs:
        p = os.path.join(tmp, name)
        Image.new("RGB", (160, 120), color).save(p, fmt)
        out.append(p)
    return out


def unlock(page, pin="1515"):
    page.wait_for_timeout(350)
    if page.evaluate("() => !document.querySelector('#pinGate') || document.querySelector('#pinGate').hidden"):
        return
    for d in pin:
        page.click(f'#keypad .key[data-k="{d}"]')
    page.click("#pinOk")
    page.wait_for_function("() => document.querySelector('#pinGate').hidden", timeout=6000)
    page.wait_for_timeout(300)


def open_app(browser, seed, width=390, height=844, errs=None):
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
    page.wait_for_timeout(200)
    unlock(page)
    return ctx, page


def tab(page, name, wait=350):
    page.click(f'.tabbar .tb[data-tab="{name}"]')
    page.wait_for_timeout(wait)


def entries_ls(page):
    return page.evaluate(r"""() => {
      const out = [];
      for (let i = 0; i < localStorage.length; i++){
        const k = localStorage.key(i);
        if (k.indexOf('seori.entry.v1.') === 0){
          try { out.push(JSON.parse(localStorage.getItem(k))); } catch(e){}
        }
      }
      return out;
    }""")


def today_entries(page):
    return [e for e in entries_ls(page) if e.get("date") == T]


def msg_text(page, sel="#inputMsg"):
    return page.evaluate("(s) => { const el = document.querySelector(s); return el && !el.hidden ? el.textContent.trim() : ''; }", sel)


def toast_text(page):
    return page.evaluate("() => document.querySelector('#toast').textContent")


def fit(page):
    return page.evaluate(r"""() => {
      const de = document.documentElement;
      const over = [];
      document.querySelectorAll('body *').forEach(el => {
        const r = el.getBoundingClientRect();
        if (r.width === 0 || r.height === 0) return;
        if (getComputedStyle(el).visibility === 'hidden') return;
        if (r.right > window.innerWidth + 1.5 && !el.closest('.tabbar')) over.push((el.id ? '#' + el.id : el.className || el.tagName) + ':' + Math.round(r.right));
      });
      return { sw: de.scrollWidth, iw: window.innerWidth, over: over.slice(0, 8) };
    }""")


def add_entry(page, no=None, tt="", kk="", price="", click=True):
    if no is not None:
        page.fill("#inpNo", str(no))
    page.fill("#inpTikTok", tt)
    page.fill("#inpKakao", kk)
    if price != "":
        page.fill("#inpPrice", str(price))
    if click:
        page.click("#btnSubmit")
        page.wait_for_timeout(280)


def row_cam(page, no, files, wait=500):
    with page.expect_file_chooser() as fc:
        page.evaluate(r"""(no) => {
          const r = Array.from(document.querySelectorAll('#todayList .entry'))
            .find(x => x.querySelector('.tc-no') && x.querySelector('.tc-no').textContent.trim() === String(no));
          if (!r) throw new Error('no row ' + no);
          r.querySelector('.mini.cam').click();
        }""", str(no))
    fc.value.set_files(files)
    page.wait_for_timeout(wait)


def row_by_no(page, no):
    return page.evaluate(r"""(no) => {
      const r = Array.from(document.querySelectorAll('#todayList .entry'))
        .find(x => { const c = x.querySelector('.tc-no'); return c && c.textContent.trim() === String(no); });
      if (!r) return null;
      return { id: r.getAttribute('data-id'), text: r.textContent.replace(/\s+/g, ' ').trim() };
    }""", str(no))


def edit_inline(page, no, field, value, wait=350):
    cls = {"no": "tc-no", "tiktok": "tc-tt", "kakao": "tc-kk", "price": "tc-pr"}[field]
    page.evaluate(r"""([no, cls]) => {
      const r = Array.from(document.querySelectorAll('#todayList .entry'))
        .find(x => x.querySelector('.tc-no') && x.querySelector('.tc-no').textContent.trim() === String(no));
      if (!r) throw new Error('no row ' + no);
      const b = r.querySelector('.' + cls + '[data-act="edit"]');
      if (!b) throw new Error('no cell ' + cls);
      b.click();
    }""", [str(no), cls])
    page.wait_for_timeout(260)
    page.fill("#todayList .entry.editing .cell-in", str(value))
    page.click("#todayList .entry.editing [data-act='edit-save']")
    page.wait_for_timeout(wait)


def delete_row(page, no, wait=400):
    page.evaluate(r"""(no) => {
      const r = Array.from(document.querySelectorAll('#todayList .entry'))
        .find(x => x.querySelector('.tc-no') && x.querySelector('.tc-no').textContent.trim() === String(no));
      if (!r) throw new Error('no row ' + no);
      r.querySelector('[data-act="del"]').click();
    }""", str(no))
    page.wait_for_timeout(200)
    page.click("[data-act='del-yes']")
    page.wait_for_timeout(wait)


def reset_today(page):
    page.click("#btnTodayReset")
    page.wait_for_timeout(560)
    page.click("#cfOk")
    page.wait_for_timeout(420)


def card_info(page, name):
    return page.evaluate(r"""(name) => {
      const t = (el) => el ? el.textContent.replace(/\s+/g, ' ').trim() : '';
      const cs = Array.from(document.querySelectorAll('#stmtList .stmt'));
      const c = cs.find(x => x.querySelector('.cust-name').textContent.trim() === name);
      if (!c) return null;
      const thumbs = Array.from(c.querySelectorAll('.photo-strip .pthumb')).map(x => x.getAttribute('data-pid'));
      const res = c.querySelector('.colres');
      const img = c.querySelector('.colimg');
      return { name, thumbs: thumbs.length, thumbPids: thumbs,
        hasBtn: !!c.querySelector('.colbtn'), btnTxt: t(c.querySelector('.colbtn')),
        hasRes: !!res, head: res ? t(res.querySelector('.colhead')) : '',
        imgSrc: img ? img.getAttribute('src') : '', imgW: img ? img.naturalWidth : 0, imgH: img ? img.naturalHeight : 0,
        toggle: t(c.querySelector('.photo-toggle')),
        share: t(c.querySelector('.photo-toggle')) };   /* v22: 📋 복사|📤 공유 자리가 ⚡ 원클릭전송|🤖 AI대행발송 으로 바뀜 — 사진 장수는 토글에 표시 */
    }""", name)


def card_names(page):
    return page.evaluate("() => Array.from(document.querySelectorAll('#stmtList .cust-name')).map(x => x.textContent.trim())")


def click_card_act(page, name, sel):
    page.evaluate(r"""([name, sel]) => {
      const c = Array.from(document.querySelectorAll('#stmtList .stmt')).find(x => x.querySelector('.cust-name').textContent.trim() === name);
      if (!c) throw new Error('no card ' + name);
      const b = c.querySelector(sel);
      if (!b) throw new Error('no ' + sel);
      b.click();
    }""", [name, sel])


FILL_HOOK = r"""() => {
  if (window.__fillHook) return;
  window.__fillHook = true; window.__fills = [];
  const orig = CanvasRenderingContext2D.prototype.fillText;
  CanvasRenderingContext2D.prototype.fillText = function(t, x, y){
    let w = 0; try { w = this.measureText(String(t)).width; } catch(e){}
    window.__fills.push({ t: String(t), x: Math.round(x), y: Math.round(y), w: Math.round(w), align: this.textAlign, font: this.font });
    return orig.apply(this, arguments);
  };
}"""


def fills(page):
    return page.evaluate("() => (window.__fills || []).slice()")


def fills_reset(page):
    page.evaluate("() => { window.__fills = []; }")


def merge_card(page, name, wait=950):
    click_card_act(page, name, ".colbtn")
    page.wait_for_timeout(wait)


def main():
    for d in (SHOTS, LOGS, PREVIEW):
        os.makedirs(d, exist_ok=True)
    tmp = tempfile.mkdtemp(prefix="seori_v18_")
    imgs = make_test_images(tmp)
    srv = serve()
    all_errs = []
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(args=["--no-sandbox"])
            src = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()
            sw = open(os.path.join(ROOT, "sw.js"), encoding="utf-8").read()

            # ═══════════════════════════════════════════════════════════════
            # A. 정적 검사
            # ═══════════════════════════════════════════════════════════════
            print("\n===== A. 정적 검사 =====")
            ok("정적 — sw.js 캐시 seori-sales-v22 · 옛 v21~v14 캐시 없음 · v14 아이콘 ?v=14 ASSETS 유지",
               "const CACHE = 'seori-sales-v22';" in sw and "seori-sales-v21" not in sw and "seori-sales-v20" not in sw and "seori-sales-v19" not in sw
               and "seori-sales-v18" not in sw
               and "seori-sales-v17" not in sw
               and "seori-sales-v16" not in sw and "seori-sales-v15" not in sw and "seori-sales-v14" not in sw
               and all(("'./%s?v=14'" % f) in sw for f in
                       ['manifest.webmanifest', 'icon-192.png', 'icon-512.png', 'icon-512-maskable.png', 'icon-180.png']), "")
            ok("정적 — ① 복구 보호 마커(RESTORE_GUARD_UNTIL · askSnapRestore · restoreRemovedBy · 확인 — 되돌리기)",
               all(x in src for x in ["var RESTORE_GUARD_UNTIL = 0;", "function askSnapRestore(gone)",
                                      "function restoreRemovedBy(src, date)", "확인 — 되돌리기",
                                      "if (CF.open) return;", "if (Date.now() < RESTORE_GUARD_UNTIL) return;"]), "")
            ok("정적 — ② 사진 순서·콜라주 갱신 마커(refreshPhotosForDate · cleanupPhotosAfterDelete · COL_SEQ)",
               all(x in src for x in ["function refreshPhotosForDate(ds, rebuild)", "function cleanupPhotosAfterDelete(de, gOld, oldPk)",
                                      "var COL_SEQ = {};", "if (COL_SEQ[pk0] !== seq)", "refreshPhotosForDate(e.date || TODAY(), true)",
                                      "refreshPhotosForDate(TODAY(), true)"]), "")
            ok("정적 — ③ 이름 수정에도 사진 유지(g.key 기준 photoKey) · 초기화 세션 사진 비움(clearSessionPhotos)",
               ("if (g && g.key) return d + '|g:' + String(g.key);" in src
                and "function clearSessionPhotos()" in src and "clearSessionPhotos();" in src
                and "function remapPhotosAfterRestore(ds, oldBuckets)" in src), "")
            ok("정적 — ④ 인라인 가격 kUnit · 달력 1,000원 미만 '원' 표시",
               ("var p = kUnit(rawP);" in src and "if (n < 1000) return num(n) + '원';" in src), "")
            ok("정적 — ⑤ 콜라주 말줄임(ellipsizeCol) · 320px 헤더 규칙 · buildCollage 시그니처 유지",
               ("function ellipsizeCol(ctx, text, maxW)" in src and "function buildCollage(g)" in src
                and "ellipsizeCol(ctx, headTxt, headMax)" in src
                and ".brand-t h1{font-size:15.5px;}" in src and ".top-sum b{font-size:14px;}" in src), "")
            ok("정적 — v17 마커 유지(restoreBox · noNormMap · normalizeDayNos · syncNextNo · buildCollage · saleShortAmt · phSort)",
               all(x in src for x in ['id="restoreBox"', 'function restoreEntrySnapshot(src, opts)', 'function noNormMap(rows)',
                                      'function normalizeDayNos(ds)', 'function syncNextNo()', 'function saleShortAmt(n)',
                                      'function phSort(list)', 'function colInvalidate(pk)', 'function photoKeyOf(g, dateStr)']), "")

            # ═══════════════════════════════════════════════════════════════
            # B. ① ↩️ 복구 연타·덮어쓰기 방지 (390)
            # ═══════════════════════════════════════════════════════════════
            print("\n===== B. ① ↩️ 복구 연타·덮어쓰기 방지 =====")
            errs = []
            ctx, A = open_app(browser, SEED_A, errs=errs)
            try:
                ok("시드 오늘 10건 83,000원", len(today_entries(A)) == 10, len(today_entries(A)))
                A.click("#btnTodaySave"); A.wait_for_timeout(350)
                snap = A.evaluate("() => JSON.parse(localStorage.getItem('seori.dayclose.v1.last')||'null')")
                ok("💾 저장(10건) → 스냅샷 10건 · 내역 그대로", snap and len(snap.get("items", [])) == 10 and len(today_entries(A)) == 10, snap and len(snap.get("items", [])))
                add_entry(A, 28, "신규손", "", "5000")
                ok("28번 추가 → 11건", len(today_entries(A)) == 11, len(today_entries(A)))
                A.click("#btnTodayReset"); A.wait_for_timeout(130)
                dis0 = A.evaluate("() => document.querySelector('#cfOk').disabled")
                A.wait_for_timeout(430)
                A.click("#cfOk"); A.wait_for_timeout(420)
                bak = A.evaluate("() => JSON.parse(localStorage.getItem('seori.entry.bak.v1.last')||'null')")
                ok("초기화 확인 창(0.45초 잠김) → 0건 · BAK 11건(28번 포함)",
                   dis0 is True and len(today_entries(A)) == 0 and bak and len(bak.get("items", [])) == 11
                   and any(x.get("no") == 28 for x in bak.get("items", [])), f"dis={dis0} n={len(today_entries(A))}")

                # ★ ↩️ 복구 연타 (같은 순간 두 번 클릭)
                A.evaluate("() => { const b = document.querySelector('#btnTodayRestore'); b.click(); b.click(); }")
                A.wait_for_timeout(420)
                e1 = today_entries(A)
                ok("★ ↩️ 복구 연타 — 첫 눌림만 처리해 11건(28번 포함) 되살아남 · BAK 소진 · 시트 안 뜸",
                   len(e1) == 11 and any(e.get("no") == 28 for e in e1)
                   and A.evaluate("() => localStorage.getItem('seori.entry.bak.v1.last') === null")
                   and A.evaluate("() => document.querySelector('#confirmSheet').hidden") is True
                   and "11건을 되살렸어요" in msg_text(A), f"n={len(e1)} msg={msg_text(A)}")
                ok("연타 보호 — 첫 복구 직후 1.2초 안의 두 번째 누름은 무시(저장 시점으로 덮어쓰지 않음)",
                   "11건을 되살렸어요" in msg_text(A) and len(today_entries(A)) == 11, msg_text(A))
                A.wait_for_timeout(300)
                A.click("#btnTodayRestore"); A.wait_for_timeout(160)   # 아직 잔금 안 지남 → 무시
                ok("잔금(1.2초) 안 재클릭 → 그대로 11건 · 확인 창도 안 뜸",
                   A.evaluate("() => document.querySelector('#confirmSheet').hidden") is True and len(today_entries(A)) == 11,
                   len(today_entries(A)))

                # 잔금이 지난 뒤 다시 누르면 → 지우게 되는 스냅샷 복구이므로 반드시 확인 창
                A.wait_for_timeout(1100)
                A.click("#btnTodayRestore"); A.wait_for_timeout(120)
                cf = A.evaluate(r"""() => ({ hidden: document.querySelector('#confirmSheet').hidden,
                  title: document.querySelector('#cfTitle').textContent,
                  body: document.querySelector('#cfBody').textContent.replace(/\s+/g, ' ').trim(),
                  okTxt: document.querySelector('#cfOk').textContent, okDis: document.querySelector('#cfOk').disabled,
                  okCls: document.querySelector('#cfOk').className })""")
                ok("★ 저장 시점 스냅샷이 지금 내역을 지우게 되면 확인 창 — '저장 시점으로 되돌릴까요?' · 0.45초 잠김 · 초록 버튼",
                   cf["hidden"] is False and cf["title"] == "저장 시점으로 되돌릴까요?"
                   and "10건(83,000원)" in cf["body"] and "1건(5,000원)" in cf["body"] and "지워져요" in cf["body"]
                   and cf["okTxt"] == "확인 — 되돌리기" and cf["okDis"] is True and "primary" in cf["okCls"], cf)
                ok("확인 전에는 11건 그대로 · 잠긴 확인 버튼을 눌러도 그대로",
                   len(today_entries(A)) == 11, len(today_entries(A)))
                # v22: 스크린샷이 0.45초 잠김보다 오래 걸려 잠금이 풀린 뒤 클릭되던 타이밍 의존 제거 — 잠금 중 클릭을 먼저 확인
                A.evaluate("() => document.querySelector('#cfOk').click()")
                A.wait_for_timeout(120)
                ok("확인 창 잠김 중 클릭 → 그대로 11건 · 창 유지",
                   len(today_entries(A)) == 11 and A.evaluate("() => document.querySelector('#confirmSheet').hidden") is False, len(today_entries(A)))
                A.screenshot(path=os.path.join(PREVIEW, "v18_390_restore_confirm.png"))
                A.click("#cfCancel"); A.wait_for_timeout(220)
                ok("취소 → 창 닫힘 · 11건(28번 포함) 그대로", 
                   A.evaluate("() => document.querySelector('#confirmSheet').hidden") is True
                   and len(today_entries(A)) == 11 and any(e.get("no") == 28 for e in today_entries(A)), len(today_entries(A)))

                # 확인하면 저장 시점(10건)으로 되돌림 — 명시적으로 선택한 경우
                A.wait_for_timeout(1300)
                A.click("#btnTodayRestore"); A.wait_for_timeout(520)
                A.evaluate("() => { const b = document.querySelector('#cfOk'); b.click(); b.click(); }")
                A.wait_for_timeout(520)
                e2 = today_entries(A)
                ok("확인 후 — 저장 시점 10건으로 대체(28번 사라짐) · 안내 문구 · 시트 닫힘",
                   len(e2) == 10 and all(e.get("no") != 28 for e in e2)
                   and sorted(e["no"] for e in e2) == list(range(18, 28))
                   and "10건을 저장 시점으로 되돌렸어요" in msg_text(A)
                   and A.evaluate("() => document.querySelector('#confirmSheet').hidden") is True,
                   f"n={len(e2)} msg={msg_text(A)}")

                # 지우게 되는 줄이 없으면 v17 처럼 바로 저장 시점 복구 (확인 창 없음)
                A.wait_for_timeout(1300)
                A.click("#btnTodaySave"); A.wait_for_timeout(300)
                delete_row(A, 27)
                ok("한 줄(27번) 삭제 → 9건", len(today_entries(A)) == 9, len(today_entries(A)))
                A.click("#btnTodayRestore"); A.wait_for_timeout(520)
                ok("지우게 되는 줄이 없는 스냅샷 복구(빠진 27번 되살리기) → 확인 창 없이 바로 10건 · '저장 시점으로 되돌렸어요'",
                   len(today_entries(A)) == 10 and "저장 시점으로 되돌렸어요" in msg_text(A)
                   and A.evaluate("() => document.querySelector('#confirmSheet').hidden") is True,
                   f"n={len(today_entries(A))} msg={msg_text(A)}")

                # 매출 탭 복구 상자(초기화 직전) ↔ 1번 탭 동작 그대로
                A.wait_for_timeout(300)
                A.click("#btnTodayReset"); A.wait_for_timeout(560); A.click("#cfOk"); A.wait_for_timeout(420)
                tab(A, "sales")
                box = A.evaluate(r"""() => { const b = document.querySelector('#restoreBox'); return b ? Array.from(b.querySelectorAll('.drrow')).map(r => r.getAttribute('data-dr')) : null; }""")
                ok("매출 탭 복구 상자 — 초기화 직전 백업 줄 표시", box and "bak" in box, str(box))
                A.click('#restoreBox [data-dr-act="bak"]'); A.wait_for_timeout(520)
                A.click("#cfOk"); A.wait_for_timeout(520)
                ok("매출 탭 ↩️ 복구(초기화 직전) — 확인 창 거쳐 10건 되살아남",
                   len(today_entries(A)) == 10 and "10건을 되살렸어요" in msg_text(A), f"n={len(today_entries(A))} msg={msg_text(A)}")
                A.screenshot(path=os.path.join(PREVIEW, "v18_390_sales_restored.png"))
                ok("B 콘솔 오류 0", not errs, errs[:5])
            except Exception:  # noqa: BLE001
                traceback.print_exc()
            finally:
                ctx.close()

            # ═══════════════════════════════════════════════════════════════
            # C. ② 번호 수정 · 🔢 번호 정리 · 줄 삭제 → 사진 순서·콜라주 갱신 (390)
            # ═══════════════════════════════════════════════════════════════
            print("\n===== C. ② 번호 수정·번호 정리·줄 삭제 → 사진·콜라주 =====")
            errs = []
            ctx, C = open_app(browser, SEED_A, errs=errs)
            try:
                C.evaluate(FILL_HOOK)
                row_cam(C, 20, imgs[:3])
                tab(C, "statement")
                c0 = card_info(C, "스텔라")
                ok("줄 📷 3장 → 2번 탭 스텔라 카드 3장 · 합치기 버튼",
                   c0 and c0["thumbs"] == 3 and c0["hasBtn"] and not c0["hasRes"], str(c0))
                fills_reset(C)
                merge_card(C, "스텔라")
                f1 = [f["t"] for f in fills(C) if f["t"].startswith("#")]
                c1 = card_info(C, "스텔라")
                ok("콜라주 3컷 → 배지 #20 ×3 · 1080×1054 · 결과 카드",
                   f1 == ["#20", "#20", "#20"] and c1["hasRes"] and c1["imgW"] == 1080 and c1["imgH"] == 1054, f"{f1} {c1}")

                # ② 인라인 번호 수정 20 → 5 → 사진 순서·콜라주 자동 재합성
                tab(C, "input")
                fills_reset(C)
                edit_inline(C, 20, "no", "5", wait=900)
                e20 = [e for e in today_entries(C) if e.get("id") == "e20"]
                ok("인라인 번호 수정 20 → 5 저장 · 다음 순번 28 유지",
                   e20 and e20[0]["no"] == 5 and C.input_value("#inpNo") == "28", str(e20))
                f2 = [f["t"] for f in fills(C)]
                ok("★ 번호 수정 직후 콜라주 자동 재합성 — 배지 #5 ×3 (옛 #20 배지 캐시 사라짐)",
                   [t for t in f2 if t.startswith("#")] == ["#5", "#5", "#5"], f2[:8])
                tab(C, "statement")
                c2 = card_info(C, "스텔라")
                ok("2번 탭 스텔라 카드 — 결과 카드 유지 · 이미지 새로 합성 · 사진 3장",
                   c2["hasRes"] and c2["hasBtn"] is False and c2["imgSrc"] and c2["imgSrc"] != c1["imgSrc"] and c2["thumbs"] == 3, str(c2))
                C.screenshot(path=os.path.join(PREVIEW, "v18_390_collage_after_nochange.png"))

                # 사진 추가 → 새 번호 순서(#5 먼저) 확인
                tab(C, "input")
                row_cam(C, 5, imgs[3:4])
                tab(C, "statement")
                c3 = card_info(C, "스텔라")
                ok("사진 추가 → 합본 무효화('한 장으로 합치기' 4장 → 1장)",
                   c3["hasBtn"] and not c3["hasRes"] and "4장 → 1장" in c3["btnTxt"], str(c3))
                fills_reset(C)
                merge_card(C, "스텔라")
                f3 = [f["t"] for f in fills(C) if f["t"].startswith("#")]
                ok("4장 재합성 — 배지 #5 ×4 (정렬·배지 모두 새 번호)",
                   f3 == ["#5", "#5", "#5", "#5"], f3)

                # 🔢 번호 정리 → 1..10 → 콜라주 배지 자동 갱신
                tab(C, "input")
                fills_reset(C)
                C.click("#btnNoSort"); C.wait_for_timeout(180)
                cfr = C.evaluate("() => ({ hidden: document.querySelector('#confirmSheet').hidden, title: document.querySelector('#cfTitle').textContent })")
                C.wait_for_timeout(420)
                C.click("#cfOk"); C.wait_for_timeout(950)
                nos_after = sorted(e["no"] for e in today_entries(C) if e.get("id") != "e01y")
                f4 = [f["t"] for f in fills(C) if f["t"].startswith("#")]
                ok("🔢 번호 정리 확인 창 → 번호 1~10 · 콜라주 자동 재합성 배지 #1 ×4(5번→1번)",
                   cfr["hidden"] is False and "번호를 1부터" in cfr["title"]
                   and nos_after == list(range(1, 11)) and f4 == ["#1", "#1", "#1", "#1"], f"{nos_after} {f4} {cfr}")
                tab(C, "statement")
                c4 = card_info(C, "스텔라")
                ok("번호 정리 뒤 2번 탭 — 결과 카드 유지(새 이미지) · 사진 4장", c4["hasRes"] and c4["thumbs"] == 4 and c4["imgW"] == 1080 and c4["imgH"] == 1268, str(c4))
                C.screenshot(path=os.path.join(PREVIEW, "v18_390_collage_after_renumber.png"))
                ok("C 콘솔 오류 0", not errs, errs[:5])
            except Exception:  # noqa: BLE001
                traceback.print_exc()
            finally:
                ctx.close()

            # C-2. 줄 ❌ 삭제 — 그 줄 사진 정리 · 첫 줄 삭제 시 키 이동
            errs = []
            ctx, D = open_app(browser, SEED_A, errs=errs)
            try:
                D.evaluate(FILL_HOOK)
                row_cam(D, 20, imgs[:2])
                tab(D, "statement")
                ok("스텔라 20번 줄에 사진 2장", card_info(D, "스텔라")["thumbs"] == 2, card_info(D, "스텔라"))
                tab(D, "input")
                delete_row(D, 20)
                tab(D, "statement")
                cS = card_info(D, "스텔라")
                ok("★ 사진을 찍은 20번 줄 ❌ 삭제 → 그 줄에 묶인 사진 2장도 함께 정리 · 배지 없는 사진 안 남음",
                   cS is not None and cS["thumbs"] == 0 and cS["hasBtn"] is False and cS["hasRes"] is False, str(cS))
                fills_reset(D)
                click_card_act(D, "스텔라", ".colbtn") if card_info(D, "스텔라")["hasBtn"] else None
                D.wait_for_timeout(300)
                ok("삭제된 줄(20번)은 다시 합성해도 나오지 않음", not [f for f in fills(D) if f["t"].startswith("#")], [f["t"] for f in fills(D)])

                # 첫 줄(18, anchor)에 사진 1장 + 19번 줄에 사진 2장 → 18번 줄 삭제 → 남은 2장은 새 키로 유지
                tab(D, "input")
                row_cam(D, 19, imgs[:2])
                row_cam(D, 18, imgs[2:3])
                tab(D, "statement")
                ok("스텔라 — 첫 줄 18번 1장 + 19번 2장 = 3장", card_info(D, "스텔라")["thumbs"] == 3, card_info(D, "스텔라"))
                tab(D, "input")
                delete_row(D, 18)
                tab(D, "statement")
                cT = card_info(D, "스텔라")
                ok("첫 줄(18번) ❌ 삭제 — 그 줄 사진 1장만 정리, 19번 줄 사진 2장은 그대로 남음",
                   cT is not None and cT["thumbs"] == 2, str(cT))
                fills_reset(D)
                merge_card(D, "스텔라")
                f5 = [f["t"] for f in fills(D) if f["t"].startswith("#")]
                ok("첫 줄 삭제 뒤 재합성 — 남은 사진 배지 #19 ×2 (지운 18번 배지 없음)",
                   f5 == ["#19", "#19"], f5)
                ok("C-2 콘솔 오류 0", not errs, errs[:5])
            except Exception:  # noqa: BLE001
                traceback.print_exc()
            finally:
                ctx.close()

            # ═══════════════════════════════════════════════════════════════
            # E. ③ 이름 수정 시 사진 유지 · 초기화 시 세션 사진 정리 (390)
            # ═══════════════════════════════════════════════════════════════
            print("\n===== E. ③ 이름 수정 사진 유지 · 초기화 세션 사진 정리 =====")
            errs = []
            ctx, E = open_app(browser, SEED_A, errs=errs)
            try:
                E.evaluate(FILL_HOOK)
                row_cam(E, 20, imgs[:3])
                tab(E, "statement")
                ok("시드 스텔라 사진 3장", card_info(E, "스텔라")["thumbs"] == 3)
                fills_reset(E)
                merge_card(E, "스텔라")
                c0 = card_info(E, "스텔라")

                # 인라인 틱톡 이름 수정 스텔라 → 스텔라B
                tab(E, "input")
                edit_inline(E, 18, "tiktok", "스텔라B", wait=420)
                tab(E, "statement")
                names = card_names(E)
                cB = card_info(E, "스텔라B")
                ok("★ 인라인 틱톡 이름 수정(스텔라→스텔라B) — 카드 이름만 바뀌고 사진 3장·합본 그대로 유지",
                   names[0] == "스텔라B" and "스텔라" not in names
                   and cB and cB["thumbs"] == 3 and "3장" in cB["toggle"] and cB["hasRes"]
                   and "3장" in cB["share"], f"names={names} card={cB}")
                ok("이름 수정 뒤 합본 이미지 그대로(사진 키 유지)",
                   cB and cB["imgSrc"] == c0["imgSrc"] and cB["imgW"] == 1080, cB and (cB["imgSrc"], cB["imgW"]))
                E.screenshot(path=os.path.join(PREVIEW, "v18_390_rename_photos_kept.png"))

                # 단골 수정(renameCustomer) 경로
                tab(E, "input")
                E.click("#btnRegEdit"); E.wait_for_timeout(320)
                E.evaluate(r"""() => {
                  const rw = Array.from(document.querySelectorAll('#regChips .reg-edit'))
                    .find(x => (x.querySelector('[data-f="tiktok"]').value || '') === '스텔라B');
                  if (!rw) throw new Error('no reg-edit row');
                  rw.querySelector('[data-f="tiktok"]').value = '스텔라C';
                  rw.querySelector('[data-act="reg-row-save"]').click();
                }""")
                E.wait_for_timeout(450)
                E.click("#btnRegEdit"); E.wait_for_timeout(250)
                tab(E, "statement")
                cC = card_info(E, "스텔라C")
                ok("단골 ✏️ 수정(스텔라B→스텔라C) — 사진 3장·합본 유지",
                   cC is not None and cC["thumbs"] == 3 and cC["hasRes"] and "스텔라C" in card_names(E), str(cC))

                # 초기화(진짜 비우기) → 세션 사진 메모리 비움: 같은 이름으로 새로 넣어도 이전 사진 안 붙음
                tab(E, "input")
                reset_today(E)
                ok("초기화 → 0건", len(today_entries(E)) == 0, len(today_entries(E)))
                add_entry(E, 1, "스텔라C", "스텔라", "9000")
                tab(E, "statement")
                cR = card_info(E, "스텔라C")
                ok("★ 초기화 뒤 같은 손님 이름으로 새 정산 등록 → 이전 세션 사진이 따라붙지 않음(사진 0장 · '📷 사진 추가')",
                   cR is not None and cR["thumbs"] == 0 and not cR["hasBtn"] and not cR["hasRes"] and "사진 추가" in cR["toggle"], str(cR))
                ok("초기화 뒤 세션 사진 저장소 비움 — 이전 사진 키로 다시 합칠 수 없음(합치기 버튼 없음)",
                   not cR["hasBtn"] and cR["thumbs"] == 0, str(cR))
                ok("E 콘솔 오류 0", not errs, errs[:5])
            except Exception:  # noqa: BLE001
                traceback.print_exc()
            finally:
                ctx.close()

            # 복구(매출 탭 등)는 사진을 지우지 않는다 — 살아 있는 줄의 사진은 유지
            errs = []
            ctx, E2 = open_app(browser, SEED_A, errs=errs)
            try:
                E2.click("#btnTodaySave"); E2.wait_for_timeout(300)
                row_cam(E2, 20, imgs[:2])
                tab(E2, "statement")
                ok("저장 뒤 스텔라 사진 2장", card_info(E2, "스텔라")["thumbs"] == 2)
                tab(E2, "sales")
                E2.click('#restoreBox [data-dr-act="snap"]'); E2.wait_for_timeout(520)
                E2.click("#cfOk"); E2.wait_for_timeout(520)
                tab(E2, "statement")
                cK = card_info(E2, "스텔라")
                ok("매출 탭 저장 시점 복구(같은 줄 유지) — 스텔라 사진 2장 그대로(복구는 사진을 지우지 않는다)",
                   cK is not None and cK["thumbs"] == 2, str(cK))
                ok("E2 콘솔 오류 0", not errs, errs[:5])
            except Exception:  # noqa: BLE001
                traceback.print_exc()
            finally:
                ctx.close()

            # ═══════════════════════════════════════════════════════════════
            # F. ④ 인라인 가격 kUnit · 달력 1,000원 미만 표시
            # ═══════════════════════════════════════════════════════════════
            print("\n===== F. ④ 인라인 가격 kUnit · 달력 소액 표시 =====")
            errs = []
            ctx, F = open_app(browser, SEED_A, errs=errs)
            try:
                edit_inline(F, 20, "price", "5", wait=350)
                e20 = [e for e in today_entries(F) if e.get("no") == 20]
                ok("★ 인라인 가격 '5' → 5,000원(kUnit) · 안내 '5,000원'",
                   e20 and e20[0]["price"] == 5000 and "5,000원" in msg_text(F), f"{e20} msg={msg_text(F)}")
                edit_inline(F, 20, "price", "999", wait=350)
                e20 = [e for e in today_entries(F) if e.get("no") == 20]
                ok("인라인 가격 '999' → 999,000원(1,000 미만만 ×1,000)", e20 and e20[0]["price"] == 999000, e20)
                edit_inline(F, 20, "price", "5000", wait=350)
                e20 = [e for e in today_entries(F) if e.get("no") == 20]
                ok("인라인 가격 '5000' → 5,000원 그대로(큰 숫자는 그대로)", e20 and e20[0]["price"] == 5000, e20)
                edit_inline(F, 20, "price", "1000", wait=350)
                e20 = [e for e in today_entries(F) if e.get("no") == 20]
                ok("인라인 가격 '1000' → 1,000원 그대로", e20 and e20[0]["price"] == 1000, e20)
                # 잘못된 입력 — 숫자 없음 → 거부 · 수정칸 유지
                F.evaluate(r"""() => {
                  const r = Array.from(document.querySelectorAll('#todayList .entry')).find(x => x.querySelector('.tc-no').textContent.trim() === '20');
                  r.querySelector('.tc-pr').click();
                }""")
                F.wait_for_timeout(250)
                F.fill("#todayList .entry.editing .cell-in", "")
                F.click("#todayList .entry.editing [data-act='edit-save']")
                F.wait_for_timeout(250)
                e20 = [e for e in today_entries(F) if e.get("no") == 20]
                ok("인라인 가격 빈칸 → 저장 거부 · 수정칸 유지 · 가격 그대로",
                   e20 and e20[0]["price"] == 1000 and F.evaluate("() => document.querySelectorAll('#todayList .entry.editing').length") == 1
                   and "1원 이상" in msg_text(F), f"{e20} msg={msg_text(F)}")
                F.keyboard.press("Escape"); F.wait_for_timeout(200)
                ok("F 콘솔 오류 0", not errs, errs[:5])
            except Exception:  # noqa: BLE001
                traceback.print_exc()
            finally:
                ctx.close()

            # 달력 소액 — 400원 · 999원 · 1원 · 83,000원(8.3만)
            for amt, want, seed in [(400, "400원", SEED_SMALL), (999, "999원", SEED_SMALL_999), (1, "1원", SEED_SMALL_1)]:
                errs = []
                ctx, S = open_app(browser, seed, width=320, errs=errs)
                try:
                    tab(S, "sales")
                    r = S.evaluate(r"""(t) => {
                      const c = document.querySelector('#calGrid .cell[data-date="' + t + '"] .da');
                      const de = document.documentElement;
                      return { da: c ? c.textContent : null, sw: c ? c.scrollWidth : 0, cw: c ? c.clientWidth : 0,
                               daySw: de.scrollWidth, iw: window.innerWidth,
                               todayAmt: document.querySelector('#todayAmt').textContent.replace(/\s+/g, '') };
                    }""", T)
                    ok(f"★ 달력 320px — 오늘 {amt:,}원 → '{want}' (0만 아님) · 칸 안에 들어감 · 가로 넘침 0",
                       r["da"] == want and r["sw"] <= r["cw"] + 1 and r["daySw"] <= r["iw"] + 1, str(r))
                    ok(f"F-{amt} 콘솔 오류 0", not errs, errs[:5])
                except Exception:  # noqa: BLE001
                    traceback.print_exc()
                finally:
                    ctx.close()
            errs = []
            ctx, S2 = open_app(browser, SEED_A, errs=errs)
            try:
                tab(S2, "sales")
                r = S2.evaluate(r"""(t) => { const c = document.querySelector('#calGrid .cell[data-date="' + t + '"] .da'); return c ? c.textContent : null; }""", T)
                ok("달력 회귀 — 83,000원 → '8.3만' 그대로", r == "8.3만", r)
                ok("F-회귀 콘솔 오류 0", not errs, errs[:5])
            except Exception:  # noqa: BLE001
                traceback.print_exc()
            finally:
                ctx.close()

            # ═══════════════════════════════════════════════════════════════
            # G. ⑤ 콜라주 긴 이름 말줄임 · 320px 헤더
            # ═══════════════════════════════════════════════════════════════
            print("\n===== G. ⑤ 콜라주 헤더 긴 이름 · 320px 헤더 =====")
            errs = []
            ctx, G = open_app(browser, SEED_A, errs=errs)
            try:
                G.evaluate(FILL_HOOK)
                long_name = "아주아주긴틱톡닉네임테스트입니다정말로길어요" + "ABCDEFGHIJ"
                add_entry(G, 40, long_name, "", "15000")
                row_cam(G, 40, imgs[2:4])
                tab(G, "statement")
                fills_reset(G)
                merge_card(G, long_name)
                fs = fills(G)
                hdr = [f for f in fs if f["t"].startswith(long_name[:5])]
                pill = [f for f in fs if f["t"].startswith("사진 ")]
                pill_left = 1080 - 32 - (pill[0]["w"] + 44) if pill else None
                ok("★ 40자 넘는 긴 이름 콜라주 — 헤더에 말줄임(…) · 오른쪽 '사진 2장' 알약과 겹치지 않음",
                   bool(hdr) and bool(pill) and hdr[0]["t"].endswith("…") and "…" in hdr[0]["t"]
                   and hdr[0]["x"] + hdr[0]["w"] <= pill_left - 8, f"hdr={[(f['t'], f['x'], f['w']) for f in hdr]} pill_left={pill_left}")
                sub = [f for f in fs if "서리놀이터 정산서" in f["t"]]
                ok("긴 이름이어도 날짜 줄('12월 19일 · 서리놀이터 정산서')은 그대로",
                   bool(sub) and "서리놀이터 정산서" in sub[0]["t"], [f["t"] for f in sub])
                cL = card_info(G, long_name)
                ok("긴 이름 콜라주 결과 카드 표시(1080×745)", cL and cL["hasRes"] and cL["imgW"] == 1080 and cL["imgH"] == 745, str(cL))
                G.screenshot(path=os.path.join(PREVIEW, "v18_390_longname_collage.png"))
                ok("G-긴이름 콘솔 오류 0", not errs, errs[:5])
            except Exception:  # noqa: BLE001
                traceback.print_exc()
            finally:
                ctx.close()

            # 짧은 이름·태국어 이름은 말줄임 없이 그대로
            errs = []
            ctx, G2 = open_app(browser, SEED_A, errs=errs)
            try:
                G2.evaluate(FILL_HOOK)
                row_cam(G2, 20, imgs[:3])
                tab(G2, "statement")
                fills_reset(G2)
                merge_card(G2, "스텔라")
                fs = [f["t"] for f in fills(G2)]
                ok("짧은 이름 헤더는 말줄임 없이 그대로 '스텔라 · 3건'", "스텔라 · 3건" in fs and not any(t.endswith("…") for t in fs), fs[:6])
                tab(G2, "input")
                row_cam(G2, 25, imgs[2:4])
                tab(G2, "statement")
                fills_reset(G2)
                merge_card(G2, "ชมพู")
                fs2 = [f["t"] for f in fills(G2)]
                ok("태국어 이름 헤더 'ชมพู · 1건' 그대로 · 2장 콜라주 1080×745",
                   "ชมพู · 1건" in fs2 and card_info(G2, "ชมพู")["imgH"] == 745, fs2[:6])
                ok("G2 콘솔 오류 0", not errs, errs[:5])
            except Exception:  # noqa: BLE001
                traceback.print_exc()
            finally:
                ctx.close()

            # 320px 헤더 — 매출 100만 원 이상도 제목이 잘리지 않는다
            print("\n--- 320px 헤더 ---")
            for amt in (83000, 1011000, 11884999, 100199800):
                errs = []
                for w in (320, 390):
                    ctx, H = open_app(browser, seed_amt(amt), width=w, height=740, errs=errs)
                    try:
                        r = H.evaluate(r"""() => {
                          const h = document.querySelector('.brand-t h1'), s = document.querySelector('.top-sum');
                          const p = document.querySelector('#topDate');
                          const hb = h.getBoundingClientRect(), sb = s.getBoundingClientRect();
                          return { h1: h.textContent, hsw: h.scrollWidth, hcw: h.clientWidth,
                                   hright: Math.round(hb.right), sleft: Math.round(sb.left),
                                   sw: document.documentElement.scrollWidth, iw: window.innerWidth,
                                   sum: s.textContent.replace(/\s+/g, ' ').trim(), ssw: s.scrollWidth, scw: s.clientWidth,
                                   psw: p.scrollWidth, pcw: p.clientWidth, pW: Math.round(p.getBoundingClientRect().right),
                                   hW: Math.round(hb.right) };
                        }""")
                        ok(f"★ {w}px 헤더 — 오늘 {amt:,}원: 제목 '서리놀이터 정산서' 안 잘림 · 금액과 안 겹침 · 가로 넘침 0",
                           r["hsw"] <= r["hcw"] + 1 and r["hright"] <= r["sleft"] and r["sw"] <= r["iw"] + 1
                           and r["ssw"] <= r["scw"] + 1 and r["pW"] <= r["sleft"] and r["hW"] <= r["sleft"], r)
                        if w == 320 and amt == 1011000:
                            H.screenshot(path=os.path.join(PREVIEW, "v18_320_header_1011000.png"))
                    except Exception:  # noqa: BLE001
                        traceback.print_exc()
                    finally:
                        ctx.close()
                ok(f"G-헤더 {amt} 콘솔 오류 0", not errs, errs[:5])

            # 가로 넘침 0 — 390/320 4탭
            errs = []
            for w in (390, 320):
                ctx, W = open_app(browser, SEED_A, width=w, height=800, errs=errs)
                try:
                    for tname in ("input", "statement", "customers", "sales"):
                        tab(W, tname, 300)
                        f = fit(W)
                        ok(f"{w}px 탭 '{tname}' 가로 넘침 0", f["sw"] <= w and not f["over"], str(f))
                finally:
                    ctx.close()
            ok("G-넘침 콘솔 오류 0", not errs, errs[:5])
            browser.close()
    finally:
        srv.shutdown()
        shutil.rmtree(tmp, ignore_errors=True)

    json.dump({"results": results}, open(os.path.join(LOGS, "test_v18_result.json"), "w"),
              ensure_ascii=False, indent=1)
    bad = [r for r in results if not r[1]]
    print(f"\n=== {len(results) - len(bad)}/{len(results)} 통과 ===")
    if bad:
        print("실패:")
        for n, _, d in bad:
            print(" -", n, "—", d[:400])
        raise SystemExit(1)


if __name__ == "__main__":
    main()
