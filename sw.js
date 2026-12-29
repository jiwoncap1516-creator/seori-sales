/* 서리놀이터 정산서 — 서비스 워커
   [v37] 🔍 검색 카드 🧾 구매기록 날짜별 묶음 — MM월 DD일 최신순 한 줄씩(12월 29일 12번(20,000) 18번(20,000) 총 2개 40,000원 📷2) · 외 N건 잘림 없이 전체 날짜 · 날짜 줄 누르면 그날 사진 썸네일 펼침 · 사진 누르면 크게 보기 · 택배비 무료/별도 문구 제거 · 하단 누적 합계 '총 N개 · XXX,XXX원' · v36 이하 그대로
   [v34] 🏷️ 드림 정산식 셀러 UI — 판매 입력 헤더 셀러 알약(한 번 고르면 바꿀 때까지 쭉 유지 · 새로고침에도) · 한 줄 슬림 표(번호|틱톡|카톡|셀러|가격|관리 · 셀러는 둥근 알약) · 행 알약 톡 → #N번부터 끝까지(기본)/이 1줄만 바꾸기 시트(↩️ 복구) · (+)·⚙ 셀러 → 셀러 관리 시트(추가·삭제+복구·날짜 전체/미지정만 일괄) · v33 셀러 바·행 select·폼 select 제거 · 매출 탭 셀러별 매출·사진·초안 이하 그대로
   [v33] 🏷️ 시트(날짜) 전체·미지정만 셀러 일괄 지정(작은 버튼 11px · ↩️ 복구) · 한 번 지정한 셀러 쭉 유지(sticky · 칩 클릭 시 폼 셀러 동기화 · 삭제된 셀러 미지정 폴백) · v32 셀러 등록·삭제 바·행별 선택·매출 탭 셀러별 매출 이하 그대로
   [v32] 🏷️ 셀러 등록·삭제 바(정산표 바로 위 · 작게 11~12px) · 행별 작은 셀러 선택칸(틱톡 칸 이름 아래) · 📊 매출 탭 셀러별 매출 요약(누르면 그 셀러 입력 건만) — 셀러 목록은 기기 + Firestore config/sellers 실시간 공유 · entries.seller 추가(없던 건 미지정) · v31 이하 그대로
   [v29] ✏️ 2번 탭 개인정산서 클릭 인라인 편집·자동 저장·↩️ 복구 · ⚠️ 비슷한 이름 경고 · 📅 1번 탭 달력 과거 날짜 entries 수정
   [v28] 🧹 localStorage 저장공간 자동 정리·기록 복구 — lsSet QuotaExceededError 시 안전한 찌꺼기(archives · 7일 넘은 entries · photo_items 사본)만 골라 gcLocalStorage() → 재시도 → 오늘·어제 외 오래된 entries 부터 순차 제거 → 그래도 안 되면 메모리(LS_MEM)로 화면·클라우드 저장 계속 · 부팅·재연결 때 사용량 높으면 자동 정리 + QuotaExceededError·오늘 entries 0건이면 netPullFromServer 로 즉시 복구 · v27 🔄 서버 재연결·새로고침 알약·배너 그대로.
   앱 껍데기(index.html · manifest · 아이콘)를 캐시해 오프라인에서도 열린다.
   캐시 이름은 화면을 바꿀 때마다 올린다 — v27 = 🔄 서버 재연결·새로고침 알약·끊김 배너 · v26 = 💬 카톡 닉네임 인라인·후보 칩·📅 1·2번 탭 미니 달력 · v25 = 🗂️ CS 확인 보드(한 명씩 크게 보기 · shops/seori/cs_items 실시간 해결/보류/삭제 동기화 · 아줌마 전달용) · v24 = ⚡ 원클릭전송 사진 전체(개별) 650ms 순차 저장 + 시분초 타임스탬프(_HHMMSS·같은 초 -2, -3) · ⬇️ 사진만 다운로드 · 비즈파트너/다른 앱에 다녀와도 화면 상태 유지(펼친 사진 박스 PH_OPEN · 2번 탭 상태 필터 · 체크한 손님 선택 · 원클릭전송/visibilitychange/pageshow/실시간 재렌더 스크롤 보호) (v23 고객분류표 AI CS·발송요청 개편 · v22 원클릭전송·AI대행발송·사진 이중 저장 · v21 화면·스크롤 유지 · v20 슬림 검색바 · v19 사진 영구 저장 · v18 이하 기능은 그대로 · 아이콘은 v14 A안 그대로 ?v=14).
   · 화면 이동(navigation): 네트워크 우선 → 실패하면 캐시 → 그래도 없으면 index.html
   · 그 밖의 정적 파일: 캐시 우선 → 없으면 네트워크(받으면 캐시에 저장)
   판매·단골·주소 데이터는 기기(localStorage)에 먼저 저장되고, Firebase Firestore 요청은
   바깥 오리진(`shops/seori`)이라 이 워커가 건드리지 않는다. Firebase SDK(www.gstatic.com)만 따로 캐시한다. */
/* v36: 🎨 2번 탭 개인정산서 AI대행발송 결과 표시 — 맨 위 빨간 발송 실패 카드(틱톡→카톡 같은 큰 굵은 제목 · 실패 사유 배지 · 🔄 다시 보내기 · 📋 카톡복사 · 항상 펼침) → 중간 ⏳ 대기 중 (N명) → 맨 아래 ✅ 발송 완료 (N명) 접힘 바(기본 접힘) + 한 줄 요약 · 🚫 취소됨(cancelled)은 대기와 섞지 않고 따로 · 필터 칩(성공/못함/대기) 누르면 그 상태 카드가 바로 펼쳐짐 · v35 이하 그대로
   /* v35: 🚀 최종개편 — 공통 상단 고정 헤더(선택 날짜 총매출 배지 · 택배비 제외) + 🔍 전 날짜 통합 검색 + 📅 달력 · 2번 탭 상품 합계/택배비 분리 + 📄 A4 한눈에 · 3번 탭 🤖 CS 카드 + 📦 AI 로젠송장(rosen_requests) · v34 이하 그대로
   /* v34: 🏷️ 드림 정산식 셀러 UI(헤더 셀러 알약 · 슬림 표 셀러 알약 · #N번부터 끝까지 시트 · ⚙ 셀러 관리 시트)
   v33: 🏷️ 시트별 셀러 일괄 지정(이 날 전체 · 미지정만 · ↩️ 복구) · 셀러 쭉 유지(sticky)
   v32: 🏷️ 셀러 등록·삭제·셀러별 매출(정산표 위 작은 바 · 행별 셀러 선택 · 매출 탭 셀러별 합계)
   v31: 🤖 AI대행발송 배너 — 보고 있는 날짜의 손님 카드 기준으로 집계(대기 requested / 못함 failed 구분 · 0건이면 숨김) · 🧾 1번 탭 가격 초안 1,000 미만은 '천원' 단위 + 'N → N,000원' 칩 · 📐 2번 탭 상단 sticky 툴바·안내줄·상단 요약 슬림 → 첫 화면에 고객 카드 보임
   v30: 🔒 전앱 화면·입력·사진 유지 — 입력 즉시 저장(디바운스 0) · 1번 탭 판매 입력·신규 손님 등록·주소 붙여넣기·카톡 이름·등록 내역 날짜 초안 · 사진(IndexedDB)·PIN 세션·탭·스크롤 유지
   v29: ✏️ 개인정산서 클릭 인라인 편집·자동 저장·↩️ 복구 · ⚠️ 비슷한 이름 경고 · 📅 1번 탭 과거 날짜 entries 수정 · v28 저장공간 자동 정리·복구 이하 그대로 */
const CACHE = 'seori-sales-v37';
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

