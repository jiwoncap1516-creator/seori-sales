#!/usr/bin/env python3
"""서리놀이터 정산서 v8 — 단골 초기화 정상화 · 복구 버튼 제거 · 슬롯별 삭제 · 카톡 기억 보존

지원님 요청 #22068 —
  ① 단골 제목 줄에서 `복구` 버튼을 없앤다 (＋ 단골 추가 · ✏️ 수정 · 초기화 · ⌃ 만 남김)
  ② `초기화` 가 `state.regulars.length` 가 아니라 화면에 뜬 단골 칩(chipItems) 기준으로 살아난다
     → 판매 내역에서 자동으로 온 단골만 있을 때(regulars 0)도 눌린다
  ③ `초기화` 는 지우기 전에 틱톡↔카톡 짝을 📒 주소록(addrDB)에 남겨 두고,
     판매 내역(entries)은 절대 건드리지 않으며, 그 이름만 숨김 목록에 넣어 칩을 0개로 비운다
  ④ `✏️ 수정` 안에서 단골 한 명만 `🗑️` 로 지울 수 있다 (기억·판매 내역은 그대로)
  ⑤ 지운 손님을 다시 `＋ 단골 추가` 하거나 그 손님으로 판매를 `＋ 등록` 하면 숨김이 풀려 다시 뜬다
  + 390 · 320 가로 넘침 0 · 콘솔 오류 0

`?mock=1` (클라우드 접속 0). 실행:
  LD_LIBRARY_PATH=/workspace/.pwlibs/root/usr/lib/x86_64-linux-gnu:/workspace/.pwlibs/root/usr/lib \\
    python3 tests/test_v8.py
"""
import datetime
import http.server
import json
import os
import threading

from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHOTS = os.path.join(ROOT, "tests", "shots")
LOGS = os.path.join(ROOT, "tests", "logs")
PREVIEW = os.path.join(ROOT, "_test", "v8_regulars_preview")
PORT = 8858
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


# ── 씨앗 A : 판매 내역만(단골 0 · 주소록 0) — 지원님이 겪은 먹통 상황
SEED_ENTRIES_ONLY = r"""
(function(){
  try { if (sessionStorage.getItem('__seori_seeded_a')) return; sessionStorage.setItem('__seori_seeded_a', '1'); } catch (e) {}
  try { localStorage.clear(); } catch (e) {}
  function p2(n){ return (n < 10 ? '0' : '') + n; }
  var d = new Date();
  var TODAY = d.getFullYear() + '-' + p2(d.getMonth() + 1) + '-' + p2(d.getDate());
  function ent(no, tk, kk, price, hhmm){
    var id = 'e' + p2(no);
    localStorage.setItem('seori.entry.v1.' + id, JSON.stringify({
      id: id, no: no, date: TODAY, tiktok: tk, kakao: kk, price: price,
      ts: TODAY + 'T' + hhmm + ':00', updatedAt: no
    }));
  }
  ent(10, '왕자',   '공주', 5000,  '01:04');
  ent(11, 'แตงโม',  '',    12000, '01:12');
  ent(12, 'ชมพู',   '서리', 15000, '01:20');
  ent(13, '왕자',   '',     8000,  '01:28');
  ent(14, '왕자',   '공주', 5000,  '01:41');
  ent(15, 'kanya.n', '',   12000, '01:50');
})();
"""

# ── 씨앗 B : v6 와 같은 씨앗 — 오늘 판매 6건(손님 4명 · 57,000원) + 단골 6명 + 📒 주소록 5
SEED_FULL = r"""
(function(){
  try { if (sessionStorage.getItem('__seori_seeded_b')) return; sessionStorage.setItem('__seori_seeded_b', '1'); } catch (e) {}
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


def chips(page):
    return page.evaluate("""() => Array.from(document.querySelectorAll('#regChips .chip')).map(c => ({
        key: c.getAttribute('data-chip'),
        nm: (c.querySelector('.nm') || {}).textContent || '',
        cnt: (c.querySelector('.cnt') || {}).textContent || ''
    }))""")


def edit_rows(page):
    return page.evaluate("""() => Array.from(document.querySelectorAll('#regChips .reg-edit')).map(r => ({
        key: r.getAttribute('data-key'),
        t: (r.querySelector('[data-f="tiktok"]') || {}).value || '',
        k: (r.querySelector('[data-f="kakao"]') || {}).value || '',
        del: !!r.querySelector('[data-act="reg-row-del"]')
    }))""")


def reg_state(page):
    return page.evaluate("""() => ({
      resetDis: document.querySelector('#btnRegReset').disabled,
      resetTitle: document.querySelector('#btnRegReset').title,
      restore: !!document.querySelector('#btnRegRestore'),
      editTxt: document.querySelector('#btnRegEdit').textContent.trim(),
      chips: document.querySelectorAll('#regChips .chip').length,
      emptyTxt: (document.querySelector('#regChips .chips-empty') || {}).textContent || '',
      today: document.querySelector('#todayCount').textContent,
      top: document.querySelector('#topSum').textContent,
      hidden: JSON.parse(localStorage.getItem('seori.regular.hidden.v1') || '[]'),
      hiddenUpd: localStorage.getItem('seori.regular.hidden.v1.up')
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


def addrdb_maps(recs):
    """이름 → 기억 카톡"""
    return {x["name"]: (x.get("kakao") or "") for x in recs.values()}


def ac_rows(page):
    return page.evaluate("""() => ({ open: !document.querySelector('#acPop').hidden,
        rows: Array.from(document.querySelectorAll('#acPop .acr')).map(e => e.textContent.replace(/\\s+/g, ' ').trim()) })""")


def add_entry(page, tiktok, price_btn, kakao=""):
    page.click(".tabbar .tb[data-tab='input']")
    page.wait_for_timeout(120)
    page.fill("#inpTikTok", tiktok)
    page.fill("#inpKakao", kakao)
    page.click(f"#priceBtns .price[data-price='{price_btn}']")
    page.click("#btnSubmit")
    page.wait_for_timeout(320)


def main():
    os.makedirs(SHOTS, exist_ok=True)
    os.makedirs(LOGS, exist_ok=True)
    os.makedirs(PREVIEW, exist_ok=True)
    srv = serve()
    errs = []
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()

            # ══════════════════════════════════════════════════════════════
            # A. 판매 내역에서 온 단골만 있을 때(regulars 0) — 초기화가 먹통이던 버그
            # ══════════════════════════════════════════════════════════════
            ctxA = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                                       locale="ko-KR", timezone_id="Asia/Seoul", service_workers="block")
            ctxA.add_init_script(SEED_ENTRIES_ONLY)
            A = ctxA.new_page()
            A.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
            A.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
            fresh(A)

            src = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()
            sw = open(os.path.join(ROOT, "sw.js"), encoding="utf-8").read()
            ok("정적 — 단골 제목 줄에 복구 버튼이 없다 (#btnRegRestore)",
               "btnRegRestore" not in src and "doRegRestore" not in src, "")
            ok("정적 — 숨김 목록은 seori.regular.hidden.v1 + config/reghidden (기기·클라우드)",
               "seori.regular.hidden.v1" in src and "'config', 'reghidden'" in src and "hidWatch()" in src, "")
            ok("정적 — sw.js 캐시 버전이 seori-sales-v8 이상 (v9 로 올림)",
               bool(__import__("re").search(r"const CACHE = 'seori-sales-v(\d+)';", sw))
               and int(__import__("re").search(r"const CACHE = 'seori-sales-v(\d+)';", sw).group(1)) >= 8, "")

            s0 = reg_state(A)
            c0 = chips(A)
            st0 = store(A)
            ok("씨앗 A — 단골 저장소 0명 · 판매 6건", len(st0["regulars"]) == 0 and len(st0["entries"]) == 6,
               (len(st0["regulars"]), len(st0["entries"])))
            ok("판매 내역에서 온 단골 칩 4명 (많이 산 순 — 왕자 · ชมพู · kanya.n · แตงโม)",
               [c["nm"] for c in c0] == ["왕자", "ชมพู", "kanya.n", "แตงโม"], c0)
            ok("복구 버튼이 화면에 없다", not s0["restore"], s0)
            ok("★ regulars 0 이어도 초기화 버튼이 살아 있다 (chipItems 기준)", not s0["resetDis"], s0)
            ok("초기화 안내 — '단골 4명 비우기 · 판매 내역·카톡 기억은 그대로'",
               s0["resetTitle"] == "단골 4명 비우기 · 판매 내역·카톡 기억은 그대로", s0["resetTitle"])
            ok("처음엔 숨김 목록이 비어 있다", s0["hidden"] == [], s0["hidden"])
            no_overflow(A, "1번 탭 390 기본 (숨김 없음)")
            A.screenshot(path=os.path.join(PREVIEW, "shot1_before_reset_390.png"))

            A.click("#btnRegReset")
            A.wait_for_timeout(400)
            s1 = reg_state(A)
            st1 = store(A)
            maps1 = addrdb_maps(st1["addrdb"])
            ok("★ 초기화 → 단골 칩이 0개로 깔끔하게 비워진다", s1["chips"] == 0, s1)
            ok("빈 자리 안내가 뜬다 (＋ 단골 추가 안내)", "단골 추가" in s1["emptyTxt"], s1["emptyTxt"])
            ok("초기화 뒤 초기화 버튼은 잠긴다 (비울 단골 없음)", s1["resetDis"], s1)
            ok("판매 내역(entries 6건)은 한 건도 지우지 않았다", len(st1["entries"]) == 6, len(st1["entries"]))
            ok("오늘 등록 내역·합계도 그대로 (6건 · 57,000원)",
               s1["today"] == "6건" and s1["top"].replace(" ", "") == "57,000원", (s1["today"], s1["top"]))
            ok("단골 저장소(regulars)는 0명으로 비워졌다", len(st1["regulars"]) == 0, list(st1["regulars"].keys()))
            ok("★ 지운 단골의 틱톡↔카톡 짝이 📒 주소록에 남았다 (왕자→공주 · ชมพู→서리)",
               maps1.get("왕자") == "공주" and maps1.get("ชมพู") == "서리", maps1)
            ok("숨김 목록에 지운 단골 4명이 틱톡↔카톡 짝으로 남는다",
               len(s1["hidden"]) == 4 and any(x["t"] == "왕자" and x["k"] == "공주" for x in s1["hidden"]),
               s1["hidden"])
            ok("'단골 4명 비웠어요 · 판매 내역·카톡 기억은 그대로' 안내",
               "비웠어요" in A.inner_text("#toast") and "카톡 기억" in A.inner_text("#toast"), A.inner_text("#toast"))
            ok("숨김 목록은 기기에 저장된다 (seori.regular.hidden.v1 · up)", s1["hiddenUpd"] is not None, s1)
            no_overflow(A, "1번 탭 390 초기화 직후")
            A.screenshot(path=os.path.join(PREVIEW, "shot2_after_reset_390.png"))

            # 카톡 기억 — 지운 뒤에도 틱톡을 치면 카톡이 자동완성된다
            A.fill("#inpTikTok", "왕자")
            A.dispatch_event("#inpTikTok", "input")
            A.wait_for_timeout(320)
            ac1 = ac_rows(A)
            ok("★ 지운 뒤에도 틱톡 '왕자' 입력 → 카톡 '공주' 자동완성 (기억 유지)",
               ac1["open"] and any("왕자" in r and "공주" in r for r in ac1["rows"]), ac1)
            A.click("#acPop .acr:first-child")
            A.wait_for_timeout(200)
            ok("후보를 고르면 카톡 칸에 '공주' 가 들어간다", A.input_value("#inpKakao") == "공주",
               A.input_value("#inpKakao"))
            A.fill("#inpTikTok", "")
            A.fill("#inpKakao", "")
            A.evaluate("() => document.activeElement && document.activeElement.blur()")
            A.wait_for_timeout(150)

            # 개인정산서도 그대로
            A.click(".tabbar .tb[data-tab='statement']")
            A.wait_for_timeout(300)
            ok("개인정산서도 그대로 — 총 57,000원 · 6건 · 손님 4명",
               A.inner_text("#stmtTotal").replace(" ", "") == "57,000원"
               and A.inner_text("#stmtCount") == "6건" and A.inner_text("#stmtPeople") == "4명",
               (A.inner_text("#stmtTotal"), A.inner_text("#stmtCount"), A.inner_text("#stmtPeople")))
            A.click(".tabbar .tb[data-tab='input']")
            A.wait_for_timeout(200)

            # 새로고침해도 숨김은 그대로 (판매 내역에서 단골이 다시 튀어나오지 않는다)
            A.reload(wait_until="load")
            A.wait_for_timeout(250)
            unlock(A)
            s2 = reg_state(A)
            ok("★ 새로고침해도 단골 칩은 0개 (숨김이 기기에 남아 있다)", s2["chips"] == 0, s2)
            ok("새로고침 뒤에도 초기화 버튼은 잠김 · 오늘 내역 6건 그대로",
               s2["resetDis"] and s2["today"] == "6건", s2)

            # 그 손님으로 새 판매를 등록하면 숨김이 풀려 다시 단골로 뜬다
            add_entry(A, "왕자", "10000")
            s3 = reg_state(A)
            c3 = chips(A)
            ok("★ 지운 손님으로 새 판매를 ＋ 등록하면 다시 단골로 뜬다 (숨김 해제)",
               s3["chips"] == 1 and c3[0]["nm"] == "왕자" and c3[0]["cnt"] == "4건", (s3["chips"], c3))
            ok("숨김 목록에서도 왕자가 빠진다",
               not any(x["t"] == "왕자" for x in s3["hidden"]), s3["hidden"])
            ok("나머지 숨김(แตงโม · ชมพู · kanya.n)은 그대로 숨김",
               len(s3["hidden"]) == 3, s3["hidden"])
            ok("새 판매 등록 뒤 초기화 버튼 다시 살아남", not s3["resetDis"], s3)
            A.screenshot(path=os.path.join(PREVIEW, "shot3_unhide_by_sale_390.png"))
            no_overflow(A, "1번 탭 390 숨김 해제 뒤")

            # 다시 비운 뒤 ＋ 단골 추가 — 초기화 버튼이 그 자리에서 살아나는지
            A.click("#btnRegReset")
            A.wait_for_timeout(350)
            ok("다시 초기화 → 칩 0개 · 초기화 버튼 잠김", reg_state(A)["chips"] == 0 and reg_state(A)["resetDis"],
               reg_state(A))
            A.click("#btnAddReg")
            A.wait_for_timeout(200)
            A.fill("#regTikTok", "남탄")
            A.fill("#regKakao", "남탄k")
            A.click("#btnRegSave")
            A.wait_for_timeout(300)
            s4 = reg_state(A)
            ok("＋ 단골 추가로 칩이 생기면 초기화 버튼도 그 자리에서 살아난다",
               s4["chips"] == 1 and not s4["resetDis"], s4)
            ok("A 콘솔 오류 0", not [e for e in errs if "favicon" not in e], [e for e in errs if "favicon" not in e][:5])
            ctxA.close()

            # ══════════════════════════════════════════════════════════════
            # B. ✏️ 수정 안에서 단골 한 명만 🗑️ 삭제 (기억 · 판매 내역 유지)
            # ══════════════════════════════════════════════════════════════
            ctxB = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                                       locale="ko-KR", timezone_id="Asia/Seoul", service_workers="block")
            ctxB.add_init_script(SEED_FULL)
            B = ctxB.new_page()
            B.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
            B.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
            fresh(B)

            b0 = reg_state(B)
            ok("씨앗 B — 단골 칩 7명 · 오늘 6건", b0["chips"] == 7 and b0["today"] == "6건", b0)
            B.click("#btnRegEdit")
            B.wait_for_timeout(300)
            rows0 = edit_rows(B)
            ok("✏️ 수정 → 단골 7줄이 되고 줄마다 🗑️ 삭제 버튼이 있다",
               len(rows0) == 7 and all(r["del"] for r in rows0), rows0)
            ok("수정 모드 — 복구 버튼은 여전히 없다", not reg_state(B)["restore"], "")
            B.screenshot(path=os.path.join(PREVIEW, "shot4_edit_rows_390.png"))

            B.click('#regChips .reg-edit[data-key="reg:r01"] [data-act="reg-row-del"]')
            B.wait_for_timeout(350)
            rows1 = edit_rows(B)
            stb = store(B)
            mapsb = addrdb_maps(stb["addrdb"])
            sb = reg_state(B)
            ok("★ 🗑️ → 그 단골(남탄) 한 명만 사라지고 나머지 6줄은 그대로",
               len(rows1) == 6 and not any(r["key"] == "reg:r01" for r in rows1), [r["key"] for r in rows1])
            ok("남탄은 단골 저장소에서도 빠진다 (regulars 5)", len(stb["regulars"]) == 5, list(stb["regulars"].keys()))
            ok("판매 내역 6건은 그대로", len(stb["entries"]) == 6, len(stb["entries"]))
            ok("지운 남탄의 틱톡↔카톡 짝이 📒 주소록에 남았다", mapsb.get("남탄") == "남탄k", mapsb)
            ok("숨김 목록에 남탄이 들어간다",
               any(x["t"] == "남탄" and x["k"] == "남탄k" for x in sb["hidden"]), sb["hidden"])
            ok("'남탄 단골에서 지웠어요 · 판매 내역·카톡 기억은 그대로' 안내",
               "남탄" in B.inner_text("#toast") and "지웠어요" in B.inner_text("#toast"), B.inner_text("#toast"))

            B.click("#btnRegEdit")
            B.wait_for_timeout(250)
            chipsB = chips(B)
            ok("완료 누르면 칩 6개 — 남탄만 빠지고 왕자·아이·메이 등은 그대로",
               len(chipsB) == 6 and "남탄" not in [c["nm"] for c in chipsB], [c["nm"] for c in chipsB])

            B.fill("#inpTikTok", "남탄")
            B.dispatch_event("#inpTikTok", "input")
            B.wait_for_timeout(320)
            acB = ac_rows(B)
            ok("★ 개별 삭제 뒤에도 틱톡 '남탄' → 카톡 '남탄k' 자동완성 (기억 유지)",
               acB["open"] and any("남탄" in r and "남탄k" in r for r in acB["rows"]), acB)
            B.fill("#inpTikTok", "")
            B.evaluate("() => document.activeElement && document.activeElement.blur()")
            B.wait_for_timeout(120)

            B.reload(wait_until="load")
            B.wait_for_timeout(250)
            unlock(B)
            ok("새로고침해도 남탄은 다시 뜨지 않는다 (칩 6개)", reg_state(B)["chips"] == 6, reg_state(B)["chips"])

            # 다시 ＋ 단골 추가 하면 숨김이 풀린다
            B.click("#btnAddReg")
            B.wait_for_timeout(200)
            B.fill("#regTikTok", "남탄")
            B.fill("#regKakao", "남탄k")
            B.click("#btnRegSave")
            B.wait_for_timeout(350)
            sB2 = reg_state(B)
            chipsB2 = chips(B)
            ok("★ 지운 단골을 다시 ＋ 단골 추가 하면 숨김이 풀려 다시 뜬다",
               sB2["chips"] == 7 and any(c["nm"] == "남탄" for c in chipsB2), [c["nm"] for c in chipsB2])
            ok("숨김 목록에서 남탄이 빠진다",
               not any(x["t"] == "남탄" for x in sB2["hidden"]), sB2["hidden"])
            ok("판매 내역은 여전히 6건", len(store(B)["entries"]) == 6, len(store(B)["entries"]))

            # ══════════════════════════════════════════════════════════════
            # C. 초기화 — 단골 0 · 씨앗 B 에서도 판매 내역·기억은 그대로
            # ══════════════════════════════════════════════════════════════
            B.click("#btnRegReset")
            B.wait_for_timeout(400)
            sC = reg_state(B)
            stC = store(B)
            mapsC = addrdb_maps(stC["addrdb"])
            ok("초기화 → 칩 0개 · 단골 저장소 0명", sC["chips"] == 0 and len(stC["regulars"]) == 0, sC)
            ok("초기화해도 판매 내역 6건 · 오늘 합계 57,000원 그대로",
               len(stC["entries"]) == 6 and sC["top"].replace(" ", "") == "57,000원", (len(stC["entries"]), sC["top"]))
            ok("초기화해도 주소록의 카톡 기억은 그대로 (왕자→공주 · 남탄→남탄k)",
               mapsC.get("왕자") == "공주" and mapsC.get("남탄") == "남탄k", mapsC)
            ok("숨김 목록에 7명이 모두 들어간다", len(sC["hidden"]) == 7, len(sC["hidden"]))
            ok("초기화 뒤 초기화 버튼 잠김", sC["resetDis"], sC)
            no_overflow(B, "1번 탭 390 초기화 뒤 (씨앗 B)")
            B.screenshot(path=os.path.join(PREVIEW, "shot5_after_reset_full_390.png"))

            # ══════════════════════════════════════════════════════════════
            # D. 320px — 수정 모드 줄(입력 2 + 저장 + 🗑️)이 화면 안
            # ══════════════════════════════════════════════════════════════
            ctxC = browser.new_context(viewport={"width": 320, "height": 720}, device_scale_factor=2,
                                       locale="ko-KR", timezone_id="Asia/Seoul", service_workers="block")
            ctxC.add_init_script(SEED_FULL)
            C = ctxC.new_page()
            C.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
            C.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
            fresh(C)
            no_overflow(C, "1번 탭 320 기본")
            head320 = C.evaluate("""() => {
              const r = (s) => { const el = document.querySelector(s); if (!el) return null;
                const b = el.getBoundingClientRect();
                return {x: Math.round(b.x), right: Math.round(b.right), h: Math.round(b.height), y: Math.round(b.y)}; };
              return { add: r('#btnAddReg'), edit: r('#btnRegEdit'), reset: r('#btnRegReset'), fold: r('#btnFoldReg'),
                       h: r('#secReg .sec-h') };
            }""")
            ok("320 — 단골 제목 줄이 한 줄(≤ 40px)이고 초기화·수정·접기 모두 화면 안",
               head320["h"]["h"] <= 40 and head320["add"]["right"] <= head320["edit"]["x"] + 1
               and head320["edit"]["right"] <= head320["reset"]["x"] + 1
               and head320["reset"]["right"] <= head320["fold"]["x"] + 1
               and head320["fold"]["right"] <= 312, head320)
            C.click("#btnRegEdit")
            C.wait_for_timeout(300)
            m320 = C.evaluate("""() => {
              const rows = Array.from(document.querySelectorAll('#regChips .reg-edit'));
              const ins = Array.from(document.querySelectorAll('#regChips .re-in'));
              const dels = Array.from(document.querySelectorAll('#regChips [data-act="reg-row-del"]'));
              return { rows: rows.length,
                       badIn: ins.filter(e => { const b = e.getBoundingClientRect(); return b.right > 320 || b.width < 40; }).length,
                       badDel: dels.filter(e => { const b = e.getBoundingClientRect(); return b.right > 320 || b.width < 20; }).length,
                       delW: dels.length ? Math.round(dels[0].getBoundingClientRect().width) : 0,
                       ven: (() => { const b = document.querySelector('#regChips').getBoundingClientRect();
                          return {right: Math.round(b.right), w: Math.round(b.width)}; })() };
            }""")
            ok("320 — 수정 줄의 입력칸·🗑️ 가 모두 화면 안 (넘침 0)", m320["badIn"] == 0 and m320["badDel"] == 0, m320)
            no_overflow(C, "1번 탭 320 수정 모드 (🗑️ 포함)")
            C.screenshot(path=os.path.join(SHOTS, "v8_320_edit.png"))

            C.click('#regChips .reg-edit[data-key="reg:r05"] [data-act="reg-row-del"]')
            C.wait_for_timeout(300)
            ok("320 — 🗑️ 로 아이 한 명만 지워지고 줄이 6개", len(edit_rows(C)) == 6, len(edit_rows(C)))
            no_overflow(C, "1번 탭 320 삭제 뒤")
            C.click("#btnRegEdit")
            C.wait_for_timeout(200)
            ok("C 콘솔 오류 0", not [e for e in errs if "favicon" not in e], [e for e in errs if "favicon" not in e][:5])
            ctxB.close()
            ctxC.close()

            ok("콘솔 오류 0 (전체)", not [e for e in errs if "favicon" not in e], [e for e in errs if "favicon" not in e][:5])
            browser.close()
    finally:
        srv.shutdown()

    json.dump({"results": results}, open(os.path.join(LOGS, "test_v8_result.json"), "w"), ensure_ascii=False, indent=1)
    bad = [r for r in results if not r[1]]
    print(f"\n=== {len(results) - len(bad)}/{len(results)} 통과 ===")
    if bad:
        print("실패:", [b[0] for b in bad])
        raise SystemExit(1)


if __name__ == "__main__":
    main()
