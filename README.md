# 🧾 서리놀이터 정산서

서리놀이터 매장 정산 앱 — **판매 입력 · 개인정산서 · 고객분류표** 세 화면.
폰 홈 화면에 설치해 쓰는 독립 웹앱(PWA)이고, 여러 기기가 Firebase 로 실시간으로 같은 데이터를 본다.

- 주소: **https://jiwoncap1516-creator.github.io/seori-sales/**
- 초기 비밀번호: **1515** (앱 안 `개인정산서` 맨 아래 `🔒 비밀번호 변경` 에서 바꿀 수 있음)

## 화면

| 탭 | 내용 |
|---|---|
| ✏️ 판매 입력 | 1 단골(가로 3개 × 3줄, 넘치면 `＋ N명 더 보기`) → 2 가격(5,000~20,000) → 3 **한 줄 판매 입력**(순번·틱톡·카톡·가격) → 오늘 등록 내역 |
| 🧾 개인정산서 | 날짜별 총 금액·건수·손님 수, 손님마다 번호별 내역과 `📋 정산서 복사` |
| 👥 고객분류표 | 손님별 총 구매·총 금액·**산 상품 번호**(`#3 (10,000)`)·주소(받는분·연락처·주소) 저장/복사, 틱톡·카톡·전화번호 검색 |
| 📊 매출 | 하단 탭바 맨 오른쪽 **아주 작은 네 번째 탭** — `💾 저장 후 초기화`로 마감한 매출을 날짜별 합계·회차별 상세로. 그 자리에서 `전체 선택` · `선택 삭제` · 개별 `🗑️` · `↩️ 복구` |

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
| `shops/seori/addrs/{id}` | 고객 카드 주소 (alias · name · phone · addr · confirmed · src) |
| `shops/seori/addrdb/{id}` | **📒 기존 고객 주소록** (name · phone · addr · kakao · ts) — 사장님·직원 폰이 실시간으로 같이 본다 |
| `shops/seori/config/auth` | `pinHash` = SHA-256(`seori:` + 비밀번호) |
| `shops/seori/config/dayclose` | 마감 매출 — `recs`(문서 id → 회차: date · at · total · count · items[] · del) + `listUpdatedAt` (v7) |
| `shops/seori/config/reghidden` | 단골 숨김 — `keys`(맵: 틱톡↔카톡 짝) + `hiddenUpdatedAt` (v8) |
| `shops/seori/config/prices` · `config/shopinfo` | 자주 쓰는 가격 6개 · 계좌/안내 문구 |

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
sw.js                   오프라인 캐시 (앱 껍데기만) — 지금 `seori-sales-v8`
icon-192/512/180.png    아이콘 (512-maskable 포함)
tools/make_icons.py     아이콘 다시 만들기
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
```

## 검사

```bash
# 로컬 (Firestore 안 건드림)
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
