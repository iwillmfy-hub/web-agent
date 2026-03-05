# AGENTS.md

## Cursor Cloud specific instructions

### 프로젝트 개요
LangGraph + Playwright 기반 Web Automation Sub-agent. React SPA를 타겟으로 한 브라우저 자동화 시스템.

### 의존성 설치
```bash
pip install -r requirements.txt
playwright install --with-deps chromium
```

### 실행 방법
- `OPENAI_API_KEY` 환경 변수 필요 (LLM 호출 시)
- Playwright 도구만 테스트할 때는 API 키 없이도 가능 — `test_tools_e2e.py` 참조

### Lint / Format
```bash
ruff check web_agent/
ruff format web_agent/
```

### 테스트
```bash
python3 test_routing.py        # 라우팅 로직 단위 테스트
python3 test_tools_e2e.py      # Playwright 도구 통합 테스트 (브라우저 필요)
```

### 주의사항
- `PATH`에 `~/.local/bin`이 포함되어 있어야 `playwright` CLI를 사용할 수 있음 (`export PATH="$HOME/.local/bin:$PATH"`)
- Playwright의 `chromium` 브라우저만 설치하면 충분 (firefox/webkit 불필요)
- `BrowserManager`는 싱글턴 — 하나의 브라우저 세션을 모든 도구가 공유함
- `input_text` 도구의 존재하지 않는 셀렉터 테스트는 30초 타임아웃 대기가 발생하므로 전체 테스트 시간이 약 35초 소요됨
