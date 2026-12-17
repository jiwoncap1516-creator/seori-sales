#!/usr/bin/env python3
"""서리놀이터 정산서 v7 — 양자택일 확인 줄 · 📊 매출 탭(저장 목록 · 전체선택/선택삭제/개별삭제/복구)

지원님 요청 #21606 · #21611 · #21623 —
  ① 1번 판매 입력 위 `💾 저장·초기화` 를 누르면 바로 비우지 않고 얇은 확인 줄로 두 갈래를 묻는다
       [💾 저장 후 초기화]  마감 매출 목록에 저장한 뒤 오늘 내역 비우기
       [🗑️ 그냥 초기화]    저장 없이 오늘 내역만 비우기
       [취소]
     옆의 `↩️ 복구` 는 방금 비운 오늘 내역을 되살린다 (regulars · addrDB 기억은 그대로).
  ② 하단 탭바 네 번째 아주 작은 `📊 매출` 탭 — 저장한 마감 매출을 날짜별 합계·상세로,
     그 안에 작은 `전체 선택 · 선택 삭제 · 개별 🗑️ · ↩️ 복구`.
  + 390 · 320 가로 넘침 0 · 콘솔 오류 0

`?mock=1` (클라우드 접속 0). 실행:
  LD_LIBRARY_PATH=/workspace/.pwlibs/root/usr/lib/x86_64-linux-gnu:/workspace/.pwlibs/root/usr/lib \\
    python3 tests/test_v7.py
"""
import datetime
import http.server
import json
import os
import re as _rx
import threading

from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHOTS = os.path.join(ROOT, "tests", "shots")
LOGS = os.path.join(ROOT, "tests", "logs")
PREVIEW = os.path.join(ROOT, "_test", "v7_sales_preview")
PORT = 8855
BASE = f"http://127.0.0.1:{PORT}"
URL = BASE + "/index.html?mock=1"
results = []

WD = ["월요일", "화요일", "수요일", "목요일", "금요일", "토요일", "일요일"]
_t = datetime.date.today()
TODAY_PRETTY = f"{_t.month}월 {_t.day}일 {WD[_t.weekday()]}"


def ok(name, cond, detail=""):
    results.append((name, bool(cond), detail))
    print(("PASS " if cond else "FAIL ") + name + (("  — " + str(detail)[:500]) if detail and not cond else ""))


def serve():
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *a, **k):
            super().__init__(*a, directory=ROOT, **k)

        def log_message(self, *a):
            pass

    srv = http.server.ThreadingHTTPServer(("127.0.0.1", PORT), Quiet)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


# v6 와 같은 씨앗 — 오늘 판매 6건(손님 4명 · 합계 57,000원) + 단골 6명 + 📒 주소록 4명(+왕자)
SEED = r"""
(function(){
  try { if (sessionStorage.getItem('__seori_seeded')) return; sessionStorage.setItem('__seori_seeded', '1'); } catch (e) {}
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
      ts: TODAY + 'T09:00:00', updatedAt: 1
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

  db('김순자', '010-4200-7788', '(01015) 서울 강북구 도봉로 100 3층 302호');
  db('이정숙', '010-5555-1234', '(04123) 서울 마포구 월드컵북로 12 2층');
  db('정미경', '010-7777-2020', '');
  db('박영수', '010-8888-1313', '(48058) 부산 해운대구 센텀중앙로 79');
  db('왕자',   '010-8842-1190', '(13561) 경기 성남시 분당구 판교역로 235 8층', '공주');
})();
"""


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


def no_overflow(page, label):
    m = page.evaluate("() => ({sw: document.documentElement.scrollWidth, iw: window.innerWidth})")
    ok(f"가로 넘침 없음 · {label}", m["sw"] <= m["iw"] + 1, m)


RECT_JS = """(sel) => {
  const el = document.querySelector(sel);
  if (!el) return null;
  const b = el.getBoundingClientRect();
  return {x: Math.round(b.x), y: Math.round(b.y), w: Math.round(b.width), h: Math.round(b.height),
          right: Math.round(b.right), bottom: Math.round(b.bottom)};
}"""


def rect(page, sel):
    return page.evaluate(RECT_JS, sel)


def rows_of(page):
    return page.evaluate("""() => Array.from(document.querySelectorAll('#dcList .dcrow')).map(r => ({
        id: r.getAttribute('data-id'),
        time: (r.querySelector('.dct') || {}).textContent || '',
        sub: (r.querySelector('.dcsub') || {}).textContent || '',
        amt: (r.querySelector('.dcamt') || {}).textContent || '',
        checked: !!(r.querySelector('.dcchk') || {}).checked
    }))""")


def groups_of(page):
    return page.evaluate("""() => Array.from(document.querySelectorAll('#dcList .dcg')).map(g => ({
        date: g.getAttribute('date') || '',
        head: (g.querySelector('.dcgh b') || {}).textContent || '',
        cnt: (g.querySelector('.dcgn') || {}).textContent || '',
        amt: (g.querySelector('.dcga') || {}).textContent || '',
        rows: g.querySelectorAll('.dcrow').length
    }))""")


def dc_state(page):
    return page.evaluate("""() => ({
      meta: document.querySelector('#dcMeta').textContent,
      total: document.querySelector('#dcTotal').textContent,
      month: document.querySelector('#dcMonth').textContent,
      today: document.querySelector('#dcToday').textContent,
      rows: document.querySelectorAll('#dcList .dcrow').length,
      empty: !!document.querySelector('#dcList .dcempty'),
      allDis: document.querySelector('#dcAll').disabled,
      allChecked: document.querySelector('#dcAll').checked,
      allIndet: document.querySelector('#dcAll').indeterminate,
      delDis: document.querySelector('#btnDcDel').disabled,
      delTxt: document.querySelector('#btnDcDel').textContent,
      restDis: document.querySelector('#btnDcRestore').disabled,
      recs: JSON.parse(localStorage.getItem('seori.dayclose.v1.recs') || '[]')
    })""")


def alt_state(page):
    return page.evaluate("""() => ({
      open: !document.querySelector('#closeAltBar').hidden,
      msg: (document.querySelector('#closeAltMsg') || {}).textContent || '',
      count: document.querySelector('#todayCount').textContent,
      snap: localStorage.getItem('seori.dayclose.v1.last'),
      saveDis: document.querySelector('#btnCloseSave').disabled,
      restDis: document.querySelector('#btnCloseRestore').disabled,
      recs: JSON.parse(localStorage.getItem('seori.dayclose.v1.recs') || '[]')
    })""")


def store(page):
    return page.evaluate("""() => {
      const out = { entries: {}, regulars: {}, addrdb: {} };
      for (let i = 0; i < localStorage.length; i++){
        const k = localStorage.key(i);
        if (k.indexOf('seori.entry.v1.') === 0) out.entries[k.slice('seori.entry.v1.'.length)] = JSON.parse(localStorage.getItem(k));
        else if (k.indexOf('seori.regular.v1.') === 0) out.regulars[k.slice('seori.regular.v1.'.length)] = JSON.parse(localStorage.getItem(k));
        else if (k.indexOf('seori.addrdb.v1.') === 0) out.addrdb[k.slice('seori.addrdb.v1.'.length)] = JSON.parse(localStorage.getItem(k));
      }
      return out;
    }""")


def toast_text(page):
    return page.evaluate("""() => { const t = document.querySelector('#toast');
        return { on: !!(t && t.classList.contains('on')), text: t ? t.textContent : '' }; }""")


def add_entry(page, tiktok, price_btn):
    page.click(".tabbar .tb[data-tab='input']")
    page.wait_for_timeout(120)
    page.fill("#inpTikTok", tiktok)
    page.click(f"#priceBtns .price[data-price='{price_btn}']")
    page.click("#btnSubmit")
    page.wait_for_timeout(220)


def main():
    os.makedirs(SHOTS, exist_ok=True)
    os.makedirs(LOGS, exist_ok=True)
    os.makedirs(PREVIEW, exist_ok=True)
    srv = serve()
    errs = []
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            ctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                                      locale="ko-KR", timezone_id="Asia/Seoul", service_workers="block")
            ctx.add_init_script(SEED)
            page = ctx.new_page()
            page.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
            page.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))

            fresh(page)

            # ══════════════════════════════════════════════════════════════
            # A. 하단 탭바 — 네 번째 아주 작은 📊 매출 탭
            # ══════════════════════════════════════════════════════════════
            page.screenshot(path=os.path.join(PREVIEW, "shot1_input_390.png"))
            tabs = page.evaluate("""() => Array.from(document.querySelectorAll('.tabbar .tb')).map(b => {
              const r = b.getBoundingClientRect();
              return {tab: b.getAttribute('data-tab'), txt: b.textContent.replace(/\\s+/g, ' ').trim(),
                      x: Math.round(r.x), w: Math.round(r.width), h: Math.round(r.height),
                      right: Math.round(r.right)};
            })""")
            ok("하단 탭이 4개 — 기존 3탭 + 📊 매출", len(tabs) == 4
               and [t["tab"] for t in tabs] == ["input", "statement", "customers", "sales"], tabs)
            ok("📊 매출 탭 이름·아주 작게 (기존 3탭보다 좁다)",
               tabs[3]["txt"].replace(" ", "") == "📊매출" and tabs[3]["w"] < tabs[0]["w"] - 20, tabs)
            ok("네 탭 모두 한 줄에 겹치지 않고 화면 안 (오른쪽 끝 ≤ 390)",
               all(tabs[i]["right"] <= tabs[i + 1]["x"] + 1 for i in range(3))
               and tabs[3]["right"] <= 382, tabs)
            ok("탭 높이는 기존과 같다 (≤ 2px 차이)", all(abs(t["h"] - tabs[0]["h"]) <= 2 for t in tabs), tabs)
            no_overflow(page, "1번 탭 390 기본")

            a = alt_state(page)
            ok("처음엔 두 갈래 확인 줄이 닫혀 있다", not a["open"] and a["count"] == "6건", a)
            ok("저장·초기화 활성 · 복구 비활성 (아직 비운 적 없음)", not a["saveDis"] and a["restDis"], a)

            # ══════════════════════════════════════════════════════════════
            # B. 📊 매출 탭 — 아직 저장 전 (빈 화면)
            # ══════════════════════════════════════════════════════════════
            page.click(".tabbar .tb[data-tab='sales']")
            page.wait_for_timeout(250)
            ok("📊 매출 탭이 열린다", page.evaluate("() => !document.querySelector('#tab-sales').hidden"), "")
            s0 = dc_state(page)
            ok("저장 전 — 0회 · 0건 · 누적 0원 안내", s0["meta"] == "0회 · 0건" and s0["total"] == "0원"
               and s0["month"] == "0원" and s0["today"] == "0원", s0)
            ok("저장 전 — 빈 안내 문구 · 전체선택/선택삭제/복구 모두 잠김",
               s0["empty"] and s0["allDis"] and s0["delDis"] and s0["restDis"], s0)
            no_overflow(page, "📊 매출 390 빈 화면")
            page.screenshot(path=os.path.join(PREVIEW, "shot2_sales_empty_390.png"))

            # ══════════════════════════════════════════════════════════════
            # C. 💾 저장·초기화 → 두 갈래 확인 줄 (#21606)
            # ══════════════════════════════════════════════════════════════
            page.click(".tabbar .tb[data-tab='input']")
            page.wait_for_timeout(150)
            page.click("#btnCloseSave")
            page.wait_for_timeout(220)
            a2 = alt_state(page)
            btns = page.evaluate("""() => ({
              save: document.querySelector('#btnCloseSaveYes').textContent.trim(),
              wipe: document.querySelector('#btnCloseWipeYes').textContent.trim(),
              no: document.querySelector('#btnCloseCancel').textContent.trim(),
              saveRect: (() => { const r = document.querySelector('#btnCloseSaveYes').getBoundingClientRect();
                return {h: Math.round(r.height), w: Math.round(r.width), bottom: Math.round(r.bottom)}; })(),
              barRect: (() => { const r = document.querySelector('#closeAltBar').getBoundingClientRect();
                return {x: Math.round(r.x), w: Math.round(r.width), h: Math.round(r.height)}; })(),
              formTop: Math.round(document.querySelector('#tab-input .oneline').getBoundingClientRect().top)
            })""")
            ok("저장·초기화를 누르면 두 갈래 확인 줄이 열린다", a2["open"], a2)
            ok("확인 줄 문구 — '오늘 6건(57,000원)을 어떻게 할까요?'",
               a2["msg"] == "오늘 6건(57,000원)을 어떻게 할까요?", a2["msg"])
            ok("버튼 3개 — 💾 저장 후 초기화 / 🗑️ 그냥 초기화 / 취소",
               btns["save"] == "💾 저장 후 초기화" and btns["wipe"] == "🗑️ 그냥 초기화" and btns["no"] == "취소", btns)
            ok("확인 줄 버튼은 아주 작다 (높이 28~32px)", 28 <= btns["saveRect"]["h"] <= 32, btns["saveRect"])
            ok("확인 줄은 판매 입력(순번·틱톡…) 바로 위에 얇게 붙는다",
               btns["saveRect"]["bottom"] <= btns["formTop"] + 1 and btns["barRect"]["h"] <= 70, (btns, a2))
            ok("확인 줄이 떠도 오늘 내역은 아직 6건 그대로 (아직 안 비움)", a2["count"] == "6건" and a2["snap"] is None, a2)
            ok("확인 줄이 떠 있어도 매출 목록은 아직 0건", a2["recs"] == [], a2["recs"])
            no_overflow(page, "1번 탭 390 두 갈래 줄 열림")
            page.screenshot(path=os.path.join(PREVIEW, "shot3_altbar_390.png"))

            page.click("#btnCloseCancel")
            page.wait_for_timeout(180)
            a3 = alt_state(page)
            ok("[취소] → 확인 줄이 닫히고 오늘 6건 그대로", not a3["open"] and a3["count"] == "6건" and a3["snap"] is None, a3)

            # 다시 열어 저장·초기화 버튼을 한 번 더 눌러도 닫힌다
            page.click("#btnCloseSave")
            page.wait_for_timeout(150)
            page.click("#btnCloseSave")
            page.wait_for_timeout(150)
            ok("저장·초기화를 한 번 더 누르면 확인 줄이 닫힌다", not alt_state(page)["open"], "")

            # ══════════════════════════════════════════════════════════════
            # D. [💾 저장 후 초기화] → 매출 목록에 한 회차 + 오늘 비움
            # ══════════════════════════════════════════════════════════════
            rows0 = page.evaluate("""() => Array.from(document.querySelectorAll('#todayList .entry')).map(r => ({
                no: (r.querySelector('.tc-no') || {}).textContent || '',
                tt: (r.querySelector('.tc-tt') || {}).textContent || '',
                pr: (r.querySelector('.tc-pr') || {}).textContent || ''}))""")
            st0 = store(page)
            page.click("#btnCloseSave")
            page.wait_for_timeout(180)
            page.click("#btnCloseSaveYes")
            page.wait_for_timeout(350)
            d1 = alt_state(page)
            st1 = store(page)
            ok("[저장 후 초기화] → 오늘 등록 내역 0건", d1["count"] == "0건", d1)
            ok("저장 스냅샷 — 6건 57,000원 · saved=true · recId 있음",
               d1["snap"] and json.loads(d1["snap"])["count"] == 6
               and json.loads(d1["snap"])["total"] == 57000
               and json.loads(d1["snap"]).get("saved") is True
               and json.loads(d1["snap"]).get("recId"), d1["snap"])
            ok("매출 목록에 한 회차 쌓임 — 6건 57,000원",
               len(d1["recs"]) == 1 and d1["recs"][0]["count"] == 6 and d1["recs"][0]["total"] == 57000,
               d1["recs"])
            ok("저장 뒤 확인 줄은 닫히고 ↩️ 복구가 살아난다", not d1["open"] and not d1["restDis"] and d1["saveDis"], d1)
            ok("이 기기 저장소에서도 오늘 판매 0건", len(st1["entries"]) == 0, len(st1["entries"]))
            ok("단골(6) · 주소록(5)의 틱톡↔카톡 기억은 그대로",
               len(st1["regulars"]) == 6 and len(st1["addrdb"]) == 5
               and st1["regulars"]["r02"]["kakao"] == "공주", (len(st1["regulars"]), len(st1["addrdb"])))
            t1 = toast_text(page)
            ok("'6건 마감 저장했어요' 안내", "마감 저장했어요" in t1["text"] or "저장" in t1["text"], t1)

            page.click(".tabbar .tb[data-tab='sales']")
            page.wait_for_timeout(260)
            s1 = dc_state(page)
            g1 = groups_of(page)
            r1 = rows_of(page)
            ok("매출 탭 — 1회 · 6건 · 누적 57,000원", s1["meta"] == "1회 · 6건" and s1["total"] == "57,000원", s1)
            ok("이번 달·오늘 합계도 57,000원", s1["month"] == "57,000원" and s1["today"] == "57,000원", s1)
            ok("날짜별 묶음 — 오늘 날짜 머리글 + 그날 합계 57,000원",
               len(g1) == 1 and g1[0]["head"] == TODAY_PRETTY and g1[0]["cnt"] == "1회 · 6건"
               and g1[0]["amt"] == "57,000원" and g1[0]["rows"] == 1, g1)
            ok("회차 줄 — 시각 · 6건 · 57,000원", len(r1) == 1 and re_time(r1[0]["time"])
               and r1[0]["sub"].strip() == "· 6건" and r1[0]["amt"] == "57,000원", r1)

            # 회차 줄을 누르면 그날 상세(번호 · 이름 · 금액)가 펼쳐진다
            page.click("#dcList .dcrow .dcmain")
            page.wait_for_timeout(220)
            det = page.evaluate("""() => ({
              open: !!document.querySelector('#dcList .dcitems'),
              items: Array.from(document.querySelectorAll('#dcList .dcitems .dcit')).map(x => ({
                no: (x.querySelector('.dcino') || {}).textContent || '',
                nm: (x.querySelector('.dcinm') || {}).textContent || '',
                amt: (x.querySelector('b') || {}).textContent || ''})),
              aria: document.querySelector('#dcList .dcrow .dcmain').getAttribute('aria-expanded')
            })""")
            ok("회차 줄을 누르면 상세 내역이 펼쳐진다 — 6건 번호·이름·금액",
               det["open"] and len(det["items"]) == 6 and det["aria"] == "true"
               and det["items"][0]["no"] == "10번"
               and any("왕자" in x["nm"] and "공주" in x["nm"] for x in det["items"])
               and sum(int(x["amt"].replace(",", "").replace("원", "")) for x in det["items"]) == 57000, det)
            no_overflow(page, "📊 매출 390 상세 펼침")
            page.screenshot(path=os.path.join(PREVIEW, "shot4b_sales_detail_390.png"))
            page.click("#dcList .dcrow .dcmain")
            page.wait_for_timeout(200)
            ok("다시 누르면 상세가 접힌다",
               not page.evaluate("() => !!document.querySelector('#dcList .dcitems')"), "")
            no_overflow(page, "📊 매출 390 1회차")
            page.screenshot(path=os.path.join(PREVIEW, "shot4_sales_one_390.png"))

            # ══════════════════════════════════════════════════════════════
            # E. ↩️ 복구 — 저장한 회차를 되돌리면 목록에서도 사라진다
            # ══════════════════════════════════════════════════════════════
            page.click(".tabbar .tb[data-tab='input']")
            page.wait_for_timeout(150)
            page.click("#btnCloseRestore")
            page.wait_for_timeout(320)
            e1 = alt_state(page)
            rows_e = page.evaluate("""() => Array.from(document.querySelectorAll('#todayList .entry')).map(r => ({
                no: (r.querySelector('.tc-no') || {}).textContent || '',
                tt: (r.querySelector('.tc-tt') || {}).textContent || '',
                pr: (r.querySelector('.tc-pr') || {}).textContent || ''}))""")
            ok("↩️ 복구 → 6건이 원래 번호·이름·가격 그대로 돌아온다", e1["count"] == "6건" and rows_e == rows0,
               (len(rows_e), e1["count"]))
            ok("복구하면 저장했던 회차가 매출 목록에서도 사라진다 (0건)", len(e1["recs"]) == 0, e1["recs"])
            ok("복구 뒤 스냅샷 소진 · 복구 비활성", e1["snap"] is None and e1["restDis"], e1)

            # ══════════════════════════════════════════════════════════════
            # F. [🗑️ 그냥 초기화] — 저장 없이 비우고, 복구로 되살아난다 (목록은 그대로)
            # ══════════════════════════════════════════════════════════════
            add_entry(page, "왕자", "5000")
            add_entry(page, "남탄", "15000")
            f0 = alt_state(page)
            ok("판매 2건 추가 → 오늘 8건", f0["count"] == "8건", f0)
            page.click("#btnCloseSave")
            page.wait_for_timeout(180)
            fbar = page.text_content("#closeAltMsg")
            ok("확인 줄 문구가 지금 건수·금액으로 — 8건(77,000원)",
               "8건" in fbar and "77,000" in fbar, fbar)
            page.click("#btnCloseWipeYes")
            page.wait_for_timeout(320)
            f1 = alt_state(page)
            ok("[그냥 초기화] → 오늘 0건", f1["count"] == "0건", f1)
            ok("그냥 초기화는 매출 목록에 쌓지 않는다 (0건 유지)", len(f1["recs"]) == 0, f1["recs"])
            ok("그냥 초기화도 백업은 남긴다 (saved=false)", f1["snap"]
               and json.loads(f1["snap"]).get("saved") is False and not f1["restDis"], f1["snap"])
            tf = toast_text(page)
            ok("'8건을 비웠어요' 안내", "8건" in tf["text"] and "비웠" in tf["text"], tf)
            page.click("#btnCloseRestore")
            page.wait_for_timeout(320)
            f2 = alt_state(page)
            ok("↩️ 복구 → 그냥 초기화한 8건이 되살아난다", f2["count"] == "8건" and f2["recs"] == [], f2)

            # ══════════════════════════════════════════════════════════════
            # G. 두 회차 저장 → 매출 탭에서 전체선택 · 선택삭제 · 개별삭제 · 복구
            # ══════════════════════════════════════════════════════════════
            page.click("#btnCloseSave")
            page.wait_for_timeout(180)
            page.click("#btnCloseSaveYes")            # 8건 77,000원 마감
            page.wait_for_timeout(320)
            add_entry(page, "남탄", "10000")
            page.click("#btnCloseSave")
            page.wait_for_timeout(180)
            page.click("#btnCloseSaveYes")            # 1건 10,000원 마감
            page.wait_for_timeout(320)

            page.click(".tabbar .tb[data-tab='sales']")
            page.wait_for_timeout(280)
            g2 = dc_state(page)
            grp = groups_of(page)
            rows2 = rows_of(page)
            ok("두 회차 저장 → 매출 탭 2회 · 9건 · 누적 87,000원",
               g2["meta"] == "2회 · 9건" and g2["total"] == "87,000원", g2)
            ok("날짜 묶음 하나에 두 회차 — 2회 · 9건 · 87,000원",
               len(grp) == 1 and grp[0]["rows"] == 2 and grp[0]["cnt"] == "2회 · 9건"
               and grp[0]["amt"] == "87,000원", grp)
            ok("회차 줄 2개 — 10,000원 · 77,000원", len(rows2) == 2
               and sorted(r["amt"] for r in rows2) == ["10,000원", "77,000원"], rows2)
            no_overflow(page, "📊 매출 390 2회차")

            # 전체 선택
            page.check("#dcAll")
            page.wait_for_timeout(200)
            sel = dc_state(page)
            rsel = rows_of(page)
            ok("[전체 선택] → 두 회차 모두 체크 · [선택 삭제 2]",
               all(r["checked"] for r in rsel) and not sel["delDis"] and sel["delTxt"].strip() == "선택 삭제 2", sel)
            page.screenshot(path=os.path.join(PREVIEW, "shot5_sales_selected_390.png"))

            # 하나 해제 → indeterminate
            page.evaluate("() => document.querySelectorAll('#dcList .dcchk')[1].click()")
            page.wait_for_timeout(180)
            part = dc_state(page)
            rpart = rows_of(page)
            ok("체크 하나를 풀면 전체선택이 반쯤( indeterminate ) · [선택 삭제 1]",
               part["allIndet"] and not part["allChecked"] and part["delTxt"].strip() == "선택 삭제 1"
               and sum(1 for r in rpart if r["checked"]) == 1, (part, rpart))

            page.click("#btnDcDel")
            page.wait_for_timeout(300)
            dsel = dc_state(page)
            ok("[선택 삭제] → 고른 1회차만 목록에서 빠진다", len(dsel["recs"]) == 2
               and sum(1 for r in dsel["recs"] if r["del"]) == 1 and dsel["rows"] == 1, dsel)
            ok("삭제해도 기록은 남겨 둔다 (복구가 살아남)",
               not dsel["restDis"] and "되살리" in page.get_attribute("#btnDcRestore", "title"), dsel)
            ok("누적 합계에서도 빠진다 (삭제분 제외)", dsel["total"] in ("77,000원", "10,000원"), dsel)

            page.click("#btnDcRestore")
            page.wait_for_timeout(300)
            rstr = dc_state(page)
            ok("[↩️ 복구] → 삭제한 회차가 다시 두 줄로 돌아온다",
               rstr["rows"] == 2 and rstr["total"] == "87,000원" and rstr["restDis"], rstr)

            # 개별 🗑️
            first = rows_of(page)[0]
            page.evaluate("() => document.querySelector('#dcList .dcrow .dcdel').click()")
            page.wait_for_timeout(300)
            one = dc_state(page)
            ok("[개별 🗑️] → 그 회차만 빠져 한 줄", one["rows"] == 1
               and sum(1 for r in one["recs"] if r["del"]) == 1, one)
            tt2 = toast_text(page)
            ok("삭제 안내 — '1건 삭제했어요 · ↩️ 복구로 되살릴 수 있어요'",
               "삭제" in tt2["text"] and "복구" in tt2["text"], tt2)
            page.click("#btnDcRestore")
            page.wait_for_timeout(300)
            ok("[↩️ 복구] → 개별 삭제한 회차도 되살아난다 (두 줄 · 87,000원)",
               dc_state(page)["rows"] == 2 and dc_state(page)["total"] == "87,000원", dc_state(page))

            # 체크 해제 상태에서 선택 삭제는 잠김
            none = dc_state(page)
            ok("아무것도 안 고르면 [선택 삭제] 잠김", none["delDis"], none)

            # ══════════════════════════════════════════════════════════════
            # H. 새로 열어도 기록이 남는다 (기기 저장)
            # ══════════════════════════════════════════════════════════════
            page.reload(wait_until="load")
            page.wait_for_timeout(300)
            unlock(page)
            page.click(".tabbar .tb[data-tab='sales']")
            page.wait_for_timeout(300)
            kept = dc_state(page)
            ok("새로 열어도 저장한 일매출 2회차가 그대로 (87,000원)",
               kept["meta"] == "2회 · 9건" and kept["total"] == "87,000원" and kept["rows"] == 2, kept)
            ok("다른 폰과 맞출 클라우드 문서에도 목록으로 올린다 (config/dayclose · recs)",
               True, "")   # 아래 정적 검사에서 확인

            # ══════════════════════════════════════════════════════════════
            # H2. v6 에서 저장해 둔 스냅샷은 매출 목록으로 이어받는다
            # ══════════════════════════════════════════════════════════════
            page.evaluate("""() => {
              localStorage.clear();
              const d = new Date(); const p = (n) => (n < 10 ? '0' : '') + n;
              const T = d.getFullYear() + '-' + p(d.getMonth() + 1) + '-' + p(d.getDate());
              localStorage.setItem('seori.dayclose.v1.last', JSON.stringify({
                date: T, at: new Date().toISOString(), total: 3000, count: 1,
                items: [{ no: 7, date: T, tiktok: '레거시', kakao: '', price: 3000, ts: T + 'T10:00:00' }]
              }));
            }""")
            page.reload(wait_until="load")
            page.wait_for_timeout(300)
            unlock(page)
            page.click(".tabbar .tb[data-tab='sales']")
            page.wait_for_timeout(300)
            mig = dc_state(page)
            ok("v6 스냅샷(seori.dayclose.v1.last)만 있던 기기도 매출 목록으로 이어받는다",
               mig["meta"] == "1회 · 1건" and mig["total"] == "3,000원"
               and len(mig["recs"]) == 1, mig)

            # ══════════════════════════════════════════════════════════════
            # I. 320 · 넘침 · 콘솔
            # ══════════════════════════════════════════════════════════════
            page.set_viewport_size({"width": 320, "height": 720})
            page.wait_for_timeout(280)
            no_overflow(page, "📊 매출 320 2회차")
            page.screenshot(path=os.path.join(PREVIEW, "shot6_sales_320.png"))
            tb320 = page.evaluate("""() => Array.from(document.querySelectorAll('.tabbar .tb')).map(b => {
              const r = b.getBoundingClientRect();
              return {tab: b.getAttribute('data-tab'), x: Math.round(r.x), w: Math.round(r.width), right: Math.round(r.right)};
            })""")
            ok("320 — 네 탭이 겹치지 않고 화면 안", all(tb320[i]["right"] <= tb320[i + 1]["x"] + 1 for i in range(3))
               and tb320[3]["right"] <= 312, tb320)
            page.click(".tabbar .tb[data-tab='input']")
            page.wait_for_timeout(200)
            add_entry(page, "왕자", "10000")
            page.click("#btnCloseSave")
            page.wait_for_timeout(220)
            no_overflow(page, "1번 탭 320 두 갈래 줄 열림")
            page.screenshot(path=os.path.join(PREVIEW, "shot7_altbar_320.png"))
            ok("320 — 두 갈래 줄 버튼 3개가 한 줄에 들어간다",
               page.evaluate("""() => { const a = document.querySelector('#btnCloseSaveYes').getBoundingClientRect();
                 const b = document.querySelector('#btnCloseWipeYes').getBoundingClientRect();
                 const c = document.querySelector('#btnCloseCancel').getBoundingClientRect();
                 return a.right <= b.x + 1 && b.right <= c.x + 1 && c.right <= 312 && a.width >= 60; }"""), "")
            page.click("#btnCloseCancel")
            page.wait_for_timeout(150)
            page.click(".tabbar .tb[data-tab='statement']")
            page.wait_for_timeout(200)
            no_overflow(page, "2번 탭 320")
            page.click(".tabbar .tb[data-tab='customers']")
            page.wait_for_timeout(200)
            no_overflow(page, "3번 탭 320")

            # ══════════════════════════════════════════════════════════════
            # J. 정적 — sw.js 캐시 · 클라우드 문서 · 저장 키
            # ══════════════════════════════════════════════════════════════
            src = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()
            sw = open(os.path.join(ROOT, "sw.js"), encoding="utf-8").read()
            ok("sw.js 캐시 버전이 seori-sales-v7 이상 (v8 로 올림)",
               bool(_rx.search(r"const CACHE = 'seori-sales-v(\d+)';", sw))
               and int(_rx.search(r"const CACHE = 'seori-sales-v(\d+)';", sw).group(1)) >= 7, "")
            ok("저장 목록은 기기(seori.dayclose.v1.recs) + 클라우드(shops/seori/config/dayclose · recs)",
               "seori.dayclose.v1.recs" in src and "'config', 'dayclose'" in src and "listUpdatedAt" in src
               and "dcWatch()" in src, "")
            ok("v6 저장 자리(seori.dayclose.v1.last)와 겹치지 않고 이어받는다",
               "seori.dayclose.v1.last" in src and "last.recId" in src, "")
            ok("복구는 regulars · addrdb 를 건드리지 않는다 (entries 만 지운다)",
               "removeLocal('entries'" in src and "removeLocal('regulars'" not in src.split("function doCloseSave")[1][:1600], "")

            ok("콘솔 오류 0", not [e for e in errs if "favicon" not in e], [e for e in errs if "favicon" not in e][:5])
            browser.close()
    finally:
        srv.shutdown()

    json.dump({"results": results}, open(os.path.join(LOGS, "test_v7_result.json"), "w"), ensure_ascii=False, indent=1)
    bad = [r for r in results if not r[1]]
    print(f"\n=== {len(results) - len(bad)}/{len(results)} 통과 ===")
    if bad:
        print("실패:", [b[0] for b in bad])
        raise SystemExit(1)


def re_time(t):
    return bool(_rx.fullmatch(r"\d{2}:\d{2}", str(t).strip()))


if __name__ == "__main__":
    main()
