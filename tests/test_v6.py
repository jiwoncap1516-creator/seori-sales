#!/usr/bin/env python3
"""서리놀이터 정산서 v6 — 작은 제어 버튼 3종 통합 검사 (실제 index.html · ?mock=1)

지원님 요청 #21530 —
  ① 1번 판매 입력 위쪽 / 오늘 내역 : 아주 작은 `💾 저장·초기화` + `↩️ 복구`
       오늘 내역을 마감 매출 스냅샷으로 저장한 뒤 오늘 등록 내역만 비운다.
       regulars · addrdb 의 틱톡↔카톡 기억은 절대 지우지 않는다.
  ② 1번 단골 섹션 제목 줄 : 아주 작은 `✏️ 수정` · `초기화` · `복구`
       수정 → 칩 이름·카톡을 그 자리에서 고쳐 저장 (판매 내역·단골에도 반영)
       초기화 → 단골(regulars)만 백업 뒤 비움 (addrDB 주소록 기억은 유지) · 복구 → 즉시 되살림
  ③ 자주 쓰는 가격 : 기본 6개 3열×2줄 (5,000 ~ 30,000) · `✏️`·`저장`
       엑셀치듯 5,500 · 8,000 처럼 직접 고쳐 저장 → 기기(seori.prices.v1) + config/prices
  + 390 · 320 가로 넘침 0 · 콘솔 오류 0

`?mock=1` (클라우드 접속 0). 실행:
  LD_LIBRARY_PATH=/workspace/.pwlibs/root/usr/lib/x86_64-linux-gnu:/workspace/.pwlibs/root/usr/lib \
    python3 tests/test_v6.py
"""
import http.server
import json
import os
import re as _rx
import threading

from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHOTS = os.path.join(ROOT, "tests", "shots")
LOGS = os.path.join(ROOT, "tests", "logs")
PREVIEW = os.path.join(ROOT, "_test", "v6_mini_controls_preview")
PORT = 8833
BASE = f"http://127.0.0.1:{PORT}"
URL = BASE + "/index.html?mock=1"
results = []

DEFAULT_PRICES = ["5000", "10000", "15000", "20000", "25000", "30000"]
DEFAULT_LABELS = ["5,000", "10,000", "15,000", "20,000", "25,000", "30,000"]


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


# v5 와 같은 씨앗 — 오늘 판매 6건(손님 4명 · 합계 57,000원) + 단골 6명 + 📒 주소록 4명(+왕자)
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


def entry_rows(page):
    return page.evaluate("""() => Array.from(document.querySelectorAll('#todayList .entry')).map(r => ({
        id: r.getAttribute('data-id'),
        no: (r.querySelector('.tc-no') || {}).textContent || '',
        tt: (r.querySelector('.tc-tt') || {}).textContent || '',
        kk: (r.querySelector('.tc-kk') || {}).textContent || '',
        pr: (r.querySelector('.tc-pr') || {}).textContent || ''
    }))""")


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
            # A. 작은 제어 버튼 자리 · 크기 (390 · 기본 화면)
            # ══════════════════════════════════════════════════════════════
            page.screenshot(path=os.path.join(PREVIEW, "shot1_default_390.png"))

            g = page.evaluate("""() => {
              const r = (s) => { const el = document.querySelector(s); if (!el) return null;
                const b = el.getBoundingClientRect();
                return {x: Math.round(b.x), y: Math.round(b.y), w: Math.round(b.width), h: Math.round(b.height),
                        right: Math.round(b.right), bottom: Math.round(b.bottom)}; };
              return {
                closeSave: r('#btnCloseSave'), closeRestore: r('#btnCloseRestore'),
                regEdit: r('#btnRegEdit'), regReset: r('#btnRegReset'),
                regAdd: r('#btnAddReg'), foldReg: r('#btnFoldReg'), regH: r('#secReg .sec-h'),
                regTitle: r('#secReg .sec-h h2'),
                priceEdit: r('#btnPriceEdit'), priceSave: r('#btnPriceSave'), foldPrice: r('#btnFoldPrice'),
                priceH: r('#secPrice .sec-h'), hint: r('#secPrice .hint'),
                oneline: r('#tab-input .oneline'), label: r('#tab-input .oneline .ofl'),
                minibar: r('#closeBar'),
                appRight: Math.round(document.querySelector('.app').getBoundingClientRect().right) - 14
              };
            }""")
            for k in ("closeSave", "closeRestore", "regEdit", "regReset", "priceEdit", "priceSave"):
                ok(f"v6 버튼 있다 · #{k}", g[k] is not None, g[k])
            ok("v8 — 단골 줄에 복구 버튼이 없다 (#btnRegRestore)",
               page.evaluate("() => !document.querySelector('#btnRegRestore')"), "")
            ok("v6 작은 버튼 모두 높이 22~30px (아주 작게)",
               all(g[k]["h"] <= 30 and g[k]["h"] >= 20 for k in
                   ("closeSave", "closeRestore", "regEdit", "regReset",
                    "priceEdit", "priceSave", "regAdd", "foldReg", "foldPrice")),
               {k: g[k]["h"] for k in ("closeSave", "closeRestore", "regEdit", "regReset",
                                        "priceEdit", "priceSave")})
            ok("제목 줄 높이 그대로 얇다 (단골·가격 ≤ 34px)",
               g["regH"]["h"] <= 34 and g["priceH"]["h"] <= 34, (g["regH"], g["priceH"]))
            ok("단골 제목 줄 새 버튼 2개가 한 줄에 나란히 (접기와 y 차이 ≤ 2)",
               all(abs(g[k]["y"] - g["foldReg"]["y"]) <= 2 for k in ("regEdit", "regReset")),
               (g["regEdit"], g["regReset"], g["foldReg"]))
            ok("단골 제목 줄 버튼이 겹치지 않고 오른쪽 끝 정렬 (＋ 단골 → 수정 → 초기화 → ⌃)",
               g["regAdd"]["right"] <= g["regEdit"]["x"] + 1 and g["regEdit"]["right"] <= g["regReset"]["x"] + 1
               and g["regReset"]["right"] <= g["foldReg"]["x"] + 1
               and g["foldReg"]["right"] >= g["regH"]["right"] - 4, g)
            ok("가격 제목 줄 ✏️·저장이 접기 옆 한 줄, 오른쪽 끝 정렬",
               abs(g["priceEdit"]["y"] - g["foldPrice"]["y"]) <= 2
               and g["priceEdit"]["right"] <= g["priceSave"]["x"] + 1
               and g["priceSave"]["right"] <= g["foldPrice"]["x"] + 1
               and g["foldPrice"]["right"] >= g["priceH"]["right"] - 4, g)
            ok("가격 제목 줄 안내문·버튼이 겹치지 않는다 (hint right ≤ ✏️ x)",
               g["hint"]["right"] <= g["priceEdit"]["x"] + 1, (g["hint"], g["priceEdit"]))
            ok("💾 저장·초기화 · ↩️ 복구 가 판매 입력(틱톡·카톡·금액) 바로 위 오른쪽",
               g["closeSave"]["x"] > g["oneline"]["x"] + 30
               and g["closeRestore"]["right"] <= g["appRight"] + 2
               and g["closeRestore"]["right"] >= g["appRight"] - 4
               and g["closeSave"]["bottom"] <= g["label"]["y"] + 1,
               (g["closeSave"], g["closeRestore"], g["label"], g["appRight"]))
            ok("저장·초기화 는 오늘 내역이 있을 때 활성, 복구는 마감 저장 전엔 비활성",
               not page.is_disabled("#btnCloseSave") and page.is_disabled("#btnCloseRestore"), "")
            ok("가격 저장은 평소 비활성 (✏️ 편집 때만 살아난다)",
               page.is_disabled("#btnPriceSave")
               and page.get_attribute("#btnPriceEdit", "aria-pressed") == "false", "")
            no_overflow(page, "1번 탭 390 기본")

            # ══════════════════════════════════════════════════════════════
            # B. 자주 쓰는 가격 — 기본 6개 3열 × 2줄
            # ══════════════════════════════════════════════════════════════
            pr = page.evaluate("""() => Array.from(document.querySelectorAll('#priceBtns .price')).map(e => {
              const b = e.getBoundingClientRect();
              return {t: e.textContent.trim(), dp: e.getAttribute('data-price'),
                      x: Math.round(b.x), y: Math.round(b.y), w: Math.round(b.width), h: Math.round(b.height)};
            })""")
            ok("자주 쓰는 가격 기본 6개", len(pr) == 6, pr)
            ok("기본 세팅 5,000 / 10,000 / 15,000 / 20,000 / 25,000 / 30,000",
               [x["t"] for x in pr] == DEFAULT_LABELS and [x["dp"] for x in pr] == DEFAULT_PRICES,
               [(x["t"], x["dp"]) for x in pr])
            ok("3열 × 2줄 (x 3종류 · y 2종류 · 줄마다 3개)",
               len(set(x["x"] for x in pr)) == 3 and len(set(x["y"] for x in pr)) == 2
               and sum(1 for x in pr if x["y"] == pr[0]["y"]) == 3
               and sum(1 for x in pr if x["y"] != pr[0]["y"]) == 3, [(x["x"], x["y"]) for x in pr])
            ok("6개 버튼이 같은 폭(±1px) · 높이 48 · 줄 간격 유지",
               max(x["w"] for x in pr) - min(x["w"] for x in pr) <= 1
               and all(x["h"] == 48 for x in pr), [(x["w"], x["h"]) for x in pr])
            page.click('#priceBtns .price[data-price="5000"]')
            ok("가격 버튼 클릭 → 가격 칸에 5,000", page.input_value("#inpPrice") == "5,000",
               page.input_value("#inpPrice"))
            page.click('#priceBtns .price[data-price="30000"]')
            ok("새 30,000 버튼 클릭 → 가격 칸에 30,000", page.input_value("#inpPrice") == "30,000",
               page.input_value("#inpPrice"))
            page.fill("#inpPrice", "")

            # ══════════════════════════════════════════════════════════════
            # C. 가격 직접 편집 — 5,500 · 8,000 처럼 엑셀 치듯 고쳐 저장
            # ══════════════════════════════════════════════════════════════
            page.click("#btnPriceEdit")
            page.wait_for_timeout(180)
            ed = page.evaluate("""() => ({
              n: document.querySelectorAll('#priceBtns .price-in').length,
              vals: Array.from(document.querySelectorAll('#priceBtns .price-in')).map(e => e.value),
              saveDis: document.querySelector('#btnPriceSave').disabled,
              pressed: document.querySelector('#btnPriceEdit').getAttribute('aria-pressed'),
              btns: document.querySelectorAll('#priceBtns .price').length
            })""")
            ok("✏️ 누르면 6칸이 직접 입력칸으로 바뀐다 (기존 값 그대로)",
               ed["n"] == 6 and ed["vals"] == DEFAULT_LABELS and ed["btns"] == 0, ed)
            ok("편집 모드에서 저장 버튼이 살아나고 ✏️ 눌림 표시", not ed["saveDis"] and ed["pressed"] == "true", ed)

            ins = page.locator("#priceBtns .price-in")
            ins.nth(0).fill("")
            ins.nth(0).type("5500", delay=25)
            ins.nth(1).fill("")
            ins.nth(1).type("8000", delay=25)
            typed = page.evaluate("""() => Array.from(document.querySelectorAll('#priceBtns .price-in')).map(e => e.value)""")
            ok("엑셀 치듯 입력하면 콤마가 자동으로 붙는다 (5,500 · 8,000)",
               typed[0] == "5,500" and typed[1] == "8,000" and typed[2:] == ["15,000", "20,000", "25,000", "30,000"],
               typed)
            no_overflow(page, "가격 편집 모드 390")

            # 빈 칸은 저장하지 않고 안내
            ins.nth(5).fill("")
            page.click("#btnPriceSave")
            page.wait_for_timeout(150)
            bad = toast_text(page)
            ok("빈 가격이 있으면 저장하지 않고 안내한다 (편집 모드 유지)",
               "숫자로" in bad["text"] and page.evaluate("() => document.querySelectorAll('#priceBtns .price-in').length") == 6,
               bad)
            ins.nth(5).type("30000", delay=20)
            page.click("#btnPriceSave")
            page.wait_for_timeout(220)

            after = page.evaluate("""() => ({
              labels: Array.from(document.querySelectorAll('#priceBtns .price')).map(e => e.textContent.trim()),
              dps: Array.from(document.querySelectorAll('#priceBtns .price')).map(e => e.getAttribute('data-price')),
              ls: JSON.parse(localStorage.getItem('seori.prices.v1') || 'null'),
              pend: localStorage.getItem('seori.prices.v1.pending'),
              saveDis: document.querySelector('#btnPriceSave').disabled,
              even: document.querySelectorAll('#priceBtns .price-in').length
            })""")
            ok("저장 → 버튼이 5,500 · 8,000 · 15,000 · 20,000 · 25,000 · 30,000 로 바뀐다",
               after["labels"] == ["5,500", "8,000", "15,000", "20,000", "25,000", "30,000"], after["labels"])
            ok("기기에 저장된다 (seori.prices.v1 · 6개 숫자 · updatedAt)",
               after["ls"] and after["ls"]["items"] == [5500, 8000, 15000, 20000, 25000, 30000]
               and after["ls"].get("updatedAt", 0) > 0, after["ls"])
            ok("클라우드에 못 붙었으면 다음 연결에 올릴 표시 (pending=1)", after["pend"] == "1", after["pend"])
            ok("저장하면 편집 모드가 닫히고(버튼 6개) 저장 다시 비활성", after["even"] == 0 and after["saveDis"], after)
            tt = toast_text(page)
            ok("'자주 쓰는 가격 저장됨' 안내", tt["on"] and "가격 저장됨" in tt["text"], tt)
            page.click('#priceBtns .price[data-price="5500"]')
            ok("바뀐 5,500 버튼을 누르면 가격 칸에 5,500", page.input_value("#inpPrice") == "5,500",
               page.input_value("#inpPrice"))
            page.fill("#inpPrice", "")

            # ✏️ 다시 누르면 저장 안 하고 닫힘
            page.click("#btnPriceEdit")
            page.wait_for_timeout(150)
            page.click("#btnPriceEdit")
            page.wait_for_timeout(150)
            ok("편집 중 ✏️ 를 다시 누르면 저장 없이 닫힌다 (값 그대로 5,500)",
               page.evaluate('() => document.querySelector(\'#priceBtns .price[data-price="5500"]\') !== null'), "")

            # 새로고침해도 유지
            page.reload(wait_until="load")
            page.wait_for_timeout(200)
            unlock(page)
            kept = page.evaluate("""() => Array.from(document.querySelectorAll('#priceBtns .price')).map(e => e.textContent.trim())""")
            ok("새로고침(다시 열기)해도 고친 가격 6개가 그대로", kept[0] == "5,500" and kept[1] == "8,000" and len(kept) == 6, kept)

            # ══════════════════════════════════════════════════════════════
            # D. 💾 저장·초기화 → 오늘 내역 비움 + 마감 스냅샷 → ↩️ 복구
            # ══════════════════════════════════════════════════════════════
            before = page.evaluate("""() => ({
              count: document.querySelector('#todayCount').textContent,
              rows: document.querySelectorAll('#todayList .entry').length,
              top: document.querySelector('#topSum').textContent,
              closeRestoreDis: document.querySelector('#btnCloseRestore').disabled,
              todayRestoreDis: document.querySelector('#btnTodayRestore').disabled
            })""")
            ok("처음엔 6건 · 합계 57,000원 · 마감 복구 비활성",
               before["count"] == "6건" and before["rows"] == 6 and before["top"].replace(" ", "") == "57,000원"
               and before["closeRestoreDis"], before)
            rows0 = entry_rows(page)
            st0 = store(page)
            ok("씨앗 확인 — 단골 6 · 주소록 5(왕자 카톡 공주) · 판매 6",
               len(st0["regulars"]) == 6 and len(st0["addrdb"]) == 5 and len(st0["entries"]) == 6,
               (len(st0["regulars"]), len(st0["addrdb"]), len(st0["entries"])))

            page.click("#btnCloseSave")
            page.wait_for_timeout(250)
            alt = page.evaluate("""() => ({
              open: !document.querySelector('#closeAltBar').hidden,
              msg: document.querySelector('#closeAltMsg').textContent,
              count: document.querySelector('#todayCount').textContent,
              snap: localStorage.getItem('seori.dayclose.v1.last')
            })""")
            ok("v7 — 💾 저장·초기화는 바로 비우지 않고 두 갈래 확인 줄을 띄운다",
               alt["open"] and alt["count"] == "6건" and alt["snap"] is None
               and "6건" in alt["msg"] and "57,000" in alt["msg"], alt)
            page.click("#btnCloseSaveYes")            # v7 — [💾 저장 후 초기화]
            page.wait_for_timeout(350)
            closed = page.evaluate("""() => ({
              count: document.querySelector('#todayCount').textContent,
              rows: document.querySelectorAll('#todayList .entry').length,
              top: document.querySelector('#topSum').textContent,
              snap: JSON.parse(localStorage.getItem('seori.dayclose.v1.last') || 'null'),
              pend: localStorage.getItem('seori.dayclose.v1.pending'),
              closeRestoreDis: document.querySelector('#btnCloseRestore').disabled,
              closeSaveDis: document.querySelector('#btnCloseSave').disabled,
              todayRestoreDis: document.querySelector('#btnTodayRestore').disabled,
              msg: document.querySelector('#inputMsg').textContent,
              msgShown: !document.querySelector('#inputMsg').hidden,
              nextNo: document.querySelector('#inpNo').value,
              empty: !!document.querySelector('#todayList .empty')
            })""")
            st1 = store(page)
            ok("💾 저장·초기화 → 오늘 등록 내역이 0건으로 비워진다",
               closed["count"] == "0건" and closed["rows"] == 0 and closed["empty"] and closed["top"].replace(" ", "") == "0원",
               closed)
            ok("마감 매출 스냅샷 저장 — 6건 · 합계 57,000원 · 번호 10~15",
               closed["snap"] and closed["snap"]["count"] == 6 and closed["snap"]["total"] == 57000
               and sorted(x["no"] for x in closed["snap"]["items"]) == [10, 11, 12, 13, 14, 15],
               closed["snap"])
            ok("이 기기 내역 저장소에서도 오늘 판매가 사라진다 (entries 0)",
               len(st1["entries"]) == 0, len(st1["entries"]))
            ok("단골(regulars 6) · 주소록(addrdb 5)의 틱톡↔카톡 기억은 한 명도 안 지워진다",
               len(st1["regulars"]) == 6 and len(st1["addrdb"]) == 5
               and st1["regulars"]["r02"]["kakao"] == "공주"
               and any(x["name"] == "왕자" and x["kakao"] == "공주" for x in st1["addrdb"].values()),
               (list(st1["regulars"].keys()), len(st1["addrdb"])))
            ok("비운 뒤 저장·초기화 비활성 · ↩️ 복구 활성 · 기존 오늘 복구는 그대로 비활성",
               closed["closeSaveDis"] and not closed["closeRestoreDis"] and closed["todayRestoreDis"], closed)
            ok("'6건 마감 저장했어요 · 57,000원 · 복구로 되살릴 수 있어요' 안내",
               "마감 저장했어요" in closed["msg"] and "57,000원" in closed["msg"] and "복구" in closed["msg"],
               closed["msg"])
            ok("다음 순번은 1번으로 다시 시작", closed["nextNo"] == "1", closed["nextNo"])
            ok("클라우드에 못 붙었으면 다음 연결에 올릴 표시 (pending=1)", closed["pend"] == "1", closed["pend"])

            # 비운 뒤에도 카톡 기억으로 자동완성 (regulars·addrdb 에 남아 있음)
            page.click("#inpKakao")
            page.type("#inpKakao", "공주", delay=25)
            page.wait_for_timeout(220)
            ac = page.evaluate("""() => ({ open: !document.querySelector('#acPop').hidden,
                rows: Array.from(document.querySelectorAll('#acPop .acr')).map(e => e.textContent.replace(/\\s+/g, ' ').trim()) })""")
            ok("비운 뒤에도 단골·주소록의 틱톡↔카톡 기억으로 자동완성 (공주 → 왕자)",
               ac["open"] and any("공주" in r and "왕자" in r for r in ac["rows"]), ac)
            page.keyboard.press("Escape")
            page.fill("#inpKakao", "")
            page.evaluate("() => document.activeElement && document.activeElement.blur()")

            page.click("#btnCloseRestore")
            page.wait_for_timeout(300)
            back = page.evaluate("""() => ({
              count: document.querySelector('#todayCount').textContent,
              top: document.querySelector('#topSum').textContent,
              snap: localStorage.getItem('seori.dayclose.v1.last'),
              closeRestoreDis: document.querySelector('#btnCloseRestore').disabled,
              closeSaveDis: document.querySelector('#btnCloseSave').disabled,
              msg: document.querySelector('#inputMsg').textContent,
              nextNo: document.querySelector('#inpNo').value
            })""")
            rows1 = entry_rows(page)
            key_rows = lambda rs: [(r["no"], r["tt"], r["kk"], r["pr"]) for r in rs]
            ok("↩️ 복구 → 6건이 원래 번호·이름·카톡·가격 그대로 돌아온다",
               back["count"] == "6건" and len(rows1) == 6 and key_rows(rows1) == key_rows(rows0), (key_rows(rows1), key_rows(rows0)))
            ok("복구 후 합계 57,000원 · 다음 순번 16 · 스냅샷 소진(복구 다시 비활성)",
               back["top"].replace(" ", "") == "57,000원" and back["nextNo"] == "16"
               and back["snap"] is None and back["closeRestoreDis"] and not back["closeSaveDis"], back)
            ok("'6건을 되살렸어요 · 57,000원' 안내", "되살렸어요" in back["msg"] and "57,000원" in back["msg"], back["msg"])

            # ══════════════════════════════════════════════════════════════
            # E. 단골 ✏️ 수정 — 칩 이름·카톡을 그 자리에서 고쳐 저장
            # ══════════════════════════════════════════════════════════════
            page.click("#btnRegEdit")
            page.wait_for_timeout(220)
            re = page.evaluate("""() => ({
              rows: Array.from(document.querySelectorAll('#regChips .reg-edit')).map(r => ({
                key: r.getAttribute('data-key'),
                t: r.querySelector('[data-f="tiktok"]').value,
                k: r.querySelector('[data-f="kakao"]').value
              })),
              btn: document.querySelector('#btnRegEdit').textContent.trim(),
              pressed: document.querySelector('#btnRegEdit').getAttribute('aria-pressed'),
              chipsLeft: document.querySelectorAll('#regChips .chip').length,
              more: document.querySelector('#chipMore').hidden
            })""")
            ok("✏️ 수정 → 단골 칩 자리가 이름·카톡 입력줄 7개로 바뀐다",
               len(re["rows"]) == 7 and re["chipsLeft"] == 0 and re["more"], re["rows"])
            r02 = [r for r in re["rows"] if r["key"] == "reg:r02"]
            ok("왕자 줄은 틱톡 '왕자' · 카톡 '공주' 로 채워져 있다",
               r02 and r02[0]["t"] == "왕자" and r02[0]["k"] == "공주", r02)
            ok("수정 버튼이 '완료' 로 바뀌고 눌림 표시", re["btn"] == "완료" and re["pressed"] == "true", re)

            row = page.locator('#regChips .reg-edit[data-key="reg:r02"]')
            row.locator('[data-f="tiktok"]').fill("왕자님")
            row.locator('[data-act="reg-row-save"]').click()
            page.wait_for_timeout(250)
            st2 = store(page)
            ent_wj = [e for e in st2["entries"].values() if e["no"] in (10, 13, 14)]
            ok("이름 수정 저장 → 왕자 판매 3건이 모두 '왕자님' 으로 바뀐다",
               len(ent_wj) == 3 and all(e["tiktok"] == "왕자님" and e["kakao"] == "공주" for e in ent_wj),
               [(e["no"], e["tiktok"], e["kakao"]) for e in ent_wj])
            ok("단골 r02 도 '왕자님' / '공주' 로 저장된다",
               st2["regulars"]["r02"]["tiktok"] == "왕자님" and st2["regulars"]["r02"]["kakao"] == "공주",
               st2["regulars"].get("r02"))

            # Enter 로도 저장 (남탄 카톡 바꾸기)
            r01 = page.locator('#regChips .reg-edit[data-key="reg:r01"]')
            r01.locator('[data-f="kakao"]').fill("남탄new")
            r01.locator('[data-f="kakao"]').press("Enter")
            page.wait_for_timeout(250)
            st3 = store(page)
            ok("Enter 키로도 그 줄이 저장된다 (남탄 카톡 → 남탄new)",
               st3["regulars"]["r01"]["kakao"] == "남탄new", st3["regulars"].get("r01"))

            # 잘못 입력(둘 다 비움)은 저장 안 함
            r06 = page.locator('#regChips .reg-edit[data-key="reg:r06"]')
            r06.locator('[data-f="tiktok"]').fill("")
            r06.locator('[data-f="kakao"]').fill("")
            r06.locator('[data-act="reg-row-save"]').click()
            page.wait_for_timeout(150)
            bad2 = toast_text(page)
            ok("이름을 둘 다 비우면 저장하지 않고 안내", "하나는" in bad2["text"], bad2)

            page.click("#btnRegEdit")
            page.wait_for_timeout(220)
            chips = page.evaluate("""() => Array.from(document.querySelectorAll('#regChips .chip')).map(c => c.querySelector('.nm').textContent.trim())""")
            ok("완료 누르면 칩으로 돌아오고 '왕자님' 칩이 보인다 (기존 내역·칩 반영)",
               "왕자님" in chips and "왕자" not in chips and len(chips) == 7, chips)

            # ══════════════════════════════════════════════════════════════
            # F. 단골 초기화 (v8) — 0개로 비움 · 판매 내역·카톡 기억은 그대로 · 복구 버튼 없음
            # ══════════════════════════════════════════════════════════════
            st4 = store(page)
            ok("초기화 전 — 단골 6 · 판매 6 · 주소록 5",
               len(st4["regulars"]) == 6 and len(st4["entries"]) == 6 and len(st4["addrdb"]) == 5,
               (len(st4["regulars"]), len(st4["entries"]), len(st4["addrdb"])))
            page.click("#btnRegReset")
            page.wait_for_timeout(300)
            st5 = store(page)
            regBak = page.evaluate("() => JSON.parse(localStorage.getItem('seori.regular.bak.v1.last') || 'null')")
            rf = page.evaluate("""() => ({
              resetDis: document.querySelector('#btnRegReset').disabled,
              restoreBtn: !!document.querySelector('#btnRegRestore'),
              chips: Array.from(document.querySelectorAll('#regChips .chip .nm')).map(e => e.textContent.trim()),
              hidden: JSON.parse(localStorage.getItem('seori.regular.hidden.v1') || '[]'),
              toast: document.querySelector('#toast').textContent
            })""")
            ok("단골 초기화 → 단골 저장소(regulars)만 0명으로 비워진다",
               len(st5["regulars"]) == 0, list(st5["regulars"].keys()))
            ok("비우기 전 단골 6명을 이 기기에 백업 (seori.regular.bak.v1.last)",
               regBak and len(regBak["items"]) == 6
               and any(x["tiktok"] == "왕자님" and x["kakao"] == "공주" for x in regBak["items"]), regBak)
            ok("단골 초기화는 판매 내역(6건)을 건드리지 않는다",
               len(st5["entries"]) == 6 and page.evaluate("() => document.querySelector('#todayCount').textContent") == "6건",
               len(st5["entries"]))
            ok("단골 초기화해도 📒 주소록의 카톡 기억은 그대로 (원래 5명 + 이름·카톡만 기억하는 줄)",
               any(x["name"] == "왕자" and x["kakao"] == "공주" and x["addr"] for x in st5["addrdb"].values())
               and any(x["name"] == "남탄" and x["kakao"] == "남탄new" and not x["addr"] and not x["phone"]
                       for x in st5["addrdb"].values()),
               len(st5["addrdb"]))
            ok("v8 — 비운 뒤 단골 칩이 0개로 비워진다 (판매 내역에서도 다시 뜨지 않는다)",
               rf["chips"] == [], rf["chips"])
            ok("v8 — 초기화 뒤 초기화 버튼 잠김 · 복구 버튼은 없다",
               rf["resetDis"] and not rf["restoreBtn"], rf)
            ok("v8 — 지운 7명이 숨김 목록(seori.regular.hidden.v1)에 남는다",
               len(rf["hidden"]) == 7, len(rf["hidden"]))
            ok("'단골 7명 비웠어요 · 판매 내역·카톡 기억… 그대로' 안내",
               "비웠어요" in rf["toast"] and "기억" in rf["toast"], rf["toast"])

            # 비운 뒤에도 기억으로 자동완성 (주소록·판매 내역에 남아 있음 — v8 카톡 기억 유지)
            page.click("#inpTikTok")
            page.type("#inpTikTok", "왕자", delay=25)
            page.wait_for_timeout(250)
            acf = page.evaluate("""() => ({ open: !document.querySelector('#acPop').hidden,
                rows: Array.from(document.querySelectorAll('#acPop .acr')).map(e => e.textContent.replace(/\\s+/g, ' ').trim()) })""")
            ok("★ 비운 뒤에도 틱톡 '왕자' → 카톡 '공주' 자동완성 (기억 유지)",
               acf["open"] and any("공주" in r and "왕자" in r for r in acf["rows"]), acf)
            page.keyboard.press("Escape")
            page.fill("#inpTikTok", "")
            page.evaluate("() => document.activeElement && document.activeElement.blur()")
            page.wait_for_timeout(150)

            # v8 에는 복구 버튼이 없다 — 다음 절(G·I)을 위해 백업에서 단골 6명을 직접 되살려 둔다
            page.evaluate("""() => {
              const bak = JSON.parse(localStorage.getItem('seori.regular.bak.v1.last') || 'null');
              if (bak && bak.items) bak.items.forEach((it, i) => {
                const id = 'rb' + (i + 1);
                localStorage.setItem('seori.regular.v1.' + id, JSON.stringify({
                  id: id, tiktok: it.tiktok, kakao: it.kakao, ts: it.ts, updatedAt: 9 }));
              });
              localStorage.removeItem('seori.regular.hidden.v1');
              localStorage.removeItem('seori.regular.hidden.v1.up');
            }""")
            page.reload(wait_until="load")
            page.wait_for_timeout(250)
            unlock(page)
            page.wait_for_timeout(250)
            st6 = store(page)
            rr = page.evaluate("""() => ({
              resetDis: document.querySelector('#btnRegReset').disabled,
              chips: Array.from(document.querySelectorAll('#regChips .chip .nm')).map(e => e.textContent.trim()),
              hidden: JSON.parse(localStorage.getItem('seori.regular.hidden.v1') || '[]')
            })""")
            ok("백업에서 되살린 단골 6명이 원래 이름·카톡 그대로 (왕자님/공주 · 남탄/남탄new)",
               len(st6["regulars"]) == 6
               and any(r["tiktok"] == "왕자님" and r["kakao"] == "공주" for r in st6["regulars"].values())
               and any(r["tiktok"] == "남탄" and r["kakao"] == "남탄new" for r in st6["regulars"].values()),
               [r["tiktok"] for r in st6["regulars"].values()])
            ok("숨김을 지우면 칩 7개로 돌아오고 초기화 버튼도 다시 살아난다",
               len(rr["chips"]) == 7 and not rr["resetDis"] and rr["hidden"] == [], rr)

            # ══════════════════════════════════════════════════════════════
            # G. 320px — 기본 · 편집 모드 모두 가로 넘침 0
            # ══════════════════════════════════════════════════════════════
            page.set_viewport_size({"width": 320, "height": 720})
            page.wait_for_timeout(300)
            no_overflow(page, "1번 탭 320 기본")
            m320 = page.evaluate("""() => {
              const r = (s) => { const el = document.querySelector(s); if (!el) return null;
                const b = el.getBoundingClientRect(); return {x: Math.round(b.x), right: Math.round(b.right), h: Math.round(b.height), y: Math.round(b.y)}; };
              return { regH: r('#secReg .sec-h'), priceH: r('#secPrice .sec-h'), foldReg: r('#btnFoldReg'),
                       regEdit: r('#btnRegEdit'), priceSave: r('#btnPriceSave'),
                       foldPrice: r('#btnFoldPrice'), closeRestore: r('#btnCloseRestore') };
            }""")
            ok("320 — 제목 줄이 한 줄(≤ 40px)로 유지되고 버튼 모두 화면 안",
               m320["regH"]["h"] <= 40 and m320["priceH"]["h"] <= 40
               and max(m320[k]["right"] for k in ("foldReg", "regEdit", "priceSave", "foldPrice", "closeRestore")) <= 320,
               m320)
            page.click("#btnRegEdit")
            page.click("#btnPriceEdit")
            page.wait_for_timeout(250)
            no_overflow(page, "1번 탭 320 편집 모드")
            m320e = page.evaluate("""() => {
              const ins = Array.from(document.querySelectorAll('#regChips .re-in, #priceBtns .price-in'));
              const bad = ins.filter(e => { const b = e.getBoundingClientRect(); return b.right > 320 || b.width < 40; });
              return { n: ins.length, bad: bad.length };
            }""")
            ok("320 — 편집 입력칸 모두 화면 안 (폭 40 이상)", m320e["n"] == 20 and m320e["bad"] == 0, m320e)
            page.screenshot(path=os.path.join(SHOTS, "v6_320_edit.png"))
            page.click("#btnRegEdit")
            page.click("#btnPriceEdit")
            page.set_viewport_size({"width": 390, "height": 844})
            page.wait_for_timeout(250)

            # ══════════════════════════════════════════════════════════════
            # H. 정적 — 클라우드 설정 문서 · sw.js 캐시 버전
            # ══════════════════════════════════════════════════════════════
            src = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()
            ok("클라우드 설정 문서로 올린다 (shops/seori/config/prices · priceWatch)",
               "'config', 'prices'" in src and "priceWatch()" in src and "setDoc(priceDocRef()" in src, "")
            ok("오늘 마감 매출도 설정 문서에 저장한다 (shops/seori/config/dayclose)",
               "'config', 'dayclose'" in src and "closePush(snap)" in src, "")
            ok("저장 키가 기존 저장소와 겹치지 않는다",
               "seori.dayclose.v1.last" in src and "seori.regular.bak.v1.last" in src and "seori.prices.v1" in src, "")
            sw = open(os.path.join(ROOT, "sw.js"), encoding="utf-8").read()
            ok("sw.js 캐시 버전이 v6 이상으로 올라가 있다",
               bool(_rx.search(r"const CACHE = 'seori-sales-v(\d+)';", sw))
               and int(_rx.search(r"const CACHE = 'seori-sales-v(\d+)';", sw).group(1)) >= 6, "")

            # ══════════════════════════════════════════════════════════════
            # I. 편집 모드 스크린샷 (시안 2번째 컷) — 새 기기로 깨끗하게
            # ══════════════════════════════════════════════════════════════
            ctx2 = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                                       locale="ko-KR", timezone_id="Asia/Seoul", service_workers="block")
            ctx2.add_init_script(SEED)
            p2 = ctx2.new_page()
            p2.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
            p2.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
            fresh(p2)
            p2.click("#btnRegEdit")
            p2.wait_for_timeout(150)
            p2.locator('#regChips .reg-edit[data-key="reg:r01"] [data-f="tiktok"]').fill("남탄님")
            p2.click("#btnPriceEdit")
            p2.wait_for_timeout(150)
            qi = p2.locator("#priceBtns .price-in")
            qi.nth(0).fill("")
            qi.nth(0).type("5500", delay=20)
            qi.nth(1).fill("")
            qi.nth(1).type("8000", delay=20)
            p2.evaluate("() => window.scrollTo(0, 0)")
            p2.wait_for_timeout(250)
            p2.screenshot(path=os.path.join(PREVIEW, "shot2_edit_390.png"))
            no_overflow(p2, "편집 모드 390 (스크린샷)")
            p2.screenshot(path=os.path.join(SHOTS, "v6_edit_390.png"))
            ctx2.close()

            # ══════════════════════════════════════════════════════════════
            # J. 자료가 없을 때 (새 매장) — 버튼 잠김
            # ══════════════════════════════════════════════════════════════
            ctx3 = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                                       locale="ko-KR", timezone_id="Asia/Seoul", service_workers="block")
            p3 = ctx3.new_page()
            p3.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
            p3.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
            p3.goto(URL, wait_until="load")
            p3.wait_for_timeout(300)
            p3.evaluate("() => { try { localStorage.clear(); } catch (e) {} }")
            p3.reload(wait_until="load")
            p3.wait_for_timeout(300)
            unlock(p3)
            empty = p3.evaluate("""() => ({
              closeSaveDis: document.querySelector('#btnCloseSave').disabled,
              closeRestoreDis: document.querySelector('#btnCloseRestore').disabled,
              regResetDis: document.querySelector('#btnRegReset').disabled,
              regRestoreBtn: !!document.querySelector('#btnRegRestore'),
              prices: Array.from(document.querySelectorAll('#priceBtns .price')).map(e => e.textContent.trim())
            })""")
            ok("자료가 없으면 저장·초기화 · 단골 초기화 모두 잠김 (복구 버튼은 없음 — v8)",
               empty["closeSaveDis"] and empty["closeRestoreDis"] and empty["regResetDis"]
               and not empty["regRestoreBtn"], empty)
            ok("자료가 없어도 자주 쓰는 가격 기본 6개는 그대로",
               empty["prices"] == DEFAULT_LABELS, empty["prices"])
            ctx3.close()

            real = [e for e in errs if "favicon" not in e]
            ok("콘솔 오류 0", not real, real[:6])

            json.dump({"results": results}, open(os.path.join(LOGS, "v6_result.json"), "w"),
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
