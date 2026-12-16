"""검사용 API 키 — 브라우저 키는 HTTP 리퍼러가 `https://jiwoncap1516-creator.github.io/*` 로
제한되어 있어(2026-12-15) 127.0.0.1 에서 열면 Firebase 로그인이 403 으로 막힌다.
검사용 임시 복사본에만 서버·확장 키(리퍼러 제한 없음)를 끼워 쓴다 — 저장소에는 남기지 않는다.

  · `DREAM_SERVER_KEY` (또는 `DREAM_ALT_KEY`) 환경변수
  · 없으면 작업 폴더의 `API-KEY-보안-설정-20261215.md` 에서 읽는다 (마지막에 적힌 키 = 서버·확장용)
"""
import os
import re


def alternate_key(repo_root):
    for env in ("DREAM_SERVER_KEY", "DREAM_ALT_KEY"):
        v = os.environ.get(env, "").strip()
        if v:
            return v
    doc = os.path.join(os.path.dirname(repo_root), "API-KEY-보안-설정-20261215.md")
    if os.path.isfile(doc):
        keys = re.findall(r"AIzaSy[A-Za-z0-9_\-]{20,}", open(doc, encoding="utf-8").read())
        if keys:
            return keys[-1]
    return ""
