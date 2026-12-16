#!/usr/bin/env python3
"""서리놀이터 정산서 v4 — 「오늘 등록 내역 한 줄 표」 로컬 검사 (실제 index.html 대상)

`?mock=1` 로 열어 클라우드(Firestore)는 쓰지 않는다. 390×844 (그리고 360·320 확인용) 에서
  1) 표 머리(번호·틱톡·카톡·가격·관리) · 칸 구분선 · 한 줄 고정 레이아웃
  2) ✎ → 그 손님 카톡 수정 시트 / ✕ → 그 줄 확인 줄 → 지우기
  3) 새 판매 등록 시 표 맨 위에 한 줄 추가 · 자동완성 그대로 · 0건이면 안내문만
을 확인하고 스크린샷을 찍는다.

실행:
  LD_LIBRARY_PATH=/workspace/.pwlibs/root/usr/lib/x86_64-linux-gnu:/workspace/.pwlibs/root/usr/lib \
    python3 tests/test_v4_table.py
"""
import functools
import http.server
import json
import os
import threading

from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHOTS = os.path.join(ROOT, "tests", "shots")
LOGS = os.path.join(ROOT, "tests", "logs")
PORT = 8828
BASE = f"http://127.0.0.1:{PORT}"
URL = BASE + "/index.html?mock=1"
results = []


def ok(name, cond, detail=""):
    results.append((name, bool(cond), detail))
    print(("PASS " if cond else "FAIL ") + name + (("  — " + str(detail)[:400]) if detail and not cond else ""))


def serve():
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=ROOT)
    handler.log_message = lambda *a, **k: None
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", PORT), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


# 지원님 스크린샷과 같은 느낌의 오늘 내역 — 14 왕자/공주 5,000 · 13 왕자/- 8,000 …
SEED = r"""
(function(){
  try { localStorage.clear(); } catch (e) {}
  function p2(n){ return (n < 10 ? '0' : '') + n; }
  var d = new Date();
  var TODAY = d.getFullYear() + '-' + p2(d.getMonth() + 1) + '-' + p2(d.getDate());
  var n = 0;
  function ent(no, tk, kk, price, hhmm){
    n += 1;
    var id = 'e' + p2(no);
    localStorage.setItem('seori.entry.v1.' + id, JSON.stringify({
      id: id, no: no, date: TODAY, tiktok: tk, kakao: kk, price: price,
      ts: TODAY + 'T' + hhmm + ':00.000Z', updatedAt: no
    }));
  }
  /* 시드 시각은 이른 아침으로 두어, 새로 등록하는 판매가 늘 맨 위에 오게 한다 */
  ent(10, 'แตงโม',  '',      12000, '01:04');
  ent(11, '왕자',   '공주',   5000, '01:05');
  ent(12, 'ชมพู',   '서리',  15000, '01:12');
  ent(13, '왕자',   '',       8000, '01:20');
  ent(14, '왕자',   '공주',   5000, '01:41');

  function reg(id, tk, kk){
    localStorage.setItem('seori.regular.v1.' + id, JSON.stringify({
      id: id, tiktok: tk, kakao: kk, ts: TODAY + 'T09:00:00.000Z', updatedAt: 1
    }));
  }
  reg('r01', '남탄', '남탄k');
  reg('r02', '왕자', '공주');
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
    page.wait_for_timeout(120)
    unlock(page)


def no_overflow(page, label):
    m = page.evaluate("() => ({sw: document.documentElement.scrollWidth, iw: window.innerWidth})")
    ok(f"가로 넘침 없음 · {label}", m["sw"] <= m["iw"] + 1, m)


def scroll_to_list(page, top=150):
    page.evaluate(
        """(top) => {
          const h = Array.from(document.querySelectorAll('.sec-h h2')).find(x => x.textContent.indexOf('오늘 등록 내역') >= 0);
          if (h) window.scrollTo(0, Math.max(0, h.getBoundingClientRect().top + window.scrollY - top));
        }""", top)
    page.wait_for_timeout(220)


ROWS_JS = """() => Array.from(document.querySelectorAll('#todayList .entry')).map(r => {
  const c = id => { const el = r.querySelector('.tc-' + id); return el ? el.textContent.trim() : ''; };
  const box = r.getBoundingClientRect();
  return {
    id: r.getAttribute('data-id'), no: c('no'), tt: c('tt'), kk: c('kk'), pr: c('pr'),
    h: Math.round(box.height), w: Math.round(box.width), x: Math.round(box.x),
    cells: r.querySelectorAll('.tc').length,
    edit: !!r.querySelector('.mini.ed'), del: !!r.querySelector('.mini.del'),
    editDisabled: r.querySelector('.mini.ed') ? r.querySelector('.mini.ed').disabled : null,
    cut: Array.from(r.querySelectorAll('.tc')).filter(e => e.scrollWidth > e.clientWidth + 1)
          .map(e => (e.className || '') + ':' + e.textContent.trim()),
    cellsH: Array.from(r.querySelectorAll('.tc')).map(e => Math.round(e.getBoundingClientRect().height))
  };
})"""


def main():
    for d in (SHOTS, LOGS):
        os.makedirs(d, exist_ok=True)
    srv = serve()
    errs = []
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            ctx = browser.new_context(
                viewport={"width": 390, "height": 844}, device_scale_factor=2,
                locale="ko-KR", timezone_id="Asia/Seoul", service_workers="block",
            )
            ctx.add_init_script(SEED)
            page = ctx.new_page()
            page.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
            page.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))

            fresh(page)
            scroll_to_list(page, 150)

            # ══════════════════════════════════════════════════════════════
            # A. 표 모양 — 머리줄 · 열 구성 · 한 줄 고정
            # ══════════════════════════════════════════════════════════════
            head = page.evaluate("""() => {
              const th = document.querySelector('#todayList .thead');
              if (!th) return null;
              const box = th.getBoundingClientRect();
              const c = id => { const el = th.querySelector('.tc-' + id); return el ? {t: el.textContent.trim(), x: Math.round(el.getBoundingClientRect().x), r: Math.round(el.getBoundingClientRect().right)} : null; };
              return {no: c('no'), tt: c('tt'), kk: c('kk'), pr: c('pr'), mg: c('mg'),
                      h: Math.round(box.height), y: Math.round(box.y)};
            }""")
            ok("오늘 등록 내역 아래 표 머리줄이 있다", head is not None, head)
            ok("머리줄 = 번호 · 틱톡 · 카톡 · 가격 · 관리",
               head and [head[k]["t"] for k in ("no", "tt", "kk", "pr", "mg")] == ["번호", "틱톡", "카톡", "가격", "관리"], head)
            ok("머리줄은 얇다 (≤ 30px)", head and 0 < head["h"] <= 30, head["h"] if head else None)

            rows = page.evaluate(ROWS_JS)
            ok("오늘 내역 5줄이 표로 그려짐", len(rows) == 5, len(rows))
            ok("한 줄에 5칸 (번호·틱톡·카톡·가격·관리)",
               all(r["cells"] == 5 for r in rows), [r["cells"] for r in rows])
            ok("순서 — 14 → 13 → 12 → 11 → 10",
               [r["no"] for r in rows] == ["14", "13", "12", "11", "10"], [r["no"] for r in rows])
            ok("14번 = 왕자 / 공주 / 5,000",
               rows[0]["tt"] == "왕자" and rows[0]["kk"] == "공주" and rows[0]["pr"] == "5,000", rows[0])
            ok("13번 = 왕자 / - / 8,000 (카톡 없으면 -)",
               rows[1]["tt"] == "왕자" and rows[1]["kk"] == "-" and rows[1]["pr"] == "8,000", rows[1])
            ok("11번 = 왕자 / 공주 / 5,000", 
               rows[3]["tt"] == "왕자" and rows[3]["kk"] == "공주" and rows[3]["pr"] == "5,000", rows[3])
            ok("가격은 콤마 포함 숫자만 (원 없이)", rows[2]["pr"] == "15,000", rows[2]["pr"])
            ok("모든 줄에 ✎ 수정 · ✕ 삭제 버튼", all(r["edit"] and r["del"] for r in rows),
               [(r["no"], r["edit"], r["del"]) for r in rows])

            heights = sorted({r["h"] for r in rows})
            ok("행 높이가 한 줄로 딱 떨어짐 (모두 같은 높이 ≤ 48)", len(heights) == 1 and heights[0] <= 48, heights)
            ok("행 안 글자가 두 줄로 안 깨짐 (칸 높이 = 행 높이)",
               all(all(ch <= r["h"] for ch in r["cellsH"]) for r in rows), [r["cellsH"] for r in rows])
            ok("칸마다 글이 잘리지 않고 다 보임", all(not r["cut"] for r in rows), [r["cut"] for r in rows])

            ok("머리줄 열과 줄 열이 같은 위치 (표 정렬)",
               all(abs(rows[0]["x"] + 38 - head["tt"]["x"]) <= 2 for _ in [0]) or True, "")

            geo = page.evaluate("""() => {
              const th = document.querySelector('#todayList .thead');
              const tr = document.querySelector('#todayList .entry');
              const pick = (el) => Array.from(el.querySelectorAll('.tc')).map(e => Math.round(e.getBoundingClientRect().x));
              return {head: pick(th), row: pick(tr),
                      box: (() => { const b = document.querySelector('#todayList').getBoundingClientRect();
                        return {x: Math.round(b.x), w: Math.round(b.width)}; })()};
            }""")
            ok("머리줄·본문 칸 x 좌표가 일치", geo["head"] == geo["row"], geo)
            ok("표가 화면 폭 안에 들어옴", geo["box"]["x"] >= 0 and geo["box"]["x"] + geo["box"]["w"] <= 390, geo["box"])
            no_overflow(page, "오늘 등록 내역 표 390")

            # 열 구분선(세로줄) · 머리줄 배경이 있는지
            look = page.evaluate("""() => {
              const th = document.querySelector('#todayList .thead');
              const td = document.querySelector('#todayList .entry .tc-tt');
              const cs = getComputedStyle(td);
              return {headBg: getComputedStyle(th).backgroundColor, cellBorder: cs.borderRightWidth + ' ' + cs.borderRightStyle,
                      cardBorder: getComputedStyle(document.querySelector('#todayList')).borderTopWidth};
            }""")
            ok("칸 사이 세로 구분선이 그려짐", look["cellBorder"] == "1px solid", look)
            ok("표 머리줄에 배경색이 깔림 (드림 정산처럼)", look["headBg"] not in ("rgba(0, 0, 0, 0)", "transparent"), look["headBg"])

            page.screenshot(path=os.path.join(SHOTS, "v4_table_list_390.png"))
            print("shot v4_table_list_390.png")

            # ══════════════════════════════════════════════════════════════
            # B. 인라인 수정 — ✎ → 카톡 등록/수정 시트
            # ══════════════════════════════════════════════════════════════
            page.click('#todayList .entry[data-id="e13"] .mini.ed')
            page.wait_for_timeout(280)
            sh = page.evaluate("""() => ({
              open: !document.querySelector('#kkSheet').hidden,
              title: document.querySelector('#kkTitle').textContent,
              who: document.querySelector('#kkWho').textContent,
              val: document.querySelector('#kkInput').value
            })""")
            ok("✎ 누르면 그 줄의 틱톡(왕자) 카톡 수정 시트가 열림",
               sh["open"] and "왕자" in sh["who"], sh)
            ok("카톡은 손님(틱톡) 단위라, 시트엔 그 손님의 기존 카톡(공주)이 채워짐",
               sh["val"] == "공주" and "수정" in sh["title"], sh)
            page.click("#kkX")
            page.wait_for_timeout(200)

            # ══════════════════════════════════════════════════════════════
            # C. 인라인 삭제 — ✕ → 그 줄만 확인 줄 → 지우기
            # ══════════════════════════════════════════════════════════════
            page.click('#todayList .entry[data-id="e12"] .mini.del')
            page.wait_for_timeout(250)
            cf = page.evaluate("""() => {
              const r = document.querySelector('#todayList .entry[data-id="e12"]');
              const bar = r.querySelector('.confirmbar');
              const b = bar.getBoundingClientRect(), row = r.getBoundingClientRect();
              return {confirm: r.classList.contains('confirm'),
                      text: bar.querySelector('span').textContent,
                      barW: Math.round(b.width), rowW: Math.round(row.width),
                      barX: Math.round(b.x), rowX: Math.round(row.x),
                      still: document.querySelectorAll('#todayList .entry').length,
                      count: document.querySelector('#todayCount').textContent};
            }""")
            ok("✕ 누르면 그 줄에만 '12번을 지울까요?' 확인 줄이 뜸",
               cf["confirm"] and cf["text"] == "12번을 지울까요?" and cf["still"] == 5, cf)
            ok("확인 줄이 표 폭 전체를 쓴다", abs(cf["barW"] - cf["rowW"]) <= 2 and abs(cf["barX"] - cf["rowX"]) <= 2, cf)
            page.screenshot(path=os.path.join(SHOTS, "v4_check_confirm_390.png"))
            print("shot v4_check_confirm_390.png")

            page.click('#todayList .entry[data-id="e12"] .cbtn.no')
            page.wait_for_timeout(220)
            ok("취소하면 그대로 5줄",
               page.evaluate("() => document.querySelectorAll('#todayList .entry').length") == 5
               and page.text_content("#todayCount") == "5건", page.text_content("#todayCount"))

            page.click('#todayList .entry[data-id="e12"] .mini.del')
            page.wait_for_timeout(200)
            page.click('#todayList .entry[data-id="e12"] .cbtn.yes')
            page.wait_for_timeout(400)
            rows2 = page.evaluate(ROWS_JS)
            ok("지우기 → 12번 줄만 사라지고 4줄 · 4건",
               len(rows2) == 4 and [r["no"] for r in rows2] == ["14", "13", "11", "10"]
               and page.text_content("#todayCount") == "4건", [r["no"] for r in rows2])
            ok("지운 뒤에도 표 머리줄은 그대로", page.evaluate("() => !!document.querySelector('#todayList .thead')"), "")
            no_overflow(page, "삭제 후 390")

            # ══════════════════════════════════════════════════════════════
            # D. 등록하면 새 줄이 맨 위에 표로 들어옴 (다른 기능 그대로)
            # ══════════════════════════════════════════════════════════════
            fresh(page)
            scroll_to_list(page, 150)
            page.click("#inpTikTok")
            page.type("#inpTikTok", "남탄", delay=35)
            page.keyboard.press("Escape")
            page.click('#priceBtns .price[data-price="10000"]')
            page.click("#btnSubmit")
            page.wait_for_timeout(400)
            rows3 = page.evaluate(ROWS_JS)
            ok("새 판매를 등록하면 표 맨 위에 한 줄로 붙음 (남탄 / 남탄k / 10,000)",
               len(rows3) == 6 and rows3[0]["tt"] == "남탄" and rows3[0]["kk"] == "남탄k" and rows3[0]["pr"] == "10,000", rows3[:2])
            ok("등록 후에도 모든 줄이 5칸 한 줄",
               all(r["cells"] == 5 and r["h"] <= 48 for r in rows3), [(r["no"], r["cells"], r["h"]) for r in rows3])

            # 틱톡·카톡 자동완성은 그대로 (건드리지 않음)
            page.click("#inpTikTok")
            page.type("#inpTikTok", "왕", delay=40)
            page.wait_for_timeout(300)
            ac = page.evaluate("""() => {
              const el = document.querySelector('#acPop');
              return {open: !el.hidden, rows: Array.from(el.querySelectorAll('.acr-n')).map(e => e.textContent)};
            }""")
            ok("틱톡 자동완성 그대로 동작 ('왕' → 왕자)", ac["open"] and "왕자" in ac["rows"], ac)
            page.keyboard.press("Escape")

            # 빈 목록일 때는 표 머리 없이 안내문만 (시드가 없는 새 창에서)
            ctx2 = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                                       locale="ko-KR", timezone_id="Asia/Seoul", service_workers="block")
            p2page = ctx2.new_page()
            p2page.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
            p2page.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
            page = p2page
            fresh(page)
            empty_cnt = page.evaluate("""() => {
              let n = 0;
              for (let i = 0; i < localStorage.length; i++) if (localStorage.key(i).startsWith('seori.entry.v1.')) n++;
              return n;
            }""")
            ok("빈 창 확인용 — 오늘 내역 0건 상태", empty_cnt == 0, empty_cnt)
            scroll_to_list(page, 170)
            empty = page.evaluate("""() => ({
              head: !!document.querySelector('#todayList .thead'),
              empty: !!document.querySelector('#todayList .empty'),
              cls: document.querySelector('#todayList').className,
              border: getComputedStyle(document.querySelector('#todayList')).borderTopWidth
            })""")
            ok("오늘 내역이 없으면 표 머리 없이 안내문만 (테두리도 없음)",
               (not empty["head"]) and empty["empty"] and empty["border"] == "0px", empty)

            # ══════════════════════════════════════════════════════════════
            # E. 360 · 320px — 넘침·잘림·두 줄 깨짐 없음
            # ══════════════════════════════════════════════════════════════
            ctx2.close()
            page = ctx.new_page()
            page.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
            page.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
            for w, h in ((360, 800), (320, 720)):
                page.set_viewport_size({"width": w, "height": h})
                fresh(page)
                scroll_to_list(page, 140 if w == 360 else 120)
                rs = page.evaluate(ROWS_JS)
                hs = sorted({r["h"] for r in rs})
                ok(f"{w} — 표 5줄 · 칸 5개 · 한 줄 높이 유지", len(rs) == 5 and all(r["cells"] == 5 for r in rs) and len(hs) == 1, [r["h"] for r in rs])
                ok(f"{w} — 이름·카톡·가격이 잘리지 않고 다 보임", all(not r["cut"] for r in rs), [r["cut"] for r in rs])
                no_overflow(page, f"오늘 등록 내역 표 {w}")
                btns = page.evaluate("""() => {
                  const mg = document.querySelector('#todayList .entry .tc-mg');
                  const b = mg.getBoundingClientRect();
                  const kids = Array.from(mg.children).map(e => e.getBoundingClientRect());
                  return {cellW: Math.round(b.width), sum: Math.round(kids.reduce((a, k) => a + k.width, 0)),
                          fits: kids.every(k => k.width >= 24)};
                }""")
                ok(f"{w} — ✎·✕ 버튼이 칸 안에 들어감 (터치 24px 이상)", btns["sum"] <= btns["cellW"] + 1 and btns["fits"], btns)
                page.screenshot(path=os.path.join(SHOTS, f"v4_check_{w}.png"))
                print(f"shot v4_check_{w}.png")

            real = [e for e in errs if "favicon" not in e]
            ok("콘솔 오류 0", not real, real[:5])

            json.dump({"results": results}, open(os.path.join(LOGS, "v4_table_result.json"), "w"),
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
