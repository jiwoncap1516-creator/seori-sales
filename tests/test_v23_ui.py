#!/usr/bin/env python3
"""서리놀이터 정산서 v23 — 3번 탭 고객분류표 개편 · 🤖 AI CS·발송요청 보드 · 2번 탭 일괄 AI대행발송/상태 필터

?mock=1 (클라우드 접속 0 · 검사용 localStorage 자료 `seori.aics.mock.v1` · `seori.aiq.mock.v1`).

  A. 정적 — v23 표기 · sw 캐시 seori-sales-v23 · v23 CSS/HTML/JS 마커 ·
     ai_cs_board/latest · ai_send_queue failed/failReason · BIZ_URL(서리놀이터 1:1 채팅 직통) ·
     seori.ui_state.v1 의 stmtAiFilter · custAllOpen
  B. 390px 3번 탭 — 상단 반 가르기 두 칸(동일 폭) · 접힘 바(전체 손님 숨김) ·
     AI 분류 카드 7명(발송요청 4 · 입금확인 3) · 개별 체크(cjSel) · 주소·전화 · 📋 복사 ·
     하단 바(전체 선택 · CJ 송장 엑셀 N건 · 선택 보관 · 보관함) · 넘침/잘림 0
  C. 접힘 바 펼침 → 전체 손님 슬림 카드(14명) · 검색은 두 목록 함께 · 다시 접기 · 펼침 상태 reload 유지
  D. 🤖 AI CS·발송요청 시트 — 큰 2칸 · 5분류 칩(3/6/2/2/0) · 13개 항목 · 하단 📤 카카오톡 공유하기
     (navigator.share 있으면 공유 창 · 없으면 정리본 클립보드 복사)
  E. 390px 2번 탭 — 스티키 툴바(검색바·전체 선택·선택 AI대행발송·필터 칩·요청 배너) ·
     카드 이름 옆 체크박스 + 상태 배지(✅ 발송완료 / ⚠️ 발송못함 · 대화방 없음 / ⏳ 요청됨) ·
     ⚠️ 못함 카드 🔄 AI 재발송 → ⏳ 요청됨 · 상태 필터 칩 · 선택 AI대행발송(못함 손님 재요청) ·
     필터 reload 유지(stmtAiFilter)
  F. 서버 문서(ai_cs_board/latest)가 없을 때 — AI 카드 0명 안내 · 시트에 ai_send_queue 현황 + 안내 문구
  G. 320px — 3번 탭 · 2번 탭 툴바 · AI CS 시트 넘침/잘림 0 · 콘솔 오류 0

실행:
  LD_LIBRARY_PATH=/workspace/.pwlibs/root/usr/lib/x86_64-linux-gnu:/workspace/.pwlibs/root/usr/lib \\
    python3 tests/test_v23_ui.py
"""
import datetime
import http.server
import json
import os
import threading

from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PREVIEW = os.path.join(ROOT, "_test", "v23")
LOGS = os.path.join(ROOT, "tests", "logs")
PORT = 8879
BASE = f"http://127.0.0.1:{PORT}"
URL = BASE + "/index.html?mock=1"

KST = datetime.timezone(datetime.timedelta(hours=9))
_T = datetime.datetime.now(KST).date()
T = _T.strftime("%Y-%m-%d")
WD_KO = ["일", "월", "화", "수", "목", "금", "토"]
T_MD_WD = f"{_T.month}/{_T.day} {WD_KO[(_T.weekday() + 1) % 7]}"

results = []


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
  try { if (sessionStorage.getItem('__seori_seeded_v23')) return; sessionStorage.setItem('__seori_seeded_v23', '1'); } catch (e) {}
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
  ent('e14', 14, '제퍼링', '제니퍼~리✨️제퍼링', 45000, '19:40');
  ent('e15', 15, '제퍼링', '제니퍼~리✨️제퍼링', 32000, '19:41');
  ent('e5', 5, '딸기', '딸기박매경', 51000, '20:10');
  ent('e6', 6, '미민들레', '김은미민들레', 13000, '21:50');
  ent('e7', 7, '서바이버', '서바이버이경옥', 33000, '19:30');
  ent('e8', 8, '인간수면제', '', 45000, '17:50');
  ent('e9', 9, '일광화', '', 20000, '17:00');
  ent('e10', 10, '강현희', '', 28000, '17:02');
  ent('e11', 11, '소연', '', 38000, '21:00');
  ent('e12', 12, '이가을', '', 19000, '22:00');
  ent('e13', 13, '화령', '', 25000, '22:10');
  ent('e1', 1, '마미', '', 15000, '01:00');
  ent('e2', 2, '스텔라', '스텔라', 8000, '01:10');
  ent('e3', 3, '왕자', '공주', 12000, '01:15');
  localStorage.setItem('seori.dayclose.v1.recs', '[]');
  localStorage.setItem('seori.dayclose.v1.recsUp', '1000');

  /* 📒 고객 주소록 — 제퍼링 · 딸기 (AI 카드 주소·전화 자동 연결) */
  localStorage.setItem('seori.addrdb.v1.test_jeffering', JSON.stringify({
    name: '제퍼링', phone: '010-5382-4835', addr: '서울 서초구 잠원동 70 신반포4차 201동 909호',
    kakao: '제니퍼~리✨️제퍼링', ts: TODAY + 'T10:00:00Z', updatedAt: 1000
  }));
  localStorage.setItem('seori.addrdb.v1.test_straw', JSON.stringify({
    name: '딸기', phone: '010-2344-8416', addr: '부산 수영구 수영로487번길 19-1 1층 마당 안쪽 현관 앞',
    kakao: '딸기박매경', ts: TODAY + 'T10:00:00Z', updatedAt: 1000
  }));

  /* 🤖 ai_cs_board/latest 검사용 문서 — 시안 씨앗 그대로 */
  var board = {
    date: TODAY, since: '17:00', updatedAt: Date.now(), channel: '서리놀이터 카톡 채널',
    customers: [
      { name: '제퍼링', tiktok: '제퍼링', kakao: '제니퍼~리✨️제퍼링', status: 'ship', subs: [], note: '19:44 · 택포 입금완 · 바로배송 요청' },
      { name: '딸기', status: 'ship', subs: ['🧺 합배송'], note: '51,000원 + 택배비 4,000원 입금확인 · 합배송 요청' },
      { name: '미민들레', status: 'ship', subs: ['⏰ 월요일 출고'], note: '13,000원 입금 캡처 있음 · 월요일(21일) 출고 부탁' },
      { name: '서바이버', status: 'ship', subs: [], note: '33,000원 입금 · 배송 부탁' },
      { name: '인간수면제', status: 'pay', subs: [], note: '"오늘 주문한 4만5천원 입완" · 캡처 없음' },
      { name: '일광화', status: 'pay', subs: [], note: '"입완" · 금액·캡처 없음' },
      { name: '강현희', status: 'pay', subs: ['🧺 합배송'], note: '"합배가능한거죵?" · 입금 확인 필요' }
    ],
    cs: {
      ship: [
        { name: '제퍼링', who: '틱톡 제퍼링 · 카톡 제니퍼~리✨️제퍼링', addr: '서울 서초구 잠원동 70 신반포4차 201동 909호', phone: '010-5382-4835', msg: '"택포입완이욤~~^ 바로배송해주세욤~~~~^"', time: '19:44' },
        { name: '이경옥', who: '틱톡 서바이버 · 카톡 서바이버이경옥', msg: '"33,000원 입금했습니다. 배송 부탁드립니다."', time: '19:35' },
        { name: '김은미', who: '틱톡 미민들레 · 카톡 김은미민들레', msg: '입금 캡처 보냄 · "월요일(21일) 출고 부탁드려요~^^"', time: '21:59' }
      ],
      pay: [
        { name: '김혜경', who: '틱톡 인간수면제', msg: '"오늘 주문한 4만5천원 입완 했습니다" · 캡처 없음', time: '17:55' },
        { name: '김정미', who: '틱톡 일광화', msg: '"입완" · 금액·캡처 없음', time: '17:00' },
        { name: '김은미', who: '틱톡 미민들레 · 카톡 김은미민들레', msg: '13,000원 입완 · 캡처 있음', time: '21:57' },
        { name: '제퍼링', msg: '"택포입완이욤" · 금액 미기재', time: '19:44' },
        { name: '이경옥', who: '틱톡 서바이버', msg: '33,000원 입금 · 캡처 없음', time: '19:35' },
        { name: '박매경', who: '틱톡 딸기', msg: '합 51,000원 + 택배비 4,000원 기결제', time: '20:21' }
      ],
      combine: [
        { name: '박매경', who: '틱톡 딸기 · 카톡 딸기박매경', addr: '부산 수영구 수영로487번길 19-1 1층 마당 안쪽 현관 앞', phone: '010-2344-8416', msg: '"합 5.1 합배송 요청"', time: '20:13' },
        { name: '강현희', msg: '"합배가능한거죵?"', time: '17:02' }
      ],
      nego: [
        { name: '정임순', who: '틱톡 다솜', msg: '"진도 머플러 3.0인데 3.5라네요 3.0에 해주세요~~"', time: '19:19' },
        { name: '장한솔', who: '틱톡 라미', msg: '"째끔 더 저렴히는 안되겠쥬?"', time: '18:10' }
      ],
      cancel: []
    }
  };
  localStorage.setItem('seori.aics.mock.v1', JSON.stringify(board));

  /* 🤖 ai_send_queue 검사용 — 제퍼링 ✅ 발송완료 · 소연 ⚠️ 발송못함 · 이가을/화령 ⏳ 요청됨 */
  var now = Date.now();
  var queue = [
    { key: TODAY + '|g:e14', name: '제퍼링', status: 'sent', requestedAt: now - 900000, sentAt: now - 800000, updatedAt: now - 800000, total: 81000, count: 2 },
    { key: TODAY + '|g:e11', name: '소연', status: 'failed', requestedAt: now - 600000, failedAt: now - 580000, updatedAt: now - 580000, failReason: '대화방 없음', total: 42000, count: 1 },
    { key: TODAY + '|g:e12', name: '이가을', status: 'requested', requestedAt: now - 300000, updatedAt: now - 300000, total: 23000, count: 1 },
    { key: TODAY + '|g:e13', name: '화령', status: 'requested', requestedAt: now - 200000, updatedAt: now - 200000, total: 29000, count: 1 }
  ];
  localStorage.setItem('seori.aiq.mock.v1', JSON.stringify(queue));
})();
"""


def unlock(page, pin="1515"):
    page.wait_for_timeout(300)
    if page.evaluate("() => !document.querySelector('#pinGate') || document.querySelector('#pinGate').hidden"):
        return
    for d in pin:
        page.click(f'#keypad .key[data-k="{d}"]')
    page.click("#pinOk")
    page.wait_for_function("() => document.querySelector('#pinGate').hidden", timeout=6000)
    page.wait_for_timeout(300)


def tab(page, name, wait=500):
    page.click(f".tabbar .tb[data-tab='{name}']")
    page.wait_for_timeout(wait)


def toast_text(page):
    return page.evaluate("() => { const el = document.querySelector('#toast'); return el ? el.textContent : ''; }")


def open_legacy_ai_cs(page):
    """v25 부터 3번 탭 🤖 AI CS·발송요청 버튼은 CS 확인 보드(#csBoard)를 연다.
    v23 검사에는 cs_items 검사 자료가 없어 빈 보드가 뜨고, 빈 보드의
    '🤖 AI CS·발송요청 정리 보기' 버튼으로 기존 #aiCsSheet(v23 AI CS·발송요청 보드)를 연다 — v23 기능 보존 검사."""
    page.click("#btnAiCs")
    page.wait_for_timeout(400)
    if page.evaluate("() => { const s = document.querySelector('#aiCsSheet'); return !!(s && s.hidden); }"):
        page.click("#csbLegacyAi")
        page.wait_for_timeout(400)


def fit(page):
    return page.evaluate(r"""() => {
      const de = document.documentElement;
      const over = [];
      document.querySelectorAll('body *').forEach(el => {
        const r = el.getBoundingClientRect();
        if (r.width === 0 || r.height === 0) return;
        if (getComputedStyle(el).visibility === 'hidden') return;
        if (el.closest('#aiCsSheet') && document.querySelector('#aiCsSheet').hidden) return;
        if (r.right > window.innerWidth + 1.5 && !el.closest('.tabbar') && !el.closest('.photo-strip'))
          over.push((el.id ? '#' + el.id : el.className || el.tagName) + ':' + Math.round(r.right));
        if (r.left < -1.5 && !el.closest('.tabbar') && !el.closest('.photo-strip'))
          over.push('L:' + (el.id ? '#' + el.id : el.className || el.tagName) + ':' + Math.round(r.left));
      });
      return { sw: de.scrollWidth, iw: window.innerWidth, over: over.slice(0, 8) };
    }""")


def clipped(page, sels):
    """[{"sel":..., "text":...}] 글자가 잘렸는지 (scrollWidth > clientWidth + 0.5)"""
    return page.evaluate(r"""(sels) => {
      const out = [];
      sels.forEach(s => {
        document.querySelectorAll(s).forEach(el => {
          if (el.offsetParent === null) return;
          if (el.scrollWidth > el.clientWidth + 0.5)
            out.push({ sel: s, text: (el.textContent || '').trim().slice(0, 30), sw: el.scrollWidth, cw: el.clientWidth });
        });
      });
      return out.slice(0, 10);
    }""", sels)


def tab3_state(page):
    return page.evaluate(r"""() => {
      const t = (el) => el ? el.textContent.replace(/\s+/g, ' ').trim() : '';
      const q = (s) => document.querySelector(s);
      const qa = (s) => [...document.querySelectorAll(s)];
      return {
        dbCount: t(q('#dbCount')), aiCsCount: t(q('#aiCsCount')),
        foldTxt: t(q('#btnFoldAll')), foldExpanded: q('#btnFoldAll') ? q('#btnFoldAll').getAttribute('aria-expanded') : null,
        foldArrow: t(q('#foldAllGo')), foldN: t(q('#foldAllN')),
        allWrapHidden: q('#custAllWrap') ? q('#custAllWrap').hidden : null,
        allCards: qa('#custAllList .cust').length,
        aiCountTxt: t(q('#aiCardCount')), aiCardCount: t(q('#aiCardCount')), custCount: t(q('#custCount')),
        aiCards: qa('#custList .cust').map(c => ({
          name: t(c.querySelector('.cust-name')),
          stat: t(c.querySelector('.v23stat')), statCls: (c.querySelector('.v23stat') || {}).className || '',
          nos: [...c.querySelectorAll('.v23nos .cn')].map(x => t(x)),
          total: t(c.querySelector('.v23total b')),
          addr: t(c.querySelector('.v23addr-t')), tel: t(c.querySelector('.v23tel')),
          noaddr: t(c.querySelector('.v23noaddr')),
          note: t(c.querySelector('.v23ai-note')),
          subs: [...c.querySelectorAll('.v23sub')].map(x => t(x)),
          copy: t(c.querySelector('.v23copy')),
          checked: !!(c.querySelector('.ckin') && c.querySelector('.ckin').checked),
          cls: c.className
        })),
        empty: t(q('#custList .empty')),
        cjGo: t(q('#cjGo')), cjGoDisabled: q('#cjGo') ? q('#cjGo').disabled : null,
        keepDisabled: q('#cjSelKeep') ? q('#cjSelKeep').disabled : null,
        delHidden: q('#cjSelDel') ? q('#cjSelDel').hidden : null,
        undoHidden: q('#cjCardUndo') ? q('#cjCardUndo').hidden : null,
        archTxt: t(q('#cjArchive')),
        sbarN: t(q('#custSbarN')), nohit: !!q('#custNoHit'),
        topCells: qa('#tab-customers .v23top .dbopen').map(b => ({ w: Math.round(b.getBoundingClientRect().width), x: Math.round(b.getBoundingClientRect().x), txt: t(b) })),
        sw: document.documentElement.scrollWidth
      };
    }""")


def sheet_state(page):
    return page.evaluate(r"""() => {
      const t = (el) => el ? el.textContent.replace(/\s+/g, ' ').trim() : '';
      const q = (s) => document.querySelector(s);
      const sh = q('#aiCsSheet');
      return {
        hidden: !sh || sh.hidden,
        cnt: t(q('#aiCsSheetCnt')), sub: t(q('#aiCsSub')),
        big: [...document.querySelectorAll('#aiCsBody .v23cs-big > div')].map(d => ({ cls: d.className, txt: t(d), k: t(d.querySelector('span')), n: t(d.querySelector('b')), names: t(d.querySelector('small')) })),
        chips: [...document.querySelectorAll('#aiCsBody .v23cs-chip')].map(c => t(c)),
        secHeads: [...document.querySelectorAll('#aiCsBody .v23cs-sec-h')].map(h => t(h)),
        items: [...document.querySelectorAll('#aiCsBody .v23cs-item')].map(i => t(i)),
        empty: [...document.querySelectorAll('#aiCsBody .v23cs-empty')].map(e => t(e)),
        note: t(q('#aiCsBody .v23cs-note')),
        share: q('#aiShare') ? (() => { const r = q('#aiShare').getBoundingClientRect(); return { txt: t(q('#aiShare')), top: Math.round(r.top), bottom: Math.round(r.bottom), w: Math.round(r.width) }; })() : null,
        sheet: q('#aiCsSheet .sheet') ? (() => { const r = q('#aiCsSheet .sheet').getBoundingClientRect(); return { x: Math.round(r.x), w: Math.round(r.width), top: Math.round(r.top), bottom: Math.round(r.bottom) }; })() : null,
        subScroll: q('#aiCsBody') ? { sw: q('#aiCsBody').scrollWidth, cw: q('#aiCsBody').clientWidth, sh: q('#aiCsBody').scrollHeight, ch: q('#aiCsBody').clientHeight } : null
      };
    }""")


def stmt_state(page):
    return page.evaluate(r"""() => {
      const t = (el) => el ? el.textContent.replace(/\s+/g, ' ').trim() : '';
      const q = (s) => document.querySelector(s);
      const qa = (s) => [...document.querySelectorAll(s)];
      const cards = qa('#stmtList .stmt').map(c => {
        const btn = [...c.querySelectorAll('.sendrow button')];
        const bd = c.querySelector('.v23aistat');
        return {
          name: t(c.querySelector('.cust-name')),
          checked: !!(c.querySelector('.stmtck') && c.querySelector('.stmtck').checked),
          hasCk: !!c.querySelector('.stmtck'),
          badge: t(bd), badgeCls: bd ? bd.className : '',
          buttons: btn.map(b => ({ act: b.getAttribute('data-act'), text: t(b), cls: b.className })),
          aq: c.querySelector('.aiq') ? { cls: c.querySelector('.aiq').className, text: t(c.querySelector('.aiq')) } : null,
          headRow: (() => { const n = c.querySelector('.cust-name'), b = c.querySelector('.v23aistat'); if (!n || !b) return null;
            const rn = n.getBoundingClientRect(), rb = b.getBoundingClientRect(); return Math.round(rb.top - rn.top); })()
        };
      });
      const sbar = q('#stmtSbar'), top = q('#stmtTop'), bulk = q('.v23bulk'), chips = q('#stmtFilter'), ban = q('#aiBanner');
      const rr = (el) => el ? el.getBoundingClientRect() : null;
      return {
        cards,
        n: cards.length,
        chips: qa('#stmtFilter .v23fchip').map(b => ({ f: b.getAttribute('data-aifilter'), text: t(b), on: b.classList.contains('on'), pressed: b.getAttribute('aria-pressed') })),
        counts: { all: t(q('#fAll')), sent: t(q('#fSent')), fail: t(q('#fFail')), wait: t(q('#fWait')) },
        bulkDisabled: q('#stmtBulkAi') ? q('#stmtBulkAi').disabled : null,
        bulkTxt: t(q('#stmtBulkAi')),
        allPressed: q('#stmtAll') ? q('#stmtAll').getAttribute('aria-pressed') : null,
        allTxt: t(q('#stmtAll')),
        banner: { hidden: !ban || ban.hidden, title: t(q('#aiBannerTitle')), sub: t(q('#aiBannerSub')) },
        sticky: top ? { pos: getComputedStyle(top).position, top: getComputedStyle(top).top, inStmtTop: !!(sbar && top.contains(sbar)), containsBulk: !!(bulk && top.contains(bulk)), containsChips: !!(chips && top.contains(chips)), containsBanner: !!(ban && top.contains(ban)) } : null,
        rects: (() => { const a = rr(sbar), b = rr(bulk), c = rr(chips), d = rr(ban); return {
          sbarBottom: a ? Math.round(a.bottom) : null, bulkTop: b ? Math.round(b.top) : null, bulkBottom: b ? Math.round(b.bottom) : null,
          chipsTop: c ? Math.round(c.top) : null, chipsBottom: c ? Math.round(c.bottom) : null, banTop: d && ban && !ban.hidden ? Math.round(d.top) : null, banBottom: d && ban && !ban.hidden ? Math.round(d.bottom) : null,
          firstCardTop: cards.length ? Math.round(q('#stmtList .stmt').getBoundingClientRect().top) : null }; })(),
        sbarH: sbar ? Math.round(sbar.getBoundingClientRect().height) : null,
        sbarPos: sbar ? getComputedStyle(sbar).position : null,
        sbarTopCss: sbar ? getComputedStyle(sbar).top : null,
        empty: t(q('#stmtList .empty')),
        sbarN: t(q('#stmtSbarN')), sw: document.documentElement.scrollWidth
      };
    }""")


def click_card_btn(page, name, sel):
    page.evaluate(r"""([name, sel]) => {
      const c = Array.from(document.querySelectorAll('#stmtList .stmt')).find(x => x.querySelector('.cust-name').textContent.trim() === name);
      if (!c) throw new Error('no card ' + name);
      const b = c.querySelector(sel);
      if (!b) throw new Error('no ' + sel + ' in ' + name);
      b.click();
    }""", [name, sel])


def open_app(browser, width=390, height=844, errs=None, extra=None):
    ctx = browser.new_context(viewport={"width": width, "height": height}, device_scale_factor=2,
                              locale="ko-KR", timezone_id="Asia/Seoul", service_workers="block",
                              permissions=["clipboard-read", "clipboard-write"], accept_downloads=True)
    ctx.add_init_script(SEED)
    if extra:
        ctx.add_init_script(extra)
    page = ctx.new_page()
    if errs is not None:
        page.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
    page.goto(URL, wait_until="load")
    unlock(page)
    page.wait_for_timeout(300)
    return ctx, page


def shot(page, name):
    p = os.path.join(PREVIEW, name)
    page.screenshot(path=p)
    print("SHOT", p)
    return p


def main():
    for d in (PREVIEW, LOGS):
        os.makedirs(d, exist_ok=True)
    src = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()
    sw = open(os.path.join(ROOT, "sw.js"), encoding="utf-8").read()

    # ═══════════════════════════════════════════════════════════════════
    # A. 정적 검사
    # ═══════════════════════════════════════════════════════════════════
    print("\n===== A. 정적 검사 =====")
    ok("정적 — index.html v29 표기 (data-ver · meta app-version · 주석)",
       'data-ver="v29"' in src and '<meta name="app-version" content="v29">' in src and "서리놀이터 정산서 v29" in src)
    ok("정적 — sw.js 캐시 seori-sales-v29 · 옛 캐시 없음 · v14 아이콘 ASSETS 유지",
       "const CACHE = 'seori-sales-v29';" in sw
       and all(f"seori-sales-v{n}" not in sw for n in (28, 27, 26, 25, 24, 23, 22, 21, 20, 19, 18, 17, 16, 15, 14))
       and all(f"'./{f}?v=14'" in sw for f in ["manifest.webmanifest", "icon-192.png", "icon-512.png", "icon-512-maskable.png", "icon-180.png"]))
    ok("정적 — v23 3번 탭 마커 (반 가르기 · 접힘 바 · AI 분류 카드 · 📋 복사 · cjSel 공유)",
       all(x in src for x in ['id="btnAiCs"', 'class="v23top"', 'id="btnFoldAll"', 'id="custAllWrap"', 'id="custAllList"',
                              'id="aiCardCount"', 'id="foldAllN"', 'class="v23copy"', 'data-act="v23-copy"',
                              "📋 복사", 'class="ckin" data-pick=']))
    ok("정적 — v23 2번 탭 마커 (스티키 툴바 · 전체 선택 · 선택 AI대행발송 · 필터 칩 4개 · 배지 클래스 · 🔄 AI 재발송)",
       all(x in src for x in ['id="stmtTop"', 'class="v23stmt-sticky"', 'id="stmtAll"', 'id="stmtBulkAi"', 'id="stmtFilter"',
                              'data-aifilter="all"', 'data-aifilter="sent"', 'data-aifilter="failed"', 'data-aifilter="requested"',
                              'id="fAll"', 'id="fSent"', 'id="fFail"', 'id="fWait"', 'class="stmtck"', 'class="v23aistat',
                              'data-act="v23-ai-retry"', "🔄 AI 재발송", "⚠️ 발송못함 · ", "⏳ 요청됨", "✅ 발송완료"]))
    ok("정적 — 🤖 AI CS·발송요청 시트 · ai_cs_board/latest · ai_send_queue 결합 · 📤 카카오톡 공유하기(navigator.share + 클립보드)",
       all(x in src for x in ['id="aiCsSheet"', 'id="aiCsBody"', 'id="aiShare"', "var AICS_COL = 'ai_cs_board';",
                              "var AICS_DOC = 'latest';", "function aiBoardWatch()", "function renderAiCs()",
                              "function aiBoardShareText()", "navigator.share({ title: '서리놀이터 AI CS·발송요청', text: text })",
                              "📋 정리본 복사됨 · 카톡에 붙여넣어 공유하세요", "📤 카카오톡 공유하기",
                              "오늘 CS 정리 문서가 아직 없어요"]))
    ok("정적 — ⚡ 원클릭전송 주소 = 서리놀이터 1:1 채팅 목록 직통 · window.open(BIZ_URL, '_blank', 'noopener') 유지",
       "var BIZ_URL = 'https://business.kakao.com/space/10180313/channel/_rxlxaxln/chats';" in src
       and "window.open(BIZ_URL, '_blank', 'noopener')" in src
       and "toastLinkToast(msg, BIZ_URL, '👉 비즈파트너 열기')" in src)
    ok("정적 — seori.ui_state.v1 에 stmtAiFilter · custAllOpen 저장/복원",
       "stmtAiFilter: V23_FILTER" in src and "custAllOpen: !!CUST_ALL_OPEN" in src
       and "saved.stmtAiFilter" in src and "typeof saved.custAllOpen === 'boolean'" in src)
    ok("정적 — ai_send_queue failed/failReason 분기 · 문서 필드 유지(key·date·name·text·total·count·photoCount·status·requestedAt)",
       "rq.status || 'requested') === 'failed'" in src and "rq.failReason || '대화방 없음'" in src
       and "failReason = df" in src and "key: pk," in src and "photoCount: n," in src)
    ok("정적 — v22 기능 마커 유지 (원클릭전송 · AI대행발송 · photo_items · 960px/JPEG 0.72 · onSnapshot)",
       all(x in src for x in ['data-act="oneclick-send"', 'data-act="ai-send"', "var PH_CLOUD_COL = 'photo_items';",
                              'var PH_MAX_SIDE = 960;', 'var PH_JPEG_Q = 0.72;', "function aiAskCancel(", "function aiWatch()"])
       and src.count("fs.onSnapshot") >= 8)
    ok("정적 — v21/v20 기능 마커 유지 (ui_state · .sbar sticky · v14 아이콘 ?v=14)",
       all(x in src for x in ["var UI_KEY = 'seori.ui_state.v1';", ".sbar{", "position:-webkit-sticky;position:sticky;top:0;z-index:16;",
                              "./manifest.webmanifest?v=14", "./icon-180.png?v=14"]))
    ok("정적 — ?mock=1 검사용 localStorage 자료(seori.aics.mock.v1 · seori.aiq.mock.v1) 는 MOCK 에서만",
       "seori.aics.mock.v1" in src and "seori.aiq.mock.v1" in src and "function v23MockQueueLoad()" in src)

    srv = serve()
    report = {}
    try:
        with sync_playwright() as p:
            b = p.chromium.launch(args=["--no-sandbox"])

            # ═══════════════════════════════════════════════════════════
            # B~E. 390px — 3번 탭 · 시트 · 2번 탭
            # ═══════════════════════════════════════════════════════════
            errs = []
            ctx, page = open_app(b, 390, 844, errs=errs)
            try:
                # ── B. 3번 탭 ─────────────────────────────────────────
                print("\n===== B. 390px — 3번 탭 (고객분류표 개편) =====")
                tab(page, "customers", 600)
                s3 = tab3_state(page)
                report["tab3_390"] = {"top": s3["topCells"], "aiCards": len(s3["aiCards"])}
                ok("390 3번 탭 — 상단 노란 바 반 가르기 두 칸 (📒 고객 주소록 2명 | 🤖 AI CS·발송요청 7건 · 같은 폭)",
                   len(s3["topCells"]) == 2 and "고객 주소록" in s3["topCells"][0]["txt"] and "2명" in s3["topCells"][0]["txt"]
                   and "AI CS·발송요청" in s3["topCells"][1]["txt"] and "7건" in s3["topCells"][1]["txt"]
                   and abs(s3["topCells"][0]["w"] - s3["topCells"][1]["w"]) <= 1
                   and s3["topCells"][0]["x"] < s3["topCells"][1]["x"], s3["topCells"])
                ok("390 3번 탭 — 상단 두 칸 라벨 잘림 0 (텍스트 넘침 없음)",
                   not clipped(page, ["#btnAddrDB .db-t", "#btnAddrDB .db-n", "#btnAiCs .db-t", "#btnAiCs .db-n"]),
                   clipped(page, ["#btnAddrDB .db-t", "#btnAiCs .db-t"]))
                ok("390 3번 탭 — 평소 전체 손님(13명)은 접혀 있음 (전체 손님 보기 (13명) ▾ · aria-expanded=false · #custAllWrap hidden)",
                   s3["foldExpanded"] == "false" and s3["allWrapHidden"] is True and s3["foldN"] == "13명"
                   and s3["allCards"] == 13 and "전체 손님 보기" in s3["foldTxt"] and s3["foldArrow"] == "▾"
                   and "▾" in s3["foldTxt"], (s3["foldTxt"], s3["foldN"], s3["allWrapHidden"], s3["allCards"]))
                names3 = [c["name"] for c in s3["aiCards"]]
                ok("390 3번 탭 — AI 분류 카드 7명 (문서 순서: 제퍼링 · 딸기 · 미민들레 · 서바이버 · 인간수면제 · 일광화 · 강현희) · 헤더 7명",
                   names3 == ["제퍼링", "딸기", "미민들레", "서바이버", "인간수면제", "일광화", "강현희"]
                   and s3["aiCountTxt"] == "7명" and s3["custCount"] == "13명", (names3, s3["aiCountTxt"]))
                by3 = {c["name"]: c for c in s3["aiCards"]}
                ok("390 AI 카드 — 상태 배지 📦 발송요청(4명: 초록 ship) · 💰 입금확인(3명: 골드 pay)",
                   all(("발송요청" in by3[n]["stat"] and "ship" in by3[n]["statCls"]) for n in ["제퍼링", "딸기", "미민들레", "서바이버"])
                   and all(("입금확인" in by3[n]["stat"] and "pay" in by3[n]["statCls"]) for n in ["인간수면제", "일광화", "강현희"]),
                   [(c["name"], c["stat"], c["statCls"]) for c in s3["aiCards"]])
                ok("390 AI 카드 — 구매목록 #N (금액) · 합계 · 보조칩(🧺 합배송 / ⏰ 월요일 출고) · 한 줄 메모",
                   by3["제퍼링"]["nos"] == ["#14(45,000)", "#15(32,000)"] and by3["제퍼링"]["total"] == "77,000원"
                   and "합배송" in " ".join(by3["딸기"]["subs"]) and "월요일 출고" in " ".join(by3["미민들레"]["subs"])
                   and "택포 입금완" in by3["제퍼링"]["note"], by3["제퍼링"])
                ok("390 AI 카드 — 주소록 연결 손님은 주소·전화 크게 (제퍼링 · 딸기) · 미등록은 골드 점선 안내",
                   by3["제퍼링"]["addr"] == "서울 서초구 잠원동 70 신반포4차 201동 909호" and by3["제퍼링"]["tel"] == "010-5382-4835"
                   and "부산 수영구" in by3["딸기"]["addr"] and "주소 없음" in by3["인간수면제"]["noaddr"]
                   and not by3["인간수면제"]["addr"], (by3["제퍼링"]["addr"], by3["인간수면제"]["noaddr"]))
                ok("390 AI 카드 — 📋 복사 버튼 · 개별 체크박스(.ckin, cjSel 공유) · 하단 바(전체 선택 · CJ 송장 엑셀 (0건) · 선택 보관 · 보관함)",
                   all(c["copy"] == "📋 복사" for c in s3["aiCards"])
                   and s3["cjGo"] == "📥 CJ 송장 엑셀 (0건)" and s3["cjGoDisabled"] is True and s3["keepDisabled"] is True
                   and s3["delHidden"] is True and s3["undoHidden"] is True and "보관함" in s3["archTxt"]
                   and page.evaluate("() => document.querySelectorAll('#custList .cust .pick .ckin').length") == 7)
                f3 = fit(page)
                ok("390 3번 탭 가로 넘침 0 · 카드 밖으로 넘친 자식 0", f3["sw"] <= 390 and not f3["over"], f3)
                shot(page, "v23_local_390_tab3_ai_cards.png")

                # 📋 복사 — 제퍼링
                page.evaluate(r"""() => { const c = document.querySelector('#custList .cust'); c.querySelector('.v23copy').click(); }""")
                page.wait_for_timeout(400)
                clip = page.evaluate("() => navigator.clipboard.readText()")
                ok("📋 복사(제퍼링) — 클립보드 = 이름 / #14 · #15 (합계 77,000원) / 주소 / 전화번호 4줄",
                   clip == "제퍼링\n#14 45,000원 · #15 32,000원 (합계 77,000원)\n서울 서초구 잠원동 70 신반포4차 201동 909호\n010-5382-4835", repr(clip))
                ok("📋 복사 — 버튼이 ✅ 복사됨! 로 바뀌고 토스트 '📋 제퍼링 정보 복사됨 · 바로 붙여넣기 하세요'",
                   page.evaluate("() => document.querySelector('#custList .cust .v23copy').textContent.trim()") == "✅ 복사됨!"
                   and "제퍼링 정보 복사됨" in toast_text(page), (toast_text(page),))
                page.wait_for_timeout(1400)
                ok("📋 복사 — 1.5초 뒤 📋 복사 로 원복",
                   page.evaluate("() => document.querySelector('#custList .cust .v23copy').textContent.trim()") == "📋 복사")
                # 주소 없는 손님 복사
                page.evaluate(r"""() => { const c = Array.from(document.querySelectorAll('#custList .cust')).find(x => x.querySelector('.cust-name').textContent.trim() === '인간수면제'); c.querySelector('.v23copy').click(); }""")
                page.wait_for_timeout(300)
                clip2 = page.evaluate("() => navigator.clipboard.readText()")
                ok("📋 복사(주소 없는 인간수면제) — '주소 없음' 줄 포함",
                   clip2 == "인간수면제\n#8 45,000원 (합계 45,000원)\n주소 없음", repr(clip2))

                # 개별 체크 → CJ 송장 엑셀 건수 (주소 완성만 셈)
                page.evaluate(r"""() => {
                  document.querySelectorAll('#custList .cust .ckin').forEach(inp => {
                    const n = inp.closest('.cust').querySelector('.cust-name').textContent.trim();
                    if (n === '제퍼링' || n === '딸기' || n === '인간수면제') inp.click();
                  });
                }""")
                page.wait_for_timeout(300)
                s3b = tab3_state(page)
                ok("390 AI 카드 체크 3명(제퍼링·딸기·인간수면제) → CJ 송장 엑셀 (2건) · 선택 보관 켜짐 (주소 완성만 셈)",
                   s3b["cjGo"] == "📥 CJ 송장 엑셀 (2건)" and s3b["cjGoDisabled"] is False and s3b["keepDisabled"] is False, s3b["cjGo"])
                page.click("#cjAll")
                page.wait_for_timeout(300)
                s3c = tab3_state(page)
                ok("390 전체 선택 → 보이는 AI 카드 7명 모두 체크 · CJ 송장 엑셀 (2건, 주소 완성 2명)",
                   all(c["checked"] for c in s3c["aiCards"]) and s3c["cjGo"] == "📥 CJ 송장 엑셀 (2건)",
                   ([c["checked"] for c in s3c["aiCards"]], s3c["cjGo"]))
                ok("390 전체 선택 — 접혀 있는 전체 손님 중 앞서 개별 체크한 3명만 동기화 · 나머지는 체크 안 됨 (AI 카드 7명 체크)",
                   page.evaluate("() => document.querySelectorAll('#custAllList .cust .ckin:checked').length") == 3
                   and page.evaluate("() => document.querySelectorAll('#custList .cust .ckin:checked').length") == 7)

                # ── C. 접힘 바 펼침 · 검색 · 다시 접기 · 저장 ─────────
                print("\n===== C. 접힘 바 · 전체 손님 · 검색 · 저장 =====")
                page.evaluate("() => { const f = document.querySelector('#btnFoldAll'); f.scrollIntoView({block:'center'}); f.click(); }")
                page.wait_for_timeout(400)
                s3d = tab3_state(page)
                ok("접힘 바 클릭 → 전체 손님 13명 펼침 (aria-expanded=true · ▴ · #custAllWrap 보임 · 슬림 카드 13장)",
                   s3d["foldExpanded"] == "true" and s3d["allWrapHidden"] is False and s3d["foldArrow"] == "▴"
                   and s3d["allCards"] == 13 and page.evaluate("() => !document.querySelector('#custAllList .cust').hidden"), (s3d["foldExpanded"], s3d["allWrapHidden"]))
                ok("펼침 — 슬림 카드에 기존 고객 카드 기능 그대로 (💾 보관 · 🗑️ 삭제 · 산 상품 · 주소 연결)",
                   page.evaluate("""() => { const c = document.querySelector('#custAllList .cust'); return !!(c.querySelector('[data-act="keep-card"]') && c.querySelector('[data-act="del-card"]') && c.querySelector('.slim-nos')); }"""))
                shot(page, "v23_local_390_tab3_expanded.png")
                # 검색 — 두 목록 함께
                page.fill("#custSearch", "제퍼링")
                page.wait_for_timeout(350)
                s3e = tab3_state(page)
                ok("펼친 상태 검색 `제퍼링` → AI 카드 1장(제퍼링) · 전체 목록에서도 1명만 · 헤더 1명 찾음 · 배지 1명",
                   page.evaluate("() => [...document.querySelectorAll('#custList .cust')].filter(c => !c.hidden).map(c => c.querySelector('.cust-name').textContent.trim())") == ["제퍼링"]
                   and page.evaluate("() => [...document.querySelectorAll('#custAllList .cust')].filter(c => !c.hidden).length") == 1
                   and s3e["custCount"] == "1명 찾음" and s3e["sbarN"] == "1명" and s3e["aiCountTxt"] == "1명", (s3e["custCount"], s3e["sbarN"], s3e["aiCountTxt"]))
                page.fill("#custSearch", "소연")
                page.wait_for_timeout(350)
                s3f = tab3_state(page)
                ok("검색 `소연` → AI 카드 0장 안내(1명 찾음은 전체 목록) · 전체 목록 1명 표시 · nohit 없음",
                   page.evaluate("() => [...document.querySelectorAll('#custList .cust')].filter(c => !c.hidden).length") == 0
                   and page.evaluate("() => [...document.querySelectorAll('#custAllList .cust')].filter(c => !c.hidden).map(c => c.querySelector('.cust-name').textContent.trim())") == ["소연"]
                   and s3f["custCount"] == "1명 찾음" and s3f["nohit"] is False, s3f["custCount"])
                page.fill("#custSearch", "zzzz")
                page.wait_for_timeout(350)
                s3g = tab3_state(page)
                ok("검색 `zzzz` → 0명 · 찾는 손님 없음 안내 · 헤더 0명 찾음 · 배지 0명",
                   s3g["sbarN"] == "0명" and s3g["custCount"] == "0명 찾음" and s3g["nohit"] is True)
                page.click("#custSearchX")
                page.wait_for_timeout(350)
                ok("✕ → 검색어 비움 · AI 카드 7장 · 전체 목록 13명 원복",
                   len(tab3_state(page)["aiCards"]) == 7 and page.evaluate("() => [...document.querySelectorAll('#custAllList .cust')].filter(c => !c.hidden).length") == 13)
                # 펼침 상태 저장 → reload 유지
                stored = page.evaluate("() => JSON.parse(localStorage.getItem('seori.ui_state.v1') || 'null')")
                ok("펼침 상태가 seori.ui_state.v1.custAllOpen=true 로 저장", stored and stored.get("custAllOpen") is True, stored and stored.get("custAllOpen"))
                page.reload(wait_until="load")
                page.wait_for_timeout(500)
                unlock(page)
                page.wait_for_timeout(500)
                s3h = tab3_state(page)
                ok("★ reload 뒤 — 3번 탭 · 전체 손님 펼침 그대로 (custAllOpen 복원 · 전체 목록 13명 보임 · AI 카드 7명)",
                   s3h["foldExpanded"] == "true" and s3h["allWrapHidden"] is False and s3h["allCards"] == 13
                   and len(s3h["aiCards"]) == 7 and page.evaluate("() => !document.querySelector('#tab-customers').hidden"), (s3h["foldExpanded"], s3h["allWrapHidden"]))
                # 다시 접기
                page.evaluate("() => document.querySelector('#btnFoldAll').click()")
                page.wait_for_timeout(300)
                s3i = tab3_state(page)
                ok("다시 접기 → 전체 손님 숨김 (aria-expanded=false · ▾) · custAllOpen=false 저장",
                   s3i["foldExpanded"] == "false" and s3i["allWrapHidden"] is True and s3i["foldArrow"] == "▾"
                   and page.evaluate("() => JSON.parse(localStorage.getItem('seori.ui_state.v1')).custAllOpen") is False)

                # ── D. 🤖 AI CS·발송요청 시트 ──────────────────────────
                print("\n===== D. 🤖 AI CS·발송요청 보드 시트 =====")
                page.evaluate("() => window.scrollTo(0, 0)")
                open_legacy_ai_cs(page)
                page.wait_for_timeout(450)
                sh = sheet_state(page)
                report["sheet_390"] = {"cnt": sh["cnt"], "big": sh["big"], "chips": sh["chips"]}
                ok("시트 열림 — 머리 🤖 AI CS·발송요청 7건 · 부제 오늘(12/19 토) 오후 5시 이후 · ☎ 서리놀이터 카톡 채널",
                   sh["hidden"] is False and sh["cnt"] == "7건"
                   and f"오늘({T_MD_WD})" in sh["sub"] and "오후 5시 이후" in sh["sub"] and "서리놀이터 카톡 채널" in sh["sub"],
                   (sh["cnt"], sh["sub"], T_MD_WD))
                ok("시트 — 큰 2칸 📦 발송요청 4명(제퍼링 · 딸기 · 미민들레 · 서바이버) / 💰 입금확인 3명(인간수면제 · 일광화 · 강현희)",
                   len(sh["big"]) == 2 and sh["big"][0]["k"] == "📦 발송요청" and sh["big"][0]["n"] == "4명"
                   and "제퍼링 · 딸기 · 미민들레 · 서바이버" in sh["big"][0]["names"]
                   and sh["big"][1]["k"] == "💰 입금확인" and sh["big"][1]["n"] == "3명"
                   and "인간수면제 · 일광화 · 강현희" in sh["big"][1]["names"], sh["big"])
                ok("시트 — CS 5분류 칩 (📦 택배 요청 3 · 💰 입금확인 필요 6 · 🧺 합배송 2 · 💸 네고 2 · ✂️ 부분취소 0)",
                   len(sh["chips"]) == 5 and "택배 요청 3" in sh["chips"][0] and "입금확인 필요 6" in sh["chips"][1]
                   and "합배송 2" in sh["chips"][2] and "네고 2" in sh["chips"][3] and "부분취소 0" in sh["chips"][4], sh["chips"])
                ok("시트 — 5개 섹션 머리 (택배(바로배송) 요청 3건 · 입금확인 필요 6건 · 합배송 요청 2건 · 네고 요청 2건 · 부분취소 0건) · 항목 13개",
                   len(sh["secHeads"]) == 5 and "택배(바로배송) 요청3건" in sh["secHeads"][0] and "입금확인 필요6건" in sh["secHeads"][1]
                   and "합배송 요청2건" in sh["secHeads"][2] and "네고 요청2건" in sh["secHeads"][3] and "부분취소0건" in sh["secHeads"][4]
                   and len(sh["items"]) == 13, (sh["secHeads"], len(sh["items"])))
                ok("시트 — 항목에 주소·전화·메시지·시간 (제퍼링 📮 서울 … · ☎️ 010-5382-4835 · 💬 … · 19:44) · 부분취소 빈 안내",
                   any("제퍼링" in it and "서울 서초구 잠원동 70 신반포4차 201동 909호" in it and "010-5382-4835" in it and "19:44" in it for it in sh["items"])
                   and "오늘은 부분취소 요청이 없어요." in sh["empty"], sh["empty"][:3])
                ok("시트 — 하단 고정 📤 카카오톡 공유하기 버튼이 뷰포트 안 (bottom ≤ 844 · 폭 꽉 참) · 시트 가로 넘침 0",
                   sh["share"] and sh["share"]["bottom"] <= 844 and sh["share"]["top"] > 500 and sh["share"]["w"] >= 330
                   and sh["sheet"]["x"] == 0 and sh["sheet"]["w"] == 390 and sh["subScroll"]["sw"] <= sh["subScroll"]["cw"] + 1,
                   (sh["share"], sh["sheet"], sh["subScroll"]))
                shot(page, "v23_local_390_ai_cs_sheet.png")
                # 공유 — navigator.share 없는 기기 → 정리본 클립보드 복사
                page.evaluate("() => { try { Object.defineProperty(navigator, 'share', { value: undefined, configurable: true }); } catch (e) {} }")
                page.click("#aiShare")
                page.wait_for_timeout(400)
                share_clip = page.evaluate("() => navigator.clipboard.readText()")
                ok("📤 공유(navigator.share 없음) — 정리본 클립보드 복사 · 토스트 '📋 정리본 복사됨 · 카톡에 붙여넣어 공유하세요'",
                   share_clip.startswith("[서리놀이터 AI CS·발송요청]") and f"{_T.month}/{_T.day} 오후 5시 이후 정리" in share_clip
                   and "📦 발송요청 4명 — 제퍼링 · 딸기 · 미민들레 · 서바이버" in share_clip
                   and "💰 입금확인 3명 — 인간수면제 · 일광화 · 강현희" in share_clip
                   and "📦 택배 요청 3건 — 제퍼링 · 이경옥 · 김은미" in share_clip and "💰 입금확인 필요 6건" in share_clip
                   and "🧺 합배송 2건 — 박매경 · 강현희" in share_clip and "💸 네고 2건 — 정임순 · 장한솔" in share_clip
                   and "✂️ 부분취소 0건" in share_clip
                   and "정리본 복사됨" in toast_text(page), (share_clip, toast_text(page)))
                # 공유 — navigator.share 있는 기기 → 공유 창
                page.evaluate("() => { window.__shared = null; Object.defineProperty(navigator, 'share', { value: (p) => { window.__shared = p; return Promise.resolve(); }, configurable: true }); }")
                page.click("#aiShare")
                page.wait_for_timeout(350)
                shared = page.evaluate("() => window.__shared")
                ok("📤 공유(navigator.share) — navigator.share({ title:'서리놀이터 AI CS·발송요청', text: 정리본 }) 호출 · 토스트 '📤 카카오톡 공유 창을 열었어요'",
                   shared and shared.get("title") == "서리놀이터 AI CS·발송요청" and shared.get("text", "").startswith("[서리놀이터 AI CS·발송요청]")
                   and "카카오톡 공유 창을 열었어요" in toast_text(page), (shared and shared.get("title"), toast_text(page)))
                page.click("#aiCsX")
                page.wait_for_timeout(250)
                ok("시트 ✕ 닫기 → hidden", sheet_state(page)["hidden"] is True)
                open_legacy_ai_cs(page)
                page.wait_for_timeout(300)
                page.keyboard.press("Escape")
                page.wait_for_timeout(250)
                ok("시트 Escape 닫기 → hidden", sheet_state(page)["hidden"] is True)

                # ── E. 2번 탭 ─────────────────────────────────────────
                print("\n===== E. 390px — 2번 탭 (일괄 AI대행발송 · 상태 필터) =====")
                tab(page, "statement", 600)
                st = stmt_state(page)
                report["tab2_390"] = {"counts": st["counts"], "banner": st["banner"]}
                ok("390 2번 탭 — 스티키 툴바(#stmtTop) 안에 검색바 · 전체 선택 · 선택 AI대행발송 · 필터 칩 · 요청 배너 (겹침 0 순서)",
                   st["sticky"] and st["sticky"]["inStmtTop"] and st["sticky"]["containsBulk"] and st["sticky"]["containsChips"] and st["sticky"]["containsBanner"]
                   and st["sticky"]["pos"] == "sticky" and st["sbarPos"] == "sticky" and st["sbarTopCss"] == "0px" and st["sbarH"] == 40
                   and st["rects"]["sbarBottom"] <= st["rects"]["bulkTop"] + 0.5
                   and st["rects"]["bulkBottom"] <= st["rects"]["chipsTop"] + 0.5
                   and (st["rects"]["banTop"] is None or st["rects"]["chipsBottom"] <= st["rects"]["banTop"] + 0.5)
                   and (st["rects"]["banBottom"] is None or st["rects"]["banBottom"] <= st["rects"]["firstCardTop"] + 0.5),
                   (st["sticky"], st["rects"]))
                ok("390 2번 탭 — 전체 선택 버튼 · 🤖 선택 AI대행발송 (0명) 비활성 · 필터 칩 4칸 (전체 13 | ✅ 성공 1 | ⚠️ 못함 1 | ⏳ 대기 2)",
                   "전체 선택" in st["allTxt"] and "✓" in st["allTxt"] and st["bulkTxt"] == "🤖 선택 AI대행발송 (0명)" and st["bulkDisabled"] is True
                   and st["counts"] == {"all": "13", "sent": "1", "fail": "1", "wait": "2"}
                   and [c["f"] for c in st["chips"]] == ["all", "sent", "failed", "requested"]
                   and st["chips"][0]["on"] is True and st["chips"][0]["pressed"] == "true", (st["counts"], st["bulkTxt"]))
                ok("390 2번 탭 — 요청 배너 보임 (AI대행발송 요청 3건 · 소연 외 2명 · AI가 카톡 채널 1:1로 정산서를 보내 드려요)",
                   st["banner"]["hidden"] is False and "AI대행발송 요청 3건" in st["banner"]["title"]
                   and "AI가 카톡 채널 1:1로 정산서를 보내 드려요" in st["banner"]["sub"], st["banner"])
                by2 = {c["name"]: c for c in st["cards"]}
                ok("390 2번 탭 카드 — 이름 옆 개별 체크박스(.stmtck) 13개 · 카드 수 13",
                   st["n"] == 13 and all(c["hasCk"] for c in st["cards"]))
                ok("390 카드 소연 — ⚠️ 발송못함 · 대화방 없음 배지(이름과 같은 줄) · 버튼 🔄 AI 재발송 · 상태줄 .aiq.fail",
                   "발송못함 · 대화방 없음" in by2["소연"]["badge"] and "fail" in by2["소연"]["badgeCls"]
                   and [b["text"] for b in by2["소연"]["buttons"]] == ["⚡ 원클릭전송", "⬇️", "🔄 AI 재발송"]
                   and by2["소연"]["buttons"][2]["act"] == "v23-ai-retry"
                   and by2["소연"]["aq"] and "fail" in by2["소연"]["aq"]["cls"] and "발송못함 · 대화방 없음" in by2["소연"]["aq"]["text"]
                   and "🔄 AI 재발송" in by2["소연"]["aq"]["text"] and by2["소연"]["headRow"] is not None and abs(by2["소연"]["headRow"]) <= 14,
                   (by2["소연"]["badge"], by2["소연"]["buttons"], by2["소연"]["aq"], by2["소연"]["headRow"]))
                ok("390 카드 이가을 — ⏳ 요청됨 배지 · 버튼 ⏳ AI대행 요청됨 · 상태줄 요청",
                   by2["이가을"]["badge"] == "⏳ 요청됨" and "wait" in by2["이가을"]["badgeCls"]
                   and by2["이가을"]["buttons"][2]["text"] == "⏳ AI대행 요청됨"
                   and by2["이가을"]["aq"] and "요청" in by2["이가을"]["aq"]["text"], (by2["이가을"]["badge"], by2["이가을"]["buttons"]))
                ok("390 카드 제퍼링 — ✅ 발송완료 배지 · 버튼 ✅ AI대행 발송완료 · 상태줄 발송완료(.ok)",
                   by2["제퍼링"]["badge"] == "✅ 발송완료" and "sent" in by2["제퍼링"]["badgeCls"]
                   and by2["제퍼링"]["buttons"][2]["text"] == "✅ AI대행 발송완료"
                   and by2["제퍼링"]["aq"] and "ok" in by2["제퍼링"]["aq"]["cls"] and "발송완료" in by2["제퍼링"]["aq"]["text"],
                   (by2["제퍼링"]["badge"], by2["제퍼링"]["buttons"], by2["제퍼링"]["aq"]))
                ok("390 카드 마미(요청 없음) — 상태 배지 없음 · 버튼 ⚡ 원클릭전송 | 🤖 AI대행발송 · 상태줄 없음",
                   by2["마미"]["badge"] == "" and [b["text"] for b in by2["마미"]["buttons"]] == ["⚡ 원클릭전송", "⬇️", "🤖 AI대행발송"] and by2["마미"]["aq"] is None,
                   (by2["마미"]["badge"], by2["마미"]["buttons"]))
                ok("390 카드 머리 넘침 0 · 툴바 버튼/칩 글자 잘림 0",
                   not clipped(page, ["#stmtAll", "#stmtBulkAi", ".v23fchip", "#aiBannerTitle", ".v23aistat", ".sendrow .btn"]),
                   clipped(page, ["#stmtBulkAi", ".v23fchip", ".v23aistat"]))
                f2 = fit(page)
                ok("390 2번 탭 가로 넘침 0", f2["sw"] <= 390 and not f2["over"], f2)
                shot(page, "v23_local_390_tab2_status.png")

                # 필터: ⚠️ 못함 → 소연 1명
                page.click('#stmtFilter .v23fchip[data-aifilter="failed"]')
                page.wait_for_timeout(350)
                sf = stmt_state(page)
                ok("필터 ⚠️ 못함 → 1명(소연)만 · 칩 on · 배지 1명",
                   sf["n"] == 1 and sf["cards"][0]["name"] == "소연" and [c["on"] for c in sf["chips"]] == [False, False, True, False]
                   and sf["sbarN"] == "1명", ([c["name"] for c in sf["cards"]], sf["sbarN"]))
                # 🔄 AI 재발송 → ⏳ 요청됨 / 못함 1→0 · 대기 2→3
                click_card_btn(page, "소연", '[data-act="v23-ai-retry"]')
                page.wait_for_timeout(450)
                sr = stmt_state(page)
                ok("★ 🔄 AI 재발송 클릭 → 토스트 '🔄 소연 AI대행발송을 다시 요청했어요' · 못함 0 · 대기 3 (건수 즉시 갱신)",
                   "🔄 소연 AI대행발송을 다시 요청했어요" in toast_text(page)
                   and sr["counts"] == {"all": "13", "sent": "1", "fail": "0", "wait": "3"}, (toast_text(page), sr["counts"]))
                ok("못함 필터에 남은 카드 0 → 빈 안내 '⚠️ 못함 손님이 없어요 · 다른 필터를 눌러 보세요'",
                   sr["n"] == 0 and "못함 손님이 없어요" in sr["empty"], (sr["n"], sr["empty"]))
                # 대기 필터 → 3명(이가을 · 화령 · 소연) — 소연 배지 ⏳ 요청됨
                page.click('#stmtFilter .v23fchip[data-aifilter="requested"]')
                page.wait_for_timeout(350)
                sw_ = stmt_state(page)
                ok("필터 ⏳ 대기 → 3명 (이가을 · 화령 · 소연) — 소연 배지 ⏳ 요청됨으로 바뀜 · 버튼 ⏳ AI대행 요청됨",
                   sw_["n"] == 3 and sorted(c["name"] for c in sw_["cards"]) == ["소연", "이가을", "화령"]
                   and [c for c in sw_["cards"] if c["name"] == "소연"][0]["badge"] == "⏳ 요청됨"
                   and [c for c in sw_["cards"] if c["name"] == "소연"][0]["buttons"][2]["text"] == "⏳ AI대행 요청됨",
                   [(c["name"], c["badge"]) for c in sw_["cards"]])
                # 필터 설정 저장 → reload 유지
                stored = page.evaluate("() => JSON.parse(localStorage.getItem('seori.ui_state.v1') || 'null')")
                ok("필터 상태가 seori.ui_state.v1.stmtAiFilter='requested' 로 저장", stored and stored.get("stmtAiFilter") == "requested", stored and stored.get("stmtAiFilter"))
                page.reload(wait_until="load")
                page.wait_for_timeout(500)
                unlock(page)
                page.wait_for_timeout(500)
                sr2 = stmt_state(page)
                ok("★ reload 뒤 — 2번 탭 · ⏳ 대기 필터 그대로 (칩 3 · 카드 3명 · 칩 on) · 못함 0 · 대기 3",
                   sr2["n"] == 3 and sr2["chips"][3]["on"] is True and sr2["counts"]["wait"] == "3" and sr2["counts"]["fail"] == "0"
                   and page.evaluate("() => !document.querySelector('#tab-statement').hidden")
                   and page.evaluate("() => [...document.querySelectorAll('#stmtList .stmt .cust-name')].map(e => e.textContent.trim()).sort()") == ["소연", "이가을", "화령"],
                   ([c["name"] for c in sr2["cards"]], [c["on"] for c in sr2["chips"]]))
                # 전체 필터 → 전체 선택 → 체크 14명 → 선택 AI대행발송 (14명) → 이미 요청/완료만 있으니 안내
                page.click('#stmtFilter .v23fchip[data-aifilter="all"]')
                page.wait_for_timeout(300)
                page.click("#stmtAll")
                page.wait_for_timeout(300)
                sa = stmt_state(page)
                ok("전체 선택 → 보이는 13명 체크 · 🤖 선택 AI대행발송 (13명) 활성 · aria-pressed=true",
                   sa["n"] == 13 and all(c["checked"] for c in sa["cards"]) and sa["bulkTxt"] == "🤖 선택 AI대행발송 (13명)"
                   and sa["bulkDisabled"] is False and sa["allPressed"] == "true", (sa["bulkTxt"], sa["bulkDisabled"]))
                page.click("#stmtAll")
                page.wait_for_timeout(300)
                ok("전체 선택 다시 클릭 → 체크 해제 · (0명) 비활성",
                   stmt_state(page)["bulkTxt"] == "🤖 선택 AI대행발송 (0명)" and stmt_state(page)["bulkDisabled"] is True)
                # 개별 체크 2명(마미=요청 없음 · 화령=요청됨) → 선택 AI대행발송 → 이미 요청된 손님만 있으면 안내
                page.evaluate(r"""() => {
                  document.querySelectorAll('#stmtList .stmt').forEach(c => {
                    const n = c.querySelector('.cust-name').textContent.trim();
                    if (n === '마미' || n === '화령') c.querySelector('.stmtck').click();
                  });
                }""")
                page.wait_for_timeout(300)
                sb = stmt_state(page)
                ok("개별 체크 2명(마미 · 화령) → 🤖 선택 AI대행발송 (2명) 활성",
                   sb["bulkTxt"] == "🤖 선택 AI대행발송 (2명)" and sb["bulkDisabled"] is False, sb["bulkTxt"])
                page.click("#stmtBulkAi")
                page.wait_for_timeout(450)
                sc = stmt_state(page)
                ok("선택 AI대행발송(mock · 클라우드 없음) — 요청된 화령은 건너뛰고 마미는 📴 안내 토스트 · 선택 유지 (요청 0건 추가)",
                   "클라우드에 연결되지 않아" in toast_text(page) and sc["counts"] == {"all": "13", "sent": "1", "fail": "0", "wait": "3"}
                   and any(c["checked"] for c in sc["cards"]), (toast_text(page), sc["counts"]))
                # 필터 ✅ 성공 → 1명(제퍼링)
                page.click('#stmtFilter .v23fchip[data-aifilter="sent"]')
                page.wait_for_timeout(350)
                ss = stmt_state(page)
                ok("필터 ✅ 성공 → 1명(제퍼링) · ✅ 발송완료 배지 · ✅ AI대행 발송완료 버튼",
                   ss["n"] == 1 and ss["cards"][0]["name"] == "제퍼링" and ss["cards"][0]["badge"] == "✅ 발송완료"
                   and ss["cards"][0]["buttons"][2]["text"] == "✅ AI대행 발송완료", ([c["name"] for c in ss["cards"]],))
                shot(page, "v23_local_390_tab2_filter_sent.png")
                # 스크롤 시 검색바가 화면 맨 위에 붙는지 (v20 고정 그대로)
                page.click('#stmtFilter .v23fchip[data-aifilter="all"]')
                page.wait_for_timeout(300)
                page.evaluate("() => window.scrollTo(0, 600)")
                page.wait_for_timeout(300)
                stk = page.evaluate("""() => { const r = document.querySelector('#stmtSbar').getBoundingClientRect(); const t = document.querySelector('#stmtTop').getBoundingClientRect();
                  const ban = document.querySelector('#aiBanner'); const br = ban ? ban.getBoundingClientRect() : null;
                  return { sbarTop: Math.round(r.top * 10) / 10, topTop: Math.round(t.top * 10) / 10, banTop: br && !ban.hidden ? Math.round(br.top) : null, banHidden: ban ? ban.hidden : null, scrollY: Math.round(window.scrollY) }; }""")
                ok("스크롤 600 뒤 — 검색바가 화면 맨 위(top 0)에 고정 · 툴바·배너도 함께 따라옴 (검색바에 가리지 않음)",
                   abs(stk["sbarTop"]) <= 0.5 and abs(stk["topTop"]) <= 0.5 and stk["scrollY"] > 200
                   and (stk["banHidden"] or (stk["banTop"] is not None and stk["banTop"] >= 35)), stk)
                ok("E 콘솔 오류 0", not errs, errs[:5])
            finally:
                ctx.close()

            # ═══════════════════════════════════════════════════════════
            # F. 서버 문서(ai_cs_board/latest)가 없을 때 — ai_send_queue + 안내
            # ═══════════════════════════════════════════════════════════
            print("\n===== F. ai_cs_board 문서 없음 → ai_send_queue + 안내 =====")
            errs_f = []
            ctx, page = open_app(b, 390, 844, errs=errs_f, extra="try { localStorage.removeItem('seori.aics.mock.v1'); } catch (e) {}")
            try:
                tab(page, "customers", 600)
                s3 = tab3_state(page)
                ok("문서 없음 — 3번 탭 AI 카드 0명 안내 · 🤖 AI CS·발송요청 4건(ai_send_queue 기준) · 접힘 13명",
                   len(s3["aiCards"]) == 0 and "AI가 고른 손님이 없어요" in s3["empty"] and s3["aiCardCount"] == "0명"
                   and s3["aiCsCount"] == "4건" and s3["foldN"] == "13명", (s3["empty"], s3["aiCsCount"]))
                open_legacy_ai_cs(page)
                page.wait_for_timeout(400)
                sh = sheet_state(page)
                ok("문서 없음 — 시트 맨 위 안내 문구 '🤖 오늘 CS 정리 문서가 아직 없어요 … 피클(AI)이 … 정리하면 여기에 자동으로 표시돼요'",
                   "오늘 CS 정리 문서가 아직 없어요" in sh["note"] and "피클(AI)" in sh["note"] and "AI대행발송 현황" in sh["note"], sh["note"])
                ok("문서 없음 — 시트 큰 2칸 = ai_send_queue 현황 (⏳ AI대행 요청중 2명 · ✅ AI대행 발송완료 1명) + AI대행발송 현황 4건",
                   len(sh["big"]) == 2 and "AI대행 요청중" in sh["big"][0]["k"] and sh["big"][0]["n"] == "2명"
                   and "이가을" in sh["big"][0]["names"] and "화령" in sh["big"][0]["names"]
                   and "AI대행 발송완료" in sh["big"][1]["k"] and sh["big"][1]["n"] == "1명" and "제퍼링" in sh["big"][1]["names"]
                   and len(sh["items"]) == 4, sh["big"])
                ok("문서 없음 — 큐 항목에 상태 배지 (✅ 발송완료 · ⚠️ 발송못함 · 대화방 없음 · ⏳ 요청됨) · 발송못함 안내 줄",
                   any("소연" in it and "발송못함 · 대화방 없음" in it for it in sh["items"])
                   and any("제퍼링" in it and "발송완료" in it for it in sh["items"])
                   and any("이가을" in it and "요청됨" in it for it in sh["items"])
                   and any("발송못함 1명" in e for e in sh["empty"]), sh["items"][:4])
                page.click("#aiShare")
                page.wait_for_timeout(350)
                clip = page.evaluate("() => navigator.clipboard.readText()")
                ok("문서 없음 — 📤 공유 정리본은 AI대행발송 현황 기준 + '※ 오늘 오후 5시 이후 CS 정리 문서는 아직 없어요'",
                   clip.startswith("[서리놀이터 AI대행발송 요청]") and "⏳ 요청됨 2명 — 이가을 · 화령" in clip
                   and "✅ 발송완료 1명 — 제퍼링" in clip and "⚠️ 발송못함 1명 — 소연(대화방 없음)" in clip
                   and "※ 오늘 오후 5시 이후 CS 정리 문서는 아직 없어요" in clip, clip)
                ok("문서 없음 — 시트 가로 넘침/잘림 0 · 공유 버튼 뷰포트 안",
                   sh["subScroll"]["sw"] <= sh["subScroll"]["cw"] + 1 and sh["share"]["bottom"] <= 844)
                shot(page, "v23_local_390_ai_cs_fallback.png")
                ok("F 콘솔 오류 0", not errs_f, errs_f[:5])
            finally:
                ctx.close()

            # ═══════════════════════════════════════════════════════════
            # G. 320px 좁은 폰
            # ═══════════════════════════════════════════════════════════
            print("\n===== G. 320px ===== ")
            errs_n = []
            ctx, page = open_app(b, 320, 800, errs=errs_n)
            try:
                tab(page, "customers", 600)
                s3 = tab3_state(page)
                f = fit(page)
                ok("320 3번 탭 — 두 칸 라벨 잘림 0 · 가로 넘침 0 · AI 카드 7명",
                   not clipped(page, ["#btnAddrDB .db-t", "#btnAiCs .db-t", "#btnAddrDB .db-n", "#btnAiCs .db-n", ".v23fold-t"])
                   and f["sw"] <= 320 and not f["over"] and len(s3["aiCards"]) == 7, (f, clipped(page, ["#btnAiCs .db-t"])))
                ok("320 AI 카드 — 카드 안 글자 잘림 0 (이름 · 배지 · 구매목록 · 합계 · 주소 · 전화 · 📋 복사)",
                   not clipped(page, ["#custList .cust-name", "#custList .v23stat", "#custList .v23nos .cn", "#custList .v23total b",
                                      "#custList .v23addr-t", "#custList .v23tel", "#custList .v23copy", "#custList .v23ai-note"]),
                   clipped(page, ["#custList .v23stat", "#custList .v23nos .cn", "#custList .v23copy"]))
                shot(page, "v23_local_320_tab3.png")
                open_legacy_ai_cs(page)
                page.wait_for_timeout(450)
                sh = sheet_state(page)
                fn = fit(page)
                ok("320 AI CS 시트 — 시트 320 폭 · 가로 넘침 0 · 공유 버튼 뷰포트 안 · 큰 2칸·칩 5개",
                   sh["hidden"] is False and sh["sheet"]["w"] == 320 and sh["subScroll"]["sw"] <= sh["subScroll"]["cw"] + 1
                   and sh["share"]["bottom"] <= 800 and len(sh["chips"]) == 5 and fn["sw"] <= 320, (sh["sheet"], sh["share"], fn))
                shot(page, "v23_local_320_ai_cs_sheet.png")
                page.click("#aiCsX")
                page.wait_for_timeout(200)

                tab(page, "statement", 600)
                st = stmt_state(page)
                f2 = fit(page)
                ok("320 2번 탭 — 툴바(전체 선택 · 선택 AI대행발송 · 필터 칩 4칸 · 배너) 가로 넘침 0 · 글자 잘림 0 · sticky",
                   f2["sw"] <= 320 and not f2["over"]
                   and not clipped(page, ["#stmtAll", "#stmtBulkAi", ".v23fchip", "#aiBannerTitle", ".v23aistat", ".sendrow .btn"])
                   and st["sticky"]["pos"] == "sticky" and st["counts"] == {"all": "13", "sent": "1", "fail": "1", "wait": "2"},
                   (f2, clipped(page, ["#stmtBulkAi", ".v23fchip", ".v23aistat"])))
                page.evaluate("() => { const b = document.querySelector('#stmtList .stmt'); if (b) window.scrollTo(0, Math.max(0, b.getBoundingClientRect().top + window.scrollY - 150)); }")
                page.wait_for_timeout(350)
                shot(page, "v23_local_320_tab2.png")
                ok("320 콘솔 오류 0", not errs_n, errs_n[:5])
            finally:
                ctx.close()
            b.close()
    finally:
        srv.shutdown()

    json.dump({"results": results, "report": report}, open(os.path.join(LOGS, "test_v23_ui_result.json"), "w"), ensure_ascii=False, indent=1)
    bad = [r for r in results if not r[1]]
    print(f"\n=== {len(results) - len(bad)}/{len(results)} 통과 ===")
    if bad:
        print("실패:")
        for n, _, d in bad:
            print(" -", n, "—", str(d)[:300])
        raise SystemExit(1)


if __name__ == "__main__":
    main()
