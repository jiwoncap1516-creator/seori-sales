#!/usr/bin/env python3
"""서리놀이터 정산서 v26 — 로컬 ?mock=1 전수 검사

  A. 정적 — v26 표기(data-ver · app-version · 주석) · sw 캐시 seori-sales-v26 · v26 CSS/JS 마커
             · 미리보기 전용(kk26-note/kk26-shoot) 없음 · v25 CS 보드·v24·v23 마커 유지
  B. 2번 탭 💬 카톡 닉네임 인라인 — [틱톡] 옆 노란 입력칸 · 동명이인 후보 칩(cand[] · failReason fallback)
     · 후보 탭 → 저장 칩 + 🔄 AI 재발송 골드 링 + 상태줄 · 직접 입력 → Enter/✓ 저장 · Esc 복구
     · 저장 칩 탭 → 그 자리 수정 · 📋 복사 · 빈 값 저장 차단
     · entries.kakao · regulars.kakao · addrdb.kakao 동시 저장 → 1번 탭(tc-kk) · 3번 탭(카톡 태그) 즉시 반영
     · 🔄 AI 재발송 → 요청됨 · mock 큐에 저장된 새 kakao 로 payload 갱신
     · reload 뒤에도 저장 칩 유지
  C. 📅 미니 달력 — 1·2번 탭 기본 접힘 · 매출 있는 날 N건 · ◀▶ 달 이동 · 날짜 탭 → 그날 정산서(2번 탭)
     · 1번 탭에서 다른 날짜 → 2번 탭 전환 + 오늘 날짜 안내
  D. 화면 — 390×844 · 320×568 가로 넘침 0 · 글자 잘림 0 · 카드 안 · 스크린샷 `_test/v26/`

실행:
  LD_LIBRARY_PATH=/workspace/.pwlibs/root/usr/lib/x86_64-linux-gnu:/workspace/.pwlibs/root/usr/lib \\
    python3 tests/test_v26_ui.py
"""
import base64
import datetime
import functools
import http.server
import json
import os
import sys
import threading

from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PORT = 8894
PREVIEW = os.path.join(ROOT, "_test", "v26")
LOGS = os.path.join(ROOT, "tests", "logs")
PIN_HASH = "3b63292c8999a662b5a4d827c750e05f121959b2327dea15a709b9b9999ae972"  # sha256('seori:1515')
os.makedirs(PREVIEW, exist_ok=True)
os.makedirs(LOGS, exist_ok=True)

KST = datetime.timezone(datetime.timedelta(hours=9))
TODAY = datetime.datetime.now(KST).strftime("%Y-%m-%d")
_TN = datetime.datetime.now(KST)
TODAY_LABEL = f"{_TN.month}월 {_TN.day}일 " + "일월화수목금토"[(_TN.weekday() + 1) % 7] + "요일"
TODAY_MD = f"{_TN.month}월 {_TN.day}일"

results = []


def ok(name, cond, detail=""):
    results.append((name, bool(cond), "" if cond else str(detail)[:1500]))
    print(("PASS " if cond else "FAIL ") + name + (("  — " + str(detail)[:500]) if detail and not cond else ""))


# ── 씨앗: 오늘 6명 ──────────────────────────────────────────────────────────
#  (entry id, 번호, 틱톡, 카톡, 금액)
GROUPS = [
    ("k26e10", 10, "스텔라", "", 13000),
    ("k26e20", 20, "하늘", "", 5000),
    ("k26e30", 30, "미애", "", 5000),
    ("k26e40", 40, "마미", "조혜경마미", 12000),
    ("k26e50", 50, "루나", "", 8000),
    ("k26e60", 60, "소라", "", 7000),
]
ADDRDB = [
    ("스텔라", "010-8821-3390", "인천 연수구 송도과학로 16 12층", ""),
    ("하늘", "010-5512-6674", "경기 평택시 목천로 74-24 1층", ""),
    ("마미", "010-4471-2208", "서울 송파구 올림픽로 300 12층", "조혜경마미"),
]
REGULARS = [
    ("r_stella", "스텔라", ""),
    ("r_luna", "루나", ""),
    ("r_mami", "마미", "조혜경마미"),
]
CAND_STELLA = ["김승희콩타작 스텔라", "박명옥스텔라"]
CAND_HANEUL = ["율사랑❤️김하늘", "김하늘", "하늘쌤", "하늘맘", "하늘공방", "하늘별"]

OTHER_DATES = [
    ("2026-11-30", [("세라", "", 12000), ("나나", "", 18000)]),
    ("2026-12-01", [("라미", "", 38000), ("딸기", "딸기박매경", 21000)]),
    ("2026-12-04", [("제퍼링", "제니퍼~리✨️제퍼링", 45000), ("미민들레", "김은미민들레", 13000), ("일광화", "", 20000)]),
    ("2026-12-08", [("인간수면제", "김혜경인간수면제", 45000)]),
    ("2026-12-12", [("서바이버", "서바이버이경옥", 33000), ("에스텔", "에스텔", 20000), ("지수", "", 12000),
                    ("유리", "유리", 27000), ("민지", "", 8000)]),
    ("2026-12-15", [("해피", "", 45000), ("쏠", "", 30000), ("루나2", "", 15000), ("봄이", "봄이", 21000)]),
    ("2026-12-18", [("별", "", 11000), ("초코", "", 14000), ("밀크", "밀크", 17000), ("단비", "", 23000),
                    ("보리", "", 9000), ("현주", "", 12000)]),
    ("2026-12-19", [("수빈", "", 29000), ("은지", "", 7000), ("아영", "", 33000)]),
    ("2027-01-02", [("모모", "", 8000)]),
]
EXPECT_COUNTS = {"2026-11-30": 2, "2026-12-01": 2, "2026-12-04": 3, "2026-12-08": 1, "2026-12-12": 5,
                 "2026-12-15": 4, "2026-12-18": 6, "2026-12-19": 3, "2026-12-20": 6, "2027-01-02": 1}
if TODAY != "2026-12-20":
    EXPECT_COUNTS.pop("2026-12-20", None)
    EXPECT_COUNTS[TODAY] = 6


def addr_doc_id(name: str) -> str:
    key = "n:" + "".join(name.split()).lower()
    b = base64.b64encode(key.encode("utf-8")).decode("ascii")
    return "a" + b.replace("+", "-").replace("/", "_").rstrip("=")


def build_seed():
    entries = []
    for eid, no, tt, kk, price in GROUPS:
        entries.append({"id": eid, "no": no, "tiktok": tt, "kakao": kk, "price": price, "date": TODAY})
    for ds, items in OTHER_DATES:
        for i, (tt, kk, price) in enumerate(items):
            entries.append({"id": "k26o" + ds.replace("-", "") + chr(97 + i), "no": i + 1,
                            "tiktok": tt, "kakao": kk, "price": price, "date": ds})
    addr = [{"id": addr_doc_id(n), "name": n, "phone": p, "addr": a, "kakao": k} for (n, p, a, k) in ADDRDB]
    regs = [{"id": rid, "tiktok": tt, "kakao": kk} for (rid, tt, kk) in REGULARS]
    return {"pin": PIN_HASH, "entries": entries, "addr": addr, "regs": regs}


SEED = build_seed()


def seed_js(now_ms: int) -> str:
    def pk(eid):
        return f"{TODAY}|g:{eid}"

    aiq = [
        {"key": pk("k26e10"), "date": TODAY, "name": "스텔라", "tiktok": "스텔라", "kakao": "", "status": "failed",
         "failReason": "동명이인 후보 2개 방(김승희콩타작 스텔라 등)",
         "requestedAt": now_ms - 26 * 60000, "failedAt": now_ms - 25 * 60000, "updatedAt": now_ms - 25 * 60000,
         "cand": CAND_STELLA},
        {"key": pk("k26e20"), "date": TODAY, "name": "하늘", "tiktok": "하늘", "kakao": "", "status": "failed",
         "failReason": "동명이인 후보 6개 방(율사랑❤️김하늘 등)",
         "requestedAt": now_ms - 22 * 60000, "failedAt": now_ms - 21 * 60000, "updatedAt": now_ms - 21 * 60000,
         "cand": CAND_HANEUL},
        {"key": pk("k26e30"), "date": TODAY, "name": "미애", "tiktok": "미애", "kakao": "", "status": "failed",
         "failReason": "채널 대화방 없음",
         "requestedAt": now_ms - 18 * 60000, "failedAt": now_ms - 17 * 60000, "updatedAt": now_ms - 17 * 60000,
         "cand": []},
        {"key": pk("k26e40"), "date": TODAY, "name": "마미", "tiktok": "마미", "kakao": "조혜경마미", "status": "sent",
         "requestedAt": now_ms - 48 * 60000, "sentAt": now_ms - 45 * 60000, "updatedAt": now_ms - 45 * 60000},
        # cand[] 없음 → failReason 괄호 안 후보 2개 fallback
        {"key": pk("k26e50"), "date": TODAY, "name": "루나", "tiktok": "루나", "kakao": "", "status": "failed",
         "failReason": "동명이인 후보 2개 방(박명옥루나, 루나공방)",
         "requestedAt": now_ms - 14 * 60000, "failedAt": now_ms - 13 * 60000, "updatedAt": now_ms - 13 * 60000},
        # cand[] 없음 → failReason 괄호 안 "… 등" fallback 1개
        {"key": pk("k26e60"), "date": TODAY, "name": "소라", "tiktok": "소라", "kakao": "", "status": "failed",
         "failReason": "동명이인 후보 2개 방(김소라 등)",
         "requestedAt": now_ms - 10 * 60000, "failedAt": now_ms - 9 * 60000, "updatedAt": now_ms - 9 * 60000},
    ]
    data = dict(SEED, aiq=aiq, today=TODAY)
    return r"""
(function(){
  try { if (sessionStorage.getItem('__v26_ui_seeded')) return; sessionStorage.setItem('__v26_ui_seeded', '1'); } catch (e) {}
  try { localStorage.clear(); } catch (e) {}
  var S = __SEED__;
  localStorage.setItem('seori.pin.v1', S.pin);
  localStorage.setItem('seori.pinok.v1', S.pin);
  var TODAY = S.today;
  function p2(n){ return (n < 10 ? '0' : '') + n; }
  S.entries.forEach(function(e, i){
    var ds = e.date || TODAY;
    var ts = ds + 'T' + p2(10 + (i % 10)) + ':' + p2((i * 11) % 60) + ':00';
    localStorage.setItem('seori.entry.v1.' + e.id, JSON.stringify({
      id: e.id, no: e.no, date: ds, tiktok: e.tiktok || '', kakao: e.kakao || '',
      price: e.price, ts: ts, updatedAt: e.no
    }));
  });
  S.addr.forEach(function(a){
    localStorage.setItem('seori.addrdb.v1.' + a.id, JSON.stringify({
      id: a.id, name: a.name, phone: a.phone, addr: a.addr, kakao: a.kakao || '',
      ts: TODAY + 'T09:00:00', updatedAt: 1
    }));
  });
  S.regs.forEach(function(r, i){
    localStorage.setItem('seori.regular.v1.' + r.id, JSON.stringify({
      id: r.id, tiktok: r.tiktok, kakao: r.kakao || '', ts: TODAY + 'T08:0' + i + ':00', updatedAt: 1
    }));
  });
  localStorage.setItem('seori.aiq.mock.v1', JSON.stringify(S.aiq));
  localStorage.setItem('seori.dayclose.v1.recs', '[]');
})();
""".replace("__SEED__", json.dumps(data, ensure_ascii=False))


def serve():
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=ROOT)
    handler.log_message = lambda *a, **k: None
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", PORT), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def new_context(browser, width=390, height=844):
    ctx = browser.new_context(
        viewport={"width": width, "height": height}, device_scale_factor=2,
        locale="ko-KR", timezone_id="Asia/Seoul", service_workers="block",
        permissions=["clipboard-read", "clipboard-write"],
    )
    ctx.add_init_script(seed_js(int(datetime.datetime.now(KST).timestamp() * 1000)))
    return ctx


def open_tab2(page, wait_cards=6):
    page.goto(f"http://127.0.0.1:{PORT}/index.html?mock=1", wait_until="load")
    page.wait_for_function(
        "(n) => document.querySelectorAll('#todayList .trow').length >= n || document.querySelectorAll('#stmtList .stmt').length >= n",
        arg=wait_cards, timeout=8000)
    page.wait_for_timeout(200)
    page.click(".tabbar .tb[data-tab='statement']")
    page.wait_for_function("(n) => document.querySelectorAll('#stmtList .stmt').length >= n", arg=wait_cards, timeout=6000)
    page.wait_for_timeout(250)


def wait_toast_gone(page):
    try:
        page.wait_for_function(
            "() => { const t = document.getElementById('toast'); return !t || !t.classList.contains('on'); }",
            timeout=5000)
    except Exception:  # noqa: BLE001
        pass


def store_js(page):
    return page.evaluate(r"""() => {
      const out = { entries: {}, addrdb: {}, regs: {}, aiq: [] };
      for (let i = 0; i < localStorage.length; i++) {
        const k = localStorage.key(i), v = localStorage.getItem(k);
        if (k.indexOf('seori.entry.v1.') === 0) out.entries[k] = JSON.parse(v);
        if (k.indexOf('seori.addrdb.v1.') === 0) out.addrdb[k] = JSON.parse(v);
        if (k.indexOf('seori.regular.v1.') === 0) out.regs[k] = JSON.parse(v);
      }
      try { out.aiq = JSON.parse(localStorage.getItem('seori.aiq.mock.v1') || '[]'); } catch (e) {}
      return out;
    }""")


MEASURE_JS = r"""
() => {
  const px = (v) => Math.round(v * 10) / 10;
  const rect = (el) => { if (!el) return null; const b = el.getBoundingClientRect();
    return { x: px(b.x), y: px(b.y), w: px(b.width), h: px(b.height), right: px(b.right), bottom: px(b.bottom) }; };
  const vis = (el) => !!el && !el.closest('[hidden]') && el.getClientRects().length > 0;
  const de = document.documentElement, vw = window.innerWidth;
  const overflow = [];
  document.querySelectorAll('body *').forEach((el) => {
    if (!vis(el)) return;
    const b = el.getBoundingClientRect();
    if (b.width > 0 && (b.right > vw + 0.5 || b.left < -0.5)) {
      const p = el.parentElement;
      const sc = p && getComputedStyle(p).overflowX !== 'visible';
      if (!sc) overflow.push(el.tagName + '.' + String(el.className || '').slice(0, 40) + ' r=' + px(b.right));
    }
  });
  /* 글자 잘림 — 글자만 든 잎 요소(자식 없음)만. 장식용 ::after(overflow hidden 박스)는 제외 */
  const clipped = [];
  document.querySelectorAll('body *').forEach((el) => {
    if (!vis(el) || el.children.length) return;
    if (el.closest('.aiq-l1, .csb-pills')) return;
    const cs = getComputedStyle(el);
    const hid = cs.overflowX === 'hidden' || cs.overflowX === 'clip' || cs.textOverflow === 'ellipsis';
    if ((el.textContent || '').trim() && hid && el.scrollWidth > el.clientWidth + 1) {
      clipped.push('text:' + String(el.className || el.tagName).slice(0, 30) + ':' +
        (el.textContent || '').trim().slice(0, 24) + ' ' + el.scrollWidth + '>' + el.clientWidth);
    }
  });
  function textW(txt, font) {
    const s = document.createElement('span');
    s.style.cssText = 'position:absolute;visibility:hidden;white-space:nowrap;font:' + font + ';letter-spacing:-0.03em;font-weight:800;';
    s.textContent = txt; document.body.appendChild(s);
    const w = s.getBoundingClientRect().width; s.remove(); return Math.round(w * 10) / 10;
  }
  const inputs = [...document.querySelectorAll('#stmtList .kk26-in')].map((inp) => {
    const phW = inp.value ? 0 : textW(inp.placeholder, '800 12px Pretendard');
    return { cardKey: inp.closest('.stmt').getAttribute('data-key'), value: inp.value,
      focused: document.activeElement === inp, clientW: inp.clientWidth, placeholderW: phW,
      placeholderFits: !inp.value ? phW <= inp.clientWidth + 0.5 : null,
      valueFits: inp.value ? inp.scrollWidth <= inp.clientWidth + 1 : null };
  });
  const cards = [...document.querySelectorAll('#stmtList .stmt')].map((c) => {
    const r = c.getBoundingClientRect();
    const out = [];
    c.querySelectorAll('*').forEach((el) => {
      if (!vis(el)) return;
      const b = el.getBoundingClientRect();
      if (b.width > 0 && (b.right > r.right + 0.5 || b.left < r.left - 0.5)) out.push(String(el.className || el.tagName).slice(0, 30));
    });
    const tik = c.querySelector('.who .who-t.tik');
    const fld = c.querySelector('.who .kk26, .who .kk26-saved');
    const cy = (el) => { if (!el) return null; const b = el.getBoundingClientRect(); return (b.top + b.bottom) / 2; };
    const candEls = [...c.querySelectorAll('.kk26-cand')];
    const candRows = [...new Set(candEls.map((x) => Math.round(x.getBoundingClientRect().top)))];
    const savedB = c.querySelector('.kk26-saved b');
    const aiq = c.querySelector('.aiq');
    return {
      key: c.getAttribute('data-key'),
      name: (c.querySelector('.cust-name') || {}).textContent || '',
      rect: rect(c), out,
      badge: (c.querySelector('.v23aistat') || {}).textContent || '',
      field: fld ? {
        cls: fld.className, rect: rect(fld),
        text: (fld.textContent || '').replace(/\s+/g, ' ').trim(),
        sameLineAsTik: (tik && fld) ? Math.abs(cy(tik) - cy(fld)) < 5 : false,
        inCard: rect(fld).right <= r.right + 0.5 && rect(fld).x >= r.left - 0.5,
        hasPen: !!fld.querySelector('.kk26-pen'), hasCopy: !!fld.querySelector('.kcp'),
      } : null,
      savedFits: savedB ? savedB.scrollWidth <= savedB.clientWidth + 1 : null,
      cands: candEls.map((b) => ({ text: (b.textContent || '').trim(), on: b.classList.contains('on'),
        clipped: b.scrollWidth > b.clientWidth + 1,
        inCard: b.getBoundingClientRect().right <= r.right + 0.5 })),
      candRows: candRows.length,
      candLabel: (c.querySelector('.kk26-cand-lab') || {}).textContent || '',
      aiBtn: (() => { const b = c.querySelector('.sendrow .btn.ai-send'); return b ? {
        text: (b.textContent || '').trim(), cls: b.className,
        ready: b.classList.contains('kk26-ready'), rect: rect(b) } : null; })(),
      aiq: aiq ? { cls: aiq.className, l1: (aiq.querySelector('.aiq-l1') || {}).textContent || '',
        l2: (aiq.querySelector('.aiq-l2') || {}).textContent || '' } : null,
    };
  });
  return {
    innerW: vw, innerH: window.innerHeight, docH: de.scrollHeight,
    docScrollW: de.scrollWidth, docClientW: de.clientWidth, docOverflowX: de.scrollWidth > de.clientWidth,
    overflow: overflow.slice(0, 12), clipped: clipped.slice(0, 12), inputs, cards,
    toastOn: !!document.querySelector('#toast.on'),
    toastText: (document.querySelector('#toast') || {}).textContent || '',
  };
}
"""

CAL_MEASURE_JS = r"""
() => {
  const px = (v) => Math.round(v * 10) / 10;
  const rect = (el) => { if (!el) return null; const b = el.getBoundingClientRect();
    return { x: px(b.x), y: px(b.y), w: px(b.width), h: px(b.height), right: px(b.right), bottom: px(b.bottom) }; };
  const vis = (el) => !!el && !el.closest('[hidden]') && el.getClientRects().length > 0;
  const de = document.documentElement, vw = window.innerWidth;
  const overflow = [];
  document.querySelectorAll('body *').forEach((el) => {
    if (!vis(el)) return;
    const b = el.getBoundingClientRect();
    if (b.width > 0 && (b.right > vw + 0.5 || b.left < -0.5)) {
      const p = el.parentElement;
      const sc = p && getComputedStyle(p).overflowX !== 'visible';
      if (!sc) overflow.push(el.tagName + '.' + String(el.className || '').slice(0, 40) + ' r=' + px(b.right));
    }
  });
  const clipped = [];
  document.querySelectorAll('.kkcal *, .kkcal-bar *, .datebar *, .kkcal-now, .kkcal-t span, .kkcal-toggle').forEach((el) => {
    if (!vis(el)) return;
    const cs = getComputedStyle(el);
    const hid = cs.overflowX === 'hidden' || cs.overflowX === 'clip' || cs.textOverflow === 'ellipsis';
    if (el.children.length === 0 && (el.textContent || '').trim() && hid && el.scrollWidth > el.clientWidth + 1) {
      clipped.push(String(el.className || el.tagName).slice(0, 30) + ':' + (el.textContent || '').trim().slice(0, 20) + ' ' + el.scrollWidth + '>' + el.clientWidth);
    }
  });
  const calOf = (id) => {
    const box = document.getElementById(id);
    if (!box) return null;
    const cells = [...box.querySelectorAll('.kcell[data-kkcal]')];
    return {
      hidden: box.hidden, rect: rect(box),
      title: (box.querySelector('.kkcal-title') || {}).textContent || '',
      foot: (box.querySelector('.kkcal-foot') || {}).textContent || '',
      rows: new Set(cells.map((c) => Math.round(c.getBoundingClientRect().top))).size,
      dayCount: cells.length,
      sel: cells.filter((c) => c.classList.contains('sel')).map((c) => c.getAttribute('data-kkcal')),
      today: cells.filter((c) => c.classList.contains('today')).map((c) => c.getAttribute('data-kkcal')),
      withCount: cells.filter((c) => { const k = c.querySelector('.kda'); return k && !k.classList.contains('off'); })
        .map((c) => ({ ds: c.getAttribute('data-kkcal'), cnt: (c.querySelector('.kda') || {}).textContent || '' })),
      cellW: cells.length ? px(cells[0].getBoundingClientRect().width) : null,
      cellH: cells.length ? px(cells[0].getBoundingClientRect().height) : null,
      clippedCells: cells.filter((c) => c.scrollWidth > c.clientWidth + 1 || c.scrollHeight > c.clientHeight + 1).map((c) => c.getAttribute('data-kkcal')),
      inView: box.getBoundingClientRect().right <= vw + 0.5,
    };
  };
  const tog = (id) => { const e = document.getElementById(id); return e ? {
    text: (e.textContent || '').replace(/\s+/g, ' ').trim(), expanded: e.getAttribute('aria-expanded'),
    rect: rect(e), vis: vis(e), clipped: e.scrollWidth > e.clientWidth + 1 } : null; };
  return {
    innerW: vw, innerH: window.innerHeight, docH: de.scrollHeight,
    docScrollW: de.scrollWidth, docClientW: de.clientWidth, docOverflowX: de.scrollWidth > de.clientWidth,
    currentTab: (document.querySelector('.tabbar .tb.on') || {}).getAttribute ? document.querySelector('.tabbar .tb.on').getAttribute('data-tab') : '',
    stmtDate: (document.getElementById('stmtDate') || {}).value || '',
    stmtDateLabel: (document.getElementById('stmtDateLabel') || {}).textContent || '',
    now2: (document.getElementById('kkcalNow2') || {}).textContent || '',
    today1: (document.getElementById('kkcalToday1') || {}).textContent || '',
    bar1Text: (document.querySelector('#kkcalBar1') || {}).textContent || '',
    toggle1: tog('kkcalToggle1'), toggle2: tog('kkcalToggle2'),
    cal1: calOf('kkcal1'), cal2: calOf('kkcal2'),
    cards: [...document.querySelectorAll('#stmtList .stmt .cust-name')].map((x) => x.textContent),
    toastText: (document.querySelector('#toast') || {}).textContent || '',
    overflow: overflow.slice(0, 10), clipped: clipped.slice(0, 10),
    calBar: rect(document.getElementById('kkcalBar1')),
    datebar: rect(document.querySelector('#tab-statement .datebar')),
  };
}
"""


def card_map(d):
    return {c["name"]: c for c in d["cards"]}


def checks_static():
    src = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()
    sw = open(os.path.join(ROOT, "sw.js"), encoding="utf-8").read()
    ok("A1 v29 표기 — data-ver=\"v29\" · app-version v29 · 주석 '서리놀이터 정산서 v29'",
       'data-ver="v29"' in src and '<meta name="app-version" content="v29">' in src and "서리놀이터 정산서 v29" in src)
    ok("A2 sw.js 캐시 seori-sales-v29 · 옛 캐시(v28~v14) 없음 · v14 아이콘 ASSETS 유지",
       "const CACHE = 'seori-sales-v29';" in sw
       and all(f"seori-sales-v{n}" not in sw for n in range(14, 29))
       and all((f"'./{f}?v=14'") in sw for f in ["manifest.webmanifest", "icon-192.png", "icon-512.png", "icon-512-maskable.png", "icon-180.png"]),
       sw[:200])
    ok("A3 v26 CSS 마커 — .kk26 · .kk26-cands · .kk26-ready · @keyframes kk26glow · .kkcal · @media ≤340 .v23aistat 줄바꿈",
       all(s in src for s in [".who .kk26{flex:1 1 200px;}", ".kk26-cands{display:flex;flex-wrap:wrap;",
                              ".sendrow .btn.ai-send.retry.kk26-ready{", "@keyframes kk26glow{", ".kkcal{", ".kcell{",
                              ".v23aistat{white-space:normal;line-height:1.3;word-break:keep-all;max-width:100%;}"]))
    ok("A4 v26 JS 마커 — kk26CandsOf · kk26FieldHtml · kk26CandHtml · kk26AiqL2 · kk26Save · kkcalBuild/Paint/SetOpen/Sync",
       all(s in src for s in ["function kk26CandsOf(", "function kk26FieldHtml(", "function kk26CandHtml(",
                              "function kk26AiqL2(", "function kk26Save(", "function kkcalBuild(", "function kkcalPaint(",
                              "function kkcalSetOpen(", "function kkcalSync(", "data-act=\"kk26-cand\"", "data-act=\"kk26-save\"",
                              "data-act=\"kk26-edit\"", "kk26-ready"]))
    ok("A5 v26 마크업 — #kkcalToggle1 #kkcal1 #kkcalToday1 · #kkcalToggle2 #kkcal2 #kkcalNow2 · 📅 달력 · 1번 탭 오늘 판매 입력",
       all(s in src for s in ['id="kkcalToggle1"', 'id="kkcal1"', 'id="kkcalToday1"', 'id="kkcalToggle2"',
                              'id="kkcal2"', 'id="kkcalNow2"', '📅 달력', '<b id="kkcalTitle1">오늘 판매 입력</b>', 'aria-expanded="false"']))
    ok("A6 미리보기 전용(kk26-note · kk26-shoot · kk26Note) 실제 앱에 없음",
       "kk26-note" not in src and "kk26-shoot" not in src and "kk26Note" not in src)
    ok("A7 v26 진입점 — who += kk26FieldHtml(g) · kk26CandHtml(g) · sendRowHtml kk26-ready · aiReqStripHtml kk26AiqL2 · renderStatement kkcalSync",
       "who += kk26FieldHtml(g);" in src and "+ kk26CandHtml(g)" in src and "var kkReady = !!(g && String(g.kakao || '').trim());" in src
       and "(kk26AiqL2(g) || '카톡 채널에 대화방이 없어요" in src and "kkcalSync(date);" in src)
    ok("A8 v25 CS 확인 보드 마커 보존 (csBoard · csWatch · csOpenBoard · azbDelConfirm 등)",
       all(s in src for s in ['id="csBoard"', "var CS_COL = 'cs_items';", "function csWatch()", "function csOpenBoard()",
                              "서리놀이터 CS 확인", 'id="csbShare">📤 아줌마 전달용']))
    ok("A9 v24·v23 마커 보존 (원클릭전송 650ms · ⬇️ 사진만 · 콜라주 UI 0 · AI_COL = 'ai_send_queue')",
       "setTimeout(step, 650)" in src and 'data-act="photo-download"' in src and 'data-act="oneclick-send"' in src
       and "+ collageBtnHtml(g, n)" not in src and "var AI_COL = 'ai_send_queue';" in src)
    ok("A10 failReason fallback 파서 — '후보 … 방(' 문장만 · '·' 구분 · 중첩 괄호 · '등' 제거 · CSS 긴 발송못함 배지 줄바꿈",
       "fr.match(/후보[^()]*방\\s*\\(/)" in src and "fr.lastIndexOf(')')" in src and "split(/[·,、\\/]/)" in src
       and "replace(/\\s*등\\s*$/, '')" in src and ".v23aistat.fail{white-space:normal;line-height:1.3;word-break:keep-all;overflow-wrap:anywhere;}" in src)


def run_ui_390(browser):
    ctx = new_context(browser, 390, 844)
    page = ctx.new_page()
    errs = []
    page.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
    page.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
    try:
        open_tab2(page)
        d0 = page.evaluate(MEASURE_JS)
        cm = card_map(d0)
        ok("B1 390 2번 탭 카드 6장", len(d0["cards"]) == 6, list(cm))
        st, hl, ma, mi, lu, so = cm["스텔라"], cm["하늘"], cm["마미"], cm["미애"], cm["루나"], cm["소라"]

        ok("B2 스텔라 — 빈 노란 입력칸(kk26) · placeholder 보임 · cand[] 후보 칩 2개 · 라벨 '2개 방' · [틱톡]과 같은 줄",
           "kk26" in st["field"]["cls"] and "kk26-saved" not in st["field"]["cls"]
           and [c["text"] for c in st["cands"]] == CAND_STELLA and "2개 방" in st["candLabel"]
           and st["field"]["sameLineAsTik"] and st["field"]["inCard"], st["field"])
        ok("B3 하늘 — cand[] 후보 칩 6개 · 2줄로 줄바꿈 · 아직 미선택 · 🔄 AI 재발송 강조 아님",
           [c["text"] for c in hl["cands"]] == CAND_HANEUL and hl["candRows"] == 2
           and not any(c["on"] for c in hl["cands"]) and not hl["aiBtn"]["ready"], (hl["cands"], hl["candRows"]))
        ok("B4 미애 — 후보 없음(채널 대화방 없음) · 빈 입력칸 · 상태줄 기본 문구",
           len(mi["cands"]) == 0 and "kk26" in mi["field"]["cls"] and "대화방이 없어요" in mi["aiq"]["l2"], mi["aiq"])
        ok("B5 마미 — 저장된 노란 칩(조혜경마미) + ✎ + 📋 복사 · ✅ 발송완료 배지 · 재발송 강조 아님",
           "kk26-saved" in ma["field"]["cls"] and "조혜경마미" in ma["field"]["text"]
           and ma["field"]["hasPen"] and ma["field"]["hasCopy"] and "발송완료" in ma["badge"]
           and not ma["aiBtn"]["ready"], ma["field"])
        ok("B6 루나 — cand[] 없음 → failReason 괄호 안 후보 fallback 2개 칩 [박명옥루나, 루나공방]",
           [c["text"] for c in lu["cands"]] == ["박명옥루나", "루나공방"], lu["cands"])
        ok("B7 소라 — failReason '(김소라 등)' → '등' 떼고 후보 1개 칩 [김소라]",
           [c["text"] for c in so["cands"]] == ["김소라"], so["cands"])
        ok("B8 390 초기 레이아웃 — 가로 넘침 0 · 글자 잘림 0 · 카드 밖 넘침 0 · placeholder 다 보임 · 바로 옆 줄",
           not d0["overflow"] and not d0["clipped"] and not d0["docOverflowX"]
           and all(not c["out"] for c in d0["cards"])
           and all(i["placeholderFits"] is not False for i in d0["inputs"])
           and all(c["field"]["sameLineAsTik"] for c in d0["cards"]), (d0["overflow"], d0["clipped"], d0["inputs"]))

        # ① 스텔라 후보 칩 탭 → 저장 + 재발송 강조
        page.click("#stmtList .stmt[data-key='k26e10'] .kk26-cand[data-cand='김승희콩타작 스텔라']")
        page.wait_for_timeout(350)
        d1 = page.evaluate(MEASURE_JS)
        c1 = card_map(d1)["스텔라"]
        st1 = store_js(page)
        db1 = {v["name"]: v for v in st1["addrdb"].values()}
        ok("B9 스텔라 후보 탭 → 저장 칩(김승희콩타작 스텔라) · 후보 ✓(on) 1개 · 🔄 AI 재발송 kk26-ready · 상태줄 저장됨 · 토스트",
           "kk26-saved" in c1["field"]["cls"] and "김승희콩타작 스텔라" in c1["field"]["text"]
           and sum(1 for x in c1["cands"] if x["on"]) == 1 and c1["cands"][0]["text"].startswith("✓")
           and c1["aiBtn"]["ready"] and "저장됨" in c1["aiq"]["l2"] and "재발송" in d1["toastText"],
           (c1["field"], c1["aiBtn"], d1["toastText"]))
        ok("B10 저장 반영 — entries.k26e10.kakao · addrdb['스텔라'].kakao (전화·주소 유지) · regulars['스텔라'].kakao",
           st1["entries"].get("seori.entry.v1.k26e10", {}).get("kakao") == "김승희콩타작 스텔라"
           and db1.get("스텔라", {}).get("kakao") == "김승희콩타작 스텔라"
           and db1.get("스텔라", {}).get("phone") == "010-8821-3390" and "송도" in db1.get("스텔라", {}).get("addr", "")
           and st1["regs"].get("seori.regular.v1.r_stella", {}).get("kakao") == "김승희콩타작 스텔라",
           (st1["entries"].get("seori.entry.v1.k26e10"), db1.get("스텔라"), st1["regs"].get("seori.regular.v1.r_stella")))
        ok("B11 다른 손님(하늘·미애·루나)은 그대로 빈칸 · 주소록 다른 줄 무변경",
           st1["entries"].get("seori.entry.v1.k26e20", {}).get("kakao") == ""
           and st1["entries"].get("seori.entry.v1.k26e30", {}).get("kakao") == ""
           and st1["entries"].get("seori.entry.v1.k26e50", {}).get("kakao") == ""
           and db1.get("하늘", {}).get("kakao") == "", db1.get("하늘"))

        # ② 1번 탭 · 3번 탭 즉시 동기화
        wait_toast_gone(page)
        page.click(".tabbar .tb[data-tab='input']")
        page.wait_for_timeout(350)
        t1 = page.evaluate("() => [...document.querySelectorAll('#todayList .tc-kk')].map(e => e.textContent.replace(/\\s+/g,' ').trim())")
        ok("B12 1번 탭 오늘 등록 내역 — 10번 스텔라 카톡 칸에 '김승희콩타작 스텔라' 바로 보임",
           any("김승희콩타작 스텔라" in x for x in t1), t1[:4])
        page.click(".tabbar .tb[data-tab='customers']")
        page.wait_for_timeout(400)
        page.click("#btnFoldAll")
        page.wait_for_timeout(350)
        t3 = page.evaluate("() => { const c = document.querySelector('#custAllList .card[data-key=\"k26e10\"]'); return c ? c.textContent.replace(/\\s+/g,' ').trim() : ''; }")
        ok("B13 3번 탭 고객분류표(전체 손님 펼침) — 스텔라 카드에 '카톡 김승희콩타작 스텔라' 태그 · '카톡 등록' 버튼 사라짐",
           "카톡 김승희콩타작 스텔라" in t3 and "카톡 등록" not in t3, t3[:160])
        page.click(".tabbar .tb[data-tab='statement']")
        page.wait_for_timeout(350)

        # ③ 루나 fallback 후보 탭 → 저장 + 주소록 새 줄
        page.click("#stmtList .stmt[data-key='k26e50'] .kk26-cand[data-cand='루나공방']")
        page.wait_for_timeout(350)
        d2 = page.evaluate(MEASURE_JS)
        c2 = card_map(d2)["루나"]
        st2 = store_js(page)
        db2 = {v["name"]: v for v in st2["addrdb"].values()}
        ok("B14 루나 fallback 후보 '루나공방' 탭 → 저장 칩 · 재발송 강조 · entries.k26e50.kakao · addrdb 새 줄 '루나' 생성",
           "kk26-saved" in c2["field"]["cls"] and "루나공방" in c2["field"]["text"] and c2["aiBtn"]["ready"]
           and st2["entries"].get("seori.entry.v1.k26e50", {}).get("kakao") == "루나공방"
           and db2.get("루나", {}).get("kakao") == "루나공방" and db2.get("루나", {}).get("phone") == "",
           (c2["field"], st2["entries"].get("seori.entry.v1.k26e50"), db2.get("루나")))

        # ④ 미애 직접 입력 → Esc 복구 → 다시 입력 ✓ 저장
        wait_toast_gone(page)
        page.click("#stmtList .stmt[data-key='k26e30'] .kk26-in")
        page.fill("#stmtList .stmt[data-key='k26e30'] .kk26-in", "김미애")
        page.wait_for_timeout(250)
        d3 = page.evaluate(MEASURE_JS)
        c3 = card_map(d3)["미애"]
        ok_state = page.evaluate("() => { const b = document.querySelector('#stmtList .stmt[data-key=\"k26e30\"] .kk26-ok'); return b ? !b.classList.contains('off') : false; }")
        ok("B15 미애 직접 타이핑 '김미애' → 입력 중 상태줄 · 초록 ✓ 버튼 나타남 · 아직 저장 전",
           "입력 중" in c3["aiq"]["l2"] and ok_state and st2["entries"].get("seori.entry.v1.k26e30", {}).get("kakao") == ""
           and any(i["cardKey"] == "k26e30" and i["value"] == "김미애" and i["focused"] for i in d3["inputs"]),
           (c3["aiq"], ok_state, d3["inputs"]))
        page.keyboard.press("Escape")
        page.wait_for_timeout(300)
        d4 = page.evaluate(MEASURE_JS)
        c4 = card_map(d4)["미애"]
        st4 = store_js(page)
        mi_in4 = [i for i in d4["inputs"] if i["cardKey"] == "k26e30"]
        ok("B16 Esc → 입력 취소(빈 입력칸 복구) · 저장 안 됨 · 상태줄 기본 문구로 되돌아감",
           bool(mi_in4) and mi_in4[0]["value"] == "" and "kk26" in c4["field"]["cls"]
           and st4["entries"].get("seori.entry.v1.k26e30", {}).get("kakao") == ""
           and "대화방이 없어요" in c4["aiq"]["l2"], (mi_in4, c4["aiq"], st4["entries"].get("seori.entry.v1.k26e30")))
        page.click("#stmtList .stmt[data-key='k26e30'] .kk26-in")
        page.fill("#stmtList .stmt[data-key='k26e30'] .kk26-in", "김미애")
        page.click("#stmtList .stmt[data-key='k26e30'] .kk26-ok")
        page.wait_for_timeout(350)
        d5 = page.evaluate(MEASURE_JS)
        c5 = card_map(d5)["미애"]
        st5 = store_js(page)
        db5 = {v["name"]: v for v in st5["addrdb"].values()}
        ok("B17 ✓ 버튼 저장 → 저장 칩 '김미애' · 재발송 강조 · entries.k26e30.kakao · addrdb 새 줄 '미애'",
           "kk26-saved" in c5["field"]["cls"] and "김미애" in c5["field"]["text"] and c5["aiBtn"]["ready"]
           and st5["entries"].get("seori.entry.v1.k26e30", {}).get("kakao") == "김미애"
           and db5.get("미애", {}).get("kakao") == "김미애", (c5["field"], db5.get("미애")))

        # ⑤ 하늘 Enter 저장 → 저장 칩 탭 수정 → Esc 되돌리기
        wait_toast_gone(page)
        page.click("#stmtList .stmt[data-key='k26e20'] .kk26-in")
        page.fill("#stmtList .stmt[data-key='k26e20'] .kk26-in", "하늘엄마")
        page.keyboard.press("Enter")
        page.wait_for_timeout(350)
        d6 = page.evaluate(MEASURE_JS)
        c6 = card_map(d6)["하늘"]
        st6 = store_js(page)
        ok("B18 하늘 직접 입력 '하늘엄마' + Enter → 저장 칩 · 재발송 강조 · entries.k26e20.kakao",
           "kk26-saved" in c6["field"]["cls"] and "하늘엄마" in c6["field"]["text"] and c6["aiBtn"]["ready"]
           and st6["entries"].get("seori.entry.v1.k26e20", {}).get("kakao") == "하늘엄마", c6["field"])
        wait_toast_gone(page)
        page.click("#stmtList .stmt[data-key='k26e20'] .kk26-saved b")
        page.wait_for_timeout(300)
        d7 = page.evaluate(MEASURE_JS)
        h_in7 = [i for i in d7["inputs"] if i["cardKey"] == "k26e20"]
        ok("B19 저장 칩 탭 → 그 자리 입력칸(하늘엄마 미리 채움 · 포커스)",
           bool(h_in7) and h_in7[0]["value"] == "하늘엄마" and h_in7[0]["focused"], h_in7)
        page.fill("#stmtList .stmt[data-key='k26e20'] .kk26-in", "하늘맘2")
        page.keyboard.press("Enter")
        page.wait_for_timeout(350)
        d8 = page.evaluate(MEASURE_JS)
        c8 = card_map(d8)["하늘"]
        st8 = store_js(page)
        ok("B20 수정 저장 '하늘맘2' → 저장 칩 갱신 · entries.k26e20.kakao = 하늘맘2 · regulars 없음(addrdb 갱신)",
           "하늘맘2" in c8["field"]["text"] and st8["entries"].get("seori.entry.v1.k26e20", {}).get("kakao") == "하늘맘2",
           (c8["field"], st8["entries"].get("seori.entry.v1.k26e20")))
        wait_toast_gone(page)
        page.click("#stmtList .stmt[data-key='k26e20'] .kk26-saved b")
        page.wait_for_timeout(250)
        page.fill("#stmtList .stmt[data-key='k26e20'] .kk26-in", "임시값")
        page.keyboard.press("Escape")
        page.wait_for_timeout(300)
        d9 = page.evaluate(MEASURE_JS)
        c9 = card_map(d9)["하늘"]
        st9 = store_js(page)
        ok("B21 저장 칩 수정 중 Esc → 원래 저장 값('하늘맘2')으로 복구 · 저장 안 바뀜",
           "kk26-saved" in c9["field"]["cls"] and "하늘맘2" in c9["field"]["text"]
           and st9["entries"].get("seori.entry.v1.k26e20", {}).get("kakao") == "하늘맘2", c9["field"])

        # ⑥ 마미 저장 칩의 📋 복사 — 입력칸으로 안 바뀌고 카톡 아이디만 복사
        wait_toast_gone(page)
        page.click("#stmtList .stmt[data-key='k26e40'] .kk26-saved .kcp")
        page.wait_for_timeout(300)
        d10 = page.evaluate(MEASURE_JS)
        c10 = card_map(d10)["마미"]
        clip = page.evaluate("async () => { try { return await navigator.clipboard.readText(); } catch (e) { return 'ERR:' + e.message; } }")
        ok("B22 마미 📋 복사 — 저장 칩 유지(수정 모드 아님) · 클립보드 '조혜경마미'",
           "kk26-saved" in c10["field"]["cls"] and clip == "조혜경마미", (c10["field"]["cls"], clip))

        # ⑦ 빈 값 저장 차단 (소라)
        wait_toast_gone(page)
        page.click("#stmtList .stmt[data-key='k26e60'] .kk26-in")
        page.fill("#stmtList .stmt[data-key='k26e60'] .kk26-in", "   ")
        page.keyboard.press("Enter")
        page.wait_for_timeout(300)
        d11 = page.evaluate(MEASURE_JS)
        st11 = store_js(page)
        ok("B23 빈 값(공백) Enter → '카톡 닉네임을 적어 주세요' 토스트 · 저장 안 됨 · 입력칸 그대로",
           "적어 주세요" in d11["toastText"] and st11["entries"].get("seori.entry.v1.k26e60", {}).get("kakao") == ""
           and any(i["cardKey"] == "k26e60" for i in d11["inputs"]), (d11["toastText"], st11["entries"].get("seori.entry.v1.k26e60")))

        # ⑧ 스텔라 🔄 AI 재발송 → mock 큐에 저장된 새 kakao 로 요청됨
        wait_toast_gone(page)
        page.click("#stmtList .stmt[data-key='k26e10'] .sendrow .btn.ai-send.retry")
        page.wait_for_timeout(400)
        d12 = page.evaluate(MEASURE_JS)
        c12 = card_map(d12)["스텔라"]
        st12 = store_js(page)
        ent = [x for x in st12["aiq"] if x.get("key", "").endswith("|g:k26e10")]
        ok("B24 스텔라 🔄 AI 재발송 → 배지 ⏳ 요청됨 · mock 큐 status=requested · kakao=김승희콩타작 스텔라(payload 새 값)",
           "요청됨" in c12["badge"] and bool(ent) and ent[0].get("status") == "requested"
           and ent[0].get("kakao") == "김승희콩타작 스텔라" and not c12["aiBtn"]["ready"],
           (c12["badge"], ent[:1]))

        # 스크린샷 (390)
        wait_toast_gone(page)
        page.evaluate("() => window.scrollTo(0, 0)")
        page.wait_for_timeout(200)
        page.screenshot(path=os.path.join(PREVIEW, "v26_390_kakao.png"), full_page=True)
        page.screenshot(path=os.path.join(PREVIEW, "v26_390_kakao_first.png"))

        # ⑨ reload → 저장 칩 유지
        page.reload(wait_until="load")
        page.wait_for_timeout(600)
        page.click(".tabbar .tb[data-tab='statement']")
        page.wait_for_function("() => document.querySelectorAll('#stmtList .stmt').length >= 6", timeout=6000)
        page.wait_for_timeout(300)
        d13 = page.evaluate(MEASURE_JS)
        cm13 = card_map(d13)
        ok("B25 reload 뒤에도 저장 칩 유지 — 스텔라(김승희콩타작 스텔라) · 루나(루나공방) · 미애(김미애) · 하늘(하늘맘2) · 마미(조혜경마미)",
           all("kk26-saved" in cm13[n]["field"]["cls"] and v in cm13[n]["field"]["text"]
               for n, v in [("스텔라", "김승희콩타작 스텔라"), ("루나", "루나공방"), ("미애", "김미애"),
                            ("하늘", "하늘맘2"), ("마미", "조혜경마미")]),
           {n: cm13[n]["field"]["text"] for n in ("스텔라", "루나", "미애", "하늘", "마미")})
        ok("B26 reload 뒤 레이아웃 — 넘침 0 · 잘림 0", not d13["overflow"] and not d13["clipped"] and not d13["docOverflowX"],
           (d13["overflow"], d13["clipped"]))
        ok("B27 390 콘솔/페이지 오류 0", not errs, errs[:4])
    finally:
        ctx.close()


def run_calendar(browser):
    ctx = new_context(browser, 390, 844)
    page = ctx.new_page()
    errs = []
    page.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
    page.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
    try:
        page.goto(f"http://127.0.0.1:{PORT}/index.html?mock=1", wait_until="load")
        page.wait_for_function("() => document.querySelectorAll('#todayList .trow').length >= 6", timeout=8000)
        page.wait_for_timeout(300)
        o = page.evaluate(CAL_MEASURE_JS)
        ok("C1 처음엔 두 달력 모두 접힘 — aria-expanded=false · hidden · 1번 탭 날짜 바에 '오늘 판매 입력'과 날짜",
           o["toggle1"]["expanded"] == "false" and o["toggle2"]["expanded"] == "false"
           and o["cal1"]["hidden"] and o["cal2"]["hidden"] and "오늘 판매 입력" in o["bar1Text"] and TODAY_MD in o["today1"]
           and TODAY_LABEL.split()[-1] in o["today1"], (o["toggle1"], o["bar1Text"], o["today1"]))
        page.screenshot(path=os.path.join(PREVIEW, "v26_390_cal_collapsed_tab1.png"))

        # 1번 탭 달력 펼침
        page.click("#kkcalToggle1")
        page.wait_for_timeout(300)
        t1 = page.evaluate(CAL_MEASURE_JS)
        exp12 = {k: f"{v}건" for k, v in EXPECT_COUNTS.items() if k.startswith("2026-12-")}
        cnt1 = {x["ds"]: x["cnt"] for x in t1["cal1"]["withCount"]}
        ok("C2 1번 탭 📅 달력 펼침 — 2026년 12월 · 31칸 · 매출 있는 날 N건(큰 달력 saleDayStat과 동일) · 오늘 선택",
           (not t1["cal1"]["hidden"]) and t1["cal1"]["title"] == "2026년 12월" and t1["cal1"]["dayCount"] == 31
           and cnt1 == exp12 and t1["cal1"]["sel"] == [TODAY] and t1["cal1"]["today"] == [TODAY]
           and t1["toggle1"]["expanded"] == "true", (t1["cal1"]["title"], cnt1, exp12))
        ok("C3 1번 탭 달력 푸터 — v29: '날짜를 누르면 그날 등록 내역을 불러와요 · 고치면 자동 저장'",
           "등록 내역을 불러와요" in t1["cal1"]["foot"] and "고치면 자동 저장" in t1["cal1"]["foot"], t1["cal1"]["foot"])
        page.evaluate("() => window.scrollTo(0, 0)")
        page.wait_for_timeout(150)
        page.screenshot(path=os.path.join(PREVIEW, "v26_390_cal_tab1.png"))

        # 1번 탭 달력 ◀ 11월 → ▶ 12월
        page.click("#kkcal1 [data-kknav='-1']")
        page.wait_for_timeout(200)
        pm = page.evaluate(CAL_MEASURE_JS)
        exp11 = {k: f"{v}건" for k, v in EXPECT_COUNTS.items() if k.startswith("2026-11-")}
        ok("C4 1번 탭 달력 ◀ → 2026년 11월 · 11/30 2건",
           pm["cal1"]["title"] == "2026년 11월" and {x["ds"]: x["cnt"] for x in pm["cal1"]["withCount"]} == exp11, pm["cal1"]["title"])
        page.click("#kkcal1 [data-kknav='1']")
        page.wait_for_timeout(200)

        # 1번 탭 달력에서 12/19 탭 → v29: 2번 탭으로 강제 이동하지 않고 그 자리에서 그날 등록 내역을 불러온다
        page.click("#kkcal1 [data-kkcal='2026-12-19']")
        page.wait_for_timeout(400)
        p1 = page.evaluate(CAL_MEASURE_JS)
        past_cls = page.evaluate("() => document.getElementById('kkcalBar1').className")
        ok("C5 1번 탭 달력에서 12/19 탭 → v29: 1번 탭 유지 · 날짜 2026-12-19 · 3장 · 달력 닫힘 · 과거 날짜 배지 · 토스트",
           p1["currentTab"] == "input" and p1["stmtDate"] == "2026-12-19" and len(p1["cards"]) == 3
           and p1["cal1"]["hidden"] and "v29-past" in past_cls and ("12월 19일" in p1["toastText"]) and ("불러왔" in p1["toastText"]),
           (p1["currentTab"], p1["stmtDate"], len(p1["cards"]), p1["toastText"], past_cls))
        wait_toast_gone(page)
        page.click(".tabbar .tb[data-tab='statement']")
        page.wait_for_timeout(350)
        page.click("#btnToday")
        page.wait_for_timeout(350)
        p2 = page.evaluate(CAL_MEASURE_JS)
        ok(f"C6 '오늘' 버튼 → 오늘({_TN.month}/{_TN.day}) 정산서 6장 · 날짜 글자 '{_TN.year}년 {TODAY_LABEL}'",
           p2["stmtDate"] == TODAY and len(p2["cards"]) == 6 and TODAY_MD in p2["now2"] and TODAY_LABEL.split()[-1] in p2["now2"]
           and TODAY_MD in p2["stmtDateLabel"], (p2["stmtDate"], p2["now2"], p2["stmtDateLabel"]))

        # 2번 탭 달력 펼침
        page.evaluate("() => window.scrollTo(0, 0)")
        page.wait_for_timeout(120)
        page.screenshot(path=os.path.join(PREVIEW, "v26_390_cal_collapsed_tab2.png"))
        page.click("#kkcalToggle2")
        page.wait_for_timeout(300)
        t2 = page.evaluate(CAL_MEASURE_JS)
        cnt2 = {x["ds"]: x["cnt"] for x in t2["cal2"]["withCount"]}
        ok(f"C7 2번 탭 날짜 옆 📅 달력 펼침 — 2026년 12월 · 건수 일치 · 선택 오늘({_TN.month}/{_TN.day}) · 날짜 글자 '{_TN.year}년 {TODAY_LABEL}' · 푸터",
           (not t2["cal2"]["hidden"]) and t2["cal2"]["title"] == "2026년 12월" and cnt2 == exp12
           and t2["cal2"]["sel"] == [TODAY] and TODAY_MD in t2["now2"]
           and "날짜를 누르면 그날 정산서로 바로 가요" in t2["cal2"]["foot"], (t2["cal2"]["title"], cnt2))
        page.evaluate("() => window.scrollTo(0, 0)")
        page.wait_for_timeout(120)
        page.screenshot(path=os.path.join(PREVIEW, "v26_390_cal_tab2.png"))

        # ◀ 11월 → ▶▶ 2027년 1월 → ◀ 12월
        page.click("#kkcal2 [data-kknav='-1']")
        page.wait_for_timeout(200)
        m11 = page.evaluate(CAL_MEASURE_JS)
        ok("C8 2번 탭 달력 ◀ → 2026년 11월 · 11/30 2건", m11["cal2"]["title"] == "2026년 11월"
           and {x["ds"]: x["cnt"] for x in m11["cal2"]["withCount"]} == exp11, m11["cal2"]["title"])
        page.click("#kkcal2 [data-kknav='1']")
        page.wait_for_timeout(150)
        page.click("#kkcal2 [data-kknav='1']")
        page.wait_for_timeout(200)
        m01 = page.evaluate(CAL_MEASURE_JS)
        ok("C9 2번 탭 달력 ▶▶ → 2027년 1월 · 1/2 1건", m01["cal2"]["title"] == "2027년 1월"
           and {x["ds"]: x["cnt"] for x in m01["cal2"]["withCount"]} == {"2027-01-02": "1건"}, m01["cal2"]["title"])
        page.click("#kkcal2 [data-kknav='-1']")
        page.wait_for_timeout(150)

        # 12/18 탭 → 그날 정산서 6장 · 달력 닫힘
        page.click("#kkcal2 [data-kkcal='2026-12-18']")
        page.wait_for_timeout(400)
        p3 = page.evaluate(CAL_MEASURE_JS)
        ok("C10 2번 탭 달력에서 12/18 탭 → 그날 정산서 6장 · 달력 닫힘 · 날짜 글자 갱신 · 토스트",
           p3["stmtDate"] == "2026-12-18" and len(p3["cards"]) == 6 and p3["cal2"]["hidden"]
           and "12월 18일" in p3["stmtDateLabel"] and "12월 18일 정산서로 이동" in p3["toastText"],
           (p3["stmtDate"], len(p3["cards"]), p3["stmtDateLabel"], p3["toastText"]))
        ok("C11 달력 레이아웃(390) — 넘침 0 · 잘림 0 · 칸 잘림 0 · 칸이 화면 안",
           all(not x["overflow"] and not x["docOverflowX"] for x in (o, t1, t2, p3))
           and all(not x["clipped"] for x in (t1, t2))
           and not t1["cal1"]["clippedCells"] and not t2["cal2"]["clippedCells"]
           and t2["cal2"]["inView"] and t1["cal1"]["inView"],
           (t1["overflow"], t1["clipped"], t2["overflow"], t2["clipped"], t1["cal1"]["clippedCells"], t2["cal2"]["clippedCells"]))
        ok("C12 390 달력 콘솔/페이지 오류 0", not errs, errs[:4])
    finally:
        ctx.close()


def run_320(browser):
    ctx = new_context(browser, 320, 568)
    page = ctx.new_page()
    errs = []
    page.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
    page.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
    try:
        open_tab2(page)
        d0 = page.evaluate(MEASURE_JS)
        ok("D1 320×568 2번 탭 — 카드 6장 · 가로 넘침 0 · 글자 잘림 0 · 카드 밖 넘침 0 · 입력칸/후보 칩 카드 안",
           len(d0["cards"]) == 6 and not d0["overflow"] and not d0["clipped"] and not d0["docOverflowX"]
           and all(not c["out"] for c in d0["cards"]) and all(c["field"]["inCard"] for c in d0["cards"])
           and all(all(x["inCard"] for x in c["cands"]) for c in d0["cards"]),
           (d0["overflow"], d0["clipped"], [c["name"] for c in d0["cards"] if c["out"]]))
        ok("D2 320 좁은 화면 — 발송못함 배지(.v23aistat)가 카드 밖으로 넘치지 않고 줄바꿈 · 후보 칩 잘림 0",
           all(not any(x["clipped"] for x in c["cands"]) for c in d0["cards"])
           and all((c["badge"] == "" or c["field"]["inCard"]) for c in d0["cards"])
           and page.evaluate("""() => [...document.querySelectorAll('#stmtList .v23aistat')].every(b => {
                 const card = b.closest('.stmt').getBoundingClientRect(); const r = b.getBoundingClientRect();
                 return r.right <= card.right + 0.5 && b.scrollWidth <= b.clientWidth + 1; })"""),
           [c["badge"] for c in d0["cards"]])
        page.screenshot(path=os.path.join(PREVIEW, "v26_320_kakao_first.png"))
        page.screenshot(path=os.path.join(PREVIEW, "v26_320_kakao_full.png"), full_page=True)

        # 320 달력 펼침
        page.click("#kkcalToggle2")
        page.wait_for_timeout(300)
        c2 = page.evaluate(CAL_MEASURE_JS)
        ok("D3 320×568 2번 탭 📅 달력 펼침 — 31칸 · 가로 넘침 0 · 잘림 0 · 칸 잘림 0 · 화면 안",
           c2["cal2"]["dayCount"] == 31 and not c2["overflow"] and not c2["clipped"]
           and not c2["docOverflowX"] and not c2["cal2"]["clippedCells"] and c2["cal2"]["inView"] and not c2["toggle2"]["clipped"],
           (c2["overflow"], c2["clipped"], c2["cal2"]["clippedCells"], c2["cal2"]["rect"]))
        page.evaluate("() => window.scrollTo(0, 0)")
        page.wait_for_timeout(120)
        page.screenshot(path=os.path.join(PREVIEW, "v26_320_cal_tab2.png"))
        page.click("#kkcalToggle2")
        page.wait_for_timeout(200)

        # 1번 탭 (320) — 날짜 바 · 달력
        page.click(".tabbar .tb[data-tab='input']")
        page.wait_for_timeout(350)
        page.click("#kkcalToggle1")
        page.wait_for_timeout(300)
        c1 = page.evaluate(CAL_MEASURE_JS)
        ok("D4 320×568 1번 탭 📅 달력 펼침 — 31칸 · 가로 넘침 0 · 잘림 0 · 칸 잘림 0 · 화면 안",
           c1["cal1"]["dayCount"] == 31 and not c1["overflow"] and not c1["clipped"]
           and not c1["docOverflowX"] and not c1["cal1"]["clippedCells"] and c1["cal1"]["inView"] and not c1["toggle1"]["clipped"],
           (c1["overflow"], c1["clipped"], c1["cal1"]["clippedCells"]))
        page.evaluate("() => window.scrollTo(0, 0)")
        page.wait_for_timeout(120)
        page.screenshot(path=os.path.join(PREVIEW, "v26_320_cal_tab1.png"))
        page.click("#kkcal1 [data-kkcal='2026-12-19']")
        page.wait_for_timeout(350)
        c1b = page.evaluate(CAL_MEASURE_JS)
        ok("D5 320 1번 탭 달력에서 12/19 → v29: 1번 탭 유지 · 과거 날짜 3장", c1b["currentTab"] == "input"
           and c1b["stmtDate"] == "2026-12-19" and len(c1b["cards"]) == 3
           and "v29-past" in page.evaluate("() => document.getElementById('kkcalBar1').className"),
           (c1b["currentTab"], c1b["stmtDate"], len(c1b["cards"])))
        ok("D6 320×568 콘솔/페이지 오류 0", not errs, errs[:4])
    finally:
        ctx.close()


def prod_seed_js(now_ms: int) -> str:
    """운영 12/19 ai_send_queue failed 문서의 실제 failReason 형식 재현 (cand[] 없음)."""
    def pk(eid):
        return f"{TODAY}|g:{eid}"
    rows = [
        ("kp10", 10, "스텔라", "동명이인 후보 2개 방(김승희콩타작 스텔라·박명옥스텔라) — 카톡 닉네임 없어 확정 불가"),
        ("kp20", 20, "가을", "후보 2개 방(이가을(이가을)·가을향기) — 이가을과 구분 불가"),
        ("kp30", 30, "아리산", "첨부 사진 1장이 서버(photo_items)에 없어 미발송 — 사진 다시 첨부 후 재요청"),
        ("kp40", 40, "하늘", "동명이인 후보 여러 방(율사랑❤️김하늘 등) — 확정 불가"),
    ]
    entries = [{"id": eid, "no": no, "tiktok": tk, "kakao": "", "price": 10000, "date": TODAY} for eid, no, tk, _ in rows]
    aiq = [{"key": pk(eid), "date": TODAY, "name": tk, "tiktok": tk, "kakao": "", "status": "failed",
            "failReason": fr, "requestedAt": now_ms - 900000, "failedAt": now_ms - 800000, "updatedAt": now_ms - 800000}
           for eid, _, tk, fr in rows]
    data = {"pin": PIN_HASH, "today": TODAY, "entries": entries, "aiq": aiq}
    return r"""
(function(){
  try { if (sessionStorage.getItem('__v26_prod_seeded')) return; sessionStorage.setItem('__v26_prod_seeded', '1'); } catch (e) {}
  try { localStorage.clear(); } catch (e) {}
  var S = __SEED__;
  localStorage.setItem('seori.pin.v1', S.pin);
  localStorage.setItem('seori.pinok.v1', S.pin);
  S.entries.forEach(function(e){
    localStorage.setItem('seori.entry.v1.' + e.id, JSON.stringify({
      id: e.id, no: e.no, date: e.date, tiktok: e.tiktok, kakao: '', price: e.price,
      ts: e.date + 'T10:00:00', updatedAt: e.no
    }));
  });
  localStorage.setItem('seori.aiq.mock.v1', JSON.stringify(S.aiq));
  localStorage.setItem('seori.dayclose.v1.recs', '[]');
})();
""".replace("__SEED__", json.dumps(data, ensure_ascii=False))


def run_prod_fallback(browser):
    """운영 실데이터 failReason 형식(12/19 ai_send_queue failed 12건) 그대로 — fallback 파싱 · 긴 배지 줄바꿈."""
    ctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                              locale="ko-KR", timezone_id="Asia/Seoul", service_workers="block")
    ctx.add_init_script(prod_seed_js(int(datetime.datetime.now(KST).timestamp() * 1000)))
    page = ctx.new_page()
    errs = []
    page.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
    page.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
    try:
        open_tab2(page, wait_cards=4)
        d = page.evaluate(MEASURE_JS)
        cm = card_map(d)
        ok("E1 운영 failReason '후보 2개 방(A·B)' → '·' 로 나눠 후보 칩 2개 [김승희콩타작 스텔라, 박명옥스텔라]",
           [c["text"] for c in cm["스텔라"]["cands"]] == ["김승희콩타작 스텔라", "박명옥스텔라"], cm["스텔라"]["cands"])
        ok("E2 운영 failReason '후보 2개 방(이가을(이가을)·가을향기)' 중첩 괄호 → 후보 칩 2개 [이가을(이가을), 가을향기]",
           [c["text"] for c in cm["가을"]["cands"]] == ["이가을(이가을)", "가을향기"], cm["가을"]["cands"])
        ok("E3 운영 failReason '첨부 사진 1장이 서버(photo_items)에 없어…' → 후보 칩 0개 (괄호를 후보로 오해 안 함)",
           len(cm["아리산"]["cands"]) == 0, cm["아리산"]["cands"])
        ok("E4 운영 failReason '동명이인 후보 여러 방(율사랑❤️김하늘 등)' → '등' 떼고 후보 칩 1개 [율사랑❤️김하늘]",
           [c["text"] for c in cm["하늘"]["cands"]] == ["율사랑❤️김하늘"], cm["하늘"]["cands"])
        badge_wrap = page.evaluate("""() => [...document.querySelectorAll('#stmtList .v23aistat')].map(b => {
            const card = b.closest('.stmt').getBoundingClientRect(), r = b.getBoundingClientRect();
            return { text: b.textContent.trim().slice(0, 30), inCard: r.right <= card.right + 0.5 && r.left >= card.left - 0.5,
                     fits: b.scrollWidth <= b.clientWidth + 1, right: Math.round(r.right) }; })""")
        ok("E5 긴 ⚠️ 발송못함 배지 — 390px 에서도 카드 안 · 줄바꿈으로 잘림 0 · 화면 가로 넘침 0 · 카드 밖 넘침 0",
           all(x["inCard"] and x["fits"] for x in badge_wrap) and not d["overflow"] and not d["clipped"] and not d["docOverflowX"]
           and all(not c["out"] for c in d["cards"]), (badge_wrap, d["overflow"], d["clipped"]))
        page.screenshot(path=os.path.join(PREVIEW, "v26_390_prod_fallback.png"), full_page=True)
        ok("E6 운영 failReason 형식 콘솔 오류 0", not errs, errs[:4])
    finally:
        ctx.close()



def main():
    srv = serve()
    try:
        checks_static()
        with sync_playwright() as p:
            browser = p.chromium.launch(args=["--no-sandbox"])
            try:
                run_ui_390(browser)
                run_calendar(browser)
                run_prod_fallback(browser)
                run_320(browser)
            finally:
                browser.close()
    finally:
        srv.shutdown()
    json.dump({"results": results}, open(os.path.join(LOGS, "test_v26_ui_result.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    bad = [r for r in results if not r[1]]
    print(f"\n=== {len(results) - len(bad)}/{len(results)} 통과 ===")
    if bad:
        print("실패:")
        for n, _, d in bad:
            print(" -", n, "—", str(d)[:400])
        raise SystemExit(1)


if __name__ == "__main__":
    main()
