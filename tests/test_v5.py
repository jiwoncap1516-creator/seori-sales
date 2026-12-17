#!/usr/bin/env python3
"""서리놀이터 정산서 v5 — 통합 로컬 검사 (실제 index.html 대상 · ?mock=1)

v5 에서 한꺼번에 들어간 세 기능이 한 파일에서 서로 부딪히지 않고 같이 동작하는지 확인한다.
  ① 1번 탭 : 단골·가격 접기(⌃ · 기기에 기억) · 오늘 등록 내역 초기화/복구(백업 뒤 비움)
  ② 2번 탭 : 정산서 맨 위 계좌·안내 설정(복사 문구에 자동 포함) · 카톡 아이디 바로 복사
  ③ 3번 탭 : 이름·카톡닉 주소 검색(📒 주소록까지) · 체크박스 · CJ 송장 32열 엑셀 다운로드
  + 세 기능을 같이 쓴 뒤(새 판매 등록 → 정산서·고객 카드·엑셀)도 그대로인지
  + 390 · 320 가로 넘침 0 · 콘솔 오류 0

`?mock=1` 로 열어 클라우드(Firestore)는 쓰지 않는다.

실행:
  LD_LIBRARY_PATH=/workspace/.pwlibs/root/usr/lib/x86_64-linux-gnu:/workspace/.pwlibs/root/usr/lib \\
    python3 tests/test_v5.py
"""
import http.server
import json
import os
import tempfile
import threading

import openpyxl
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHOTS = os.path.join(ROOT, "tests", "shots")
LOGS = os.path.join(ROOT, "tests", "logs")
PORT = 8829
BASE = f"http://127.0.0.1:{PORT}"
URL = BASE + "/index.html?mock=1"
results = []

BANK, ACCT, OWNER = "국민", "123-45-6789-0", "서리놀이터"
NOTICE = "입금 후 카톡으로 입금자명 보내주세요"

CJ_HEAD = ['고객주문번호', '사용안함', '사용안함', '사용안함', '사용안함', '사용안함', '사용안함', '사용안함',
           '품목명', '사용안함', '사용안함', '사용안함', '사용안함', '사용안함', '사용안함', '사용안함',
           '사용안함', '사용안함', '주문자성명', '사용안함', '사용안함', '받는분성명', '받는분전화번호',
           '받는분우편번호', '받는분주소(전체, 분할)', '배송메세지1', '사용안함', '사용안함',
           '사용안함', '사용안함', '사용안함', '사용안함']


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


# v5 통합용 씨앗 — 오늘 판매 6건(손님 4명) + 주소 3명 + 📒 주소록 4명 + 단골 6명
#   왕자/공주 5,000(10) · แตงโม 12,000(11) · ชมพู/서리 15,000(12)
#   왕자 8,000(13) · 왕자/공주 5,000(14) · kanya.n 12,000(15)   → 합계 57,000원 · 6건
#   주소: 왕자 · ชมพู · แตงโม (kanya.n 은 주소 없음)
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
  function addr(tk, name, phone, a, confirmed){
    var alias = 't:' + String(tk).trim().toLowerCase();
    localStorage.setItem('seori.addr.v1.' + docId(alias), JSON.stringify({
      alias: alias, name: name, phone: phone, addr: a,
      confirmed: confirmed !== false, src: 'manual', updatedAt: Date.now()
    }));
  }
  function db(name, phone, a, kakao){
    localStorage.setItem('seori.addrdb.v1.' + docId('n:' + nm(name)), JSON.stringify({
      name: name, phone: phone, addr: a, kakao: kakao || '',
      ts: TODAY + 'T09:00:00', updatedAt: Date.now()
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

  addr('왕자',   '왕자',   '010-8842-1190', '(13561) 경기 성남시 분당구 판교역로 235 8층', true);
  addr('ชมพู',   'ชมพู',   '010-7712-4455', '(04312) 서울 용산구 한강대로 405 1203호', true);
  addr('แตงโม',  'แตงโม',  '010-2345-6789', '(06234) 서울 강남구 테헤란로 123 4층', true);

  db('김순자', '010-4200-7788', '(01015) 서울 강북구 도봉로 100 3층 302호');
  db('이정숙', '010-5555-1234', '(04123) 서울 마포구 월드컵북로 12 2층');
  db('정미경', '010-7777-2020', '');
  db('박영수', '010-8888-1313', '(48058) 부산 해운대구 센텀중앙로 79');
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


def goto_tab(page, name, wait=340):
    page.click(f'.tabbar .tb[data-tab="{name}"]')
    page.wait_for_timeout(wait)


def no_overflow(page, label):
    m = page.evaluate("() => ({sw: document.documentElement.scrollWidth, iw: window.innerWidth})")
    ok(f"가로 넘침 없음 · {label}", m["sw"] <= m["iw"] + 1, m)


def clip(page):
    try:
        return page.evaluate("() => navigator.clipboard.readText()")
    except Exception as e:  # noqa: BLE001
        return f"<clipboard read failed: {e}>"


def copy_stmt(page, idx=0):
    page.eval_on_selector_all('.stmt [data-act="copy-stmt"]', f"(els) => els[{idx}].click()")
    page.wait_for_timeout(320)
    return clip(page)


ROWS_JS = """() => Array.from(document.querySelectorAll('#todayList .entry')).map(r => ({
  id: r.getAttribute('data-id'),
  no: r.querySelector('.tc-no').textContent.trim(),
  tt: r.querySelector('.tc-tt').textContent.trim(),
  kk: r.querySelector('.tc-kk').textContent.trim(),
  pr: r.querySelector('.tc-pr').textContent.trim()
}))"""


def read_xlsx(path):
    wb = openpyxl.load_workbook(path)
    ws = wb[wb.sheetnames[0]]
    rows = []
    for row in ws.iter_rows():
        rows.append([(c.value if c.value is not None else '') for c in row])
    return wb.sheetnames, rows


def cards_state(page):
    return page.evaluate("""() => Array.from(document.querySelectorAll('#custList .cust')).map(c => ({
      key: c.getAttribute('data-key'), name: c.querySelector('.cust-name').textContent.trim(),
      hidden: c.hidden, full: c.getAttribute('data-full'),
      ck: !!c.querySelector('.ckin') && c.querySelector('.ckin').checked,
      ckDisabled: !!c.querySelector('.ckin') && c.querySelector('.ckin').disabled,
      need: !!c.querySelector('.ckneed')
    }))""")


def hits_state(page):
    return page.evaluate("""() => ({
      hidden: document.querySelector('#dbHits').hidden,
      count: document.querySelector('#dbHitCount').textContent.trim(),
      names: Array.from(document.querySelectorAll('#dbHitList .dbhit-name')).map(e => e.textContent.trim()),
      metas: Array.from(document.querySelectorAll('#dbHitList .dbhit-meta')).map(e => e.textContent.trim())
    })""")


def bar_state(page):
    return page.evaluate("""() => {
      const q = (s) => document.querySelector(s);
      const bar = q('#cjBar'), tb = q('.tabbar'), go = q('#cjGo'), all = q('#cjAll');
      const r = (el) => { const b = el.getBoundingClientRect();
        return {x: Math.round(b.x), y: Math.round(b.y), w: Math.round(b.width), h: Math.round(b.height),
                right: Math.round(b.right), bottom: Math.round(b.bottom), top: Math.round(b.top)}; };
      return {
        bar: r(bar), tabbar: r(tb), go: r(go), all: r(all),
        goText: go.textContent.replace(/\\s+/g, ' ').trim(), goDisabled: go.disabled,
        pressed: all.getAttribute('aria-pressed'),
        note: q('#cjNote').textContent.trim(),
        fixed: getComputedStyle(bar).position,
        goOverflow: go.scrollWidth - go.clientWidth
      };
    }""")


def main():
    for d in (SHOTS, LOGS):
        os.makedirs(d, exist_ok=True)
    srv = serve()
    errs = []
    tmpdl = tempfile.mkdtemp(prefix="seori_v5_")
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            ctx = browser.new_context(
                viewport={"width": 390, "height": 844}, device_scale_factor=2,
                locale="ko-KR", timezone_id="Asia/Seoul", service_workers="block",
                accept_downloads=True,
            )
            ctx.grant_permissions(["clipboard-read", "clipboard-write"], origin=BASE)
            ctx.add_init_script(SEED)
            page = ctx.new_page()
            page.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
            page.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))

            fresh(page)

            # ══════════════════════════════════════════════════════════════
            # A. 1번 탭 — 접기 · 초기화 · 복구
            # ══════════════════════════════════════════════════════════════
            head = page.evaluate("""() => {
              const pick = (id) => { const el = document.querySelector(id); if (!el) return null;
                const b = el.getBoundingClientRect();
                return {x: Math.round(b.x), y: Math.round(b.y), w: Math.round(b.width), h: Math.round(b.height),
                        right: Math.round(b.right), bottom: Math.round(b.bottom)}; };
              return {
                regAct: pick('#btnFoldReg'), regAdd: pick('#btnAddReg'), priceAct: pick('#btnFoldPrice'),
                todayCount: pick('#todayCount'), reset: pick('#btnTodayReset'), restore: pick('#btnTodayRestore'),
                regH: pick('#secReg .sec-h'), priceH: pick('#secPrice .sec-h'), todayH: pick('#secToday .sec-h'),
                regTitle: pick('#secReg .sec-h h2'), todayTitle: pick('#secToday .sec-h h2')
              };
            }""")
            ok("단골 제목 줄에 접기 버튼이 있다", head["regAct"] is not None, head["regAct"])
            ok("가격 제목 줄에 접기 버튼이 있다", head["priceAct"] is not None, head["priceAct"])
            ok("오늘 등록 내역 옆에 초기화·복구 버튼이 있다",
               head["reset"] is not None and head["restore"] is not None, head)
            ok("접기 버튼은 아주 작다 (높이 ≤ 30 · 폭 ≤ 34)",
               all(head[k]["h"] <= 30 and head[k]["w"] <= 34 for k in ("regAct", "priceAct")),
               {k: head[k] for k in ("regAct", "priceAct")})
            ok("초기화·복구 버튼은 아주 작다 (높이 ≤ 30 · 폭 ≤ 60)",
               all(head[k]["h"] <= 30 and head[k]["w"] <= 60 for k in ("reset", "restore")),
               {k: head[k] for k in ("reset", "restore")})
            ok("단골 — 접기 버튼이 제목 줄 오른쪽 끝 (＋ 단골 추가보다 오른쪽)",
               head["regAct"]["x"] > head["regAdd"]["x"]
               and head["regAct"]["right"] >= head["regH"]["right"] - 4, (head["regAct"], head["regAdd"], head["regH"]))
            ok("가격 — 접기 버튼이 제목 줄 오른쪽 끝",
               head["priceAct"]["right"] >= head["priceH"]["right"] - 4, (head["priceAct"], head["priceH"]))
            ok("오늘 등록 내역 — 초기화·복구가 건수 오른쪽, 제목 줄 오른쪽 끝",
               head["todayCount"]["right"] <= head["reset"]["x"] + 1
               and head["restore"]["right"] >= head["todayH"]["right"] - 4, head)
            ok("제목 줄이 얇다 (세 줄 모두 ≤ 40px)",
               all(head[k]["h"] <= 40 for k in ("regH", "priceH", "todayH")),
               {k: head[k]["h"] for k in ("regH", "priceH", "todayH")})
            ok("＋ 단골 추가와 접기 버튼이 한 줄에 나란히",
               abs(head["regAdd"]["y"] - head["regAct"]["y"]) <= 2, (head["regAdd"], head["regAct"]))
            no_overflow(page, "1번 탭 390 (펼침)")

            before = page.evaluate("""() => ({
              chips: document.querySelectorAll('#regChips .chip').length,
              prices: document.querySelectorAll('#priceBtns .price').length,
              pageH: document.documentElement.scrollHeight,
              listTop: Math.round(document.querySelector('#todayList').getBoundingClientRect().top)
            })""")
            ok("처음엔 단골 칩·가격 버튼이 다 보인다 (v6: 가격 6개)", before["chips"] > 0 and before["prices"] == 6, before)

            page.click("#btnFoldReg")
            page.wait_for_timeout(260)
            fold1 = page.evaluate("""() => ({
              cls: document.querySelector('#secReg').className,
              chipsShown: document.querySelector('#regChips').offsetParent !== null,
              moreShown: document.querySelector('#chipMore').offsetParent !== null,
              aria: document.querySelector('#btnFoldReg').getAttribute('aria-expanded'),
              label: document.querySelector('#btnFoldReg').getAttribute('aria-label'),
              stored: localStorage.getItem('seori.ui.fold.reg.v1')
            })""")
            ok("단골 접기 → 칩 줄이 숨는다", "folded" in fold1["cls"] and not fold1["chipsShown"], fold1)
            ok("접힘 상태를 기기에 기억 (seori.ui.fold.reg.v1 = 1)", fold1["stored"] == "1", fold1["stored"])
            ok("접기 버튼이 '펼치기'로 바뀜 (aria-expanded=false)",
               fold1["aria"] == "false" and "펼치기" in (fold1["label"] or ""), fold1)

            page.click("#btnFoldPrice")
            page.wait_for_timeout(260)
            fold2 = page.evaluate("""() => ({
              cls: document.querySelector('#secPrice').className,
              shown: document.querySelector('#priceBtns').offsetParent !== null,
              stored: localStorage.getItem('seori.ui.fold.price.v1'),
              hint: getComputedStyle(document.querySelector('#secPrice .hint')).display,
              listTop: Math.round(document.querySelector('#todayList').getBoundingClientRect().top),
              pageH: document.documentElement.scrollHeight
            })""")
            ok("가격 접기 → 가격 버튼이 숨는다", "folded" in fold2["cls"] and not fold2["shown"], fold2)
            ok("가격 접힘도 기기에 기억", fold2["stored"] == "1", fold2["stored"])
            ok("가격이 접히면 '누르면 가격이 들어가요' 안내도 같이 숨는다", fold2["hint"] == "none", fold2["hint"])
            ok("둘 다 접으면 오늘 내역이 위로 올라온다", fold2["listTop"] < before["listTop"] - 60,
               (before["listTop"], fold2["listTop"]))
            ok("접으면 전체 높이가 확 줄어든다", fold2["pageH"] < before["pageH"] - 60, (before["pageH"], fold2["pageH"]))
            no_overflow(page, "1번 탭 390 (접힘)")
            page.screenshot(path=os.path.join(SHOTS, "v5_folded_390.png"))

            # 새로고침해도 접힘이 유지되는지
            page.reload(wait_until="load")
            page.wait_for_timeout(200)
            unlock(page)
            keep = page.evaluate("""() => ({
              reg: document.querySelector('#secReg').className,
              price: document.querySelector('#secPrice').className,
              chips: document.querySelector('#regChips').offsetParent !== null,
              prices: document.querySelector('#priceBtns').offsetParent !== null,
              aria: document.querySelector('#btnFoldReg').getAttribute('aria-expanded')
            })""")
            ok("새로고침해도 단골·가격 접힘이 그대로",
               "folded" in keep["reg"] and "folded" in keep["price"]
               and not keep["chips"] and not keep["prices"], keep)

            page.click("#btnFoldReg")
            page.wait_for_timeout(260)
            page.click("#btnFoldPrice")
            page.wait_for_timeout(320)
            unfold = page.evaluate("""() => ({
              chips: document.querySelectorAll('#regChips .chip').length,
              chipsShown: document.querySelector('#regChips').offsetParent !== null,
              prices: document.querySelectorAll('#priceBtns .price').length,
              pricesShown: document.querySelector('#priceBtns').offsetParent !== null,
              regStored: localStorage.getItem('seori.ui.fold.reg.v1'),
              priceStored: localStorage.getItem('seori.ui.fold.price.v1'),
              aria: document.querySelector('#btnFoldReg').getAttribute('aria-expanded'),
              chipRows: Array.from(document.querySelectorAll('#regChips .chip')).map(e => e.getAttribute('data-row'))
            })""")
            ok("다시 펴면 단골 칩·가격 버튼이 그대로 돌아온다",
               unfold["chipsShown"] and unfold["chips"] == before["chips"]
               and unfold["pricesShown"] and unfold["prices"] == before["prices"], unfold)
            ok("펴면 기억도 0 으로 돌아감", unfold["regStored"] == "0" and unfold["priceStored"] == "0", unfold)
            ok("펼친 뒤 칩 줄 수를 다시 잰다 (data-row 있음)",
               len(unfold["chipRows"]) == before["chips"] and all(r is not None for r in unfold["chipRows"]),
               unfold["chipRows"])

            # ── 초기화 → 비워짐 → 복구 → 원래대로 ──
            base = page.evaluate("""() => ({
              count: document.querySelector('#todayCount').textContent,
              rows: Array.from(document.querySelectorAll('#todayList .entry')).map(r => ({
                no: r.querySelector('.tc-no').textContent.trim(),
                tt: r.querySelector('.tc-tt').textContent.trim(),
                kk: r.querySelector('.tc-kk').textContent.trim(),
                pr: r.querySelector('.tc-pr').textContent.trim()
              })),
              restoreDisabled: document.querySelector('#btnTodayRestore').disabled,
              resetDisabled: document.querySelector('#btnTodayReset').disabled
            })""")
            ok("처음엔 6건 · 복구는 비활성(백업 없음) · 초기화는 활성",
               base["count"] == "6건" and len(base["rows"]) == 6
               and base["restoreDisabled"] and not base["resetDisabled"], base)
            ok("내역 순서 — 15 → 10 (최신이 위)",
               [r["no"] for r in base["rows"]] == ["15", "14", "13", "12", "11", "10"],
               [r["no"] for r in base["rows"]])

            page.click("#btnTodayReset")
            page.wait_for_timeout(220)
            bar = page.evaluate("""() => {
              const b = document.querySelector('#resetBar');
              const box = b.getBoundingClientRect();
              return {hidden: b.hidden, text: document.querySelector('#resetBarText').textContent,
                      h: Math.round(box.height), w: Math.round(box.width), x: Math.round(box.x),
                      rows: document.querySelectorAll('#todayList .entry').length};
            }""")
            ok("초기화를 누르면 먼저 묻는다 — '정말 6건을 비울까요?'",
               (not bar["hidden"]) and bar["text"] == "정말 6건을 비울까요?", bar)
            ok("확인 줄은 얇고 화면 폭 안 (아직 안 비워짐)",
               bar["h"] <= 52 and bar["rows"] == 6 and bar["x"] >= 0 and bar["x"] + bar["w"] <= 390, bar)

            page.click("#btnResetNo")
            page.wait_for_timeout(200)
            ok("취소하면 그대로 6건",
               page.evaluate("() => document.querySelectorAll('#todayList .entry').length") == 6
               and page.text_content("#todayCount") == "6건"
               and page.evaluate("() => document.querySelector('#resetBar').hidden"), "")

            page.click("#btnTodayReset")
            page.wait_for_timeout(180)
            page.click("#btnResetYes")
            page.wait_for_timeout(420)
            wiped = page.evaluate("""() => {
              let n = 0;
              for (let i = 0; i < localStorage.length; i++) if (localStorage.key(i).startsWith('seori.entry.v1.')) n++;
              const bak = JSON.parse(localStorage.getItem('seori.entry.bak.v1.last') || 'null');
              return {count: document.querySelector('#todayCount').textContent,
                      rows: document.querySelectorAll('#todayList .entry').length,
                      empty: !!document.querySelector('#todayList .empty'),
                      stored: n,
                      resetDisabled: document.querySelector('#btnTodayReset').disabled,
                      restoreDisabled: document.querySelector('#btnTodayRestore').disabled,
                      bak: bak && {date: bak.date, n: bak.items.length,
                                   nos: bak.items.map(i => i.no).sort((a, b) => a - b).join(','),
                                   msg: (document.querySelector('#inputMsg') || {}).textContent || ''}};
            }""")
            ok("초기화 확인 → 오늘 내역이 비워진다 (0건)", wiped["count"] == "0건" and wiped["rows"] == 0 and wiped["empty"], wiped)
            ok("비우기 전에 백업을 남긴다 (6건 · 번호 10~15)",
               wiped["bak"] and wiped["bak"]["n"] == 6 and wiped["bak"]["nos"] == "10,11,12,13,14,15", wiped["bak"])
            ok("이 기기의 내역 저장소에서도 사라진다", wiped["stored"] == 0, wiped["stored"])
            ok("비운 뒤 초기화는 비활성 · 복구는 활성",
               wiped["resetDisabled"] and not wiped["restoreDisabled"], wiped)
            ok("'N건을 비웠어요' 안내가 뜬다", "비웠어요" in wiped["bak"]["msg"], wiped["bak"]["msg"])
            no_overflow(page, "초기화 직후 390")

            page.click("#btnTodayRestore")
            page.wait_for_timeout(450)
            back = page.evaluate("""() => ({
              count: document.querySelector('#todayCount').textContent,
              rows: Array.from(document.querySelectorAll('#todayList .entry')).map(r => ({
                no: r.querySelector('.tc-no').textContent.trim(),
                tt: r.querySelector('.tc-tt').textContent.trim(),
                kk: r.querySelector('.tc-kk').textContent.trim(),
                pr: r.querySelector('.tc-pr').textContent.trim()
              })),
              bak: localStorage.getItem('seori.entry.bak.v1.last'),
              restoreDisabled: document.querySelector('#btnTodayRestore').disabled,
              resetDisabled: document.querySelector('#btnTodayReset').disabled,
              msg: (document.querySelector('#inputMsg') || {}).textContent || ''
            })""")
            ok("복구 → 6줄이 원래 그대로 돌아온다",
               back["count"] == "6건" and back["rows"] == base["rows"], (back["rows"], base["rows"]))
            ok("복구해도 순서·이름·카톡·가격 그대로",
               back["rows"][0] == {"no": "15", "tt": "kanya.n", "kk": "-", "pr": "12,000"}
               and back["rows"][1] == {"no": "14", "tt": "왕자", "kk": "공주", "pr": "5,000"}, back["rows"][:2])
            ok("'N건을 되살렸어요' 안내", "되살렸어요" in back["msg"], back["msg"])
            ok("한 번 되살리면 백업은 소진 (복구 다시 비활성)",
               back["bak"] is None and back["restoreDisabled"] and not back["resetDisabled"], back)
            no_overflow(page, "복구 후 390")

            # 복구한 내역이 개인정산서에도 그대로 (57,000원 · 6건)
            goto_tab(page, "statement")
            st0 = page.evaluate("""() => ({
              total: document.querySelector('#stmtTotal').textContent,
              count: document.querySelector('#stmtCount').textContent,
              people: document.querySelector('#stmtPeople').textContent
            })""")
            ok("개인정산서에 복구한 6건이 그대로 (57,000원 · 6건 · 4명)",
               st0["count"] == "6건" and st0["total"].replace(" ", "") == "57,000원" and "4" in st0["people"], st0)

            # ══════════════════════════════════════════════════════════════
            # B. 2번 탭 — 계좌·안내 설정 · 카톡 아이디 복사
            # ══════════════════════════════════════════════════════════════
            g0 = page.evaluate("""() => {
              const pick = (s) => { const el = document.querySelector(s); if (!el) return null;
                const b = el.getBoundingClientRect();
                return {x: Math.round(b.x), y: Math.round(b.y), w: Math.round(b.width), h: Math.round(b.height),
                        right: Math.round(b.right), bottom: Math.round(b.bottom)}; };
              return {
                bar: pick('#acctBar'), date: pick('#stmtDate'),
                panel: document.querySelector('#acctPanel').hidden,
                expanded: document.querySelector('#acctBar').getAttribute('aria-expanded'),
                val: document.querySelector('#acctVal').textContent,
                sub: document.querySelector('#acctSub').textContent,
                gear: document.querySelector('#acctBar .acct-gear').textContent.trim()
              };
            }""")
            ok("2번 탭 맨 위에 계좌·안내 줄이 있다", g0["bar"] is not None, g0)
            ok("계좌 줄이 정산서 맨 위 (날짜보다 위)", g0["bar"]["y"] < g0["date"]["y"] and g0["bar"]["bottom"] < g0["date"]["y"],
               (g0["bar"], g0["date"]))
            ok("설정 전에는 '계좌 · 안내 설정' 안내 버튼", g0["val"] == "계좌 · 안내 설정" and g0["gear"] == "⚙️",
               (g0["val"], g0["gear"]))
            ok("설정 전 줄이 얇다 (높이 ≤ 60 · 화면 폭 안)",
               g0["bar"]["h"] <= 60 and g0["bar"]["right"] <= 390, g0["bar"])
            ok("설정 칸은 접혀 있다 (aria-expanded=false)",
               g0["panel"] and g0["expanded"] == "false", g0)

            # 카톡 칩 + 복사 버튼
            chips0 = page.evaluate("""() => {
              const cards = Array.from(document.querySelectorAll('#stmtList .stmt'));
              return cards.map(c => {
                const name = c.querySelector('.cust-name').textContent.trim();
                const kak = c.querySelector('.who-t.kak');
                const kcp = c.querySelector('.kcp');
                if (!kcp) return {name: name, hasKak: !!kak, hasBtn: false};
                const kb = kcp.getBoundingClientRect(), cb = kak.getBoundingClientRect();
                return {name: name, hasKak: true, hasBtn: true, btnText: kcp.textContent.trim(),
                        sameLine: Math.abs(kb.y - cb.y) <= 3, inside: kb.right <= cb.right + 1,
                        bh: Math.round(kb.height), bw: Math.round(kb.width)};
              });
            }""")
            byname = {c["name"]: c for c in chips0}
            ok("틱톡·카톡이 카드 머리에 칩으로 보인다",
               all(byname[n]["hasKak"] for n in ("왕자", "ชมพู")), chips0)
            ok("카톡이 있는 손님만 '📋 복사' 버튼 (왕자·ชมพู 있고 แตงโม·kanya.n 없음)",
               byname["왕자"]["hasBtn"] and byname["ชมพู"]["hasBtn"]
               and not byname["แตงโม"]["hasBtn"] and not byname["kanya.n"]["hasBtn"], chips0)
            ok("복사 버튼 글자가 '📋 복사'", byname["왕자"]["btnText"] == "📋 복사", byname["왕자"])
            ok("복사 버튼은 카톡 칩 안 오른쪽, 같은 줄 (높이 ≤ 28)",
               all(byname[n]["sameLine"] and byname[n]["inside"] and byname[n]["bh"] <= 28 for n in ("왕자", "ชมพู")),
               [byname[n] for n in ("왕자", "ชมพู")])

            # 설정 전 복사 문구
            txt0 = copy_stmt(page, 0)
            ok("설정 전 정산서 복사 — 계좌·안내 없이 예전 그대로",
               "[왕자 정산서]" in txt0 and "합계 18,000원 (3건)" in txt0
               and "🏦" not in txt0 and "※" not in txt0, txt0)

            # 카톡 아이디 복사
            page.evaluate("() => navigator.clipboard.writeText('__init__')")
            page.eval_on_selector("#stmtList .kcp", "el => el.click()")
            page.wait_for_timeout(300)
            kk = page.evaluate("""() => ({
              btn: document.querySelector('#stmtList .kcp').textContent,
              done: document.querySelector('#stmtList .kcp').classList.contains('done'),
              toast: {on: document.querySelector('#toast').classList.contains('on'),
                      text: document.querySelector('#toast').textContent},
              sheetHidden: document.querySelector('#kcpSheet').hidden
            })""")
            got = clip(page)
            ok("카톡 버튼을 누르면 아이디만 복사된다 ('공주')", got == "공주", got)
            ok("'카톡 아이디 복사됨' 토스트가 뜬다",
               kk["toast"]["on"] and kk["toast"]["text"] == "카톡 아이디 복사됨", kk["toast"])
            ok("버튼이 잠깐 '✅ 복사됨' 으로 바뀐다", kk["btn"] == "✅ 복사됨" and kk["done"], kk["btn"])
            ok("정상 복사면 시트는 안 뜬다", kk["sheetHidden"] is True, kk["sheetHidden"])
            page.wait_for_timeout(1700)
            ok("1.6초 뒤 버튼은 '📋 복사' 로 돌아온다",
               page.eval_on_selector("#stmtList .kcp", "el => el.textContent") == "📋 복사",
               page.eval_on_selector("#stmtList .kcp", "el => el.textContent"))

            page.evaluate("() => navigator.clipboard.writeText('__init__')")
            page.eval_on_selector_all("#stmtList .kcp", "els => els[1].click()")
            page.wait_for_timeout(260)
            got2 = clip(page)
            ok("두 번째 카드(ชมพู) 버튼은 그 손님 카톡('서리')을 복사", got2 == "서리", got2)
            page.wait_for_timeout(1700)

            # 계좌 · 안내 설정 — 펼치기 → 입력 → 저장
            page.click("#acctBar")
            page.wait_for_timeout(260)
            op = page.evaluate("""() => {
              const p = document.querySelector('#acctPanel');
              const b = p.getBoundingClientRect();
              return {hidden: p.hidden, expanded: document.querySelector('#acctBar').getAttribute('aria-expanded'),
                      right: Math.round(b.right),
                      fields: ['#acctBank', '#acctNo', '#acctOwner', '#acctNotice'].map(s => !!document.querySelector(s)),
                      prev: document.querySelector('#acctPrev').textContent};
            }""")
            ok("줄을 누르면 그 자리에서 설정 칸이 펼쳐진다",
               op["hidden"] is False and op["expanded"] == "true" and all(op["fields"]), op)
            ok("설정 칸이 화면 폭 안 (넘침 없음)", op["right"] <= 390, op)
            ok("비어 있을 때 미리보기는 안내 문구", "비워 두면" in op["prev"], op["prev"])

            page.fill("#acctBank", BANK)
            page.fill("#acctNo", ACCT)
            page.fill("#acctOwner", OWNER)
            page.fill("#acctNotice", NOTICE)
            page.wait_for_timeout(200)
            prev = page.text_content("#acctPrev")
            ok("입력하면 '복사에 붙는 문구' 미리보기가 바로 따라온다",
               f"🏦 {BANK} {ACCT}" in prev and f"예금주 {OWNER}" in prev and f"※ {NOTICE}" in prev, prev)

            page.click("#acctSave")
            page.wait_for_timeout(360)
            sv = page.evaluate("""() => {
              const d = JSON.parse(localStorage.getItem('seori.shopinfo.v1') || 'null');
              return {panel: document.querySelector('#acctPanel').hidden,
                      val: document.querySelector('#acctVal').textContent,
                      sub: document.querySelector('#acctSub').textContent,
                      set: document.querySelector('#acctBar').classList.contains('set'),
                      ls: d && {bank: d.bank, acct: d.acct, owner: d.owner, notice: d.notice, up: !!d.updatedAt},
                      pend: localStorage.getItem('seori.shopinfo.v1.pending'),
                      toast: {on: document.querySelector('#toast').classList.contains('on'),
                              text: document.querySelector('#toast').textContent},
                      h: Math.round(document.querySelector('#acctBar').getBoundingClientRect().height)};
            }""")
            ok("저장하면 이 기기에 남는다 (seori.shopinfo.v1)",
               sv["ls"] and sv["ls"]["bank"] == BANK and sv["ls"]["acct"] == ACCT
               and sv["ls"]["owner"] == OWNER and sv["ls"]["notice"] == NOTICE and sv["ls"]["up"], sv["ls"])
            ok("저장하면 칸이 접히고 줄에 계좌가 보인다",
               sv["panel"] and sv["set"] and (BANK + " " + ACCT) == sv["val"], sv)
            ok("줄 아래에 예금주·복사 포함 요약", OWNER in sv["sub"] and "복사" in sv["sub"] and "…" not in sv["sub"], sv["sub"])
            ok("'계좌 · 안내 저장됨' 토스트", sv["toast"]["on"] and sv["toast"]["text"] == "계좌 · 안내 저장됨", sv["toast"])
            ok("클라우드에 못 붙었으면 다음 연결에 올릴 표시를 남긴다 (pending=1)", sv["pend"] == "1", sv["pend"])
            ok("저장해도 줄 높이는 얇다 (≤ 60)", sv["h"] <= 60, sv["h"])

            # 복사 문구에 계좌·안내문구 자동 포함
            txt1 = copy_stmt(page, 0)
            want_tail = f"🏦 {BANK} {ACCT}\n예금주 {OWNER}\n\n※ {NOTICE}"
            ok("정산서 복사 문구 끝에 계좌·예금주·안내문구가 붙는다", want_tail in txt1, txt1)
            ok("원래 정산 내용은 그대로 (합계 18,000원 · 3건)",
               "[왕자 정산서]" in txt1 and "합계 18,000원 (3건)" in txt1, txt1)
            ok("계좌 줄이 합계 아래에 온다", txt1.find("합계") < txt1.find("🏦") < txt1.find("※"), txt1)
            page.screenshot(path=os.path.join(SHOTS, "v5_stmt_390.png"))

            # 클립보드가 막혔을 때 — 선택 복사 시트
            page.evaluate("""() => {
              try { Object.defineProperty(navigator, 'clipboard', {
                configurable: true,
                value: { writeText: () => Promise.reject(new Error('blocked')) }
              }); } catch (e) {}
              document.execCommand = () => false;
            }""")
            page.eval_on_selector("#stmtList .kcp", "el => el.click()")
            page.wait_for_timeout(400)
            sh = page.evaluate("""() => {
              const w = document.querySelector('#kcpSheet');
              const v = document.querySelector('#kcpVal');
              const b = v.getBoundingClientRect();
              return {hidden: w.hidden, val: v.value, readonly: v.readOnly,
                      right: Math.round(b.right),
                      sel: v.selectionStart === 0 && v.selectionEnd === v.value.length};
            }""")
            ok("자동 복사가 막히면 선택 복사 시트가 뜬다", sh["hidden"] is False, sh)
            ok("시트에 그 손님 카톡 아이디가 전체 선택된 채로 들어 있다",
               sh["val"] == "공주" and sh["readonly"] and sh["sel"], sh)
            ok("시트 입력칸이 화면 폭 안", sh["right"] <= 390, sh)
            page.click("#kcpTry")
            page.wait_for_timeout(300)
            ok("'한 번 더 복사'도 막히면 시트를 닫지 않고 안내한다",
               page.evaluate("() => !document.querySelector('#kcpSheet').hidden")
               and "길게 눌러" in page.text_content("#toast"), page.text_content("#toast"))
            page.click("#kcpX")
            page.wait_for_timeout(200)
            ok("닫기를 누르면 시트가 닫힌다", page.evaluate("() => document.querySelector('#kcpSheet').hidden"), "")

            # 새로고침해도 계좌 설정이 남는다
            page.reload(wait_until="load")
            page.wait_for_timeout(250)
            unlock(page)
            goto_tab(page, "statement")
            kept = page.evaluate("""() => ({
              val: document.querySelector('#acctVal').textContent,
              set: document.querySelector('#acctBar').classList.contains('set')
            })""")
            ok("새로 열어도 계좌 줄이 저장된 그대로", kept["set"] and f"{BANK} {ACCT}" == kept["val"], kept)

            # 설정 비우기 — 다시 예전 문구로
            page.click("#acctBar")
            page.wait_for_timeout(220)
            page.fill("#acctBank", "")
            page.fill("#acctNo", "")
            page.fill("#acctOwner", "")
            page.fill("#acctNotice", "")
            page.wait_for_timeout(150)
            ok("모두 비우면 미리보기도 안내 문구로 돌아온다",
               "비워 두면" in page.text_content("#acctPrev"), page.text_content("#acctPrev"))
            page.click("#acctSave")
            page.wait_for_timeout(320)
            clear_st = page.evaluate("""() => ({
              val: document.querySelector('#acctVal').textContent,
              set: document.querySelector('#acctBar').classList.contains('set'),
              toast: document.querySelector('#toast').textContent
            })""")
            ok("비우고 저장하면 다시 '계좌 · 안내 설정' 으로",
               clear_st["val"] == "계좌 · 안내 설정" and not clear_st["set"], clear_st)
            txt2 = copy_stmt(page, 0)
            ok("비운 뒤 정산서 복사에는 계좌·안내가 다시 안 붙는다",
               "🏦" not in txt2 and "※" not in txt2 and "합계 18,000원 (3건)" in txt2, txt2)

            # 통합 확인용으로 계좌를 다시 저장해 둔다
            page.click("#acctBar")
            page.wait_for_timeout(220)
            page.fill("#acctBank", BANK)
            page.fill("#acctNo", ACCT)
            page.fill("#acctOwner", OWNER)
            page.fill("#acctNotice", NOTICE)
            page.click("#acctSave")
            page.wait_for_timeout(320)
            ok("계좌를 다시 저장하면 줄에 계좌가 돌아온다",
               page.text_content("#acctVal") == f"{BANK} {ACCT}", page.text_content("#acctVal"))

            # ══════════════════════════════════════════════════════════════
            # C. 3번 탭 — 주소 검색 · 체크 · CJ 송장 32열 엑셀
            # ══════════════════════════════════════════════════════════════
            goto_tab(page, "customers")
            ph = page.get_attribute("#custSearch", "placeholder")
            ok("검색창 안내문구 = '이름 또는 카톡 닉네임 검색'", ph == "이름 또는 카톡 닉네임 검색", ph)

            cs = cards_state(page)
            ok("고객 카드 4명 (많이 산 순: 왕자 · ชมพู · แตงโม · kanya.n)",
               len(cs) == 4 and [c["name"] for c in cs] == ["왕자", "ชมพู", "แตงโม", "kanya.n"],
               [c["name"] for c in cs])
            by = {c["name"]: c for c in cs}
            ok("주소가 다 있는 3명(왕자·ชมพู·แตงโม)은 체크 가능",
               all(by[n]["full"] == "1" and not by[n]["ckDisabled"] for n in ("왕자", "ชมพู", "แตงโม")),
               [(c["name"], c["full"], c["ckDisabled"]) for c in cs])
            ok("주소 없는 kanya.n 은 체크 잠김 + '주소 필요'",
               by["kanya.n"]["ckDisabled"] and by["kanya.n"]["full"] == "0" and by["kanya.n"]["need"], by["kanya.n"])
            ok("처음엔 아무도 체크 안 됨", not any(c["ck"] for c in cs), [c["ck"] for c in cs])

            bs = bar_state(page)
            ok("송장 바가 탭바 위에 떠 있다 (sticky)",
               bs["fixed"] == "sticky" and bs["bar"]["bottom"] <= bs["tabbar"]["top"] + 1
               and bs["bar"]["right"] <= 390 and bs["bar"]["x"] >= 0, bs)
            ok("처음엔 버튼이 잠겨 있고 `(0건)`", bs["goDisabled"] and "(0건)" in bs["goText"], bs["goText"])
            ok("송장 바 안내문구", "32열" in bs["note"] and "CJ" in bs["note"], bs["note"])
            ok("바 안에서 모두 선택과 버튼이 안 겹친다",
               bs["all"]["right"] <= bs["go"]["x"] + 1 and bs["goOverflow"] <= 1, bs)
            no_overflow(page, "3번 탭 390")

            # 체크 — 하나 · 모두 · 다시 풀기
            page.click('#custList .cust[data-key] .ckin >> nth=0')
            page.wait_for_timeout(200)
            bs = bar_state(page)
            cs = cards_state(page)
            ok("첫 고객(왕자) 체크 → 바에 (1건) · 버튼 열림",
               "(1건)" in bs["goText"] and not bs["goDisabled"] and cs[0]["ck"], (bs["goText"], cs[0]["name"]))

            page.click("#cjAll")
            page.wait_for_timeout(240)
            bs = bar_state(page)
            cs = cards_state(page)
            kn = [c for c in cs if c["name"] == "kanya.n"][0]
            ok("`주소 있는 고객 모두` → 3명 체크 (주소 없는 kanya.n 은 그대로)",
               "(3건)" in bs["goText"] and sum(1 for c in cs if c["ck"]) == 3
               and not kn["ck"] and kn["ckDisabled"], [(c["name"], c["ck"]) for c in cs])
            ok("모두 선택 표시(aria-pressed=true) · 안내 토스트",
               bs["pressed"] == "true" and "3명 선택" in page.text_content("#cjToast"),
               (bs["pressed"], page.text_content("#cjToast")))

            page.click("#cjAll")
            page.wait_for_timeout(220)
            bs = bar_state(page)
            cs = cards_state(page)
            ok("한 번 더 누르면 모두 풀린다 → (0건) · 잠김",
               "(0건)" in bs["goText"] and bs["goDisabled"] and not any(c["ck"] for c in cs),
               (bs["goText"], [c["ck"] for c in cs]))

            # 검색 — 오늘 고객 + 📒 주소록
            page.fill("#custSearch", "김")
            page.wait_for_timeout(300)
            cs = cards_state(page)
            hs = hits_state(page)
            ok("`김` — 고객 카드는 숨고 📒 주소록에서 김순자가 같이 찾힌다",
               not any(not c["hidden"] for c in cs)
               and not hs["hidden"] and hs["names"] == ["김순자"] and hs["count"] == "1명", (cs, hs))
            ok("검색하면 지우기 ✕ 가 보인다",
               page.evaluate("() => document.querySelector('#custSearchX').classList.contains('on')"))
            page.screenshot(path=os.path.join(SHOTS, "v5_tab3_search_390.png"))

            page.click("#custSearchX")
            page.wait_for_timeout(260)
            cs = cards_state(page)
            hs = hits_state(page)
            ok("✕ 로 지우면 4명 모두 보이고 주소록 카드는 사라진다",
               all(not c["hidden"] for c in cs) and hs["hidden"] and page.input_value("#custSearch") == "",
               (hs, page.input_value("#custSearch")))

            page.fill("#custSearch", "공주")          # 카톡 닉네임으로 찾기
            page.wait_for_timeout(280)
            cs = cards_state(page)
            ok("카톡 닉네임 `공주` → 왕자 카드",
               [c["name"] for c in cs if not c["hidden"]] == ["왕자"], [(c["name"], c["hidden"]) for c in cs])

            page.fill("#custSearch", "010-5555")       # 전화번호로 주소록 찾기
            page.wait_for_timeout(280)
            hs = hits_state(page)
            ok("전화번호 `010-5555` → 📒 주소록 이정숙", hs["names"] == ["이정숙"], hs)

            page.fill("#custSearch", "없는사람")
            page.wait_for_timeout(280)
            ok("없는 이름 — `찾는 손님이 없어요` 안내",
               page.evaluate("() => !!document.querySelector('#custNoHit') && !document.querySelector('#custNoHit').hidden"),
               page.evaluate("() => document.querySelector('#custNoHit') && document.querySelector('#custNoHit').textContent"))

            # 📒 주소록에서 찾음 — 주소 없으면 넣기 · 있으면 고치기
            page.fill("#custSearch", "정미")
            page.wait_for_timeout(300)
            hs = hits_state(page)
            ok("주소 없는 주소록 사람(정미경)은 '주소를 아직 몰라요' 로 보인다",
               hs["names"] == ["정미경"] and "아직 몰라요" in hs["metas"][0], hs)
            page.fill('#dbHitList .dbhit[data-dbid] textarea[data-f="addr"]', "(03181) 서울 종로구 종로 51 5층")
            page.click('#dbHitList .dbhit[data-dbid] [data-act="db-save"]')
            page.wait_for_timeout(360)
            saved = page.evaluate("""() => {
              const out = [];
              for (let i = 0; i < localStorage.length; i++){
                const k = localStorage.key(i);
                if (k.indexOf('seori.addrdb.v1.') !== 0) continue;
                const v = JSON.parse(localStorage.getItem(k));
                if (v && v.name === '정미경') out.push(v);
              }
              return out;
            }""")
            ok("정미경 주소를 넣어 저장하면 📒 주소록(공용)에 남는다",
               len(saved) == 1 and "03181" in saved[0]["addr"], saved)
            ok("저장하면 `모든 폰 주소록에 같이 남아요` 안내",
               "주소록에 저장했어요" in page.text_content("#custMsg"), page.text_content("#custMsg"))
            hs = hits_state(page)
            ok("저장한 카드는 주소가 찬 모습으로 그대로",
               "저장된 주소예요" in hs["metas"][0], hs)

            page.fill("#custSearch", "이정숙")
            page.wait_for_timeout(300)
            old = page.input_value('#dbHitList .dbhit textarea[data-f="addr"]')
            page.fill('#dbHitList .dbhit textarea[data-f="addr"]', "(04124) 서울 마포구 월드컵북로 12 3층")
            page.click('#dbHitList .dbhit [data-act="db-save"]')
            page.wait_for_timeout(340)
            cur = page.evaluate("""() => {
              for (let i = 0; i < localStorage.length; i++){
                const k = localStorage.key(i);
                if (k.indexOf('seori.addrdb.v1.') !== 0) continue;
                const v = JSON.parse(localStorage.getItem(k));
                if (v && v.name === '이정숙') return v;
              }
              return null;
            }""")
            ok("이미 있던 주소는 고쳐서 저장된다",
               old.startswith("(04123)") and cur and cur["addr"].startswith("(04124)"), (old, cur))

            page.fill("#custSearch", "")
            page.wait_for_timeout(260)

            # 📥 CJ 송장 엑셀 — 3명 체크해서 내려받기
            page.evaluate("() => window.scrollTo(0, 0)")
            page.click("#cjAll")
            page.wait_for_timeout(260)
            bs = bar_state(page)
            ok("내려받기 전 3명 체크된 상태", "(3건)" in bs["goText"], bs["goText"])

            with page.expect_download() as di:
                page.click("#cjGo")
            dl = di.value
            dl_path = os.path.join(tmpdl, "v5_cj.xlsx")
            dl.save_as(dl_path)
            page.wait_for_timeout(320)
            ok("파일 이름이 서리CJ송장_날짜_시각.xlsx",
               dl.suggested_filename.startswith("서리CJ송장_") and dl.suggested_filename.endswith(".xlsx"),
               dl.suggested_filename)
            ok("내려받은 뒤 `📄 CJ 송장 3장 내려받았어요` 알림",
               "3장" in page.text_content("#cjToast") and "내려받았어요" in page.text_content("#cjToast"),
               page.text_content("#cjToast"))
            page.screenshot(path=os.path.join(SHOTS, "v5_tab3_cj_toast_390.png"))

            sheet_names, rows = read_xlsx(dl_path)
            head_x = rows[0]
            ok("엑셀이 열리고 32열 머리글이 CJ 로이스 양식 그대로",
               len(head_x) == 32 and head_x == CJ_HEAD, head_x)
            ok("3명 = 머리글 + 3줄", len(rows) == 4, len(rows))
            ok("차례 = 고객분류표 순서(많이 산 순) 왕자 · ชมพู · แตงโม",
               [r[21] for r in rows[1:]] == ["왕자", "ชมพู", "แตงโม"], [r[21] for r in rows[1:]])
            ok("품목명 = 산 상품 번호 (#10,#13,#14 / #12 / #11)",
               rows[1][8] == "#10,#13,#14 의류" and rows[2][8] == "#12 의류" and rows[3][8] == "#11 의류",
               [r[8] for r in rows[1:]])
            ok("주문자성명 = 서리놀이터", all(r[18] == "서리놀이터" for r in rows[1:]), [r[18] for r in rows[1:]])
            ok("전화번호는 숫자만 (01088421190 / 01077124455 / 01023456789)",
               [r[22] for r in rows[1:]] == ["01088421190", "01077124455", "01023456789"], [r[22] for r in rows[1:]])
            ok("우편번호는 주소 앞 (13561 / 04312 / 06234) 에서 따로",
               [r[23] for r in rows[1:]] == ["13561", "04312", "06234"], [r[23] for r in rows[1:]])
            ok("주소는 우편번호를 뺀 나머지",
               rows[1][24] == "경기 성남시 분당구 판교역로 235 8층"
               and rows[2][24] == "서울 용산구 한강대로 405 1203호"
               and rows[3][24] == "서울 강남구 테헤란로 123 4층", [r[24] for r in rows[1:]])
            ok("고객주문번호는 줄마다 다르다 (SR...-001~003)",
               [r[0][-4:] for r in rows[1:]] == ["-001", "-002", "-003"]
               and all(r[0].startswith("SR") for r in rows[1:]), [r[0] for r in rows[1:]])
            used = {0, 8, 18, 21, 22, 23, 24}
            extra = [(i, r[i]) for r in rows[1:] for i in range(32) if i not in used and r[i] not in ("", None)]
            ok("쓰지 않는 칸은 비어 있다 (배송메세지 포함)", not extra, extra[:6])
            ok("한 장 더 — 파일 안에 시트 1개", len(sheet_names) == 1, sheet_names)

            # 다운로드 뒤에도 체크·기존 버튼이 살아 있다
            page.click("#cjAll")
            page.wait_for_timeout(220)
            bs = bar_state(page)
            ok("모두 풀면 다시 잠긴다", bs["goDisabled"] and "(0건)" in bs["goText"], bs["goText"])

            page.evaluate("() => navigator.clipboard.writeText('__init__')")
            page.click('#custList .cust [data-act="copy-addr"] >> nth=0')
            page.wait_for_timeout(320)
            ac = clip(page)
            ok("고객 카드 `주소 복사` 도 그대로 (왕자 · 연락처 · 주소)",
               "왕자" in str(ac) and "010-8842-1190" in str(ac) and "판교역로" in str(ac), ac)

            page.click("#btnAddrDB")
            page.wait_for_timeout(320)
            ok("`기존 고객 주소 넣기` 시트가 열린다",
               page.evaluate("() => !document.querySelector('#dbSheet').hidden"))
            page.click("#dbSheetX")
            page.wait_for_timeout(220)
            ok("시트 닫기", page.evaluate("() => document.querySelector('#dbSheet').hidden"), "")

            # ══════════════════════════════════════════════════════════════
            # D. 세 기능 통합 — 새 판매 등록 → 정산서(계좌 문구) · 고객 카드(주소 자동)
            # ══════════════════════════════════════════════════════════════
            goto_tab(page, "input")
            page.click("#inpTikTok")
            page.type("#inpTikTok", "정미경", delay=25)
            page.keyboard.press("Escape")
            page.click('#priceBtns .price[data-price="20000"]')
            page.click("#btnSubmit")
            page.wait_for_timeout(520)
            ok("새 판매(정미경 20,000)가 1번 탭 오늘 내역에 7건으로 붙는다",
               page.text_content("#todayCount") == "7건"
               and page.evaluate("() => document.querySelectorAll('#todayList .entry').length") == 7,
               page.text_content("#todayCount"))

            goto_tab(page, "statement")
            st1 = page.evaluate("""() => ({
              total: document.querySelector('#stmtTotal').textContent,
              count: document.querySelector('#stmtCount').textContent
            })""")
            ok("정산서에도 7건 · 77,000원 으로 잡힌다",
               st1["count"] == "7건" and st1["total"].replace(" ", "") == "77,000원", st1)
            txt3 = copy_stmt(page, 0)
            ok("새 판매 뒤에도 정산서 복사에 계좌·안내문구가 그대로 붙는다",
               "[왕자 정산서]" in txt3 and want_tail in txt3, txt3)

            goto_tab(page, "customers")
            cs = cards_state(page)
            ok("새 손님 정미경이 고객 카드로 들어온다 (5명)",
               len(cs) == 5 and any(c["name"] == "정미경" for c in cs), [c["name"] for c in cs])
            pm = [c for c in cs if c["name"] == "정미경"][0]
            ok("주소록에 넣어 둔 정미경 주소가 자동으로 채워져 바로 체크 가능",
               pm["full"] == "1" and not pm["ckDisabled"], pm)

            # ══════════════════════════════════════════════════════════════
            # E. 320px — 세 탭 모두 가로 넘침 0
            # ══════════════════════════════════════════════════════════════
            page.set_viewport_size({"width": 320, "height": 720})
            goto_tab(page, "input")
            no_overflow(page, "1번 탭 320 (펼침)")
            t320 = page.evaluate("""() => {
              const r = (s) => { const el = document.querySelector(s); if (!el) return null;
                const b = el.getBoundingClientRect();
                return {right: Math.round(b.right), h: Math.round(b.height)}; };
              return {regH: r('#secReg .sec-h'), regBtn: r('#btnFoldReg'), addBtn: r('#btnAddReg'),
                      reset: r('#btnTodayReset'), restore: r('#btnTodayRestore'),
                      todayTitle: r('#secToday .sec-h h2')};
            }""")
            ok("320 — 1번 탭 제목 줄·버튼이 화면 안, 한 줄 유지 (≤ 40px)",
               all(v is not None for v in t320.values())
               and t320["regH"]["h"] <= 40 and t320["todayTitle"]["h"] <= 40
               and max(t320["regBtn"]["right"], t320["addBtn"]["right"],
                       t320["reset"]["right"], t320["restore"]["right"]) <= 320, t320)
            page.screenshot(path=os.path.join(SHOTS, "v5_320_tab1.png"))

            page.click("#btnFoldReg")
            page.click("#btnFoldPrice")
            page.wait_for_timeout(280)
            no_overflow(page, "1번 탭 320 (접힘)")
            page.click("#btnFoldReg")
            page.click("#btnFoldPrice")
            page.wait_for_timeout(280)

            goto_tab(page, "statement")
            no_overflow(page, "2번 탭 320")
            g320 = page.evaluate("""() => {
              const r = (s) => { const el = document.querySelector(s); if (!el) return null;
                const b = el.getBoundingClientRect();
                return {w: Math.round(b.width), right: Math.round(b.right), h: Math.round(b.height)}; };
              return {bar: r('#acctBar'), val: r('#acctVal'),
                      chip: r('#stmtList .who-t.kak'), kcp: r('#stmtList .kcp'),
                      card: r('#stmtList .stmt')};
            }""")
            ok("320 — 계좌 줄이 화면 폭 안 (높이 ≤ 62)", g320["bar"]["right"] <= 320 and g320["bar"]["h"] <= 62, g320["bar"])
            ok("320 — 카톡 칩 + 복사 버튼이 카드 폭 안",
               g320["chip"]["right"] <= g320["card"]["right"] and g320["kcp"]["h"] <= 28, g320)
            page.click("#acctBar")
            page.wait_for_timeout(260)
            p320 = page.evaluate("""() => {
              const p = document.querySelector('#acctPanel').getBoundingClientRect();
              const i = document.querySelector('#acctNo').getBoundingClientRect();
              return {pr: Math.round(p.right), ir: Math.round(i.right)};
            }""")
            ok("320 — 펼친 설정 칸·입력칸이 화면 폭 안", p320["pr"] <= 320 and p320["ir"] <= 320, p320)
            no_overflow(page, "2번 탭 320 (설정 펼침)")
            page.screenshot(path=os.path.join(SHOTS, "v5_320_stmt.png"))
            page.click("#acctCancel")
            page.wait_for_timeout(200)

            goto_tab(page, "customers")
            no_overflow(page, "3번 탭 320")
            bs = bar_state(page)
            ok("320 — 송장 바가 폭 안에 들어오고 글자가 잘리지 않는다",
               bs["bar"]["right"] <= 320 and bs["goOverflow"] <= 1 and bs["all"]["right"] <= bs["go"]["x"] + 1, bs)
            page.fill("#custSearch", "김")
            page.wait_for_timeout(300)
            no_overflow(page, "3번 탭 320 (검색)")
            hit_w = page.evaluate("""() => Array.from(document.querySelectorAll('#dbHitList .dbhit')).map(c => {
              const b = c.getBoundingClientRect(); return {right: Math.round(b.right), w: Math.round(b.width)};
            })""")
            ok("320 — 주소록 카드도 폭 안", hit_w and all(x["right"] <= 320 for x in hit_w), hit_w)
            page.click("#custSearchX")
            page.wait_for_timeout(200)
            page.screenshot(path=os.path.join(SHOTS, "v5_320_tab3.png"))

            # ══════════════════════════════════════════════════════════════
            # F. 클라우드 배선(정적) — 계좌 설정은 config/shopinfo 한 문서로 올린다
            # ══════════════════════════════════════════════════════════════
            src = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()
            ok("클라우드 공용 설정 문서로 올린다 (shops/seori/config/shopinfo)",
               "'config', 'shopinfo'" in src and "infoWatch()" in src and "setDoc(infoDocRef()" in src, "")
            ok("다른 폰 설정을 받는 실시간 감시가 붙어 있다",
               "shopinfo snap" in src and "infoPush()" in src, "")
            ok("접힌 상태·백업 키가 내역 저장 키와 겹치지 않는다",
               "seori.ui.fold.reg.v1" in src and "seori.entry.bak.v1.last" in src, "")

            # ══════════════════════════════════════════════════════════════
            # G. 아무 자료도 없을 때 (새 매장) — 버튼 잠김·안내문 그대로
            # ══════════════════════════════════════════════════════════════
            ctx2 = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                                       locale="ko-KR", timezone_id="Asia/Seoul", service_workers="block")
            p2 = ctx2.new_page()
            p2.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
            p2.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
            p2.goto(URL, wait_until="load")
            p2.wait_for_timeout(400)
            p2.evaluate("() => { try { localStorage.clear(); } catch (e) {} }")
            p2.reload(wait_until="load")
            p2.wait_for_timeout(350)
            unlock(p2)
            empty = p2.evaluate("""() => ({
              count: document.querySelector('#todayCount').textContent,
              resetDis: document.querySelector('#btnTodayReset').disabled,
              restoreDis: document.querySelector('#btnTodayRestore').disabled,
              rows: document.querySelectorAll('#todayList .entry').length
            })""")
            ok("자료가 없으면 0건 · 초기화/복구 모두 잠김",
               empty["count"] == "0건" and empty["resetDis"] and empty["restoreDis"] and empty["rows"] == 0, empty)
            goto_tab(p2, "customers")
            e2 = p2.evaluate("""() => ({
              empty: !!document.querySelector('#custList .empty'),
              go: document.querySelector('#cjGo').textContent.replace(/\\s+/g, ' ').trim(),
              dis: document.querySelector('#cjGo').disabled,
              right: Math.round(document.querySelector('#cjBar').getBoundingClientRect().right)
            })""")
            ok("자료가 없어도 3번 탭·송장 바가 정상 ((0건) 잠김 + 안내문)",
               e2["empty"] and e2["dis"] and "(0건)" in e2["go"] and e2["right"] <= 390, e2)
            ctx2.close()

            real = [e for e in errs if "favicon" not in e]
            ok("콘솔 오류 0", not real, real[:6])

            json.dump({"results": results}, open(os.path.join(LOGS, "v5_result.json"), "w"),
                      ensure_ascii=False, indent=1)
            browser.close()
    finally:
        srv.shutdown()

    bad = [r for r in results if not r[1]]
    print("\n%d/%d 통과" % (len(results) - len(bad), len(results)))
    if bad:
        print("실패:", [b[0] for b in bad])
        raise SystemExit(1)


if __name__ == "__main__":
    main()
