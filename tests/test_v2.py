#!/usr/bin/env python3
"""서리놀이터 정산서 v2 — 로컬 검사 (Playwright)

`?mock=1` 로 열어 클라우드(Firestore)는 쓰지 않고, v2 에서 새로 들어간 것만 본다.
  · 1번 탭 한 줄 4칸(카톡 비워도 등록) · 숫자 천원 단위 자동 변환
  · 3번 탭 고객별 산 상품 번호
  · 📒 기존 고객 주소 넣기 · 주소 자동 입력 · ⚠️ 주소 변경 · ✅ 확인
  · 주소록 저장 방식이 `seori.addrdb.v1`(한 덩어리) → `seori.addrdb.v1.<사람>`(사람별)로 옮겨졌는지
  · 390/320 가로 넘침 0 · 콘솔 오류 0

실행:
  LD_LIBRARY_PATH=/workspace/work/_libs/root/usr/lib/x86_64-linux-gnu \
    python3 tests/test_v2.py
"""
import functools
import http.server
import os
import sys
import threading
import traceback

from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PORT = 8813
BASE = f"http://127.0.0.1:{PORT}"
SHOTS = os.path.join(ROOT, "tests", "shots")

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


# 화면에 깔아 두는 자료 — 판매 10건 · 고객 주소 2건 · 옛 주소록 24명(한 덩어리 배열)
SEED = r"""
(() => {
  try {
    if (localStorage.getItem('seori.entry.v1.e01')) return;   // 이미 깔았으면 그대로 둔다
    localStorage.clear();
    const today = (() => {
      const d = new Date();
      return d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0') + '-' + String(d.getDate()).padStart(2, '0');
    })();
    const rows = [
      [1, '김영희', '미소', 10000], [2, 'ployploy', '', 15000], [3, 'kanya.n', '', 20000],
      [4, '김영희', '', 5000], [5, 'ployploy', '', 20000], [6, '김영희', '', 10000],
      [7, 'ployploy', '', 15000], [8, 'kanya.n', '', 20000], [9, '김영희', '', 20000],
      [10, '김영희', '', 15000]
    ];
    rows.forEach((r, i) => {
      localStorage.setItem('seori.entry.v1.e' + String(i + 1).padStart(2, '0'), JSON.stringify({
        id: 'e' + String(i + 1).padStart(2, '0'), no: r[0], date: today,
        tiktok: r[1], kakao: r[2], price: r[3], ts: today + 'T00:0' + (i % 10) + ':00.000Z'
      }));
    });
    const b64 = (s) => 'a' + btoa(unescape(encodeURIComponent(s))).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
    const addr = (alias, name, phone, a, confirmed) => {
      localStorage.setItem('seori.addr.v1.' + b64(alias), JSON.stringify({
        alias: alias, name: name, phone: phone, addr: a, confirmed: !!confirmed, src: 'manual', updatedAt: 1
      }));
    };
    addr('t:김영희', '김영희', '010-2345-6789', '(06234) 서울 강남구 테헤란로 123 4층', true);
    addr('t:ployploy', 'ployploy', '010-2222-3333', '(10110) 경기 김포시 김포한강로 55 102동 903호', true);

    // 옛 버전이 이 기기에만 쌓아 두던 주소록 (한 덩어리 배열)
    const db = [
      { name: '김영희', phone: '010-2345-0001', addr: '(06235) 서울 강남구 테헤란로 125 3층', ts: '2026-11-01T00:00:00.000Z' },
      { name: 'ployploy', phone: '010-2222-3333', addr: '(10110) 경기 김포시 김포한강로 55 102동 903호', ts: '2026-11-01T00:00:00.000Z' },
      { name: 'kanya.n', phone: '010-7777-1212', addr: '(10403) 경기 고양시 일산동구 중앙로 1305 201동 1502호', ts: '2026-11-01T00:00:00.000Z' },
      { name: 'ชมพู', phone: '010-3333-8888', addr: '(03045) 서울 종로구 자하문로 12 2층', ts: '2026-11-01T00:00:00.000Z' },
      { name: 'namtan_45', phone: '010-1234-5678', addr: '(06234) 서울 강남구 테헤란로 123 4층', ts: '2026-11-01T00:00:00.000Z' },
      { name: 'bam.b', phone: '010-9999-1010', addr: '(48058) 부산 해운대구 센텀중앙로 97 3층', ts: '2026-11-01T00:00:00.000Z' },
      { name: 'mint.m', phone: '010-4455-6677', addr: '(16488) 경기 수원시 팔달구 매산로 12', ts: '2026-11-01T00:00:00.000Z' },
      { name: 'tawan', phone: '010-8080-9090', addr: '(35234) 대전 서구 둔산로 100 405호', ts: '2026-11-01T00:00:00.000Z' },
      { name: 'nun.n', phone: '010-1212-3434', addr: '(61234) 광주 북구 첨단과기로 123', ts: '2026-11-01T00:00:00.000Z' },
      { name: 'fon.f', phone: '010-5656-7878', addr: '(28159) 충북 청주시 흥덕구 대농로 47', ts: '2026-11-01T00:00:00.000Z' },
      { name: 'koy.k', phone: '010-3131-4141', addr: '(41518) 대구 북구 칠곡중앙대로 320', ts: '2026-11-01T00:00:00.000Z' },
      { name: 'nanam', phone: '010-7373-8282', addr: '(14547) 경기 부천시 길주로 210 105동 801호', ts: '2026-11-01T00:00:00.000Z' },
      { name: 'ploy.ps', phone: '010-6060-5151', addr: '(22382) 인천 중구 공항로 424', ts: '2026-11-01T00:00:00.000Z' },
      { name: 'sunee', phone: '010-2424-3535', addr: '(34012) 충남 천안시 서북구 불당26로 55', ts: '2026-11-01T00:00:00.000Z' },
      { name: 'naen', phone: '010-9191-6262', addr: '(51154) 경남 창원시 의창구 중앙대로 151', ts: '2026-11-01T00:00:00.000Z' },
      { name: 'ice', phone: '010-4646-5757', addr: '(54930) 전북 전주시 완산구 홍산로 12', ts: '2026-11-01T00:00:00.000Z' },
      { name: 'mee', phone: '010-8585-9696', addr: '(24232) 강원 춘천시 중앙로 78', ts: '2026-11-01T00:00:00.000Z' },
      { name: 'ton', phone: '010-1747-2859', addr: '(63309) 제주 제주시 연삼로 100 3층', ts: '2026-11-01T00:00:00.000Z' },
      { name: 'apple', phone: '010-3958-5061', addr: '(31156) 충남 천안시 동남구 만남로 43', ts: '2026-11-01T00:00:00.000Z' },
      { name: 'jenny', phone: '010-6281-7483', addr: '(04524) 서울 중구 세종대로 110', ts: '2026-11-01T00:00:00.000Z' },
      { name: 'may', phone: '010-5061-8294', addr: '(08504) 서울 금천구 가산디지털로 130', ts: '2026-11-01T00:00:00.000Z' },
      { name: 'eye', phone: '010-7483-0617', addr: '(03925) 서울 마포구 월드컵북로 400', ts: '2026-11-01T00:00:00.000Z' },
      { name: 'dream', phone: '010-8294-9517', addr: '(07281) 서울 영등포구 여의대로 108', ts: '2026-11-01T00:00:00.000Z' },
      { name: 'bee', phone: '010-9517-2841', addr: '(10010) 경기 김포시 김포대로 100', ts: '2026-11-01T00:00:00.000Z' }
    ];
    localStorage.setItem('seori.addrdb.v1', JSON.stringify(db));
  } catch (e) {}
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
    return m


def ls(page, prefix):
    return page.evaluate(
        "p => Object.keys(localStorage).filter(k => k.indexOf(p) === 0).map(k => [k, localStorage.getItem(k)])",
        prefix,
    )


def card(page, name):
    return page.locator(f'#custList .cust:has(.cust-name:text-is("{name}"))')


def main():
    os.makedirs(SHOTS, exist_ok=True)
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
            page.goto(f"{BASE}/index.html?mock=1", wait_until="load")
            unlock(page)

            # ───────── 1. 옛 주소록 → 사람별 저장으로 옮겨졌는지 ─────────
            mig = page.evaluate("""() => ({
              legacyKey: localStorage.getItem('seori.addrdb.v1'),
              backup: (localStorage.getItem('seori.addrdb.legacy.v1') || '').length,
              docs: Object.keys(localStorage).filter(k => k.startsWith('seori.addrdb.v1.')),
              badge: document.querySelector('#dbCount') ? document.querySelector('#dbCount').textContent : ''
            })""")
            ok("옛 한 덩어리 주소록은 사람별 문서로 옮겨짐 (24명)", len(mig["docs"]) == 24, len(mig["docs"]))
            ok("옛 키(seori.addrdb.v1)는 비워짐", mig["legacyKey"] is None, mig["legacyKey"])
            ok("옛 원본은 지우지 않고 옆에 남겨 둠", mig["backup"] > 100, mig["backup"])
            ok("주소록 인원 표시 24명", mig["badge"].strip() == "24명", mig["badge"])
            first = page.evaluate("""() => {
              const k = Object.keys(localStorage).filter(k => k.startsWith('seori.addrdb.v1.'))[0];
              return JSON.parse(localStorage.getItem(k));
            }""")
            ok("사람별 문서에 이름·전화·주소·id 가 있음",
               bool(first) and all(first.get(x) for x in ("id", "name", "phone", "addr")), first)
            ok("사람별 문서 id = 이름에서 만든 고정값",
               page.evaluate("""() => {
                 const want = 'a' + btoa(unescape(encodeURIComponent('n:김영희'))).replace(/\\+/g,'-').replace(/\\//g,'_').replace(/=+$/,'');
                 return localStorage.getItem('seori.addrdb.v1.' + want) !== null;
               }"""), "김영희 문서 id")

            # ───────── 2. 1번 탭 한 줄 4칸 ─────────
            page.click('.tabbar .tb[data-tab="input"]')
            page.wait_for_timeout(250)
            box = page.evaluate("""() => {
              const r = document.querySelector('.oneline');
              const kids = Array.from(r.querySelectorAll('.in')).map(el => {
                const b = el.getBoundingClientRect();
                return {id: el.id, x: Math.round(b.x), y: Math.round(b.y), w: Math.round(b.width), h: Math.round(b.height)};
              });
              return {kids: kids};
            }""")
            ys = {k["y"] for k in box["kids"]}
            ok("한 줄 4칸 — 네 칸이 한 줄", len(ys) == 1 and len(box["kids"]) == 4, box["kids"])
            ok("한 줄 4칸 — 이름·카톡·가격 칸 80px 이상",
               all(k["w"] >= 80 for k in box["kids"] if k["id"] != "inpNo"), box["kids"])

            # 카톡 비우고 등록
            page.fill("#inpNo", "11")
            page.fill("#inpTikTok", "카톡없음")
            page.fill("#inpKakao", "")
            page.fill("#inpPrice", "12")
            page.click("#btnSubmit")
            page.wait_for_timeout(300)
            ok("카톡 비워도 등록됨", page.inner_text("#todayCount") == "11건", page.inner_text("#todayCount"))
            msg = page.text_content("#inputMsg") or ""
            ok("등록 안내에 12,000원", "12,000원" in msg, msg)

            # ───────── 3. 천원 단위 자동 변환 ─────────
            page.fill("#inpNo", "12")
            page.fill("#inpTikTok", "천원")
            page.fill("#inpPrice", "5")
            page.click("#inpNo")            # blur
            page.wait_for_timeout(200)
            ok("5 → 5,000 (칸 나갈 때)", page.input_value("#inpPrice") == "5,000", page.input_value("#inpPrice"))
            ok("변환 칩이 금색으로 켜짐", "5,000원" in page.inner_text("#kChip"), page.inner_text("#kChip"))
            page.click("#btnSubmit")
            page.wait_for_timeout(300)
            price = page.evaluate("""() => {
              const k = Object.keys(localStorage).filter(k => k.startsWith('seori.entry.v1.'));
              const row = k.map(x => JSON.parse(localStorage.getItem(x))).filter(e => e.no === 12 && e.tiktok === '천원');
              return row.length ? row[0].price : null;
            }""")
            ok("등록된 가격은 5000", price == 5000, price)

            page.fill("#inpPrice", "15")
            page.click("#inpNo")
            page.wait_for_timeout(150)
            ok("15 → 15,000", page.input_value("#inpPrice") == "15,000", page.input_value("#inpPrice"))
            page.fill("#inpPrice", "5,000")
            page.click("#inpNo")
            page.wait_for_timeout(150)
            ok("5,000 은 그대로", page.input_value("#inpPrice") == "5,000", page.input_value("#inpPrice"))
            page.fill("#inpPrice", "")
            no_overflow(page, "탭1 · 390px")

            # ───────── 4. 3번 탭 — 상품 번호 · 주소 자동 입력 · 변경 확인 ─────────
            page.click('.tabbar .tb[data-tab="customers"]')
            page.wait_for_timeout(500)
            no_overflow(page, "탭3 · 390px")
            cards = page.evaluate("""() => Array.from(document.querySelectorAll('#custList .cust')).map(c => ({
              name: c.querySelector('.cust-name').textContent,
              nos: Array.from(c.querySelectorAll('.cust-nos .cn')).map(x => x.textContent.trim()),
              phone: (c.querySelector('[data-f="phone"]') || {}).value || '',
              addr: (c.querySelector('[data-f="addr"]') || {}).value || '',
              warn: (c.querySelector('.awarn .aw-t b') || {}).textContent || '',
              tag: (c.querySelector('.ad-tag') || {}).textContent || ''
            }))""")
            kim = [c for c in cards if c["name"] == "김영희"][0]
            kanya = [c for c in cards if c["name"] == "kanya.n"][0]
            ploy = [c for c in cards if c["name"] == "ployploy"][0]
            ok("산 상품 번호가 카드에 보임 (#1·5,000 같은 표시)",
               all("#" in n for n in kim["nos"]) and len(kim["nos"]) == 5, kim["nos"])
            ok("산 상품 표시에 금액도 같이", any("(" in n and ")" in n for n in kim["nos"]), kim["nos"])
            ok("주소록에 있던 새 고객 — 주소가 자동 입력됨", "고양시" in kanya["addr"], kanya)
            ok("주소가 바뀐 고객 — ⚠️ 주소 변경 · 확인 필요", "주소 변경" in kim["warn"], kim["warn"])
            ok("같은 주소 고객 — ✅ 확인됨", "확인됨" in ploy["tag"], ploy)
            warn0 = page.inner_text("#custWarn")
            ok("확인 필요 수 표시", "확인 필요" in warn0 and "2" in warn0, warn0)

            # ✅ 확인 → 기준값이 주소록에 저장된다
            card(page, "김영희").locator("[data-act=\"ok-addr\"]").click()
            page.wait_for_timeout(500)
            kim2 = page.evaluate("""() => {
              const c = Array.from(document.querySelectorAll('#custList .cust')).find(x => x.querySelector('.cust-name').textContent === '김영희');
              return {warn: (c.querySelector('.awarn .aw-t b') || {}).textContent || '',
                      tag: (c.querySelector('.ad-tag') || {}).textContent || ''};
            }""")
            ok("✅ 확인 누르면 확인됨으로 바뀜", "확인됨" in kim2["tag"] and "주소 변경" not in kim2["warn"], kim2)
            warn1 = page.inner_text("#custWarn")
            ok("확인 필요 수가 하나 줄어듦", "확인 필요 1" in warn1, warn1)

            saved = page.evaluate("""() => {
              const want = 'a' + btoa(unescape(encodeURIComponent('n:김영희'))).replace(/\\+/g,'-').replace(/\\//g,'_').replace(/=+$/,'');
              const raw = localStorage.getItem('seori.addrdb.v1.' + want);
              const a = 'a' + btoa(unescape(encodeURIComponent('t:김영희'))).replace(/\\+/g,'-').replace(/\\//g,'_').replace(/=+$/,'');
              const addrs = localStorage.getItem('seori.addr.v1.' + a);
              return {db: raw ? JSON.parse(raw) : null, addrs: addrs ? JSON.parse(addrs) : null};
            }""")
            ok("주소록 기준값이 확인한 주소로 갱신됨",
               saved["db"] and "테헤란로 123" in saved["db"]["addr"], saved["db"])
            ok("고객 주소 문서도 confirmed=true 로 저장됨",
               saved["addrs"] and saved["addrs"]["confirmed"] is True, saved["addrs"])
            ok("고객 주소 문서에 src·updatedAt 도 있음",
               saved["addrs"] and saved["addrs"].get("src") == "db" and saved["addrs"].get("updatedAt"), saved["addrs"])

            # ───────── 5. 📒 기존 고객 주소 넣기 ─────────
            page.click("#btnAddrDB")
            page.wait_for_timeout(350)
            ok("📒 시트가 열림", page.is_visible("#dbSheet"))
            page.fill("#dbText", "새손님A\t010-1111-2222\t(06234) 서울 강남구 테헤란로 1\n"
                                 "새손님B\t010-3333-4444\t(48058) 부산 해운대구 센텀중앙로 2\n"
                                 "김영희\t010-2345-6789\t(06234) 서울 강남구 테헤란로 123 4층")
            page.wait_for_timeout(700)
            prev = page.inner_text("#dbSum")
            ok("붙여넣기 미리보기 (새로 2 · 그대로 1)", "새로 2" in prev and "그대로 1" in prev, prev)
            page.click("#dbApply")
            page.wait_for_timeout(600)
            badge = page.inner_text("#dbCount")
            ok("주소록 26명 (2명 늘어남)", "26명" in badge, badge)
            ok("새로 넣은 주소는 사람별 문서로 저장",
               len(ls(page, "seori.addrdb.v1.")) == 26, len(ls(page, "seori.addrdb.v1.")))

            # 새로 넣은 손님 이름으로 주문 → 자동 입력 + 📒 안내
            page.click('.tabbar .tb[data-tab="input"]')
            page.wait_for_timeout(200)
            page.fill("#inpNo", "20")
            page.fill("#inpTikTok", "새손님A")
            page.fill("#inpPrice", "9")
            page.click("#btnSubmit")
            page.wait_for_timeout(300)
            ok("주소록에 있는 이름으로 등록하면 📒 안내", "📒" in (page.text_content("#inputMsg") or ""),
               page.text_content("#inputMsg"))
            page.click('.tabbar .tb[data-tab="customers"]')
            page.wait_for_timeout(500)
            a_phone = card(page, "새손님A").locator('[data-f="phone"]').input_value()
            a_addr = card(page, "새손님A").locator('[data-f="addr"]').input_value()
            ok("새 손님 카드에 주소가 자동 입력됨", "010-1111-2222" in a_phone and "테헤란로 1" in a_addr,
               [a_phone, a_addr])
            no_overflow(page, "탭3 · 390px (주소록 넣은 뒤)")
            page.screenshot(path=os.path.join(SHOTS, "v2_tab3_390.png"))

            # ───────── 6. 새로고침 뒤에도 남아 있음 ─────────
            page.locator("#dbSheet").evaluate("el => el.hidden = true")
            page.reload(wait_until="load")
            unlock(page)
            page.click('.tabbar .tb[data-tab="customers"]')
            page.wait_for_timeout(600)
            ok("새로고침해도 주소록 26명", "26명" in page.inner_text("#dbCount"), page.inner_text("#dbCount"))
            ok("새로고침해도 확인됨 유지",
               "확인됨" in page.evaluate("""() => {
                 const c = Array.from(document.querySelectorAll('#custList .cust')).find(x => x.querySelector('.cust-name').textContent === '김영희');
                 return (c.querySelector('.ad-tag') || {}).textContent || '';
               }"""))

            # ───────── 7. 320px ─────────
            page.set_viewport_size({"width": 320, "height": 720})
            page.wait_for_timeout(400)
            no_overflow(page, "탭3 · 320px")
            page.click('.tabbar .tb[data-tab="input"]')
            page.wait_for_timeout(300)
            no_overflow(page, "탭1 · 320px")
            small = page.evaluate("""() => {
              const r = document.querySelector('.oneline');
              const kids = Array.from(r.querySelectorAll('.in')).map(el => {
                const b = el.getBoundingClientRect();
                return {id: el.id, y: Math.round(b.y), w: Math.round(b.width)};
              });
              return kids;
            }""")
            ok("320px 에서도 한 줄 4칸", len({k["y"] for k in small}) == 1, small)
            page.screenshot(path=os.path.join(SHOTS, "v2_tab1_320.png"))

            real = [e for e in errs if "favicon" not in str(e).lower()]
            ok("콘솔 오류 0건", len(real) == 0, real[:5])
            browser.close()
    except Exception:
        traceback.print_exc()
        ok("검사 실행", False, "예외 발생")
    finally:
        srv.shutdown()

    passed = sum(1 for _, c, _ in results if c)
    print(f"\n=== {passed}/{len(results)} 통과 ===")
    for n, c, d in results:
        if not c:
            print("  FAIL:", n, d)
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
