/* 서리놀이터 정산서 — 서비스 워커
   앱 껍데기(index.html · manifest · 아이콘)를 캐시해 오프라인에서도 열린다.
   캐시 이름은 화면을 바꿀 때마다 올린다 — v20 = 1·2·3번 탭 공통 40px 슬림 상단 고정 검색바(.sbar · sticky top:0 · 결과 수 배지 · ✕ 지우기) — 1번 탭 오늘 등록 내역(이름·틱톡·카톡·번호) · 2번 탭 손님별 정산서(이름·틱톡·카톡 · 하루 요약 숫자는 전체 그대로) · 3번 탭 고객분류표(기존 searchwrap → 같은 .sbar) (v19 사진 영구 저장·날짜별 조회 · v18 이하 기능은 그대로 · 아이콘은 v14 A안 그대로 ?v=14).
   · 화면 이동(navigation): 네트워크 우선 → 실패하면 캐시 → 그래도 없으면 index.html
   · 그 밖의 정적 파일: 캐시 우선 → 없으면 네트워크(받으면 캐시에 저장)
   판매·단골·주소 데이터는 기기(localStorage)에 먼저 저장되고, Firebase Firestore 요청은
   바깥 오리진(`shops/seori`)이라 이 워커가 건드리지 않는다. Firebase SDK(www.gstatic.com)만 따로 캐시한다. */
/* v20: 1·2·3번 탭 공통 40px 슬림 상단 고정 검색바(.sbar) */
const CACHE = 'seori-sales-v20';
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

