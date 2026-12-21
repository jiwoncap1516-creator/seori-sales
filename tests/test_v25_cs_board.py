#!/usr/bin/env python3
"""서리놀이터 정산서 v26 — 🗂️ CS 확인 보드 (한 명씩 크게 보기 · shops/seori/cs_items)

?mock=1 (클라우드 접속 0 · 검사용 localStorage `seori.cs.mock.v1`).

  A. 정적 — v26 표기 · sw 캐시 seori-sales-v26 · CS 확인 보드 DOM/CSS/JS 마커 ·
       v24 기능(2번 탭 3칸 버튼 · ⬇️ 사진만 다운로드 · 콜라주 UI 제거 · 상태 유지) 그대로 ·
       v23 AI CS·발송요청 보드(#aiCsSheet) 코드 보존 (빈 화면에서 열기)
  B. 390px 보드 열기 — 3번 탭 배지 16건 · `서리놀이터 CS 확인` · `🗑️ 전체 삭제` · `📤 아줌마 전달용` ·
       `◀ 1 / 16명 · 미해결 16건 ▶` · 알약 1~16 · 카드(틱톡 검정 배지 · 카톡 노랑 배지 · ⚠️ 미답변 CS ·
       🕐 마지막 · 💬 CS 내용 초록 박스 · 📷 캡처본 + 페이드) · 하단 1줄 3칸(보류 108 · 삭제 52 · 해결 192) ·
       잘림/넘침 0 · 헤더 겹침 0
  C. 이동 — 알약 점프 · ◀ ▶ · 끝에서 처음으로
  D. ⏭️ 보류·다음 — 맨 뒤로 보내고 다음 손님 · mock 저장 held/heldAt
  E. 🗑️ 삭제 → 2차 확인 모달(취소/강제 삭제) — 취소 시 그대로 · 강제 삭제 시 완전 삭제(해결됨 안 남음) · 다음 손님
  F. ✅ 해결 완료 → 다음 — 해결됨 이동 · 필터(미해결/해결됨) 등장 · 안내 띠 · 해결됨 탭 ↩️ 미해결로 되돌리기
  G. 🗑️ 전체 삭제 → 2차 확인 모달(오늘 CS 건 N건) — 취소 · 전부 삭제 → 빈 화면 · 헤더 버튼 비활성
  H. 빈 보드(자료 0) — 남은 CS가 없어요 · 🤖 AI CS·발송요청 정리 보기 → 기존 #aiCsSheet 열림
  I. reload 유지 — 해결 1건 뒤 reload → 미해결 15 / 해결됨 1 · 해결됨 카드 ✅ 해결됨
  J. 📤 아줌마 전달용 — 요약 문구(미답변 N명 · 순번 · 틱톡/카톡 · CS 요약) · 📋 복사
  K. 캡처본 누르기 → 전체 확대 모달 · ✕/Escape 닫기 · Escape 로 보드 닫기 · ✕ 닫기
  L. 320px — 헤더/카드/3칸 바/확인 모달 넘침·잘림 0 · 스크린샷
  M. v24 회귀 — 2번 탭 3버튼(⚡ 원클릭전송 | ⬇️ | 🤖 AI대행발송) · 콜라주 UI 0

실행:
  LD_LIBRARY_PATH=/workspace/.pwlibs/root/usr/lib/x86_64-linux-gnu:/workspace/.pwlibs/root/usr/lib \\
    python3 tests/test_v25_cs_board.py
"""
import base64
import http.server
import io
import json
import os
import threading
import time

from PIL import Image, ImageDraw
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PREVIEW = os.path.join(ROOT, "_test", "v25")
LOGS = os.path.join(ROOT, "tests", "logs")
PORT = 8885
BASE = f"http://127.0.0.1:{PORT}"
URL = BASE + "/index.html?mock=1"
results = []
os.makedirs(PREVIEW, exist_ok=True)
os.makedirs(LOGS, exist_ok=True)

# 승인 시안 work/_seori_cs_board_preview/index.html 의 16명 그대로
PEOPLE = [
    ("cs1", 1, "다솜", "다솜정임순", ["네고 요청 (진도 머플러 3.5 → 3.0)", '새벽 1:17 "답이 없으시네요" 재촉'], "12/20 01:17"),
    ("cs2", 2, "마미", "조혜경마미", ['"0.5" 주문 후 정산서 요청', "보낸 메시지 삭제됨 · 답 없음"], "12/19 19:32"),
    ("cs3", 3, "~💞마돈나", "김제남", ["입금 · 킵 요청", "답 없음"], "12/19 23:16"),
    ("cs4", 4, "딸기", "딸기박매경", ["합배(5.1) · 한 번 더 킵 문의", "답 없음"], "12/19 20:22"),
    ("cs5", 5, "W,SUN", "wsun이우선", ["킵 요청", "답 없음"], "12/19 20:02"),
    ("cs6", 6, "아리산", "아리산김종금", ["가디건 가슴둘레 재기 요청", "핑크 작음 문의 · 아직 답 없음"], "12/19 19:54"),
    ("cs7", 7, "제퍼링", "* 제니퍼~리✨", ["입금 후 바로배송 요청", "답 없음"], "12/19 19:44"),
    ("cs8", 8, "라미", "라미장한솔", ["네고 문의 + 추가 1.0 · 3.0 주문", "답 없음"], "12/19 19:41"),
    ("cs9", 9, "서바이버", "서바이버이경옥", ["33,000원 입금 (캡쳐 없음) · 배송 요청", "답 없음"], "12/19 19:35"),
    ("cs10", 10, "이가을", "이가을", ["추가 주문 사진 5장 + 78,000원 입금확인증", "답 없음"], "12/19 19:12"),
    ("cs11", 11, "겨울", "윤은경겨울", ["추가 주문 0.5 · 1.0", "답 없음"], "12/19 18:52"),
    ("cs12", 12, "쑥로또", "쑥~~~♥로또한명숙", ["사진 5장 추가 주문 0.4 · 0.5", "답 없음"], "12/19 18:52"),
    ("cs13", 13, "인간수면제", "김혜경인간수면제", ["합배 가능한지 문의 + 45,000원 입금", "답 없음"], "12/19 17:55"),
    ("cs14", 14, "엉뚱이", "문경원엉뚱이", ["신규 0.5 · 사진 · 입금", "답 없음"], "12/19 17:10"),
    ("cs15", 15, "강현희", "강현희", ["0.5 입금완료 · 합배 가능한지 문의", "답 없음"], "12/19 17:02"),
    ("cs16", 16, "일광화", "김정미일광화", ["1.0 입금완료 · 합배 문의", "답 없음"], "12/19 17:00"),
]
CAPTURES = {}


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


def make_captures():
    """검사용 작은 세로 캡처(dataURL JPEG) — 16명 각각"""
    for (id_, order, tk, kk, cs, last) in PEOPLE:
        im = Image.new("RGB", (390, 900), (236, 240, 245))
        dr = ImageDraw.Draw(im)
        dr.rectangle([20, 40 + (order % 5) * 30, 360, 140 + (order % 5) * 30], fill=(254, 229, 0))
        dr.rectangle([20, 200, 300, 380], fill=(255, 255, 255))
        dr.text((30, 210), "%s capture %d" % (kk, order), fill=(40, 40, 40))
        for y in range(420, 880, 60):
            dr.rectangle([20, y, 360, y + 30], fill=(215, 225, 235))
        buf = io.BytesIO()
        im.save(buf, "JPEG", quality=42)
        CAPTURES[id_] = "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()


def seed_script(items_js, marker="__v25_seeded"):
    return """
(function(){
  try { if (sessionStorage.getItem('%s')) return; sessionStorage.setItem('%s', '1'); } catch (e) {}
  try { localStorage.clear(); } catch (e) {}
  var d = new Date();
  function p2(n){ return (n < 10 ? '0' : '') + n; }
  var TODAY = d.getFullYear() + '-' + p2(d.getMonth() + 1) + '-' + p2(d.getDate());
  var items = %s;
  var out = {};
  items.forEach(function(it){ if (it.date === '__TODAY__') it.date = TODAY; out[it.id] = it; });
  localStorage.setItem('seori.cs.mock.v1', JSON.stringify(out));
  localStorage.setItem('seori.entry.v1.e1', JSON.stringify({ id: 'e1', no: 1, date: TODAY, tiktok: '마미', kakao: '조혜경마미', price: 15000, ts: TODAY + 'T01:00:00', updatedAt: Date.now() }));
  localStorage.setItem('seori.entry.v1.e2', JSON.stringify({ id: 'e2', no: 2, date: TODAY, tiktok: '스텔라', kakao: '스텔라', price: 8000, ts: TODAY + 'T01:10:00', updatedAt: Date.now() }));
  localStorage.setItem('seori.dayclose.v1.recs', '[]');
})();
""" % (marker, marker, items_js)


def seed_items(n=16, status="open"):
    items = []
    for (id_, order, tk, kk, cs, last) in PEOPLE[:n]:
        items.append({
            "id": id_, "date": "__TODAY__", "order": order, "tiktok": tk, "kakao": kk,
            "cs": cs, "last": last, "capture": CAPTURES[id_], "status": status,
            "held": False, "heldAt": 0, "doneAt": 0,
            "createdAt": 1700000000000 + order, "updatedAt": 1700000000000 + order,
        })
    return json.dumps(items, ensure_ascii=False)


def unlock(page, pin="1515"):
    page.wait_for_timeout(400)
    if page.evaluate("() => !document.querySelector('#pinGate') || document.querySelector('#pinGate').hidden"):
        return
    for d in pin:
        page.click(f'#keypad .key[data-k="{d}"]')
    page.click("#pinOk")
    page.wait_for_function("() => document.querySelector('#pinGate').hidden", timeout=6000)
    page.wait_for_timeout(300)


def open_app(b, w, h, seed, errs):
    ctx = b.new_context(viewport={"width": w, "height": h}, device_scale_factor=2, locale="ko-KR",
                        timezone_id="Asia/Seoul", service_workers="block",
                        permissions=["clipboard-read", "clipboard-write"], accept_downloads=True)
    if seed:
        ctx.add_init_script(seed)
    page = ctx.new_page()
    page.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
    page.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
    page.goto(URL, wait_until="load", timeout=60000)
    page.wait_for_timeout(600)
    unlock(page)
    return ctx, page


def tab(page, name, wait=550):
    page.click(f".tabbar .tb[data-tab='{name}']")
    page.wait_for_timeout(wait)


def open_board(page, wait=450):
    page.click("#btnAiCs")
    page.wait_for_timeout(wait)


def txt(page, sel):
    return page.evaluate("(s) => { const el = document.querySelector(s); return el ? el.textContent.replace(/\\s+/g, ' ').trim() : ''; }", sel)


def snap(page):
    return page.evaluate(r"""() => {
      const t = (el) => el ? el.textContent.replace(/\s+/g, ' ').trim() : '';
      const q = (s) => document.querySelector(s);
      const qa = (s) => [...document.querySelectorAll(s)];
      const box = (el) => { if (!el) return null; const b = el.getBoundingClientRect(); return { x: Math.round(b.x), y: Math.round(b.y), w: Math.round(b.width), h: Math.round(b.height) }; };
      return {
        open: q('#csBoard') ? !q('#csBoard').hidden : false,
        title: t(q('#csbTitle')),
        delAll: t(q('#csbDelAll')), delAllDisabled: q('#csbDelAll') ? q('#csbDelAll').disabled : null,
        share: t(q('#csbShare')),
        segHidden: q('#csbSeg') ? q('#csbSeg').hidden : null,
        segTodo: t(q('#csbSegTodo')), segDone: t(q('#csbSegDone')),
        segTodoOn: q('#csbSegTodo') ? q('#csbSegTodo').classList.contains('on') : null,
        segDoneOn: q('#csbSegDone') ? q('#csbSegDone').classList.contains('on') : null,
        prog: t(q('#csbProgTxt')), progVis: q('#csbProg') ? getComputedStyle(q('#csbProg')).visibility : null,
        pillsHidden: q('#csbPills') ? q('#csbPills').hidden : null,
        pills: qa('#csbPills .csb-pill').map(p => ({ n: t(p), on: p.classList.contains('on') })),
        noticeHidden: q('#csbNotice') ? q('#csbNotice').hidden : null,
        notice: t(q('#csbNotice')),
        card: q('#csbStage .csb-card') ? {
          id: q('#csbStage .csb-card').getAttribute('data-id'),
          tk: t(q('#csbStage .csb-plat.tk')) + '|' + t(q('#csbStage .csb-nick.big')),
          kk: t(q('#csbStage .csb-plat.kk')) + '|' + t(q('#csbStage .csb-nick.mid')),
          chip: t(q('#csbStage .csb-chip')),
          last: t(q('#csbStage .csb-last')),
          lab: t(q('#csbStage .csb-lab')),
          main: t(q('#csbStage .csb-main')), sub: t(q('#csbStage .csb-sub')),
          capHead: t(q('#csbStage .csb-cap-head')),
          fade: t(q('#csbStage .csb-fade')),
          hasImg: !!q('#csbStage .csb-frame img'),
          imgSrc: q('#csbStage .csb-frame img') ? q('#csbStage .csb-frame img').getAttribute('src').slice(0, 30) : '',
          nocap: !!q('#csbStage .csb-frame.csb-nocap')
        } : null,
        empty: q('#csbStage .csb-emptybox') ? t(q('#csbStage .csb-emptybox')) : '',
        legacyBtn: t(q('#csbLegacyAi')),
        bar: qa('#csbBar .csb-btn').map(b => ({ id: b.id, text: t(b), ...box(b), sw: b.scrollWidth, cw: b.clientWidth, fs: getComputedStyle(b).fontSize })),
        toast: q('#csbToast') && !q('#csbToast').hidden ? t(q('#csbToast')) : '',
        delConfirm: q('#csbDelConfirm') ? !q('#csbDelConfirm').hidden : false,
        delTitle: t(q('#csbDelTitle')), delWho: t(q('#csbDelWho')),
        delSub: t(q('#csbDelConfirm .csb-cf-sub')),
        delBtns: qa('#csbDelConfirm .csb-btn').map(b => ({ text: t(b), ...box(b), sw: b.scrollWidth, cw: b.clientWidth })),
        delAllConfirm: q('#csbDelAllConfirm') ? !q('#csbDelAllConfirm').hidden : false,
        delAllTitle: t(q('#csbDelAllTitle')),
        delAllSub: t(q('#csbDelAllConfirm .csb-cf-sub')),
        delAllBtns: qa('#csbDelAllConfirm .csb-btn').map(b => ({ text: t(b), ...box(b), sw: b.scrollWidth, cw: b.clientWidth })),
        zoomOpen: q('#csbZoom') ? !q('#csbZoom').hidden : false,
        zoomTitle: t(q('#csbZmTitle')), zoomCount: t(q('#csbZmCount')),
        zoomImgs: qa('#csbZmBody img').length,
        shareOpen: q('#csbShareSheet') ? !q('#csbShareSheet').hidden : false,
        shareTitle: t(q('#csbShTitle')), shareText: q('#csbShText') ? q('#csbShText').value : '',
        aiSheetOpen: q('#aiCsSheet') ? !q('#aiCsSheet').hidden : false
      };
    }""")


def layout_check(page, w):
    return page.evaluate(r"""(w) => {
      const q = (s) => document.querySelector(s);
      const qa = (s) => [...document.querySelectorAll(s)];
      const t = (el) => el ? el.textContent.replace(/\s+/g, ' ').trim() : '';
      const over = [];
      const clipped = [];
      const inside = (el) => !!el && el.closest('#csBoard');
      qa('#csBoard *').forEach(el => {
        const b = el.getBoundingClientRect();
        if (b.width === 0 || b.height === 0) return;
        if (getComputedStyle(el).visibility === 'hidden') return;
        if (el.closest('[hidden]')) return;
        if (b.right > window.innerWidth + 1.5 && !el.closest('.csb-pills.many')) over.push((el.id ? '#' + el.id : el.className || el.tagName) + ':' + Math.round(b.right));
        const cs = getComputedStyle(el);
        if (el.children.length === 0 && (el.textContent || '').trim() && cs.whiteSpace === 'nowrap' && el.scrollWidth > el.clientWidth + 0.5 && !el.closest('.csb-pills.many'))
          clipped.push((el.id ? '#' + el.id : (el.className || el.tagName)) + ':' + t(el).slice(0, 24) + ' sw' + el.scrollWidth + '/cw' + el.clientWidth);
      });
      const brand = q('.csb-brand'), delAll = q('#csbDelAll'), share = q('#csbShare'), x = q('#csbClose');
      const rb = (el) => el.getBoundingClientRect();
      const noOverlap = rb(brand).right <= rb(delAll).left + 0.5 && rb(delAll).right <= rb(share).left + 0.5 && rb(share).right <= rb(x).left + 0.5 && rb(x).right <= window.innerWidth - 1;
      const card = q('#csbStage .csb-card'), stage = q('#csbStage'), bar = q('#csbBar');
      const cardFits = !card || !bar || (rb(card).bottom <= rb(stage).bottom + 1.5 && (bar.children.length === 0 || rb(card).bottom <= rb(bar).top + 1.5));
      const de = document.documentElement;
      return {
        w, sw: de.scrollWidth, iw: window.innerWidth, over: over.slice(0, 10), clipped: clipped.slice(0, 10),
        noOverlap, cardFits,
        header: { brand: Math.round(rb(brand).width), h1: Math.round(rb(q('#csbTitle')).width), h1fs: getComputedStyle(q('#csbTitle')).fontSize,
                  delAll: Math.round(rb(delAll).width), delAllFs: getComputedStyle(delAll).fontSize,
                  share: Math.round(rb(share).width), shareFs: getComputedStyle(share).fontSize, x: Math.round(rb(x).width) },
        logoShown: getComputedStyle(q('.csb-logo')).display !== 'none',
        bar: qa('#csbBar .csb-btn').map(b => ({ id: b.id, w: Math.round(rb(b).width), h: Math.round(rb(b).height), fs: getComputedStyle(b).fontSize,
                                                 y: Math.round(rb(b).y), sw: b.scrollWidth, cw: b.clientWidth })),
        cardBox: card ? { w: Math.round(rb(card).width), h: Math.round(rb(card).height) } : null,
        delAllDisabled: delAll.disabled
      };
    }""", w)


def main():
    make_captures()
    srv = serve()
    try:
        with sync_playwright() as p:
            b = p.chromium.launch(args=["--disable-dev-shm-usage", "--disable-gpu"])

            # ── A. 정적 마커 ──────────────────────────────────────────────
            src = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()
            swsrc = open(os.path.join(ROOT, "sw.js"), encoding="utf-8").read()
            ok("A1 v29 마커 — data-ver=\"v29\" · app-version v29 · sw 캐시 seori-sales-v29 (v27·v26·v25 없음)",
               'data-ver="v29"' in src and 'name="app-version" content="v29"' in src
               and "const CACHE = 'seori-sales-v29';" in swsrc and "seori-sales-v28" not in swsrc and "seori-sales-v27" not in swsrc and "seori-sales-v26" not in swsrc and "seori-sales-v25" not in swsrc, "marker")
            ok("A2 CS 확인 보드 마커 — #csBoard · csbTitle 서리놀이터 CS 확인 · 전체 삭제 · 아줌마 전달용 · 확인 모달 · cs_items",
               all(x in src for x in ['id="csBoard"', 'id="csbTitle">서리놀이터 CS 확인', 'id="csbDelAll">🗑️ 전체 삭제',
                                      'id="csbShare">📤 아줌마 전달용', 'id="csbDelConfirm"', 'id="csbDelAllConfirm"',
                                      'id="csbSeg"', 'id="csbPills"', 'id="csbPrev"', 'id="csbNext"', 'id="csbZoom"',
                                      'id="csbShareSheet"', 'id="csbShText"', "var CS_COL = 'cs_items';",
                                      'function csWatch()', 'function csOpenBoard()', 'function csSolve(',
                                      'function csHold(', 'function csForceDelete(', 'function csDeleteAllToday(',
                                      'function csUndoDone(', 'function csOpenZoom(', 'function csShareText(',
                                      '이 CS 건을 해결하지 않고 삭제할까요?', '오늘 CS 건(', '을 전부 삭제할까요?',
                                      '미해결로 되돌리기', '보류·다음', '해결 완료 → 다음', '아줌마 전달용 CS 요약']))
            ok("A3 v23 AI CS·발송요청 보드 보존 — #aiCsSheet · AICS_COL · openAiCs · 빈 화면에 🤖 AI CS·발송요청 정리 보기",
               all(x in src for x in ['id="aiCsSheet"', 'id="aiCsBody"', 'id="aiShare"', "var AICS_COL = 'ai_cs_board';",
                                      'function openAiCs()', 'csbLegacyAi', 'openAiCs();']))
            ok("A4 3번 탭 버튼 → CS 확인 보드(csOpenBoard) · csWatch 를 init·startRealtime 에 연결",
               "csBtn.addEventListener('click', csOpenBoard)" in src and src.count("csWatch();") >= 2
               and "watch cs_items" in src, (src.count("csWatch();")))
            ok("A5 v24 기능 마커 그대로 — oneclick-send · photo-download · sendrow 3칸 · 콜라주 UI 제거 · ui_state phOpen/stmtSel/cjSel",
               all(x in src for x in ['oneclick-send', 'photo-download', "grid-template-columns:minmax(0,1fr) 48px minmax(0,1fr)",
                                      'seori.ui_state.v1', 'phOpen', 'stmtSel', 'cjSel', 'pageshow', "colbtn", 'colInvalidate'])
               and 'id="csBoard"' in src)

            # ── B. 390px 보드 열기 ────────────────────────────────────────
            errs = []
            ctx, page = open_app(b, 390, 844, seed_script(seed_items(16)), errs)
            tab(page, "customers")
            ok("B1 3번 탭 🤖 AI CS·발송요청 배지 — CS 건 있으면 미해결 CS 건수 16건",
               txt(page, "#aiCsCount") == "16건", txt(page, "#aiCsCount"))
            open_board(page)
            s0 = snap(page)
            ok("B2 보드 열림 — 상단 서리놀이터 CS 확인 · 🗑️ 전체 삭제 · 📤 아줌마 전달용 · 닫기 ✕",
               s0["open"] and s0["title"] == "서리놀이터 CS 확인" and s0["delAll"] == "🗑️ 전체 삭제"
               and s0["share"] == "📤 아줌마 전달용" and s0["delAllDisabled"] is False, s0)
            ok("B3 진행 표시 ◀ 1 / 16명 · 미해결 16건 ▶ · 알약 1~16(1번 초록) · 필터/안내 띠 숨김",
               s0["prog"] == "1 / 16명·미해결 16건" and s0["progVis"] == "visible" and len(s0["pills"]) == 16
               and s0["pills"][0]["on"] and [x["n"] for x in s0["pills"]] == [str(i) for i in range(1, 17)]
               and s0["segHidden"] and s0["noticeHidden"], s0)
            c0 = s0["card"]
            ok("B4 카드 — 틱톡 검정 배지 다솜 · 카톡 노랑 배지 다솜정임순 · ⚠️ 미답변 CS · 🕐 마지막 12/20 01:17",
               c0["id"] == "cs1" and c0["tk"] == "틱톡|다솜" and c0["kk"] == "카톡|다솜정임순" and c0["chip"] == "⚠️ 미답변 CS"
               and c0["last"] == "🕐 마지막 12/20 01:17", c0)
            ok("B5 💬 CS 내용 초록 박스 — 제목 + 본문 2줄",
               c0["lab"] == "💬 CS 내용" and c0["main"] == "네고 요청 (진도 머플러 3.5 → 3.0)"
               and c0["sub"] == '새벽 1:17 "답이 없으시네요" 재촉', c0)
            ok("B6 📷 카톡 채팅 캡처본 이미지 + 페이드 · 전체 1장",
               "📷 카톡 채팅 캡처본" in c0["capHead"] and "전체 크게 보기 ⤢" in c0["capHead"] and c0["hasImg"]
               and c0["imgSrc"].startswith("data:image/") and "🔍 눌러서 전체 크게 보기" in c0["fade"] and "전체 1장" in c0["fade"], c0)
            colors = page.evaluate(r"""() => {
              const pl = (s) => getComputedStyle(document.querySelector(s));
              return { tkBg: pl('.csb-plat.tk').backgroundColor, tkC: pl('.csb-plat.tk').color,
                       kkBg: pl('.csb-plat.kk').backgroundColor, kkC: pl('.csb-plat.kk').color,
                       boxBg: pl('.csb-box').backgroundColor, boxBl: pl('.csb-box').borderLeftColor,
                       cardBg: pl('.csb-card').backgroundColor };
            }""")
            ok("B7 배지 색 — 틱톡 검정(#1F2C25) 흰 글자 · 카톡 카카오 노랑(#FEE500) · CS 박스 연초록(#E3F1E7)",
               colors["tkBg"] == "rgb(31, 44, 37)" and colors["tkC"] == "rgb(255, 255, 255)"
               and colors["kkBg"] == "rgb(254, 229, 0)" and colors["boxBg"] == "rgb(227, 241, 231)", colors)
            bar = s0["bar"]
            ok("B8 하단 1줄 3칸 — ⏭️ 보류·다음(≈108) | 🗑️ 삭제(≈52) | ✅ 해결 완료 → 다음(나머지) · 같은 줄 · 높이 58",
               len(bar) == 3 and [x["id"] for x in bar] == ["csbSkipBtn", "csbDelBtn", "csbDoneBtn"]
               and bar[0]["text"] == "⏭️ 보류·다음" and bar[1]["text"] == "🗑️삭제" and bar[2]["text"] == "✅ 해결 완료 → 다음"
               and abs(bar[0]["w"] - 108) <= 2 and abs(bar[1]["w"] - 52) <= 2 and bar[2]["w"] >= 180
               and bar[0]["y"] == bar[1]["y"] == bar[2]["y"] and bar[0]["h"] == bar[1]["h"] == bar[2]["h"] == 58
               and bar[0]["x"] < bar[1]["x"] < bar[2]["x"] and all(x["sw"] <= x["cw"] + 0.5 for x in bar), bar)
            bar_bg = page.evaluate(r"""() => {
              const g = (s) => getComputedStyle(document.querySelector(s));
              return { delBg: g('#csbDelBtn').backgroundColor, delC: g('#csbDelBtn').color,
                       doneBg: g('#csbDoneBtn').backgroundImage, doneC: g('#csbDoneBtn').color,
                       skipBg: g('#csbSkipBtn').backgroundColor, skipBd: g('#csbSkipBtn').borderTopColor };
            }""")
            ok("B9 버튼 색 — 가운데 삭제 연빨강(#FBE9E1/#9C3619) · 오른쪽 해결 초록 그라디언트 흰 글자 · 왼쪽 보류 크림+테두리",
               bar_bg["delBg"] == "rgb(251, 233, 225)" and bar_bg["delC"] == "rgb(156, 54, 25)"
               and "linear-gradient" in bar_bg["doneBg"] and bar_bg["doneC"] == "rgb(255, 255, 255)", bar_bg)
            l0 = layout_check(page, 390)
            ok("B10 390 레이아웃 — 가로 넘침 0 · 글자 잘림 0 · 헤더 겹침 0 · 카드가 하단 바 위에 들어감",
               l0["sw"] <= 390 and not l0["over"] and not l0["clipped"] and l0["noOverlap"] and l0["cardFits"], l0)
            page.screenshot(path=os.path.join(PREVIEW, "v25_390_single.png"))

            # ── C. 이동 ──────────────────────────────────────────────────
            page.click("#csbPills .csb-pill[data-i='5']")
            page.wait_for_timeout(200)
            s = snap(page)
            ok("C1 알약 6번 → 6 / 16명 · 아리산(아리산김종금) 카드 · 6번 알약 활성",
               s["prog"] == "6 / 16명·미해결 16건" and s["card"]["id"] == "cs6" and s["card"]["tk"] == "틱톡|아리산"
               and s["pills"][5]["on"], (s["prog"], s["card"]))
            page.click("#csbNext"); page.wait_for_timeout(150)
            s = snap(page)
            ok("C2 ▶ 다음 → 7 / 16명 · 제퍼링 카드", s["prog"] == "7 / 16명·미해결 16건" and s["card"]["id"] == "cs7", (s["prog"], s["card"]))
            page.click("#csbPrev"); page.wait_for_timeout(150)
            page.click("#csbPrev"); page.wait_for_timeout(150)
            s = snap(page)
            ok("C3 ◀ 이전 두 번 → 5 / 16명 · 5번 알약 활성 · W,SUN 카드", s["prog"] == "5 / 16명·미해결 16건" and s["pills"][4]["on"] and s["card"]["id"] == "cs5", (s["prog"], s["card"]))
            page.click("#csbPills .csb-pill[data-i='15']"); page.wait_for_timeout(150)
            page.click("#csbNext"); page.wait_for_timeout(150)
            s = snap(page)
            ok("C4 16번에서 ▶ → 처음 1 / 16명 (다솜)", s["prog"] == "1 / 16명·미해결 16건" and s["card"]["id"] == "cs1", s["prog"])

            # ── D. 보류·다음 ────────────────────────────────────────────
            page.click("#csbSkipBtn"); page.wait_for_timeout(250)
            s = snap(page)
            mock = page.evaluate("() => JSON.parse(localStorage.getItem('seori.cs.mock.v1'))")
            ok("D1 ⏭️ 보류·다음 — 다솜이 맨 뒤로 · 다음 손님 마미 · 미해결 16명 유지 · 안내 띠 없음",
               s["prog"] == "1 / 16명·미해결 16건" and s["card"]["id"] == "cs2" and s["card"]["tk"] == "틱톡|마미"
               and s["noticeHidden"] and mock["cs1"]["held"] is True and mock["cs1"]["heldAt"] > 0, (s["prog"], s["card"], mock.get("cs1")))
            page.click("#csbPills .csb-pill[data-i='15']"); page.wait_for_timeout(200)
            s = snap(page)
            ok("D2 대기열 맨 뒤(16번째) = 보류한 다솜", s["card"]["id"] == "cs1" and s["pills"][15]["on"], s["card"])

            # ── E. 🗑️ 삭제 (2차 확인) ────────────────────────────────────
            page.click("#csbDelBtn"); page.wait_for_timeout(200)
            s = snap(page)
            ok("E1 🗑️ 삭제 → 2차 확인 모달 — 제목 · 대상(틱톡 다솜 · 카톡 다솜정임순) · 안내 · [취소] [🗑️ 강제 삭제]",
               s["delConfirm"] and s["delTitle"] == "이 CS 건을 해결하지 않고 삭제할까요?"
               and s["delWho"] == "틱톡 다솜 · 카톡 다솜정임순" and s["delSub"] == "삭제한 CS 건은 되돌릴 수 없어요."
               and [x["text"] for x in s["delBtns"]] == ["취소", "🗑️ 강제 삭제"]
               and all(x["sw"] <= x["cw"] + 0.5 for x in s["delBtns"]) and abs(s["delBtns"][0]["w"] - s["delBtns"][1]["w"]) <= 6
               and s["delBtns"][0]["h"] == 52, s)
            dlg = page.evaluate(r"""() => { const c = document.querySelector('#csbDelConfirm .csb-confirm'); const r = c.getBoundingClientRect();
              return { w: Math.round(r.width), inW: r.left >= 0 && r.right <= window.innerWidth, sw: document.documentElement.scrollWidth }; }""")
            ok("E2 삭제 확인 모달 390 — 카드 폭 332 · 화면 안 · 가로 넘침 0", dlg["w"] == 332 and dlg["inW"] and dlg["sw"] <= 390, dlg)
            page.screenshot(path=os.path.join(PREVIEW, "v25_390_delete_confirm.png"))
            page.click("#csbDelCancel"); page.wait_for_timeout(200)
            s = snap(page)
            mock = page.evaluate("() => JSON.parse(localStorage.getItem('seori.cs.mock.v1'))")
            ok("E3 [취소] → 모달 닫힘 · 그대로 16명 · 다솜 그대로", not s["delConfirm"] and s["prog"] == "16 / 16명·미해결 16건" and "cs1" in mock, (s["prog"], s["delConfirm"]))
            page.click("#csbDelBtn"); page.wait_for_timeout(200)
            page.click("#csbDelOk"); page.wait_for_timeout(300)
            s = snap(page)
            mock = page.evaluate("() => JSON.parse(localStorage.getItem('seori.cs.mock.v1'))")
            ok("E4 [🗑️ 강제 삭제] → 완전 삭제(해결됨 안 남음 · 15명) · 다음 손님 마미 · 토스트 🗑️ 다솜님 CS 건을 삭제했어요",
               not s["delConfirm"] and s["prog"] == "1 / 15명·미해결 15건" and len(s["pills"]) == 15
               and s["card"]["id"] == "cs2" and "cs1" not in mock and s["segHidden"]
               and s["toast"] == "🗑️ 다솜님 CS 건을 삭제했어요", (s["prog"], s["card"], s["toast"], "cs1" in mock))

            # ── F. ✅ 해결 완료 → 다음 ────────────────────────────────────
            page.click("#csbDoneBtn"); page.wait_for_timeout(300)
            s = snap(page)
            mock = page.evaluate("() => JSON.parse(localStorage.getItem('seori.cs.mock.v1'))")
            ok("F1 ✅ 해결 완료 → 다음 — 마미 해결 · 1 / 14명 · 필터 등장(미해결 14 / 해결됨 1) · 안내 띠 · 다음 손님",
               s["prog"] == "1 / 14명·미해결 14건" and not s["segHidden"] and s["segTodo"] == "미해결 14"
               and s["segDone"] == "해결됨 1" and s["segTodoOn"] and not s["noticeHidden"]
               and s["notice"] == "✅ 마미님 해결 완료 · 다음 손님으로 넘어왔어요"
               and s["card"]["id"] == "cs3" and mock["cs2"]["status"] == "done" and mock["cs2"]["doneAt"] > 0
               and mock["cs2"]["held"] is False, (s["prog"], s["segTodo"], s["segDone"], s["notice"], s["card"], mock.get("cs2")))
            page.screenshot(path=os.path.join(PREVIEW, "v25_390_after_solve.png"))
            page.click("#csbSegDone"); page.wait_for_timeout(250)
            s = snap(page)
            ok("F2 해결됨 탭 — ✅ 해결됨 카드 마미 · 진행/알약 숨김 · [↩️ 미해결로 되돌리기]",
               s["segDoneOn"] and s["card"]["id"] == "cs2" and s["card"]["chip"] == "✅ 해결됨"
               and s["progVis"] == "hidden" and s["pillsHidden"] and len(s["bar"]) == 1
               and s["bar"][0]["text"] == "↩️ 미해결로 되돌리기", (s["card"], s["bar"], s["progVis"]))
            page.screenshot(path=os.path.join(PREVIEW, "v25_390_done_tab.png"))
            page.click("#csbUndoBtn"); page.wait_for_timeout(300)
            s = snap(page)
            mock = page.evaluate("() => JSON.parse(localStorage.getItem('seori.cs.mock.v1'))")
            ok("F3 ↩️ 미해결로 되돌리기 — 미해결 15명 복귀 · 마미 제자리(1번) · 미해결 탭 · 필터 다시 숨김",
               s["prog"] == "1 / 15명·미해결 15건" and s["card"]["id"] == "cs2"
               and s["segHidden"] and mock["cs2"]["status"] == "open" and not mock["cs2"].get("doneAt"), (s["prog"], s["card"], mock.get("cs2")))

            # ── J. 📤 아줌마 전달용 ───────────────────────────────────────
            page.click("#csbShare"); page.wait_for_timeout(250)
            s = snap(page)
            lines = s["shareText"].split("\n")
            ok("J1 📤 아줌마 전달용 — 요약 시트 · 제목 · 첫 줄 [서리놀이터 미답변 CS 15명 · 날짜 HH:MM 기준] · 15명 순번 목록",
               s["shareOpen"] and s["shareTitle"] == "📤 아줌마 전달용 CS 요약"
               and lines[0].startswith("[서리놀이터 미답변 CS 15명 · ") and lines[0].endswith(" 기준]")
               and len(lines) == 16 and lines[1].startswith("1. 마미(틱톡) / 조혜경마미(카톡) — ")
               and "15. 일광화(틱톡) / 김정미일광화(카톡) — " in lines[15], lines[:3] + lines[-1:])
            page.screenshot(path=os.path.join(PREVIEW, "v25_390_share.png"))
            page.click("#csbShCopy"); page.wait_for_timeout(350)
            clip = page.evaluate("() => navigator.clipboard.readText()")
            ok("J2 📋 복사 — 클립보드 = 요약 문구 · 토스트 '📋 전달용 문구를 복사했어요'",
               clip == s["shareText"] and "📋 전달용 문구를 복사했어요" in txt(page, "#csbToast"), (clip[:60], txt(page, "#csbToast")))
            page.click("#csbShClose"); page.wait_for_timeout(200)
            ok("J3 요약 시트 닫기", snap(page)["shareOpen"] is False)

            # ── K. 캡처본 전체 확대 ──────────────────────────────────────
            page.click("#csbCapFrame"); page.wait_for_timeout(300)
            s = snap(page)
            ok("K1 캡처본 누르기 → 전체 확대 모달 — 제목 '조혜경마미(마미) · 카톡 캡처' · 전체 1장 · 이미지 1",
               s["zoomOpen"] and s["zoomTitle"] == "조혜경마미(마미) · 카톡 캡처" and s["zoomCount"] == "전체 1장" and s["zoomImgs"] == 1, (s["zoomOpen"], s["zoomTitle"], s["zoomCount"], s["zoomImgs"]))
            page.screenshot(path=os.path.join(PREVIEW, "v25_390_zoom.png"))
            page.click("#csbZmClose"); page.wait_for_timeout(200)
            ok("K2 확대 모달 ✕ 닫기", snap(page)["zoomOpen"] is False)
            page.keyboard.press("Escape"); page.wait_for_timeout(250)
            ok("K3 Escape → 보드 닫힘 (3번 탭으로)", snap(page)["open"] is False)
            open_board(page)
            page.click("#csbClose"); page.wait_for_timeout(300)
            ok("K4 ✕ 닫기 → 보드 닫힘", snap(page)["open"] is False)

            # ── G. 🗑️ 전체 삭제 ──────────────────────────────────────────
            open_board(page)
            page.click("#csbDelAll"); page.wait_for_timeout(200)
            s = snap(page)
            ok("G1 🗑️ 전체 삭제 → 2차 확인 모달 — '오늘 CS 건(15건)을 전부 삭제할까요?' · 안내 · [취소] [🗑️ 전부 삭제]",
               s["delAllConfirm"] and s["delAllTitle"] == "오늘 CS 건(15건)\u2060을 전부 삭제할까요?"
               and s["delAllSub"] == "오늘 CS 보드가 모두 비워지고, 되돌릴 수 없어요."
               and [x["text"] for x in s["delAllBtns"]] == ["취소", "🗑️ 전부 삭제"]
               and all(x["sw"] <= x["cw"] + 0.5 for x in s["delAllBtns"]), s)
            page.screenshot(path=os.path.join(PREVIEW, "v25_390_delete_all_confirm.png"))
            page.click("#csbDelAllCancel"); page.wait_for_timeout(200)
            s = snap(page)
            ok("G2 [취소] → 그대로 15명", not s["delAllConfirm"] and s["prog"] == "1 / 15명·미해결 15건", s["prog"])
            page.click("#csbDelAll"); page.wait_for_timeout(200)
            page.click("#csbDelAllOk"); page.wait_for_timeout(350)
            s = snap(page)
            mock = page.evaluate("() => JSON.parse(localStorage.getItem('seori.cs.mock.v1'))")
            ok("G3 [🗑️ 전부 삭제] → 빈 화면 🎉 남은 CS가 없어요 / 모든 CS 건을 삭제했어요 · 필터 숨김 · 하단 바 비움 · 전체 삭제 비활성 · mock 0건",
               not s["delAllConfirm"] and "남은 CS가 없어요" in s["empty"] and "모든 CS 건을 삭제했어요" in s["empty"]
               and s["segHidden"] and s["pillsHidden"] and s["bar"] == [] and s["delAllDisabled"] is True
               and len(mock) == 0 and s["toast"] == "🗑️ 오늘 CS 15건을 전부 삭제했어요"
               and "🤖 AI CS·발송요청 정리 보기" not in s["empty"], (s["empty"], s["bar"], s["delAllDisabled"], len(mock), s["toast"]))
            page.screenshot(path=os.path.join(PREVIEW, "v25_390_empty_after_delete_all.png"))
            ok("B11 390 콘솔/페이지 오류 0", not [e for e in errs if "favicon" not in e], errs[:5])
            ctx.close()

            # ── I·H. reload 유지 · 빈 보드(자료 0) → 기존 AI CS 보드 ──────
            errs2 = []
            ctx2, page2 = open_app(b, 390, 844, seed_script(seed_items(16), "__v25_seed_reload"), errs2)
            tab(page2, "customers")
            open_board(page2)
            page2.click("#csbDoneBtn"); page2.wait_for_timeout(250)
            ok("I1 해결 1건(다솜) 뒤 mock 저장 done",
               page2.evaluate("() => JSON.parse(localStorage.getItem('seori.cs.mock.v1'))['cs1'].status") == "done")
            page2.reload(wait_until="load")
            page2.wait_for_timeout(900)
            unlock(page2)
            tab(page2, "customers")
            open_board(page2)
            s = snap(page2)
            ok("I2 reload 뒤 — 보드 다시 열면 미해결 15 / 해결됨 1 유지 · 1 / 15명 · 다음 손님 마미",
               not s["segHidden"] and s["segTodo"] == "미해결 15" and s["segDone"] == "해결됨 1"
               and s["prog"] == "1 / 15명·미해결 15건" and s["card"]["id"] == "cs2", (s["segTodo"], s["segDone"], s["prog"], s["card"]))
            page2.click("#csbSegDone"); page2.wait_for_timeout(200)
            s = snap(page2)
            ok("I3 해결됨 탭 — 다솜 카드 ✅ 해결됨 · ↩️ 미해결로 되돌리기",
               s["card"]["id"] == "cs1" and s["card"]["chip"] == "✅ 해결됨" and s["bar"][0]["text"] == "↩️ 미해결로 되돌리기", (s["card"], s["bar"]))
            page2.click("#csbClose"); page2.wait_for_timeout(300)
            ok("I4 콘솔 오류 0", not [e for e in errs2 if "favicon" not in e], errs2[:5])
            ctx2.close()

            errs3 = []
            ctx3, page3 = open_app(b, 390, 844, None, errs3)
            tab(page3, "customers")
            open_board(page3)
            s = snap(page3)
            ok("H1 자료 0 — 🎉 남은 CS가 없어요 · 오늘 아침 미답변 CS가 생기면 여기에 표시돼요 · 전체 삭제 비활성 · 하단 바 없음",
               "남은 CS가 없어요" in s["empty"] and "오늘 아침 미답변 CS가 생기면 여기에 표시돼요" in s["empty"]
               and s["delAllDisabled"] is True and s["bar"] == [] and s["segHidden"], s["empty"])
            ok("H2 빈 화면에 🤖 AI CS·발송요청 정리 보기 버튼", s["legacyBtn"] == "🤖 AI CS·발송요청 정리 보기", s["legacyBtn"])
            page3.screenshot(path=os.path.join(PREVIEW, "v25_390_empty.png"))
            page3.click("#csbLegacyAi"); page3.wait_for_timeout(350)
            s = snap(page3)
            ok("H3 🤖 AI CS·발송요청 정리 보기 → CS 보드 닫히고 기존 #aiCsSheet 열림 (v23 기능 보존)",
               not s["open"] and s["aiSheetOpen"] and "AI CS·발송요청" in txt(page3, "#aiCsTitle"), (s["open"], s["aiSheetOpen"]))
            page3.click("#aiCsX"); page3.wait_for_timeout(250)
            ok("H4 기존 AI CS 보드 ✕ 닫기", snap(page3)["aiSheetOpen"] is False)
            ok("H5 콘솔 오류 0", not [e for e in errs3 if "favicon" not in e], errs3[:5])
            ctx3.close()

            # ── L. 320px ─────────────────────────────────────────────────
            errs4 = []
            ctx4, page4 = open_app(b, 320, 740, seed_script(seed_items(16), "__v25_seed_320"), errs4)
            tab(page4, "customers")
            open_board(page4)
            l4 = layout_check(page4, 320)
            s = snap(page4)
            ok("L1 320px — 가로 넘침 0 · 글자 잘림 0 · 헤더 겹침 0 · 카드가 바 위에 들어감 · 로고 숨김·제목 11.5px",
               l4["sw"] <= 320 and not l4["over"] and not l4["clipped"] and l4["noOverlap"] and l4["cardFits"]
               and l4["logoShown"] is False, l4)
            ok("L2 320px 하단 3칸 — 보류≈86 · 삭제≈48 · 해결 나머지 · 같은 줄 · 잘림 0",
               len(l4["bar"]) == 3 and abs(l4["bar"][0]["w"] - 86) <= 2 and abs(l4["bar"][1]["w"] - 48) <= 2
               and l4["bar"][2]["w"] >= 150 and l4["bar"][0]["y"] == l4["bar"][1]["y"] == l4["bar"][2]["y"]
               and all(x["sw"] <= x["cw"] + 0.5 for x in l4["bar"]), l4["bar"])
            page4.screenshot(path=os.path.join(PREVIEW, "v25_320_single.png"))
            page4.click("#csbDelBtn"); page4.wait_for_timeout(200)
            dlg4 = page4.evaluate(r"""() => {
              const c = document.querySelector('#csbDelConfirm .csb-confirm'); const r = c.getBoundingClientRect();
              const bs = [...document.querySelectorAll('#csbDelConfirm .csb-btn')].map(b => ({ t: b.textContent.trim(), w: Math.round(b.getBoundingClientRect().width), sw: b.scrollWidth, cw: b.clientWidth }));
              return { w: Math.round(r.width), inW: r.left >= 0 && r.right <= window.innerWidth,
                       ch: Math.round(c.scrollHeight), cc: Math.round(c.clientHeight), bs, over: document.documentElement.scrollWidth };
            }""")
            ok("L3 320px 삭제 확인 모달 — 폭 272 · 화면 안 · 버튼 잘림 0 · 넘침 0",
               dlg4["w"] == 272 and dlg4["inW"] and all(b["sw"] <= b["cw"] + 0.5 for b in dlg4["bs"]) and dlg4["over"] <= 320, dlg4)
            page4.screenshot(path=os.path.join(PREVIEW, "v25_320_delete_confirm.png"))
            page4.click("#csbDelCancel"); page4.wait_for_timeout(150)
            page4.click("#csbDoneBtn"); page4.wait_for_timeout(250)
            l4b = layout_check(page4, 320)
            s = snap(page4)
            ok("L4 320px 해결 뒤 — 필터·안내 띠·카드 넘침/잘림 0",
               l4b["sw"] <= 320 and not l4b["over"] and not l4b["clipped"] and l4b["cardFits"] and not s["segHidden"], l4b)
            page4.screenshot(path=os.path.join(PREVIEW, "v25_320_after_solve.png"))
            page4.click("#csbShare"); page4.wait_for_timeout(200)
            sh4 = page4.evaluate(r"""() => { const el = document.querySelector('#csbShareSheet .csb-sheet'); const r = el.getBoundingClientRect();
              return { w: Math.round(r.width), top: Math.round(r.top), sw: document.documentElement.scrollWidth,
                       copy: (() => { const b = document.querySelector('#csbShCopy'); return { sw: b.scrollWidth, cw: b.clientWidth }; })() }; }""")
            ok("L5 320px 전달용 시트 — 화면 안 · 넘침 0 · 복사 버튼 잘림 0", sh4["w"] == 320 and sh4["top"] >= 0 and sh4["sw"] <= 320 and sh4["copy"]["sw"] <= sh4["copy"]["cw"], sh4)
            page4.screenshot(path=os.path.join(PREVIEW, "v25_320_share.png"))
            page4.click("#csbShClose"); page4.wait_for_timeout(150)
            page4.click("#csbDelAll"); page4.wait_for_timeout(200)
            da4 = page4.evaluate(r"""() => { const c = document.querySelector('#csbDelAllConfirm .csb-confirm'); const r = c.getBoundingClientRect();
              const t = document.querySelector('#csbDelAllTitle');
              return { w: Math.round(r.width), inW: r.left >= 0 && r.right <= window.innerWidth, titleH: Math.round(t.getBoundingClientRect().height), titleSw: t.scrollWidth, titleCw: t.clientWidth, over: document.documentElement.scrollWidth }; }""")
            ok("L6 320px 전체 삭제 확인 모달 — 폭 272 · 제목 잘림 0 · 넘침 0", da4["w"] == 272 and da4["inW"] and da4["titleSw"] <= da4["titleCw"] + 0.5 and da4["over"] <= 320, da4)
            page4.screenshot(path=os.path.join(PREVIEW, "v25_320_delete_all_confirm.png"))
            ok("L7 320px 콘솔/페이지 오류 0", not [e for e in errs4 if "favicon" not in e], errs4[:5])
            ctx4.close()

            # ── M. v24 회귀 (390) ────────────────────────────────────────
            errs5 = []
            ctx5, page5 = open_app(b, 390, 844, seed_script(seed_items(2), "__v25_seed_m"), errs5)
            tab(page5, "statement", 700)
            reg = page5.evaluate(r"""() => {
              const rows = [...document.querySelectorAll('#stmtList .stmt .sendrow')];
              return {
                rows: rows.length,
                acts: rows.map(r => [...r.querySelectorAll('button')].map(b => b.getAttribute('data-act'))),
                midW: rows.map(r => { const b = r.querySelectorAll('button')[1]; return b ? Math.round(b.getBoundingClientRect().width) : 0; }),
                colbtn: document.querySelectorAll('#stmtList .colbtn').length,
                colres: document.querySelectorAll('#stmtList .colres').length,
                photoUi: !!document.querySelector('#stmtList .stmt [data-act="photo-cam"]')
              };
            }""")
            ok("M1 v24 2번 탭 — 1줄 3버튼(⚡ 원클릭전송 | ⬇️ 48px | 🤖 AI대행발송 · v23-ai-retry) · 콜라주 UI 0 · 사진 UI 유지",
               reg["rows"] >= 1 and all(a == ["oneclick-send", "photo-download", "ai-send"] or a == ["oneclick-send", "photo-download", "v23-ai-retry"] for a in reg["acts"])
               and all(44 <= w <= 48 for w in reg["midW"]) and reg["colbtn"] == 0 and reg["colres"] == 0 and reg["photoUi"], reg)
            ok("M2 v24 회귀 콘솔 오류 0", not [e for e in errs5 if "favicon" not in e], errs5[:5])
            ctx5.close()
            b.close()
    finally:
        srv.shutdown()

    json.dump({"results": results}, open(os.path.join(LOGS, "test_v25_cs_board_result.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    bad = [r for r in results if not r[1]]
    print(f"\n=== {len(results) - len(bad)}/{len(results)} 통과 ===")
    if bad:
        print("실패:")
        for n, _, d in bad:
            print(" -", n, "—", str(d)[:400])
        raise SystemExit(1)


if __name__ == "__main__":
    main()
