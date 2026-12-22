# 🧾 서리놀이터 정산서

서리놀이터 매장 정산 앱 — **판매 입력 · 개인정산서 · 고객분류표** 세 화면.
폰 홈 화면에 설치해 쓰는 독립 웹앱(PWA)이고, 여러 기기가 Firebase 로 실시간으로 같은 데이터를 본다.

- 주소: **https://jiwoncap1516-creator.github.io/seori-sales/**
- 초기 비밀번호: **1515** (앱 안 `개인정산서` 맨 아래 `🔒 비밀번호 변경` 에서 바꿀 수 있음)

## v33 (2026-12-22) — 🏷️ 시트(날짜) 전체·미지정만 셀러 일괄 지정 · 한 번 지정한 셀러 쭉 유지

지원님 요청(#36121): "하나씩 안하고 시트별로 아니면 지정하면 쭉 가는걸로 해줘". **v32 셀러 바·행별 선택·매출 탭 이하 화면과 기능은 그대로** — 작은 일괄 버튼 2개만 셀러 바 끝에 얹었습니다(11px · 높이 24px · 정산표 줄높이 43px 그대로).

### ① 이 날 전체 · 미지정만 — 시트(보고 있는 날짜) 한 번에 지정
- 셀러 바 끝에 아주 작은 버튼 두 개: **`▸ 미영 전체`**(지금 고른 셀러가 대상) · **`미지정만`**(셀러가 비어 있는 줄만). 대상 셀러는 입력 폼의 `셀러 [▾]`(마지막 선택) 또는 셀러 칩으로 정합니다.
- `▸ [셀러] 전체` 1탭 → 보고 있는 날짜(오늘·과거 날짜 포함) 시트의 **모든 줄**을 그 셀러로 즉시 저장·동기화. `미지정만` 1탭 → **비어 있는 줄만** 채우고, 이미 다른 셀러가 붙은 줄은 그대로 보호합니다.
- **토스트 `↩️ 복구`** — 바꾸기 전 각 줄의 원래 셀러 값을 그대로 되살립니다(여러 셀러가 섞여 있어도 정확히).
- **미지정으로 일괄 되돌리기** — 셀러 바의 `미지정` 칩을 누르면 대상이 미지정이 되어 `▸ 미지정 전체` 가 나오고, 1탭으로 그 날 전체를 미지정으로 되돌립니다(↩️ 복구 가능). 입력 폼 셀러를 `미지정` 으로 고른 때도 같음.
- 쓸 일이 없을 때(대상 셀러 없음 + 이 날짜에 셀러 붙은 줄 없음 + 미지정 필터 아님)는 버튼을 숨겨 **v32 셀러 바 높이(390 1줄 32px) 그대로**.

### ② 한 번 지정하면 쭉 (sticky)
- `셀러 [▾]` 를 한 번 고르면 새 판매를 계속 등록해도, 날짜를 옮겨도, 새로고침·앱 재실행을 해도 그 셀러로 쭉 들어갑니다(`seori.seller.last.v1`).
- **셀러 칩을 눌러 필터링할 때도** 입력 폼 셀러가 그 셀러로 맞춰집니다(이어서 등록하는 판매도 같은 셀러). 단 `전체` 필터 칩과 `미지정` 칩은 마지막 셀러를 그대로 둡니다.
- 마지막 셀러가 삭제된 경우에만 안전하게 `미지정` 으로 폴백하고 `seori.seller.last.v1` 도 비웁니다(로컬 삭제 · 다른 폰에서 삭제 · 새로고침 모두).

### ③ 검증 · 버전
- `sw.js` 캐시 **`seori-sales-v33`** · `index.html` `data-ver="v33"` / `<meta name="app-version" content="v33">` · v14 아이콘 `?v=14` ASSETS 그대로.
- 로컬 격리 검사 `tests/test_v33_ui.py` **54/54** (`?mock=1` · 390×844 · 1280×900 · 320×568 · 외부 요청 0): 과거 날짜(어제 10건) `▸ 미영 전체` 1탭 → 전 줄 변경·매출 탭 셀러별 매출 반영·새로고침 유지 · `↩️ 복구` 원래 셀러 값 정확 복원 · `미지정만` 이 지정된 줄 보호 · `▸ 미지정 전체` 되돌리기+복구 · 연속 3건 등록·날짜 이동·새로고침·칩 클릭 뒤에도 같은 셀러 쭉 · 삭제된 셀러 폴백 · 390/1280/320 가로 넘침 0 · 콘솔 오류 0.
- Firestore 검사 구역 `tests/test_v33_cloud_sync.py` **19/19** (`shops/seori-test33` · 끝나면 비움): `▸ 미영 전체` → `entries.seller` 6건 → 다른 폰 실시간 · `↩️ 복구` 원복 → 다른 폰 · `미지정만` 보호(지수 1건) → 다른 폰 · 폼 셀러 새 판매 → `entries.seller` · 새로고침 뒤에도 미영으로 새 판매 · **운영 `shops/seori` 요청 0건**.
- 회귀: `tests/test_v32_ui.py` 57/59 (정적 v32 표기 2개만 FAIL — v33 표기로 바뀐 것) · `tests/test_v29_ui.py` 117/119 (정적 v29 표기 2개만 FAIL — v32 때와 같음).
- 라이브 읽기 전용 확인 `tests/test_v33_live_readonly.py` **31/31** — 배포 `?v=33` · `sw.js` 캐시 `seori-sales-v33` · `index.html`·`sw.js` md5 로컬과 일치 · 1515 잠금 해제 · 실시간 알약 · 배너 숨김.
  · 오늘(12/22) entries 0건이라 12/21(28건 · 372,000원)을 1번 탭·매출 탭 달력으로 선택해 읽기만: 셀러 칩 `전체 37.2만 (28)` + `미지정 37.2만 (28)` = 서버 집계 · 등록 셀러 목록 `config/sellers` = `['배우님','신입님']`(다른 기기에서 등록된 것 그대로 읽기만) · 줄마다 셀러 선택칸 28개 · 줄높이 43px 그대로.
  · 🏷️ v33 일괄 버튼 — 대상 셀러 없음(새 기기 last 없음)·미지정 줄만인 이 날짜에서는 평소 숨김(v32 바 높이 그대로 · 1280 1줄) · `미지정` 칩 클릭(로컬 필터만 · 쓰기 없음) → `▸ 미지정 전체` 보임 · `미지정만` 숨김 · 24px/11px · 390·1280·320 넘침 0 (`_test/v33_live/live_v33_390_tab1_filter_unassigned.png` · `live_v33_1280_tab1_bulkbar.png` · `live_v33_320_tab1_seller_bar.png`) — **일괄 적용·복구 버튼은 라이브에서 누르지 않음(쓰기 0)**.
  · 매출 탭 12/21 상세 셀러별 매출 `전체 28건 372,000원` + `미지정 28건 372,000원` · 입력 내역 필터 `미지정 28건 / 전체 28건` · 320 넘침 0 · 콘솔 오류 0.
  · 운영 Firestore 쓰기 요청 **0건** · 앞뒤 스냅샷 547문서 md5 동일(`a5e301b3d5`) · 스크린샷 `_test/v33_live/`: `live_v33_390_tab1_seller_bar.png` · `live_v33_390_tab1_filter_unassigned.png` · `live_v33_390_sales_seller_summary.png` · `live_v33_390_sales_filter.png` · `live_v33_1280_tab1_seller_bar.png` · `live_v33_1280_tab1_bulkbar.png` · `live_v33_1280_sales_seller_summary.png` · `live_v33_320_tab1_seller_bar.png`

## v32 (2026-12-22) — 🏷️ 셀러 등록·삭제 바(정산표 위) · 행별 작은 셀러 선택 · 셀러별 매출

지원님 요청: "서리놀이터정산서 셀러등록 셀러별매출확인 할수있도록 그냥 등록은 엑셀등록처럼 쉽게 정산표 위에 작게...등록 삭제 되게...해줘" · "그냥 작고 글씨 작고 넣고 빼고 쉽게" · "기존 변화하지말고". **v31 이하 화면·기능은 그대로** — 새 요소만 얇게 끼워 넣었습니다(정산표 줄높이 42/43px · 칸 순서 번호·틱톡·카톡·가격·관리 그대로).

### ① 정산표 바로 위 — 셀러 등록·삭제 바 (11~12px · 칩 24px · 입력칸 26px)
- `[셀러명]` 입력 + `＋` 버튼(Enter 즉시 등록 · 앞뒤 공백 제거 · 빈 이름 무시 · 중복 이름 차단 · 최대 16자 · 30명까지) → 칩은 `전체 16.1만 (20) | 미영 1.2만 (1) × | 지수 0.8만 (1) × | 미지정 14.1만 (18)` — 390px 에서는 얇게 자연스럽게 줄바꿈.
- 칩을 누르면 그 셀러(또는 미지정)만 정산표에 보이고, 활성 칩에 생기는 `✎` 로 이름을 그 자리에서 수정(Enter), `×` 로 삭제 요청 → **토스트 `↩️ 복구`** 로 되살림. 판매가 없는 셀러는 토스트로 안내.
- 이름을 고치면 그 셀러로 적힌 판매 줄(`entries.seller`)도 새 이름으로 바뀌고 `↩️ 복구` 로 함께 되돌림. 셀러를 삭제해도 판매 줄은 그대로 남아 점선 칩(`외부 셀러`)으로 필터할 수 있음.

### ② 판매 건별 셀러 — 작은 선택칸
- 1번 탭 판매 입력 폼(`krow` 아래)에 `셀러 [미지정 ▾]` 한 줄(27px · 12px) — 마지막에 고른 셀러를 기억(`seori.seller.last.v1` → 새로고침 유지).
- 정산표 각 줄은 틱톡 칸 안 이름 아래에 작은 셀러 선택칸(17px · 10.5px) — 바꾸면 바로 저장·동기화, `↩️ 복구` 가능. 셀러 값이 없던 기존 건은 `미지정`으로 표시되고 총매출에는 그대로 포함.

### ③ 📊 매출 탭 — 셀러별 매출 요약 (기본 총매출 달력 그대로)
- 날짜 상세(`#detailCard`) 상단에 `🏷️ 셀러별 매출` 작은 줄 — 전체 · 셀러별(금액순) · 미지정의 건수와 금액. 줄을 누르면 아래 `📝 입력 내역` 이 그 셀러만 보임(`미영 3건 / 전체 20건`). 기간(날짜 두 번) 선택 시에는 기간 합계 줄로만 표시.

### ④ 저장 · 동기화 · 안정성
- 셀러 목록: 이 기기 `seori.sellers.v1` + Firestore **`shops/seori/config/sellers`** 한 문서(`{list, updatedAt}`) 실시간 동기화(기존 `config/prices` 와 같은 방식) — 다른 폰·사장님 폰에서 바로 공유.
- 판매 건 `entries` 에 `seller` 필드 추가 — `cleanDoc`·`loadState` · 백업 스냅샷(`seori.dayclose.v1.last`·`recs`) · `config/dayclose` · 복구에 그대로 실림. `seller` 를 모르는 기존 저장 호출(이름·금액 수정 등)은 `saveLocal` 에서 기존 셀러 값을 보존.
- `sw.js` 캐시 **`seori-sales-v32`** · `index.html` `data-ver="v32"` / `<meta name="app-version" content="v32">` · v14 아이콘 `?v=14` ASSETS 그대로.
- 로컬 격리 검사 `tests/test_v32_ui.py` **59/59** (`?mock=1` · 390×844 · 1280×900 · 320×568 · 외부 요청 0): 등록(버튼·Enter)·공백·중복·빈 이름 · 삭제+↩️ 복구 · 이름 수정+복구 · 행별 셀러 변경+복구 · 필터(전체/셀러/미지정/0건 안내) · 폼 셀러·마지막 선택 기억 · 새로고침 유지 · 매출 탭 셀러별 합계(단일·기간) 정확성 · 입력 내역 필터 · 셀러 없던 기존 건 미지정 · 줄높이 43px 그대로 · 가로 넘침 0 · 콘솔 오류 0 · 태국어·영어 셀러 이름.
- Firestore 검사 구역 `tests/test_v32_cloud_sync.py` **15/15** (`shops/seori-test32` · 끝나면 비움): 셀러 등록 → `config/sellers` → 다른 폰 실시간 · 줄별 셀러 → `entries.seller` → 다른 폰 실시간 · 폼 셀러 새 판매 → `entries.seller` · 삭제 → 다른 폰 → ↩️ 복구 → 다른 폰 · **운영 `shops/seori` 요청 0건**.
- 회귀: `tests/test_v29_ui.py` 117/119 (정적 v29 표기 2개만 FAIL — v31 때와 같음) · `_test/v30/test_v30.py` 12/13 (정적 v30 표기 1개만 FAIL).
- 라이브 읽기 전용 확인 `tests/test_v32_live_readonly.py` **27/27** — 배포 `?v=32` · `sw.js` 캐시 `seori-sales-v32` · `index.html`·`sw.js` md5 로컬과 일치 · 1515 잠금 해제 · 실시간 알약 · 배너 숨김.
  · 오늘(12/22) entries 0건이라 12/21(28건 · 372,000원)을 1번 탭·매출 탭 달력으로 선택해 읽기만: 칩 `전체 37.2만 (28)` + `미지정 37.2만 (28)` = 서버 집계 · 줄마다 셀러 선택칸 28개 · 줄높이 43px 그대로 · 바 얇음(390 2줄 · 1280 1줄 · 입력칸 26px/칩 24px/선택칸 17px · 글자 11/10.5px) · 미지정 칩 필터(로컬만) 28줄 · 매출 탭 셀러별 매출 `전체 28건 372,000원` + `미지정 28건 372,000원` · 입력 내역 필터 `미지정 28건 / 전체 28건` · 320 넘침 0 · 콘솔 오류 0.
  · 운영 Firestore 쓰기 요청 **0건** · 앞뒤 스냅샷 547문서 md5 동일(`c0551edebf`) · 스크린샷 `_test/v32_live/`: `live_v32_390_tab1_seller_bar.png` · `live_v32_390_tab1_filter_unassigned.png` · `live_v32_390_sales_seller_summary.png` · `live_v32_390_sales_filter.png` · `live_v32_1280_tab1_seller_bar.png` · `live_v32_1280_sales_seller_summary.png` · `live_v32_320_tab1_seller_bar.png`

## v31 (2026-12-22) — 🤖 AI대행발송 배너 날짜·실패 구분 · 🧾 가격 초안 '5 천원' · 📐 2번 탭 첫 화면 다이어트

실사용 QA(2026-12-22) 수정 승인("다가자")으로 고친 3가지. **v30 화면·입력·사진 유지 · v29 인라인 편집 이하 기능은 그대로.**

### ① 🤖 AI대행발송 배너 — 지금 보고 있는 날짜의 손님 카드 기준, 대기/못함 구분
- 예전 `updateAiBanner()` 는 날짜와 상관없이 `AIQ.items` 전체에서 `status !== 'sent'`(= failed 포함)를 `AI대행발송 요청 24건`으로 세어 다른 날짜·다른 날 실패까지 섞이고, 실패를 대기처럼 보여 줬습니다.
- 이제 `aiCountsForDate(date)` — 2번 탭이 보고 있는 날짜(`#stmtDate`)의 손님 그룹을 카드와 같은 키(`photoKeyOf` = `날짜|g:그룹키`)로 찾아 셉니다(카드 필터 칩 `v23PaintFilterCounts` 와 같은 기준).
  - ⏳ 대기(`requested`) 있음 → `🤖 AI대행발송 대기 N건 · 이름 외 N명` (못함도 있으면 `🤖 AI대행발송 대기 N건 · ⚠️ 못함 M건`)
  - ⚠️ 못함(`failed`)만 → `⚠️ 발송 못함 N건 · 확인 필요` (`#aiBanner.warn` 코랄 강조)
  - 둘 다 0건 → **배너 숨김**
- 날짜별 카드 칩(`전체 / 성공 / 못함 / 대기`)은 AI대행발송 큐가 도착한 뒤에는 실제 큐와 그 날짜 손님 카드 기준으로 일치합니다(라이브 12-21 큐 8건 = 칩 성공 7 · 못함 1 · 대기 0). QA 때 12-21 칩이 0으로 보인 것은 큐 스냅샷 도착 전에 측정된 것(잠시 뒤 자동 반영). 12-20 처럼 큐에 남은 옛 기록(삭제된 줄의 키)은 카드가 없으므로 칩·배너 어느 쪽에도 세지 않습니다.

### ② 🧾 1번 탭 가격 초안 '5 원' → '5 천원'
- 1,000 미만 숫자(천원 단위로 바뀔 값, `kUnit` 과 같은 조건)를 입력·복원한 상태에서는 단위표시(`#priceUnit`)가 **`천원`** 이고 칩이 **`5 → 5,000원`** 으로 바로 보입니다 — 값 자체는 그대로 두고(blur·등록 때 `kUnit` 적용) 표시만 바꿔 `5 원` 처럼 보이지 않게.
- 5,000원 이상 직접 입력(`4500` · `3000`)은 그대로 `원` · 값 변환 없음. `5` 를 복원해 그대로 등록하면 5,000원 저장(기존 규칙). '천원' 두 글자가 숫자와 겹치지 않게 입력칸 오른쪽 여백(`.of .won-in.kpend` 40px).

### ③ 📐 2번 탭 상단 sticky 다이어트 (390×844)
- QA: 상단 고정 요소(검색 · 전체선택/AI대행발송 · 필터칩 · 배너 · 안내줄)가 너무 두꺼워 첫 화면에 고객 카드가 7px 만 보였음.
- `#stmtTop` sticky 툴바 **157 → 120px** (검색바 40→32 · 전체선택/AI 40→30 · 필터칩 30→24 · 배너 29→~22 · 간격), 안내줄 `#v29Hint` **53 → 22px** 한 줄(`✏️ 이름 · 순번 · 금액 톡 → 수정 · 자동 저장 · ↩️ 복구`), 계좌줄 · 날짜줄 · 합계 카드 여백/글자 살짝 슬림(합계 카드의 중복 날짜 `#stmtDateLabel` 은 숨김 — 바로 위 날짜줄에 표시).
- 결과: 390×844 첫 화면에서 첫 고객 카드 **218px 노출**(이름 · 상태 배지 · 틱톡/카톡 · 첫 줄 금액까지). 검색·전체선택/AI·필터칩·배너는 그대로 sticky 안에 있고 스크롤해도 상단 고정. 320×568 가로 넘침 0 (320 첫 화면에 카드는 아직 아래 — 참고).

### ④ 버전 · 파일 · 검증
- `sw.js` 캐시 **`seori-sales-v31`** · `index.html` `data-ver="v31"` / `<meta name="app-version" content="v31">` · v14 아이콘 `?v=14` ASSETS 그대로.
- 격리 검증 `work/_verify_v28_v31/test_seori_v31.py` **27/27** (mock Firestore · 390×844 · 320×568 · 수정 전 HEAD v30 과 비교):
  · 이전(v30) 버그 재현: 12/18(큐 0건)인데도 배너 `AI대행발송 요청 17건 · 겨울 외 16명` · 가격칸 `5` + 새로고침 = `5` + `원` · 첫 화면 카드 8px
  · v31: 12/18 → 배너 숨김 · 칩 3/0/0/0 · 12/19 → `⚠️ 발송 못함 11건 · 확인 필요`(warn) · 칩 16/5/11/0 · 12/20 → `🤖 AI대행발송 대기 2건 · ⚠️ 못함 1건` · 칩 5/2/1/2 · 12/21 → `⚠️ 발송 못함 1건 · 확인 필요` · 칩 14/7/1/0 · 12/17 → `🤖 AI대행발송 대기 2건 · 겨울 외 1명` · 칩 2/0/0/2
  · 첫 화면 첫 카드 218px 노출 · sticky 120px(position sticky · 검색/전체선택/AI/칩/배너 포함) · 안내줄 22px · 스크롤 700px 뒤에도 툴바 top 0 · 가로 넘침 0 · 콘솔 오류 0
  · 가격: `5` 입력 중/새로고침 복원 뒤 `단위 천원` · 칩 `5 → 5,000원` · 복원된 `5` 등록 → 5,000원 저장 · `4500` → `4,500 원` 유지 · `3000` → `3,000 원` · `15` blur → `15,000` + 칩 `15 → 15,000원`
  · 스크린샷 `work/_verify_v28_v31/shots/`: `before_seori_tab2_1221_390.png` · `v31_tab2_1221_390.png` · `v31_tab2_1218_390.png` · `v31_tab2_1220_390.png` · `v31_tab2_1221_scrolled_390.png` · `before_seori_price_draft_5_390.png` · `v31_tab1_price_draft_5_after_reload_390.png`
- 라이브 읽기 전용 확인 `work/_verify_v28_v31/live_seori_v31.py` **17/17** — `?v=31` GitHub Pages · `sw.js` 캐시 `seori-sales-v31` · `index.html` md5 로컬과 일치 · `data-ver="v31"` · 1515 잠금 해제 · 실시간 알약
  · 390×844에서 Firestore 실제 `entries` + `ai_send_queue` 로 계산한 기대값과 대조: `12/18` 칩 21/0/0/0 · 큐 0건 → **배너 숨김** · `12/19` 칩 38/27/11/0 · **`⚠️ 발송 못함 11건 · 확인 필요`** · `12/20` 칩 31/19/10/0 · **`⚠️ 발송 못함 10건 · 확인 필요`**(큐 32건 중 3건은 삭제된 줄의 옛 키 — 카드가 없어 안 셈) · `12/21` 칩 14/7/1/0 · **`⚠️ 발송 못함 1건 · 확인 필요`**(큐 8건 = sent 7 + failed 1)
  · 390×844 첫 화면 — 첫 고객 카드 **218px 노출** · sticky 120px · 안내줄 22px · 가로 넘침 0 · 1번 탭 가격칸 `5` → 단위 `천원` · 칩 `5 → 5,000원`
  · 운영 Firestore 쓰기 요청 **0건** · entries·ai_send_queue·cs_items 스냅샷 전/후 동일 · 콘솔/페이지 오류 0
  · 스크린샷 `work/_verify_v28_v31/shots/`: `live_v31_tab2_20261218.png` · `live_v31_tab2_20261219.png` · `live_v31_tab2_20261220.png` · `live_v31_tab2_20261221.png` · `live_v31_tab2_first_390.png` · `live_v31_tab1_price_5_390.png`
- 회귀: `_test/v30/test_v30.py` 기능 12/12 (정적 버전 표기만 v30 기대라 1개 FAIL) · `tests/test_v29_ui.py` 117/119 (정적 v29 표기 2개만 FAIL) · `tests/test_v23_ui.py` 77/81 (정적 v29 표기 2 · `sbarH == 40` 1 · 배너 문구 1 — 모두 v31 에서 의도적으로 바뀜 것)

## v30 (2026-12-21) — 🔒 전앱 화면·입력·사진 유지 보강

- **입력 즉시 저장**: `uiSaveSoon` 디바운스(150ms) 제거 → input/change 마다 바로 `seori.ui_state.v1`
- **초안 확장**: 1번 탭 판매 입력(기존) + 신규 손님 등록(틱톡·카톡) · 주소 붙여넣기(`abText`) · 카톡 이름(`kkInput`) · 등록 내역 날짜(`regHistoryDate`) 임시저장·복원
- 기존 유지(검증): PIN 세션(`seori.pinok.v1`) · 탭·스크롤·검색어·펼침·체크 · 정산서 사진 **IndexedDB(`seori_photos_v1 · buckets`)** · photo_items
- 새로 보이는 문구 없음(한·태·영 그대로)

검사: `_test/v30/test_v30.py` **13/13** (`?mock=1` · 390×844 · 사진 첨부 → `page.reload()` → PIN 안 튕김 · 같은 탭 · 사진·입력·스크롤 그대로)

## 화면

| 탭 | 내용 |
|---|---|
| ✏️ 판매 입력 | 1 단골(칩마다 `✕` 삭제 · 가로 3줄, 넘치면 `＋ N명 더 보기`) → 2 가격(5,000~20,000) → 3 **한 줄 판매 입력**(순번·틱톡·카톡·가격) · 제목 아래 `💾 저장` \| `초기화` \| `↩️ 복구` → 오늘 등록 내역(줄마다 **📷 정산서 사진 + ❌ 삭제** · 사진 찍힌 손님 줄은 초록 배지 `📷N`) |
| 🧾 개인정산서 | 날짜별 총 금액·건수·손님 수, 손님마다 번호별 내역(**상품 번호는 골드 테두리 칩** — v16) · 접었다 펴는 `📷 사진 추가`(`📸 연속 찍기` · `🖼️ 여러 장 올리기` · `＋ 추가` · 썸네일 `✕`) · 카드 맨 아래 **`⚡ 원클릭전송` \| `⬇️`(사진만 다운로드) \| `🤖 AI대행발송`** (v24 1줄 3칸) — 사진은 폰(IndexedDB) + 서버(`photo_items`) 실시간 공유 |
| 👥 고객분류표 | **정산 대상 날짜(2번 탭 날짜 · 기본 오늘)의 정산서 손님만** · 총 구매·총 금액·**산 상품 번호**(`#3 (10,000)`)·주소 요약, 틱톡·카톡·전화번호 검색 |
| 📊 매출 | 하단 탭바 맨 오른쪽 **아주 작은 네 번째 탭** (v15) — 맨 위 **오늘 매출 sticky 고정** → **큰 달력(월~일 · `◀ ▶` 전달/다음달)** → 날짜 1번 클릭 = 그 날 상세(입력 내역 시간별 표 + 저장 내역 마감별 회차 · `전체 선택` · `선택 삭제` · `🗑️` · `↩️ 복구`) · 다른 날 1번 더 = 기간 매출(`✕ 기간 해제`) → **주별(월~일 1~5주차) · 월 매출** |

## v29 에서 바뀐 것 (2026-12-21) — ✏️ 개인정산서 클릭 인라인 편집 · ⚠️ 비슷한 이름 경고 · 📅 1번 탭 달력으로 과거 날짜 수정

지원님 승인 시안(`work/_seori_v29_preview/`) 그대로 구현. **v28 저장공간 자동 정리·복구 · v27 실시간 알약·끊김 배너 · v26 이하 기능은 그대로.**

### ① 2번 탭 `개인정산서` — 엑셀처럼 클릭해서 그 자리에서 편집 · 자동 저장 · ↩️ 복구
- **누를 수 있는 칸 4가지**: 카드 상단 **손님 이름** · **틱톡 칩** · 각 줄의 **순번** · **금액** (평소 모양은 v28 그대로, 작은 ✎ 힌트만 더함 — CSS `::after` 로 그려 글자 내용은 v28 과 같다).
- 누르면 그 칸이 **초록 링 입력칸**으로 바뀌고 바로 아래 편집 줄 `✏️ 6번 순번 고치는 중 [취소][저장]` · `💾 자동 저장 → 1번 탭 · 고객분류표 · 매출 · ↩️ 복구 가능` 이 붙는다.
- **저장 3가지**: Enter · 포커스아웃(다른 곳 클릭) · `[저장]`. **Esc = 취소**.
  - 금액은 1번 탭과 같은 규칙 `8 → 8,000원` (1,000 미만 숫자만 ×1,000). 0원 · 빈 이름 · 이미 있는 순번은 저장하지 않고 안내 토스트만 띄우고 편집 유지.
- 저장하면 `saveLocal('entries', …)` → 이 기기 localStorage + Firestore `shops/seori/entries/{id}` → `state = loadState(); renderAll(); renderStatement()` 로 **1번 탭 원장 · 3번 탭 고객분류표 · 매출 · 카드 합계/택배비/최종 입금액**이 즉시 바뀐다(다른 폰도 실시간).
- 저장 직후 **`↩️ 복구` 버튼 토스트**(7초) — 누르면 저장 전 값으로 되돌리고 `↩️ 되돌렸어요` (entries → Firestore, 이름 합치기였다면 사진 버킷·AI대행발송 상태까지 함께 되돌림). 되돌리기 스냅샷은 화면 메모리(새로고침하면 사라짐, 저장 자체는 남음).

### ② ⚠️ 비슷한 이름 경고 한 줄 (#33839: 경고만 · 합치기 버튼·모달 없음)
- 같은 날짜의 다른 손님(또는 단골) 이름이 **포함 관계**(`사라↔사라언니`, `민정↔김민정`) 또는 **앞 2글자 같고 길이 차 2 이하 변형**(`사라↔사라님`)이면 카드 이름 아래 앰버 한 줄 `⚠️ 비슷한 이름 있음: 사라언니 (13건)` — 서로에게 표시, 단골이면 `(단골)`.
- **이름을 고치는 중에는 입력값에 따라 실시간**으로 바뀐다 — `⚠️ 비슷한 이름 있음: 사라언니 (13건) → 같은 이름으로 저장하면 합쳐져요`.
- 지원님이 이름을 직접 고쳐 **정확히 같은 이름**으로 저장하면 그 그룹에 **자연스럽게 합쳐진다**(`사라 → 사라언니` = 14건). 비슷하지만 다른 이름은 그대로 저장되고 경고 유지 + 저장 토스트에 `⚠️ 비슷한 이름 …` 만 덧붙인다.
- **합쳐질 때 그룹 키(`photoKeyOf` = 날짜|첫 줄 id)가 바뀌면** —
  - **사진 버킷**(`PHOTOS` · `PH_OPEN` · IndexedDB · Firestore `photo_items`)을 새 키로 합치고 `phPersistKeys` + **`phCloudRekey`** 로 문서 pk 도 옮긴다.
  - **AI대행발송 큐**(`AIQ` · Firestore `ai_send_queue`)는 **남는 그룹(대상)의 상태**를 새 키로 옮기고 옛 문서는 지운다(`v29PromoteGroupKey` · `v29AiCloudSet/Delete`). `↩️ 복구` 때 사진 문서 pk · AI 큐 문서까지 원래 키로 되돌린다.
  - 다른 폰은 이름 합치기로 사진 문서 `pk` 가 옮겨진 것을 보고 **로컬 사진 버킷도 따라 옮긴다**(`v29PkLive` · `v29LocalMovePhoto` — 서버에 되돌려 올리지 않음).

### ③ 1번 탭 `판매 입력` — 📅 달력으로 과거 날짜를 불러와 수정·추가·삭제
- 1번 탭 위 **`📅 달력 ▾`** 에서 날짜를 누르면 **2번 탭으로 이동하지 않고 그 자리에서** 그 날짜의 `entries` 등록 내역을 불러온다. (2번 탭 달력은 그대로 그날 정산서로 이동.)
- 상단 바가 앰버색으로 바뀌며 **`⚠️ 12월 20일 (일) 등록 내역 수정 중`** · `12월 20일 (일) · 32건` · **`[오늘로 ↩]`** · 안내 줄 `💾 고치거나 추가하면 12월 20일 매출 · 개인정산서 · Firestore에 바로 자동 저장돼요 · ↩️ 복구 가능` · 제목 `12/20 (일) 등록 내역` · 다음 순번 = 그 날짜의 다음 번호. 오늘 전용 `💾 저장 · 초기화 · ↩️ 복구` 줄은 숨긴다.
- 과거 날짜에서 **인라인 수정 · 추가 등록(`date = 고른 날짜`) · 줄 삭제 · 🔢 번호 정리** 모두 그 날짜 기준으로 `saveLocal('entries')` → Firestore 저장, `↩️ 복구` 토스트로 되돌리기.
- **서버에서 그 날짜 entries 빠짐없이** — 날짜를 고르면 `getDocsFromServer(query(entries, where('date','==',날짜)))` 로 서버를 직접 확인해(로컬 `localStorage` GC 로 빠졌어도) 없는/오래된 줄을 채운다(`v29EnsureDateEntries` · 콘솔 `[v29] 과거 날짜 entries 서버 확인 — 날짜 N건`). 클라우드 연결 직후·재연결 때도 확인.
- 고른 날짜는 **`seori.ui_state.v1.salesDate`** 로 저장돼 새로고침·다시 열기 뒤에도 유지되고 `[오늘로 ↩]` 로 오늘로 돌아온다.

### ④ 버전 · 파일 · 검증
- `sw.js` 캐시 **`seori-sales-v29`** · `index.html` `data-ver="v29"` / `<meta name="app-version" content="v29">` / `서리놀이터 정산서 v29` · v14 아이콘 `?v=14` ASSETS 그대로.
- `tests/test_v29_ui.py` **119/119** — 로컬 `?mock=1` 390×844·320×568: 정적 마커 · 카드 4명/경고 4장 · 순번·금액·이름·틱톡 칩 인라인 편집(Enter·저장 버튼·포커스아웃·Esc·오류 유지·중복 순번) · 8→8,000원 · ↩️ 복구 · 사라→사라언니 자연 합치기(14건·1·3번 탭 즉시 반영·새로고침 유지·복구) · **사진 IndexedDB 버킷이 그룹 키 따라 이동(사라언니→사라: 오늘|g:v29t11 → 오늘|g:v29t6) + AI 큐 mock 키 이동 + 복구 되돌림** · 비슷하지만 다른 이름(사라님) 경고 유지 · 1번 탭 달력 어제 32줄·과거 날짜 배지·다음 순번 33·인라인 수정/추가/삭제/복구 · `seori.ui_state.v1.salesDate` 새로고침 유지 · 넘침/잘림 0 · 콘솔 오류 0. 스크린샷 `_test/v29/`.
- `tests/test_v29_cloud_sync.py` **59/59** — 실제 Firestore **`shops/seori-test29`** (운영 `shops/seori` 요청 0건 · 끝나면 검사 구역 비움): 시드(오늘 8·어제 5·regulars·addrdb·photo_items 2·ai_send_queue 4) → 폰 A·B 실시간 → A 순번·금액 인라인 편집 → **Firestore 즉시 저장 → B 실시간 → ↩️ 복구 → Firestore 되돌림** → A 이름 합치기(사라언니→사라): **entries tiktok 저장 · photo_items 2장 pk → 오늘|g:t1 · ai_send_queue q(사라언니) 삭제·q(사라) 남는 그룹 상태 유지 → B 실시간 사진 2장·✅ 발송완료 → ↩️ 복구 → Firestore·B 되돌림** → 폰 C: 1번 탭 달력 어제 → 5줄·과거 배지·salesDate → **로컬 어제 entries 삭제(GC 모사) 뒤 서버에서 5건 재수신('새로 반영')** → 어제 금액 수정/추가/삭제 → Firestore 저장 → ↩️ 복구 → 새로고침 뒤 어제 유지 → 오늘 복귀. 스크린샷 `_test/v29_cloud/`.
- `tests/test_v29_live_readonly.py` **30/30** — 배포 주소(`?v=29`) 읽기 전용: 라이브 `index.html`·`sw.js` md5 일치 · 캐시 `seori-sales-v29` · v29/v28/v27/v26/v25/v24 마커 · 검사용 훅 없음 · 비밀번호 1515로 열어 보기만(운영 `shops/seori` 스냅샷 앞뒤 비-entries 추가/삭제 0 · `cs_items` 변경 0 · **운영 Firestore 쓰기 요청 0건**) · **390 운영**: `[🔄 ● 실시간]`(오늘은 아침이라 entries 0건 — 빈 안내) → 1번 탭 **📅 달력 12/20 `69건`** → 지난 날짜 선택(2번 탭으로 이동하지 않고 1번 탭 유지 · `⚠️ 12월 20일 (일) 등록 내역 수정 중` · `[오늘로 ↩]` · 69줄 · 다음 순번 71 · `[v29] 과거 날짜 entries 서버 확인 — 2026-12-20 69건` 로그 · 자동 저장 안내) → 2번 탭 **32장 · 클릭 편집 칸 202개 · 비슷한 이름 경고 2장** → `[오늘로 ↩]` → 오늘 2번 탭 빈 안내 · **320×568**: 실시간 · 1번 탭 과거 날짜 69줄 · 2번 탭 32장 · 넘침/잘림 0 · 콘솔 오류 0. 스크린샷 `_test/v29_live/live_v29_390_prod_tab1.png` · `live_v29_390_prod_past.png` · `live_v29_390_prod_tab2.png` · `live_v29_390_prod_tab2_top.png` · `live_v29_320_prod.png` · `live_v29_320_prod_past.png` · `live_v29_320_prod_tab2.png`.
- 회귀: `test_v28_ls_gc.py` **31/31** · `test_v27_ui.py` **28/28** · `test_v26_ui.py` **61/61** · `test_v25_cs_board.py` **57/57** · `test_v24_photo_save_state.py` **49/49** · `test_v23_ui.py` **81/81** · `test_v22_biz_send.py` **34/34** · `test_v21_persist_state.py` **60/60** · `test_v20_searchbar.py` **50/50** · `test_v19_photo_persist.py` **61/61** · `test_v18.py` **89/89** (정적 버전 표기만 v29 로 갱신 · 날짜 고정 값은 오늘 날짜 기준으로 · 1번 탭 달력 날짜 클릭은 v29 동작(1번 탭 유지)에 맞춤, 기능 회귀 0).

## v28 에서 바뀐 것 (2026-12-20) — 🧹 localStorage 저장공간 자동 정리 · 기록 복구 (QuotaExceededError · 옛 화면 0원 멈춤 해결)

지원님 폰의 일반 크롬/홈 화면 앱에서 `localStorage`(약 5MB = 5.2M 글자, `jiwoncap1516-creator.github.io` 도메인 공유)가 꽉 차면 `localStorage.setItem` 이 `QuotaExceededError` 를 내는데, v27까지는 이를 `try/catch` 로 조용히 삼켰다. 그래서 서버의 오늘 61건을 받아와도 기기에 저장하지 못하고 옛 화면(`0원`)에 멈추며 새 기록도 저장되지 않았다. **v28 은 저장 실패 시 안전한 오래된 찌꺼기만 골라 자동 정리한 뒤 다시 저장하고, 그래도 공간이 없으면 이번 화면 세션 메모리에라도 들고 있어 화면 표시·클라우드 저장이 계속되게 한다.** v27 실시간 알약·끊김 배너·자동 재구독, v26 이하 기능은 그대로.

### ① 저장 실패 처리 — `lsSet` (재시도 → 안전 정리 → 순차 비움 → 메모리)
1. `setItem` 성공 → 그대로 저장(이전에 메모리에 있던 같은 키는 해제).
2. `QuotaExceededError` → `LS_GC.quota = true · pressure = true` 로 기록하고
   - ① `gcLocalStorage('safe')` — 아래 **자동 정리 대상**만 골라 삭제 → 재시도
   - ② 그래도 실패하면 `gcLocalStorage('hard', k, v)` — **오늘·어제가 아닌 entries 를 가장 오래된 날짜부터 하나씩** 지우며 `setItem(k, v)` 이 통과하는 순간 멈춘다
   - ③ 끝내 공간이 없으면(다른 앱 몫까지 꽉 참) 이번 화면 세션 동안 `LS_MEM[k]` 에 보관 — `lsGet · lsAllKeys · readObjects · localIdList` 가 localStorage 와 메모리를 합쳐 읽으므로 **오늘 목록·정산서·달력은 그대로 보이고, 새 판매는 `saveLocal → pushDoc` 으로 Firestore 에 기록된다**(다음에 서버에서 다시 받으므로 잃지 않는다). 같은 순간 쏟아지는 실패(스냅샷 수십 건)는 0.8초 안에 한 번만 정리하고 곧바로 메모리로 간다.
3. `localStorage` 이전 코드는 모두 이 블록의 `lsGet/lsSet/lsDel/lsJson` 을 쓰고, 항목 나열(`readObjects · loadState addrs · localIdList`)은 `lsAllKeys()`(localStorage ∪ LS_MEM)로 바꿨다.

### ② 자동 정리 대상 (서버 `shops/seori` 에 이미 있는 사본만)
- `seori.archives.v1.*` — 💾 보관함 로컬 사본 (아직 못 올린 pending archives 는 남긴다)
- 7일 이상 지난 날짜의 `seori.entry.v1.*` (날짜 ≤ 오늘−7일) — pending entries · **오늘 · 어제**는 절대 남긴다
- `seori.photo_items*` · `seori.photos.cache*` — 있을 때만. 실제 정산서 사진은 IndexedDB(`seori_photos_v1`) + Firestore(`photo_items`)에 있어 localStorage 에는 없음을 확인했고, 혹시 남아 있으면 정리한다.
- **절대 삭제 금지**: `seori.pending.v1` · `seori.tomb.v1` · `seori.pin.v1` · `seori.pinok.v1` · `seori.dev.v1` · `seori.ui_state.v1` · 오늘·어제 `entries` · `seori.regular.v1.*` · `seori.addrdb.v1.*`(legacy 포함) · `seori.addr.v1.*` · `seori.hiddenCards.v1.*` · `seori.dayclose.*` · `seori.prices.*` · `seori.shopinfo.*` · `seori.regular.*` · `seori.entry.bak.*` · `*mock*` 저장본(`lsIsProtectedKey`). 다른 앱(`other_app_*` · `sb_*` · `dkpw_*` 등)의 키는 건드리지 않는다.

### ③ 부팅 · 재연결 자동 정리 + 서버 데이터 강제 복구
- `lsBootCheck(reason)` — `init()` 첫 줄(`'init'`) · `bootCloud()` 성공 직후(`'boot'`) · `netReconnect()`(`'reconnect'`)에서 전체 사용량이 **4.2M 글자 이상**(한도 5.2M의 80%)이거나 서리놀이터 몫이 **1.2M 글자 이상**, 또는 이번에 `QuotaExceededError` 를 겪었으면 `pressure = true` 로 두고 `gcLocalStorage('safe')` 실행.
- `pressure` 인 동안에는 서버 스냅샷이 와도 7일 넘은 entries · archives 는 localStorage 에 다시 쓰지 않고 메모리(`LS_MEM`)에만 둔다 — 정리한 찌꺼기가 스냅샷마다 되돌아와 다시 꽉 차는 것을 막고, 화면(달력·정산서)에는 그대로 보인다.
- `lsBootRecover()` — 부팅 때 `QuotaExceededError` 를 한 번이라도 겪었거나 **오늘 entries 가 기기에 0건이면** `gcLocalStorage('safe')` 뒤 `netPullFromServer()` → `renderAll()` (`lsPullAndRender`)로 서버 데이터를 즉시 채워 그린다. 성공하면 콘솔에 `[ls-gc] 복구 — 서버에서 다시 읽어 오늘 entries N건` 기록.
- 진단용 `[ls-gc]` 콘솔(info) 로그와 `LS_GC`(quota·pressure·freed·runs·mem·pulled·recovered·log) — 화면·레이아웃 변경은 없다.

### ④ 버전 · 파일 · 검증
- `sw.js` 캐시 **`seori-sales-v28`** · `index.html` `data-ver="v28"` / `<meta name="app-version" content="v28">` / `서리놀이터 정산서 v28` · v14 아이콘 `?v=14` ASSETS 그대로.
- `tests/test_v28_ls_gc.py` **31/31** — 로컬 `?mock=1`: 정적 마커 · 390 **5MB 꽉 찬 상태** 부팅 자동 정리(archives 4개 삭제·아직 못 올린 pending arc1 유지 · 10·12일 전 entries 20개 삭제·pending o1 유지 · photo_items 사본 삭제 · 다른 앱 filler 유지 · 오늘 6·어제 3·보호 키 8종 유지) → 정리 뒤 새 판매 저장·7줄 67,000원 렌더 · **QuotaExceededError 경로**(꽉 찬 저장공간에서 판매 저장 → safe→hard 정리로 사흘 전→그제 entries 순차 비움 → 새 판매 localStorage 저장·4줄 30,000원) · **다른 앱만 5MB 사용**(서리 찌꺼기 0 → 메모리(LS_MEM)로 새 판매 3줄 21,000원 표시·다른 앱 filler 0개 삭제) · 사용량 낮으면 옛 entries 유지 · 320×568 넘침 0 · 콘솔 오류 0. 스크린샷 `_test/v28/`.
- `tests/test_v28_cloud_sync.py` **27/27** — 실제 Firestore **`shops/seori-test28`** (운영 `shops/seori` 요청 0건 · 끝나면 검사 구역 비움): 시드(오늘 5·어제 2·12일 전 2·regulars·addrdb·archives 3·photo_items·cs_items) → **폰 A(정상)**: 오늘 entries 로컬 0건 → 부팅 강제 복구 `pulled·recovered` → 오늘 5줄 45,000원·2번 탭 카드 5장·localStorage 9·archives 3·12일 전 entries 도 유지(압박 아님) → **폰 B(5MB 꽉 참 + archives·옛 entries 찌꺼기)**: 부팅 자동 정리 → archives 3·옛 로컬 entries 정리 · 오늘 5건 localStorage 저장·45,000원 렌더 · 옛 entries·archives 는 메모리에만(memKeys 5) · 보호 키·어제 로컬·filler·오늘 유지 → **폰 C(다른 앱 filler 로만 꽉 참)**: `quota true` · 오늘 5건 전부 표시(로컬 2 + 메모리 3) · 저장공간 꽉 찬 채 새 판매 '서버복구손님' 9,000원 등록 → 화면 6줄 54,000원 · **Firestore 에 기록 · 폰 A 실시간 수신** · 다른 앱 filler 0개 삭제. 스크린샷 `_test/v28_cloud/`.
- `tests/test_v28_live_readonly.py` **23/23** — 배포 주소(`?v=28`) 읽기 전용: 라이브 `index.html`·`sw.js` md5 일치 · 캐시 `seori-sales-v28` · v28/v27/v26/v25/v24 마커 · 검사용 훅 없음 · 운영 스냅샷 428개 앞뒤 추가/삭제 0 · `cs_items` 변경 0 · **운영 Firestore 쓰기 요청 0건** · **390 운영(정상 저장공간)**: `[ls-gc] 복구 — 서버에서 다시 읽어 오늘 entries 63건` → 오늘 **63줄 · 637,000원** · 2번 탭 카드 30장 · `[🔄 ● 실시간]` (0원 멈춤 없음) · **390 운영(5MB 꽉 참)**: `[ls-gc] init` 으로 archives 찌꺼기 3개(120k 글자) 정리 · filler 유지 · 오늘 63줄 637,000원 복구(보호 키 유지) · 320×568 실시간 · 넘침 0 · 콘솔 오류 0. 스크린샷 `_test/v28_live/live_v28_390_prod_recovered.png` · `live_v28_390_prod_fullgc.png` · `live_v28_320_prod.png`.
- 회귀: `test_v27_ui.py` **28/28** · `test_v26_ui.py` **61/61** · `test_v25_cs_board.py` **57/57** · `test_v24_photo_save_state.py` **49/49** · `test_v23_ui.py` **81/81** · `test_v22_biz_send.py` **34/34** · `test_v21_persist_state.py` **60/60** · `test_v20_searchbar.py` **50/50** · `test_v19_photo_persist.py` **61/61** · `test_v18.py` **89/89** (정적 버전 표기만 v28 로 갱신, 기능 회귀 0).
- 참고: 운영 서버 데이터 기준 서리놀이터 자체 localStorage 몫은 작다(entries 191건 · addrdb 47건 · 12-20 오후 기준). 5MB 를 크게 쓰는 것은 같은 도메인의 다른 앱들일 수 있어, v28 은 **서리놀이터 몫 찌꺼기만** 지우고 다른 앱 키는 건드리지 않으며, 공간이 끝내 없어도 메모리 폴백으로 오늘 내역 표시·Firestore 저장이 계속된다. 다른 앱이 잡고 있는 공간을 비우려면 그 앱의 정리(또는 크롬 사이트 데이터 정리)가 함께 필요하다.

## v27 에서 바뀐 것 (2026-12-20) — 🔄 서버 재연결·새로고침 알약 + 끊김 배너 (자동 재구독 · getDocsFromServer 재반영)

승인된 시안(`work/_reconnect_btn_preview/README.md` · `preview_seori_reconnect_390.png` · `_check_seori_offline_390.png` · `_check_seori_reconnecting_390.png`) 그대로 구현. **v26 💬 카톡 인라인·후보 칩·📅 미니 달력, v25 CS 확인 보드, v24 원클릭전송 이하 기능은 그대로.**

### ① 헤더 알약 `[🔄 ● 실시간]` / `[🔄 ● 끊김]` / `[🔄 ● 연결 중…]` + 끊김 배너
- 헤더 날짜(`12월 20일 일요일`) 바로 오른쪽 `#btnNet` 알약(높이 25px · 글자 12px · 투명 히트박스 38px) — 매출 버튼(`오늘 ▾`) 왼쪽에 나란히(같은 줄 · 헤더 안).
  · **정상**: 연초록(`--green-soft`) 배경 · 초록 점(`#1E9A63`) · `실시간`
  · **끊김**(`body.net-off`): 노란(`--gold-soft`) 배경 · 노란 점(`--gold`) · 글자 `--gold-d` · `끊김` → 헤더 바로 아래 전체 폭 노란 배너 `#netBar` **`⚠️ 끊김 → 🔄 누르면 바로 복구`** (radius 14 · 높이 40px · 글자 14.5px)
  · **연결 중**(`body.net-busy` + `aria-busy="true"`): 노란 알약 · 🔄 아이콘 회전(`@keyframes netspin` 0.8s) · `연결 중…` + 배너 `🔄 서버에서 다시 불러오는 중…`
- 배너는 끊김/연결 중일 때만 보이고(평소 `hidden`) 배너를 눌러도 재연결. 옛 상단 고정 `#offBar` 는 CSS로 숨기고(기존 `#offBar.hidden` 상태 표시는 그대로 두어 클라우드 연결 판정 호환) 이 배너가 대신한다.
- 320px: 알약 23px·11px · 날짜 11.5px · 배너 13px — 넘침·잘림 0.

### ② 끊김 판정 (`netState` · `netPaint`)
- `navigator.onLine === false`(offline 이벤트) → 즉시 **끊김**
- 클라우드 오류 `CL.err` (`warnOnce` — 구독 오류 · 쓰기 실패 · 부팅 실패) 또는 미연결(`!CL.on`) → **끊김**
- 알약 탭 재연결 중(`CL.netBusy`) → **연결 중…**, 첫 부팅 중에는 배너 없이 알약만 `연결 중…`
- 비캐시 서버 스냅샷 도착 · 쓰기 성공(`netAlive`) · 온라인 복귀 → **실시간**
- ※ 시안 C의 '마지막 스냅샷 60초 초과'는 **화면이 다시 보일 때 자동 재구독하는 기준**(`NET_MS = 60000`)으로 쓴다 — 아무 변경 없이 60초 지났다고 노랗게 바뀌지 않는다(오탐 방지).

### ③ 돌아오면 자동 재구독 — `visibilitychange`(visible) · `pageshow` (`netAutoReconnect`)
- 마지막 서버 스냅샷에서 60초 지났거나(`stale`) 구독 오류·미연결(`broken`)이면 **조용히**(토스트 없음 · 화면·스크롤·입력값 유지): `CL.unsubs` 정리(`netTeardown`) → `startRealtime()` + `flushPending()` + 서비스 워커 `getRegistration().then(r=>r.update())`.
- 클라우드가 아직 안 붙었으면 `bootCloud()` 1회 재시도(중복 부팅 방지 `CL.booting`).
- `online` 이벤트: 연결돼 있으면 구독을 새로 붙이고(오류 해제) 밀린 저장을 올린다. `offline`: 즉시 끊김.

### ④ 알약·배너 탭 — 서버 재연결 · 새로고침 (`netReconnect`)
1. 로컬 우선 데이터는 **건드리지 않는다** — `seori.entry/regular/addrdb/pending/tomb`, 입력 중 칸(`inpNo/inpTikTok/inpKakao/inpPrice` · 2번 탭 `.kk26-in`), 사진(IndexedDB · `photo_items`), `seori.ui_state.v1`.
2. `caches.keys()`에서 **`seori-sales-` 캐시만** 삭제(`caches.delete`) + `registration.update()`. (다른 캐시 · 사진 · Firestore 데이터는 그대로)
3. `getDocsFromServer` 로 `entries · regulars · addrdb · hiddenCards · archives · photo_items · ai_send_queue · cs_items` 를 직접 읽어 기존 병합 규칙(`applyRemote` · `applyPhotoRemote` · `aiApplyItems` · `csApplyRaw` — v11 entries 가드·tomb·pending 그대로)으로 반영 → 새 구독(`startRealtime`) · `flushPending()` · `renderAll()` (+ 현재 탭 · 스크롤 · 입력 중 칸 값/포커스 복원 `netCaptureInput/netRestoreInput`).
4. 성공 → 배너 숨김 · `실시간` · `aria-busy` 해제. 실패(429·오프라인) → `끊김` 유지 + 토스트 `⚠️ 서버가 아직 바쁘거나 인터넷이 끊겼어요 · 잠시 뒤 다시 눌러 주세요`. `?mock=1` 에서는 `🧪 검사 모드예요 · 서버에는 연결하지 않아요`.

### ⑤ 버전 · 파일 · 검증
- `sw.js` 캐시 **`seori-sales-v27`** · `index.html` `data-ver="v27"` / `<meta name="app-version" content="v27">` / `서리놀이터 정산서 v27` · v14 아이콘 `?v=14` ASSETS 그대로.
- `tests/test_v27_ui.py` **28/28** — `?mock=1` 390×844·320×568: 정적 마커(v27 · 미리보기 전용 없음 · v26/v25/v24 보존) · 실시간 알약(헤더 안·날짜 오른쪽·매출 버튼 왼쪽·같은 줄 · 25px·12px·`#E3F1E7`·점 `#1E9A63`·회전 없음) · 배너 숨김 · `?mock=1` 알약 탭 토스트 · 오프라인 → 끊김 알약(`#FCF1D8`·점 `#B47A12`·글자 `#7A5408`) + 배너(헤더 바로 아래 · 높이 40 · 14.5px · 노란 그라디언트) · 오프라인 알약 탭 → 실패 토스트 + 끊김 유지 · 온라인 복귀 → 실시간 · 320(23px·11px·배너 13px) · 넘침/잘림 0 · v26 2번 탭 카드·카톡 칸·📅 달력 스모크 · pageshow 경로 · 콘솔 오류 0. 스크린샷 `_test/v27/`.
- `tests/test_v27_cloud_sync.py` **41/41** — 실제 Firestore **`shops/seori-test27`** 두 폰 A·B(임시 복사본만 `NET_MS 1500` + 내부 상태 훅): 시드(entries 3 · regulars · addrdb · photo_items · ai_send_queue · cs_items · config/auth) → A·B 실시간 연결(알약 실시간) → 카드 3장 · 사진 📷 → A 판매(소라) → B 실시간 → **B 오프라인**(끊김 알약 + 배너) 오프라인 판매(pending) · REST e5(은지) · 복귀 → 은지 수신 + 오프라인손님 업로드 → A 수신 → **죽은 구독 상태**(B 구독 0개) 에서 REST e6(보리) → B 알약 탭 → `[🔄 ● 연결 중…]`(aria-busy · 회전 · 배너) 스크린샷 → 성공 → 보리 반영 · 구독 15개 복구 · 실시간 → e7 실시간 수신 → **입력 중 칸·포커스·스크롤 420 유지 · 로컬 entries/pending/tomb 그대로** → **오프라인 알약 탭 실패 토스트** → 온라인 복귀 → **visibilitychange · pageshow 자동 재구독**(구독 0개 + 1.7초 + REST e8/e9 → 반영 · 토스트 없음) → **CL.err 오류 상태 → 끊김 배너 → 돌아오면 자동 복구** → **부팅 실패(서버 막힘 첫 로드) → 끊김 배너 → 풀고 돌아오면 bootCloud 재시도로 실시간 · 카드 로드** → **서비스 워커 캐시**(`seori-sales-v26` 삭제 · `other-app-cache` 유지 · sw.active) → 운영 `shops/seori` 요청 0 · 끝나면 `shops/seori-test27` 비움. 스크린샷 `_test/v27_cloud/`.
- `tests/test_v27_live_readonly.py` **22/22** — 배포 주소(`?v=27`) 읽기 전용: 라이브 `index.html`·`sw.js` md5 일치 · 캐시 `seori-sales-v27` · v27/v26/v25/v24 마커 · 검사용 훅 없음 · 비밀번호 1515로 열어 보기만(운영 `shops/seori` 문서 423개 스냅샷 앞뒤 추가/삭제 0 · `cs_items` 변경 0 · 쓰기 요청 0건) · **390 운영**: 알약 실시간(오늘 정산서 카드 28장) → 오프라인 끊김 배너 → 온라인 복귀 → 알약 탭(지연으로 연결 중… 포착) → 실시간 복귀(카드 28장 그대로) · **320 운영**: 실시간 · 끊김 배너 넘침/잘림 0 · 콘솔 오류 0. 스크린샷 `_test/v27_live/live_v27_390_prod_live.png` · `live_v27_390_prod_offline.png` · `live_v27_390_prod_reconnecting.png` · `live_v27_390_prod_after_reconnect.png` · `live_v27_320_prod_live.png` · `live_v27_320_prod_offline.png`.
- 회귀: `test_v26_ui.py` **61/61** · `test_v26_cloud_sync.py` **30/30** · `test_v25_cs_board.py` **57/57** · `test_v25_cloud_sync.py` **45/45** · `test_v24_photo_save_state.py` **49/49** · `test_v23_ui.py` **81/81** · `test_v22_biz_send.py` **34/34** · `test_v21_persist_state.py` **60/60** · `test_v20_searchbar.py` **50/50** · `test_v19_photo_persist.py` **61/61** · `test_v18.py` **89/89** (정적 버전 표기만 v27 로 갱신, 기능 회귀 0).

## v26 에서 바뀐 것 (2026-12-20) — 💬 2번 탭 카톡 닉네임 인라인 기록 · 동명이인 후보 칩 → 🔄 AI 재발송 · 📅 1·2번 탭 미니 달력

승인된 시안(`work/_seori_v26_kakao_input_preview/`) 그대로 구현. **v25 CS 확인 보드 · v24 원클릭전송 · v23 이하 기능은 그대로.**

### ① 💬 카톡 닉네임 인라인 (2번 탭 카드)
- 카드의 `[틱톡 ○○]` 배지 **바로 오른쪽 옆** 노란 알약 `[💬 카톡 …]` — 빈칸이면 점선 입력칸(placeholder `닉네임 입력 (예: 김승희콩타작 스텔라)`), 값을 적으면 초록 `✓` 버튼이 나타난다.
- **Enter 또는 ✓ = 저장**, **Esc = 원래 값으로 복구**. 저장되면 노란 칩 `[💬 닉네임 ✎ 📋 복사]` — 칩을 누르면 그 자리에서 다시 입력칸(값 미리 채움), `📋 복사`는 카톡 아이디만 복사.
- **저장하면 한 번에** — ① 이 손님의 판매 줄 전부 `entries.kakao` ② 같은 틱톡 `regulars.kakao`(있으면) ③ `addrdb` 고객 주소록 `kakao`(같은 이름 줄이 있으면 **주소·전화는 그대로 두고 kakao만 교체**, 없으면 새 줄 `name = 틱톡 이름`) → `renderAll()` 로 **1번 탭 오늘 등록 내역 · 3번 탭 고객분류표(주소록)** 에 즉시 반영. 평소와 같은 `saveLocal`/`addrDBSave` 경로라 실시간 동기화·오프라인 대기 그대로다.
- **동명이인 후보 칩** — 발송못함(`status:'failed'`)이고 AI대행발송 큐 문서(`ai_send_queue`)의 `cand[]` 배열이 있으면 후보 방을 **전부** 칩으로(줄바꿈, 2개든 6개든). `cand[]` 가 없으면(지금 운영 문서는 전부 `cand` 없음) `failReason` 의 `후보 … 방(…)` 부분을 fallback 파싱 — `·` 로 이어진 후보를 각각 칩으로(`…방(김승희콩타작 스텔라·박명옥스텔라) — 카톡 닉네임 없어 확정 불가` → 2칩), 방 이름 안의 괄호(`후보 2개 방(이가을(이가을)·가을향기)`)도 살리고, 끝의 `등` 은 뗀다(`율사랑❤️김하늘 등` → 1칩). `첨부 사진이 서버(photo_items)에 없어…` 같은 후보가 아닌 괄호는 칩으로 만들지 않는다.
- 후보 칩 한 번 탭 → 그 값으로 **자동 입력 + 즉시 저장** → 칩이 초록 `✓`로 바뀌고 **🔄 AI 재발송 버튼이 골드 링으로 강조**(`.kk26-ready` · `@keyframes kk26glow`) + 상태줄 `💾 저장됨 · 이제 🔄 AI 재발송만 누르면 돼요`. 재발송(`v23AiRetry`)은 저장된 새 `kakao` 를 payload 에 실어 요청한다.
- 채널 대화방 없음 등 후보가 없으면 입력칸에 직접 타이핑 → Enter/✓ → 똑같이 저장·강조. 입력 중에는 상태줄 `✏️ 입력 중 · ✓ 저장 누르면 바로 🔄 AI 재발송`, 빈 값 저장은 `카톡 닉네임을 적어 주세요` 로 막는다.
- `⚠️ 발송못함` 배지(`.v23aistat.fail`)는 긴 `failReason`(운영 12/19 실데이터)에서도 카드 밖으로 넘치지 않게 **모든 폭에서 줄바꿈 허용**(≤340px 는 전체 배지 줄바꿈). 짧은 배지(✅ 발송완료 · ⏳ 요청됨)는 그대로 한 줄.

### ② 📅 미니 달력 (1번 탭 · 2번 탭 상단 · 기본 접힘)
- **1번 탭**: 맨 위 `📅 오늘 판매 입력 / 12월 20일 일요일 [📅 달력 ▾]` 바. **2번 탭**: 날짜 줄 `날짜 2026년 12월 20일 일요일 [📅 달력 ▾]` (날짜를 바꾸면 글자도 같이 바뀐다).
- 펼치면 매출 탭 큰 달력과 같은 월~일 주(`saleWeeksOf`) · `◀ YYYY년 M월 ▶` 달 이동 · **매출 있는 날만 작은 건수 `N건`**(`saleDayStat` 기준) · 오늘 연초록 · 고른 날 초록 채움.
- 날짜를 톡 누르면 `#stmtDate` 를 바꾸고 **그날 정산서(2번 탭)로 바로 이동** + 달력 닫힘 + `📅 M월 D일 정산서로 이동했어요`. **1번 탭에서 다른 날짜를 누르면 2번 탭으로 전환**되고 푸터에 `다른 날짜를 누르면 그날 정산서로 가요 · 판매 입력은 오늘 날짜에 쌓여요` 라고 적혀 있다.

### ③ 버전 · 파일
- `sw.js` 캐시 **`seori-sales-v26`** · `index.html` `data-ver="v26"` / `<meta name="app-version" content="v26">` / `서리놀이터 정산서 v26` · v14 아이콘 `?v=14` ASSETS 그대로.
- `tests/test_v26_ui.py` **61/61** — `?mock=1` 390×844·320×568: 정적 마커(v26 · 미리보기 전용 없음 · v25/v24/v23 보존) · 후보 칩(cand[] 2개 · 6개 2줄 · failReason fallback 2개/‘등’ 제거 1개 · 운영 failReason 형식 `·` 구분 2칩 · 중첩 괄호 `이가을(이가을)` · `(photo_items)` 오해 0 · 긴 배지 390 줄바꿈) · 후보 탭 저장 칩+🔄 강조 · entries/regulars/addrdb 동시 저장(주소·전화 유지 · 새 줄) · 1번 탭 `tc-kk`·3번 탭 고객 카드 즉시 반영 · 직접 입력 Enter/✓ · Esc 복구 · 저장 칩 탭 수정 · 📋 복사(수정모드 아님) · 빈 값 차단 · 🔄 AI 재발송 → mock 큐 requested+새 kakao · reload 유지 · 📅 미니 달력(기본 접힘 · 건수 · ◀▶ · 1번→2번 탭 이동 · 2번→그날 정산서 · 오늘 버튼) · 390/320 넘침·잘림 0 · 콘솔 오류 0. 스크린샷 `_test/v26/`.
- `tests/test_v26_cloud_sync.py` **30/30** — 실제 Firestore **`shops/seori-test26`** 두 폰 A·B: entries 4건·regulars·addrdb·ai_send_queue 3건 → A·B 후보 칩(cand[] 2 · failReason 2) → A 후보 탭 → entries.kakao · regulars.kakao · addrdb.kakao(전화·주소 유지) → B 실시간 저장 칩·후보 ✓·🔄 강조·3번 탭 카톡 태그 → B fallback 후보 탭 → entries/addrdb 새 줄 → A 실시간 → B 직접 입력 Enter → addrdb 새 줄 → A 실시간 → A 마미 수정 저장 → B 실시간 → A 🔄 AI 재발송 → ai_send_queue status=requested · 새 kakao · failReason 삭제 → B ⏳ 요청됨. 운영 `shops/seori` 요청 0 · 끝나면 `shops/seori-test26` 비움.
- `tests/test_v26_live_readonly.py` **28/28** — 배포 주소(`?v=26`) 읽기 전용: 라이브 `index.html`·`sw.js` md5 일치 · 캐시 `seori-sales-v26` · v26/v25/v24/v23 마커 · 비밀번호 1515로 열어 보기만(운영 `shops/seori` 쓰기 요청 0 · 앞뒤 문서 스냅샷 추가/삭제 0 · `cs_items` 변경 0 · 다른 문서는 동시 실사용 변동만 가능) · **390 운영**: 1번 탭 📅 달력 펼침 · 2번 탭 날짜 줄·📅 달력 펼침 · **어제(12/19) 정산서 38장 = 실제 운영 데이터**(저장 칩 22 · 후보 칩 10 · 카드마다 카톡 인라인 칸 · 긴 ⚠️ 발송못함 배지 줄바꿈 · 넘침/잘림 0) · 라이브 `?v=26&mock=1` 6명 시드 390(후보 칩 · 후보 탭 → 저장 칩 + 🔄 강조 · 미애 입력 중 · 1번 탭 달력 탭 → 그날 정산서 이동) · 320×568(카드 · 달력) 넘침/잘림 0 · 콘솔 오류 0. 스크린샷: `_test/v26_live/live_v26_390_prod_tab1_cal.png` · `live_v26_390_prod_tab2.png` · `live_v26_390_prod_tab2_cal.png` · `live_v26_390_prod_tab2_yday.png` · `live_v26_390_kakao.png` · `live_v26_390_kakao_full.png` · `live_v26_390_cal_tab2.png` · `live_v26_390_cal_tab1_pick.png` · `live_v26_320_kakao.png` · `live_v26_320_kakao_full.png` · `live_v26_320_cal_tab2.png`.
- 회귀: `test_v25_cs_board.py` **57/57** · `test_v24_photo_save_state.py` **49/49** · `test_v23_ui.py` **81/81** · `test_v22_biz_send.py` **34/34** · `test_v21_persist_state.py` **60/60** · `test_v20_searchbar.py` **50/50** · `test_v19_photo_persist.py` **61/61** · `test_v18.py` **89/89** (정적 버전 표기만 v26 으로 갱신, 기능 회귀 0).
- 참고: AI대행발송 자동감시 스케줄이 실패 문서에 `cand: [후보 방 이름…]` 배열을 함께 남기면 후보 칩이 전부 나온다(지금은 `failReason` 괄호 안 후보만 fallback 으로 표시).

## v25 에서 바뀐 것 (2026-12-20) — 🗂️ CS 확인 보드 (한 명씩 크게 보기 · `cs_items` 실시간 · 해결/보류/삭제 모든 폰 동기화)

승인된 시안(`work/_seori_cs_board_preview/`) 그대로 3번 탭 `🤖 AI CS·발송요청` 버튼을 **전체 화면 CS 확인 보드**(`#csBoard`)로 구현. **v24 원클릭전송·⬇️ 사진만 다운로드·2번 탭 3칸·콜라주 UI 제거·화면 상태 유지, v23 이하 기능은 그대로.**

### ① 화면 (시안 그대로)
- **상단**: `🧺 서리놀이터 CS 확인` + 연빨간 `🗑️ 전체 삭제` + `📤 아줌마 전달용` + 닫기 `✕` (폰에서 돌아오기용 · 시안에 없던 닫기만 추가). Android 뒤로가기(`history.pushState`/`popstate`)·`Esc`로도 닫힌다.
- **필터** (해결 건이 1건 이상일 때만): `미해결 N` | `해결됨 N`.
- **진행**: `◀ 1 / N명 · 미해결 N건 ▶` + `1..N` 번호 점프 알약(현재 초록 · 17명 넘으면 가로 스크롤).
- **단일 큰 카드**: `틱톡 {tiktok}`(검정 배지) · `카톡 {kakao}`(카카오 노랑 배지) + `⚠️ 미답변 CS` 칩(해결됨은 `✅ 해결됨`) + `🕐 마지막 {last}` → `💬 CS 내용` 초록 박스(main + sub) → `📷 카톡 채팅 캡처본`(카드 안에 크게 + `🔍 눌러서 전체 크게 보기` 페이드 · 누르면 전체 확대 모달 · `전체 1장`).
- **하단 1줄 3칸**: `[ ⏭️ 보류·다음 ]`(108px — 대기열 맨 뒤로 보내고 다음 손님) · 가운데 작은 연빨간 `[ 🗑️ 삭제 ]`(52px → 2차 확인 모달 `이 CS 건을 해결하지 않고 삭제할까요?` `[취소]` / `[🗑️ 강제 삭제]` → 완전 삭제, 해결됨에 남지 않음) · 오른쪽 큰 초록 `[ ✅ 해결 완료 → 다음 ]`(해결 후 다음 손님 · `✅ OO님 해결 완료 · 다음 손님으로 넘어왔어요` 안내 띠).
- **`🗑️ 전체 삭제`** → `오늘 CS 건(N건)을 전부 삭제할까요?` 2차 확인(`[취소]` / `[🗑️ 전부 삭제]`) → 오늘 CS 전부 삭제(빈 화면 `🎉 남은 CS가 없어요`).
- **`해결됨` 탭**: `✅ 해결됨` 카드 + `↩️ 미해결로 되돌리기`(제자리 복귀).
- **`📤 아줌마 전달용`**: `[서리놀이터 미답변 CS N명 · YYYY-MM-DD HH:MM 기준]` + `1. 틱톡(틱톡) / 카톡(카톡) — CS 내용` 요약 시트 + `📋 복사`.
- **320px**: 로고 숨김·제목 11.5px·하단 `⏭️ 보류·다음` 86 / `🗑️ 삭제` 48 / `✅ 해결 완료 → 다음` 나머지 — 넘침·잘림 0.
- 3번 탭 `🤖 AI CS·발송요청` 배지 = 오늘 CS 건이 있으면 **미해결 CS 건수**, 없으면 기존(AI 카드 수 / `ai_send_queue` 수). 기존 v23 AI CS·발송요청 보드(`#aiCsSheet` · `ai_cs_board/latest` · `📤 카카오톡 공유하기`)는 코드 그대로 보존 — 빈 보드의 `🤖 AI CS·발송요청 정리 보기` 버튼으로 연다.

### ② 실시간 동기화 — Firestore `shops/{shopId}/cs_items` (손님 1명 = 문서 1개)
`onSnapshot` 으로 구독하고, 해결·보류·삭제 모두 Firestore 에 쓰므로 **지원님 폰·다른 폰에서 새로고침 없이** 상태가 같아진다.

| 필드 | 뜻 |
|---|---|
| `date` | `YYYY-MM-DD` — 보드는 **가장 최근 날짜**의 CS 건만 보여준다(오늘 것이 있으면 오늘만 · 날짜가 바뀌면 처음부터) |
| `order` | 번호(1..N) — 대기열 순서 (보류한 건은 `held`·`heldAt` 기준으로 맨 뒤) |
| `tiktok` · `kakao` | 틱톡 닉네임 · 카톡 닉네임 (캡처 제목 `카톡닉(틱톡닉)` 대신 `title` 도 읽는다) |
| `cs` | CS 내용 — 문자열 배열 `[주요, 보조]` (문자열 하나·`
` 줄바꿈·`csMain`/`csSub` 도 읽는다) |
| `last` | 마지막 메시지 표시 `12/20 01:17` (`lastAt` 밀리초로도 된다) |
| `capture` | 카톡 채팅 캡처 **dataURL** (`data:image/jpeg;base64,…` · http(s) URL 도 된다 · `captures` 배열도 된다) |
| `status` | `open`(없어도 open) · `done` (그 밖에 `deleted`/`removed` 는 보드에서 숨김) |
| `held` · `heldAt` | 보류 — `held:true` + `heldAt`(ms) 이면 대기열 맨 뒤 |
| `doneAt` · `createdAt` · `updatedAt` | 해결 시각 · 생성 · 갱신 (ms) |

- 앱이 쓰는 필드: 해결 → `{status:'done', doneAt, held:false, heldAt:0}` · 보류 → `{held:true, heldAt}` · 되돌리기 → `{status:'open', held:false, heldAt:0, doneAt:0}` · 강제 삭제/전체 삭제 → 문서 삭제(`deleteDoc`).
- `?mock=1` 검사용 저장본은 `localStorage` `seori.cs.mock.v1` (문서 id → 문서 맵 또는 배열).
- 오프라인이면 해결·보류·삭제를 하지 않고 `📴 지금은 클라우드에 연결되지 않아 …` 안내 토스트만 띄운다(상태 유지).

### ③ 아침 8시 스케줄 · 피클이 CS 건 올리기 — `tools/push_cs_items.py`
매니페스트(JSON)를 읽어 캡처 PNG 를 **폭 780px 이하 JPEG(품질 72 · dataURL)** 로 압축해(popup 캡처 16장 = 83~239KB) `cs_{YYYYMMDD}_{order:02d}` 문서로 올린다. `updateMask` 로 올리는 필드만 PATCH 하므로 다시 올려도 해결/보류 상태는 유지된다.

```bash
# 검사 구역에서 먼저
python3 tools/push_cs_items.py --manifest downloads/seori_cs_captures_20261220/_cs_items.json --shop seori-test
# 운영 (--shop seori 를 꼭 적어야 운영에 쓴다)
python3 tools/push_cs_items.py --manifest downloads/seori_cs_captures_20261220/_cs_items.json --shop seori
# 미리보기
python3 tools/push_cs_items.py --manifest ... --shop seori --dry-run
```
매니페스트 형식과 별칭 필드는 `tools/push_cs_items.py` 머리 주석 참고. `📸-아침-8시-서리놀이터-미답변-cs-캡처-보고` 스케줄은 캡처를 만든 뒤 매니페스트(`_cs_items.json`)와 함께 이 스크립트를 부르면 된다.

### ④ 검증
- `sw.js` 캐시 **`seori-sales-v25`** · `index.html` `data-ver="v25"` / `<meta name="app-version" content="v25">` · v14 아이콘 `?v=14` ASSETS 그대로.
- `tests/test_v25_cs_board.py` **57/57** — `?mock=1` 390px(보드 열기 · 헤더/카드/3칸 바 치수·색 · 알약 점프 · 보류 · 삭제 2차 확인(취소/강제) · 해결 완료·필터·안내 띠·해결됨 탭·되돌리기 · 전체 삭제 2차 확인 · reload 유지 · 아줌마 전달용 복사 · 캡처 확대 모달 · Esc/✕ 닫기 · 빈 보드→기존 AI CS 보드) · 320px(네 화면 넘침/잘림 0) · v24 3버튼/콜라주 0 회귀 · 콘솔 오류 0. 스크린샷 `_test/v25/`.
- `tests/test_v25_cloud_sync.py` **45/45** — 실제 Firestore `shops/seori-test` 두 폰 A·B: `cs_items` 5개(+어제 1개) → A·B 배지 5건·보드 `1 / 5명` → A 해결 → B 실시간 4명·필터 4/1 → B 보류 → A 실시간 맨 뒤로 → A 강제 삭제 → 문서 삭제·B 3명 → B 되돌리기 → A 4명 → 피클 PATCH(cs 내용 수정) 두 폰 반영 → 피클 새 문서 추가 → 두 폰 5명 → 오프라인 해결 안내·Firestore 무변경 → A 전체 삭제 → `cs_items` 0건·A·B 빈 화면. 운영 `shops/seori` 요청 0건 · 끝나면 `shops/seori-test` 비움.
- `tests/test_v25_live_readonly.py` **32/32** — 배포 주소(`?v=25`) 읽기 전용: 라이브 `index.html`·`sw.js` md5 일치 · 캐시 `seori-sales-v25` · v25/v24/v23 마커 · 비밀번호 1515로 열어 보기만(운영 `shops/seori` 쓰기 요청 0 · 앞뒤 문서 스냅샷 `cs_items` 포함 추가/삭제 0 · `cs_items` 변경 0 · 다른 문서는 동시 실사용 변동만 가능) · **390 운영 보드 = `shops/seori/cs_items` 실시간 16명**(첫 카드 `cs_20261220_01` 다솜 · 실제 캡처 dataURL · 캡처 크게 보기 모달) · 라이브 `?v=25&mock=1` 16명 시드로 390(보드 카드 · 삭제 2차 확인 모달 · 해결 완료 뒤 필터/안내 띠 · 전달용 요약 · 전체 삭제 모달) · 320(보드 · 삭제 확인 모달) 넘침/잘림 0 · 콘솔 오류 0. 스크린샷: `_test/v25_live/live_v25_390_cs_board_prod.png` · `live_v25_390_cs_board_prod_zoom.png` · `live_v25_390_board_single.png` · `live_v25_390_board_delete_confirm.png` · `live_v25_390_board_after_solve.png` · `live_v25_390_board_delete_all_confirm.png` · `live_v25_390_board_share.png` · `live_v25_320_board_single.png` · `live_v25_320_board_delete_confirm.png`.
- **운영 `shops/seori/cs_items` (2026-12-20 09:10 캡처 16명)** — 배포·라이브 읽기 전용 검사 뒤 `tools/push_cs_items.py --manifest downloads/seori_cs_captures_20261220/_cs_items.json --shop seori` 로 **추가만** 해 둠(문서 id `cs_20261220_01`..`cs_20261220_16` · 기존 entries/addrdb 등 다른 문서 무변경). 보드의 `🗑️ 전체 삭제`(2차 확인) 또는 문서 삭제로 되돌릴 수 있다. 다음 날 08:00 스케줄이 새 날짜(`cs_YYYYMMDD_*`) 문서를 올리면 보드는 자동으로 그 날짜(최신) 기준으로 바뀐다.
- 회귀: `test_v24_photo_save_state.py` **49/49** · `test_v23_ui.py` **81/81** (🤖 AI CS·발송요청 버튼 → CS 확인 보드 → 빈 보드의 `🤖 AI CS·발송요청 정리 보기` 로 기존 `#aiCsSheet` 검사하도록 4곳만 조정, 정적 v25 표기 갱신) · `test_v22_biz_send.py` **34/34** · `test_v21_persist_state.py` **60/60** · `test_v20_searchbar.py` **50/50** · `test_v19_photo_persist.py` **61/61** · `test_v18.py` **89/89** (정적 캐시·버전 표기만 v25 로 갱신, 기능 회귀 0).

## v24 에서 바뀐 것 (2026-12-20) — ⚡ 원클릭전송 당근식 전체 사진 저장 · ⬇️ 사진만 다운로드 · 2번 탭 사진 영역 단순화 · 화면 상태 유지 보강

**v23 고객분류표·AI CS·일괄 AI대행발송, v22 AI대행발송·여러 폰 사진 공유, v21 화면·스크롤 유지, v20 검색바, v19 사진 영구 저장, v18 이하 기능은 그대로.** (v24에서 바뀐 점: 2번 탭 카드에서 콜라주 UI를 표시하지 않고, 카드 하단에 ⬇️ 사진만 다운로드 버튼이 추가됨.)

### ① ⚡ 원클릭전송 — 당근(`⬇️ 전체 저장`)과 같은 구조
- **파일명 끝에 시분초 타임스탬프** `_HHMMSS` (예: `정산서_마미_1_143012.jpg`) — 같은 초에 연속으로 받으면 `_143012-2`, `_143012-3` → 안드로이드 크롬 "파일을 다시 다운로드하시겠습니까?" 확인 창 방지 (`dlTimeStamp` · `dlStampFileName`).
- **2장 이상도 콜라주 1장으로 합치지 않고, 첨부한 사진을 각각 `650ms` 간격으로 순차 다운로드** (`oneClickJobsOf` · `downloadJobsSeq` · `downloadBlobFile` / `<a download>`). 한 번 누른 사진들은 모두 같은 시분초를 쓰고, blob 주소는 60초 유지.
- 흐름은 그대로 **① 정산서 글 복사 → ② 사진 저장 → ③ `BIZ_URL`(서리놀이터 1:1 채팅 직통) 열기**. 사진이 0장이면 ① → ③만, 팝업 차단 시 링크 토스트. 1장도 타임스탬프 파일명. 안내 토스트: `📋 글 복사 + 사진 N장 저장 완료! 비즈파트너 채팅방에 붙여넣기 하세요`.

### ② ⬇️ 사진만 다운로드 — 카드 하단 가운데 작은 버튼
- `.sendrow` **1줄 3칸** `grid-template-columns:minmax(0,1fr) 48px minmax(0,1fr)` · gap `6px` — 왼쪽 `⚡ 원클릭전송`, 가운데 `⬇️`(높이 54px 동일 · 폭 48px), 오른쪽 `🤖 AI대행발송`. 340px 이하: 가운데 44px · 높이 50px · 폰트/패딩 미세 조정으로 320px에서도 양쪽 버튼 상태 문구(`⏳ AI대행 요청됨` · `✅ AI대행 발송 완료` · `🔄 AI 재발송`)까지 잘림/줄바꿈 0.
- `data-act="photo-download"` (`photoDownloadOnly`) — **글 복사·비즈파트너 열기 없이** 첨부 사진만 원클릭전송과 같은 방식(시분초 + 650ms 간격)으로 저장. 사진이 0장이면 `'첨부된 사진이 없어요'` 토스트.

### ③ 2번 탭 사진 영역 단순화 — 콜라주 UI 제거
- 2번 탭 카드(`photoBoxHtml`)에서 `🖼️ 한 장으로 합치기` 버튼(`collageBtnHtml`)과 합본 미리보기(`collageResultHtml`)를 **표시하지 않는다** — 사진 영역은 `📸 연속 찍기` · `🖼️ 여러 장 올리기` · `＋ 추가` · 썸네일 `✕` 삭제만.
- `🤖 AI대행발송` 요청 시 첨부 사진이 서버 `photo_items` 로 동기화되고 IndexedDB 에 영구 저장되는 기능은 그대로.

### ④ 화면 상태 유지 보강 — “서리(비즈파트너) 다녀와도 보고 있던 것 그대로”
- `seori.ui_state.v1` 에 **`phOpen`**(2번 탭 펼쳐 둔 사진 박스 pk 배열) · **`stmtSel`**(2번 탭 체크한 손님) · **`cjSel`**(3번 탭 체크한 손님) 추가. 기존 활성 탭·날짜·검색어 3종·매출 필터·탭별 `scrollY`·초안 4칸·`stmtAiFilter`·`custAllOpen` 그대로.
- **`uiSaveNowWithScroll()`** — `oneClickSend` 클릭 직전, 상태 필터 칩, 2번 탭 전체 선택/개별 체크, 선택 AI대행발송 해제, 3번 탭 전체 선택/개별 체크, 사진 박스 펼침/접기에서 현재 `scrollY`까지 즉시 저장.
- **실시간 스냅샷 재렌더링 보호** — `uiKeepScrollStart/End` 로 `renderStatement` · `renderToday` · `renderCustomers` · `afterRemoteChange` 를 감싸 다시 그려도 보던 `scrollY` 로 되돌린다. `v23PruneStmtSel` 은 화면에 보이는 필터 결과가 아니라 그 날짜 전체 손님 기준으로 정리해, 상태 필터에 가려진 체크 선택도 유지.
- **`visibilitychange`(visible) · `pageshow`** — 돌아오면 `uiReapplyCurrentScroll()` 로 보던 위치 복원, bfcache 재진입(`pageshow persisted`)은 `uiRestoreViewAfterReturn()` 로 저장본의 펼침·필터·체크를 다시 맞추고 `renderStatement`/`renderCustomers` 후 스크롤을 되돌린다.

### ⑤ 검증
- `sw.js` 캐시 **`seori-sales-v24`** · `index.html` `data-ver="v24"` / `<meta name="app-version" content="v24">` · v14 아이콘 `?v=14` ASSETS 그대로.
- `tests/test_v24_photo_save_state.py` **49/49** — 정적 마커 · 390/320 1줄 3칸(48px/44px · 높이 동일 · 상태 문구까지 잘림/줄바꿈 0) · ⬇️(0·1·2장: 복사/새 탭 없이 타임스탬프+650ms) · 원클릭(2장 개별 순차 · `_HHMMSS` · 같은 초 `-2`, `-3` · 원본과 동일 바이트 · 팝업 차단 링크 토스트) · 2번 탭 콜라주 UI 0 · `oneClickSend` 직전 즉시 저장 · visibilitychange/pageshow/renderStatement 뒤 스크롤·펼친 사진·필터·체크 유지 · reload 복원 · 3번 탭 `cjSel` reload 유지.
- `tests/test_v24_live_readonly.py` — 배포 주소 읽기 전용: 라이브 `index.html`·`sw.js` md5 일치 · 캐시 `seori-sales-v24` · v24 마커 · 390/320 3칸 버튼 잘림 0 · 콜라주 UI 0 · 운영 `shops/seori` 쓰기 0건(앞뒤 지문) · 스크린샷 2장.
- 회귀: `test_v18.py` **89/89** · `test_v19_photo_persist.py` **61/61** · `test_v20_searchbar.py` **50/50** · `test_v21_persist_state.py` **60/60** · `test_v22_biz_send.py` **34/34** · `test_v23_ui.py` **81/81** — v24 3버튼 레이아웃·콜라주 UI 제거에 맞춰 이전 콜라주 전용 단언만 단순 사진 UI(콜라주 버튼/합본 0) 검사로 대체, 나머지 기능 회귀 0.

## v23 에서 바뀐 것 (2026-12-19) — 3번 탭 고객분류표 개편(AI CS·발송요청) · 2번 탭 일괄 AI대행발송·상태 필터 · ⚡ 원클릭전송 서리놀이터 채팅 직통

지원님이 승인한 시안(`work/_seori_v23_preview/`) 그대로 구현. **v22 원클릭전송·AI대행발송·사진 이중 저장, v21 화면·스크롤 유지, v20 슬림 검색바, v19 사진 영구 저장, v18 이하 기능은 100% 그대로.**

### ① 3번 탭(고객분류표) — 반 가르기 · 전체 손님 접힘 · AI 분류 카드
- **상단 노란 바 반 가르기** `📒 고객 주소록 (N명)` | `🤖 AI CS·발송요청 (N건)` — 왼쪽은 기존 주소록 시트(`#btnAddrDB`), 오른쪽은 새 `#aiCsSheet` 보드 시트.
- **접힘 바** `👥 전체 손님 보기 (N명) ▾`(`#btnFoldAll`) — 평소에는 전체 손님 슬림 카드(`#custAllList`)를 숨겨 두고(`#custAllWrap hidden`), 누르면 펼친다(`▴`). 펼침 상태는 `seori.ui_state.v1.custAllOpen` 으로 저장·복원.
- **AI 분류 카드**(`#custList`, `.v23ai`) — `ai_cs_board/latest` 의 발송요청·입금확인 손님만 큼직한 카드로: 개별 체크박스(`.ckin`, **기존 `cjSel` 공유**) · 이름(틱톡·카톡 태그) · 상태 배지 `📦 발송요청`(초록) / `💰 입금확인`(골드) · 보조칩(`🧺 합배송`·`⏰ 월요일 출고`) · 한 줄 메모 · 구매목록 `#14 (45,000)` · 합계 · 주소·전화(고객 주소록 자동 연결, 없으면 골드 점선 안내) · **`📋 복사`** (`이름 / #N 금액 … (합계) / 주소 / 전화번호`, 누르면 `✅ 복사됨!` 1.5초 + 토스트).
- **하단 고정 바**(`.cjbar`) — `전체 선택`(화면에 보이는 카드: AI 카드 + 펼친 전체 손님) · `📥 CJ 송장 엑셀 (N건)` · `💾 선택 보관` · `📂 보관함`. 기존 `선택 삭제`·`복구` 버튼은 `hidden`(리스너·기능은 그대로).
- 검색은 AI 카드와 전체 손님 두 목록을 함께 거른다(고유 손님 수로 셈 · `#custCount`·`#aiCardCount`·`#custSbarN`).

### ② 🤖 AI CS·발송요청 보드 시트 (`#aiCsSheet`)
- Firestore **`shops/seori/ai_cs_board/latest`** 를 `onSnapshot` 으로 실시간 구독 — 큰 2칸 `📦 발송요청 N명` / `💰 입금확인 N명` · CS 5분류 칩(`📦 택배 요청` · `💰 입금확인 필요` · `🧺 합배송` · `💸 네고` · `✂️ 부분취소`) · 섹션별 항목(주소·전화·메시지·시간) · 하단 고정 **`📤 카카오톡 공유하기`**(`navigator.share({title,text})`, 미지원·실패 시 정리본 클립보드 복사 + 토스트).
- 문서 스키마(피클이 쓴다):
  `{ date:'YYYY-MM-DD', since:'17:00', updatedAt, customers:[{ name, tiktok, kakao, status:'ship'|'pay', subs:[], note }], cs:{ ship:[], pay:[], combine:[], nego:[], cancel:[] }, shareText? }`
  `cs` 항목 = `{ name, who, addr, phone, msg, time }` (배열 `[{type:'ship',…}]` 도 읽음 · 한국어 카테고리명 별칭도 읽음 · `shareText` 가 있으면 공유 문구로 그대로 사용).
- **문서가 아직 없을 때** — 3번 탭 AI 카드는 “지금은 AI가 고른 손님이 없어요” 안내, 🤖 AI CS·발송요청 시트는 `ai_send_queue`(AI대행발송 현황: ⏳ 요청중 · ✅ 발송완료 · ⚠️ 발송못함) + “🤖 오늘 CS 정리 문서가 아직 없어요 … 피클(AI)이 … 정리하면 여기에 자동으로 표시돼요” 안내. `#aiCsCount`/`#aiCsSheetCnt` 는 문서가 있으면 AI 카드 수, 없으면 `ai_send_queue` 문서 수.

### ③ 2번 탭(개인정산서) — 일괄 AI대행발송 · 상태 필터 · 🔄 AI 재발송
- **스티키 툴바** `#stmtTop`(`.v23stmt-sticky`, padding-top 0 — 검색바가 스크롤 시 정확히 `top 0` 에 붙는다): 검색바 → `☑️ 전체 선택`(`#stmtAll`) + `🤖 선택 AI대행발송 (N명)`(`#stmtBulkAi`, 체크 전 비활성) → 상태 필터 칩 4칸 `전체 N | ✅ 성공 | ⚠️ 못함 | ⏳ 대기` → 요청 배너(`#aiBanner`, 검색바에 가리지 않게 같은 sticky 묶음 안).
- **각 손님 카드** — 이름 왼쪽 개별 체크박스(`.stmtck`, `stmtSel`) + 이름 옆 상태 배지(`✅ 발송완료` 초록 / `⚠️ 발송못함 · 사유` 주황 · 빨강 / `⏳ 요청됨` 골드) + 상태줄(`.aiq.fail` = `⚠️ HH:MM 발송못함 · 사유 · 🔄 AI 재발송으로 다시 요청`).
- **`⚠️ 못함` 카드는 `🔄 AI 재발송`**(`data-act="v23-ai-retry"`) 버튼 → 누르면 즉시 `⏳ 요청됨` 으로 재요청(`ai_send_queue` 문서 `status:'requested'` · `requestedAt` 갱신 · `failReason`·`failedAt`·`sentAt` 삭제). 상태가 `failed`/`failReason` 인 문서는 `ai_send_queue` 문서에 피클이 써 주면 된다.
- **일괄 `🤖 선택 AI대행발송`** — 체크한 손님 중 발송완료·요청됨은 건너뛰고, 요청 없음은 `aiRequest`, ⚠️ 못함은 재요청으로 한 번에 보낸다. 토스트 `🤖 선택한 N명 AI대행발송을 요청했어요` · 선택은 요청 후 풀린다.
- 필터 상태는 `seori.ui_state.v1.stmtAiFilter` 로 저장 → 새로고침·다시 열기 뒤에도 보던 필터 그대로.

### ④ ⚡ 원클릭전송 주소
- `var BIZ_URL = 'https://business.kakao.com/space/10180313/channel/_rxlxaxln/chats'` (서리놀이터 1:1 채팅 목록 직통) — `window.open(BIZ_URL, '_blank', 'noopener')` · 팝업 차단 시 링크 토스트도 이 주소. 사진 2장 이상은 콜라주 합본 1장 PNG 로 저장(그대로 v22 확인).

### ⑤ 검증
- `sw.js` 캐시 **`seori-sales-v23`** · `index.html` `data-ver="v23"` / `<meta name="app-version" content="v23">` · v14 아이콘 `?v=14` ASSETS 그대로.
- `tests/test_v23_ui.py` **81/81** — 정적 마커 · 390/320px 3번 탭(반 가르기 두 칸 · 접힘 바 · AI 카드 7명 · 주소·전화 · 📋 복사 클립보드 · 체크→CJ 건수 · 전체 선택) · 펼침·검색·reload 유지 · AI CS 시트(큰 2칸 · 칩 · 13개 항목 · 공유 clipboard/share) · 2번 탭(스티키 툴바 · 배지 3종 · 🔄 재발송 · 필터 · 전체 선택 · 선택 AI대행발송 · reload 필터 유지) · 문서 없음 fallback(ai_send_queue + 안내). 검사용 mock 자료는 `?mock=1` 에서만 `localStorage` `seori.aics.mock.v1` · `seori.aiq.mock.v1` 를 읽는다.
- `tests/test_v23_cloud_sync.py` **45/45** — 실제 Firestore `shops/seori-test` 두 폰 A·B: `ai_cs_board/latest` 실시간 → AI 카드 7명/7건 → 문서 수정 실시간(8명 · 시트 6/2명) → `ai_send_queue` 상태(13/1/1/2 · 배너 3건) → 🔄 재발송(소연) → 문서 `requested`·`requestedAt` 갱신·`failReason`/`failedAt` 삭제 → B 실시간 → 일괄 2명(마미·스텔라) 요청 문서 2개 생성(필드 12개 검증) → `sent` 전파 → 필터·펼침 reload 유지(stmtAiFilter · custAllOpen) → 문서 삭제 시 fallback(ai_send_queue + 안내) → 오프라인 재발송 안내 → 운영 `shops/seori` 요청 0건(앞뒤 지문 그대로) · 끝나면 검사 구역 비움.
  - 2026-12-20 00:xx Firestore 무료 일일 읽기 한도 소진(REST GET 429 — 09:00 KST 리셋)으로, 이 검사의 **검증 읽기**는 Firebase JS SDK(WebChannel, `getDoc`/`getDocs`)로 한다(쓰기는 REST 그대로 — 쓰기는 정상 200). `tests/test_v22_cloud_sync.py` 도 REST 429 를 만나면 SDK 읽기로 대체하도록 같은 도우미를 넣었다.
- `tests/test_v23_live_readonly.py` **26/26** — 배포 주소 읽기 전용: 라이브 `index.html`·`sw.js` md5 일치(로컬과 동일) · 캐시 `seori-sales-v23` · v23 마커 · `var BIZ_URL = 'https://business.kakao.com/space/10180313/channel/_rxlxaxln/chats'` · 비밀번호 1515로 열어 읽기만(접힘 바/시트 열고 닫기/탭 이동만) · 390px 3번 탭(📒 고객 주소록 12명 | 🤖 AI CS·발송요청 1건 · 접힘 0명 — 12/20 자정 직후라 오늘 판매 0) · 🤖 AI CS·발송요청 시트(문서 없음 → 안내 + 실제 `ai_send_queue` 1건: 마미 ✅ 발송완료 00:02) · 2번 탭(전날 12/19 로 보면 38명 · 전체 38/성공 1/못함 0/대기 0 · 마미 ✅ 발송완료 배지) · 320px · 운영 Firestore 쓰기 0건 · 앞뒤 `shops/seori` 문서 5건 그대로(md5 동일). 스크린샷: `_test/v23_live/live_v23_390_tab3.png` · `live_v23_390_ai_cs_sheet.png` · `live_v23_390_tab2.png`.
- 회귀: `tests/test_v18.py` **94/94** · `test_v19_photo_persist.py` **63/63** · `test_v20_searchbar.py` **50/50** · `test_v21_persist_state.py` **60/60** · `test_v22_biz_send.py` **34/34** — v23 UI·sw 이름에 맞춰 정적 검사(캐시명·버전명·BIZ_URL)와 3번 탭 펼침(접힘 바 클릭)만 조정, 기능 회귀 0.
- `tests/test_v22_cloud_sync.py` **50/50** — 운영 `shops/seori/ai_send_queue` 에 실사용 문서가 생길 수 있어 “운영 새 컬렉션 0건” 단언을 “검사가 만든 테스트 문서 0건”으로 조정 + REST 429 때 JS SDK 읽기 대체.

## v22 에서 바뀐 것 (2026-12-19) — ⚡ 원클릭전송 · 🤖 AI대행발송 · 여러 폰 실시간 사진 공유

**v21 화면·스크롤 유지 · v20 슬림 검색바 · v19 사진 영구 저장 · v18 이하 기능은 100% 그대로.** 2번 탭(개인정산서) 손님 카드 하단 `.sendrow` 의 기존 `📋 복사` | `📤 공유` 두 칸 자리가 아래 두 버튼으로 바뀌었다 (1줄 2버튼 · 390px·320px 잘림/줄바꿈 0).

### ① ⚡ 원클릭전송 (왼쪽 · 카카오 옐로)
한 번 누르면 ①→②→③ 순서로 진행하고 마지막에 안내 토스트를 띄운다.
1. `statementText(g, dateStr)` 정산서 글을 클립보드로 복사 (`copyText`)
2. 첨부 사진이 1장 이상이면 **1장 파일로 폰 다운로드** — 2장 이상은 기존 콜라주 Canvas(`buildCollage`, `정산서_<이름>_합본.png`), 1장은 그 사진 그대로(`정산서_<이름>[_N번].jpg|png`)
3. 카카오비즈니스 파트너센터 **`https://business.kakao.com`** 를 새 탭으로 연다 — `window.open('https://business.kakao.com', '_blank', 'noopener')`
   - `noopener` 는 탭이 열려도 `null` 을 돌려주므로, 열렸는지 확인할 수 없을 때는 **눌러서 바로 열 수 있는 링크 토스트**(`👉 비즈파트너 열기` · 6초)를 함께 띄운다.
- 안내 토스트: 사진 있음 `📋 글 복사 + 사진 저장 완료! 비즈파트너 채팅방에 붙여넣기 하세요` · 사진 없음 `📋 글 복사 완료! 비즈파트너 채팅방에 붙여넣기 하세요`
- 기존 `copy-stmt` · `share-stmt` 처리 분기와 `flashCopy` · `shareStatement` 함수는 호환용으로 그대로 남아 있다(UI 버튼만 교체).

### ② 🤖 AI대행발송 (오른쪽)
- 누르면 Firestore **`shops/seori/ai_send_queue/{id}`** (`id = 'q' + base64url(photoKey)`, 손님·날짜마다 한 문서)에 요청 문서를 저장하고 버튼이 즉시 **`⏳ AI대행 요청됨`** 으로 바뀐다. 상단 배너(`AI대행발송 요청 N건 · 이름`)와 카드 안 상태줄(`HH:MM 요청 · AI가 카톡 1:1로 보내 드려요` + `취소`)도 함께 뜬다.
- 문서 필드: `{ key: photoKey, date, name, tiktok, kakao, text (statementText), total (최종 입금액), subtotal (상품 합계), shipFee, count, photoCount, status: 'requested', requestedAt, updatedAt }`
- 다시 누르면(또는 상태줄 `취소`) **취소 확인 창**(`AI대행발송 요청을 취소할까요?` · 0.45초 잠김) → 확인하면 `deleteDoc` 으로 삭제하고 `🤖 AI대행발송` 으로 돌아온다.
- 피클(AI)이 문서의 `status` 를 `'sent'` 로 바꾸면(`sentAt` 선택) `onSnapshot` 으로 모든 폰이 **`✅ AI대행 발송완료`** 로 실시간 갱신된다. 완료 상태에서 누르면 `✅ 이미 AI대행 발송완료된 정산서예요` 토스트만 띄운다.
- 오프라인·저장 실패 시: `📴 지금은 클라우드에 연결되지 않아 AI대행 요청을 보낼 수 없어요` / `⚠️ AI대행 요청을 보내지 못했어요` 토스트를 띄우고 버튼을 되돌린다.

### ③ 여러 폰 실시간 사진 공유 (IndexedDB + Firestore 이중 저장)
- 기존 **IndexedDB `seori_photos_v1`/`buckets`** 영구 저장은 그대로 — 새로고침·오프라인에서도 사진이 즉시 살아난다.
- 사진을 붙일 때(2번 탭 `📸 연속 찍기`·`🖼️ 여러 장 올리기`·`＋ 추가`, 1번 탭 줄 `📷`)마다 **최대 960px · JPEG 품질 0.72 dataUrl** 로 압축해 **`shops/seori/photo_items/{id}`** 에 1장 1문서로 올린다:
  `{ id, pk (photoKey), entryNo, entryId, entryKey, name (손님 이름), fileName, dataUrl, createdAt, updatedAt }` — ~50~110KB 수준이라 1MB 문서 제한과 무관하게 여러 장도 안전.
- `shops/seori/photo_items` 를 `onSnapshot` 으로 구독해 한 폰에서 찍으면 **다른 직원 폰·사장님 폰에서도 즉시** `PHOTOS[pk]` 에 합쳐지고 1번 탭 `📷N` 배지 · 2번 탭 썸네일 · 콜라주가 자동 갱신된다. 받은 사진(압축본)은 상대 폰 IndexedDB 에도 저장돼 새로고침 즉시 복원된다.
- 삭제는 IndexedDB 와 Firestore 양쪽에서: 사진 `✕`(`photo-del`) · 줄 `❌` 삭제(`cleanupPhotosAfterDelete`) · 복구 재매핑(`remapPhotosAfterRestore`) · 전체 초기화(`clearSessionPhotos` → `phCloudDeleteItems`). 오프라인 중 지운 사진은 `seori.photos.del.v1` 큐에 남겨 연결되면 지운다. 첫 줄이 지워져 보관 키(pk)가 바뀐 사진은 `pk` 를 새 키로 다시 올린다.
- `?mock=1`(검사용)에서는 클라우드 사진·AI 큐를 쓰지 않는다.

### ④ 검증
- `sw.js` 캐시 **`seori-sales-v22`** · `index.html` `data-ver="v22"` / `<meta name="app-version" content="v22">` · v14 아이콘 `?v=14` ASSETS 그대로.
- `tests/test_v22_biz_send.py` **34/34** — 정적 마커 · 390/320px 1줄 2버튼·글자 잘림/줄바꿈 0(상태 문구 포함) · 원클릭전송(사진 0·1·2장: 클립보드 · 다운로드 · `window.open` · 토스트 · 팝업 차단 링크 토스트) · 사진 압축(960×720 · JPEG 0.72) · IndexedDB 이중 저장 · reload 유지 · ✕ 삭제/초기화 · mock AI 오프라인 안내.
- `tests/test_v22_cloud_sync.py` — 실제 Firestore 검사 구역 `shops/seori-test`(운영 `shops/seori` 쓰기 0건) 두 폰 A·B: 사진 추가→`photo_items` 2문서→B 실시간 배지·썸네일·콜라주→A reload 유지→✕/줄❌/초기화 삭제 동기화 · AI대행발송 요청 문서 필드·취소 확인·`status='sent'` 실시간 발송완료·오프라인 안내 · 끝나면 검사 구역 비움.
- 회귀: `tests/test_v18.py` **94/94** · `tests/test_v19_photo_persist.py` **63/63** · `tests/test_v20_searchbar.py` **50/50** · `tests/test_v21_persist_state.py` **60/60** (v22 UI·sw 이름에 맞춰 정적·타이밍 검사만 조정, 기능 회귀 0).
- `tests/test_v22_live_readonly.py` — 배포 주소 읽기 전용: 라이브 `index.html`·`sw.js` md5 일치 · v22 마커 · 운영 Firestore `shops/seori` 쓰기 0건(앞뒤 지문) · 390px 카드 하단 `⚡ 원클릭전송 | 🤖 AI대행발송` 스크린샷 2장.

## v21 에서 바뀐 것 (2026-12-19) — 화면·스크롤 유지 (새로고침 · 다시 열기 · 알트탭 뒤 그대로)

서리놀이터에 나갔다 들어오거나 새로고침 · 알트탭(`visibilitychange`)을 해도 **마지막으로 보던 화면 상태가 그대로 유지**된다. **v20 슬림 검색바 · v19 사진 영구 저장 · v18 이하 기능은 100% 그대로.**

### ① 저장 — localStorage `seori.ui_state.v1`
- 현재 활성 탭(`tab`: `input` · `statement` · `customers` · `sales`)
- 선택한 날짜(`date`: 2번 탭 `#stmtDate` — 고객분류표도 이 날짜를 따른다)
- 1번 탭 판매 입력 중이던 초안(`draft`: `no` 순번 · `tiktok` · `kakao` · `price`)
- 1·2·3번 탭 검색어(`search`: `today` · `stmt` · `cust`)
- 4번 탭 매출 기간/필터(`sales`: `month` · `selStart` · `selEnd` · `auto`)
- **각 탭별 스크롤 위치(`scroll`: `input` · `statement` · `customers` · `sales`)**
- 저장 시점: 입력 · 탭 전환 · 매출 필터 변경 즉시 + 스크롤 **150ms debounce** + `pagehide` · `visibilitychange`(숨김/복귀) 때 즉시 flush.
- 복원 전(`UI.ready = false`)에는 저장하지 않아 기본값이 저장본을 덮어쓰지 않는다.

### ② 복원 — 데이터 렌더링이 끝난 직후 그 위치로
- `init()` 이 저장본을 읽어 **렌더 전에** 날짜 · 검색어 · 매출 기간/필터를 넣고(`uiApplySaved`), `setNextNo()` 뒤에 1번 탭 초안을 되살린 뒤(`uiApplyDraft` · `syncNextNo` 가 복원한 초안 순번을 덮어쓰지 않게 `UI.keepNo`), 저장된 탭을 `showTab(savedTab, { boot: true })` 로 연다.
- 탭별 스크롤(`uiBootScroll`)은 렌더 직후 `scrollTo` + 다음 프레임 한 번 더, 비동기 데이터가 그려진 뒤(`afterRemoteChange` · `phRestoreFromIDB` · `window.load`) `uiReapplyBootScroll` 로 다시 맞춘다. 브라우저 기본 스크롤 복원은 끄고(`history.scrollRestoration = 'manual'`) 우리가 맞춘다.
- 탭을 옮길 때도 각 탭이 보던 위치를 기억한다 — 떠나기 전 탭 스크롤 저장(`showTab`), 새 탭 렌더 뒤 `uiJumpScroll`. 같은 탭을 다시 누르면 맨 위로.
- 손을 대면(`pointerdown` · `touchstart` · `wheel` · `keydown`) 복원 잠금이 풀리고, 복원 중 스크롤 이벤트는 저장 위치를 덮어쓰지 않는다.

### ③ 명시적 초기화 · 삭제 때 정리
- 1번 탭 **초기화**(`doReset`) → `uiClearAfterReset()` — 저장된 초안(순번 · 틱톡 · 카톡 · 가격)과 1·2·3번 탭 검색어를 비우고 저장본도 비운다.
- 검색어 **✕** 지우기 버튼 → 저장된 검색어도 즉시 비움 · **등록 완료**(`finishSubmit`) → 비운 초안 저장 · 자동완성으로 채운 초안도 저장.
- 4번 탭 `✕ 기간 해제` → 기간 선택 해제 저장.

### ④ 검증
- `sw.js` 캐시 **`seori-sales-v21`** (v14 아이콘 `?v=14` ASSETS 그대로).
- `tests/test_v21_persist_state.py` — 탭 · 날짜 · 검색어 · 1번 탭 초안 · 매출 기간/필터 · 탭별 스크롤 위치가 `reload` 및 `visibilitychange`/`pagehide` 후 그대로 유지 · 탭 전환 스크롤 기억 · 초기화/✕/등록 시 정리 · 320px · 콘솔 오류 0.
- `tests/test_v18.py` **94/94** · `tests/test_v19_photo_persist.py` **63/63** · `tests/test_v20_searchbar.py` **50/50** (sw 캐시명 정적 검사만 v21 명칭으로 대체, 기능 회귀 0).
- `tests/test_v21_live_readonly.py` — 배포 주소 읽기 전용: 라이브 `index.html`·`sw.js` md5 일치 · v21 마커 · 운영 Firestore `shops/seori` 쓰기 0건(앞뒤 지문 동일) · 390px 스크린샷.

## v20 에서 바뀐 것 (2026-12-19) — 1·2·3번 탭 공통 40px 슬림 상단 고정 검색바(`.sbar`)

지원님이 승인한 시안(`work/_seori_stmt_search_preview/`) 그대로 1·2·3번 탭에 **얇은 슬림 검색바**를 적용. 스크롤하면 화면 맨 위(`top:0`)에 붙어 따라온다. **v19 사진 영구 저장·날짜별 조회, v18 이하 기능은 100% 그대로.**

### ① 공통 스타일 `.sbar` (3개 탭 모두)
- 높이 **40px** (≤340px 폰 38px) · 둥글기 **12px** · 테두리 **1.5px `var(--green)`** · 흰 바탕 · `var(--shadow)` · 안쪽 여백 `0 5px 0 10px` · gap 5px.
- `position:sticky; top:0; z-index:16` — 스크롤해도 화면 맨 위에 붙는다. `:focus-within` 초록 링.
- 구성: `🔍 .sb-ic(14px)` + `입력칸 .sb-in(15px 700 · placeholder #B0A488 600)` + `결과 수 배지 .sb-n(12.5px 900 · 초록 알약 · min-width:42px)` + `✕ .sb-x(26×26 원)`.
- 검색어가 있으면 `✕` 가 초록(`.on`). 누르면 입력칸을 비우고 목록을 바로 원래대로 + 입력칸 포커스.

### ② 1번 탭 `판매 입력` — 오늘 등록 내역 바로 위
- `오늘 등록 내역` 제목 → `👆 칸을 누르면…` 힌트 → **`🔍 이름 · 틱톡 · 카톡 · 번호 검색`** 바(`#todaySbar`) → 표(`#todayList`).
- 입력 즉시 번호(`no`)·틱톡·카톡(소문자 비교)으로 거른다. 배지 `#todaySbarN` = 보이는 줄 수(`N건`), 헤더 `#todayCount` 는 검색 중 `N건 찾음`.
- 없으면 `🔍 찾는 내역이 없어요…` 안내 · `✕` 클릭 시 원복.

### ③ 2번 탭 `개인정산서` — 손님별 정산서 제목 아래·카드 바로 위
- `손님별 정산서` 제목 줄 → **`🔍 손님 이름 · 틱톡 · 카톡 검색`** 바(`#stmtSbar`) → 손님 카드(`#stmtList`).
- 입력 즉시 이름·틱톡·카톡으로 거른다. 배지 `#stmtSbarN` = 보이는 손님 수(`N명`).
- **하루 전체 요약 숫자(상품 합계·최종 입금·총 건수·손님 수)는 검색 중에도 전체 기준 그대로.** 없으면 `🔍 찾는 손님이 없어요…` · `✕` 클릭 시 원복.

### ④ 3번 탭 `고객분류표` — 기존 `.searchwrap` 을 같은 `.sbar` 로 통일
- 54px 두꺼운 바 → 40px `.sbar`(`#custSbar`), 문구 `손님 이름 · 틱톡 · 카톡 검색`. id `custSearch`·`custSearchX` 유지(기존 필터 리스너 그대로).
- 결과 수 배지 `#custSbarN` 추가(`N명` · 검색 중에는 보이는 수). 스크롤 시 상단 고정.

### ⑤ 검증
- `sw.js` 캐시 **`seori-sales-v20`** (v14 아이콘 `?v=14` ASSETS 그대로).
- `tests/test_v20_searchbar.py` — 390/320px 3탭 검색바 높이·둥글기·sticky(스크롤 후 top 0 · 160px 더 내려도 유지) · 배지 · 필터(1번 탭 번호/틱톡/카톡 · 2번 탭 이름/틱톡/카톡 + 요약 유지 · 3번 탭) · 없는 말 안내 · `✕` 원복 · 가로 넘침 0 · 첫 카드/줄과 겹침 0 · placeholder 잘림 0 · 콘솔 오류 0.
- `tests/test_v18.py` **94/94** · `tests/test_v19_photo_persist.py` **63/63** (sw 캐시명 정적 검사만 v20 명칭으로 대체, 기능 회귀 0).
- `tests/test_v20_live_readonly.py` — 배포 주소 읽기 전용: 라이브 `index.html`·`sw.js` md5 일치 · v20 마커 · 운영 Firestore `shops/seori` 쓰기 0건(앞뒤 지문 동일) · 390px 스크린샷.

## v19 에서 바뀐 것 (2026-12-19) — 오른쪽 위 오늘 날짜별 등록 내역 · 개인정산서 사진 영구 저장 (IndexedDB)

### ⓐ 오른쪽 위 오늘 → 날짜별 등록 내역 조회
- 오른쪽 위 **오늘 ▾**를 누르면 날짜별 등록 내역이 열린다.
- 날짜를 직접 고르거나 **◀ · ▶**로 하루씩 이동하고 **오늘**로 돌아온다.
- 날짜별 번호·틱톡·카톡·가격 표, 등록 건수와 매출 합계를 보여준다. 저장된 마감 회차도 기존 매출 집계와 같은 기준으로 포함하고 같은 판매는 중복 계산하지 않는다.
- 조회 날짜를 바꿔도 판매 입력 날짜와 입력 중인 내용은 유지된다. 조회창은 닫기·바깥 배경·Escape로 닫을 수 있다.
- 서비스 워커 캐시: `seori-sales-v19`.
- 검증: `python3 tests/test_registration_history.py` (클라우드 연결 없이 합성 자료로 조회·중복 집계·날짜 이동·입력 보존·작은 화면 확인).

### ⓑ 개인정산서 사진 영구 저장 (IndexedDB)

1번 탭 줄 `📷` · 2번 탭 `📷 사진 추가`로 붙인 사진이 `💾 저장` 후 새로고침(`page.reload`)하면 사라지던 문제 수정. 사진 목록(`PHOTOS`)이 메모리에만 있어 새로고침하면 비워지던 것을 **IndexedDB `seori_photos_v1` (저장소 `buckets`)** 에 즉시 저장한다. **v18 기능은 100% 그대로.**

### ① 사진 저장 — IndexedDB `seori_photos_v1` · `buckets`
- 기록 1개 = `{ pk, open, updatedAt, items:[{ id, entryNo, entryId, entryKey, name, type, lastModified, blob }] }` — `pk` 는 기존 `photoKeyOf` 키(`날짜|g:<첫 줄 id>`).
- 이미지 파일(줄 📷 · 2번 탭에서 붙인 그대로 — 리사이즈/dataUrl 변환 없이 **Blob/File 원본**)을 저장한다. 복원 시 `URL.createObjectURL` 로 `url` 을 다시 만들고 `File` 도 재생성해 기존 썸네일 · 콜라주 · 공유(`statementFilesOf`)가 그대로 동작한다.
- 저장 시점(`phPersistKeys`): 줄 📷 추가 · 2번 탭 사진 추가 · 사진 `✕` · 펴기 상태(`📷 사진 N장` 펼침/접힘) · 번호 수정/`🔢 번호 정리`(`refreshPhotosForDate`) · 줄 ❌ 삭제(`cleanupPhotosAfterDelete`) · 복구 재연결(`remapPhotosAfterRestore`).
- 삭제 시점: 개별 `✕` · 줄 ❌ 삭제 · **`초기화`(`clearSessionPhotos` → `phClearIDB` 버킷 전체 삭제)** 때만. **`💾 저장` · 새로고침으로는 절대 지워지지 않는다.**

### ② 새로고침·다시 열기 — 자동 복원
- `init()` 에서 `phRestoreFromIDB()` 가 모든 버킷을 읽어 `PHOTOS`·`PH_OPEN` 을 되살리고 `phSort` 로 번호 순서를 다시 맞춘 뒤 1번 탭 · 2번 탭을 다시 그린다 — 1번 탭 `📷N` 배지, 2번 탭 사진 썸네일 · `🖼️ 한 장으로 합치기` 버튼 · `📤 공유 (N장)` 이 그대로 살아난다.
- 페이지 로드 중 이미 새로 붙인 버킷은 덮어쓰지 않는다. v18 `photoKeyOf(g.key)` 키 그대로라 이름 수정 · 번호 수정 · 복구(`remapPhotosAfterRestore`)와 그대로 호환된다.
- **폴백**: IndexedDB 미지원/차단/오류 시 열기·쓰기·읽기 모두 조용히 실패(false)하고 기존 메모리 동작으로 계속 — 앱이 멈추지 않는다.

### ③ 검증
- `sw.js` 캐시 **`seori-sales-v19`** (v14 아이콘 `?v=14` ASSETS 그대로).
- `tests/test_v19_photo_persist.py` (**63개**) — 🌟 사진 추가(1번 탭 줄 📷 + 2번 탭 🖼️ 여러 장 올리기) → `💾 저장` → 실제 `page.reload()` → 1번 탭 `📷N` 배지 · 2번 탭 썸네일(blob 렌더) · 합치기 버튼 유지 → 복원 사진으로 콜라주 → 개별 `✕` 삭제 후 reload 삭제 유지 → `초기화` 후 reload 사진 비움(IndexedDB 0) · 같은 손님 재등록에 이전 사진 안 붙음 → 줄 삭제 정리 · 첫 줄 삭제 키 이동 · 이름/번호 수정 · 저장 시점 복구 호환 → IndexedDB 제거 폴백 → 320px.
- `tests/test_v18.py` **94/94** (v18 캐시명 정적 검사 1개만 v19 명칭으로 대체, 기능 회귀 0).
- `tests/test_v19_live_readonly.py` — 배포 주소 읽기 전용: 라이브 `index.html`·`sw.js` md5 일치 · v19 마커 · 운영 Firestore `shops/seori` 쓰기 0건(앞뒤 지문 동일) · 390px 스크린샷.

## v18 에서 바뀐 것 (2026-12-19) — 테스트 피드백 5가지 수정 (#27392)

지원님이 `서리놀이터 정산서 v17` 테스트에서 찾은 5가지 오류를 모두 고쳐 배포. **v17 매출 복구·번호 무결성·v16/v15/v13/v12 기능은 그대로.**

### ① ↩️ 복구 연타·덮어쓰기 방지 (P1)
- 1번 탭 `↩️ 복구`: **초기화 직전 백업(BAK)** 은 예전처럼 바로 되살리고, 1.2초 잔금(`RESTORE_GUARD_UNTIL`) 동안 다시 눌러도 무시한다. 확인 창이 떠 있으면 또 열지 않는다.
- **저장 시점 스냅샷(SNAP)** 이 지금 입력 내역을 지우게 되는 경우(예: BAK 복구 직후 연타)에는 반드시 **확인 창**(`저장 시점으로 되돌릴까요?` · 0.45초 잠금 · 초록 `확인 — 되돌리기`)을 거친다 — `지금 입력 내역 중 이 저장에 없는 N건(금액)은 지워져요` 안내.
- 지우게 되는 줄이 없는 스냅샷 복구(빠진 줄 되살리기)는 v17 처럼 바로 실행(`저장 시점으로 되돌렸어요`). 4번 탭 ↩️ 복구 상자도 그대로 확인 창.
- 검증: `💾 저장`(10건) → 28번 추가(11건) → `초기화` → `↩️ 복구` 연타 → 11건(28번 포함) 유지 · 잔금 뒤 누르면 확인 창.

### ② 번호 수정·`🔢 번호 정리` 때 사진 순서·콜라주 자동 갱신 (P1)
- 인라인 번호 수정 · `🔢 번호 정리` 뒤 `refreshPhotosForDate(date, true)` — 그 날짜 손님 사진을 새 번호로 다시 정렬(`phSort`)하고 콜라주 캐시를 버린다(`colInvalidate`). 이미 합쳐 둔 카드는 **새 번호 배지(#5)** 로 자동으로 다시 합성(`COL_SEQ` 로 늦게 끝난 옛 합성이 덮지 않게).
- 줄 `❌` 삭제 시 `cleanupPhotosAfterDelete` — 그 줄(`entryId`)에 묶인 줄 사진을 함께 정리하고, 첫 줄(보관 키)이 지워지면 남은 사진을 새 키로 옮긴다. 없는 번호 배지는 남지 않는다(`phNoOf`).

### ③ 이름 수정 시 사진 유지 · 초기화 시 세션 사진 정리 (P2)
- `photoKeyOf` 를 이름이 아니라 그 손님 그룹의 **첫 판매 줄 id(`g.key`)** 기준으로 — 인라인 틱톡/카톡 수정·단골 ✏️ 수정으로 이름을 고쳐도 사진·콜라주가 그대로 따라온다.
- `초기화`(실제 비우기) 때 `clearSessionPhotos()` 로 이번 화면 사진 메모리(`PHOTOS`·`PH_OPEN`·`COLLAGE`)를 비워 새 정산에 이전 사진이 섞이지 않는다. 복구(`restoreEntrySnapshot`)는 `remapPhotosAfterRestore` 로 같은 손님 사진을 다시 잇는다.

### ④ 인라인 가격 천원 단위(`kUnit`) · 달력 `0만` 개선 (P2)
- 인라인 가격 수정에도 등록 칸과 같은 `kUnit` — `5` → 5,000원 · `999` → 999,000원, `5000` 처럼 1,000 이상은 그대로.
- `saleShortAmt`: 1,000원 미만은 `400원`·`999원`·`1원` 처럼 표시(`0만` 없음). 1,000원 이상은 기존처럼 `0.1만`·`8.3만`.

### ⑤ 콜라주 헤더 긴 이름 겹침 방지 · 320px 헤더 (P2·P3)
- `buildCollage` — 오른쪽 `사진 N장` 알약을 먼저 자리 잡고 손님 이름에 `maxWidth`+말줄임(`ellipsizeCol` → `…`)을 적용해 긴 이름(40자 등)이 절대 겹치지 않는다.
- 320px 좁은 화면: `@media (max-width:340px)` 에서 헤더 제목 `15.5px`·금액 `14px`·여백 소폭 축소 → 매출 100만 원 이상도 제목이 잘리지 않는다.
- `sw.js` 캐시 **`seori-sales-v18`** (v14 아이콘 `?v=14` ASSETS 그대로) · 테스트: `tests/test_v18.py` (**94개**) · `tests/test_v18_live_readonly.py` · 기존 `tests/test_v17.py` 237/238(sw 캐시 버전 검사 1개만 v18 명칭으로 대체).

## v17 에서 바뀐 것 (2026-12-19) — 📊 매출 탭 ↩️ 복구 · 복구 시 번호 무결성 · 전체 안정화

지원님 요청: "서리전산서 매출에서도 복구하게 해주고 복구시 전체 번호 꼬이는거 확인해주고 버그및 안정화시켜줘".
**v16 2번 탭 골드 칩·v15 매출 달력·v14 아이콘(`?v=14`)·v13 📷/콜라주·v11/v12 안전장치는 100% 그대로.**

### ① 📊 매출 탭에도 ↩️ 복구 — 선택한 날짜 상세의 `#restoreBox`(↩️ 복구 상자)
- 상세 카드(`#detailCard`)의 금액·건수 아래, 복구할 것이 있을 때만 초록 상자로 보인다 (없으면 안 보임):

| 줄 | 조건 | 누르면 (`확인 — 되살리기` · 초록 버튼 · 0.45초 잠금 확인 창 → 토스트) |
|---|---|---|
| **초기화 직전** `N건 · 금액` | 그 날짜 1번 탭 `초기화` 직전 백업(`seori.entry.bak.v1.last`) 이 있을 때 | `restoreEntrySnapshot` — 1번 탭 `↩️ 복구`와 같은 실행기. 그 날 판매 입력 내역을 그 시점으로 대체하고 백업은 소진 |
| **저장 시점** `N건 · 금액` | 그 날짜 `💾 저장` 스냅샷(`seori.dayclose.v1.last`) 이 있을 때 | 같은 실행기로 그 날 입력 내역을 저장 시점으로 되돌림 (스냅샷은 남아 다시 되돌릴 수 있음) |
| **삭제한 회차** `N회 · 금액` | 그 날짜에 삭제(`del=1`)된 저장 회차가 있을 때 | **그 날짜 회차만** 저장 내역으로 되살림 (예전엔 다른 날짜 trash 까지 한꺼번에 되살렸음) |
- 과거 날짜의 백업·스냅샷도 그 날짜 상세에서 복구할 수 있다 (그 날짜 내역만 대체, 오늘·다른 날짜는 그대로).
- 저장 내역 도구줄의 옛 `↩️ 복구 N` 버튼(`#btnDcRestore`)은 이 상자로 옮겼다 — 도구줄은 `전체 선택 · 선택 삭제 N` 만.
- 안전 확인 창은 복구일 때 확인 버튼이 초록(`btn primary`). 문구에 무엇이 바뀌는지(대체되는 줄·번호 정리)를 적는다.

### ② 복구 시 번호(no) 꼬임 — 근본 수정
- `applyTodayBackup(src, ds)` — 날짜 인자를 받아 과거 날짜까지 같은 로직. 복구 뒤 `normalizeDayNos(date)` 로 **그 날짜 번호가 1 이상·겹치지 않게** 정리(겪치거나 0인 번호만 가장 큰 번호 뒤로, 번호 순서·ts·id 기준) → 토스트에 `번호 겹팀 N건 정리`.
- `submitEntry` — 이미 있는 번호(다른 폰 동기화·직접 입력)를 넣으면 겹치지 않게 다음 번호로 자동 등록하고 `N번은 이미 있어서 M번으로 넣었어요` 안내. `#inpNo` 는 숫자 4자리만.
- 인라인 번호 수정 — 이미 있는 번호면 저장 거부(`N번은 이미 있어요 · 다른 번호로 넣어 주세요`)하고 수정칸을 유지. `🔢 번호 정리` 는 인라인 수정을 먼저 접고 진행.
- 다음 순번 동기화 — `syncNextNo()` 를 `renderAll()`·`afterRemoteChange()`·자정 넘김(`dayRolloverIfNeeded`)에서 호출(순번 칸에 입력 중이면 유지) → 복구·삭제·동기화·자정 뒤에도 채번이 상태와 맞는다.
- `🔢 번호 정리` → 1~N · 다음 순번 N+1 · 복구·정규화 뒤에도 그대로 동작.

### ③ 안정화
- **인라인 수정 중 재렌더** — 표가 다시 그려져도 입력하던 글자·커서 위치를 잃지 않는다 (`renderToday` 가 수정 중인 입력칸을 기억).
- **동기화 경쟁** — 쓰기/삭제 순번(`WRITE_SEQ`·`writeSeqOf`)으로 늦게 끝난 응답이 새 pending 을 지우지 않게, 3초 유예 삭제는 그 사이 수정된 줄(pending)을 지우지 않게, 실패 시 12초 재시도(`scheduleFlushRetry`), `closePush` 가 클라우드보다 오래된 회차 목록(`recs`)을 덮어쓰지 않게(`DC.cloudUp`).
- **줄 📷 사진** — `entryId` 를 함께 기록해 번호 정리·인라인 수정 뒤에도 콜라주 배지·순서가 지금 번호를 따라간다.
- **자정 넘김** — 앱을 켜 둔 채 자정이 지나면 2·3번 탭 날짜·매출 달력 선택·첫 순번을 새 날짜로 맞춘다(1분마다 + 화면 돌아올 때).
- **정리** — 쓰지 않게 된 v6 close 저장/복구 코드(`doCloseSave`·`doCloseWipe`·`doCloseRestore`·`askCloseSave`·`askCloseWipe`·`paintCloseActs` 등) 제거, 중복 input 리스너 정리, `newId` 에 순번을 붙여 같은 밀리초 생성 겹침 방지.
- `sw.js` 캐시 **`seori-sales-v17`** (v14 아이콘 `?v=14` ASSETS 그대로) · `hub.html` 한·태·영 I18N 누락 0.
- 테스트: `tests/test_v17.py` (**238개**, `?mock=1` — v17 매출 복구·번호 무결성 신규 + v16/v15/v13/v12/v11 전 회귀 · 390/320) · `tests/test_v17_live_readonly.py` (배포 주소 읽기 전용 — md5 · v17 마커 · ↩️ 복구 상자 · 운영 데이터 앞뒤 지문 동일 · 390 스크린샷).

## v16 에서 바뀐 것 (2026-12-19) — 2번 탭 개인정산서 상품 번호 골드 테두리 칩(B안 · #25993)

지원님 컨펌 **#25993** — 시안 `work/_seori_stmt_no_preview/index_soft.html`(B안)을 `index.html` 에 그대로 반영. **v15 매출 탭·v14 👑 골드 아이콘(`?v=14`)·v13 📷+❌/콜라주·v11/v12 안전장치는 100% 그대로.**

- **`.ln-no` 상품 번호 칩** — 연한 아이보리 배경 `#FFF6DF` + `2px solid #D9A84E` 골드 테두리 + 진갈색 `#3A2A12` 글씨 · `border-radius:12px` · `min-width:66px; height:44px; padding:0 12px 0 13px` · 그림자 없음
  - 숫자 `25px 900` (`<b>`) + `번` `18px 900` (`<i>`, 기울임 리셋 · `margin-left:2px`) · 마크업은 `<span class="ln-no"><b>숫자</b><i>번</i></span>`
- **`.ln-amt` 금액** — `20px` → **`22px 900`** (`var(--ink)` · `letter-spacing:-.01em`) · 고객 이름 `23px 900` · `1건`/`2건` 알약은 그대로
- **줄 여백** — `.lines li` `padding:9px 2px` · `gap:10px` (기존 6px·8px) · 점선 구분선 그대로
- **340px 이하(320px 폰)** — 칩 `min-width:58px; height:40px; padding:0 10px 0 11px; border-radius:11px` · 숫자 `21px` · `번` `15px` · 금액 `20px` · 줄 `padding:8px 2px; gap:8px`
- **복사 문구 그대로** — `statementText()` 의 `· 1번  10,000원` (두 칸 띄어쓰기) 안 바뀜
- `sw.js` 캐시 **`seori-sales-v16`** (v14 아이콘 `?v=14` ASSETS 그대로)
- 테스트: `tests/test_v16.py` (**193개**, `?mock=1` — v16 스타일 검사 + v15/v13/v12/v11 회귀 + 390/320 넘침·잘림 0) · `tests/test_v16_live_readonly.py` (배포 주소 읽기 전용 — md5 · v16 마커 · 골드 칩 스타일 · 운영 데이터 불변 · 390 스크린샷)

## v15 에서 바뀐 것 (2026-12-18) — 📊 매출 탭 개편: 오늘 매출 상단 고정 · 큰 달력 · 기간 · 주별/월 매출

지원님 컨펌 **#25744** — 드림 정산 매출 시안(`work/_dream_sales_preview/`)과 같은 디자인·구조로 서리놀이터(단일 매장)용. **1·2·3번 탭의 v13 기능/안전장치와 v14 👑 골드 아이콘(`?v=14`)은 100% 그대로.**

### 매출 탭 구성 (위 → 아래 4덩어리 · 셀러 선택기·수수료 계산기 없음)
1. **오늘(당일) 매출 — 맨 위 `position:sticky` 고정 (`#todayCard`)**
   - `오늘 매출 12/18 (금)` + 큰 금액(`34px`) + `10건 · 1회 · 손님 6명`
   - 금액·건수·회수·손님은 **라이브 입력 내역(`entries`) + 저장된 마감(`dayclose` 회차의 살아 있는 것)** 을 그 날 기준으로 합산한다.
     회수 = 라이브 입력(내역이 있으면 1회) + 겹치지 않는 마감 저장 회차.
   - **이중 집계 방지** — 그 날 입력 내역과 **같은 판매(품목 `ts` 서명)** 를 담은 마감 회차는 이미 센 판매로 보고 금액·건수·회수에 두 번 더하지 않는다 (마감 저장 뒤 입력 내역이 그대로 남아 있는 날: `1,282,000원 · 84건 · 2회` → `641,000원 · 42건 · 1회`). 저장 내역 목록에는 그 회차가 그대로 보이고 `🗑️`·`↩️ 복구` 도 그대로 동작한다.
2. **큰 달력 (`#calCard` · 월~일 · `◀`/`▶` 전달·다음달)**
   - 날짜 칸마다 그 날 매출을 **만 단위**로 표시(`8.3만` · `2.5만` · 0원이면 빈칸, 1천만 이상은 정수 만 · 1억 이상은 억).
   - 오늘은 연초록 알약(`.today`), 선택한 날은 진초록(`.sel`), 기간은 초록 음영(`.inrange`). 힌트: `날짜를 누르면 정산표 · 날짜 두 번 누르면 기간 매출`.
   - 첫 화면은 **오늘이 선택된 상태** — 첫 클릭은 그 날 하루, 다른 날을 한 번 더 누르면 기간(먼저 누른 날이 시작일), 기간 상태에서 아무 날이나 누르면 새 하루, `✕ 기간 해제`는 시작일 하루로, 달을 옮기면 선택 해제.
3. **선택한 날짜(또는 기간) 상세 (`#detailCard`)**
   - 하루: `12월 17일 (목)`(+오늘 태그) · 금액 · `3건 · 2회 · 손님 2명` → **📝 입력 내역(시간별)** 표(시간·번호·손님·금액 + 합계) → **💾 저장 내역(마감별 회차)**.
   - 저장 내역 줄(`.dcrow`): 체크박스 `전체 선택` · `선택 삭제 N` · `↩️ 복구 N`(v7 기능 그대로) · 회차 줄(시각 · 건수 · 금액 · ▾ 펼치면 품목 내역) · `🗑️` 삭제(`del=1`, ↩️ 복구로 되살림 · 달력 칸 금액도 즉시 바뀜).
   - 기간: `12월 1일 ~ 17일` + `기간` 태그 + `✕ 기간 해제` · 기간 합계 · `17일 · 5건 · 4회 · 손님 4명` · 일자별 내역(날짜 · 건수 · 금액) + 합계 줄.
4. **주별(월~일 1~5주차) · 월 매출 (`#wkCard`)**
   - `12월 매출` 큰 금액 + 주차별 줄(`1주차 12/1~12/6 75,000원` … 0원 주차는 `—`, 오늘이 든 주는 `이번 주` 배지).
   - 주차 줄을 누르면 **그 주가 기간 선택**된다(달력 음영 + 상세로 이동, 골드 강조). 1주차 = 그 달 첫 월~일 주(그 달에 속한 날만 합산).
- `sw.js` 캐시 `seori-sales-v15` (v14 아이콘 `?v=14` ASSETS 그대로) · `hub.html` 한·태·영 I18N 누락 0.
- 테스트: `tests/test_v15.py` (**184개**, `?mock=1` — v15 매출 검사 + 중복 방지 + v13 핵심 회귀 + 390/320) · `tests/test_v15_live_readonly.py` (배포 주소 읽기 전용 — md5 · v15 마커 · 아이콘 ?v=14 · 오늘 매출 GET 대조 · 운영 데이터 불변 · 390 스크린샷).
  v14 아이콘 검사 `tests/test_v14_live_readonly.py` 는 그대로 두었고, 캐시 이름 단언만 v15와 다르다.

## v14 에서 바뀐 것 (2026-12-18) — 앱 아이콘 교체 (A안: 에메랄드 + 24K 골드 왕관 영수증)

지원님이 아이콘 시안 중 **A안**(원본 `attachments/2026-12-18/seori_icon_a.png` · 1024×1024 · md5 `ee90ca4db05ac88d33233a18449a67aa`)을 최종 선택 · **기능·화면은 v13 그대로**.

- **`icon-512.png` · `icon-192.png` · `icon-180.png`(apple-touch-icon)** — 풀블리드 정사각형 그대로 축소(둥근 모서리를 굽지 않는다 — iOS/Android 홈 화면이 알아서 마스킹 · 투명 모서리 없음).
- **`icon-512-maskable.png`** — 배경은 풀블리드 유지, 원본 상하좌우 가장자리를 거울 반사(reflect) 여백으로 이어 붙여 약 **89%** 로 살짝 축소 → 왕관·영수증이 마스커블 안전원(지름 80% 원 · 반지름 204.8px) 안에 들어온다(내용 최대 반지름 **0.704** < 0.80).
- **캐시 버스터 `?v=14`** — `index.html` head 링크(manifest · apple-touch-icon · icon) · `manifest.webmanifest` `icons`·`shortcuts` · `sw.js` `ASSETS` · `hub.html` 서리놀이터 타일 `./icon-192.png?v=14`.
- **`sw.js` 캐시 `seori-sales-v14`** — 활성화 때 옛 `seori-sales-v13` 캐시 삭제 · `tools/make_icons.py` 는 원본 이미지에서 4종 아이콘을 다시 만든다(인자 없이 실행하면 `attachments/2026-12-18/seori_icon_a.png`).
- 테스트: `tests/test_v14_live_readonly.py` (배포 주소 읽기 전용 — index/sw/manifest/아이콘 4종 md5 · HTTP 200 · 192/180 실제 로드 · maskable 안전원 · 운영 데이터 불변 · 390 스크린샷). v13 기능 검사 `tests/test_v13.py` 는 그대로 두었고, 캐시 이름 단언 1건만 v14와 다르다.

## v13 에서 바뀐 것 (2026-12-18) — 1번 탭 줄별 📷 → 정산서 사진 자동 등록 · 여러 장 → 🖼️ 한 장으로 합치기(콜라주) · 💾 저장 / 📤 공유

지원님 최종 승인 **#25426** (시안 `work/_seori_v13_preview/`) + 추가 지시 **#25382 · #25397**.

### ① 1번 탭 — 관리 칸 `📷` + `❌` 나란히 · 줄 📷 → 그 손님 2번 탭 정산서에 자동 등록 (#25359 · #25213)
- `오늘 등록 내역` 표의 관리 칸을 넓혔다(390 **74px** / 320 **62px**). 줄마다 왼쪽 **📷**, 오른쪽 **❌**.
  - 사진 없는 줄: 연초록 📷 버튼 · 사진이 찍힌 손님 줄: **초록 그라디언트 배지 `📷N`**(흰 카메라 + 흰 숫자 — 그 손님 정산서에 붙은 사진 장수)
  - ❌ 삭제는 v12 그대로(연코랄 · `42번을 지울까요? 취소/지우기`).
- 힌트 줄: `👆 칸을 누르면 수정 · 📷 누르면 그 손님 정산서 사진`
- 줄 📷 → 숨은 `#rowCamIn`(`accept=image/*` · `capture=environment` · `multiple` — 폰 카메라 바로 열림 · 앨범 여러 장 가능)
  → 찍은 사진이 **그 손님(틱톡·카톡 기준 `groupEntries`)** 의 2번 탭 정산서 사진 목록에 자동 등록.
  - 사진에 그 줄의 상품 번호(`entryNo`)를 기록하고 **상품 번호 오름차순**으로 정렬(`phSort` — 같은 번호는 찍은 순서, 번호 없는 사진은 뒤에).
  - 사진을 붙이면 그 손님 카드가 펼쳐지고, 1번 탭 배지(`📷N`)·2번 탭 사진 장수·썸네일이 함께 바뀐다.
  - **안 찍은 상품은 생략** — 찍힌 사진만 정산서 사진 목록·합본에 들어간다. 사진 없는 손님은 기존처럼 정산서 텍스트만 `📋 복사`·`📤 공유`.

### ② 2번 탭 — 사진 2장 이상이면 `🖼️ 한 장으로 합치기` → Canvas 2열 격자 콜라주 1장 (#25371)
- 사진이 **2장 이상**인 고객 카드(펼친 사진 영역 썸네일 아래)에 골드 소프트 버튼 **`🖼️ 한 장으로 합치기` + `N장 → 1장`** 알약. 사진 0·1장 카드엔 없다.
- 누르면 Canvas 로 **폭 1080px** 콜라주 1장 합성(`buildCollage`):
  - 상단 초록 띠(148px): 왼쪽 `{고객명} · {N}건` + `{M}월 {D}일 · 서리놀이터 정산서` · 오른쪽 `사진 N장` 알약
  - **2열 격자**(바깥 여백 24 · 컷 사이 14 · 정사각 509×509 · 둥근 모서리 22): 사진은 `object-fit: cover` 가운데 크롭
  - 각 컷 좌상단 배지: 그 사진에 상품 번호(`entryNo`)가 있으면 **`#18`**, 없으면 **`1..N`** (2번 탭에서 직접 붙인 사진·번호 없는 사진)
  - **홀수 컷이면 마지막 컷이 가로 전체 폭**(1032×295) — 4컷 **1080×1268** · 5컷 **1080×1577** · 3컷 **1080×1054** · 2컷 **1080×745**
  - 하단(64px): 왼쪽 `서리놀이터 정산서 · 사진 N컷` · 오른쪽 **`최종 입금액 {금액}원`**
- 결과 카드(`.colres`): `✅ 한 장으로 합쳤어요` · `N컷 · 1080×H` + 합본 미리보기 + **`💾 저장`**(PNG 1장 다운로드 `정산서_{손님}_합본.png`) | **`📤 공유`**(`navigator.share({ files:[합본 1장 PNG], text: 정산서 글 })` — 파일 공유 미지원 기기는 글만 공유/복사 폴백) + 안내 줄.
- 원래 `📋 복사` | `📤 공유 (N장)`(원본 사진 따로 보내기) 줄은 그대로 — 합본은 위 `📤 공유`.
- **사진을 더하거나 빼면 합본은 자동으로 무효화**되어 다시 `N장 → 1장` 버튼이 나온다(`colInvalidate` + 사진 id 서명 검사).
- 사진은 v12 그대로 이번 화면(세션) 메모리(`PHOTOS`)에만 유지 — 새로고침하면 비워진다.

### ③ 검증 & 배포
- `sw.js` 캐시 `seori-sales-v13` · `hub.html` 한·태·영 I18N 누락 0 · v11/v12 안전장치(entries 삭제 가드 · 동기화 가드 · 확인 창 0.45초 잠금 · 단골 `✕` · `💾 저장`/`초기화`/`↩️ 복구`) 그대로.
- 테스트: `tests/test_v13.py` (**141개**, `?mock=1` — v12 핵심 회귀 포함) · `tests/test_v13_live_readonly.py` (배포 주소 읽기 전용 · md5 · 운영 데이터 불변 · 390 스크린샷).

## v12 에서 바뀐 것 (2026-12-18) — 단골 칩 ✕ · 💾 저장 / 초기화 / ↩️ 복구 · 사진 접었다 펴기 + 공유 · 고객분류표 오늘 정산만

지원님 최종 승인 **#25186** (시안 `work/_seori_v12_preview/`) + 추가 요청 **#25234**(사진 영역 접었다 펴기) · **#25253**(고객분류표 오늘 정산서만).

### ① 1번 탭 — 단골 칩 하나씩 `✕` 삭제 · 단골 제목줄 `비우기` (#25073)
- 각 단골 칩(`.chipw`) 오른쪽 안쪽에 작은 `✕`(`.chipx`, 17×17) — 누르면 **그 단골 하나만** 칩에서 사라진다.
  판매 내역(`entries`)·개인정산서·카톡 기억(`addrdb`)은 그대로 (v11 `doRegDelete` / 숨김 `reghidden` 그대로 · 토스트 `스텔라 단골에서 지웠어요 · 판매 내역·카톡 기억은 그대로`).
- 단골 제목 줄의 `초기화` 는 화면의 `초기화` 와 헷갈리지 않게 **`비우기`** 로 바꿨다(동작 그대로: 단골만 비우고 판매 내역·카톡 기억은 유지).
- `fitChips()` 는 `.chipw` 래퍼 때문에 화면 좌표(`getBoundingClientRect().top`)로 줄 수를 잰다 — 390px 3+3 두 줄, 320px 2+2+2 세 줄.

### ② 1번 탭 — `💾 저장` · `초기화` · `↩️ 복구` 3버튼 (#25097 · #25102)
판매 입력 제목 바로 아래 한 줄 3버튼. v11 의 `💾 저장·초기화` minibar 와 altbar(`저장 후 초기화`·`그냥 초기화`), 오늘 등록 내역 제목 줄의 중복 `초기화`·`복구` 는 3버튼으로 통합해 없앴다.

| 버튼 | 생김새 | 뜻 / 동작 |
|---|---|---|
| **`💾 저장`** (`#btnTodaySave`) | 초록 그라디언트 · 흰 글자 | **안 지운다.** 지금 오늘 내역을 스냅샷(`seori.dayclose.v1.last`, `saved:true · v12:true`)으로 백업 + 가능하면 Firestore `config/dayclose` 에도 백업(`closePush`). 토스트 `💾 저장했어요 · 10건 · 83,000원` · 아래 줄 `최근 저장 HH:MM · N건 · 금액 · ↩️ 복구로 되돌려요` |
| **`초기화`** (`#btnTodayReset`) | 연코랄 | 안전 확인 창(`확인 — 초기화`, **0.45초 잠김**)을 거쳐 오늘 등록 내역을 비우고 **다음 순번 1번부터** 다시 시작. 비우기 직전 상태는 `seori.entry.bak.v1.last` 에 자동 백업 |
| **`↩️ 복구`** (`#btnTodayRestore`) | 연초록 (되돌릴 게 없으면 회색 비활성) | **되돌리기** — 직전 초기화 백업(BAK)이 있으면 그 시점으로, 없으면 저장해 둔 스냅샷 시점으로 오늘 내역을 **대체**한다(같은 줄을 덧붙이지 않아 중복 없음) |

- `dcLoad()` 는 `v12:true` 스냅샷을 매출 회차로 옮기지 않는다 — `💾 저장` 은 매출 탭에 쌓이지 않고, 매출 탭의 예전 마감 기록·삭제/복구는 그대로 동작한다.
- v11 안전장치는 그대로: `openConfirm` 0.45초 잠금 · `removeLocal('entries', id, allowEntryDel)` 가드 · `cloudDelete('entries')` 8초 가드 · 서버 entries 통째 빈 스냅샷 무시 · 부분 삭제 3초 유예.

### ③ 2번 탭 — 접었다 펴는 사진 영역 + `📋 복사` \| `📤 공유 (N장)` (#25127 · #25139 · #25234)
- 각 고객 정산서 카드 안(최종 입금액 아래)에 점선 박스 **`📷 사진 추가`** — **기본은 접힘**.
  - 접힌 줄: `📷 사진 추가` (사진 있으면 `📷 사진 3장`) + `▾` 작은 토글. 누르면 펴지고 다시 누르면 접힌다(카드가 길어지지 않게 최소화 — #25234).
  - 편 몸통: **`📸 연속 찍기`**(`<input type=file accept="image/*" capture="environment" multiple>`) · **`🖼️ 여러 장 올리기`**(`accept="image/*" multiple`) · 썸네일 가로 목록(72×72 · 각 우상단 22×22 `✕` 빼기 · 끝에 `＋ 추가` 타일).
  - 사진을 붙이면 그 카드가 펴지며 썸네일이 보인다 · 빼면 장수·버튼 라벨이 바로 바뀐다.
  - 사진 목록은 화면(세션) 동안만 메모리(`PHOTOS`)에 유지된다 — 새로고침하면 비워진다(저장·동기화 방식은 아직 정하지 않음).
- 카드 하단 전송 줄: **`📋 복사`** (정산서 글만 클립보드로 · 잠깐 `✅ 복사됨`) \| **`📤 공유 (3장)`** (사진이 있을 때만 장수 표시).
  - `navigator.share({ files, text })` 로 정산서 글 + 사진(`정산서_스텔라_1.png` …)을 한 번에 공유. 사진이 없으면 글만 공유.
  - `canShare({files})` 가 false 인 기기에서는 **글만 공유** 시도, `navigator.share` 자체가 없는 기기에서는 **정산서 글만 자동 복사** 후 `이 기기에서는 공유가 안 돼서 정산서 글만 복사했어요` 안내.
  - `손님별 정산서` 안내 문구 `사진 붙여 복사·공유`.

### ④ 3번 탭 — 고객분류표는 오늘 정산서 손님만 (#25253)
- `renderCustomers()` 가 `state.entries` 전체가 아니라 **정산 대상 날짜**(`custDate()` = 2번 탭 날짜 `#stmtDate` · 기본 오늘)의 판매 내역만 묶는다. 과거 날짜에 남은 테스트 자료·지난 손님이 고객분류표에 섞이지 않는다.
- 제목 옆 작은 날짜 알약(`#custDateLab`): `오늘 정산` / `12월 17일 정산`. 2번 탭에서 날짜를 바꾸거나 `오늘` 을 누르면 고객분류표도 그 날짜 손님으로 맞춘다.
- 판매 내역(`entries`) · 다른 날짜의 2번 탭 정산서 · 1번 탭 단골 칩(판매 이력 기반)은 그대로이며, 지운 기록은 없다.
  고객 주소록의 `카드 연결됨` 표시도 지금 고객분류표 날짜 기준으로 맞춘다.
- 테스트: `tests/test_v12.py` (**94개**, `?mock=1`) · `tests/test_v12_live_readonly.py` (배포 주소 읽기 전용 · md5 · 운영 데이터 불변 · 390 스크린샷).

> v12 는 1번 탭 버튼·2번 탭 사진·3번 탭 고객분류표 기준이 바뀌어, 이전 버전 전용 검사(`test_v11.py` 의 캐시명 v11·3버튼 문구·확인 창 문구·minibar 흐름 등)는 대체되었다. v11 안전장치·인라인 수정·택배비·번호 정리·고객 카드 보관/삭제/복구 회귀는 `test_v12.py` 안에 포함해 검사한다.

## v11 에서 바뀐 것 (2026-12-18) — 통합 개편 + 초기화 안전장치

승인 **#24850 · #24860** (시안 `work/_seori_tab3_slim_preview/` 그대로) + 긴급 안전 지시 **#24884 · #24949**.

### ① 1번 탭 — 오늘 등록 내역 인라인 수정 · 6자리 가격
- 표 위 안내: `👆 칸을 누르면 그 자리에서 바로 고쳐요 · Enter 로 저장`
- **번호 · 틱톡 · 카톡 · 가격 네 칸 모두** 누르면 그 칸이 초록 테두리 입력칸으로 바뀜(글자 전체 선택).
  - 행 아래 편집 바 `✏️ 25번 가격 고치는 중 [취소][저장]` · **저장**: `저장` · `Enter` · 다른 칸 탭 · `Tab` / **취소**: `취소` · `Esc`
  - 저장하면 오늘 합계·개인정산서·고객분류표에 바로 반영. 카톡 칸은 기존 `applyKakao`(같은 틱톡 고객 전체) · 겹치면 기존 양자택일 시트.
  - 관리 칸은 `✕` 삭제만(✏️ 버튼 제거).
- `--tbl-cols` 를 `34px minmax(0,1fr) minmax(0,0.9fr) 84px 42px` 로 (320px 은 `26px … 72px 36px`) — `120,000` · `135,000` 6자리 가격이 390/320 모두 말줄임 없이 보인다.
- **🔢 번호 정렬 · 번호 정리 (#25000)** — 표는 항상 **번호(no) 내림차순**으로 자동 정렬(중간에 빠진 번호를 나중에 넣어도 제자리에 들어간다 · 번호를 고치면 바로 그 자리로 이동).
  제목 줄 옆 작은 `🔢 번호 정리` 버튼(좁은 화면에선 `🔢 정리`) → 안전 확인 창 `번호를 1부터 차례대로 다시 매길까요?` → 확인하면 지금 번호 순서대로 **1~N** 으로 다시 매긴다(다음 순번도 N+1 로).

### ② 2번 탭 — 입금 안내 문구 큰 통합 1칸 · 택배비 자동
- `은행 / 계좌번호 / 예금주 / 안내문구` 4칸 폼을 없애고 **큰 textarea 1칸(`#acctText`)** 으로 통합.
  - 기존 값은 읽을 때 자연스럽게 합쳐 기본값으로 이양 (`토스 1001-…` / `예금주 …` / 빈 줄 / 안내문구). 저장된 문구 **전체가 그대로** 정산서 복사 끝에 붙는다 (🏦·※ 장식 없음).
  - 클라우드 `shops/seori/config/shopinfo` 는 `text` 필드로 저장(옛 4칸 문서도 그대로 읽힌다).
- **택배비 자동**: 상품 금액 합계 **50,000원 미만 → `+ 택배비 4,000원`**, **50,000원 이상 → `무료배송 (0원)`** (경계값 50,000원은 무료).
  - 손님 카드: `상품 합계` · `📦 택배비` · `최종 입금액` · 복사 문구에도 `상품 합계 …` / `+ 택배비 4,000원` 또는 `무료배송 (0원)` / `최종 입금액 …`.
  - 합계 카드: `상품 합계`(순수 상품) + `📦 택배비 포함 입금 합계`(#stmtFinal). 매출 탭은 순수 상품 금액 그대로.

### ③ 3번 탭 — 슬림 카드 · 큰 산 상품 · 주소록 1칸 · 💾 보관함
- **주소 입력 폼 완전 제거** — 카드는 체크박스·이름·주소 배지(`✓ 주소 연결됨` / `주소록 미등록`) · `💾 보관` · `🗑️ 삭제` · 틱톡·카톡 칩(`✏️ 카톡 수정/등록`) · 총 구매·총 금액 · **큼직한 산 상품 알약(`#11 (5,000)` · 번호 16px)** · 연결된 경우만 `📮 받는분 · 연락처 · 도로명주소` 한 줄 요약(누르면 그 고객 주소록이 열림).
- **📒 고객 주소록 큰 1칸(`#abText`)** — `이름 · 전화번호 · 우편번호 · 주소` 를 한 줄(또는 여러 줄·탭)로 붙여넣으면 자동 파싱 저장. 저장하면 같은 이름(틱톡·카톡·별칭) 고객 카드에 **자동 연결**. 저장된 목록에서 줄을 누르면 개별 수정(`💾 수정 저장`).
- **옛 `addrs` 주소 → `addrdb` 자동 병합** (`migrateAddrToDB`, `cleared` 는 옮기지 않음). 이제 주소의 원천은 `addrdb` 하나 — CJ 송장(`cjSelCount`·`cjRowsNow`)도 `addrdb` 주소를 쓴다.
- **💾 보관함** — 카드 `💾 보관` / `🗑️ 선택 보관` → `shops/seori/archives` + `seori.archives.v1.<id>` 로 동기화. 목록에서 빠지고 `📂 보관함` 시트의 `꺼내기` 로 돌아온다(보관은 새 판매가 와도 유지).
- **🗑️ 삭제 · ↩️ 복구** — v10 `hiddenCards` 그대로. 하단 바 1줄 `전체 선택 | 📥 CJ 송장 엑셀 (N건)`, 2줄 `💾 선택 보관 · 🗑️ 선택 삭제 · ↩️ 복구 · 📂 보관함`.

### ④ 초기화 안전장치 (#24884 · #24949) — 정산서가 저절로 비워지지 않는다
- **안전 확인 창(`#confirmSheet`)** — `오늘 등록 내역 초기화` · `💾 저장 후 초기화` · `🗑️ 그냥 초기화` 는 모두 이 창을 띄우고,
  `확인` 버튼은 창을 연 직후 **0.45초 잠김**(여는 손가락이 바로 한 번 더 닿아도 지워지지 않음). `취소`/바깥/`Esc` 로 닫으면 그대로.
- **entries 삭제 가드** — `removeLocal('entries', id, allowEntryDel)` 는 화면의 확인 버튼 처리(초기화·저장 후 초기화·그냥 초기화·한 줄 지우기)만 `true` 를 넘긴다.
  `cloudDelete('entries')` 도 그 직후 8초 안에만 허용. 동기화·그리기·이동 코드에서는 서버 entries 가 지워지지 않는다.
- **동기화 안전장치** — 서버 `entries` 가 통째로 비어 보이는 스냅샷은 이 기기의 entries 를 지우지 않는다. 다른 기기의 부분 삭제는 3초 유예 뒤에만 반영되고, 그 사이 서버가 비면 취소된다. 빈 새 기기는 서버를 지우지도 다시 채우지도 않는다.
  (그래서 다른 폰에서 초기화해도 이 폰은 스스로 확인할 때까지 entries 를 지킨다.)
- 테스트: `tests/test_v11.py` (154개) · `tests/test_cloud_v11.py` (25개, `shops/seori-test` 만) · `tests/test_v11_live_readonly.py`.

> v11 은 UI 개편으로 이전 버전 전용 검사 중 일부가 대체되었다: `test_v4_table`(✏️ 버튼) · `test_v5`(4칸 계좌 폼) · `test_v9_addr_del`·`test_v10_card_del`(카드 주소 입력·배너) · `test_v6`/`test_v7`(확인 창 단계 추가) · `test_v2`/`test_local`(주소 입력 폼). 회귀는 `test_v11.py` ⑤·⑥ 이 대신한다.

## v10 에서 바뀐 것 (2026-12-18)

3번 탭 고객분류표의 **고객 카드 삭제 · 복구** — 테스트 카드나 지금은 안 볼 고객 카드를 치울 때.
(시안 `work/_seori_cust_del_preview/` 그대로 · 지원님 컨펌 #24683)

- **카드 상단 `🗑️ 카드 삭제`** (`data-act="del-card"`) — 카드 제목 줄 오른쪽 작은 코랄 알약.
  - 누르면 그 고객 카드가 고객분류표에서 즉시 숨겨진다. **판매 내역(`entries`)·매출 합계·공용 주소록(`addrDB`)은 그대로**라
    정산서·매출 탭은 달라지지 않는다.
  - 숨김 상태는 `seori.hiddenCards.v1.<문서id>` + Firestore `shops/seori/hiddenCards/{id}` 로 저장되어
    **새로고침·다른 폰에서도 유지**된다 (`{t, k, name, ids[], at}` — 숨긴 순간 그 카드의 판매 id 목록을 기억).
  - **숨긴 뒤 같은 고객으로 새 판매가 들어오면** 그 카드는 다시 보이고 숨김 기록은 자동으로 지워진다.
- **복구 배너** `#custDelUndo` — 목록 맨 위 `방금 지운 고객: {이름}` (여러 명이면 `{이름} 외 N명`) + `↩️ 복구`.
  누르면 지워 둔 카드를 한 번에 되살린다 (테스트 카드 삭제 직후 토스트 `{이름} 고객 카드를 지웠어요 · ↩️ 복구로 되돌릴 수 있어요`).
- **하단 일괄 바** — 카드 / 주소를 2·3줄로 분리
  - 1줄(그대로): `전체 선택` · `📥 CJ 송장 엑셀 (N건)` — `전체 선택` 이 **주소 글자가 없는 고객 카드까지** 체크한다.
    단 CJ 송장 엑셀은 기존처럼 받는분·연락처·주소가 다 찬 완성 주소만 센다.
  - 2줄: **`🗑️ 선택 카드 삭제 (N명)`** (`#cjSelDel`) | **`↩️ 카드 복구 (N명)`** (`#cjCardUndo`, 지운 카드 전체 복구)
  - 3줄(보조): **`주소만 비우기 (N명)`** (`#cjAddrDel`) | **`↩️ 주소 복구`** (`#cjBatchUndo`) — v9 주소 삭제 기능을 작은 점선 알약으로 내림
  - 카드 안 주소 줄 버튼 라벨: `🗑️ 삭제` → **`주소 비우기`**, `↩️ 복구` 그대로.
- **동기화 수정 (재발 방지)** — 서버에서 지운 문서가 폰 `localStorage` 에 남아 다시 Firestore 로 올라가던 문제를 고쳤다.
  - `pushDoc` 은 올리는 중인 문서를 pending 으로 표시하고, 서버 스냅샷(`!fromCache`)에 없는 로컬 문서는
    pending/tomb 이 아니면 로컬에서 삭제한다(예전에는 앱을 새로 연 폰에 `CL.synced` 가 비어 있어 이 삭제를 건너뛰고 다시 업로드했다).
  - `applyRemote` ③ 은 **pending 인 로컬 문서만** 올린다. `saveLocal` 은 같은 문서 id 를 다시 저장할 때 예전 tomb/삭제 대기를 풀어 준다.

## v9 에서 바뀐 것 (2026-12-18)

3번 탭 고객 카드의 **주소 삭제 · 복구** — 주소가 잘못 들어왔거나 오늘 출고에서 빼려고 편집할 때.

- **개별 `🗑️ 삭제` · `↩️ 복구`** — `📮 주소 등록` 제목 줄 오른쪽의 작은 알약 버튼.
  - 주소가 있으면 `🗑️ 삭제` 활성, 방금 지운 이력이 있으면 `↩️ 복구` 초록 활성.
  - `🗑️ 삭제` 는 그 고객의 **오늘 카드 주소(`state.addrs`)만** 비운다. 받는분·연락처·주소가 비고 `주소 필요` 로 바뀐다.
  - 지운 카드에는 `addrs` 문서에 `cleared:true` 를 남겨 **새로고침 · 다른 폰 동기화 뒤에도** 📒 공용 주소록(`addrDB`)에서
    같은 이름의 주소를 자동으로 다시 채우지 않는다. `💾 주소 저장` · `✅ 확인` · `↩️ 복구` 를 하면 `cleared` 가 풀린다.
  - 방금 지운 값은 이 기기(`seori.addru.v1`)에 스냅샷으로 남아 새로고침 뒤에도 `↩️ 복구` 로 원래대로(✅ 확인됨 태그 포함) 되살린다.
  - 판매 내역 · 단골 · 공용 주소록(`addrdb`)의 주소와 카톡 기억(`kakao`)은 건드리지 않는다.
- **선택 일괄 주소 삭제 · 복구** — 하단 CJ 바 두 번째 줄의 `🗑️ 선택 주소 삭제 (N명)` · `↩️ 주소 복구 (N명)`.
  - 체크박스 `전체 선택` 은 받는분·연락처·주소 중 **하나라도 값이 있는 고객**을 모두 체크한다.
  - `🗑️ 선택 주소 삭제` 는 체크한 고객들의 주소를 배치 스냅샷(`seori.addru.batch.v1`)에 넣고 한 번에 비운다.
    바로 뒤 `↩️ 주소 복구` 한 번으로 그 묶음을 전부 원래대로 되살린다 (새로고침 뒤에도 유지).
  - `📥 CJ 송장 엑셀` 은 그대로 **받는분·연락처·주소가 다 찬 완성 주소만** 내보낸다. 덜 찬 고객이 체크돼 있으면 건수에서 빼고
    내려받은 뒤 `주소 덜 찬 N명은 빼고` 라고 안내한다.
- 입력칸에 글자를 치면 `🗑️ 삭제` 가 활성화되고 세 칸이 다 비면 다시 잠긴다.

## v8 에서 바뀐 것 (2026-12-17)

단골 섹션 정리 — **판매 내역에서 자동으로 온 단골만 있을 때 `초기화` 가 먹통이던 버그**를 고쳤다.

- **`복구` 버튼 삭제** — 단골 제목 줄은 `＋ 단골 추가 · ✏️ 수정 · 초기화 · ⌃` 네 개만.
- **`초기화` 가 화면에 뜬 단골 칩 기준으로 살아난다** — `state.regulars` 가 0이어도, 판매 내역에서 온
  단골이 칩으로 떠 있으면 눌린다. 누르면 단골 칩이 **0개로 깔끔하게** 비워진다.
- **카톡 기억 보존** — 지우기 전에 단골들의 `틱톡 ↔ 카톡` 짝을 📒 주소록(`addrdb`)에 먼저 남긴다.
  그래서 단골에서 지워도 틱톡 칸에 닉네임을 치면 카톡이 그대로 자동완성된다.
- **판매 내역은 절대 안 지운다** — `entries`(오늘 내역·개인정산서·매출 기록)는 그대로다.
- **슬롯별 삭제** — `✏️ 수정` 안에서 줄마다 `🗑️` 로 단골 한 명만 지울 수 있다 (기억·판매 내역은 그대로).
- **숨김 기억(`seori.regular.hidden.v1`)** — 지운 단골은 틱톡↔카톡 이름 짝으로 숨김 목록에 남아
  판매 내역에서 다시 튀어나오지 않는다. 그 손님을 다시 `＋ 단골 추가` 하거나 그 손님으로 판매를 `＋ 등록` 하면
  숨김이 풀려 다시 단골로 뜬다. 사장님·직원 폰이 같이 보도록 `config/reghidden` 한 문서로도 올린다.
- 같은 사람의 `addrdb` 줄이 **이름+카톡만 기억하는 줄**(주소·전화 없음)이면 주소 찾기·주소 확인·주소록 명수에서
  빼고 본다. 나중에 그 이름으로 주소를 넣으면 바로 진짜 고객 줄이 된다.

## v2 에서 새로 들어간 것

- **1번 탭 한 줄 입력** — `순번 · 틱톡 · 카톡(선택) · 가격` 네 칸을 한 줄로. 카톡은 비워도 등록된다.
- **천원 단위 자동** — 가격에 `5` 만 치고 나오면 `5,000` (1,000 이상은 그대로). 등록할 때도 적용.
- **3번 탭 산 상품 번호** — 카드마다 `#3 (10,000) #6 (5,000)` 처럼 번호·금액. 8개 넘으면 `＋N개`.
- **📒 기존 고객 주소 넣기** — 3번 탭 검색창 아래 버튼. 붙여넣기(탭·쉼표)와 CSV·엑셀(`.csv .tsv .txt .xlsx`)을 읽어
  `새로 넣기 / 바뀜·갱신 / 그대로` 로 미리 보여주고 한 번에 넣는다.
- **주소 자동 입력 · 확인** — 주문이 들어오면 이름으로 주소록에서 찾아 고객 카드 주소를 채운다.
  주소가 바뀌었으면 `⚠️ 주소 변경 · 확인 필요`, 새로 채웠으면 `⚠️ 새 주소 · 확인 필요`,
  직원이 `✅ 확인` 을 누르면 그 값이 주소록의 기준값이 되고 `✅ 확인됨` 으로 바뀐다.
  3번 탭 제목 옆 `⚠️ 확인 필요 N` 으로 몇 건 남았는지 보인다.

단골 칩은 **판매에 나온 손님이 자동으로** 들어가고 **많이 산 순**으로 정렬된다.

## 저장 방식

1. **이 기기 먼저** — `localStorage` 에 즉시 저장(`seori.entry.v1.*`, `seori.regular.v1.*`, `seori.addr.v1.*`, `seori.addrdb.v1.*`).
   인터넷이 끊겨도 입력이 날아가지 않고, 다시 연결되면 밀린 것이 자동으로 올라간다(`seori.pending.v1`).
2. **클라우드 실시간** — Firebase Firestore(프로젝트 `dream-karrot-shop`)의 **`shops/seori/...`** 만 쓴다.

| 문서 | 내용 |
|---|---|
| `shops/seori/entries/{id}` | 판매 내역 (no · date · tiktok · kakao · price · ts · updatedAt) |
| `shops/seori/regulars/{id}` | 직접 추가한 단골 |
| `shops/seori/addrs/{id}` | 고객 카드 주소 (alias · name · phone · addr · confirmed · src · cleared) — v9 `cleared` = 오늘 카드 주소만 지움(공용 주소록 자동 채움 차단) |
| `shops/seori/addrdb/{id}` | **📒 기존 고객 주소록** (name · phone · addr · kakao · ts) — 사장님·직원 폰이 실시간으로 같이 본다 |
| `shops/seori/config/auth` | `pinHash` = SHA-256(`seori:` + 비밀번호) |
| `shops/seori/config/dayclose` | 마감 매출 — `recs`(문서 id → 회차: date · at · total · count · items[] · del) + `listUpdatedAt` (v7) |
| `shops/seori/config/reghidden` | 단골 숨김 — `keys`(맵: 틱톡↔카톡 짝) + `hiddenUpdatedAt` (v8) |
| `shops/seori/hiddenCards/{id}` | 고객 카드 숨김 — `t · k · name · ids[] · at` (v10) — 새로고침·다른 폰에서도 같은 카드가 숨겨진다 |
| `shops/seori/archives/{id}` | 💾 보관함 (v11) — `t · k · name · ids[] · at` — 새로고침·다른 폰에서도 같이 보관·꺼내기 |
| `shops/seori/config/prices` · `config/shopinfo` | 자주 쓰는 가격 6개 · 입금 안내 문구 (`text` 1칸, v11 — 옛 `bank/acct/owner/notice` 도 읽음) |

주소록은 **한 사람 = 한 문서**다. 문서 id 는 이름(이름이 없으면 전화번호)에서 만든 고정값이라
어느 폰에서 넣어도 같은 사람은 한 줄로 모인다. 이 기기에는 `seori.addrdb.v1.<문서 id>` 로 먼저 저장하고
(인터넷이 끊겨도 남는다) 같은 문서를 Firestore 로 올린다. 예전 버전이 `seori.addrdb.v1` 한 덩어리로
쌓아 둔 주소는 처음 열 때 사람별 문서로 옮기고, 원본은 `seori.addrdb.legacy.v1` 에 남겨 둔다.

> `shops/dream-sales` · `shops/dream-delivery` · `shops/dream-naesu` 등 **기존 매장 데이터는 읽지도 쓰지도 않는다.**
> 매장 허브(`dream-sales/live.html`, `hub.html`)와도 연결되어 있지 않은 별도 앱이다.

비밀번호를 바꾸면 `config/auth.pinHash` 가 갱신되어 **다른 기기에서도 새 비밀번호를 넣어야** 열린다.
(바꾼 기기는 그대로 열려 있다.)

## 파일

```
index.html              앱 전체 (화면 + 저장 + 실시간 동기화)
manifest.webmanifest    홈 화면 설치 정보
sw.js                   오프라인 캐시 (앱 껍데기만) — 지금 `seori-sales-v33`
tools/push_cs_items.py  ★ v25 — 미답변 CS 캡처를 `shops/{shop}/cs_items` 로 올리기 (아침 8시 스케줄·피클용 · JPEG 780px q72 dataURL · updateMask PATCH)
tests/test_v29_ui.py   ★ v29 로컬 검사 (?mock=1) — 2번 탭 인라인 편집·비슷한 이름·사진/AI 키 이동·1번 탭 과거 날짜·ui_state.salesDate 390/320 — 119개
tests/test_v29_live_readonly.py ★ v29 배포 주소 읽기 전용 검사 (md5 · v29 마커 · 운영 데이터 불변 · 쓰기 0 · 390/320 과거 날짜·2번 탭 스크린샷) — 30개
tests/test_v29_cloud_sync.py ★ v29 실제 Firestore 검사 (shops/seori-test29 폰 A·B·C — 인라인 편집 자동 저장·이름 합치기 사진/AI 키 이동·복구·과거 날짜 entries 서버 재수신) — 59개
tests/test_v27_ui.py   ★ v27 로컬 검사 (?mock=1) — 🔄 알약(실시간/끊김)·끊김 배너·오프라인/온라인·알약 탭 토스트 390/320 · v26 스모크 — 28개
tests/test_v27_cloud_sync.py ★ v27 실제 Firestore 검사 (shops/seori-test27 두 폰 A·B — 오프라인 복귀·죽은 구독 뒤 알약 탭 재연결·visibilitychange/pageshow 자동 재구독·부팅 실패 복구·SW 캐시) — 41개
tests/test_v27_live_readonly.py ★ v27 배포 주소 읽기 전용 검사 (md5 · v27 마커 · 운영 데이터 불변 · 390/320 실시간·끊김·연결 중 스크린샷)
tests/test_v26_ui.py   ★ v26 로컬 검사 (?mock=1) — 2번 탭 💬 카톡 인라인·후보 칩·저장 칩·Esc 복구·entries/regulars/addrdb 동시 저장·운영 failReason 형식·미니 달력 390/320 — 61개
tests/test_v26_cloud_sync.py ★ v26 실제 Firestore 검사 (shops/seori-test26 두 폰 A·B — 후보 칩·저장 실시간 동기화·AI 재발송) — 30개
tests/test_v26_live_readonly.py ★ v26 배포 주소 읽기 전용 검사 (md5 · v26 마커 · 운영 데이터 불변 · 390/320 스크린샷)
tests/test_v25_cs_board.py ★ v25 로컬 검사 (?mock=1 · seori.cs.mock.v1) — CS 확인 보드 390/320 · 보류/삭제/해결/되돌리기/전체 삭제 · 아줌마 전달용 · 확대 모달 · v24 회귀 — 57개
tests/test_v25_cloud_sync.py ★ v25 실제 Firestore 검사 (shops/seori-test 두 폰 A·B — cs_items 실시간 해결/보류/삭제/되돌리기/피클 수정·추가/전체 삭제/오프라인) — 45개
tests/test_v25_live_readonly.py ★ v25 배포 주소 읽기 전용 검사 (md5 · v25 마커 · 운영 데이터 불변 · 390/320 스크린샷)
tests/test_v24_photo_save_state.py ★ v24 로컬 검사 (?mock=1 · seori.aiq.mock.v1 · seori.aics.mock.v1) — 원클릭전송 시분초+650ms 전체 순차 저장 · ⬇️ 사진만 다운로드 · 3칸 레이아웃 390/320 · 콜라주 UI 0 · phOpen·stmtAiFilter·stmtSel·cjSel·스크롤 유지(원클릭/재진입/renderStatement/reload) — 49개
tests/test_v24_live_readonly.py ★ v24 배포 주소 읽기 전용 검사 (md5 · v24 마커 · 3칸 버튼 · 콜라주 UI 0 · 운영 데이터 불변 · 390/320 스크린샷)
tests/test_v23_ui.py     ★ v23 로컬 검사 (?mock=1 · 검사용 localStorage seori.aics.mock.v1 · seori.aiq.mock.v1) — 3번 탭 반 가르기·접힘·AI 카드·📋 복사 · AI CS 시트·공유 · 2번 탭 일괄·필터·재발송 · fallback · 390/320 — 81개
tests/test_v23_cloud_sync.py ★ v23 실제 Firestore 검사 (shops/seori-test 두 폰 — ai_cs_board/latest · ai_send_queue · 재발송 · 일괄 · sent 전파 · 필터 유지 · fallback)
tests/test_v23_live_readonly.py ★ v23 배포 주소 읽기 전용 검사 (md5 · v23 마커 · 운영 데이터 불변 · 390px 스크린샷 3장)
work/_seori_v23_preview/  v23 승인 시안 (preview_1~3 · patch_preview.py · README.md)
icon-192/512/180.png    아이콘 (v14 A안 · 512-maskable 포함 · 풀블리드 정사각형)
tools/make_icons.py     아이콘 다시 만들기 (v14 — 원본 이미지에서 4종 생성 · maskable 반사 여백)
tests/test_local.py     로컬 검사 (?mock=1 · 클라우드 안 씀) — v11 에서는 옛 주소 입력 폼 때문에 일부 실패(대체됨)
tests/test_v12.py       ★ v12 로컬 검사 (단골 칩 ✕ · 💾 저장/초기화/↩️ 복구 · 접는 사진/공유 mock · 고객분류표 오늘 정산만 · v11 회귀 · 390/320) — 94개
tests/test_v12_live_readonly.py ★ 배포 주소 읽기 전용 검사 (md5 · 운영 데이터 불변 · 오늘 정산 손님 대조 · 390 스크린샷)
tests/test_v14_live_readonly.py ★ v14 배포 주소 읽기 전용 검사 (index/sw/manifest/아이콘 4종 md5 · HTTP 200 · maskable 안전원 · 운영 데이터 불변)
tests/test_v15.py       ★ v15 로컬 검사 (매출 달력·기간·주별/월·sticky·중복 방지·선택 삭제/복구 + v13 핵심 회귀 · 390/320) — 184개
tests/test_v19_photo_persist.py ★ v19 로컬 검사 (IndexedDB 사진 영구 저장 — 추가→💾 저장→reload 유지 · ✕/줄 삭제/초기화 때만 삭제 · v18 이름/번호/복구 호환 · IDB 폴백 · 390/320) — 63개
tests/test_registration_history.py ★ v19 로컬 검사 (오른쪽 위 오늘 ▾ 날짜별 등록 내역 — 조회·중복 집계·날짜 이동·입력 보존·작은 화면)
tests/test_v19_live_readonly.py ★ v19 배포 주소 읽기 전용 검사 (md5 · v19 마커 · 운영 Firestore 쓰기 0 · 390px 스크린샷)
tests/test_v18.py       ★ v18 로컬 검사 (복구 연타 보호 · 번호/콜라주 자동 갱신 · 이름 수정 사진 유지/초기화 비움 · 인라인 kUnit/달력 400원 · 긴 이름 말줄임/320 헤더 + v17 핵심 회귀 · 390/320) — 94개
tests/test_v18_live_readonly.py ★ v18 배포 주소 읽기 전용 검사 (md5 · v18 마커 · ↩️ 복구 확인 창 UI · 운영 데이터 앞뒤 지문 동일 · 390/320 스크린샷)
tests/test_v17.py       ★ v17 로컬 검사 (📊 매출 탭 ↩️ 복구 · 복구 시 번호 무결성·채번 동기화 · 안정화 + v16/v15/v13/v12/v11 전 회귀 · 390/320) — 238개
tests/test_v17_live_readonly.py ★ v17 배포 주소 읽기 전용 검사 (md5 · v17 마커 · ↩️ 복구 상자 · 운영 데이터 앞뒤 지문 동일 · 390 스크린샷)
tests/test_v16.py       ★ v16 로컬 검사 (2번 탭 상품 번호 골드 테두리 칩 B안 스타일 · 복사 문구 유지 + v15/v13/v12/v11 전 회귀 · 390/320) — 193개 (v17 에서 매출 회차 복구 UI 가 바뀌어 일부 대체됨)
tests/test_v16_live_readonly.py ★ v16 배포 주소 읽기 전용 검사 (md5 · v16 마커 · 골드 칩 스타일 · 운영 데이터 불변 · 390 스크린샷)
tests/test_v15_live_readonly.py ★ v15 배포 주소 읽기 전용 검사 (md5 · v15 마커 · 오늘 매출 GET 대조 · 운영 데이터 불변 · 390 스크린샷)
tests/test_v11.py       v11 로컬 검사 (인라인 수정·통합 안내문구·택배비·슬림 카드·주소록·보관/삭제/복구·CJ·번호 정리·안전 확인 창·회귀) — 154개 (v12 에서 일부 대체됨)
tests/test_cloud_v11.py v11 클라우드 검사 (기기 두 대 · shops/seori-test · archives 공유 · entries 안전장치) — 25개
tests/test_v11_live_readonly.py v11 배포 주소 읽기 전용 검사 (당시 기록)
tests/test_local.py     로컬 검사 (?mock=1 · 클라우드 안 씀) — 51개 확인
tests/test_v2.py        v2 로컬 검사 (한 줄 입력·천원 단위·상품 번호·주소록·옛 주소록 이동) — 41개
tests/test_sync.py      배포 전 클라우드 검사 (기기 두 대 · 판매·주소·비번 변경) — 17개
tests/test_sync_v2.py   주소록 공용 동기화 검사 (기기 두 대 · 확인값 전파 · 오프라인) — 20개
tests/altkey.py         검사용 API 키 (브라우저 키는 리퍼러 제한이 있어 127.0.0.1 에서 403)
tests/test_v6.py        v6 검사 (작은 제어 버튼 3종 · v8 복구 버튼 없음/0개 초기화 반영) — 83개
tests/test_v7.py        v7 검사 (양자택일 · 📊 매출 탭 · 상세 · v6 이어받기 · 선택삭제/복구) — 74개
tests/test_cloud_v7.py  v7 클라우드 검사 (기기 두 대 · shops/seori-test · 마감 목록 실시간 공유) — 10개
tests/test_v8.py        v8 검사 (초기화 정상화 · 복구 제거 · 슬롯 삭제 · 카톡 기억 보존) — 63개
tests/test_cloud_v8.py  v8 클라우드 검사 (기기 두 대 · shops/seori-test · 단골 숨김 실시간 공유) — 12개
tests/test_v8_live_readonly.py  배포 주소 읽기 전용 검사 (초기화는 누르지 않음 · 실제 매장 데이터 보호)
tests/test_v9_addr_del.py       v9 회귀 검사 (주소 비우기·복구 · 선택 일괄 주소 비우기·복구 · CJ 완성 주소만) — 73개
tests/test_v10_card_del.py      v10 검사 (카드 삭제·복구 배너·선택 카드 삭제·새 판매 재등장·v9 회귀·320/390) — 77개
tests/test_cloud_v10.py         v10 클라우드 검사 (기기 두 대 · shops/seori-test · hiddenCards 공유 · 서버 삭제 전파/재업로드 방지) — 18개
tests/test_v10_live_readonly.py 배포 주소 v10 읽기 전용 검사 (아무것도 누르지 않음 · 0명 유지 확인)
tests/test_v11.py       v11 검사 (인라인 수정 · 통합 안내·택배비 · 슬림 카드·주소록·보관함 · 안전 확인 창 · 회귀) — 144개
tests/test_cloud_v11.py v11 클라우드 검사 (기기 두 대 · shops/seori-test · archives · entries 안전장치) — 25개
tests/test_v11_live_readonly.py 배포 주소 v11 읽기 전용 검사 (md5 일치 · 쓰기 0 · 390 스크린샷 1·2·3번 탭)
```

## 검사

```bash
# 로컬 (Firestore 안 건드림)
LD_LIBRARY_PATH=/workspace/.pwlibs/root/usr/lib/x86_64-linux-gnu:/workspace/.pwlibs/root/usr/lib python3 tests/test_v12.py
LD_LIBRARY_PATH=/workspace/work/_libs/root/usr/lib/x86_64-linux-gnu python3 tests/test_local.py
LD_LIBRARY_PATH=/workspace/work/_libs/root/usr/lib/x86_64-linux-gnu python3 tests/test_v2.py

# 클라우드 (매장 경로만 `shops/seori-test` 로 바꾼 임시 복사본 · 두 기기 · 끝나면 지운다)
LD_LIBRARY_PATH=/workspace/work/_libs/root/usr/lib/x86_64-linux-gnu python3 tests/test_sync.py
LD_LIBRARY_PATH=/workspace/work/_libs/root/usr/lib/x86_64-linux-gnu python3 tests/test_sync_v2.py
```

> 브라우저 키는 HTTP 리퍼러가 `https://jiwoncap1516-creator.github.io/*` 로 잠겨 있어(2026-12-15)
> `127.0.0.1` 에서는 Firebase 로그인이 403 이 된다. 그래서 클라우드 검사는 `tests/altkey.py` 가
> 서버·확장용 키(`DREAM_SERVER_KEY` 환경변수, 없으면 `../API-KEY-보안-설정-20261215.md`)를 임시 복사본에만 끼워 쓴다.
> `?mock=1` 을 붙이면 클라우드 없이 이 기기 저장만으로 동작한다(검사·시연용).

## 배포

`main` 브랜치 루트를 그대로 GitHub Pages 로 올린다. 고칠 때는 파일 고치고 `git push origin main` → 1분 뒤 반영.
서비스 워커 캐시 이름(`sw.js` 의 `CACHE`)은 화면을 바꿀 때 올려 준다.

