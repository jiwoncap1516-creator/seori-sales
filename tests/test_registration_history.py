#!/usr/bin/env python3
"""Local browser checks for the header's daily registration history.

No production data or network services are used. Requires Playwright Chromium.
Set CHROMIUM_EXECUTABLE when using a locally provided browser binary.
"""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
import os
import unittest

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
SEED = r"""(() => {
  if (sessionStorage.getItem('history-seeded')) return;
  sessionStorage.setItem('history-seeded', '1');
  localStorage.clear();
  const fmt = d => d.getFullYear() + '-' + String(d.getMonth()+1).padStart(2,'0') + '-' + String(d.getDate()).padStart(2,'0');
  const now = new Date(), today = fmt(now);
  const yesterday = fmt(new Date(now.getFullYear(), now.getMonth(), now.getDate()-1));
  const row = (id, no, date, name, price) => ({id, no, date, tiktok:name, kakao:'카톡-'+id, price, ts:date+'T10:00:'+String(no).padStart(2,'0')});
  const a = row('a',1,today,'오늘 손님',5000);
  const b = row('b',2,today,'<img src=x onerror=alert(1)> 긴 이름 ทดสอบชื่อยาว',1200000);
  const c = row('c',3,today,'저장 손님',7000);
  const y = row('y',1,yesterday,'어제 입력',4000);
  const z = row('z',2,yesterday,'어제 저장',9000);
  [a,b,y].forEach(e => localStorage.setItem('seori.entry.v1.'+e.id,JSON.stringify(e)));
  const rec = (id,date,items,del=false) => ({id,date,at:date+'T23:00:00',items,count:items.length,total:items.reduce((s,e)=>s+e.price,0),del});
  localStorage.setItem('seori.dayclose.v1.recs',JSON.stringify([
    rec('saved-today',today,[a,c]), rec('saved-yesterday',yesterday,[y,z]),
    rec('deleted',yesterday,[row('gone',3,yesterday,'삭제한 손님',99000)],true)
  ]));
})();"""


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


class RegistrationHistoryTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(('127.0.0.1', 0), partial(QuietHandler, directory=str(ROOT)))
        Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.base = f'http://127.0.0.1:{cls.server.server_port}'
        cls.pw = sync_playwright().start()
        opts = {'args': ['--no-sandbox', '--disable-dev-shm-usage']}
        if os.environ.get('CHROMIUM_EXECUTABLE'):
            opts['executable_path'] = os.environ['CHROMIUM_EXECUTABLE']
        cls.browser = cls.pw.chromium.launch(**opts)

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.pw.stop()
        cls.server.shutdown()
        cls.server.server_close()

    def open_app(self, width=390, height=844):
        ctx = self.browser.new_context(viewport={'width': width, 'height': height}, locale='ko-KR',
                                       timezone_id='Asia/Seoul', service_workers='block')
        self.addCleanup(ctx.close)
        ctx.route('**/*', lambda r: r.continue_() if r.request.url.startswith(self.base + '/') else r.abort())
        ctx.add_init_script(SEED)
        page = ctx.new_page()
        errors = []
        page.on('pageerror', lambda error: errors.append(str(error)))
        self.addCleanup(lambda: self.assertEqual(errors, []))
        page.goto(self.base + '/index.html?mock=1', wait_until='load')
        for digit in '1515':
            page.locator(f'#keypad [data-k="{digit}"]').click()
        page.locator('#pinOk').click()
        page.wait_for_function("document.querySelector('#pinGate').hidden")
        today = page.evaluate("new Date().toLocaleDateString('sv-SE')")
        return page, today

    def date(self, page, value):
        page.locator('#regHistoryDate').fill(value)
        page.locator('#regHistoryDate').dispatch_event('change')

    def test_daily_rows_saved_rounds_duplicates_and_deleted_records(self):
        page, today = self.open_app()
        page.locator('#btnRegHistory').click()
        self.assertEqual(page.locator('#regHistoryDate').input_value(), today)
        self.assertEqual(page.locator('#regHistoryCount').inner_text(), '3건')
        self.assertEqual(page.locator('#regHistoryTotal').inner_text(), '1,212,000원')
        self.assertEqual(page.locator('#topSum').inner_text(), page.locator('#regHistoryTotal').inner_text())
        self.assertEqual(page.locator('#regHistoryList tbody tr').count(), 3)
        self.assertIn('<img src=x onerror=alert(1)>', page.locator('#regHistoryList').inner_text())
        self.assertEqual(page.locator('#regHistoryList img').count(), 0)
        page.locator('#regHistoryPrev').click()
        text = page.locator('#regHistoryList').inner_text()
        self.assertIn('어제 입력', text)
        self.assertIn('어제 저장', text)
        self.assertNotIn('오늘 손님', text)
        self.assertNotIn('삭제한 손님', text)
        self.assertEqual(page.locator('#regHistoryCount').inner_text(), '2건')
        self.assertEqual(page.locator('#regHistoryTotal').inner_text(), '13,000원')
        page.locator('#regHistoryNext').click()
        self.assertEqual(page.locator('#regHistoryDate').input_value(), today)

    def test_date_selection_boundaries_empty_days_and_today(self):
        page, today = self.open_app()
        page.locator('#btnRegHistory').click()
        self.date(page, '2026-01-01')
        page.locator('#regHistoryPrev').click()
        self.assertEqual(page.locator('#regHistoryDate').input_value(), '2025-12-31')
        page.locator('#regHistoryNext').click()
        self.assertEqual(page.locator('#regHistoryDate').input_value(), '2026-01-01')
        self.date(page, '2024-03-01')
        page.locator('#regHistoryPrev').click()
        self.assertEqual(page.locator('#regHistoryDate').input_value(), '2024-02-29')
        self.assertEqual(page.locator('#regHistoryCount').inner_text(), '0건')
        self.assertEqual(page.locator('#regHistoryTotal').inner_text(), '0원')
        self.assertIn('판매가 없어요', page.locator('#regHistoryList').inner_text())
        self.date(page, '')
        self.assertEqual(page.locator('#regHistoryDate').input_value(), '2024-02-29')
        page.locator('#regHistoryToday').click()
        self.assertEqual(page.locator('#regHistoryDate').input_value(), today)

    def test_viewing_preserves_form_data_storage_and_work_date(self):
        page, today = self.open_app()
        page.locator('#inpTikTok').fill('입력 중인 손님')
        page.locator('#inpKakao').fill('draft-kakao')
        page.locator('#inpPrice').fill('5000')
        snapshot = page.evaluate('JSON.stringify(Object.fromEntries(Object.entries(localStorage).sort()))')
        page.locator('#btnRegHistory').click()
        page.locator('#regHistoryPrev').click()
        page.locator('#regHistoryX').click()
        self.assertEqual(page.locator('#inpTikTok').input_value(), '입력 중인 손님')
        self.assertEqual(page.locator('#inpKakao').input_value(), 'draft-kakao')
        self.assertEqual(page.locator('#inpPrice').input_value(), '5,000')
        self.assertEqual(page.evaluate('JSON.stringify(Object.fromEntries(Object.entries(localStorage).sort()))'), snapshot)
        self.assertEqual(page.locator('#stmtDate').input_value(), today)
        page.locator('#btnSubmit').click()
        dates = page.evaluate("Object.entries(localStorage).filter(([k])=>k.startsWith('seori.entry.v1.')).map(([,v])=>JSON.parse(v)).filter(e=>e.tiktok==='입력 중인 손님').map(e=>e.date)")
        self.assertEqual(dates, [today])
        page.locator('#btnRegHistory').click()
        self.assertEqual(page.locator('#regHistoryCount').inner_text(), '4건')

    def test_keyboard_close_backdrop_and_all_tabs(self):
        page, _ = self.open_app()
        page.locator('#btnRegHistory').focus()
        page.keyboard.press('Enter')
        self.assertTrue(page.locator('#regHistoryX').evaluate('el => el === document.activeElement'))
        page.keyboard.press('Shift+Tab')
        self.assertTrue(page.locator('#regHistoryToday').evaluate('el => el === document.activeElement'))
        page.keyboard.press('Tab')
        self.assertTrue(page.locator('#regHistoryX').evaluate('el => el === document.activeElement'))
        page.keyboard.press('Escape')
        self.assertTrue(page.locator('#regHistorySheet').is_hidden())
        self.assertTrue(page.locator('#btnRegHistory').evaluate('el => el === document.activeElement'))
        self.assertEqual(page.evaluate('document.body.style.overflow'), '')
        for tab in ('statement', 'customers', 'sales'):
            page.locator(f'.tabbar [data-tab="{tab}"]').click()
            page.locator('#btnRegHistory').click()
            self.assertTrue(page.locator('#regHistorySheet').is_visible())
            page.locator('#regHistoryBg').click(position={'x': 5, 'y': 5})
            self.assertTrue(page.locator('#regHistorySheet').is_hidden())
            self.assertTrue(page.locator('#tab-' + tab).is_visible())

    def test_mobile_and_desktop_layout(self):
        for width, height in ((320,568),(390,844),(1440,900)):
            with self.subTest(width=width):
                page, _ = self.open_app(width,height)
                page.locator('#btnRegHistory').click()
                dimensions = page.locator('.rh-sheet').evaluate('el => ({width:el.scrollWidth,client:el.clientWidth,height:el.getBoundingClientRect().height})')
                self.assertLessEqual(dimensions['width'], dimensions['client'])
                self.assertLessEqual(dimensions['height'], height)
                self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth'), width)
                table = page.locator('.rh-table').bounding_box()
                self.assertGreaterEqual(table['x'], 0)
                self.assertLessEqual(table['x'] + table['width'], width)
                page.locator('#regHistoryToday').click()


if __name__ == '__main__':
    unittest.main(verbosity=2)
