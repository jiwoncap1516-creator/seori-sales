/* 서리놀이터 정산서 — 서비스 워커
   앱 껍데기(index.html · manifest · 아이콘)를 캐시해 오프라인에서도 열린다.
   캐시 이름은 화면을 바꿀 때마다 올린다 — v23 = 3번 탭 고객분류표 개편(상단 반 가르기 📒 고객 주소록 | 🤖 AI CS·발송요청 · 평소 전체 손님 접힘 · 입금확인·발송요청 손님만 AI 분류 카드 · 📋 복사) · 🤖 AI CS·발송요청 보드 시트(shops/seori/ai_cs_board/latest 실시간 · 없으면 ai_send_queue + 안내 · 📤 카카오톡 공유하기) · 2번 탭 일괄 AI대행발송(전체 선택 · 상태 필터 성공/못함/대기 · ⚠️ 발송못함 → 🔄 AI 재발송) · ⚡ 원클릭전송 서리놀이터 1:1 채팅 직통 주소 (v22 원클릭전송·AI대행발송·사진 이중 저장 · v21 화면·스크롤 유지 · v20 슬림 검색바 · v19 사진 영구 저장 · v18 이하 기능은 그대로 · 아이콘은 v14 A안 그대로 ?v=14).
   · 화면 이동(navigation): 네트워크 우선 → 실패하면 캐시 → 그래도 없으면 index.html
   · 그 밖의 정적 파일: 캐시 우선 → 없으면 네트워크(받으면 캐시에 저장)
   판매·단골·주소 데이터는 기기(localStorage)에 먼저 저장되고, Firebase Firestore 요청은
   바깥 오리진(`shops/seori`)이라 이 워커가 건드리지 않는다. Firebase SDK(www.gstatic.com)만 따로 캐시한다. */
/* v23: 고객분류표 AI CS·발송요청 개편 · ai_cs_board/latest · 일괄 AI대행발송·상태 필터·재발송 */
const CACHE = 'seori-sales-v23';
const ASSETS = [
  './',
  './index.html',
  './manifest.webmanifest?v=14',
  './icon-192.png?v=14',
  './icon-512.png?v=14',
  './icon-512-maskable.png?v=14',
  './icon-180.png?v=14'
];

self.addEventListener('install', (e) => {
  e.waitUntil(
    caches.open(CACHE)
      .then((c) => c.addAll(ASSETS))
      .catch(() => {})
      .then(() => self.skipWaiting())
  );
});

self.addEventListener('activate', (e) => {
  e.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener('fetch', (e) => {
  const req = e.request;
  if (req.method !== 'GET') return;

  let url;
  try { url = new URL(req.url); } catch (err) { return; }

  /* Firebase SDK: 한 번 받으면 캐시에서 (오프라인에서도 앱이 뜨게) */
  if (url.hostname === 'www.gstatic.com' && url.pathname.indexOf('/firebasejs/') === 0) {
    e.respondWith(
      caches.match(req).then((hit) => hit || fetch(req).then((res) => {
        const copy = res.clone();
        caches.open(CACHE).then((c) => c.put(req, copy)).catch(() => {});
        return res;
      }).catch(() => hit))
    );
    return;
  }

  if (url.origin !== self.location.origin) return;

  if (req.mode === 'navigate') {
    e.respondWith(
      fetch(req)
        .then((res) => {
          if (res && res.ok) {
            const copy = res.clone();
            caches.open(CACHE).then((c) => c.put(url.href, copy)).catch(() => {});
          }
          return res;
        })
        .catch(() => caches.match(url.href)
          .then((hit) => hit || caches.match('./index.html'))
          .then((hit) => hit || caches.match('./')))
    );
    return;
  }

  e.respondWith(
    caches.match(req).then((hit) => hit || fetch(req).then((res) => {
      if (res && res.status === 200 && res.type === 'basic') {
        const copy = res.clone();
        caches.open(CACHE).then((c) => c.put(req, copy)).catch(() => {});
      }
      return res;
    }).catch(() => hit))
  );
});

