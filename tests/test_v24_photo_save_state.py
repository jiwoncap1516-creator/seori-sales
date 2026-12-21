#!/usr/bin/env python3
"""서리놀이터 정산서 v24 — ⚡ 원클릭전송 사진 전체 순차 저장(당근 방식) · 화면 상태 유지

?mock=1 (클라우드 접속 0 · 검사용 localStorage `seori.aiq.mock.v1` · `seori.aics.mock.v1`).

  A. 정적 — v24 표기 · sw 캐시 seori-sales-v24 · 시분초 타임스탬프(_HHMMSS·같은 초 -2,-3) ·
     650ms 순차 다운로드 · 60초 blob 유지 · ui_state.v1 의 phOpen·stmtSel·cjSel · 스크롤 보호 · pageshow
  B. 390px ⚡ 원클릭전송(사진 2장 · 합본 콜라주를 미리 만들어 둔 상태) —
       콜라주 1장이 아니라 첨부 사진 2장을 각각 650ms 간격으로 순차 다운로드
       · 파일명 `정산서_마미_1_HHMMSS.jpg` / `정산서_마미_2_HHMMSS.jpg` (같은 시분초 · 원본과 동일 바이트)
       · 글 복사 → 사진 저장 → window.open(BIZ_URL) 순서 · 안내 토스트
  C. 390px ⚡ 원클릭전송(사진 1장) — 타임스탬프 파일명 `정산서_스텔라_HHMMSS.png` (원본과 동일 바이트)
       · 고정 시각(23:59:59)으로 연속 3번 누르면 `_235959.png`, `_235959-2.png`, `_235959-3.png`
       · 팝업 차단(null) 시 링크 토스트
  D. 화면 상태 저장 — 사진 박스 펼침(PH_OPEN) · 상태 필터(stmtAiFilter) · 체크한 손님(stmtSel) ·
       스크롤(scroll.statement) 이 seori.ui_state.v1 에 저장 · oneClickSend 클릭 직전 즉시 저장
  E. 페이지 재진입 — visibilitychange(hidden/visible) · pageshow(persisted) · 실시간 재렌더와 같은
       renderStatement 뒤에도 스크롤 · 펼친 사진 · 필터 · 체크 상태 유지
  F. reload 뒤 — 활성 탭 · 날짜 · 상태 필터 · 체크(필터에 가려진 손님 포함 저장) · 펼친 사진 박스 ·
       스크롤 위치 그대로 (IndexedDB 사진 복원 뒤에도)
  G. 3번 탭 체크 선택(cjSel) 저장 · reload 유지 · 320px 넘침/오류 0

실행:
  LD_LIBRARY_PATH=/workspace/.pwlibs/root/usr/lib/x86_64-linux-gnu:/workspace/.pwlibs/root/usr/lib \\
    python3 tests/test_v24_photo_save_state.py
"""
import datetime
import http.server
import json
import os
import random
import re
import threading
import time

from PIL import Image, ImageDraw
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PREVIEW = os.path.join(ROOT, "_test", "v24")
LOGS = os.path.join(ROOT, "tests", "logs")
PORT = 8882
BASE = f"http://127.0.0.1:{PORT}"
URL = BASE + "/index.html?mock=1"
TMP = os.path.join(ROOT, "_test", "v24_tmp")
results = []
BIZ = "https://business.kakao.com/space/10180313/channel/_rxlxaxln/chats"


def ok(name, cond, detail=""):
    results.append((name, bool(cond), "" if cond else str(detail)[:1500]))
    print(("PASS " if cond else "FAIL ") + name + (("  — " + str(detail)[:600]) if detail and not cond else ""))


class Quiet(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **k):
        super().__init__(*a, directory=ROOT, **k)

    def log_message(self, *a):
        pass


def serve():
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", PORT), Quiet)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


SEED = r"""
(function(){
  try { if (sessionStorage.getItem('__seori_seeded_v24')) return; sessionStorage.setItem('__seori_seeded_v24', '1'); } catch (e) {}
  try { localStorage.clear(); } catch (e) {}
  function p2(n){ return (n < 10 ? '0' : '') + n; }
  var d = new Date();
  var TODAY = d.getFullYear() + '-' + p2(d.getMonth() + 1) + '-' + p2(d.getDate());
  function ent(id, no, tk, kk, price, hhmm){
    localStorage.setItem('seori.entry.v1.' + id, JSON.stringify({
      id: id, no: no, date: TODAY, tiktok: tk, kakao: kk, price: price,
      ts: TODAY + 'T' + hhmm + ':00', updatedAt: Date.now()
    }));
  }
  ent('e1', 1, '마미', '', 15000, '01:00');
  ent('e28', 28, '마미', '', 4000, '01:05');
  ent('e2', 2, '스텔라', '스텔라', 8000, '01:10');
  ent('e3', 3, '왕자', '공주', 12000, '01:15');
  var names = ['손님4','손님5','손님6','손님7','손님8','손님9','손님10','손님11','손님12','손님13','손님14'];
  names.forEach(function(nm, i){
    var no = i + 4;
    ent('e' + no, no, nm, '', 5000 + no * 500, '02:' + p2(no));
  });
  localStorage.setItem('seori.dayclose.v1.recs', '[]');
  localStorage.setItem('seori.dayclose.v1.recsUp', '1000');

  /* 🤖 AI대행발송 검사용 큐 — 마미·왕자·손님5 requested · 스텔라 sent · 손님4 failed */
  function q(key, name, status, reason){
    return { key: key, date: TODAY, name: name, tiktok: name, kakao: '', text: '', total: 10000,
             subtotal: 10000, shipFee: 4000, count: 1, photoCount: 0, status: status,
             requestedAt: Date.now() - 60000, updatedAt: Date.now(),
             failReason: reason || '', failedAt: status === 'failed' ? Date.now() - 30000 : 0,
             sentAt: status === 'sent' ? Date.now() - 20000 : 0 };
  }
  var qs = [
    q(TODAY + '|g:e1', '마미', 'requested'),
    q(TODAY + '|g:e2', '스텔라', 'sent'),
    q(TODAY + '|g:e3', '왕자', 'requested'),
    q(TODAY + '|g:e4', '손님4', 'failed', '대화방 없음'),
    q(TODAY + '|g:e5', '손님5', 'requested')
  ];
  localStorage.setItem('seori.aiq.mock.v1', JSON.stringify(qs));

  /* 🤖 AI CS·발송요청 검사용 문서 — 3번 탭 AI 카드 2명(마미·스텔라) */
  var board = {
    date: TODAY, since: '17:00', updatedAt: Date.now(),
    customers: [
      { name: '마미', tiktok: '마미', status: 'ship', subs: [], note: '바로배송 요청' },
      { name: '스텔라', tiktok: '스텔라', kakao: '스텔라', status: 'pay', subs: [], note: '"입완"' }
    ],
    cs: { ship: [{ name: '마미', msg: '바로배송', time: '18:10' }], pay: [], combine: [], nego: [], cancel: [] }
  };
  localStorage.setItem('seori.aics.mock.v1', JSON.stringify(board));
})();
"""


def make_images():
    os.makedirs(TMP, exist_ok=True)
    paths = {}
    for name, base in (("big_a.jpg", (210, 120, 60)), ("big_b.jpg", (60, 130, 190))):
        p = os.path.join(TMP, name)
        im = Image.new("RGB", (1600, 1200), base)
        dr = ImageDraw.Draw(im)
        rnd = random.Random(42 if name == "big_a.jpg" else 77)
        for i in range(45):
            x = rnd.randint(0, 1500); y = rnd.randint(0, 1100)
            r = rnd.randint(60, 240)
            c = (rnd.randint(0, 255), rnd.randint(0, 255), rnd.randint(0, 255))
            dr.ellipse([x, y, x + r, y + r], fill=c)
        for i in range(0, 1600, 120):
            dr.line([(i, 0), (1600 - i, 1200)], fill=(rnd.randint(0, 255), 200, 120), width=5)
        im.save(p, "JPEG", quality=88)
        paths[name] = p
    p = os.path.join(TMP, "small.png")
    Image.new("RGB", (240, 180), (90, 190, 120)).save(p, "PNG")
    paths["small.png"] = p
    return paths


def unlock(page, pin="1515"):
    page.wait_for_timeout(300)
    if page.evaluate("() => !document.querySelector('#pinGate') || document.querySelector('#pinGate').hidden"):
        return
    for d in pin:
        page.click(f'#keypad .key[data-k="{d}"]')
    page.click("#pinOk")
    page.wait_for_function("() => document.querySelector('#pinGate').hidden", timeout=6000)
    page.wait_for_timeout(300)


def tab(page, name, wait=600):
    page.click(f".tabbar .tb[data-tab='{name}']")
    page.wait_for_timeout(wait)


def card(page, name):
    return page.evaluate(r"""(name) => {
      const t = (el) => el ? el.textContent.replace(/\s+/g, ' ').trim() : '';
      const c = Array.from(document.querySelectorAll('#stmtList .stmt')).find(x => x.querySelector('.cust-name').textContent.trim() === name);
      if (!c) return null;
      const body = c.querySelector('.photo-body');
      return {
        name, key: c.getAttribute('data-key'),
        thumbs: c.querySelectorAll('.photo-strip .pthumb').length,
        toggle: t(c.querySelector('.photo-toggle')),
        bodyHidden: body ? body.hidden : null,
        checked: !!(c.querySelector('.stmtck') && c.querySelector('.stmtck').checked),
        hasColRes: !!c.querySelector('.colres'),
        hasColBtn: !!c.querySelector('.colbtn')
      };
    }""", name)


def card_pick(page, name, files, wait=1200):
    page.evaluate(r"""(name) => {
      const c = Array.from(document.querySelectorAll('#stmtList .stmt')).find(x => x.querySelector('.cust-name').textContent.trim() === name);
      if (!c) throw new Error('no card ' + name);
      const body = c.querySelector('.photo-body');
      if (body && body.hidden) c.querySelector('.photo-toggle').click();
    }""", name)
    page.wait_for_timeout(250)
    with page.expect_file_chooser() as fc:
        page.evaluate(r"""(name) => {
          const c = Array.from(document.querySelectorAll('#stmtList .stmt')).find(x => x.querySelector('.cust-name').textContent.trim() === name);
          c.querySelector('[data-act="photo-pick"]').click();
        }""", name)
    fc.value.set_files(files)
    page.wait_for_timeout(wait)


def js_click_card(page, name, sel):
    return page.evaluate(r"""([name, sel]) => {
      const c = Array.from(document.querySelectorAll('#stmtList .stmt')).find(x => x.querySelector('.cust-name').textContent.trim() === name);
      if (!c) throw new Error('no card ' + name);
      const b = c.querySelector(sel);
      if (!b) throw new Error('no ' + sel);
      b.click();
      return true;
    }""", [name, sel])


def toast_text(page):
    return page.evaluate("() => { const el = document.querySelector('#toast'); return el ? el.textContent : ''; }")


def saved_ui(page):
    return page.evaluate("() => { try { return JSON.parse(localStorage.getItem('seori.ui_state.v1') || 'null'); } catch (e) { return null; } }")


def visible_card_names(page):
    return page.evaluate("() => [...document.querySelectorAll('#stmtList .stmt .cust-name')].map(e => e.textContent.trim())")


def measure_sendrow(page):
    return page.evaluate(r"""() => {
      const out = [];
      document.querySelectorAll('#stmtList .sendrow').forEach(row => {
        const card = row.closest('.stmt');
        const name = card && card.querySelector('.cust-name') ? card.querySelector('.cust-name').textContent.trim() : '';
        const bs = [...row.querySelectorAll('button')].map(b => {
          const cs = getComputedStyle(b), r = b.getBoundingClientRect();
          const pad = parseFloat(cs.paddingLeft) + parseFloat(cs.paddingRight);
          const contentW = b.clientWidth - pad;
          const range = document.createRange(); range.selectNodeContents(b);
          const tw = range.getBoundingClientRect().width;
          return { act: b.getAttribute('data-act'), text: b.textContent.trim(), x: Math.round(r.x), y: Math.round(r.y),
                   w: Math.round(r.width), h: Math.round(r.height), contentW: Math.round(contentW), textW: Math.round(tw),
                   fontSize: cs.fontSize, whiteSpace: cs.whiteSpace, fits: tw <= contentW + 0.6,
                   sw: b.scrollWidth, cw: b.clientWidth };
        });
        const r = row.getBoundingClientRect();
        out.push({ name, buttons: bs, rowW: Math.round(r.width), rowRight: Math.round(r.right),
                   sw: row.scrollWidth, cw: row.clientWidth });
      });
      const de = document.documentElement;
      const over = [];
      document.querySelectorAll('body *').forEach(el => {
        const r = el.getBoundingClientRect();
        if (r.width === 0 || r.height === 0) return;
        if (getComputedStyle(el).visibility === 'hidden') return;
        if (r.right > window.innerWidth + 1.5 && !el.closest('.tabbar') && !el.closest('.photo-strip')) over.push((el.id ? '#' + el.id : el.className || el.tagName) + ':' + Math.round(r.right));
      });
      return { rows: out, sw: de.scrollWidth, iw: window.innerWidth, over: over.slice(0, 6) };
    }""")


def set_visibility(page, state):
    page.evaluate(r"""(state) => {
      try {
        Object.defineProperty(document, 'visibilityState', { value: state, configurable: true });
        Object.defineProperty(document, 'hidden', { value: state === 'hidden', configurable: true });
      } catch (e) {}
      document.dispatchEvent(new Event('visibilitychange'));
    }""", state)


def wait_for(page, fn, timeout=5.0, step_ms=50):
    end = time.time() + timeout
    while time.time() < end:
        try:
            v = fn()
            if v:
                return v
        except Exception:
            pass
        page.wait_for_timeout(step_ms)
    return None


def open_app(browser, width=390, height=844, errs=None):
    ctx = browser.new_context(viewport={"width": width, "height": height}, device_scale_factor=2,
                              locale="ko-KR", timezone_id="Asia/Seoul", service_workers="block",
                              permissions=["clipboard-read", "clipboard-write"], accept_downloads=True)
    ctx.add_init_script(SEED)
    page = ctx.new_page()
    if errs is not None:
        page.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
    page.goto(URL, wait_until="load")
    unlock(page)
    return ctx, page


def main():
    os.makedirs(PREVIEW, exist_ok=True)
    os.makedirs(LOGS, exist_ok=True)
    os.makedirs(TMP, exist_ok=True)
    imgs = make_images()
    sw = open(os.path.join(ROOT, "sw.js"), encoding="utf-8").read()
    src = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()

    # ── A. 정적 ───────────────────────────────────────────────
    ok("정적 — index.html v29 표기 (data-ver · meta app-version · 주석)",
       'data-ver="v29"' in src and '<meta name="app-version" content="v29">' in src and "서리놀이터 정산서 v29" in src)
    ok("정적 — sw.js 캐시 seori-sales-v29 · 옛 캐시 없음 · v14 아이콘 ASSETS 유지",
       "const CACHE = 'seori-sales-v29';" in sw and all(f"seori-sales-v{n}" not in sw for n in (28, 27, 26, 25, 24, 23, 22, 21, 20, 19, 18, 17, 16, 15, 14))
       and all(f"'./{f}?v=14'" in sw for f in ["manifest.webmanifest", "icon-192.png", "icon-512.png", "icon-512-maskable.png", "icon-180.png"]))
    ok("정적 — 원클릭전송 당근 구조 (시분초 타임스탬프 · 같은 초 -2,-3 · 650ms 순차 · blob 60초 유지)",
       all(x in src for x in ["function dlTimeStamp()", "DL_STAMP_SEQ += 1", "function dlStampFileName(", "function downloadJobsSeq(",
                              "setTimeout(step, 650)", "}, 60000);", "function oneClickJobsOf(", "ONE_CLICK_BUSY"]))
    ok("정적 — 원클릭전송은 콜라주 1장이 아니라 첨부 사진 전체를 개별 저장 · 1장도 타임스탬프 적용",
       "oneClickSend(g, btn)" in src and "oneClickJobsOf(g, list)" in src
       and "buildCollage" not in src[src.index("function oneClickSend(g, btn)"):src.index("var stmtQuery", src.index("function oneClickSend(g, btn)"))])
    ok("정적 — 2번 탭 카드에서 콜라주 UI 제거 (collageBtnHtml · collageResultHtml 미표시) · 첨부 UI만 유지",
       "+ collageBtnHtml(g, n)" not in src and "+ collageResultHtml(g)" not in src
       and all(x in src for x in ['data-act="photo-cam"', 'data-act="photo-pick"', 'data-act="photo-add"', 'class="px" data-act="photo-del"',
                                  "📸 연속 찍기", "🖼️ 여러 장 올리기"]))
    ok("정적 — 카드 하단 1줄 3칸 (원클릭전송 | ⬇️ 사진만 다운로드 | AI대행발송) · 48px 가운데 칸 · photoDownloadOnly",
       ".sendrow{display:grid;grid-template-columns:minmax(0,1fr) 48px minmax(0,1fr);gap:6px;".replace(" ", "") in src.replace(" ", "")
       and 'data-act="photo-download"' in src and 'aria-label="첨부 사진만 다운로드"' in src
       and "function photoDownloadOnly(g, btn)" in src and "첨부된 사진이 없어요" in src)
    ok("정적 — seori.ui_state.v1 확장 (phOpen · stmtSel · cjSel · 즉시 저장 uiSaveNowWithScroll · 스크롤 보호 · pageshow)",
       all(x in src for x in ["phOpen: uiTrueKeys(PH_OPEN)", "stmtSel: uiTrueKeys(stmtSel)", "cjSel: uiTrueKeys(cjSel)",
                              "function uiApplySavedSelections(", "function uiSaveNowWithScroll(", "function uiKeepScrollStart(",
                              "function uiKeepScrollEnd(", "window.addEventListener('pageshow'", "ev.persisted", "uiRestoreViewAfterReturn("]))
    ok("정적 — oneClickSend 첫 줄에서 UI 상태(scrollY 포함) 즉시 저장 호출",
       src.index("uiSaveNowWithScroll();", src.index("function oneClickSend(g, btn)")) < src.index("var dateStr =", src.index("function oneClickSend(g, btn)")))

    srv = serve()
    errs = []
    with sync_playwright() as p:
        b = p.chromium.launch(args=["--no-sandbox"])

        # ── B. 390px — 원클릭전송(사진 2장 · 콜라주 캐시 있음) ─────────────
        print("\n===== B. 390px — ⚡ 원클릭전송 사진 2장 순차 저장 =====")
        ctx, page = open_app(b, 390, 844, errs)
        downloads = []
        page.on("download", lambda d: downloads.append((time.time(), d)))
        tab(page, "statement", 700)
        ok("390 — 2번 탭 카드 14명 (마미 · 스텔라 · 왕자 · 손님4~14)", len(visible_card_names(page)) == 14, visible_card_names(page))

        # 마미 사진 2장 추가 — v24: 콜라주 버튼·합본 미리보기는 2번 탭 카드에 표시되지 않는다
        card_pick(page, "마미", [imgs["big_a.jpg"], imgs["big_b.jpg"]], wait=1400)
        c_m = card(page, "마미")
        ok("마미 사진 2장 붙임 — 썸네일 2 · 사진 박스 펼침 · 🔄 콜라주 버튼/합본 미리보기 없음 (단순 사진 첨부 UI만)",
           c_m and c_m["thumbs"] == 2 and c_m["bodyHidden"] is False and not c_m["hasColBtn"] and not c_m["hasColRes"], c_m)
        simple_ui = page.evaluate(r"""() => {
          const c = Array.from(document.querySelectorAll('#stmtList .stmt')).find(x => x.querySelector('.cust-name').textContent.trim() === '마미');
          const body = c.querySelector('.photo-body');
          return {
            colbtn: !!document.querySelector('#stmtList .colbtn'),
            colres: !!document.querySelector('#stmtList .colres'),
            btns: [...body.querySelectorAll('.photo-btns .pbtn')].map(b => b.textContent.trim()),
            padd: !!(body.querySelector('.padd')),
            px: body.querySelectorAll('.photo-strip .pthumb .px').length,
            thumbs: body.querySelectorAll('.photo-strip .pthumb').length
          };
        }""")
        ok("2번 탭 사진 영역 — 📸 연속 찍기 · 🖼️ 여러 장 올리기 · ＋추가 · 썸네일 ✕ 2개만 있고 콜라주 UI 0",
           simple_ui["colbtn"] is False and simple_ui["colres"] is False
           and simple_ui["btns"] == ["📸 연속 찍기", "🖼️ 여러 장 올리기"] and simple_ui["padd"] and simple_ui["px"] == 2 and simple_ui["thumbs"] == 2,
           simple_ui)

        # 스텔라 사진 1장 추가 후 사진 박스 접기
        card_pick(page, "스텔라", [imgs["small.png"]], wait=1200)
        c_s = card(page, "스텔라")
        ok("스텔라 사진 1장 붙임 — 펼침 상태", c_s and c_s["thumbs"] == 1 and c_s["bodyHidden"] is False, c_s)
        js_click_card(page, "스텔라", ".photo-toggle")
        page.wait_for_timeout(350)
        c_s2 = card(page, "스텔라")
        ok("스텔라 사진 박스 접기 — body hidden · 마미는 펼침 유지", c_s2 and c_s2["bodyHidden"] is True and card(page, "마미")["bodyHidden"] is False, c_s2)

        # 체크 선택 → 필터 변경 → 추가 체크
        page.evaluate(r"""() => {
          document.querySelectorAll('#stmtList .stmt').forEach(c => {
            const n = c.querySelector('.cust-name').textContent.trim();
            if (n === '마미' || n === '스텔라') c.querySelector('.stmtck').click();
          });
        }""")
        page.wait_for_timeout(300)
        st_ui = saved_ui(page)
        ok("체크 2명(마미 · 스텔라) → localStorage stmtSel 에 e1 · e2 저장 · 🤖 선택 AI대행발송 (2명)",
           st_ui and sorted(st_ui.get("stmtSel") or []) == ["e1", "e2"]
           and "2명" in page.evaluate("() => document.querySelector('#stmtBulkAi').textContent"), (st_ui and st_ui.get("stmtSel"),))
        page.evaluate("() => document.querySelector('#stmtFilter .v23fchip[data-aifilter=\"requested\"]').click()")
        page.wait_for_timeout(400)
        ok("필터 ⏳ 대기 전환 — 카드 3명(마미 · 왕자 · 손님5) · 필터에 가려진 스텔라 선택 유지",
           sorted(visible_card_names(page)) == ["마미", "손님5", "왕자"]
           and sorted((saved_ui(page) or {}).get("stmtSel") or []) == ["e1", "e2"], (visible_card_names(page), saved_ui(page)))
        # 보이는 왕자 체크
        page.evaluate(r"""() => {
          const c = Array.from(document.querySelectorAll('#stmtList .stmt')).find(x => x.querySelector('.cust-name').textContent.trim() === '왕자');
          c.querySelector('.stmtck').click();
        }""")
        page.wait_for_timeout(300)
        ok("보이는 왕자 체크 → stmtSel e1 · e2 · e3 · 마미·왕자 체크박스 checked",
           sorted((saved_ui(page) or {}).get("stmtSel") or []) == ["e1", "e2", "e3"]
           and card(page, "마미")["checked"] and card(page, "왕자")["checked"], saved_ui(page))

        # 스크롤 → oneClick 직전 즉시 저장 확인
        page.evaluate("() => window.scrollTo(0, 500)")
        page.wait_for_timeout(350)
        y_before = page.evaluate("() => Math.round(window.scrollY)")
        ok("스크롤 500 도달", abs(y_before - 500) <= 2, y_before)

        page.evaluate(r"""() => {
          window.__opens = [];
          window.open = function(u, t, f){ window.__opens.push([u, t, f]); return {}; };
        }""")
        downloads.clear()
        snap_now = page.evaluate(r"""() => {
          const c = Array.from(document.querySelectorAll('#stmtList .stmt')).find(x => x.querySelector('.cust-name').textContent.trim() === '마미');
          const y = Math.round(window.scrollY);
          c.querySelector('[data-act="oneclick-send"]').click();
          return { y: y, st: JSON.parse(localStorage.getItem('seori.ui_state.v1') || 'null') };
        }""")
        st_now = snap_now["st"] or {}
        pk_mami = page.evaluate(r"""() => { const c = Array.from(document.querySelectorAll('#stmtList .stmt')).find(x => x.querySelector('.cust-name').textContent.trim() === '마미'); return c ? c.getAttribute('data-key') : ''; }""")
        # photoKey = TODAY|g:e1
        today = page.evaluate("() => document.querySelector('#stmtDate').value")
        pk_expect = today + "|g:e1"
        ok("★ oneClickSend 클릭 직전 즉시 저장 — scroll.statement · phOpen(마미 펼침) · stmtAiFilter=requested · stmtSel e1·e2·e3",
           abs(snap_now["y"] - y_before) <= 2 and st_now.get("scroll", {}).get("statement") == snap_now["y"]
           and pk_expect in (st_now.get("phOpen") or [])
           and st_now.get("stmtAiFilter") == "requested"
           and sorted(st_now.get("stmtSel") or []) == ["e1", "e2", "e3"],
           (snap_now, pk_expect))

        # 2장 순차 다운로드 대기 (650ms 간격)
        wait_for(page, lambda: len(downloads) >= 2, timeout=5.0)
        ok("★ 사진 2장이 각각 다운로드됨 (콜라주 1장 아님 · 2번 탭 카드에 콜라주 UI 없음)", len(downloads) == 2, [d.suggested_filename for _, d in downloads])
        if len(downloads) >= 2:
            (t1, d1), (t2, d2) = downloads[0], downloads[1]
            names = [d1.suggested_filename, d2.suggested_filename]
            ok("파일명 — 정산서_마미_1_HHMMSS.jpg · 정산서_마미_2_HHMMSS.jpg (같은 시분초 · 확장자 유지)",
               all(re.match(r"^정산서_마미_[12]_\d{6}\.jpg$", n) for n in names)
               and names[0].split("_")[-1] == names[1].split("_")[-1], names)
            ok("650ms 간격 — 두 번째 다운로드가 첫 번째보다 약 650ms 뒤 (≥ 0.55초)", (t2 - t1) >= 0.55, round(t2 - t1, 3))
            p1 = os.path.join(TMP, "v24_dl_1.jpg"); p2 = os.path.join(TMP, "v24_dl_2.jpg")
            d1.save_as(p1); d2.save_as(p2)
            b1 = open(p1, "rb").read(); b2 = open(p2, "rb").read()
            orig = {open(imgs["big_a.jpg"], "rb").read(), open(imgs["big_b.jpg"], "rb").read()}
            ok("다운로드 파일 내용 — 첨부한 원본 사진 2장과 동일 (JPEG 매직 FF D8)", {b1, b2} == orig and b1[:2] == b"\xff\xd8" and b2[:2] == b"\xff\xd8",
               (len(b1), len(b2), len(orig)))
        wait_for(page, lambda: len(page.evaluate("() => window.__opens || []")) >= 1, timeout=3.0)
        clip = page.evaluate("() => navigator.clipboard.readText()")
        opens = page.evaluate("() => window.__opens")
        page.wait_for_timeout(150)
        ok("원클릭(사진 2장) — 글 복사 + 비즈파트너 새 탭 1회 + 안내 토스트 '사진 2장 저장 완료'",
           "[마미 정산서]" in clip and "· 1번  15,000원" in clip and "· 28번  4,000원" in clip
           and opens == [[BIZ, "_blank", "noopener"]]
           and "📋 글 복사 + 사진 2장 저장 완료! 비즈파트너 채팅방에 붙여넣기 하세요" in toast_text(page),
           (clip[:50], opens, toast_text(page)))

        # ── E. 재진입 · 재렌더 보호 ─────────────────────────────────
        print("\n===== E. visibilitychange · pageshow · 재렌더 보호 =====")
        y_now = page.evaluate("() => Math.round(window.scrollY)")
        ok("원클릭전송 뒤에도 보던 스크롤 위치 그대로 (500)", abs(y_now - y_before) <= 2, y_now)
        set_visibility(page, "hidden")
        page.wait_for_timeout(200)
        set_visibility(page, "visible")
        page.wait_for_timeout(350)
        ok("visibilitychange(hidden→visible) 뒤 — 스크롤 500 · 필터 requested · 마미 사진 펼침 · 체크 유지",
           abs(page.evaluate("() => Math.round(window.scrollY)") - y_before) <= 2
           and page.evaluate("() => document.querySelector('#stmtFilter .v23fchip[data-aifilter=\"requested\"]').classList.contains('on')")
           and card(page, "마미")["bodyHidden"] is False and card(page, "마미")["checked"] and card(page, "왕자")["checked"],
           (page.evaluate("() => window.scrollY"), card(page, "마미"), card(page, "왕자")))
        page.evaluate("() => window.dispatchEvent(new PageTransitionEvent('pageshow', { persisted: true }))")
        page.wait_for_timeout(400)
        ok("pageshow(persisted=true) 뒤 — 스크롤 500 · 필터 requested · 마미 사진 펼침 · 체크 유지",
           abs(page.evaluate("() => Math.round(window.scrollY)") - y_before) <= 2
           and page.evaluate("() => document.querySelector('#stmtFilter .v23fchip[data-aifilter=\"requested\"]').classList.contains('on')")
           and card(page, "마미")["bodyHidden"] is False and card(page, "마미")["checked"] and card(page, "왕자")["checked"],
           (page.evaluate("() => window.scrollY"), card(page, "마미"), card(page, "왕자")))
        # 실시간 스냅샷 재렌더와 같은 renderStatement 경로 (활성 필터 칩을 다시 눌러 전체 재렌더)
        y_pre = page.evaluate("() => Math.round(window.scrollY)")
        page.evaluate("() => document.querySelector('#stmtFilter .v23fchip[data-aifilter=\"requested\"]').click()")
        page.wait_for_timeout(450)
        ok("★ 실시간 재렌더(renderStatement) 뒤 — 스크롤 500 유지 · 펼친 사진 · 필터 · 체크 그대로 (맨 위로 안 튐)",
           abs(page.evaluate("() => Math.round(window.scrollY)") - y_pre) <= 2
           and page.evaluate("() => document.querySelector('#stmtFilter .v23fchip[data-aifilter=\"requested\"]').classList.contains('on')")
           and card(page, "마미")["bodyHidden"] is False and card(page, "마미")["checked"] and card(page, "왕자")["checked"]
           and sorted(visible_card_names(page)) == ["마미", "손님5", "왕자"],
           (y_pre, page.evaluate("() => window.scrollY"), card(page, "마미"), card(page, "왕자"), visible_card_names(page)))

        # ── F. reload 복원 ───────────────────────────────────────────
        print("\n===== F. reload 복원 — 탭 · 필터 · 체크 · 펼친 사진 · 스크롤 =====")
        y_saved = page.evaluate("() => Math.round(window.scrollY)")
        page.reload(wait_until="load")
        page.wait_for_timeout(500)
        unlock(page)
        page.wait_for_timeout(1400)
        ok("★ reload 뒤 — 2번 탭 활성 · 필터 requested 그대로 (칩 on · 카드 3명)",
           page.evaluate("() => !document.querySelector('#tab-statement').hidden")
           and page.evaluate("() => document.querySelector('#stmtFilter .v23fchip[data-aifilter=\"requested\"]').classList.contains('on')")
           and sorted(visible_card_names(page)) == ["마미", "손님5", "왕자"],
           (visible_card_names(page), page.evaluate("() => document.querySelector('#tab-statement').hidden")))
        c_mr = card(page, "마미"); c_wr = card(page, "왕자")
        ok("★ reload 뒤 — 마미 사진 2장 · 사진 박스 펼침 유지 (PH_OPEN localStorage 복원) · 스텔라 박스는 접힘",
           c_mr and c_mr["thumbs"] == 2 and c_mr["bodyHidden"] is False and card(page, "스텔라") is None,
           c_mr)
        ok("★ reload 뒤 — 체크 선택 유지 (마미 · 왕자 checked · 저장본 stmtSel e1·e2·e3 · 필터에 가려진 스텔라 선택 보존)",
           c_mr and c_mr["checked"] and c_wr and c_wr["checked"]
           and sorted((saved_ui(page) or {}).get("stmtSel") or []) == ["e1", "e2", "e3"],
           (c_mr, c_wr, saved_ui(page)))
        page.wait_for_timeout(400)
        y_after = page.evaluate("() => Math.round(window.scrollY)")
        ok("★ reload 뒤 — 스크롤 위치 그대로 (저장 " + str(y_saved) + " → 복원 " + str(y_after) + ")",
           abs(y_after - y_saved) <= 3, (y_saved, y_after))
        page.screenshot(path=os.path.join(PREVIEW, "v24_390_tab2_restored.png"))
        print("SHOT", os.path.join(PREVIEW, "v24_390_tab2_restored.png"))

        # ── G. 3번 탭 cjSel 저장·복원 ───────────────────────────────
        print("\n===== G. 3번 탭 체크 선택(cjSel) 저장 · reload =====")
        tab(page, "customers", 900)
        ck_before = page.evaluate("() => document.querySelectorAll('#custList .cust .ckin').length")
        page.evaluate(r"""() => {
          document.querySelectorAll('#custList .cust .ckin').forEach(inp => inp.click());
        }""")
        page.wait_for_timeout(350)
        cj_state = page.evaluate(r"""() => ({
          checked: [...document.querySelectorAll('#custList .cust')].filter(c => c.querySelector('.ckin') && c.querySelector('.ckin').checked).map(c => c.querySelector('.cust-name').textContent.trim()),
          keepDisabled: document.querySelector('#cjSelKeep').disabled,
          saved: (() => { try { return JSON.parse(localStorage.getItem('seori.ui_state.v1') || 'null'); } catch (e) { return null; } })()
        })""")
        ok("3번 탭 AI 카드 체크 2명(마미 · 스텔라) → seori.ui_state.v1.cjSel 저장 · 💾 선택 보관 활성",
           ck_before == 2 and sorted(cj_state["checked"]) == ["마미", "스텔라"] and cj_state["keepDisabled"] is False
           and sorted(cj_state["saved"].get("cjSel") or []) == ["e1", "e2"], cj_state)
        page.reload(wait_until="load")
        page.wait_for_timeout(500)
        unlock(page)
        page.wait_for_timeout(900)
        cj_after = page.evaluate(r"""() => ({
          tabOk: !document.querySelector('#tab-customers').hidden,
          checked: [...document.querySelectorAll('#custList .cust')].filter(c => c.querySelector('.ckin') && c.querySelector('.ckin').checked).map(c => c.querySelector('.cust-name').textContent.trim()),
          keepDisabled: document.querySelector('#cjSelKeep').disabled
        })""")
        ok("★ reload 뒤 — 3번 탭 · 체크 2명(마미 · 스텔라) 그대로 (cjSel 복원) · 💾 선택 보관 활성",
           cj_after["tabOk"] and sorted(cj_after["checked"]) == ["마미", "스텔라"] and cj_after["keepDisabled"] is False, cj_after)
        ok("390 콘솔/페이지 오류 0", not [e for e in errs if "favicon" not in e], errs[:5])
        ctx.close()

        # ── H. ⬇️ 가운데 작은 버튼(사진만 다운로드) + 3칸 레이아웃 390/320 ──
        print("\n===== H. ⬇️ 사진만 다운로드 · 1줄 3칸 레이아웃 390/320 =====")
        errs_h = []
        ctxH, pageH = open_app(b, 390, 844, errs_h)
        dlH = []
        pageH.on("download", lambda d: dlH.append((time.time(), d)))
        tab(pageH, "statement", 700)
        pageH.evaluate(r"""() => {
          window.__opens = [];
          window.open = function(u, t, f){ window.__opens.push([u, t, f]); return {}; };
        }""")
        # 1) 사진 0장 — '첨부된 사진이 없어요' 안내만 · 복사/새 탭/다운로드 없음
        pageH.evaluate("() => navigator.clipboard.writeText('SENTINEL_V24')")
        pageH.wait_for_timeout(120)
        dlH.clear()
        js_click_card(pageH, "손님14", '[data-act="photo-download"]')
        pageH.wait_for_timeout(350)
        ok("⬇️(사진 0장) — 토스트 '첨부된 사진이 없어요' · 글 복사 없음 · 비즈파트너 열기 0 · 다운로드 0",
           "첨부된 사진이 없어요" in toast_text(pageH)
           and pageH.evaluate("() => navigator.clipboard.readText()") == "SENTINEL_V24"
           and pageH.evaluate("() => window.__opens.length") == 0 and len(dlH) == 0,
           (toast_text(pageH), pageH.evaluate("() => window.__opens.length"), len(dlH)))
        # 2) 사진 2장 — 글 복사·비즈파트너 없이 650ms 간격으로 사진 2장만 저장
        card_pick(pageH, "마미", [imgs["big_a.jpg"], imgs["big_b.jpg"]], wait=1400)
        pageH.evaluate("() => navigator.clipboard.writeText('SENTINEL_V24')")
        pageH.wait_for_timeout(150)
        dlH.clear()
        js_click_card(pageH, "마미", '[data-act="photo-download"]')
        wait_for(pageH, lambda: len(dlH) >= 2, timeout=5.0)
        pageH.wait_for_timeout(250)
        namesH = [d.suggested_filename for _, d in dlH]
        ok("⬇️(사진 2장) — 시분초 타임스탬프 · 650ms 간격으로 사진 2장만 다운로드",
           len(dlH) == 2 and all(re.match(r"^정산서_마미_[12]_\d{6}\.jpg$", n) for n in namesH)
           and namesH[0].split("_")[-1] == namesH[1].split("_")[-1] and (dlH[1][0] - dlH[0][0]) >= 0.55,
           (namesH, round(dlH[1][0] - dlH[0][0], 3) if len(dlH) >= 2 else None))
        if len(dlH) >= 2:
            pA = os.path.join(TMP, "v24_dlonly_1.jpg"); pB = os.path.join(TMP, "v24_dlonly_2.jpg")
            dlH[0][1].save_as(pA); dlH[1][1].save_as(pB)
            orig2 = {open(imgs["big_a.jpg"], "rb").read(), open(imgs["big_b.jpg"], "rb").read()}
            ok("⬇️(사진 2장) — 저장된 파일은 첨부 원본 2장과 동일", {open(pA, "rb").read(), open(pB, "rb").read()} == orig2)
        ok("⬇️(사진 2장) — 글 복사 없음(클립보드 그대로) · 비즈파트너 창 열기 0 · 토스트 '💾 사진 2장 저장 완료! 다운로드 폴더'",
           pageH.evaluate("() => navigator.clipboard.readText()") == "SENTINEL_V24"
           and pageH.evaluate("() => window.__opens.length") == 0
           and "💾 사진 2장 저장 완료! 다운로드 폴더" in toast_text(pageH),
           (pageH.evaluate("() => navigator.clipboard.readText()"), pageH.evaluate("() => window.__opens.length"), toast_text(pageH)))
        # 3) 사진 1장 — 타임스탬프 파일명 1장만 저장
        card_pick(pageH, "스텔라", [imgs["small.png"]], wait=1100)
        pageH.evaluate("() => navigator.clipboard.writeText('SENTINEL_V24')")
        pageH.wait_for_timeout(120)
        dlH.clear()
        js_click_card(pageH, "스텔라", '[data-act="photo-download"]')
        wait_for(pageH, lambda: len(dlH) >= 1, timeout=3.0)
        pageH.wait_for_timeout(150)
        ok("⬇️(사진 1장) — 타임스탬프 파일명 1장만 저장 · 복사/새 탭 0",
           len(dlH) == 1 and re.match(r"^정산서_스텔라_\d{6}\.png$", dlH[0][1].suggested_filename)
           and pageH.evaluate("() => navigator.clipboard.readText()") == "SENTINEL_V24"
           and pageH.evaluate("() => window.__opens.length") == 0,
           ([d.suggested_filename for _, d in dlH],))

        def _row_check(rows, width, label):
            if not rows:
                return False, "no rows"
            for row in rows:
                bs = row["buttons"]
                if len(bs) != 3:
                    return False, (label, row["name"], bs)
                acts = [b["act"] for b in bs]
                if acts[0] != "oneclick-send" or acts[1] != "photo-download" or acts[2] not in ("ai-send", "v23-ai-retry"):
                    return False, (label, row["name"], acts)
                if bs[1]["text"] != "⬇️" or not (44 <= bs[1]["w"] <= 48):
                    return False, (label, row["name"], bs[1])
                if not (bs[0]["y"] == bs[1]["y"] == bs[2]["y"] and bs[0]["x"] < bs[1]["x"] < bs[2]["x"]):
                    return False, (label, row["name"], [(b["x"], b["y"]) for b in bs])
                if not (bs[0]["h"] == bs[1]["h"] == bs[2]["h"]):
                    return False, (label, row["name"], [b["h"] for b in bs])
                if not all(b["fits"] and b["whiteSpace"] == "nowrap" and b["sw"] <= b["cw"] for b in bs):
                    return False, (label, row["name"], [(b["text"], b["fits"], b["sw"], b["cw"], b["fontSize"]) for b in bs])
                if row["sw"] > row["cw"] + 0.5 or row["rowRight"] > width + 0.5:
                    return False, (label, row["name"], row)
            return True, ""

        m390H = measure_sendrow(pageH)
        good390, why390 = _row_check(m390H["rows"], 390, "390")
        ok("390 — 카드마다 1줄 3칸 (⚡ 원클릭전송 | ⬇️ 48px | 🤖 AI대행발송) · 높이 동일 · 글자 잘림/줄바꿈 0 · 가로 넘침 0",
           good390 and m390H["sw"] <= 390 and not m390H["over"] and m390H["rows"][0]["buttons"][1]["w"] == 48,
           (why390, m390H["over"], [(r["name"], [(b["text"], b["w"], b["h"], b["fits"]) for b in r["buttons"]]) for r in m390H["rows"][:3]]))
        pageH.evaluate("() => { const b = document.querySelector('#stmtList .sendrow'); if (b) window.scrollTo(0, Math.max(0, b.getBoundingClientRect().top + window.scrollY - 430)); }")
        pageH.wait_for_timeout(300)
        pageH.screenshot(path=os.path.join(PREVIEW, "v24_390_tab2_3buttons.png"))
        ok("H 콘솔/페이지 오류 0", not [e for e in errs_h if "favicon" not in e], errs_h[:5])
        ctxH.close()

        # 320px — 1줄 3칸 · 가운데 44px · 상태 문구(⏳/✅/🔄)까지 잘림·줄바꿈 0
        errsH2 = []
        ctxH2, pageH2 = open_app(b, 320, 740, errsH2)
        tab(pageH2, "statement", 700)
        m320H = measure_sendrow(pageH2)
        good320, why320 = _row_check(m320H["rows"], 320, "320")
        ok("320 — 카드마다 1줄 3칸 (⬇️ 44~48px) · 높이 동일 · 상태 문구(⏳/✅/🔄)까지 글자 잘림/줄바꿈 0 · 가로 넘침 0",
           good320 and m320H["sw"] <= 320 and not m320H["over"] and 44 <= m320H["rows"][0]["buttons"][1]["w"] <= 48,
           (why320, m320H["over"], [(r["name"], [(b["text"], b["w"], b["h"], b["fits"], b["textW"], b["contentW"]) for b in r["buttons"]]) for r in m320H["rows"][:3]]))
        pageH2.evaluate("() => { const b = document.querySelector('#stmtList .sendrow'); if (b) window.scrollTo(0, Math.max(0, b.getBoundingClientRect().top + window.scrollY - 380)); }")
        pageH2.wait_for_timeout(300)
        pageH2.screenshot(path=os.path.join(PREVIEW, "v24_320_tab2_3buttons.png"))
        ok("H 320 콘솔/페이지 오류 0", not [e for e in errsH2 if "favicon" not in e], errsH2[:5])
        ctxH2.close()

        # ── C. 사진 1장 · 연속 같은 초 타임스탬프 (-2, -3) · 팝업 차단 ──
        print("\n===== C. 390px — 원클릭전송 사진 1장 · 같은 초 -2,-3 =====")
        errs2 = []
        ctx2, page2 = open_app(b, 390, 844, errs2)
        dl2 = []
        page2.on("download", lambda d: dl2.append((time.time(), d)))
        tab(page2, "statement", 700)
        card_pick(page2, "스텔라", [imgs["small.png"]], wait=1200)
        # 고정 시각 23:59:59 (Asia/Seoul) — 같은 초 연속 다운로드 -2, -3 결정적 재현
        page2.evaluate(r"""() => {
          const RealDate = window.Date;
          window.Date = class extends RealDate {
            constructor(...args){ if (!args.length) super('2026-12-20T23:59:59+09:00'); else super(...args); }
            static now(){ return RealDate.now(); }
          };
          window.__opens = [];
          window.__winRet = 'object';
          window.open = function(u, t, f){ window.__opens.push([u, t, f]); return window.__winRet === 'object' ? {} : null; };
        }""")
        downloads3 = []
        page2.evaluate(r"""() => {
          const c = Array.from(document.querySelectorAll('#stmtList .stmt')).find(x => x.querySelector('.cust-name').textContent.trim() === '스텔라');
          c.querySelector('[data-act="oneclick-send"]').click();
        }""")
        wait_for(page2, lambda: len(dl2) >= 1, timeout=3.0)
        d_a = dl2[0][1]
        p_a = os.path.join(TMP, "v24_single_a.png"); d_a.save_as(p_a)
        ok("원클릭(사진 1장) — 타임스탬프 파일명 정산서_스텔라_235959.png · 원본과 동일 · 토스트 '사진 1장 저장 완료'",
           d_a.suggested_filename == "정산서_스텔라_235959.png" and open(p_a, "rb").read() == open(imgs["small.png"], "rb").read()
           and "📋 글 복사 + 사진 1장 저장 완료! 비즈파트너 채팅방에 붙여넣기 하세요" in toast_text(page2),
           (d_a.suggested_filename, toast_text(page2)))
        page2.wait_for_timeout(250)
        page2.evaluate(r"""() => {
          const c = Array.from(document.querySelectorAll('#stmtList .stmt')).find(x => x.querySelector('.cust-name').textContent.trim() === '스텔라');
          c.querySelector('[data-act="oneclick-send"]').click();
        }""")
        wait_for(page2, lambda: len(dl2) >= 2, timeout=3.0)
        d_b = dl2[1][1]
        p_b = os.path.join(TMP, "v24_single_b.png"); d_b.save_as(p_b)
        page2.wait_for_timeout(250)
        page2.evaluate(r"""() => {
          const c = Array.from(document.querySelectorAll('#stmtList .stmt')).find(x => x.querySelector('.cust-name').textContent.trim() === '스텔라');
          c.querySelector('[data-act="oneclick-send"]').click();
        }""")
        wait_for(page2, lambda: len(dl2) >= 3, timeout=3.0)
        d_c = dl2[2][1]
        p_c = os.path.join(TMP, "v24_single_c.png"); d_c.save_as(p_c)
        page2.wait_for_timeout(200)
        ok("★ 같은 초 연속 3번 — _235959.png → _235959-2.png → _235959-3.png (안드로이드 크롬 중복 확인 창 방지)",
           [x[1].suggested_filename for x in dl2[:3]] == ["정산서_스텔라_235959.png", "정산서_스텔라_235959-2.png", "정산서_스텔라_235959-3.png"]
           and open(p_b, "rb").read() == open(imgs["small.png"], "rb").read() and open(p_c, "rb").read() == open(imgs["small.png"], "rb").read(),
           [x[1].suggested_filename for x in dl2[:3]])
        opens2 = page2.evaluate("() => window.__opens")
        ok("사진 1장 원클릭 3번 — 매번 비즈파트너 열기 호출 · 글 복사 유지",
           len(opens2) >= 3 and all(o == [BIZ, "_blank", "noopener"] for o in opens2[:3])
           and "[스텔라 정산서]" in page2.evaluate("() => navigator.clipboard.readText()"), opens2[:3])

        # 팝업 차단 → 링크 토스트
        page2.evaluate("() => { window.__winRet = 'null'; window.__opens = []; }")
        before_n = len(dl2)
        page2.evaluate(r"""() => {
          const c = Array.from(document.querySelectorAll('#stmtList .stmt')).find(x => x.querySelector('.cust-name').textContent.trim() === '스텔라');
          c.querySelector('[data-act="oneclick-send"]').click();
        }""")
        wait_for(page2, lambda: len(dl2) > before_n and len(page2.evaluate("() => window.__opens || []")) >= 1, timeout=3.0)
        page2.wait_for_timeout(350)
        link = page2.evaluate(r"""() => {
          const el = document.querySelector('#toast'); const a = el ? el.querySelector('a') : null;
          return { on: !!(el && el.classList.contains('on')), href: a ? a.getAttribute('href') : '', target: a ? a.getAttribute('target') : '',
                   rel: a ? a.getAttribute('rel') : '', text: el ? el.textContent : '' };
        }""")
        ok("팝업 차단(null) 시 링크 토스트 (서리놀이터 1:1 채팅 직통 · _blank · noopener)",
           link["on"] and link["href"] == BIZ and link["target"] == "_blank" and "noopener" in link["rel"]
           and "비즈파트너" in link["text"], link)
        ok("C 콘솔/페이지 오류 0", not [e for e in errs2 if "favicon" not in e], errs2[:5])
        ctx2.close()

        # ── 320px 간단 확인 ─────────────────────────────────────────
        ctx3, page3 = open_app(b, 320, 740, [])
        tab(page3, "statement", 700)
        fit = page3.evaluate(r"""() => ({ sw: document.documentElement.scrollWidth, iw: window.innerWidth,
          btns: [...document.querySelectorAll('#stmtList .sendrow button')].every(b => b.scrollWidth <= b.clientWidth + 0.5) })""")
        ok("320px — 2번 탭 가로 넘침 0 · 원클릭전송 버튼 글자 잘림 0", fit["sw"] <= 320 and fit["btns"], fit)
        ctx3.close()
        b.close()
    srv.shutdown()

    json.dump({"results": results}, open(os.path.join(LOGS, "test_v24_result.json"), "w"), ensure_ascii=False, indent=1)
    bad = [r for r in results if not r[1]]
    print(f"\n=== {len(results) - len(bad)}/{len(results)} 통과 ===")
    if bad:
        print("실패:")
        for n, _, d in bad:
            print(" -", n, "—", str(d)[:400])
        raise SystemExit(1)


if __name__ == "__main__":
    main()
