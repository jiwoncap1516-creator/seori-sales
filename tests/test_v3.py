#!/usr/bin/env python3
"""서리놀이터 정산서 v3 — 「틱톡 이름 자동완성」 로컬 검사 (실제 index.html 대상)

`?mock=1` 로 열어 클라우드(Firestore)는 쓰지 않는다. 390×844 (그리고 320 확인용) 에서
  1) 한 글자만 쳐도 목록이 뜨는지 · 4칸 한 줄 레이아웃을 밀지 않는지
  2) 줄을 누르면 틱톡·카톡이 채워지고 가격 칸으로 커서가 가는지
  3) 엔터·방향키 · 태국어 이름 · 없는 이름(목록 닫힘)
를 확인하고 스크린샷 두 장을 찍는다.

실행:
  LD_LIBRARY_PATH=/workspace/.pwlibs/root/usr/lib/x86_64-linux-gnu:/workspace/.pwlibs/root/usr/lib \
    python3 tests/test_v3.py
"""
import functools
import http.server
import json
import os
import threading

from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHOTS = os.path.join(ROOT, "tests", "shots")
PORT = 8814
BASE = f"http://127.0.0.1:{PORT}"
URL = BASE + "/index.html?mock=1"
results = []


def ok(name, cond, detail=""):
    results.append((name, bool(cond), detail))
    print(("PASS " if cond else "FAIL ") + name + (("  — " + str(detail)) if detail and not cond else ""))


def serve():
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=ROOT)
    handler.log_message = lambda *a, **k: None
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", PORT), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


SEED = r"""
(function(){
  function p2(n){ return (n < 10 ? '0' : '') + n; }
  function dayAgo(k){
    var d = new Date();
    d.setDate(d.getDate() - k);
    return d.getFullYear() + '-' + p2(d.getMonth() + 1) + '-' + p2(d.getDate());
  }
  var d0 = new Date();
  var TODAY = d0.getFullYear() + '-' + p2(d0.getMonth() + 1) + '-' + p2(d0.getDate());
  function docId(alias){
    var b = btoa(unescape(encodeURIComponent(alias)));
    return 'a' + b.replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
  }

  var n = 0;
  function ent(no, tk, kk, price, id, ago){
    n += 1;
    var date = dayAgo(ago || 0);
    localStorage.setItem('seori.entry.v1.' + id, JSON.stringify({
      id: id, no: no, date: date, tiktok: tk, kakao: kk, price: price,
      ts: date + 'T' + p2(10 + (n % 8)) + ':' + p2(n % 60) + ':00.000Z', updatedAt: n
    }));
  }

  /* 오늘 + 지난 며칠 판매 — 자동완성이 '산 횟수'와 '최근'을 같이 보여주는 근거 */
  ent(1, 'ployploy', 'ploy.ploy', 8000, 'e01', 0);
  ent(2, 'ชมพู', '서리', 5000, 'e02', 0);
  ent(3, '김영희', '', 10000, 'e03', 0);
  ent(4, 'kanya.n', '', 15000, 'e04', 0);
  ent(5, 'ployploy', 'ploy.ploy', 10000, 'e05', 2);
  ent(6, 'ชมพู', '서리', 15000, 'e06', 1);
  ent(7, '김영희', '', 20000, 'e07', 4);
  ent(8, 'ployploy', 'ploy.ploy', 5000, 'e08', 5);
  ent(9, 'tawan', '', 10000, 'e09', 3);

  function reg(id, tk, kk, ago){
    var date = dayAgo(ago || 0);
    localStorage.setItem('seori.regular.v1.' + id, JSON.stringify({
      id: id, tiktok: tk, kakao: kk, ts: date + 'T09:00:00.000Z', updatedAt: 1
    }));
  }
  /* 직접 넣어 둔 단골 (아직 산 적 없음) */
  reg('r01', 'namtan_45', '남탄', 6);
  reg('r02', 'mint.m', '', 7);

  /* 📒 기존 고객 주소록 — 한 사람 = 한 문서 */
  function db(name, phone, addr){
    var id = docId('n:' + name.replace(/\s+/g, '').toLowerCase());
    localStorage.setItem('seori.addrdb.v1.' + id, JSON.stringify({
      id: id, name: name, phone: phone, addr: addr, ts: dayAgo(9) + 'T09:00:00.000Z', updatedAt: 1
    }));
  }
  db('ployploy', '010-2222-3333', '(10110) 경기 김포시 김포한강로 55 102동 903호');
  db('ploy.ps', '010-6060-5151', '(22382) 인천 중구 공항로 424');
  db('apple', '010-3958-5061', '(31156) 충남 천안시 동남구 만남로 43');
  db('김영희', '010-2345-0001', '(06235) 서울 강남구 테헤란로 125 3층');
  db('ชมพู', '010-3333-8888', '(03045) 서울 종로구 자하문로 12 2층');
  db('kanya.n', '010-7777-1212', '(10403) 경기 고양시 일산동구 중앙로 1305 201동 1502호');
  db('namtan_45', '010-1234-5678', '(06234) 서울 강남구 테헤란로 123 4층');
  db('tawan', '010-8080-9090', '(35234) 대전 서구 둔산로 100 405호');
  db('mint.m', '010-4455-6677', '(16488) 경기 수원시 팔달구 매산로 12');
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


def no_overflow(page, label):
    m = page.evaluate("() => ({sw: document.documentElement.scrollWidth, iw: window.innerWidth})")
    ok(f"가로 넘침 없음 · {label}", m["sw"] <= m["iw"] + 1, m)


def rect(page, sel):
    return page.evaluate(
        """(sel) => { const e = document.querySelector(sel); if (!e) return null;
             const b = e.getBoundingClientRect();
             return {x: Math.round(b.x), y: Math.round(b.y), w: Math.round(b.width), h: Math.round(b.height)}; }""",
        sel)


def main():
    srv = serve()
    errs = []
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            ctx = browser.new_context(
                viewport={"width": 390, "height": 844}, device_scale_factor=2,
                locale="ko-KR", timezone_id="Asia/Seoul",
            )
            ctx.add_init_script(SEED)
            page = ctx.new_page()
            page.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
            page.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
            page.goto(URL, wait_until="load")
            unlock(page)

            # 판매 입력 줄이 화면에 잘 들어오게 스크롤
            page.evaluate("""() => {
              const h = document.querySelectorAll('.sec-h h2')[2];
              if (h) window.scrollTo(0, Math.max(0, h.getBoundingClientRect().top + window.scrollY - 150));
            }""")
            page.wait_for_timeout(250)

            before = {
                "oneline": rect(page, ".oneline"),
                "btn": rect(page, "#btnSubmit"),
                "h": page.evaluate("() => document.body.scrollHeight"),
            }
            today0 = page.text_content("#todayCount")

            # ── 1자 입력 → 목록 ──
            page.click("#inpTikTok")
            page.type("#inpTikTok", "p", delay=80)
            page.wait_for_timeout(300)
            st = page.evaluate("""() => {
              const el = document.querySelector('#acPop');
              const rows = Array.from(el.querySelectorAll('.acr')).map(b => ({
                name: (b.querySelector('.acr-n') || {}).textContent || '',
                kakao: (b.querySelector('.acr-k') || {}).textContent || '',
                cnt: (b.querySelector('.acr-c') || {}).textContent || '',
                db: !!b.querySelector('.acr-db')
              }));
              const b = el.getBoundingClientRect();
              return { open: !el.hidden, rows: rows, box: {x: Math.round(b.x), y: Math.round(b.y), w: Math.round(b.width), h: Math.round(b.height)},
                       head: (el.querySelector('.ac-h') || {}).textContent || '' };
            }""")
            ok("한 글자('p')에 자동완성 목록이 열림", st["open"], st)
            ok("후보 3명 (ployploy · ploy.ps · apple)", len(st["rows"]) == 3, st["rows"])
            ok("1번 줄 — 이름 + 카톡 + 구매 횟수 + 📒", st["rows"][0]["name"] == "ployploy"
               and "ploy.ploy" in st["rows"][0]["kakao"] and "3건" in st["rows"][0]["cnt"] and st["rows"][0]["db"], st["rows"][0])
            ok("주소록에만 있는 이름도 0건 · 📒 로 후보에", any(r["db"] and r["cnt"] == "0건" for r in st["rows"]), st["rows"])
            ok("머리줄에 찾은 인원 표시", "3명" in st["head"], st["head"])

            after = {
                "oneline": rect(page, ".oneline"),
                "btn": rect(page, "#btnSubmit"),
                "h": page.evaluate("() => document.body.scrollHeight"),
            }
            ok("목록이 떠도 4칸 한 줄 위치 그대로", before["oneline"] == after["oneline"], [before["oneline"], after["oneline"]])
            ok("목록이 떠도 [＋ 등록] 버튼 안 밀림", before["btn"] == after["btn"], [before["btn"], after["btn"]])
            ok("목록이 떠도 페이지 높이 그대로", before["h"] == after["h"], [before["h"], after["h"]])
            ok("목록 폭 = 입력 줄 폭", abs(st["box"]["w"] - after["oneline"]["w"]) <= 1, [st["box"], after["oneline"]])
            ok("목록은 입력칸 바로 아래", st["box"]["y"] - (after["oneline"]["y"] + after["oneline"]["h"]) <= 12, [st["box"], after["oneline"]])
            ok("목록이 화면 밖으로 안 넘침 (세로)", st["box"]["y"] + st["box"]["h"] <= 844, st["box"])
            no_overflow(page, "자동완성 열림 390")

            # 콘솔 오류도 여기서 한 번 확인 (촬영 전 상태)
            page.screenshot(path=os.path.join(SHOTS, "v3_autocomplete_open_390.png"))
            print("shot v3_autocomplete_open_390.png")

            # ── 줄을 눌러 채우기 ──
            page.click('.acr[data-i="0"]')
            page.wait_for_timeout(350)
            fill = page.evaluate("""() => ({
              tt: document.querySelector('#inpTikTok').value,
              kk: document.querySelector('#inpKakao').value,
              focus: document.activeElement ? document.activeElement.id : '',
              closed: document.querySelector('#acPop').hidden,
              today: document.querySelector('#todayCount').textContent
            })""")
            ok("줄을 누르면 틱톡이 채워짐", fill["tt"] == "ployploy", fill)
            ok("줄을 누르면 카톡도 채워짐", fill["kk"] == "ploy.ploy", fill)
            ok("바로 가격 칸으로 커서 이동", fill["focus"] == "inpPrice", fill)
            ok("채우면 목록은 닫힘", fill["closed"], fill)
            ok("고르기만 하고 등록은 안 됨", fill["today"] == today0, [today0, fill["today"]])

            page.screenshot(path=os.path.join(SHOTS, "v3_autocomplete_filled_390.png"))
            print("shot v3_autocomplete_filled_390.png")

            # ── 가격 칸이 살아 있는지 (5 → 5,000) ──
            page.type("#inpPrice", "8")
            page.click("#inpNo")
            page.wait_for_timeout(150)
            ok("가격 칸 그대로 동작 (8 → 8,000)", page.input_value("#inpPrice") == "8,000", page.input_value("#inpPrice"))

            # ── 태국어 이름도 한 글자로 ──
            page.fill("#inpTikTok", "")
            page.fill("#inpKakao", "")
            page.click("#inpTikTok")
            page.type("#inpTikTok", "ช", delay=90)
            page.wait_for_timeout(300)
            th = page.evaluate("""() => Array.from(document.querySelectorAll('#acPop .acr')).map(b =>
                (b.querySelector('.acr-n') || {}).textContent || '')""")
            ok("태국어 'ช' 한 글자로 ชมพู 찾음", any("ชมพู" in x for x in th), th)
            page.click('.acr[data-i="0"]')
            page.wait_for_timeout(250)
            ok("태국어 손님도 카톡까지 함께 채워짐", page.input_value("#inpKakao") == "서리", page.input_value("#inpKakao"))

            # ── 엔터 = 첫 후보 (등록 아님) ──
            page.fill("#inpTikTok", "")
            page.fill("#inpKakao", "")
            page.click("#inpTikTok")
            page.type("#inpTikTok", "n", delay=90)
            page.wait_for_timeout(300)
            nrow = page.evaluate("() => document.querySelectorAll('#acPop .acr').length")
            nrow_names = page.evaluate("""() => Array.from(document.querySelectorAll('#acPop .acr .acr-n')).map(e => e.textContent)""")
            page.keyboard.press("ArrowDown")
            page.wait_for_timeout(120)
            page.keyboard.press("Enter")
            page.wait_for_timeout(250)
            ent = page.evaluate("""() => ({
              tt: document.querySelector('#inpTikTok').value,
              focus: document.activeElement ? document.activeElement.id : '',
              closed: document.querySelector('#acPop').hidden,
              today: document.querySelector('#todayCount').textContent
            })""")
            ok("'n' 후보 4명 (namtan_45 · kanya.n · tawan · mint.m)",
               nrow == 4 and {"namtan_45", "kanya.n"} <= set(nrow_names), [nrow, nrow_names])
            ok("방향키+엔터로 첫 후보가 들어감", ent["tt"] == "namtan_45", ent)
            ok("엔터는 등록으로 안 넘어감", ent["today"] == today0, [today0, ent["today"]])
            ok("엔터 뒤에도 가격 칸으로", ent["focus"] == "inpPrice" and ent["closed"], ent)

            # ── 없는 이름이면 목록 닫힘 ──
            page.fill("#inpTikTok", "")
            page.click("#inpTikTok")
            page.type("#inpTikTok", "zzz", delay=70)
            page.wait_for_timeout(250)
            ok("없는 이름이면 목록 안 뜸", page.evaluate("() => document.querySelector('#acPop').hidden"), "")

            # ── 10명 넘게 걸릴 때 높이 제한 ──
            page.fill("#inpTikTok", "")
            page.click("#inpTikTok")
            page.type("#inpTikTok", "a", delay=60)
            page.wait_for_timeout(300)
            many = page.evaluate("""() => {
              const el = document.querySelector('#acPop');
              return {h: Math.round(el.getBoundingClientRect().height), n: el.querySelectorAll('.acr').length,
                      scroll: el.querySelector('.acr-scroll').scrollHeight > el.querySelector('.acr-scroll').clientHeight};
            }""")
            ok("후보가 많으면 목록은 300px 안에서 스크롤", many["h"] <= 300 and many["n"] <= 8, many)

            # ── 320 확인 ──
            page.keyboard.press("Escape")
            page.set_viewport_size({"width": 320, "height": 720})
            page.wait_for_timeout(300)
            page.evaluate("""() => {
              const h = document.querySelectorAll('.sec-h h2')[2];
              if (h) window.scrollTo(0, Math.max(0, h.getBoundingClientRect().top + window.scrollY - 110));
            }""")
            page.fill("#inpTikTok", "")
            page.click("#inpTikTok")
            page.type("#inpTikTok", "p", delay=70)
            page.wait_for_timeout(300)
            no_overflow(page, "자동완성 열림 320")
            clip = page.evaluate("""() => {
              const bad = [];
              document.querySelectorAll('#acPop .acr, #acPop .acr-n, #acPop .acr-k, .oneline .in').forEach(el => {
                if (el.scrollWidth > el.clientWidth + 1) bad.push(el.className + ':' + el.textContent.slice(0, 12));
              });
              return bad;
            }""")
            ok("320 — 이름·뱃지 잘림 없음", not clip, clip[:5])
            page.screenshot(path=os.path.join(SHOTS, "v3_autocomplete_320.png"))
            print("shot v3_autocomplete_320.png")

            real = [e for e in errs if "favicon" not in e]
            ok("콘솔 오류 0", not real, real[:5])

            json.dump({"results": results}, open(os.path.join(ROOT, "tests", "logs", "v3_result.json"), "w"), ensure_ascii=False, indent=1)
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
