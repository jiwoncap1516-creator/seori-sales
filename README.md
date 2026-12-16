# 🧾 서리놀이터 정산서

서리놀이터 매장 정산 앱 — **판매 입력 · 개인정산서 · 고객분류표** 세 화면.
폰 홈 화면에 설치해 쓰는 독립 웹앱(PWA)이고, 여러 기기가 Firebase 로 실시간으로 같은 데이터를 본다.

- 주소: **https://jiwoncap1516-creator.github.io/seori-sales/**
- 초기 비밀번호: **1515** (앱 안 `개인정산서` 맨 아래 `🔒 비밀번호 변경` 에서 바꿀 수 있음)

## 화면

| 탭 | 내용 |
|---|---|
| ✏️ 판매 입력 | 1 단골(가로 3개 × 3줄, 넘치면 `＋ N명 더 보기`) → 2 가격(5,000~20,000) → 3 판매 입력 → 오늘 등록 내역 |
| 🧾 개인정산서 | 날짜별 총 금액·건수·손님 수, 손님마다 번호별 내역과 `📋 정산서 복사` |
| 👥 고객분류표 | 손님별 총 구매·총 금액, 주소(받는분·연락처·주소) 저장/복사, 틱톡·카톡·전화번호 검색 |

단골 칩은 **판매에 나온 손님이 자동으로** 들어가고 **많이 산 순**으로 정렬된다.

## 저장 방식

1. **이 기기 먼저** — `localStorage` 에 즉시 저장(`seori.entry.v1.*`, `seori.regular.v1.*`, `seori.addr.v1.*`).
   인터넷이 끊겨도 입력이 날아가지 않고, 다시 연결되면 밀린 것이 자동으로 올라간다(`seori.pending.v1`).
2. **클라우드 실시간** — Firebase Firestore(프로젝트 `dream-karrot-shop`)의 **`shops/seori/...`** 만 쓴다.

| 문서 | 내용 |
|---|---|
| `shops/seori/entries/{id}` | 판매 내역 (no · date · tiktok · kakao · price · ts · updatedAt) |
| `shops/seori/regulars/{id}` | 직접 추가한 단골 |
| `shops/seori/addrs/{encoded alias}` | 고객 주소 (alias · name · phone · addr) |
| `shops/seori/config/auth` | `pinHash` = SHA-256(`seori:` + 비밀번호) |

> `shops/dream-sales` · `shops/dream-delivery` · `shops/dream-naesu` 등 **기존 매장 데이터는 읽지도 쓰지도 않는다.**
> 매장 허브(`dream-sales/live.html`, `hub.html`)와도 연결되어 있지 않은 별도 앱이다.

비밀번호를 바꾸면 `config/auth.pinHash` 가 갱신되어 **다른 기기에서도 새 비밀번호를 넣어야** 열린다.
(바꾼 기기는 그대로 열려 있다.)

## 파일

```
index.html              앱 전체 (화면 + 저장 + 실시간 동기화)
manifest.webmanifest    홈 화면 설치 정보
sw.js                   오프라인 캐시 (앱 껍데기만)
icon-192/512/180.png    아이콘 (512-maskable 포함)
tools/make_icons.py     아이콘 다시 만들기
tests/test_local.py     로컬 검사 (?mock=1 · 클라우드 안 씀) — 51개 확인
tests/test_live.py      배포 주소 검사 (실시간 공유 · 비번 변경 · 정리 확인)
```

## 검사

```bash
# 로컬 (Firestore 안 건드림)
LD_LIBRARY_PATH=/workspace/work/_libs/root/usr/lib/x86_64-linux-gnu python3 tests/test_local.py

# 배포 주소 (실제 shops/seori 로 두 기기 확인 → 끝나면 만든 문서를 지우고 확인)
LD_LIBRARY_PATH=/workspace/work/_libs/root/usr/lib/x86_64-linux-gnu python3 tests/test_live.py
```

`?mock=1` 을 붙이면 클라우드 없이 이 기기 저장만으로 동작한다(검사·시연용).

## 배포

`main` 브랜치 루트를 그대로 GitHub Pages 로 올린다. 고칠 때는 파일 고치고 `git push origin main` → 1분 뒤 반영.
서비스 워커 캐시 이름(`sw.js` 의 `CACHE`)은 화면을 바꿀 때 올려 준다.
