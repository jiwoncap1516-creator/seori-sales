/* 서리놀이터 정산서 — 서비스 워커
   [v26] 2번 탭 카드 💬 카톡 닉네임 인라인 기록·동명이인 후보 칩(cand[] · failReason fallback — '·' 구분·중첩 괄호 지원) → 🔄 AI 재발송 강조 · 📅 1·2번 탭 미니 달력(매출 건수·날짜 이동) · 긴 발송못함 배지 줄바꿈 · v25 CS 확인 보드 그대로.
   앱 껍데기(index.html · manifest · 아이콘)를 캐시해 오프라인에서도 열린다.
   캐시 이름은 화면을 바꿀 때마다 올린다 — v25 = 🗂️ CS 확인 보드(한 명씩 크게 보기 · shops/seori/cs_items 실시간 해결/보류/삭제 동기화 · 아줌마 전달용) · v24 = ⚡ 원클릭전송 사진 전체(개별) 650ms 순차 저장 + 시분초 타임스탬프(_HHMMSS·같은 초 -2, -3) · ⬇️ 사진만 다운로드(글 복사·비즈파트너 없이, 카드 하단 1줄 3칸 가운데 48px 버튼) · 2번 탭 콜라주(한 장으로 합치기·합본 미리보기) UI 제거 · 비즈파트너/다른 앱에 다녀와도 화면 상태 유지(펼친 사진 박스 PH_OPEN · 2번 탭 상태 필터 · 체크한 손님 선택 · 원클릭전송/visibilitychange/pageshow/실시간 재렌더 스크롤 보호) (v23 고객분류표 AI CS·발송요청 개편 · v22 원클릭전송·AI대행발송·사진 이중 저장 · v21 화면·스크롤 유지 · v20 슬림 검색바 · v19 사진 영구 저장 · v18 이하 기능은 그대로 · 아이콘은 v14 A안 그대로 ?v=14).
   · 화면 이동(navigation): 네트워크 우선 → 실패하면 캐시 → 그래도 없으면 index.html
   · 그 밖의 정적 파일: 캐시 우선 → 없으면 네트워크(받으면 캐시에 저장)
   판매·단골·주소 데이터는 기기(localStorage)에 먼저 저장되고, Firebase Firestore 요청은
   바깥 오리진(`shops/seori`)이라 이 워커가 건드리지 않는다. Firebase SDK(www.gstatic.com)만 따로 캐시한다. */
/* v25: CS 확인 보드(cs_items 실시간 · 한 명씩 크게 · 해결/보류/삭제/전체 삭제 · 아줌마 전달용) · v24 원클릭전송·⬇️·콜라주 UI 제거·상태 유지 그대로 */
const CACHE = 'seori-sales-v26';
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

