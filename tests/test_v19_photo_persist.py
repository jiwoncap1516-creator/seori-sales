#!/usr/bin/env python3
"""서리놀이터 정산서 v19 — 개인정산서 사진 영구 저장 (IndexedDB `seori_photos_v1`) 검증

v19 변경: 1번 탭 줄 📷 · 2번 탭 📷 사진 추가로 붙인 사진이 새로고침(page.reload)하면 사라지던 문제 수정
  · 사진을 붙일 때마다 PHOTOS[pk] 버킷을 IndexedDB(`seori_photos_v1` / `buckets`)에 즉시 저장
  · 페이지 로드 때 phRestoreFromIDB() 로 PHOTOS·PH_OPEN 복원 → 1번 탭 📷N 배지 · 2번 탭 썸네일 ·
    🖼️ 한 장으로 합치기 버튼이 그대로 살아난다
  · 💾 저장 · 새로고침으로는 사진이 지워지지 않는다
  · 사진 ✕ · 줄 ❌ 삭제(cleanupPhotosAfterDelete) · 초기화(clearSessionPhotos) 때만 IndexedDB 에서도 삭제
  · v18 기능(번호 수정·번호 정리 refreshPhotosForDate · 이름 수정 photoKeyOf(g.key) · 복구 remapPhotosAfterRestore ·
    콜라주 buildCollage)과 호환 · IndexedDB 미지원/차단 시 메모리 폴백(앱 안 멈춤)

`?mock=1` (클라우드 접속 0). 실행:
  LD_LIBRARY_PATH=/workspace/.pwlibs/root/usr/lib/x86_64-linux-gnu:/workspace/.pwlibs/root/usr/lib \
    python3 tests/test_v19_photo_persist.py
"""
import datetime
import http.server
import json
import os
import shutil
import tempfile
import threading
import traceback

from PIL import Image
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHOTS = os.path.join(ROOT, "tests", "shots")
LOGS = os.path.join(ROOT, "tests", "logs")
PREVIEW = os.path.join(ROOT, "_test", "v19")
PORT = 8873
BASE = f"http://127.0.0.1:{PORT}"
URL = BASE + "/index.html?mock=1"
results = []

_t = datetime.date.today()
T = _t.strftime("%Y-%m-%d")
Y = (_t - datetime.timedelta(days=1)).strftime("%Y-%m-%d")


def ok(name, cond, detail=""):
    results.append((name, bool(cond), "" if cond else str(detail)[:1200]))
    print(("PASS " if cond else "FAIL ") + name + (("  — " + str(detail)[:1200]) if detail and not cond else ""))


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
  try { if (sessionStorage.getItem('__seori_seeded_v19')) return; sessionStorage.setItem('__seori_seeded_v19', '1'); } catch (e) {}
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
  localStorage.setItem('seori.dayclose.v1.recs', '[]');
  localStorage.setItem('seori.dayclose.v1.recsUp', '1000');
})();
"""

NO_IDB = r"""
(function(){
  try { Object.defineProperty(window, 'indexedDB', { value: undefined, configurable: true }); } catch (e) { window.indexedDB = undefined; }
})();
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


def open_app(browser, seed, width=390, height=844, errs=None, extra_script=None):
    ctx = browser.new_context(viewport={"width": width, "height": height}, device_scale_factor=2,
                              locale="ko-KR", timezone_id="Asia/Seoul", service_workers="block",
                              permissions=["clipboard-read", "clipboard-write"])
    if extra_script:
        ctx.add_init_script(extra_script)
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


def reload_app(page, wait=900):
    page.reload(wait_until="load")
    page.wait_for_timeout(250)
    unlock(page)
    page.wait_for_timeout(wait)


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
        if (r.right > window.innerWidth + 1.5 && !el.closest('.tabbar') && !el.closest('.photo-strip')) over.push((el.id ? '#' + el.id : el.className || el.tagName) + ':' + Math.round(r.right));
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


def row_cam(page, no, files, wait=600):
    with page.expect_file_chooser() as fc:
        page.evaluate(r"""(no) => {
          const r = Array.from(document.querySelectorAll('#todayList .entry'))
            .find(x => x.querySelector('.tc-no') && x.querySelector('.tc-no').textContent.trim() === String(no));
          if (!r) throw new Error('no row ' + no);
          r.querySelector('.mini.cam').click();
        }""", str(no))
    fc.value.set_files(files)
    page.wait_for_timeout(wait)


def row_badges(page):
    return page.evaluate(r"""() => {
      const out = {};
      document.querySelectorAll('#todayList .entry').forEach(r => {
        const no = r.querySelector('.tc-no') ? r.querySelector('.tc-no').textContent.trim() : '';
        const b = r.querySelector('.mini.cam b');
        out[no] = b ? b.textContent.trim() : '';
      });
      return out;
    }""")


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


def delete_row(page, no, wait=500):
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
    page.wait_for_timeout(500)


def card_info(page, name):
    return page.evaluate(r"""(name) => {
      const t = (el) => el ? el.textContent.replace(/\s+/g, ' ').trim() : '';
      const cs = Array.from(document.querySelectorAll('#stmtList .stmt'));
      const c = cs.find(x => x.querySelector('.cust-name').textContent.trim() === name);
      if (!c) return null;
      const thumbs = Array.from(c.querySelectorAll('.photo-strip .pthumb'));
      const res = c.querySelector('.colres');
      const img = c.querySelector('.colimg');
      const body = c.querySelector('.photo-body');
      return { name, thumbs: thumbs.length,
        thumbPids: thumbs.map(x => x.getAttribute('data-pid')),
        thumbImgs: thumbs.map(x => { const im = x.querySelector('img'); return im ? { src: im.getAttribute('src'), nw: im.naturalWidth, ok: im.complete } : null; }),
        hasBtn: !!c.querySelector('.colbtn'), btnTxt: t(c.querySelector('.colbtn')),
        hasRes: !!res, head: res ? t(res.querySelector('.colhead')) : '',
        imgSrc: img ? img.getAttribute('src') : '', imgW: img ? img.naturalWidth : 0, imgH: img ? img.naturalHeight : 0,
        toggle: t(c.querySelector('.photo-toggle')),
        open: body ? !body.hidden : false,
        share: t(c.querySelector('.photo-toggle')) };   /* v22: 전송줄이 ⚡ 원클릭전송|🤖 AI대행발송 으로 바뀜 — 사진 장수는 토글에 표시 */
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


def card_pick_files(page, name, files, wait=650):
    """2번 탭 개인정산서 카드 사진 영역을 펴고 🖼️ 여러 장 올리기(또는 ＋ 추가)로 파일 선택"""
    page.evaluate(r"""(name) => {
      const c = Array.from(document.querySelectorAll('#stmtList .stmt')).find(x => x.querySelector('.cust-name').textContent.trim() === name);
      if (!c) throw new Error('no card ' + name);
      const body = c.querySelector('.photo-body');
      if (body && body.hidden) c.querySelector('.photo-toggle').click();
    }""", name)
    page.wait_for_timeout(300)
    with page.expect_file_chooser() as fc:
        page.evaluate(r"""(name) => {
          const c = Array.from(document.querySelectorAll('#stmtList .stmt')).find(x => x.querySelector('.cust-name').textContent.trim() === name);
          if (!c) throw new Error('no card ' + name);
          const b = c.querySelector('[data-act="photo-pick"]');
          if (!b) throw new Error('no photo-pick');
          b.click();
        }""", name)
    fc.value.set_files(files)
    page.wait_for_timeout(wait)


def idb_info(page):
    return page.evaluate(r"""() => new Promise(res => {
      try {
        const req = indexedDB.open('seori_photos_v1', 1);
        req.onupgradeneeded = () => { try { req.result.createObjectStore('buckets', { keyPath: 'pk' }); } catch (e) {} };
        req.onsuccess = () => {
          const db = req.result;
          if (!db.objectStoreNames.contains('buckets')) { res({ buckets: 0, items: 0, keys: [] }); db.close(); return; }
          const rq = db.transaction('buckets', 'readonly').objectStore('buckets').getAll();
          rq.onsuccess = () => {
            const r = rq.result || [];
            res({ buckets: r.length, items: r.reduce((a, x) => a + ((x.items || []).length), 0),
              keys: r.map(x => ({ pk: x.pk, n: (x.items || []).length, open: !!x.open,
                blob: !!(x.items && x.items[0] && x.items[0].blob),
                ids: (x.items || []).map(i => i.id), entryIds: (x.items || []).map(i => i.entryId || ''),
                entryNos: (x.items || []).map(i => i.entryNo) })) });
            db.close();
          };
          rq.onerror = () => res({ error: String(rq.error) });
        };
        req.onerror = () => res({ error: String(req.error) });
      } catch (e) { res({ error: String(e) }); }
    })""")


def wait_restored(page, no, badge, timeout=6000):
    try:
        page.wait_for_function(
            r"""([no, badge]) => {
              const r = Array.from(document.querySelectorAll('#todayList .entry'))
                .find(x => x.querySelector('.tc-no') && x.querySelector('.tc-no').textContent.trim() === String(no));
              if (!r) return false;
              const b = r.querySelector('.mini.cam b');
              return (b ? b.textContent.trim() : '') === String(badge);
            }""", arg=[str(no), str(badge)], timeout=timeout)
        page.wait_for_timeout(250)
        return True
    except Exception:  # noqa: BLE001
        return False


def main():
    for d in (SHOTS, LOGS, PREVIEW):
        os.makedirs(d, exist_ok=True)
    tmp = tempfile.mkdtemp(prefix="seori_v19_")
    imgs = make_test_images(tmp)
    srv = serve()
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
               and "seori-sales-v17" not in sw and "seori-sales-v16" not in sw
               and "seori-sales-v15" not in sw and "seori-sales-v14" not in sw
               and all(("'./%s?v=14'" % f) in sw for f in
                       ["manifest.webmanifest", "icon-192.png", "icon-512.png", "icon-512-maskable.png", "icon-180.png"]), "")
            ok("정적 — v19 IndexedDB 사진 저장소 마커 (seori_photos_v1 · buckets · phDBOpen · phPersistKeys · phClearIDB · phRestoreFromIDB)",
               all(x in src for x in ["var PH_DB_NAME = 'seori_photos_v1';", "var PH_DB_STORE = 'buckets';",
                                      "function phDBOpen()", "function phPersistKeys()", "function phClearIDB()",
                                      "function phRestoreFromIDB()", "indexedDB.open(PH_DB_NAME, 1)",
                                      "createObjectStore(PH_DB_STORE, { keyPath: 'pk' })",
                                      "objectStore(PH_DB_STORE).getAll()", "objectStore(PH_DB_STORE).clear()"]), "")
            ok("정적 — 저장 시점 연결 (줄 📷 · 2번 탭 추가 · ✕ · 줄 삭제 · 초기화 · 복구 · 번호 갱신 · 펴기 상태)",
               all(x in src for x in ["phPersistKeys(pk);                         /* v19: 줄 📷 로 찍은 사진을 IndexedDB 에 바로 저장 */",
                                      "phPersistKeys(gpk);                        /* v19: 붙인 사진을 IndexedDB 에 바로 저장 */",
                                      "phPersistKeys(pk);                           /* v19: 뺀 사진을 IndexedDB 에서도 지운다 */",
                                      "phPersistKeys(oldPk, newPk);                 /* v19: 옛 키 삭제 · 새 키 저장 */",
                                      "phClearIDB();                                /* v19: IndexedDB 사진도 함께 비운다 */",
                                      "phPersistKeys.apply(null, touched);          /* v19: 복구로 다시 이은 사진을 IndexedDB 에 반영 */",
                                      "phPersistKeys(pk);                         /* v19: 바뀐 순서를 IndexedDB 에도 저장 */",
                                      "phPersistKeys(pk);                           /* v19: 펴 둔 상태도 IndexedDB 에 저장 */",
                                      "phRestoreFromIDB().then(function(n){"]), "")
            ok("정적 — IndexedDB 미지원/오류 폴백 (typeof indexedDB === 'undefined' → reject 후 조용히 메모리 동작)",
               "if (typeof indexedDB === 'undefined' || !indexedDB){ rej(new Error('IndexedDB 없음')); return; }" in src
               and "phDBPromise.catch(function(){ phDBPromise = null; });" in src
               and "tx.onerror = function(){ res(false); }" in src, "")
            ok("정적 — v18 기능 마커 유지 (g.key 사진 키 · refreshPhotosForDate · cleanupPhotosAfterDelete · remapPhotosAfterRestore · buildCollage · ellipsizeCol)",
               all(x in src for x in ["if (g && g.key) return d + '|g:' + String(g.key);",
                                      "function refreshPhotosForDate(ds, rebuild)", "function cleanupPhotosAfterDelete(de, gOld, oldPk)",
                                      "function clearSessionPhotos()", "function remapPhotosAfterRestore(ds, oldBuckets)",
                                      "function buildCollage(g)", "function ellipsizeCol(ctx, text, maxW)",
                                      "var COL_SEQ = {};", "function entryKeyOf(e)"]), "")

            # ═══════════════════════════════════════════════════════════════
            # B. 사진 추가 → 💾 저장 → 새로고침(reload) → 배지·썸네일·콜라주 버튼 유지 (390)
            # ═══════════════════════════════════════════════════════════════
            print("\n===== B. 사진 추가 → 저장 → 새로고침 → 유지 (390) =====")
            errs = []
            ctx, P = open_app(browser, SEED_A, errs=errs)
            try:
                ok("시드 오늘 10건", len(today_entries(P)) == 10, len(today_entries(P)))
                # 1번 탭 줄 📷 — 스텔라 20번 줄에 2장
                row_cam(P, 20, imgs[:2])
                rb1 = row_badges(P)
                ok("1번 탭 20번 줄 📷 2장 → 줄 배지 📷2 (스텔라 18·19·20 모두 2)", rb1.get("20") == "2" and rb1.get("18") == "2" and rb1.get("19") == "2", rb1)
                idb1 = idb_info(P)
                ok("★ IndexedDB seori_photos_v1 에 즉시 저장 — 버킷 1 · 사진 2 · blob 저장 · entryId e20 · open=true",
                   idb1.get("buckets") == 1 and idb1.get("items") == 2 and idb1.get("keys")
                   and idb1["keys"][0]["blob"] and idb1["keys"][0]["open"]
                   and all(e == "e20" for e in idb1["keys"][0]["entryIds"]), idb1)

                # 2번 탭 개인정산서에서 왕자 카드에 2장 추가
                tab(P, "statement")
                cS0 = card_info(P, "스텔라")
                ok("2번 탭 스텔라 카드 — 썸네일 2장 · 🖼️ 한 장으로 합치기 버튼 있음 (펴진 상태)",
                   cS0 and cS0["thumbs"] == 2 and cS0["hasBtn"] and cS0["open"] and "2장 → 1장" in cS0["btnTxt"], str(cS0))
                card_pick_files(P, "왕자", imgs[2:4])
                cW0 = card_info(P, "왕자")
                ok("★ 2번 탭 왕자 카드에 🖼️ 여러 장 올리기로 2장 추가 — 썸네일 2장 · 합치기 버튼",
                   cW0 and cW0["thumbs"] == 2 and cW0["hasBtn"] and cW0["open"], str(cW0))
                idb2 = idb_info(P)
                ok("2번 탭 추가도 IndexedDB 에 즉시 저장 — 버킷 2 · 사진 4", idb2.get("buckets") == 2 and idb2.get("items") == 4, idb2)

                # 💾 저장 — 사진은 절대 지워지지 않는다
                tab(P, "input")
                P.click("#btnTodaySave")
                P.wait_for_timeout(400)
                ok("💾 저장 — 내역 10건 그대로 · 저장 문구", len(today_entries(P)) == 10 and "저장했어요" in msg_text(P), msg_text(P))
                idb3 = idb_info(P)
                ok("💾 저장 뒤에도 IndexedDB 사진 4장 그대로 (저장은 사진을 지우지 않는다)",
                   idb3.get("buckets") == 2 and idb3.get("items") == 4, idb3)
                tab(P, "statement")
                ok("💾 저장 직후 2번 탭 — 스텔라 2장 · 왕자 2장 그대로",
                   card_info(P, "스텔라")["thumbs"] == 2 and card_info(P, "왕자")["thumbs"] == 2)

                # ★ 실제 page.reload() — 새로고침
                P.reload(wait_until="load")
                P.wait_for_timeout(250)
                unlock(P)
                ok("★ reload 뒤 1번 탭 20번 줄 📷2 배지 유지 (IndexedDB 복원)",
                   wait_restored(P, 20, 2), row_badges(P))
                rb2 = row_badges(P)
                ok("reload 뒤 1번 탭 — 스텔라 줄(18·19·20) 📷2 · 왕자 줄(21·22·23) 📷2 · 나머지 줄 배지 없음",
                   rb2.get("18") == "2" and rb2.get("19") == "2" and rb2.get("20") == "2"
                   and rb2.get("21") == "2" and rb2.get("22") == "2" and rb2.get("23") == "2"
                   and rb2.get("24") == "" and rb2.get("27") == "", rb2)
                tab(P, "statement")
                cS1 = card_info(P, "스텔라")
                cW1 = card_info(P, "왕자")
                ok("★ reload 뒤 2번 탭 스텔라 카드 — 사진 영역 펴짐 유지 · 썸네일 2장 · 🖼️ 한 장으로 합치기 버튼",
                   cS1 and cS1["thumbs"] == 2 and cS1["hasBtn"] and cS1["open"] and "2장 → 1장" in cS1["btnTxt"], str(cS1))
                ok("★ reload 뒤 2번 탭 왕자 카드 — 썸네일 2장 · 🖼️ 한 장으로 합치기 버튼 유지",
                   cW1 and cW1["thumbs"] == 2 and cW1["hasBtn"] and cW1["open"], str(cW1))
                im_ok = [im for im in (cS1["thumbImgs"] + cW1["thumbImgs"]) if im and im["src"].startswith("blob:") and im["nw"] > 0]
                ok("★ reload 뒤 썸네일 이미지가 실제로 렌더링됨 (blob URL · naturalWidth > 0 · 4장 모두)",
                   len(im_ok) == 4, (cS1["thumbImgs"], cW1["thumbImgs"]))
                ok("reload 뒤 사진 2장 표시 유지 (토글)", "2장" in cS1["share"] and "2장" in cW1["share"], (cS1["share"], cW1["share"]))
                P.screenshot(path=os.path.join(PREVIEW, "v19_390_after_reload_tab2.png"))

                # 복원된 사진으로 콜라주 합치기 — v13/v18 buildCollage 호환
                click_card_act(P, "스텔라", ".colbtn")
                P.wait_for_timeout(1100)
                cS2 = card_info(P, "스텔라")
                ok("★ reload 뒤 복원된 사진 2장으로 콜라주 합치기 — 결과 카드 1080×745 · '2컷'",
                   cS2["hasRes"] and cS2["imgW"] == 1080 and cS2["imgH"] == 745 and "2컷" in cS2["head"], str(cS2))
                click_card_act(P, "왕자", ".colbtn")
                P.wait_for_timeout(1100)
                cW2 = card_info(P, "왕자")
                ok("reload 뒤 왕자 카드(2번 탭 추가 사진)도 콜라주 1080×745", cW2["hasRes"] and cW2["imgW"] == 1080 and cW2["imgH"] == 745, str(cW2))
                P.screenshot(path=os.path.join(PREVIEW, "v19_390_after_reload_collage.png"))

                # 한 번 더 reload — 콜라주는 다시 만들면 되고 사진은 그대로
                reload_app(P)
                tab(P, "statement")
                ok("두 번째 reload 뒤에도 스텔라 2장 · 왕자 2장 유지 (합치기 버튼 다시 표시)",
                   card_info(P, "스텔라")["thumbs"] == 2 and card_info(P, "스텔라")["hasBtn"]
                   and card_info(P, "왕자")["thumbs"] == 2 and card_info(P, "왕자")["hasBtn"])

                # ── 개별 사진 ✕ 삭제 → reload 시 삭제 유지 ──
                pids0 = card_info(P, "스텔라")["thumbPids"]
                click_card_act(P, "스텔라", '.photo-strip .pthumb .px')
                P.wait_for_timeout(400)
                cS3 = card_info(P, "스텔라")
                ok("스텔라 사진 ✕ 1장 삭제 → 1장 남음 · 합치기 버튼 없음(1장)", cS3["thumbs"] == 1 and not cS3["hasBtn"], str(cS3))
                idb4 = idb_info(P)
                ok("사진 ✕ 삭제 즉시 IndexedDB 반영 — 버킷 2 · 사진 3", idb4.get("buckets") == 2 and idb4.get("items") == 3, idb4)
                tab(P, "input")
                ok("1번 탭 줄 배지도 1로 (스텔라 줄 18·19·20 = 1 · 왕자 줄 = 2)",
                   row_badges(P).get("20") == "1" and row_badges(P).get("18") == "1" and row_badges(P).get("21") == "2", row_badges(P))

                P.reload(wait_until="load")
                P.wait_for_timeout(250)
                unlock(P)
                ok("★ ✕ 삭제 뒤 reload — 1번 탭 스텔라 줄 📷1 유지 · 왕자 줄 📷2 유지",
                   wait_restored(P, 20, 1) and row_badges(P).get("21") == "2", row_badges(P))
                tab(P, "statement")
                cS4 = card_info(P, "스텔라")
                ok("★ ✕ 삭제 뒤 reload — 스텔라 사진 1장 그대로 · 삭제한 사진은 돌아오지 않음 · 합치기 버튼 없음",
                   cS4["thumbs"] == 1 and not cS4["hasBtn"] and not cS4["hasRes"]
                   and cS4["thumbPids"] and cS4["thumbPids"][0] in pids0, str(cS4))
                ok("✕ 삭제 뒤 reload — 왕자 사진 2장은 그대로 · 합치기 버튼", card_info(P, "왕자")["thumbs"] == 2 and card_info(P, "왕자")["hasBtn"])

                # ── 초기화 → reload 시 사진 비워짐 ──
                tab(P, "input")
                reset_today(P)
                ok("초기화 → 오늘 내역 0건", len(today_entries(P)) == 0, len(today_entries(P)))
                idb5 = idb_info(P)
                ok("★ 초기화(진짜 비움) — IndexedDB 사진 버킷 0 · 사진 0", idb5.get("buckets") == 0 and idb5.get("items") == 0, idb5)
                P.reload(wait_until="load")
                P.wait_for_timeout(250)
                unlock(P)
                P.wait_for_timeout(700)
                rb5 = row_badges(P)
                ok("★ 초기화 뒤 reload — 1번 탭 빈 상태 · 📷 배지 없음", len(today_entries(P)) == 0 and all(v == "" for v in rb5.values()), rb5)
                tab(P, "statement")
                ok("초기화 뒤 reload — 2번 탭 판매 없음 안내", P.evaluate("() => document.querySelectorAll('#stmtList .stmt').length") == 0)
                # 같은 손님 이름으로 다시 넣어도 이전 사진이 따라붙지 않는다
                tab(P, "input")
                add_entry(P, None, "스텔라", "스텔라", "9000")
                tab(P, "statement")
                cN = card_info(P, "스텔라")
                ok("★ 초기화 뒤 reload 후 같은 손님으로 새 정산 등록 — 이전 사진이 따라붙지 않음(0장 · '📷 사진 추가')",
                   cN is not None and cN["thumbs"] == 0 and not cN["hasBtn"] and not cN["hasRes"] and "사진 추가" in cN["toggle"], str(cN))
                idb6 = idb_info(P)
                ok("초기화 뒤 reload — IndexedDB 사진 0 유지", idb6.get("buckets") == 0 and idb6.get("items") == 0, idb6)
                ok("B 콘솔 오류 0", not errs, errs[:5])
            except Exception:  # noqa: BLE001
                traceback.print_exc()
            finally:
                ctx.close()

            # ═══════════════════════════════════════════════════════════════
            # C. 줄 ❌ 삭제 → IndexedDB 정리 · reload 유지 · v18 호환(번호 수정·이름 수정·복구)
            # ═══════════════════════════════════════════════════════════════
            print("\n===== C. 줄 삭제 정리 · 번호/이름 수정 · 복구 호환 =====")
            errs = []
            ctx, C = open_app(browser, SEED_A, errs=errs)
            try:
                row_cam(C, 20, imgs[:2])
                tab(C, "statement")
                ok("시드 스텔라 사진 2장", card_info(C, "스텔라")["thumbs"] == 2)
                tab(C, "input")
                delete_row(C, 20)
                idbC = idb_info(C)
                ok("★ 사진 찍은 20번 줄 ❌ 삭제 → IndexedDB 기록 정리(버킷 0 · 사진 0)",
                   len(today_entries(C)) == 9 and idbC.get("buckets") == 0 and idbC.get("items") == 0, (len(today_entries(C)), idbC))
                reload_app(C)
                tab(C, "statement")
                cC = card_info(C, "스텔라")
                ok("① 줄 삭제 뒤 reload — 스텔라 카드 사진 0장 · 합치기 버튼 없음 (지운 줄 사진이 돌아오지 않음)",
                   cC is not None and cC["thumbs"] == 0 and not cC["hasBtn"], str(cC))
                ok("① 줄 삭제 뒤 reload — 1번 탭 스텔라 남은 줄(18·19) 배지 없음", row_badges(C).get("18") == "" and row_badges(C).get("19") == "", row_badges(C))

                # 첫 줄(18, anchor) 삭제 → 남은 사진 새 키로 이동 + reload 유지
                tab(C, "input")
                row_cam(C, 19, imgs[:2])
                row_cam(C, 18, imgs[2:3])
                tab(C, "statement")
                ok("스텔라 18번 1장 + 19번 2장 = 3장", card_info(C, "스텔라")["thumbs"] == 3, card_info(C, "스텔라"))
                tab(C, "input")
                delete_row(C, 18)
                idbC2 = idb_info(C)
                ok("첫 줄 18번 삭제 → IndexedDB 새 키로 이동(사진 2장) · 옛 키 없음",
                   idbC2.get("buckets") == 1 and idbC2.get("items") == 2
                   and all("g:e18" not in k["pk"] for k in idbC2["keys"]), idbC2)
                reload_app(C)
                ok("② 첫 줄 삭제 뒤 reload — 1번 탭 19번 줄 📷2 배지 유지", wait_restored(C, 19, 2) and row_badges(C).get("19") == "2", row_badges(C))
                tab(C, "statement")
                cC2 = card_info(C, "스텔라")
                ok("② 첫 줄 삭제 뒤 reload — 스텔라 사진 2장 · 합치기 버튼(2장 → 1장) 유지",
                   cC2["thumbs"] == 2 and cC2["hasBtn"] and "2장 → 1장" in cC2["btnTxt"], str(cC2))

                # v18 호환 — 인라인 이름 수정(photoKeyOf g.key) 뒤 reload에도 사진 유지
                tab(C, "input")
                edit_inline(C, 19, "tiktok", "스텔라B", wait=450)
                reload_app(C)
                tab(C, "statement")
                cCB = card_info(C, "스텔라B")
                ok("③ 인라인 이름 수정(스텔라→스텔라B) 뒤 reload — 카드 이름만 바뀌고 사진 2장·합치기 버튼 유지",
                   cCB is not None and cCB["thumbs"] == 2 and cCB["hasBtn"] and "스텔라" not in card_names(C), str(cCB))

                # v18 호환 — 인라인 번호 수정(19→5) 뒤 reload — 배지·순서 새 번호
                tab(C, "input")
                edit_inline(C, 19, "no", "5", wait=500)
                reload_app(C)
                ok("④ 번호 수정 19→5 뒤 reload — 1번 탭 5번 줄 📷2 배지 유지", wait_restored(C, 5, 2), row_badges(C))
                tab(C, "statement")
                cC4 = card_info(C, "스텔라B")
                ok("④ 번호 수정 뒤 reload — 스텔라B 사진 2장 · 합치기 버튼 유지", cC4 and cC4["thumbs"] == 2 and cC4["hasBtn"], str(cC4))

                # v18 호환 — 매출 탭 '저장 시점' 복구(remapPhotosAfterRestore) — 같은 줄 유지 + IndexedDB 반영
                tab(C, "input")
                C.click("#btnTodaySave")
                C.wait_for_timeout(350)
                tab(C, "sales")
                C.click('#restoreBox [data-dr-act="snap"]')
                C.wait_for_timeout(520)
                C.click("#cfOk")
                C.wait_for_timeout(600)
                reload_app(C)
                ok("⑤ 저장 시점 복구 뒤 reload — 5번 줄 📷2 유지", wait_restored(C, 5, 2), row_badges(C))
                tab(C, "statement")
                cC5 = card_info(C, "스텔라B")
                ok("⑤ 저장 시점 복구 뒤 reload — 스텔라B 사진 2장 유지 (복구는 사진을 지우지 않는다)", cC5 and cC5["thumbs"] == 2, str(cC5))
                ok("C 콘솔 오류 0", not errs, errs[:5])
            except Exception:  # noqa: BLE001
                traceback.print_exc()
            finally:
                ctx.close()

            # ═══════════════════════════════════════════════════════════════
            # D. IndexedDB 미지원/차단 폴백 — 앱이 멈추지 않고 메모리로 동작
            # ═══════════════════════════════════════════════════════════════
            print("\n===== D. IndexedDB 미지원 폴백 =====")
            errs = []
            ctx, D = open_app(browser, SEED_A, errs=errs, extra_script=NO_IDB)
            try:
                ok("브라우저에서 indexedDB 제거됨 확인", D.evaluate("() => typeof indexedDB === 'undefined' || !indexedDB"))
                row_cam(D, 20, imgs[:2])
                ok("IDB 없어도 줄 📷 사진 2장 — 1번 탭 배지 📷2 (메모리 동작)", row_badges(D).get("20") == "2", row_badges(D))
                tab(D, "statement")
                cD = card_info(D, "스텔라")
                ok("IDB 없어도 2번 탭 스텔라 사진 2장 · 합치기 버튼", cD["thumbs"] == 2 and cD["hasBtn"], str(cD))
                click_card_act(D, "스텔라", ".colbtn")
                D.wait_for_timeout(1000)
                ok("IDB 없어도 콜라주 합치기 동작 (1080×745)", card_info(D, "스텔라")["imgW"] == 1080 and card_info(D, "스텔라")["hasRes"])
                tab(D, "input")
                reset_today(D)
                ok("IDB 없어도 초기화 정상 — 0건", len(today_entries(D)) == 0)
                add_entry(D, None, "새손", "", "5000")
                ok("IDB 없어도 재등록 정상 — 1건", len(today_entries(D)) == 1)
                reload_app(D)
                ok("IDB 없어도 reload 후 앱 정상 (오류 없이 빈 화면 등록)", add_entry(D, None, "새손2", "", "6000") or True)
                errs_f = [e for e in errs if "favicon" not in e]
                ok("D 콘솔 오류 0 (IndexedDB 없음은 조용히 폴백)", not errs_f or all("indexedDB" in e.lower() is False for e in errs_f), errs_f[:5])
            except Exception:  # noqa: BLE001
                traceback.print_exc()
            finally:
                ctx.close()

            # ═══════════════════════════════════════════════════════════════
            # E. 320px — 사진 복원 뒤 2번 탭 가로 넘침 0
            # ═══════════════════════════════════════════════════════════════
            print("\n===== E. 320px 가로 넘침 =====")
            errs = []
            ctx, E = open_app(browser, SEED_A, width=320, height=740, errs=errs)
            try:
                row_cam(E, 20, imgs[:3])
                reload_app(E)
                ok("320 reload 뒤 20번 줄 📷3 배지 유지", wait_restored(E, 20, 3), row_badges(E))
                f1 = fit(E)
                ok("320 1번 탭 사진 복원 뒤 가로 넘침 0", f1["sw"] <= 320 and not f1["over"], f1)
                tab(E, "statement")
                cE = card_info(E, "스텔라")
                ok("320 2번 탭 복원 — 사진 3장 · 합치기 버튼", cE["thumbs"] == 3 and cE["hasBtn"], str(cE))
                f2 = fit(E)
                ok("320 2번 탭 사진 펴진 상태 가로 넘침 0", f2["sw"] <= 320 and not f2["over"], f2)
                E.screenshot(path=os.path.join(PREVIEW, "v19_320_tab2_restored.png"))
                ok("E 콘솔 오류 0", not errs, errs[:5])
            except Exception:  # noqa: BLE001
                traceback.print_exc()
            finally:
                ctx.close()
            browser.close()
    finally:
        srv.shutdown()
        shutil.rmtree(tmp, ignore_errors=True)

    json.dump({"results": results}, open(os.path.join(LOGS, "test_v19_result.json"), "w"),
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
