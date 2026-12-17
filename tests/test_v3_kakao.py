#!/usr/bin/env python3
"""서리놀이터 정산서 v3+ — 「카톡 기억 · 나중 등록 소급 반영 · 중복 양자택일」 로컬 검사 (실제 index.html 대상)

?mock=1 (클라우드 접속 0) 로 390×844 모바일에서 확인하고, 320px 도 같이 점검한다.
실제 앱(index.html) 을 대상으로 390×844 모바일에서 확인하고 320/360px 도 같이 점검한다.

실행:
  LD_LIBRARY_PATH=/workspace/.pwlibs/root/usr/lib/x86_64-linux-gnu:/workspace/.pwlibs/root/usr/lib \
  python3 tests/test_v3_kakao.py
"""
import functools
import http.server
import json
import os
import threading

from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SHOTS = os.path.join(HERE, "shots")
LOGS = os.path.join(HERE, "logs")
PORT = 8826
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


SEED = r"""
(function(){
  try { localStorage.clear(); } catch (e) {}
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
    /* 오늘 것은 이른 시각으로 두어 새로 등록한 판매가 맨 위에 오게 */
    localStorage.setItem('seori.entry.v1.' + id, JSON.stringify({
      id: id, no: no, date: date, tiktok: tk, kakao: kk, price: price,
      ts: date + 'T0' + (n % 9) + ':0' + (n % 6) + ':00.000Z', updatedAt: n
    }));
  }

  /* 오늘 + 지난 며칠 판매 — ployploy 는 기존 카톡 ploy.old, 김영희·kanya.n·tawan 은 카톡 없음 */
  ent(1, 'ployploy', 'ploy.old', 8000, 'e01', 0);
  ent(2, 'ชมพู', '서리', 5000, 'e02', 0);
  ent(3, '김영희', '', 10000, 'e03', 0);
  ent(4, 'kanya.n', '', 15000, 'e04', 0);
  ent(5, 'ployploy', 'ploy.old', 10000, 'e05', 2);
  ent(6, 'ชมพู', '서리', 15000, 'e06', 1);
  ent(7, '김영희', '', 20000, 'e07', 4);
  ent(8, 'ployploy', 'ploy.old', 5000, 'e08', 5);
  ent(9, 'tawan', '', 10000, 'e09', 3);
  ent(10, 'ploybkk', 'ploy.bkk', 12000, 'e10', 1);

  function reg(id, tk, kk, ago){
    var date = dayAgo(ago || 0);
    localStorage.setItem('seori.regular.v1.' + id, JSON.stringify({
      id: id, tiktok: tk, kakao: kk, ts: date + 'T09:00:00.000Z', updatedAt: 1
    }));
  }
  /* 직접 넣어 둔 단골 */
  reg('r01', 'namtan_45', '남탄', 6);
  reg('r02', 'mint.m', '', 7);
  reg('r03', 'tawan', '', 8);   /* 카톡은 아직 없는 단골 — 나중 등록 때 단골까지 반영되는지 */

  /* 📒 기존 고객 주소록 — 한 사람 = 한 문서 (+ 기억해 둔 카톡 kakao) */
  function db(name, phone, addr, kakao){
    var id = docId('n:' + name.replace(/\s+/g, '').toLowerCase());
    var o = {
      id: id, name: name, phone: phone, addr: addr,
      ts: dayAgo(9) + 'T09:00:00.000Z', updatedAt: 1
    };
    if (kakao) o.kakao = kakao;
    localStorage.setItem('seori.addrdb.v1.' + id, JSON.stringify(o));
  }
  db('ployploy', '010-2222-3333', '(10110) 경기 김포시 김포한강로 55 102동 903호', 'ploy.old');
  db('ploy.ps', '010-6060-5151', '(22382) 인천 중구 공항로 424', 'ploy.ps');
  db('apple', '010-3958-5061', '(31156) 충남 천안시 동남구 만남로 43', 'apple.k');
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


def fresh(page):
    """다시 불러와 시드 상태로 되돌린다 (?mock=1 · init script 가 localStorage.clear + 시드)"""
    page.goto(URL, wait_until="load")
    page.wait_for_timeout(120)
    unlock(page)


def no_overflow(page, label):
    m = page.evaluate("() => ({sw: document.documentElement.scrollWidth, iw: window.innerWidth})")
    ok(f"가로 넘침 없음 · {label}", m["sw"] <= m["iw"] + 1, m)


def scroll_to_sec3(page, top=150):
    page.evaluate(
        """(top) => {
          const h = document.querySelectorAll('.sec-h h2')[2];
          if (h) window.scrollTo(0, Math.max(0, h.getBoundingClientRect().top + window.scrollY - top));
        }""", top)
    page.wait_for_timeout(200)


def entries(page):
    return page.evaluate(
        """() => { const out = {}; for (let i = 0; i < localStorage.length; i++) {
             const k = localStorage.key(i);
             if (k.startsWith('seori.entry.v1.')) { const o = JSON.parse(localStorage.getItem(k)); out[o.id] = o; }
           } return out; }""")


def regulars(page):
    return page.evaluate(
        """() => { const out = {}; for (let i = 0; i < localStorage.length; i++) {
             const k = localStorage.key(i);
             if (k.startsWith('seori.regular.v1.')) { const o = JSON.parse(localStorage.getItem(k)); out[o.id] = o; }
           } return out; }""")


def addrdb(page):
    return page.evaluate(
        """() => { const out = {}; for (let i = 0; i < localStorage.length; i++) {
             const k = localStorage.key(i);
             if (k.startsWith('seori.addrdb.v1.')) { const o = JSON.parse(localStorage.getItem(k)); out[o.name] = o; }
           } return out; }""")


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

            # ══════════════════════════════════════════════════════════════
            # A. 카톡 칸 자동완성 (고객 카톡 기억 · 양방향) — shot1
            # ══════════════════════════════════════════════════════════════
            scroll_to_sec3(page)
            before = {
                "oneline": page.evaluate("() => { const b = document.querySelector('.oneline').getBoundingClientRect(); return {x:Math.round(b.x),y:Math.round(b.y),w:Math.round(b.width),h:Math.round(b.height)}; }"),
                "btn": page.evaluate("() => { const b = document.querySelector('#btnSubmit').getBoundingClientRect(); return {x:Math.round(b.x),y:Math.round(b.y),w:Math.round(b.width),h:Math.round(b.height)}; }"),
                "h": page.evaluate("() => document.body.scrollHeight"),
            }

            page.click("#inpKakao")
            page.type("#inpKakao", "ploy", delay=70)
            page.wait_for_timeout(320)
            st = page.evaluate("""() => {
              const el = document.querySelector('#acPop');
              const rows = Array.from(el.querySelectorAll('.acr')).map(b => ({
                name: (b.querySelector('.acr-n') || {}).textContent || '',
                tiktok: (b.querySelector('.acr-t') || {}).textContent || '',
                cnt: (b.querySelector('.acr-c') || {}).textContent || '',
                db: !!b.querySelector('.acr-db')
              }));
              const b = el.getBoundingClientRect();
              const inp = document.querySelector('#inpKakao').getBoundingClientRect();
              const arrow = parseFloat(getComputedStyle(el, '::before').left) || 0;
              return {
                open: !el.hidden, cls: el.className, rows: rows,
                box: {x: Math.round(b.x), y: Math.round(b.y), w: Math.round(b.width), h: Math.round(b.height)},
                head: (el.querySelector('.ac-h') || {}).textContent || '',
                arrow: arrow, kx: inp.left - b.left, kw: inp.width
              };
            }""")
            ok("카톡 칸에 'ploy' 치면 카톡 자동완성 목록이 열림", st["open"] and "km" in st["cls"], st)
            ok("후보 3명 — ploy.old(ployploy) · ploy.bkk(ploybkk) · ploy.ps(주소록 0건)",
               [r["name"] for r in st["rows"]] == ["ploy.old", "ploy.bkk", "ploy.ps"], st["rows"])
            ok("1번 줄 — 카톡 이름 + 틱톡 ployploy + 3건 + 📒",
               st["rows"][0]["name"] == "ploy.old" and "ployploy" in st["rows"][0]["tiktok"]
               and st["rows"][0]["cnt"] == "3건" and st["rows"][0]["db"], st["rows"][0])
            ok("주소록에 기억해 둔 카톡(ploy.ps)도 0건 · 📒 로 후보에",
               st["rows"][2]["db"] and st["rows"][2]["cnt"] == "0건" and "ploy.ps" in st["rows"][2]["tiktok"], st["rows"][2])
            ok("머리줄에 카톡 인원 표시", "카톡 3명" in st["head"], st["head"])
            ok("카톡 모드 화살표가 카톡 입력칸 아래를 가리킴",
               st["kx"] + 8 <= st["arrow"] <= st["kx"] + st["kw"] - 8, st)

            after = {
                "oneline": page.evaluate("() => { const b = document.querySelector('.oneline').getBoundingClientRect(); return {x:Math.round(b.x),y:Math.round(b.y),w:Math.round(b.width),h:Math.round(b.height)}; }"),
                "btn": page.evaluate("() => { const b = document.querySelector('#btnSubmit').getBoundingClientRect(); return {x:Math.round(b.x),y:Math.round(b.y),w:Math.round(b.width),h:Math.round(b.height)}; }"),
                "h": page.evaluate("() => document.body.scrollHeight"),
            }
            ok("목록이 떠도 4칸 한 줄 위치 그대로", before["oneline"] == after["oneline"], [before["oneline"], after["oneline"]])
            ok("목록이 떠도 [＋ 등록] 버튼 안 밀림", before["btn"] == after["btn"], [before["btn"], after["btn"]])
            ok("목록이 떠도 페이지 높이 그대로", before["h"] == after["h"], [before["h"], after["h"]])
            ok("목록 폭 = 입력 줄 폭", abs(st["box"]["w"] - after["oneline"]["w"]) <= 1, [st["box"], after["oneline"]])
            ok("목록은 입력 줄 바로 아래", st["box"]["y"] - (after["oneline"]["y"] + after["oneline"]["h"]) <= 12, [st["box"], after["oneline"]])
            ok("목록이 화면 밖으로 안 넘침 (세로)", st["box"]["y"] + st["box"]["h"] <= 844, st["box"])
            no_overflow(page, "카톡 자동완성 열림 390")

            page.screenshot(path=os.path.join(SHOTS, "v3_kakao_shot1_autocomplete_390.png"))
            print("shot shot1_kakao_autocomplete_390.png")

            # 줄을 누르면 카톡 + 틱톡(비어 있으면) 같이 채워지고 가격 칸으로
            page.click('.acr[data-i="0"]')
            page.wait_for_timeout(300)
            fill = page.evaluate("""() => ({
              tt: document.querySelector('#inpTikTok').value,
              kk: document.querySelector('#inpKakao').value,
              focus: document.activeElement ? document.activeElement.id : '',
              closed: document.querySelector('#acPop').hidden,
              today: document.querySelector('#todayCount').textContent
            })""")
            ok("카톡 후보를 누르면 카톡이 채워짐", fill["kk"] == "ploy.old", fill)
            ok("틱톡이 비어 있으면 틱톡도 같이 채워짐", fill["tt"] == "ployploy", fill)
            ok("고르면 가격 칸으로 커서 이동 · 목록 닫힘", fill["focus"] == "inpPrice" and fill["closed"], fill)
            ok("고르기만 하고 등록은 안 됨", fill["today"] == "4건", fill)

            # 틱톡이 이미 적혀 있으면 그대로 두고 카톡만 채운다
            page.fill("#inpTikTok", "")
            page.fill("#inpKakao", "")
            page.click("#inpTikTok")
            page.type("#inpTikTok", "ployploy", delay=30)
            page.keyboard.press("Escape")
            page.click("#inpKakao")
            page.type("#inpKakao", "ploy.b", delay=60)
            page.wait_for_timeout(250)
            kb = page.evaluate("() => Array.from(document.querySelectorAll('#acPop .acr .acr-n')).map(e => e.textContent)")
            ok("카톡 칸에서 'ploy.b' → ploy.bkk 찾음", kb == ["ploy.bkk"], kb)
            page.click('.acr[data-i="0"]')
            page.wait_for_timeout(250)
            f2 = page.evaluate("() => ({tt: document.querySelector('#inpTikTok').value, kk: document.querySelector('#inpKakao').value, focus: document.activeElement.id})")
            ok("틱톡이 이미 있으면 틱톡은 안 덮고 카톡만 채움", f2["tt"] == "ployploy" and f2["kk"] == "ploy.bkk" and f2["focus"] == "inpPrice", f2)

            # 틱톡 칸 자동완성(기존 v3) 그대로 동작
            page.fill("#inpTikTok", "")
            page.fill("#inpKakao", "")
            page.click("#inpTikTok")
            page.type("#inpTikTok", "ployp", delay=60)
            page.wait_for_timeout(250)
            tt = page.evaluate("""() => {
              const el = document.querySelector('#acPop');
              return { open: !el.hidden, km: el.classList.contains('km'),
                       rows: Array.from(el.querySelectorAll('.acr')).map(b => ({ n: (b.querySelector('.acr-n') || {}).textContent || '',
                         k: (b.querySelector('.acr-k') || {}).textContent || '' })) };
            }""")
            ok("틱톡 칸 자동완성 유지 (초록 · 틱톡 후보 + 카톡 뱃지)",
               tt["open"] and not tt["km"] and len(tt["rows"]) == 1 and tt["rows"][0]["n"] == "ployploy" and "ploy.old" in tt["rows"][0]["k"], tt)
            page.keyboard.press("Escape")

            # 주소록에만 있는 기억 카톡
            page.fill("#inpTikTok", "")
            page.fill("#inpKakao", "")
            page.click("#inpKakao")
            page.type("#inpKakao", "apple", delay=50)
            page.wait_for_timeout(250)
            ap = page.evaluate("() => Array.from(document.querySelectorAll('#acPop .acr')).map(b => ({n:(b.querySelector('.acr-n')||{}).textContent, t:(b.querySelector('.acr-t')||{}).textContent, c:(b.querySelector('.acr-c')||{}).textContent, db:!!b.querySelector('.acr-db')}))")
            ok("주소록(apple)에 기억해 둔 카톡도 카톡 자동완성에 뜸",
               len(ap) == 1 and ap[0]["n"] == "apple.k" and "apple" in ap[0]["t"] and ap[0]["db"], ap)
            page.keyboard.press("Escape")
            page.fill("#inpKakao", "")

            # 단골에 기억해 둔 카톡(남탄)도 카톡 자동완성에 뜸
            page.click("#inpKakao")
            page.type("#inpKakao", "남", delay=50)
            page.wait_for_timeout(250)
            nm = page.evaluate("() => Array.from(document.querySelectorAll('#acPop .acr')).map(b => ({n:(b.querySelector('.acr-n')||{}).textContent, t:(b.querySelector('.acr-t')||{}).textContent}))")
            ok("단골(namtan_45)에 기억해 둔 카톡 남탄 도 카톡 자동완성에 뜸",
               len(nm) == 1 and nm[0]["n"] == "남탄" and "namtan_45" in nm[0]["t"], nm)
            page.keyboard.press("Escape")
            page.fill("#inpKakao", "")

            page.click("#inpKakao")
            page.type("#inpKakao", "ploy", delay=50)
            page.wait_for_timeout(250)
            page.keyboard.press("ArrowDown")
            page.wait_for_timeout(100)
            page.keyboard.press("Enter")
            page.wait_for_timeout(250)
            kbe = page.evaluate("() => ({kk: document.querySelector('#inpKakao').value, tt: document.querySelector('#inpTikTok').value, today: document.querySelector('#todayCount').textContent, focus: document.activeElement.id})")
            ok("카톡 칸 ↓·Enter 로 첫 후보 들어감 (등록 아님)", kbe["kk"] == "ploy.old" and kbe["tt"] == "ployploy" and kbe["today"] == "4건", kbe)

            # ══════════════════════════════════════════════════════════════
            # B. 나중 등록 소급 반영 — 판매 입력에서 기존 틱톡에 카톡 채워 등록
            # ══════════════════════════════════════════════════════════════
            fresh(page)
            scroll_to_sec3(page)
            page.click("#inpTikTok")
            page.type("#inpTikTok", "김영희", delay=40)
            page.keyboard.press("Escape")
            page.click("#inpKakao")
            page.type("#inpKakao", "영희짱", delay=40)
            page.keyboard.press("Escape")
            page.click('#priceBtns .price[data-price="5000"]')
            page.click("#btnSubmit")
            page.wait_for_timeout(350)
            msg = page.text_content("#inputMsg")
            ok("기존 틱톡 손님에 새 카톡 등록 → 새 판매 등록됨",
               page.text_content("#todayCount") == "5건" and "등록됐어요" in msg, msg)
            ok("메시지에 기존 내역 반영 표시", "기존 2건 카톡 반영" in msg, msg)
            en = entries(page)
            kim = [e for e in en.values() if e["tiktok"] == "김영희"]
            ok("김영희 기존 내역 2건(e03·e07)까지 카톡 소급 반영",
               len(kim) == 3 and all(e["kakao"] == "영희짱" for e in kim), kim)
            dbs = addrdb(page)
            ok("📒 주소록 문서에도 카톡 기억 · 주소는 그대로",
               dbs["김영희"]["kakao"] == "영희짱" and dbs["김영희"]["phone"] == "010-2345-0001" and "테헤란로" in dbs["김영희"]["addr"], dbs["김영희"])
            sub_e03 = page.evaluate("() => { const r = document.querySelector('#todayList .entry[data-id=\"e03\"] .tc-kk'); return r ? r.textContent.trim() : ''; }")
            ok("오늘 내역 e03 줄에도 카톡 표시 (v4 표 카톡 칸)", sub_e03 == "영희짱", sub_e03)
            chip_e03 = page.evaluate("() => { const b = document.querySelector('#todayList .entry[data-id=\"e03\"] .mini.ed'); return b ? b.className : ''; }")
            ok("오늘 내역 e03 칸의 ✎(수정) 버튼이 살아 있음", "ed" in chip_e03 and "mini" in chip_e03, chip_e03)

            # ══════════════════════════════════════════════════════════════
            # C. 오늘 내역 줄의 '＋카톡' 칩 → 카톡 등록 시트 → 소급 반영
            # ══════════════════════════════════════════════════════════════
            fresh(page)
            scroll_to_sec3(page)
            chips = page.evaluate("""() => ({
              e01: !!document.querySelector('#todayList .entry[data-id="e01"] .mini.ed'),
              e03: !!document.querySelector('#todayList .entry[data-id="e03"] .mini.ed:not([disabled])'),
              e03kk: (document.querySelector('#todayList .entry[data-id="e03"] .tc-kk') || {}).textContent || ''
            })""")
            ok("오늘 내역 — 카톡 있는 줄·없는 줄 모두 ✎ 버튼(없으면 등록 시트로)", chips["e01"] and chips["e03"] and chips["e03kk"].strip() == "-", chips)
            page.click('#todayList .entry[data-id="e03"] .mini.ed')
            page.wait_for_timeout(250)
            ks = page.evaluate("""() => ({
              open: !document.querySelector('#kkSheet').hidden,
              title: document.querySelector('#kkTitle').textContent,
              who: document.querySelector('#kkWho').textContent,
              val: document.querySelector('#kkInput').value
            })""")
            ok("＋카톡 칩 → 카톡 등록 시트 열림 (틱톡 · 기존 내역 2건 표시)",
               ks["open"] and "등록" in ks["title"] and "김영희" in ks["who"] and "2건" in ks["who"] and ks["val"] == "", ks)
            page.type("#kkInput", "younghee", delay=30)
            page.wait_for_timeout(150)
            page.click("#kkSave")
            page.wait_for_timeout(350)
            ok("시트에서 등록하면 시트 닫히고 메시지", page.evaluate("() => document.querySelector('#kkSheet').hidden") and "younghee" in page.text_content("#inputMsg"), page.text_content("#inputMsg"))
            en = entries(page)
            ok("시트에서 나중 등록 → 기존 내역 2건 + 새로 반영",
               all(en[i]["kakao"] == "younghee" for i in ["e03", "e07"]), [en["e03"], en["e07"]])
            ok("고객 카톡 기억 — 주소록 문서 김영희에도 younghee",
               addrdb(page)["김영희"]["kakao"] == "younghee", addrdb(page)["김영희"])

            # ══════════════════════════════════════════════════════════════
            # D. 고객분류표 고객 카드 — 카톡 등록/수정 칩
            # ══════════════════════════════════════════════════════════════
            fresh(page)
            page.click('.tabbar .tb[data-tab="customers"]')
            page.wait_for_timeout(350)
            cardinfo = page.evaluate("""() => {
              const out = {};
              document.querySelectorAll('#custList .cust').forEach(c => {
                const name = (c.querySelector('.cust-name') || {}).textContent || '';
                const kbtn = c.querySelector('.kbtn');
                out[name] = kbtn ? { cls: kbtn.className, txt: kbtn.textContent } : null;
              });
              return out;
            }""")
            ok("고객 카드 — 카톡 있는 손님은 '✎ 카톡 수정' 칩",
               cardinfo.get("ployploy") and "ed" in cardinfo["ployploy"]["cls"] and "수정" in cardinfo["ployploy"]["txt"], cardinfo.get("ployploy"))
            ok("고객 카드 — 카톡 없는 손님(김영희)은 '＋ 카톡 등록' 칩",
               cardinfo.get("김영희") and "add" in cardinfo["김영희"]["cls"] and "등록" in cardinfo["김영희"]["txt"], cardinfo.get("김영희"))
            # 카드에서도 등록 시트가 열린다
            page.evaluate("""() => {
              const cards = Array.from(document.querySelectorAll('#custList .cust'));
              const c = cards.find(x => (x.querySelector('.cust-name') || {}).textContent === 'tawan');
              if (c) c.scrollIntoView({block: 'center'});
            }""")
            page.wait_for_timeout(200)
            page.evaluate("""() => {
              const cards = Array.from(document.querySelectorAll('#custList .cust'));
              const c = cards.find(x => (x.querySelector('.cust-name') || {}).textContent === 'tawan');
              c.querySelector('.kbtn').click();
            }""")
            page.wait_for_timeout(250)
            ks2 = page.evaluate("() => ({open: !document.querySelector('#kkSheet').hidden, who: document.querySelector('#kkWho').textContent})")
            ok("고객 카드 '＋ 카톡 등록' → 시트 열림 (tawan)", ks2["open"] and "tawan" in ks2["who"], ks2)
            # 시트 안 카톡 자동완성 (기억한 카톡)
            page.type("#kkInput", "ploy", delay=50)
            page.wait_for_timeout(300)
            kpop = page.evaluate("""() => {
              const el = document.querySelector('#kkPop');
              return { open: !el.hidden, rows: Array.from(el.querySelectorAll('.acr .acr-n')).map(e => e.textContent),
                       box: (() => { const b = el.getBoundingClientRect(); return {x: Math.round(b.x), y: Math.round(b.y), w: Math.round(b.width), h: Math.round(b.height)}; })() };
            }""")
            ok("카톡 수정 시트 안에서도 기억한 카톡 자동완성", kpop["open"] and "ploy.old" in kpop["rows"], kpop)
            page.screenshot(path=os.path.join(SHOTS, "v3_kakao_shot5_sheet_390.png"))
            print("shot shot5_kakao_sheet_390.png")
            page.click('#kkPop .acr[data-i="0"]')
            page.wait_for_timeout(200)
            ok("시트 자동완성 고르면 입력칸에 카톡이 들어감", page.input_value("#kkInput") == "ploy.old", page.input_value("#kkInput"))
            # 시트에서 tawan 님 카톡을 새로 등록 — 기존 내역 + 단골까지 소급 반영
            page.fill("#kkInput", "tawan.k")
            page.click("#kkSave")
            page.wait_for_timeout(350)
            en = entries(page)
            rg = regulars(page)
            ok("고객 카드에서 카톡 등록 → 기존 내역(e09) + 단골(r03) 까지 소급 반영",
               en["e09"]["kakao"] == "tawan.k" and rg["r03"]["kakao"] == "tawan.k", [en["e09"], rg["r03"]])
            card_t = page.evaluate("""() => {
              const cs = Array.from(document.querySelectorAll('#custList .cust'));
              const c = cs.find(x => (x.querySelector('.cust-name') || {}).textContent === 'tawan');
              return c ? { kak: (c.querySelector('.tag.kak') || {}).textContent || '', kbtn: (c.querySelector('.kbtn') || {}).className || '' } : null;
            }""")
            ok("고객 카드에 카톡 tawan.k 태그가 바로 붙고 ✎ 수정 칩으로 바뀜",
               card_t and card_t["kak"] == "카톡 tawan.k" and "ed" in card_t["kbtn"], card_t)
            ok("고객 카드 메시지에 반영 표시", "tawan.k" in page.text_content("#custMsg"), page.text_content("#custMsg"))
            ok("저장하면 시트는 닫힘", page.evaluate("() => document.querySelector('#kkSheet').hidden"), "")
            page.wait_for_timeout(200)

            # ══════════════════════════════════════════════════════════════
            # E. 중복 양자택일 — 같은 틱톡에 카톡 2개 (shot2 → shot3 → shot4)
            # ══════════════════════════════════════════════════════════════
            fresh(page)
            scroll_to_sec3(page)
            page.click("#inpTikTok")
            page.type("#inpTikTok", "ployploy", delay=30)
            page.keyboard.press("Escape")
            page.click("#inpKakao")
            page.type("#inpKakao", "ploy.new", delay=30)
            page.keyboard.press("Escape")
            page.fill("#inpPrice", "8000")   # v6: 기본 가격 버튼에서 8,000 이 빠져 직접 입력
            page.click("#btnSubmit")
            page.wait_for_timeout(350)
            dup = page.evaluate("""() => {
              const s = document.querySelector('#dupSheet');
              const b = s.querySelector('.sheet').getBoundingClientRect();
              return {
                open: !s.hidden,
                title: document.querySelector('#dupTitle').textContent,
                sub: document.querySelector('#dupSub').textContent,
                aTag: document.querySelector('#dupATag').textContent, aK: document.querySelector('#dupAK').textContent,
                aD: document.querySelector('#dupAD').textContent, aGo: document.querySelector('#dupAGo').textContent,
                bTag: document.querySelector('#dupBTag').textContent, bK: document.querySelector('#dupBK').textContent,
                bD: document.querySelector('#dupBD').textContent, bGo: document.querySelector('#dupBGo').textContent,
                box: {x: Math.round(b.x), y: Math.round(b.y), w: Math.round(b.width), h: Math.round(b.height)}
              };
            }""")
            ok("틱톡 ployploy + 새 카톡 ploy.new → 양자택일 시트가 뜸", dup["open"], dup)
            ok("제목 'ployploy 님 카톡이 2개예요'", dup["title"] == "ployploy 님 카톡이 2개예요", dup["title"])
            ok("기존 버튼 — 기존 · ploy.old · 3건 · '이대로 유지'",
               dup["aTag"] == "기존" and dup["aK"] == "ploy.old" and "3건" in dup["aD"] and dup["aGo"] == "이대로 유지", dup)
            ok("새로 버튼 — 새로 · ploy.new · '이걸로 통일'",
               dup["bTag"] == "새로" and dup["bK"] == "ploy.new" and dup["bGo"] == "이걸로 통일", dup)
            ok("고르기 전엔 아무것도 안 바뀜 (오늘 4건 · 기존 3건 ploy.old)",
               page.text_content("#todayCount") == "4건" and all(entries(page)[i]["kakao"] == "ploy.old" for i in ["e01", "e05", "e08"]), entries(page)["e01"])
            ok("시트가 화면 안에 들어옴 · 가로 넘침 없음",
               dup["box"]["x"] >= 0 and dup["box"]["w"] <= 390 and page.evaluate("() => document.documentElement.scrollWidth <= window.innerWidth + 1"), dup["box"])
            # 옵션 두 버튼이 나란히 같은 크기
            dims = page.evaluate("""() => { const a = document.querySelector('#dupA').getBoundingClientRect(), b = document.querySelector('#dupB').getBoundingClientRect(); return [{w: Math.round(a.width), h: Math.round(a.height), y: Math.round(a.y)}, {w: Math.round(b.width), h: Math.round(b.height), y: Math.round(b.y)}]; }""")
            ok("양자택일 큰 버튼 2개가 나란히 (같은 크기 · 같은 높이)",
               abs(dims[0]["w"] - dims[1]["w"]) <= 1 and dims[0]["y"] == dims[1]["y"] and dims[0]["w"] >= 150, dims)
            page.screenshot(path=os.path.join(SHOTS, "v3_kakao_shot2_dup_choice_390.png"))
            print("shot shot2_dup_choice_390.png")

            # '새로: ploy.new 로 통일' 선택
            page.click("#dupB")
            page.wait_for_timeout(400)
            en = entries(page)
            ply = [e for e in en.values() if e["tiktok"] == "ployploy"]
            ok("선택 후 시트 닫힘 · 새 판매 등록됨 (오늘 5건)",
               page.evaluate("() => document.querySelector('#dupSheet').hidden") and page.text_content("#todayCount") == "5건", page.text_content("#todayCount"))
            ok("ployploy 기존 내역(e01·e05·e08) 전부 ploy.new 로 통일",
               all(en[i]["kakao"] == "ploy.new" for i in ["e01", "e05", "e08"]) and len(ply) == 4, [(e["id"], e["kakao"]) for e in ply])
            ok("새로 등록한 판매도 ploy.new", len(ply) == 4 and all(e["kakao"] == "ploy.new" for e in ply), [(e["id"], e["kakao"]) for e in ply])
            ok("📒 주소록 ployploy 문서도 ploy.new 로 갱신 · 주소는 유지",
               addrdb(page)["ployploy"]["kakao"] == "ploy.new" and "김포" in addrdb(page)["ployploy"]["addr"], addrdb(page)["ployploy"])
            ok("등록 메시지에 통일 표시", "ploy.new" in page.text_content("#inputMsg") and "통일" in page.text_content("#inputMsg"), page.text_content("#inputMsg"))
            # 고른 적 없는 다른 손님 카톡은 그대로
            ok("다른 손님(ploybkk) 카톡은 그대로", en["e10"]["kakao"] == "ploy.bkk", en["e10"])

            # shot3 — 오늘 등록 내역에 반영된 화면
            page.evaluate("""() => {
              const h = document.querySelectorAll('.sec-h h2');
              const t = Array.from(h).find(x => x.textContent.indexOf('오늘 등록 내역') >= 0);
              if (t) window.scrollTo(0, Math.max(0, t.getBoundingClientRect().top + window.scrollY - 140));
            }""")
            page.wait_for_timeout(250)
            rows = page.evaluate("""() => Array.from(document.querySelectorAll('#todayList .entry')).map(r => ({
              id: r.getAttribute('data-id'), names: (r.querySelector('.tc-tt') || {}).textContent || '',
              sub: (r.querySelector('.tc-kk') || {}).textContent || ''
            }))""")
            new_rows = [r for r in rows if r["sub"].strip() == "ploy.new"]
            ok("오늘 내역에 ployploy 줄 2개(기존 e01 + 새 판매) 모두 카톡 ploy.new",
               len(new_rows) == 2 and any(r["id"] == "e01" for r in new_rows), rows)
            fit = page.evaluate("""() => Array.from(document.querySelectorAll('#todayList .tc-kk')).map(e => ({t: e.textContent, cut: e.scrollWidth > e.clientWidth + 1}))
              .filter(x => !x.cut && x.t.indexOf('ploy.new') >= 0).length""")
            ok("오늘 내역에서 카톡 ploy.new 가 잘리지 않고 다 보임", fit == 2, fit)
            no_overflow(page, "카톡 통일 후 오늘 내역 390")
            page.screenshot(path=os.path.join(SHOTS, "v3_kakao_shot3_updated_list_390.png"))
            print("shot shot3_updated_list_390.png")

            # shot4 — 고객분류표에도 반영
            page.click('.tabbar .tb[data-tab="customers"]')
            page.wait_for_timeout(400)
            card = page.evaluate("""() => {
              const out = {};
              document.querySelectorAll('#custList .cust').forEach(c => {
                const n = (c.querySelector('.cust-name') || {}).textContent || '';
                out[n] = Array.from(c.querySelectorAll('.tag')).map(t => t.textContent).join(' | ');
              });
              return out;
            }""")
            ok("고객분류표 ployploy 카드 태그가 '틱톡 ployploy | 카톡 ploy.new'",
               card.get("ployploy") == "틱톡 ployploy | 카톡 ploy.new", card.get("ployploy"))
            ok("고객 카드 어디에도 옛 카톡 ploy.old 가 남지 않음",
               not any("ploy.old" in (v or "") for v in card.values()) and not any("ploy.old" in (e.get("kakao") or "") for e in entries(page).values()), "")
            page.evaluate("""() => {
              const cards = Array.from(document.querySelectorAll('#custList .cust'));
              const c = cards.find(x => (x.querySelector('.cust-name') || {}).textContent === 'ployploy');
              if (c) window.scrollTo(0, Math.max(0, c.getBoundingClientRect().top + window.scrollY - 150));
            }""")
            page.wait_for_timeout(250)
            no_overflow(page, "고객분류표 카톡 반영 390")
            page.screenshot(path=os.path.join(SHOTS, "v3_kakao_shot4_customers_updated_390.png"))
            print("shot shot4_customers_updated_390.png")

            # ══════════════════════════════════════════════════════════════
            # F. 양자택일 — 취소 / 기존 유지 / 시트에서 수정
            # ══════════════════════════════════════════════════════════════
            # F1. 취소하면 아무 변화 없음
            fresh(page)
            scroll_to_sec3(page)
            page.click("#inpTikTok"); page.type("#inpTikTok", "ployploy", delay=20); page.keyboard.press("Escape")
            page.click("#inpKakao"); page.type("#inpKakao", "ploy.new", delay=20); page.keyboard.press("Escape")
            page.fill("#inpPrice", "8000")   # v6: 기본 가격 버튼에서 8,000 이 빠져 직접 입력
            page.click("#btnSubmit"); page.wait_for_timeout(300)
            page.click("#dupCancel"); page.wait_for_timeout(250)
            ok("양자택일 취소 → 시트 닫히고 아무것도 안 바뀜 (오늘 4건 · 입력칸 유지)",
               page.evaluate("() => document.querySelector('#dupSheet').hidden") and page.text_content("#todayCount") == "4건"
               and page.input_value("#inpTikTok") == "ployploy" and page.input_value("#inpKakao") == "ploy.new"
               and all(entries(page)[i]["kakao"] == "ploy.old" for i in ["e01", "e05", "e08"]), "")

            # F2. 기존 유지 → 새 판매도 기존 카톡으로
            page.click("#btnSubmit"); page.wait_for_timeout(300)
            page.click("#dupA"); page.wait_for_timeout(350)
            en = entries(page)
            ply = [e for e in en.values() if e["tiktok"] == "ployploy"]
            ok("'기존 유지' 고르면 새 판매도 ploy.old 로 등록 · 기존 내역 그대로",
               page.text_content("#todayCount") == "5건" and len(ply) == 4 and all(e["kakao"] == "ploy.old" for e in ply), [(e["id"], e["kakao"]) for e in ply])

            # F3. 오늘 내역 ✎ 칩 → 시트에서 새 카톡 → 중복 시트 → 취소하면 시트로 돌아옴 → 새로 통일
            fresh(page)
            scroll_to_sec3(page)
            page.click('#todayList .entry[data-id="e01"] .mini.ed')
            page.wait_for_timeout(250)
            ok("✎ 칩 → 수정 시트에 기존 카톡 ploy.old 가 채워져 있음",
               page.input_value("#kkInput") == "ploy.old" and "수정" in page.text_content("#kkTitle"), page.input_value("#kkInput"))
            page.fill("#kkInput", "ploy.next")
            page.click("#kkSave"); page.wait_for_timeout(300)
            ok("수정 시트에서 다른 카톡 저장 → 양자택일 시트 뜸 (기존 ploy.old vs 새 ploy.next)",
               page.evaluate("() => !document.querySelector('#dupSheet').hidden") and page.text_content("#dupAK") == "ploy.old" and page.text_content("#dupBK") == "ploy.next", "")
            page.click("#dupCancel"); page.wait_for_timeout(200)
            ok("양자택일 취소 → 수정 시트로 돌아오고 입력값 유지",
               page.evaluate("() => document.querySelector('#dupSheet').hidden && !document.querySelector('#kkSheet').hidden") and page.input_value("#kkInput") == "ploy.next", page.input_value("#kkInput"))
            page.click("#kkSave"); page.wait_for_timeout(300)
            page.click("#dupB"); page.wait_for_timeout(350)
            en = entries(page)
            ok("시트에서 '새로 통일' → 기존 내역 3건 + 새 등록 없이 ploy.next 로 통일",
               all(en[i]["kakao"] == "ploy.next" for i in ["e01", "e05", "e08"]) and page.text_content("#todayCount") == "4건", [(i, en[i]["kakao"]) for i in ["e01", "e05", "e08"]])

            # ══════════════════════════════════════════════════════════════
            # G. 같은 카톡이 다른 틱톡과 겹침 (cross)
            # ══════════════════════════════════════════════════════════════
            # G1. '다른 손님이에요' → 기존 ploybkk 유지, 새 판매는 카톡 없이
            fresh(page)
            scroll_to_sec3(page)
            page.click("#inpTikTok"); page.type("#inpTikTok", "새손님", delay=20); page.keyboard.press("Escape")
            page.click("#inpKakao"); page.type("#inpKakao", "ploy.bkk", delay=20); page.keyboard.press("Escape")
            page.click('#priceBtns .price[data-price="5000"]')
            page.click("#btnSubmit"); page.wait_for_timeout(300)
            cx = page.evaluate("""() => ({
              open: !document.querySelector('#dupSheet').hidden,
              title: document.querySelector('#dupTitle').textContent,
              aTag: document.querySelector('#dupATag').textContent, aK: document.querySelector('#dupAK').textContent, aGo: document.querySelector('#dupAGo').textContent,
              bTag: document.querySelector('#dupBTag').textContent, bK: document.querySelector('#dupBK').textContent, bGo: document.querySelector('#dupBGo').textContent
            })""")
            ok("같은 카톡이 다른 틱톡(ploybkk)과 겹치면 양자택일 시트",
               cx["open"] and "ploy.bkk" in cx["title"] and "ploybkk" in cx["title"], cx)
            ok("기존 버튼 — ploybkk · '다른 손님이에요' · 새로 버튼 — 새손님 · '한 손님으로 합치기'",
               cx["aK"] == "ploybkk" and cx["aGo"] == "다른 손님이에요" and cx["bK"] == "새손님" and cx["bGo"] == "한 손님으로 합치기" and cx["bTag"] == "같은 손님", cx)
            page.click("#dupA"); page.wait_for_timeout(350)
            en = entries(page)
            newE = [e for e in en.values() if e["tiktok"] == "새손님"]
            ok("'다른 손님이에요' → 새 판매는 카톡 없이 등록 · ploybkk 내역은 그대로",
               len(newE) == 1 and newE[0]["kakao"] == "" and en["e10"]["tiktok"] == "ploybkk" and en["e10"]["kakao"] == "ploy.bkk", [(e["tiktok"], e["kakao"]) for e in en.values()])

            # G2. '한 손님으로 합치기' → 틱톡 이름을 ploybkk 로 합침
            fresh(page)
            scroll_to_sec3(page)
            page.click("#inpTikTok"); page.type("#inpTikTok", "새손님", delay=20); page.keyboard.press("Escape")
            page.click("#inpKakao"); page.type("#inpKakao", "ploy.bkk", delay=20); page.keyboard.press("Escape")
            page.click('#priceBtns .price[data-price="5000"]')
            page.click("#btnSubmit"); page.wait_for_timeout(300)
            page.click("#dupB"); page.wait_for_timeout(350)
            en = entries(page)
            ok("'한 손님으로 합치기' → 새 판매를 ploybkk 로 합침 (새손님 흔적 없음)",
               not any(e["tiktok"] == "새손님" for e in en.values()) and len([e for e in en.values() if e["tiktok"] == "ploybkk"]) == 2
               and all(e["kakao"] == "ploy.bkk" for e in en.values() if e["tiktok"] == "ploybkk"), [(e["tiktok"], e["kakao"]) for e in en.values() if e["id"] != "e01"])
            ok("합친 뒤 오늘 내역에도 ploybkk 카톡 표시", "ploy.bkk" in page.text_content("#todayList"), page.text_content("#todayList")[:200])

            # ══════════════════════════════════════════════════════════════
            # H. 고객 카톡 기억 — 비어 있는 칸 자동 채움 (제출할 때)
            # ══════════════════════════════════════════════════════════════
            fresh(page)
            scroll_to_sec3(page)
            page.click("#inpTikTok"); page.type("#inpTikTok", "ployploy", delay=20); page.keyboard.press("Escape")
            page.click('#priceBtns .price[data-price="5000"]')
            page.click("#btnSubmit"); page.wait_for_timeout(350)
            en = entries(page)
            newE = [e for e in en.values() if e["id"] not in ("e01", "e02", "e03", "e04", "e05", "e06", "e07", "e08", "e09", "e10")]
            ok("틱톡만 치고 카톡을 비워도 기억해 둔 ploy.old 로 등록",
               len(newE) == 1 and newE[0]["tiktok"] == "ployploy" and newE[0]["kakao"] == "ploy.old", newE)

            fresh(page)
            scroll_to_sec3(page)
            page.click("#inpKakao"); page.type("#inpKakao", "서리", delay=20); page.keyboard.press("Escape")
            page.click('#priceBtns .price[data-price="5000"]')
            page.click("#btnSubmit"); page.wait_for_timeout(350)
            en = entries(page)
            newE = [e for e in en.values() if e["id"] not in ("e01", "e02", "e03", "e04", "e05", "e06", "e07", "e08", "e09", "e10")]
            ok("카톡만 치고 틱톡을 비워도 기억해 둔 ชมพู 로 등록",
               len(newE) == 1 and newE[0]["tiktok"] == "ชมพู" and newE[0]["kakao"] == "서리", newE)

            # ══════════════════════════════════════════════════════════════
            # I. 320px 확인
            # ══════════════════════════════════════════════════════════════
            page.set_viewport_size({"width": 320, "height": 720})
            fresh(page)
            scroll_to_sec3(page, 110)
            page.click("#inpKakao")
            page.type("#inpKakao", "ploy", delay=50)
            page.wait_for_timeout(300)
            no_overflow(page, "카톡 자동완성 320")
            clip = page.evaluate("""() => {
              const bad = [];
              document.querySelectorAll('#acPop .acr, #acPop .acr-n, #acPop .acr-t, .acr-k, .oneline .in, #todayList .entry').forEach(el => {
                if (el.scrollWidth > el.clientWidth + 1) bad.push((el.className || '') + ':' + (el.textContent || '').slice(0, 14));
              });
              return bad;
            }""")
            ok("320 — 카톡 자동완성 · 오늘 내역 줄 잘림 없음", not clip, clip[:6])
            compact = page.evaluate("""() => Array.from(document.querySelectorAll('#todayList .entry')).every(e => {
                const nm = e.querySelector('.tc-tt'), sb = e.querySelector('.tc-kk'), k = e.querySelector('.tc-mg .mini.ed');
                return k && getComputedStyle(k).display !== 'none' && nm.scrollWidth <= nm.clientWidth + 1 && sb.scrollWidth <= sb.clientWidth + 1;
              })""")
            ok("320 — 오늘 내역 줄에 ✎·✕ 버튼이 보이고 이름·카톡이 잘리지 않음 (v4 표)", compact, compact)
            page.screenshot(path=os.path.join(SHOTS, "v3_kakao_check_ac_320.png"))

            page.keyboard.press("Escape")
            page.fill("#inpKakao", "")
            page.click("#inpTikTok"); page.type("#inpTikTok", "ployploy", delay=20); page.keyboard.press("Escape")
            page.click("#inpKakao"); page.type("#inpKakao", "ploy.new", delay=20); page.keyboard.press("Escape")
            page.fill("#inpPrice", "8000")   # v6: 기본 가격 버튼에서 8,000 이 빠져 직접 입력
            page.click("#btnSubmit"); page.wait_for_timeout(350)
            no_overflow(page, "양자택일 시트 320")
            clip2 = page.evaluate("""() => {
              const bad = [];
              document.querySelectorAll('#dupSheet .dup-tt h2, #dupSheet .dup-k, #dupSheet .dup-d, #dupSheet .dup-go, #dupSheet .dup-tag').forEach(el => {
                if (el.scrollWidth > el.clientWidth + 1) bad.push((el.id || el.className) + ':' + (el.textContent || '').slice(0, 16));
              });
              return bad;
            }""")
            ok("320 — 양자택일 시트 글자 잘림 없음", not clip2, clip2[:6])
            page.screenshot(path=os.path.join(SHOTS, "v3_kakao_check_dup_320.png"))

            # 고객 카드 320 — 새 칩 때문에 넘치지 않는지
            page.click("#dupCancel"); page.wait_for_timeout(200)
            page.click('.tabbar .tb[data-tab="customers"]'); page.wait_for_timeout(350)
            no_overflow(page, "고객분류표 320")
            clip3 = page.evaluate("""() => {
              const bad = [];
              document.querySelectorAll('#custList .cust, #custList .cust-tags, #custList .kbtn, #custList .tag').forEach(el => {
                if (el.scrollWidth > el.clientWidth + 1) bad.push((el.className || '') + ':' + (el.textContent || '').slice(0, 14));
              });
              return bad;
            }""")
            ok("320 — 고객 카드 칩 잘림 없음", not clip3, clip3[:6])

            # 360 — 칩이 보이면서도 이름·카톡이 안 잘리는지
            page.set_viewport_size({"width": 360, "height": 800})
            fresh(page)
            r360 = page.evaluate("""() => Array.from(document.querySelectorAll('#todayList .entry')).map(e => {
                const nm = e.querySelector('.tc-tt'), sb = e.querySelector('.tc-kk'), k = e.querySelector('.tc-mg .mini.ed');
                return { id: e.getAttribute('data-id'), chip: k ? getComputedStyle(k).display : 'none',
                         nameCut: nm.scrollWidth > nm.clientWidth + 1, subCut: sb.scrollWidth > sb.clientWidth + 1 };
              })""")
            ok("360 — 오늘 내역 줄 버튼 보이고 이름·카톡 잘림 없음",
               len(r360) == 4 and all(x["chip"] != "none" and not x["nameCut"] and not x["subCut"] for x in r360), r360)

            real = [e for e in errs if "favicon" not in e]
            ok("콘솔 오류 0", not real, real[:5])

            json.dump({"results": results}, open(os.path.join(LOGS, "v3_kakao_result.json"), "w"), ensure_ascii=False, indent=1)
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
