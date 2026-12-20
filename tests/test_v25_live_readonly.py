#!/usr/bin/env python3
"""서리놀이터 v25 — 배포 주소 읽기 전용 검사

· 라이브 index.html · sw.js md5 = 로컬 파일 md5 (v25 그대로 서빙되는지)
· 라이브 sw.js 캐시 seori-sales-v25 · v25 마커 (CS 확인 보드 · cs_items · 아줌마 전달용 · 2차 확인 모달)
  · v24 원클릭전송/⬇️/콜라주 UI 제거 · v23 AI CS 보드 코드 보존 마커
· 운영 Firestore(dream-karrot-shop shops/seori) 쓰기 차단(Write/:commit/PATCH/DELETE 요청 abort)
  + 앞뒤 문서 스냅샷(운영 전체, cs_items 포함) 그대로인지 JS SDK 읽기 전용으로 확인 (쓰기 0)
· 비밀번호 1515 로 열어 읽기만 — 데이터를 바꾸는 버튼(해결·보류·삭제·전체 삭제·공유 복사·등록·초기화)은 누르지 않는다
· 390px 운영 — 3번 탭 → 🤖 AI CS·발송요청 → CS 확인 보드(운영 cs_items 상태 그대로: 지금 0건이면 빈 화면) · 넘침 0 · 스크린샷
· 390px · 320px 라이브 `?v=25&mock=1` (배포된 빌드에 16명 검사 자료 시드 — 운영 Firestore 무관) —
  보드 카드 · 2차 확인 모달 · 해결 완료 뒤(필터·안내 띠) · 넘침/잘림 0 · 스크린샷

실행:
  LD_LIBRARY_PATH=/workspace/.pwlibs/root/usr/lib/x86_64-linux-gnu:/workspace/.pwlibs/root/usr/lib \\
    python3 tests/test_v25_live_readonly.py
"""
import base64
import hashlib
import io
import json
import os
import sys
import time

from PIL import Image, ImageDraw
from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from altkey import alternate_key  # noqa: E402

URL = "https://jiwoncap1516-creator.github.io/seori-sales/"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PREVIEW = os.path.join(ROOT, "_test", "v25_live")
LOGS = os.path.join(ROOT, "tests", "logs")
COLS = ["entries", "regulars", "addrs", "addrdb", "hiddenCards", "archives", "photo_items", "ai_send_queue", "ai_cs_board", "cs_items"]
BIZ = "https://business.kakao.com/space/10180313/channel/_rxlxaxln/chats"
results = []
os.makedirs(PREVIEW, exist_ok=True)
os.makedirs(LOGS, exist_ok=True)

PEOPLE = [
    ("cs1", 1, "다솜", "다솜정임순", ["네고 요청 (진도 머플러 3.5 → 3.0)", '새벽 1:17 "답이 없으시네요" 재촉'], "12/20 01:17"),
    ("cs2", 2, "마미", "조혜경마미", ['"0.5" 주문 후 정산서 요청', "보낸 메시지 삭제됨 · 답 없음"], "12/19 19:32"),
    ("cs3", 3, "~💞마돈나", "김제남", ["입금 · 킵 요청", "답 없음"], "12/19 23:16"),
    ("cs4", 4, "딸기", "딸기박매경", ["합배(5.1) · 한 번 더 킵 문의", "답 없음"], "12/19 20:22"),
    ("cs5", 5, "W,SUN", "wsun이우선", ["킵 요청", "답 없음"], "12/19 20:02"),
    ("cs6", 6, "아리산", "아리산김종금", ["가디건 가슴둘레 재기 요청", "핑크 작음 문의 · 아직 답 없음"], "12/19 19:54"),
    ("cs7", 7, "제퍼링", "* 제니퍼~리✨", ["입금 후 바로배송 요청", "답 없음"], "12/19 19:44"),
    ("cs8", 8, "라미", "라미장한솔", ["네고 문의 + 추가 1.0 · 3.0 주문", "답 없음"], "12/19 19:41"),
    ("cs9", 9, "서바이버", "서바이버이경옥", ["33,000원 입금 (캡쳐 없음) · 배송 요청", "답 없음"], "12/19 19:35"),
    ("cs10", 10, "이가을", "이가을", ["추가 주문 사진 5장 + 78,000원 입금확인증", "답 없음"], "12/19 19:12"),
    ("cs11", 11, "겨울", "윤은경겨울", ["추가 주문 0.5 · 1.0", "답 없음"], "12/19 18:52"),
    ("cs12", 12, "쑥로또", "쑥~~~♥로또한명숙", ["사진 5장 추가 주문 0.4 · 0.5", "답 없음"], "12/19 18:52"),
    ("cs13", 13, "인간수면제", "김혜경인간수면제", ["합배 가능한지 문의 + 45,000원 입금", "답 없음"], "12/19 17:55"),
    ("cs14", 14, "엉뚱이", "문경원엉뚱이", ["신규 0.5 · 사진 · 입금", "답 없음"], "12/19 17:10"),
    ("cs15", 15, "강현희", "강현희", ["0.5 입금완료 · 합배 가능한지 문의", "답 없음"], "12/19 17:02"),
    ("cs16", 16, "일광화", "김정미일광화", ["1.0 입금완료 · 합배 문의", "답 없음"], "12/19 17:00"),
]
CAPTURES = {}


def ok(name, cond, detail=""):
    results.append((name, bool(cond), detail))
    print(("PASS " if cond else "FAIL ") + name + (("  — " + str(detail)[:600]) if detail and not cond else ""))


def wait_until(fn, timeout=20000, step=300):
    end = time.time() + timeout / 1000
    while time.time() < end:
        try:
            if fn():
                return True
        except Exception:  # noqa: BLE001
            pass
        time.sleep(step / 1000)
    return False


def unlock(page, pin="1515"):
    page.wait_for_timeout(1200)
    if page.evaluate("() => !document.querySelector('#pinGate') || document.querySelector('#pinGate').hidden"):
        return True
    for d in pin:
        page.click(f'#keypad .key[data-k="{d}"]')
    page.click("#pinOk")
    return wait_until(lambda: page.evaluate("() => document.querySelector('#pinGate').hidden"), 20000)


def tab(page, name, wait=800):
    page.click(f".tabbar .tb[data-tab='{name}']")
    page.wait_for_timeout(wait)


def make_captures():
    for (id_, order, tk, kk, cs, last) in PEOPLE:
        im = Image.new("RGB", (390, 900), (236, 240, 245))
        dr = ImageDraw.Draw(im)
        dr.rectangle([20, 40 + (order % 5) * 30, 360, 140 + (order % 5) * 30], fill=(254, 229, 0))
        dr.rectangle([20, 200, 300, 380], fill=(255, 255, 255))
        dr.text((30, 210), "%s capture %d" % (kk, order), fill=(40, 40, 40))
        for y in range(420, 880, 60):
            dr.rectangle([20, y, 360, y + 30], fill=(215, 225, 235))
        buf = io.BytesIO()
        im.save(buf, "JPEG", quality=42)
        CAPTURES[id_] = "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()


def seed_script():
    items = []
    for (id_, order, tk, kk, cs, last) in PEOPLE:
        items.append({"id": id_, "date": "__TODAY__", "order": order, "tiktok": tk, "kakao": kk,
                      "cs": cs, "last": last, "capture": CAPTURES[id_], "status": "open",
                      "held": False, "heldAt": 0, "doneAt": 0,
                      "createdAt": 1700000000000 + order, "updatedAt": 1700000000000 + order})
    js = json.dumps(items, ensure_ascii=False)
    return """
(function(){
  try { if (sessionStorage.getItem('__v25_live_seeded')) return; sessionStorage.setItem('__v25_live_seeded', '1'); } catch (e) {}
  try { localStorage.clear(); } catch (e) {}
  var d = new Date();
  function p2(n){ return (n < 10 ? '0' : '') + n; }
  var TODAY = d.getFullYear() + '-' + p2(d.getMonth() + 1) + '-' + p2(d.getDate());
  var items = %s;
  var out = {};
  items.forEach(function(it){ if (it.date === '__TODAY__') it.date = TODAY; out[it.id] = it; });
  localStorage.setItem('seori.cs.mock.v1', JSON.stringify(out));
  localStorage.setItem('seori.dayclose.v1.recs', '[]');
})();
""" % js


def board_state(page):
    return page.evaluate(r"""() => {
      const t = (el) => el ? el.textContent.replace(/\s+/g, ' ').trim() : '';
      const q = (s) => document.querySelector(s);
      const qa = (s) => [...document.querySelectorAll(s)];
      return {
        open: q('#csBoard') ? !q('#csBoard').hidden : false,
        title: t(q('#csbTitle')), delAll: t(q('#csbDelAll')), share: t(q('#csbShare')),
        prog: t(q('#csbProgTxt')), pills: qa('#csbPills .csb-pill').length,
        segHidden: q('#csbSeg') ? q('#csbSeg').hidden : null, segTodo: t(q('#csbSegTodo')), segDone: t(q('#csbSegDone')),
        cardId: q('#csbStage .csb-card') ? q('#csbStage .csb-card').getAttribute('data-id') : '',
        who: t(q('#csbStage .csb-who')), main: t(q('#csbStage .csb-main')), last: t(q('#csbStage .csb-last')),
        chip: t(q('#csbStage .csb-chip')), empty: t(q('#csbStage .csb-emptybox')),
        bar: qa('#csbBar .csb-btn').map(b => t(b)),
        notice: q('#csbNotice') && !q('#csbNotice').hidden ? t(q('#csbNotice')) : '',
        delConfirm: q('#csbDelConfirm') ? !q('#csbDelConfirm').hidden : false,
        delAllConfirm: q('#csbDelAllConfirm') ? !q('#csbDelAllConfirm').hidden : false,
        delAllTitle: t(q('#csbDelAllTitle')),
        aiSheetOpen: q('#aiCsSheet') ? !q('#aiCsSheet').hidden : false,
        aiCount: t(q('#aiCsCount')),
        over: (() => { const de = document.documentElement; return { sw: de.scrollWidth, iw: window.innerWidth }; })()
      };
    }""")


def layout(page, w):
    return page.evaluate(r"""(w) => {
      const q = (s) => document.querySelector(s);
      const qa = (s) => [...document.querySelectorAll(s)];
      const t = (el) => el ? el.textContent.replace(/\s+/g, ' ').trim() : '';
      const over = [], clipped = [];
      qa('#csBoard *').forEach(el => {
        const b = el.getBoundingClientRect();
        if (b.width === 0 || b.height === 0) return;
        if (getComputedStyle(el).visibility === 'hidden') return;
        if (el.closest('[hidden]')) return;
        if (b.right > window.innerWidth + 1.5 && !el.closest('.csb-pills.many')) over.push((el.id ? '#' + el.id : el.className || el.tagName) + ':' + Math.round(b.right));
        const cs = getComputedStyle(el);
        if (el.children.length === 0 && (el.textContent || '').trim() && cs.whiteSpace === 'nowrap' && el.scrollWidth > el.clientWidth + 0.5 && !el.closest('.csb-pills.many'))
          clipped.push((el.id ? '#' + el.id : (el.className || el.tagName)) + ':' + t(el).slice(0, 24) + ' sw' + el.scrollWidth + '/cw' + el.clientWidth);
      });
      const rb = (el) => el.getBoundingClientRect();
      const brand = q('.csb-brand'), delAll = q('#csbDelAll'), share = q('#csbShare'), x = q('#csbClose');
      const noOverlap = rb(brand).right <= rb(delAll).left + 0.5 && rb(delAll).right <= rb(share).left + 0.5 && rb(share).right <= rb(x).left + 0.5 && rb(x).right <= window.innerWidth - 1;
      const card = q('#csbStage .csb-card'), stage = q('#csbStage'), bar = q('#csbBar');
      const cardFits = !card || !bar || (rb(card).bottom <= rb(stage).bottom + 1.5 && (bar.children.length === 0 || rb(card).bottom <= rb(bar).top + 1.5));
      return {
        sw: document.documentElement.scrollWidth, iw: window.innerWidth, over: over.slice(0, 8), clipped: clipped.slice(0, 8),
        noOverlap, cardFits,
        bar: qa('#csbBar .csb-btn').map(b => ({ id: b.id, w: Math.round(rb(b).width), h: Math.round(rb(b).height), y: Math.round(rb(b).y), sw: b.scrollWidth, cw: b.clientWidth }))
      };
    }""", w)


SDK_INIT_JS = r"""async (conf) => {
  const appMod = await import('https://www.gstatic.com/firebasejs/11.6.1/firebase-app.js');
  const authMod = await import('https://www.gstatic.com/firebasejs/11.6.1/firebase-auth.js');
  const fsMod = await import('https://www.gstatic.com/firebasejs/11.6.1/firebase-firestore.js');
  const app = appMod.getApps().length ? appMod.getApp() : appMod.initializeApp({ apiKey: conf.key, authDomain: conf.project + '.firebaseapp.com', projectId: conf.project });
  const auth = authMod.getAuth(app);
  if (!auth.currentUser) await authMod.signInAnonymously(auth);
  window.__sdk = { fsMod: fsMod, db: fsMod.getFirestore(app) };
  return true;
}"""
SDK_SNAPSHOT_JS = r"""async ([cols, cfgs]) => {
  const { fsMod, db } = window.__sdk;
  const out = {};
  for (const col of cols) {
    try {
      const snap = await fsMod.getDocs(fsMod.collection(db, 'shops', 'seori', col));
      snap.forEach(d => { out[col + '|' + d.id] = d.data(); });
    } catch (e) { out[col + '|__error'] = String(e); }
  }
  for (const c of cfgs) {
    try {
      const s = await fsMod.getDoc(fsMod.doc(db, 'shops', 'seori', 'config', c));
      out['config|' + c] = s.exists() ? s.data() : null;
    } catch (e) { out['config|' + c + '__error'] = String(e); }
  }
  return out;
}"""


def snapshot_prod(b, key):
    ctx = b.new_context(viewport={"width": 400, "height": 400})
    pg = ctx.new_page()
    try:
        pg.goto(URL + "manifest.webmanifest?livecheck=" + str(int(time.time())), wait_until="load", timeout=60000)
        pg.evaluate(SDK_INIT_JS, {"key": key, "project": "dream-karrot-shop"})
        snap = pg.evaluate(SDK_SNAPSHOT_JS, [COLS, ["dayclose", "auth", "shopinfo", "prices", "reghidden"]])
        return snap
    finally:
        ctx.close()


def snap_md5(snap):
    return hashlib.md5(json.dumps(snap, sort_keys=True, ensure_ascii=False, default=str).encode("utf-8")).hexdigest()


def main():
    make_captures()
    errs, blocked, requests_seen = [], [], []
    key = alternate_key(ROOT)
    local_index = open(os.path.join(ROOT, "index.html"), "rb").read()
    local_sw = open(os.path.join(ROOT, "sw.js"), "rb").read()
    md5_local_index = hashlib.md5(local_index).hexdigest()
    md5_local_sw = hashlib.md5(local_sw).hexdigest()
    st = {}

    def guard(route):
        req = route.request
        u, mth = req.url, req.method
        if "firestore.googleapis.com" in u or ("firebase" in u and "googleapis.com" in u):
            requests_seen.append(mth + " " + u.split("?")[0][-80:])
            is_write = (mth in ("PUT", "PATCH", "DELETE") or ":commit" in u or "/Write/" in u
                        or "/Write?" in u or ":batchWrite" in u)
            if is_write:
                blocked.append(mth + " " + u[:160])
                route.abort()
                return
        route.continue_()

    with sync_playwright() as p:
        b = p.chromium.launch(args=["--no-sandbox"])
        before = snapshot_prod(b, key) if key else {}
        ok("운영 shops/seori 스냅샷(읽기 전용) — 문서 수 · cs_items N건",
           isinstance(before, dict) and len(before) > 0 and not any(k.endswith("__error") for k in before),
           [k for k in before if k.endswith("__error")][:3])
        st["prod_before_n"] = len(before)
        st["prod_cs_items_before"] = sorted(k for k in before if k.startswith("cs_items|"))

        # ══════════ 1. 라이브 운영 페이지 — 읽기 전용 ══════════
        ctx = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                            locale="ko-KR", timezone_id="Asia/Seoul", service_workers="block")
        page = ctx.new_page()
        page.route("**/*", guard)
        page.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
        page.goto(URL + "?v=25&livecheck=" + str(int(time.time())), wait_until="load", timeout=60000)
        page.wait_for_timeout(1500)

        src = page.evaluate("""async () => {
            const r = await fetch('./index.html?livecheck=' + Date.now(), {cache: 'no-store'});
            return r.ok ? await r.text() : ('HTTP ' + r.status);
        }""") or ""
        sw_txt = page.evaluate("""async () => {
            const r = await fetch('./sw.js?livecheck=' + Date.now(), {cache: 'no-store'});
            return r.ok ? await r.text() : ('HTTP ' + r.status);
        }""") or ""
        ok("★ GitHub Pages index.html md5 = 로컬 index.html md5 (v25 그대로 서빙)",
           hashlib.md5(src.encode("utf-8")).hexdigest() == md5_local_index,
           {"live": hashlib.md5(src.encode("utf-8")).hexdigest(), "local": md5_local_index})
        ok("★ GitHub Pages sw.js md5 = 로컬 sw.js md5",
           hashlib.md5(sw_txt.encode("utf-8")).hexdigest() == md5_local_sw,
           {"live": hashlib.md5(sw_txt.encode("utf-8")).hexdigest(), "local": md5_local_sw})
        ok("라이브 sw.js 캐시 = seori-sales-v25 · 옛 v24~v14 캐시 없음 · 아이콘 ?v=14 ASSETS 유지",
           "const CACHE = 'seori-sales-v25';" in sw_txt
           and all(f"seori-sales-v{n}" not in sw_txt for n in (24, 23, 22, 21, 20, 19, 18, 17, 16, 15, 14))
           and all((f"'./{f}?v=14'") in sw_txt for f in
                   ["manifest.webmanifest", "icon-192.png", "icon-512.png", "icon-512-maskable.png", "icon-180.png"]),
           sw_txt[:300])
        ok("★ 라이브 index.html 이 v25 — data-ver · app-version · CS 확인 보드 마커(헤더·필터·알약·카드·3칸 바·2차 확인 모달·확대·전달용)",
           all(s in src for s in [
               'data-ver="v25"', '<meta name="app-version" content="v25">', "서리놀이터 정산서 v25",
               'id="csBoard"', 'id="csbTitle">서리놀이터 CS 확인', 'id="csbDelAll">🗑️ 전체 삭제', 'id="csbShare">📤 아줌마 전달용',
               'id="csbSeg"', 'id="csbPills"', 'id="csbPrev"', 'id="csbNext"', 'id="csbZoom"', 'id="csbShareSheet"',
               "var CS_COL = 'cs_items';", "function csWatch()", "function csOpenBoard()",
               "function csSolve(", "function csHold(", "function csForceDelete(", "function csDeleteAllToday(", "function csUndoDone(",
               "이 CS 건을 해결하지 않고 삭제할까요?", "오늘 CS 건(", "을 전부 삭제할까요?", "미해결로 되돌리기", "보류·다음", "해결 완료 → 다음",
               ".csb-btn.skip{flex:0 0 108px", ".csb-btn.del{flex:0 0 52px", ".csb-btn.done{flex:1 1 auto"
           ]), "")
        ok("★ 라이브 v25 — v24 기능 마커 유지 (원클릭전송 · ⬇️ 사진만 다운로드 3칸 · 콜라주 UI 제거 · ui_state phOpen/stmtSel/cjSel · pageshow)",
           all(s in src for s in [
               ".sendrow{display:grid;grid-template-columns:minmax(0,1fr) 48px minmax(0,1fr);gap:6px;",
               'data-act="oneclick-send"', 'data-act="photo-download"', "function oneClickJobsOf(", "setTimeout(step, 650)",
               "function photoDownloadOnly(g, btn)", "function uiSaveNowWithScroll(", "phOpen: uiTrueKeys(PH_OPEN)",
               "stmtSel: uiTrueKeys(stmtSel)", "cjSel: uiTrueKeys(cjSel)", "window.addEventListener('pageshow'"
           ]) and "+ collageBtnHtml(g, n)" not in src and "+ collageResultHtml(g)" not in src, "")
        ok("★ 라이브 v25 — v23 AI CS·발송요청 보드 보존 (#aiCsSheet · AICS_COL · 차단 없는 빈 보드의 정리 보기 버튼) · v22 BIZ_URL",
           all(s in src for s in ['id="aiCsSheet"', 'id="aiCsBody"', 'id="aiShare"', "var AICS_COL = 'ai_cs_board';",
                                  "function openAiCs()", "csbLegacyAi", f"var BIZ_URL = '{BIZ}';", "var AI_COL = 'ai_send_queue';"]), "")

        opened = unlock(page)
        ok("운영 비밀번호 1515 로 열린다 (읽기만 — 데이터를 바꾸는 버튼은 누르지 않음)", opened,
           page.text_content("#pinMsg") if not opened else "")
        if opened:
            page.wait_for_timeout(1800)
            tab(page, "customers", 900)
            prod_cs_n = len(st["prod_cs_items_before"])
            page.click("#btnAiCs")
            page.wait_for_timeout(700)
            s = board_state(page)
            ok("★ 390 운영 3번 탭 → 🤖 AI CS·발송요청 → CS 확인 보드 열림 (서리놀이터 CS 확인 · 전체 삭제 · 아줌마 전달용)",
               s["open"] and s["title"] == "서리놀이터 CS 확인" and s["delAll"] == "🗑️ 전체 삭제" and s["share"] == "📤 아줌마 전달용", s)
            if prod_cs_n == 0:
                ok("390 운영 보드 — 운영 cs_items 0건이라 빈 화면(남은 CS가 없어요) · 전체 삭제 비활성 · 넘침 0",
                   "남은 CS가 없어요" in s["empty"] and "오늘 아침 미답변 CS가 생기면 여기에 표시돼요" in s["empty"]
                   and s["over"]["sw"] <= 390, s)
            else:
                ok("390 운영 보드 — 운영 cs_items %d건을 실시간으로 읽어 표시 · 알약 %d · 첫 카드 id %s · 넘침 0" % (prod_cs_n, s["pills"], s["cardId"]),
                   s["prog"] and "미해결" in s["prog"] and s["pills"] >= 1 and s["cardId"] != "" and s["over"]["sw"] <= 390, s)
            l0 = layout(page, 390)
            ok("390 운영 보드 레이아웃 — 가로 넘침 0 · 글자 잘림 0 · 헤더 겹침 0 · [보드 전체 폭 %d]" % l0["iw"],
               l0["sw"] <= 390 and not l0["over"] and not l0["clipped"] and l0["noOverlap"], l0)
            prod_shot = os.path.join(PREVIEW, "live_v25_390_cs_board_prod.png")
            page.screenshot(path=prod_shot)
            print("SHOT", prod_shot)
            if prod_cs_n == 0:
                ok("390 운영 빈 보드에 🤖 AI CS·발송요청 정리 보기 버튼", "🤖 AI CS·발송요청 정리 보기" in s["empty"], s["empty"])
                page.click("#csbLegacyAi")
                page.wait_for_timeout(500)
                s2 = board_state(page)
                ok("🤖 AI CS·발송요청 정리 보기 → 보드 닫히고 기존 #aiCsSheet 열림 (읽기만)",
                   not s2["open"] and s2["aiSheetOpen"], (s2["open"], s2["aiSheetOpen"]))
                page.click("#aiCsX")
                page.wait_for_timeout(300)
            else:
                cap = page.evaluate(r"""() => { const img = document.querySelector('#csbStage .csb-frame img'); return img ? img.getAttribute('src').slice(0, 30) : ''; }""")
                ok("390 운영 보드 첫 카드 — 캡처본 이미지(dataURL) 표시", cap.startswith("data:image/"), cap)
                if prod_cs_n == 16:
                    ok("390 운영 보드 첫 카드 = 오늘 8시 캡처 다솜 (틱톡 다솜 · 카톡 다솜정임순 · 1 / 16명 · 미해결 16건)",
                       s["prog"] == "1 / 16명·미해결 16건" and s["cardId"] == "cs_20261220_01"
                       and s["who"] == "틱톡다솜·카톡다솜정임순" and s["main"] == "네고 요청 (진도 머플러 3.5 → 3.0)", s)
                page.click("#csbCapFrame")          # 캡처 크게 보기 (읽기만)
                page.wait_for_timeout(400)
                z = board_state(page)
                ok("390 운영 보드 — 캡처본 누르면 전체 확대 모달 (제목 · 전체 1장)", z["delConfirm"] is False
                   and page.evaluate("() => { const z = document.querySelector('#csbZoom'); return !z.hidden && document.querySelectorAll('#csbZmBody img').length === 1; }"),
                   page.evaluate("() => document.querySelector('#csbZmTitle') ? document.querySelector('#csbZmTitle').textContent : ''"))
                pz = os.path.join(PREVIEW, "live_v25_390_cs_board_prod_zoom.png")
                page.screenshot(path=pz); print("SHOT", pz)
                page.click("#csbZmClose")
                page.wait_for_timeout(250)
                page.click("#csbClose")
                page.wait_for_timeout(300)
            ok("390 운영 콘솔 오류 0", not [e for e in errs if not any(x in e for x in ("favicon", "Quota", "quota", "429"))], errs[:5])
        ctx.close()

        # ══════════ 2. 라이브 ?v=25&mock=1 — 배포된 빌드에 16명 검사 자료 시드 ══════════
        errs_m = []
        ctxm = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                             locale="ko-KR", timezone_id="Asia/Seoul", service_workers="block",
                             permissions=["clipboard-read", "clipboard-write"])
        ctxm.add_init_script(seed_script())
        pm = ctxm.new_page()
        pm.on("console", lambda m: errs_m.append(m.text) if m.type == "error" else None)
        pm.on("pageerror", lambda e: errs_m.append("pageerror: " + str(e)))
        pm.goto(URL + "?v=25&mock=1&livecheck=" + str(int(time.time())), wait_until="load", timeout=60000)
        pm.wait_for_timeout(1200)
        ok("라이브 mock 모드 비밀번호 1515 로 열림", unlock(pm))
        pm.wait_for_timeout(800)
        tab(pm, "customers", 800)
        ok("3번 탭 배지 — 검사 자료 16명 → 16건", board_state(pm)["aiCount"] == "16건", board_state(pm)["aiCount"])
        pm.click("#btnAiCs")
        pm.wait_for_timeout(600)
        sm = board_state(pm)
        ok("★ 390 라이브 보드 — 1 / 16명 · 미해결 16건 · 알약 16 · 첫 카드 다솜(틱톡 다솜 · 카톡 다솜정임순 · CS 내용 · 캡처)",
           sm["open"] and sm["prog"] == "1 / 16명·미해결 16건" and sm["pills"] == 16 and sm["cardId"] == "cs1"
           and sm["who"] == "틱톡다솜·카톡다솜정임순" and sm["main"] == "네고 요청 (진도 머플러 3.5 → 3.0)"
           and sm["last"] == "🕐 마지막 12/20 01:17" and sm["bar"] == ["⏭️ 보류·다음", "🗑️삭제", "✅ 해결 완료 → 다음"], sm)
        lm = layout(pm, 390)
        ok("★ 390 라이브 보드 레이아웃 — 가로 넘침 0 · 글자 잘림 0 · 헤더 겹침 0 · 카드가 바 위에 · 3칸 바 108/52/나머지",
           lm["sw"] <= 390 and not lm["over"] and not lm["clipped"] and lm["noOverlap"] and lm["cardFits"]
           and len(lm["bar"]) == 3 and abs(lm["bar"][0]["w"] - 108) <= 2 and abs(lm["bar"][1]["w"] - 52) <= 2
           and lm["bar"][0]["h"] == 58 and all(x["sw"] <= x["cw"] + 0.5 for x in lm["bar"]), lm)
        p1 = os.path.join(PREVIEW, "live_v25_390_board_single.png")
        pm.screenshot(path=p1); print("SHOT", p1)

        pm.click("#csbDelBtn"); pm.wait_for_timeout(350)
        sm = board_state(pm)
        ok("★ 390 라이브 삭제 2차 확인 모달 — '이 CS 건을 해결하지 않고 삭제할까요?' [취소] [🗑️ 강제 삭제]",
           sm["delConfirm"], sm)
        p2 = os.path.join(PREVIEW, "live_v25_390_board_delete_confirm.png")
        pm.screenshot(path=p2); print("SHOT", p2)
        pm.click("#csbDelCancel"); pm.wait_for_timeout(250)

        pm.click("#csbDoneBtn"); pm.wait_for_timeout(400)
        sm = board_state(pm)
        ok("★ 390 라이브 해결 완료 → 다음 — 1 / 15명 · 필터(미해결 15 / 해결됨 1) · 안내 띠 · 다음 손님 마미",
           sm["prog"] == "1 / 15명·미해결 15건" and sm["segHidden"] is False and sm["segTodo"] == "미해결 15"
           and sm["segDone"] == "해결됨 1" and sm["cardId"] == "cs2"
           and sm["notice"] == "✅ 다솜님 해결 완료 · 다음 손님으로 넘어왔어요", sm)
        lm2 = layout(pm, 390)
        ok("390 라이브 해결 뒤 레이아웃 — 넘침/잘림 0", lm2["sw"] <= 390 and not lm2["over"] and not lm2["clipped"] and lm2["cardFits"], lm2)
        p3 = os.path.join(PREVIEW, "live_v25_390_board_after_solve.png")
        pm.screenshot(path=p3); print("SHOT", p3)

        pm.click("#csbDelAll"); pm.wait_for_timeout(350)
        sm = board_state(pm)
        ok("★ 390 라이브 전체 삭제 모달 — '오늘 CS 건(16건)을 전부 삭제할까요?' (미해결 15 + 해결됨 1)",
           sm["delAllConfirm"] and sm["delAllTitle"] == "오늘 CS 건(16건)\u2060을 전부 삭제할까요?", sm)
        p4 = os.path.join(PREVIEW, "live_v25_390_board_delete_all_confirm.png")
        pm.screenshot(path=p4); print("SHOT", p4)
        pm.click("#csbDelAllCancel"); pm.wait_for_timeout(200)

        pm.click("#csbShare"); pm.wait_for_timeout(300)
        sh = pm.evaluate("() => { const t = document.querySelector('#csbShText'); return t ? t.value : ''; }")
        ok("390 라이브 아줌마 전달용 요약 — 미답변 15명 · 순번 목록",
           sh.startswith("[서리놀이터 미답변 CS 15명 · ") and "1. 마미(틱톡) / 조혜경마미(카톡) — " in sh, sh[:80])
        p5 = os.path.join(PREVIEW, "live_v25_390_board_share.png")
        pm.screenshot(path=p5); print("SHOT", p5)
        pm.click("#csbShClose"); pm.wait_for_timeout(200)
        ok("390 라이브 mock 콘솔 오류 0", not [e for e in errs_m if "favicon" not in e], errs_m[:5])
        ctxm.close()

        # ══════════ 3. 라이브 320px (mock 시드 16명) ══════════
        errs_320 = []
        ctx3 = b.new_context(viewport={"width": 320, "height": 740}, device_scale_factor=2,
                             locale="ko-KR", timezone_id="Asia/Seoul", service_workers="block")
        ctx3.add_init_script(seed_script())
        p3p = ctx3.new_page()
        p3p.on("console", lambda m: errs_320.append(m.text) if m.type == "error" else None)
        p3p.on("pageerror", lambda e: errs_320.append("pageerror: " + str(e)))
        p3p.goto(URL + "?v=25&mock=1&livecheck=" + str(int(time.time())), wait_until="load", timeout=60000)
        p3p.wait_for_timeout(1200)
        ok("320 라이브 mock 비밀번호 1515 로 열림", unlock(p3p))
        p3p.wait_for_timeout(800)
        tab(p3p, "customers", 800)
        p3p.click("#btnAiCs")
        p3p.wait_for_timeout(600)
        l3 = layout(p3p, 320)
        s3 = board_state(p3p)
        ok("★ 320 라이브 보드 — 가로 넘침 0 · 글자 잘림 0 · 헤더 겹침 0 · 카드가 바 위에 · 3칸 바 86/48/나머지",
           l3["sw"] <= 320 and not l3["over"] and not l3["clipped"] and l3["noOverlap"] and l3["cardFits"]
           and s3["prog"] == "1 / 16명·미해결 16건" and len(l3["bar"]) == 3
           and abs(l3["bar"][0]["w"] - 86) <= 2 and abs(l3["bar"][1]["w"] - 48) <= 2
           and l3["bar"][0]["y"] == l3["bar"][1]["y"] == l3["bar"][2]["y"], (l3, s3))
        p6 = os.path.join(PREVIEW, "live_v25_320_board_single.png")
        p3p.screenshot(path=p6); print("SHOT", p6)
        p3p.click("#csbDelBtn"); p3p.wait_for_timeout(300)
        d3 = p3p.evaluate(r"""() => { const c = document.querySelector('#csbDelConfirm .csb-confirm'); const r = c.getBoundingClientRect();
          const bs = [...document.querySelectorAll('#csbDelConfirm .csb-btn')].map(b => ({ sw: b.scrollWidth, cw: b.clientWidth }));
          return { w: Math.round(r.width), inW: r.left >= 0 && r.right <= window.innerWidth, bs, over: document.documentElement.scrollWidth }; }""")
        ok("★ 320 라이브 삭제 확인 모달 — 폭 272 · 화면 안 · 버튼 잘림 0 · 넘침 0",
           d3["w"] == 272 and d3["inW"] and all(b["sw"] <= b["cw"] + 0.5 for b in d3["bs"]) and d3["over"] <= 320, d3)
        p7 = os.path.join(PREVIEW, "live_v25_320_board_delete_confirm.png")
        p3p.screenshot(path=p7); print("SHOT", p7)
        p3p.click("#csbDelCancel"); p3p.wait_for_timeout(200)
        ok("320 라이브 mock 콘솔 오류 0", not [e for e in errs_320 if "favicon" not in e], errs_320[:5])
        ctx3.close()

        # ══════════ 4. 운영 무변경 확인 ══════════
        after = snapshot_prod(b, key) if key else {}
        st["prod_after_n"] = len(after)
        st["prod_cs_items_after"] = sorted(k for k in after if k.startswith("cs_items|"))
        added = sorted(set(after) - set(before))
        removed = sorted(set(before) - set(after))
        changed = sorted(k for k in before if k in after and json.dumps(before[k], sort_keys=True, default=str) != json.dumps(after[k], sort_keys=True, default=str))
        ok("★ 운영 shops/seori — 검사로 추가·삭제된 문서 0건 (cs_items 포함 · 동시 실사용 변동만 있을 수 있음)",
           not added and not removed, {"added": added[:6], "removed": removed[:6]})
        st["changed"] = changed[:10]
        st["md5_before"] = snap_md5(before); st["md5_after"] = snap_md5(after)
        cs_changed = [k for k in changed if k.startswith("cs_items|")]
        ok("운영 shops/seori — 검사 앞뒤 지문 (cs_items 변경 0 · 다른 문서는 동시 실사용(다른 폰·스케줄) 변동만 가능)",
           st["md5_before"] == st["md5_after"] or not cs_changed,
           {"before": st["md5_before"], "after": st["md5_after"], "changed": changed[:6], "cs_changed": cs_changed[:6]})

        def is_write_req(r):
            mth, u = (r.split(" ", 1) + [""])[:2]
            return (mth in ("PUT", "PATCH", "DELETE") or ":commit" in u or "/Write/" in u
                    or "/Write?" in u or ":batchWrite" in u)
        ok("★ 운영 Firestore 쓰기 요청 0건 — 검사 브라우저가 보낸 쓰기 요청·차단 모두 0",
           len(blocked) == 0 and not [r for r in requests_seen if is_write_req(r)],
           {"blocked": blocked[:5], "methods": sorted(set(r.split(" ")[0] for r in requests_seen))})
        b.close()

    json.dump({"results": results, "state": st, "blocked": blocked,
               "requests_seen": sorted(set(requests_seen))[:60]},
              open(os.path.join(LOGS, "test_v25_live_result.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    bad = [r for r in results if not r[1]]
    print(f"\n=== {len(results) - len(bad)}/{len(results)} 통과 ===")
    if bad:
        print("실패:")
        for n, _, d in bad:
            print(" -", n, "—", str(d)[:400])
        raise SystemExit(1)


if __name__ == "__main__":
    main()
