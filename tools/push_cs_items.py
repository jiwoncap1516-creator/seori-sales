#!/usr/bin/env python3
"""서리놀이터 CS 확인 보드 — 미답변 CS 캡처를 Firestore `shops/{shop}/cs_items` 로 올리기 (v25)

아침 8시 스케줄(`📸-아침-8시-서리놀이터-미답변-cs-캡처-보고`)이나 피클이 이 스크립트로 CS 건을 올리면
서리놀이터 정산서 v25 의 CS 확인 보드에 모든 폰에서 실시간으로 나타난다.

올리는 문서 (손님 1명 = 문서 1개, 문서 id = `cs_{YYYYMMDD}_{order:02d}`):
  { date:'YYYY-MM-DD', order:1, tiktok:'다솜', kakao:'다솜정임순',
    cs:['네고 요청 (진도 머플러 3.5 → 3.0)', '새벽 1:17 "답이 없으시네요" 재촉'],
    last:'12/20 01:17', capture:'data:image/jpeg;base64,...', status:'open',
    held:false, heldAt:0, doneAt:0, createdAt, updatedAt }

  · capture = 캡처 PNG 를 폭 780px 이하 JPEG(품질 72) 로 압축한 dataURL (Firestore 문서 1MB 제한 안전)
  · 다시 올려도 해결(status)·보류(held)·doneAt 은 건드리지 않는다 (updateMask — 올리는 필드만 PATCH)

매니페스트(JSON) 예:
{
  "date": "2026-12-20",
  "items": [
    {"order": 1, "tiktok": "다솜", "kakao": "다솜정임순",
     "cs": ["네고 요청 (진도 머플러 3.5 → 3.0)", "새벽 1:17 \\"답이 없으시네요\\" 재촉"],
     "last": "12/20 01:17", "file": "01_다솜정임순(다솜).png"}
  ]
}
  · `file` 은 매니페스트 파일이 있는 폴더(또는 --dir) 기준 파일 이름
  · `capture` 를 매니페스트에 dataURL 로 직접 넣어도 된다 (그때는 file 없이)
  · `tiktok`/`kakao` 대신 `title: "다솜정임순(다솜)"` 도 된다 (괄호 안 = 틱톡)
  · `cs` 는 문자열 하나, 배열, 또는 `csMain`/`csSub` 모두 된다

사용:
  # 검사 구역에서 먼저 확인
  python3 tools/push_cs_items.py --manifest downloads/seori_cs_captures_20261220/_cs_items.json --shop seori-test

  # 운영에 올리기 (--shop seori 를 꼭 적어야 운영에 쓴다)
  python3 tools/push_cs_items.py --manifest downloads/seori_cs_captures_20261220/_cs_items.json --shop seori

  # 미리보기만 (업로드 안 함)
  python3 tools/push_cs_items.py --manifest ... --shop seori --dry-run
"""
import argparse
import base64
import datetime
import io
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "tests"))
from altkey import alternate_key  # noqa: E402

PROJECT = "dream-karrot-shop"
MAX_W = 780
JPEG_Q = 72
MAX_B64 = 900000          # Firestore 문서 1MB 제한 안전 여유


def compress_capture(path):
    im = Image.open(path)
    if im.mode in ("RGBA", "LA", "P"):
        im = im.convert("RGB")
    if im.width > MAX_W:
        h = int(round(im.height * MAX_W / im.width))
        im = im.resize((MAX_W, h), Image.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=JPEG_Q, optimize=True)
    raw = buf.getvalue()
    b64 = base64.b64encode(raw).decode()
    if len(b64) > MAX_B64:
        raise SystemExit(f"캡처가 너무 큽니다 ({path}: base64 {len(b64)}자) — 품질/폭을 낮춰 주세요")
    return "data:image/jpeg;base64," + b64, len(raw), im.size


def token(key):
    req = urllib.request.Request(
        "https://identitytoolkit.googleapis.com/v1/accounts:signUp?key=" + key,
        data=json.dumps({"returnSecureToken": True}).encode(),
        headers={"Content-Type": "application/json"})
    return json.loads(urllib.request.urlopen(req, timeout=20).read())["idToken"]


def fv(v):
    if isinstance(v, bool):
        return {"booleanValue": v}
    if isinstance(v, int):
        return {"integerValue": str(v)}
    if isinstance(v, float):
        return {"doubleValue": v}
    if v is None:
        return {"nullValue": None}
    if isinstance(v, str):
        return {"stringValue": v}
    if isinstance(v, list):
        return {"arrayValue": {"values": [fv(x) for x in v]}}
    if isinstance(v, dict):
        return {"mapValue": {"fields": {k: fv(x) for k, x in v.items() if x is not None}}}
    return {"stringValue": str(v)}


def patch_doc(base_url, col, doc_id, fields, tok):
    q = "&".join("updateMask.fieldPaths=" + urllib.parse.quote(k, safe="") for k in fields)
    url = base_url + "/" + col + "/" + urllib.parse.quote(doc_id, safe="") + "?" + q
    req = urllib.request.Request(url, data=json.dumps({"fields": {k: fv(v) for k, v in fields.items()}}).encode(),
                                 headers={"Content-Type": "application/json", "Authorization": "Bearer " + tok},
                                 method="PATCH")
    try:
        with urllib.request.urlopen(req, timeout=30) as f:
            return f.status
    except urllib.error.HTTPError as e:
        return e.code


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", required=True, help="CS 매니페스트 JSON")
    ap.add_argument("--dir", default="", help="캡처 파일 폴더 (기본: 매니페스트 폴더)")
    ap.add_argument("--shop", required=True, choices=["seori-test", "seori"], help="Firestore shops/{shop} — 운영은 seori")
    ap.add_argument("--col", default="cs_items", help="컬렉션 (기본 cs_items)")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    man_path = os.path.abspath(args.manifest)
    base_dir = os.path.abspath(args.dir) if args.dir else os.path.dirname(man_path)
    man = json.load(open(man_path, encoding="utf-8"))
    date = str(man.get("date") or datetime.date.today().strftime("%Y-%m-%d"))
    assert len(date) == 10 and date[4] == "-" and date[7] == "-", "date 형식 YYYY-MM-DD"
    items = man.get("items") or []
    assert items, "items 가 비어 있습니다"

    key = alternate_key(ROOT)
    if not key:
        raise SystemExit("검사용/서버 API 키를 찾지 못했습니다 (DREAM_SERVER_KEY 또는 ../API-KEY-보안-설정-20261215.md)")
    base = f"https://firestore.googleapis.com/v1/projects/{PROJECT}/databases/(default)/documents/shops/{args.shop}"
    tok = None if args.dry_run else token(key)

    now = int(time.time() * 1000)
    okn = fail = 0
    for idx, it in enumerate(items):
        order = int(it.get("order") or idx + 1)
        tiktok = str(it.get("tiktok") or "").strip()
        kakao = str(it.get("kakao") or "").strip()
        if not tiktok and not kakao and it.get("title"):
            import re
            m = re.match(r"^\s*(.*?)\s*\(([^()]*)\)\s*$", str(it["title"]))
            if m:
                kakao, tiktok = m.group(1).strip(), m.group(2).strip()
            else:
                kakao = str(it["title"]).strip()
        cs = it.get("cs")
        if cs is None:
            cs = [x for x in (it.get("csMain"), it.get("csSub")) if x]
        if isinstance(cs, str):
            cs = [cs]
        cs = [str(x).strip() for x in cs if str(x).strip()]
        cap = it.get("capture")
        if not cap:
            fn = it.get("file")
            if not fn:
                raise SystemExit(f"item {order}: capture 또는 file 이 필요합니다")
            cap, raw_n, dim = compress_capture(os.path.join(base_dir, fn))
        else:
            raw_n, dim = int(len(cap) * 0.75), "?"
        doc_id = f"cs_{date.replace('-', '')}_{order:02d}"
        fields = {
            "date": date, "order": order, "tiktok": tiktok, "kakao": kakao, "cs": cs,
            "last": str(it.get("last") or ""), "capture": cap, "updatedAt": now + order
        }
        if args.dry_run:
            print(f"[dry] {doc_id}: 틱톡 {tiktok or '—'} · 카톡 {kakao or '—'} · CS {len(cs)}줄 · 캡처 {raw_n//1024}KB {dim}")
            okn += 1
            continue
        # updateMask 로 올리는 필드만 PATCH — 새 문서면 만들어지고, 다시 올려도 status·held·doneAt 은 유지된다
        st = patch_doc(base, args.col, doc_id, dict(fields, createdAt=now + order), tok)
        print(("OK  " if st == 200 else "FAIL") + f" {doc_id}: {st} · 틱톡 {tiktok or '—'} · 카톡 {kakao or '—'} · {raw_n//1024}KB")
        if st == 200:
            okn += 1
        else:
            fail += 1
    print(f"\n{args.shop}/{args.col}: {okn}건 올림" + (f", {fail}건 실패" if fail else "") + (" (dry-run)" if args.dry_run else ""))
    if fail:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
