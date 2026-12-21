#!/usr/bin/env python3
"""서리놀이터 정산서 v22 — ⚡ 원클릭전송 · 🤖 AI대행발송 · 사진 압축 이중 저장(IndexedDB)

?mock=1 (클라우드 접속 0). 검증:
  A. 정적 — v22 표기 · 새 버튼 마커 · window.open(BIZ_URL, '_blank', 'noopener') · 960px/JPEG 0.72 ·
     photo_items/ai_send_queue 경로 · 기존 copy-stmt/share-stmt 호환 · sw 캐시 seori-sales-v22
  B. 2번 탭 카드 하단 .sendrow — v24 1줄 3버튼(⚡ 원클릭전송 | ⬇️ 사진만 다운로드 | 🤖 AI대행발송) · 390/320px 글자 잘림·줄바꿈·넘침 0
     · 상태 문구(⏳ AI대행 요청됨 / ✅ AI대행 발송완료)도 390/320px 안 잘림
  C. ⚡ 원클릭전송 — ① 글 복사(클립보드) → ② 사진 1장 다운로드(1장은 원본 · 2장 이상은 콜라주 1장)
     → ③ window.open(BIZ_URL(서리놀이터 1:1 채팅 직통), '_blank', 'noopener') · 안내 토스트
     · 사진 없음 → 글만 복사 · 팝업 차단(null) → 링크 토스트(a[href])
  D. 사진 추가 → 960px JPEG 0.72 압축 dataUrl → IndexedDB 기록(dataUrl + blob) · 새로고침 유지
     · 사진 ✕ 빼기 → IndexedDB 에서 삭제 · 1번 탭 📷 배지 갱신 · 초기화 → 사진 비움
  E. 🤖 AI대행발송(mock · 클라우드 없음) → 명확한 오프라인 토스트 · 버튼 그대로

실행:
  LD_LIBRARY_PATH=/workspace/.pwlibs/root/usr/lib/x86_64-linux-gnu:/workspace/.pwlibs/root/usr/lib \\
    python3 tests/test_v22_biz_send.py
"""
import base64
import datetime
import http.server
import json
import os
import random
import re
import threading

from PIL import Image, ImageDraw
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PREVIEW = os.path.join(ROOT, "_test", "v22")
LOGS = os.path.join(ROOT, "tests", "logs")
PORT = 8877
BASE = f"http://127.0.0.1:{PORT}"
URL = BASE + "/index.html?mock=1"
TMP = os.path.join(ROOT, "_test", "v22_tmp")
results = []

_t = datetime.date.today()
T = _t.strftime("%Y-%m-%d")


def ok(name, cond, detail=""):
    results.append((name, bool(cond), "" if cond else str(detail)[:1200]))
    print(("PASS " if cond else "FAIL ") + name + (("  — " + str(detail)[:600]) if detail and not cond else ""))


class Quiet(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **k):
        super().__init__(*a, directory=ROOT, **k)

    def log_message(self, *a):
        pass


def serve():
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", PORT), Quiet)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


SEED = r"""
(function(){
  try { if (sessionStorage.getItem('__seori_seeded_v22')) return; sessionStorage.setItem('__seori_seeded_v22', '1'); } catch (e) {}
  try { localStorage.clear(); } catch (e) {}
  function p2(n){ return (n < 10 ? '0' : '') + n; }
  var d = new Date();
  var TODAY = d.getFullYear() + '-' + p2(d.getMonth() + 1) + '-' + p2(d.getDate());
  function ent(no, tk, kk, price, hhmm){
    var id = 'e' + p2(no);
    localStorage.setItem('seori.entry.v1.' + id, JSON.stringify({
      id: id, no: no, date: TODAY, tiktok: tk, kakao: kk, price: price,
      ts: TODAY + 'T' + hhmm + ':00', updatedAt: Date.now()
    }));
  }
  ent(1, '마미', '', 15000, '01:00');
  ent(28, '마미', '', 4000, '01:05');
  ent(2, '스텔라', '스텔라', 8000, '01:10');
  ent(3, '왕자', '공주', 12000, '01:15');
  localStorage.setItem('seori.dayclose.v1.recs', '[]');
  localStorage.setItem('seori.dayclose.v1.recsUp', '1000');
})();
"""


def make_images():
    os.makedirs(TMP, exist_ok=True)
    paths = {}
    # 큰 사진 2장 (1600×1200) — 압축(≤960px · JPEG 0.72) 확인용
    for name, base in (("big_a.jpg", (210, 120, 60)), ("big_b.jpg", (60, 130, 190))):
        p = os.path.join(TMP, name)
        im = Image.new("RGB", (1600, 1200), base)
        dr = ImageDraw.Draw(im)
        rnd = random.Random(42 if name == "big_a.jpg" else 77)
        for i in range(45):
            x = rnd.randint(0, 1500); y = rnd.randint(0, 1100)
            r = rnd.randint(60, 240)
            c = (rnd.randint(0, 255), rnd.randint(0, 255), rnd.randint(0, 255))
            dr.ellipse([x, y, x + r, y + r], fill=c)
        for i in range(0, 1600, 120):
            dr.line([(i, 0), (1600 - i, 1200)], fill=(rnd.randint(0, 255), 200, 120), width=5)
        im.save(p, "JPEG", quality=88)
        paths[name] = p
    # 작은 png 1장
    p = os.path.join(TMP, "small.png")
    Image.new("RGB", (240, 180), (90, 190, 120)).save(p, "PNG")
    paths["small.png"] = p
    return paths


def unlock(page, pin="1515"):
    page.wait_for_timeout(300)
    if page.evaluate("() => !document.querySelector('#pinGate') || document.querySelector('#pinGate').hidden"):
        return
    for d in pin:
        page.click(f'#keypad .key[data-k="{d}"]')
    page.click("#pinOk")
    page.wait_for_function("() => document.querySelector('#pinGate').hidden", timeout=6000)
    page.wait_for_timeout(300)


def tab(page, name, wait=500):
    page.click(f".tabbar .tb[data-tab='{name}']")
    page.wait_for_timeout(wait)


def card_pick(page, name, files, wait=900):
    page.evaluate(r"""(name) => {
      const c = Array.from(document.querySelectorAll('#stmtList .stmt')).find(x => x.querySelector('.cust-name').textContent.trim() === name);
      if (!c) throw new Error('no card ' + name);
      const body = c.querySelector('.photo-body');
      if (body && body.hidden) c.querySelector('.photo-toggle').click();
    }""", name)
    page.wait_for_timeout(250)
    with page.expect_file_chooser() as fc:
        page.evaluate(r"""(name) => {
          const c = Array.from(document.querySelectorAll('#stmtList .stmt')).find(x => x.querySelector('.cust-name').textContent.trim() === name);
          c.querySelector('[data-act="photo-pick"]').click();
        }""", name)
    fc.value.set_files(files)
    page.wait_for_timeout(wait)


def card(page, name):
    return page.evaluate(r"""(name) => {
      const t = (el) => el ? el.textContent.replace(/\s+/g, ' ').trim() : '';
      const c = Array.from(document.querySelectorAll('#stmtList .stmt')).find(x => x.querySelector('.cust-name').textContent.trim() === name);
      if (!c) return null;
      return {
        name,
        buttons: Array.from(c.querySelectorAll('.sendrow button')).map(b => ({ act: b.getAttribute('data-act'), text: t(b) })),
        thumbs: c.querySelectorAll('.photo-strip .pthumb').length,
        toggle: t(c.querySelector('.photo-toggle')),
        hasCol: !!c.querySelector('.colbtn'),
        colTxt: t(c.querySelector('.colbtn')),
        colRes: !!c.querySelector('.colres')
      };
    }""", name)


def card_click(page, name, sel):
    page.evaluate(r"""([name, sel]) => {
      const c = Array.from(document.querySelectorAll('#stmtList .stmt')).find(x => x.querySelector('.cust-name').textContent.trim() === name);
      if (!c) throw new Error('no card ' + name);
      const b = c.querySelector(sel);
      if (!b) throw new Error('no ' + sel);
      b.click();
    }""", [name, sel])


def toast_text(page):
    return page.evaluate("() => { const el = document.querySelector('#toast'); return el ? el.textContent : ''; }")


def toast_on(page):
    return page.evaluate("() => { const el = document.querySelector('#toast'); return !!(el && el.classList.contains('on')); }")


def idb_info(page):
    return page.evaluate(r"""() => new Promise(res => {
      const req = indexedDB.open('seori_photos_v1', 1);
      req.onupgradeneeded = () => { try { req.result.createObjectStore('buckets', { keyPath: 'pk' }); } catch (e) {} };
      req.onsuccess = () => {
        const db = req.result;
        if (!db.objectStoreNames.contains('buckets')) { res({ buckets: [], items: [] }); db.close(); return; }
        const rq = db.transaction('buckets', 'readonly').objectStore('buckets').getAll();
        rq.onsuccess = () => {
          const recs = rq.result || [];
          const items = [];
          recs.forEach(r => (r.items || []).forEach(it => items.push({
            pk: r.pk, id: it.id, entryNo: it.entryNo === undefined ? null : it.entryNo,
            entryId: it.entryId || '', hasBlob: !!it.blob, dataUrl: it.dataUrl || '',
            synced: !!it.synced, pending: !!it.pendingUpload, createdAt: it.createdAt || 0
          })));
          res({ buckets: recs.map(r => ({ pk: r.pk, open: !!r.open, n: (r.items || []).length })), items });
          db.close();
        };
        rq.onerror = () => res({ error: String(rq.error) });
      };
    })""")


def row_badges(page):
    return page.evaluate(r"""() => {
      const out = {};
      document.querySelectorAll('#todayList .entry').forEach(r => {
        const b = r.querySelector('.mini.cam b');
        const no = r.querySelector('.tc-no') ? r.querySelector('.tc-no').textContent.trim() : '';
        out[no] = b ? b.textContent.trim() : '';
      });
      return out;
    }""")


def measure_fit(page):
    return page.evaluate(r"""() => {
      const out = [];
      document.querySelectorAll('#stmtList .sendrow button').forEach(b => {
        const cs = getComputedStyle(b);
        const pad = parseFloat(cs.paddingLeft) + parseFloat(cs.paddingRight);
        const contentW = b.clientWidth - pad;
        const r = document.createRange(); r.selectNodeContents(b);
        const tw = r.getBoundingClientRect().width;
        const rect = b.getBoundingClientRect();
        out.push({ act: b.getAttribute('data-act'), text: b.textContent.trim(), x: Math.round(rect.x), y: Math.round(rect.y),
          w: Math.round(rect.width), h: Math.round(rect.height), contentW: Math.round(contentW), textW: Math.round(tw),
          fontSize: cs.fontSize, whiteSpace: cs.whiteSpace, fits: tw <= contentW + 0.5, sw: b.scrollWidth, cw: b.clientWidth });
      });
      const de = document.documentElement;
      const over = [];
      document.querySelectorAll('body *').forEach(el => {
        const r = el.getBoundingClientRect();
        if (r.width === 0 || r.height === 0) return;
        if (getComputedStyle(el).visibility === 'hidden') return;
        if (r.right > window.innerWidth + 1.5 && !el.closest('.tabbar') && !el.closest('.photo-strip')) over.push((el.id ? '#' + el.id : el.className || el.tagName) + ':' + Math.round(r.right));
      });
      return { buttons: out, sw: de.scrollWidth, iw: window.innerWidth, over: over.slice(0, 6) };
    }""")


def open_app(browser, seed=True, width=390, height=844, errs=None, extra=None):
    ctx = browser.new_context(viewport={"width": width, "height": height}, device_scale_factor=2,
                              locale="ko-KR", timezone_id="Asia/Seoul", service_workers="block",
                              permissions=["clipboard-read", "clipboard-write"], accept_downloads=True)
    if seed:
        ctx.add_init_script(SEED)
    if extra:
        ctx.add_init_script(extra)
    page = ctx.new_page()
    if errs is not None:
        page.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
    page.goto(URL, wait_until="load")
    unlock(page)
    return ctx, page


def main():
    os.makedirs(PREVIEW, exist_ok=True)
    os.makedirs(LOGS, exist_ok=True)
    imgs = make_images()
    sw = open(os.path.join(ROOT, "sw.js"), encoding="utf-8").read()
    src = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()

    # ── A. 정적 ───────────────────────────────────────────────
    ok("정적 — index.html v29 표기 (data-ver · meta app-version) — v22 기능은 그대로",
       'data-ver="v29"' in src and '<meta name="app-version" content="v29">' in src and "서리놀이터 정산서 v29" in src)
    ok("정적 — ⚡ 원클릭전송 · 🤖 AI대행발송 버튼 마커",
       all(x in src for x in ['data-act="oneclick-send"', "⚡ 원클릭전송", 'data-act="ai-send"', "🤖 AI대행발송",
                              "⏳ AI대행 요청됨", "✅ AI대행 발송완료"]))
    ok("정적 — 원클릭전송 window.open(BIZ_URL=서리놀이터 1:1 채팅 직통, '_blank', 'noopener') · 안내 토스트 문구",
       "var BIZ_URL = 'https://business.kakao.com/space/10180313/channel/_rxlxaxln/chats';" in src
       and "window.open(BIZ_URL, '_blank', 'noopener')" in src
       and "장 저장 완료! 비즈파트너 채팅방에 붙여넣기 하세요" in src
       and "toastLinkToast(" in src)
    ok("정적 — 사진 압축 960px · JPEG 0.72 · photo_items 1장 1문서 · onSnapshot 실시간 · 삭제 동기화",
       all(x in src for x in ["var PH_CLOUD_COL = 'photo_items';", "var PH_MAX_SIDE = 960;", "var PH_JPEG_Q = 0.72;",
                              "toDataURL('image/jpeg', PH_JPEG_Q)", "function photoWatch()", "function applyPhotoRemote(",
                              "function phCloudDeleteItem(", "function phCloudFlushDeletes(", "phCloudDeleteItems(allItems)"])
       and src.count("fs.onSnapshot") >= 8)
    ok("정적 — AI대행발송 큐 shops/seori/ai_send_queue · 요청 문서 필드 · 취소 확인 · onSnapshot",
       all(x in src for x in ["var AI_COL = 'ai_send_queue';", "function aiRequest(", "function aiAskCancel(", "function aiCancel(",
                              "function aiWatch()", "AI대행발송 요청을 취소할까요?", "status: 'requested'",
                              "key: pk,", "date: dateStr,", "photoCount: n,", "requestedAt: Date.now()", "updatedAt: Date.now()"]))
    ok("정적 — 기존 copy-stmt / share-stmt 핸들러 · shareStatement 호환 유지 (UI 버튼만 교체)",
       "if (act === 'copy-stmt')" in src and "if (act === 'share-stmt')" in src and "function shareStatement(g)" in src
       and '.sendrow .btn.copy{' not in src and '.sendrow .btn.share{' not in src)
    ok("정적 — sw.js 캐시 seori-sales-v29 · 옛 캐시 없음 · v14 아이콘 ASSETS 유지",
       "const CACHE = 'seori-sales-v29';" in sw and all(f"seori-sales-v{n}" not in sw for n in (28, 27, 26, 25, 24, 23, 22, 21, 20, 19, 18, 17, 16, 15, 14))
       and all(f"'./{f}?v=14'" in sw for f in ["manifest.webmanifest", "icon-192.png", "icon-512.png", "icon-512-maskable.png", "icon-180.png"]))

    srv = serve()
    errs = []
    with sync_playwright() as p:
        b = p.chromium.launch(args=["--no-sandbox"])

        # ── B. 390px 레이아웃 ────────────────────────────────────
        ctx, page = open_app(b, width=390, errs=errs)
        tab(page, "statement", 600)
        c0 = card(page, "마미")
        ok("390 마미 카드 — .sendrow 버튼 3개 · 왼쪽 ⚡ 원클릭전송 · 가운데 ⬇️ 사진만 다운로드 · 오른쪽 🤖 AI대행발송",
           c0 and [x["act"] for x in c0["buttons"]] == ["oneclick-send", "photo-download", "ai-send"]
           and [x["text"] for x in c0["buttons"]] == ["⚡ 원클릭전송", "⬇️", "🤖 AI대행발송"], c0)
        ok("390 — 옛 📋 복사 / 📤 공유 버튼 없음 (카드 안)",
           page.evaluate("() => !document.querySelector('#stmtList [data-act=\"copy-stmt\"], #stmtList [data-act=\"share-stmt\"]')"))
        m390 = measure_fit(page)
        bts = m390["buttons"]
        triples390 = [bts[i:i + 3] for i in range(0, len(bts), 3)]
        ok("390 — 카드마다 1줄 3버튼 (같은 y · 왼쪽→가운데 48px→오른쪽 · 높이 동일) · 가로 넘침 0",
           bts and len(bts) % 3 == 0
           and all(p[0]["y"] == p[1]["y"] == p[2]["y"] and p[0]["x"] < p[1]["x"] < p[2]["x"]
                   and p[0]["h"] == p[1]["h"] == p[2]["h"] and 44 <= p[1]["w"] <= 48 for p in triples390)
           and m390["sw"] <= 390 and not m390["over"], m390)
        ok("390 — 모든 버튼 글자 잘림/줄바꿈 0 (white-space nowrap · textW ≤ contentW · scrollWidth == clientWidth)",
           bts and all(x["fits"] and x["whiteSpace"] == "nowrap" and x["sw"] <= x["cw"] for x in bts), bts[:4])
        page.evaluate("() => { const b = document.querySelector('#stmtList .sendrow'); if (b) window.scrollTo(0, Math.max(0, b.getBoundingClientRect().top + window.scrollY - 430)); }")
        page.wait_for_timeout(350)
        page.screenshot(path=os.path.join(PREVIEW, "v22_390_tab2_buttons.png"))
        print("SHOT", os.path.join(PREVIEW, "v22_390_tab2_buttons.png"))
        page.evaluate("() => window.scrollTo(0, 0)")

        # 320px
        ctx3, page3 = open_app(b, width=320, errs=[])
        tab(page3, "statement", 600)
        m320 = measure_fit(page3)
        bts3 = m320["buttons"]
        triples320 = [bts3[i:i + 3] for i in range(0, len(bts3), 3)]
        ok("320 — 카드마다 1줄 3버튼 (가운데 44~48px) · 가로 넘침 0 · 글자 잘림/줄바꿈 0",
           bts3 and len(bts3) % 3 == 0
           and all(p[0]["y"] == p[1]["y"] == p[2]["y"] and p[0]["x"] < p[1]["x"] < p[2]["x"]
                   and p[0]["h"] == p[1]["h"] == p[2]["h"] and 44 <= p[1]["w"] <= 48 for p in triples320)
           and m320["sw"] <= 320 and not m320["over"]
           and all(x["fits"] and x["whiteSpace"] == "nowrap" and x["sw"] <= x["cw"] for x in bts3), m320)
        # 상태 문구(⏳ AI대행 요청됨 / ✅ AI대행 발송완료)도 320px 에서 안 잘리는지 — 같은 클래스로 잠깐 바꿔 측정
        page3.evaluate(r"""() => {
          const cards = document.querySelectorAll('#stmtList .stmt');
          const a = cards[0].querySelector('.ai-send'); a.textContent = '⏳ AI대행 요청됨'; a.classList.add('on');
          const b = cards[1].querySelector('.ai-send'); b.textContent = '✅ AI대행 발송완료'; b.classList.add('done');
        }""")
        page3.wait_for_timeout(150)
        m320s = measure_fit(page3)
        ok("320 — 상태 문구(⏳ AI대행 요청됨 · ✅ AI대행 발송완료)도 글자 잘림/넘침 0",
           all(x["fits"] and x["sw"] <= x["cw"] for x in m320s["buttons"]) and m320s["sw"] <= 320, m320s["buttons"])
        page3.evaluate("() => { const b = document.querySelector('#stmtList .sendrow'); if (b) window.scrollTo(0, Math.max(0, b.getBoundingClientRect().top + window.scrollY - 380)); }")
        page3.wait_for_timeout(300)
        page3.screenshot(path=os.path.join(PREVIEW, "v22_320_tab2_buttons.png"))
        page3.evaluate("() => location.reload()")
        page3.wait_for_timeout(500)
        unlock(page3)
        ctx3.close()

        # ── C. ⚡ 원클릭전송 ──────────────────────────────────────
        page.evaluate(r"""() => {
          window.__opens = [];
          window.__winReturn = 'object';
          window.open = function(u, t, f){ window.__opens.push([u, t, f]); return window.__winReturn === 'object' ? {} : null; };
        }""")
        # C1. 사진 없음 — 글만 복사 + 비즈파트너 열기
        page.evaluate("() => { window.__opens = []; }")
        card_click(page, "마미", '[data-act="oneclick-send"]')
        page.wait_for_timeout(500)
        clip = page.evaluate("() => navigator.clipboard.readText()")
        opens = page.evaluate("() => window.__opens")
        ok("원클릭(사진 0장) — 정산서 글 클립보드 복사 (마미 · 19,000원 · 2건 · 최종 23,000원)",
           "[마미 정산서]" in clip and "· 1번  15,000원" in clip and "· 28번  4,000원" in clip
           and "상품 합계 19,000원 (2건)" in clip and "최종 입금액 23,000원" in clip, clip)
        ok("원클릭(사진 0장) — window.open(서리놀이터 1:1 채팅 직통, '_blank', 'noopener') 1회",
           opens == [["https://business.kakao.com/space/10180313/channel/_rxlxaxln/chats", "_blank", "noopener"]], opens)
        ok("원클릭(사진 0장) — 토스트 '📋 글 복사 완료! 비즈파트너 채팅방에 붙여넣기 하세요'",
           "📋 글 복사 완료! 비즈파트너 채팅방에 붙여넣기 하세요" in toast_text(page), toast_text(page))

        # C2. 사진 2장 — v24: ① 복사 ② 첨부 사진 2장 각각 650ms 간격 순차 다운로드(시분초) ③ 비즈파트너 열기 + 안내 토스트
        card_pick(page, "마미", [imgs["big_a.jpg"], imgs["big_b.jpg"]], wait=1300)
        c1 = card(page, "마미")
        ok("마미 사진 2장 붙임 — 썸네일 2장 · v24 콜라주 버튼/합본 없음 (단순 사진 UI)",
           c1 and c1["thumbs"] == 2 and not c1["hasCol"] and not c1["colRes"], c1)
        page.evaluate("() => { window.__opens = []; }")
        dls = []
        def _grab(dl):
            dls.append(dl)
        page.on("download", _grab)
        card_click(page, "마미", '[data-act="oneclick-send"]')
        for _ in range(60):
            if len(dls) >= 2:
                break
            page.wait_for_timeout(100)
        page.remove_listener("download", _grab)
        names = [d.suggested_filename for d in dls]
        ok("원클릭(사진 2장) — v24: 콜라주 1장이 아니라 첨부 사진 2장을 각각 순차 다운로드 (정산서_마미_1/2_HHMMSS.jpg)",
           len(dls) == 2 and all(re.match(r"^정산서_마미_[12]_\d{6}\.jpg$", n) for n in names)
           and names[0].split("_")[-1] == names[1].split("_")[-1], names)
        for i, d in enumerate(dls[:2]):
            d.save_as(os.path.join(TMP, f"dl_multi_{i}.jpg"))
        page.wait_for_timeout(300)
        clip2 = page.evaluate("() => navigator.clipboard.readText()")
        opens2 = page.evaluate("() => window.__opens")
        ok("원클릭(사진 2장) — 클립보드 복사 · 비즈파트너 새 탭 호출 · 안내 토스트",
           "[마미 정산서]" in clip2 and opens2 == [["https://business.kakao.com/space/10180313/channel/_rxlxaxln/chats", "_blank", "noopener"]]
           and "📋 글 복사 + 사진 2장 저장 완료! 비즈파트너 채팅방에 붙여넣기 하세요" in toast_text(page),
           (clip2[:60], opens2, toast_text(page)))

        # C3. 사진 1장 — 원본 사진 파일 그대로 다운로드 + 시분초 타임스탬프
        card_pick(page, "스텔라", [imgs["small.png"]], wait=1100)
        with page.expect_download(timeout=8000) as dl2:
            card_click(page, "스텔라", '[data-act="oneclick-send"]')
        d2 = dl2.value
        d2path = os.path.join(TMP, "dl_single.png")
        d2.save_as(d2path)
        d2bytes = open(d2path, "rb").read()
        orig = open(imgs["small.png"], "rb").read()
        page.wait_for_timeout(400)
        ok("원클릭(사진 1장) — 타임스탬프 파일명 정산서_스텔라_HHMMSS.png · 원본과 동일",
           re.match(r"^정산서_스텔라_\d{6}\.png$", d2.suggested_filename) and d2bytes == orig,
           (d2.suggested_filename, len(d2bytes), len(orig)))
        ok("원클릭(사진 1장) — 토스트 '📋 글 복사 + 사진 1장 저장 완료! ...'",
           "📋 글 복사 + 사진 1장 저장 완료!" in toast_text(page), toast_text(page))

        # C4. 팝업 차단(window.open → null) → 링크 토스트
        page.evaluate("() => { window.__winReturn = 'null'; window.__opens = []; }")
        with page.expect_download(timeout=8000) as dl3:
            card_click(page, "스텔라", '[data-act="oneclick-send"]')
        dl3.value.cancel()
        page.wait_for_timeout(700)
        link = page.evaluate(r"""() => {
          const el = document.querySelector('#toast');
          const a = el ? el.querySelector('a') : null;
          return { on: !!(el && el.classList.contains('on')), cls: el ? el.className : '', text: el ? el.textContent : '',
                   href: a ? a.getAttribute('href') : '', target: a ? a.getAttribute('target') : '', rel: a ? a.getAttribute('rel') : '',
                   pe: el ? getComputedStyle(el).pointerEvents : '' };
        }""")
        ok("원클릭 — 팝업 차단(null) 시 링크 토스트 (a[href=서리놀이터 1:1 채팅 직통] · target _blank · rel noopener · 클릭 가능)",
           link["on"] and link["href"] == "https://business.kakao.com/space/10180313/channel/_rxlxaxln/chats" and link["target"] == "_blank"
           and "noopener" in link["rel"] and link["pe"] == "auto"
           and "글 복사 + 사진 1장 저장 완료" in link["text"], link)
        page.evaluate("() => { window.__winReturn = 'object'; }")

        # ── D. 사진 압축 → IndexedDB 저장 → 새로고침 유지 → 삭제 ─────────
        page.wait_for_timeout(400)
        info = idb_info(page)
        items = info["items"]
        ok("사진 2장+1장 — IndexedDB 에 3장 저장 (blob + dataUrl 둘 다)",
           len(items) == 3 and all(it["hasBlob"] and it["dataUrl"].startswith("data:image/jpeg;base64,") for it in items),
           [(it["id"], it["hasBlob"], it["dataUrl"][:30]) for it in items])
        bigs = [it for it in items if it["dataUrl"]]
        dims = page.evaluate(r"""(urls) => Promise.all(urls.map(u => new Promise(res => {
          const im = new Image(); im.onload = () => res({ w: im.naturalWidth, h: im.naturalHeight }); im.onerror = () => res({ w: 0, h: 0 }); im.src = u;
        })))""", [it["dataUrl"] for it in bigs])
        sizes = []
        for it in bigs:
            raw = base64.b64decode(it["dataUrl"].split(",", 1)[1])
            sizes.append(len(raw))
        big_sizes = [s for s, d in zip(sizes, dims) if max(d["w"], d["h"]) == 960]
        ok("압축 — 최대 960px (1600×1200 → 960×720) · JPEG(dataUrl) · 큰 사진 용량 ~20~150KB 수준",
           all(max(d["w"], d["h"]) <= 960 for d in dims) and any(d == {"w": 960, "h": 720} for d in dims)
           and all(20000 < s < 160000 for s in big_sizes) and all(s > 200 for s in sizes), (dims, sizes))
        ok("압축 dataUrl — JPEG 매직 바이트(FF D8) · 원본 해상도(1600×1200)보다 작음",
           all(base64.b64decode(it["dataUrl"].split(",", 1)[1])[:2] == b"\xff\xd8" for it in bigs)
           and all(d["w"] <= 960 for d in dims), (dims, sizes))

        # 새로고침 뒤 사진 유지
        page.reload(wait_until="load")
        page.wait_for_timeout(400)
        unlock(page)
        page.wait_for_timeout(700)
        tab(page, "statement", 700)
        cR = card(page, "마미")
        ok("reload 뒤 — 마미 사진 2장 · 스텔라 1장 유지 (IndexedDB 복원) · 새 버튼 그대로",
           cR and cR["thumbs"] == 2 and card(page, "스텔라")["thumbs"] == 1
           and [x["text"] for x in cR["buttons"]] == ["⚡ 원클릭전송", "⬇️", "🤖 AI대행발송"], cR)
        rb = row_badges(page)
        ok("reload 뒤 1번 탭 줄 📷 배지 — 마미 줄(1·28) 2 · 스텔라 줄(2) 1",
           rb.get("1") == "2" and rb.get("28") == "2" and rb.get("2") == "1" and rb.get("3") == "", rb)

        # 사진 ✕ 빼기 → IndexedDB 에서도 삭제 · 배지 갱신 (mock: Firestore 큐 없음)
        card(page, "마미")
        page.evaluate(r"""() => {
          const c = Array.from(document.querySelectorAll('#stmtList .stmt')).find(x => x.querySelector('.cust-name').textContent.trim() === '마미');
          c.querySelector('.photo-strip .pthumb .px').click();
        }""")
        page.wait_for_timeout(500)
        info2 = idb_info(page)
        ok("사진 ✕ 빼기 — 마미 1장 남음 · IndexedDB 항목 3→2",
           card(page, "마미")["thumbs"] == 1 and len(info2["items"]) == 2, (card(page, "마미"), len(info2["items"])))
        ok("사진 ✕ 빼기 — 1번 탭 배지 마미 줄 1 로 갱신", row_badges(page).get("1") == "1", row_badges(page))
        ok("mock 모드 — 삭제 큐(localStorage seori.photos.del.v1)에 쓰지 않음",
           page.evaluate("() => localStorage.getItem('seori.photos.del.v1')") is None)

        # ── E. 🤖 AI대행발송 (mock · 클라우드 없음) ─────────────────
        card_click(page, "마미", '[data-act="ai-send"]')
        page.wait_for_timeout(400)
        ok("mock(클라우드 없음) — AI대행발송 누르면 오프라인 안내 토스트 · 버튼 그대로 🤖 AI대행발송",
           "클라우드에 연결되지 않아" in toast_text(page)
           and card(page, "마미")["buttons"][2]["text"] == "🤖 AI대행발송", (toast_text(page), card(page, "마미")))
        ok("mock — AI 요청 배너 숨김 · 요청 상태줄 없음",
           page.evaluate("() => document.querySelector('#aiBanner').hidden && !document.querySelector('#stmtList .aiq')"))

        # ── 초기화 → 사진 비움 ──────────────────────────────────
        tab(page, "input", 500)
        page.click("#btnTodayReset")
        page.wait_for_timeout(650)
        page.click("#cfOk")
        page.wait_for_timeout(700)
        info3 = idb_info(page)
        tab(page, "statement", 500)
        ok("초기화 — IndexedDB 사진 0건 · 2번 탭 카드 없음",
           len(info3["items"]) == 0 and page.evaluate("() => document.querySelectorAll('#stmtList .stmt').length") == 0,
           (len(info3["items"]),))
        ok("콘솔/페이지 오류 0 (390)", not [e for e in errs if "favicon" not in e], errs[:5])
        ctx.close()
        b.close()
    srv.shutdown()

    json.dump({"results": results}, open(os.path.join(LOGS, "test_v22_result.json"), "w"), ensure_ascii=False, indent=1)
    bad = [r for r in results if not r[1]]
    print(f"\n=== {len(results) - len(bad)}/{len(results)} 통과 ===")
    if bad:
        print("실패:")
        for n, _, d in bad:
            print(" -", n, "—", str(d)[:300])
        raise SystemExit(1)


if __name__ == "__main__":
    main()
