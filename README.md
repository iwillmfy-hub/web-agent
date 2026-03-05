# web-agent

LangGraph + Playwright 기반 **Web Automation Sub-agent**.

Supervisor-Subagent 아키텍처에서 웹 브라우저를 자동으로 제어하는 서브 에이전트입니다.
React SPA를 타겟으로, 30초 타임아웃과 렌더링 대기 로직이 내장되어 있습니다.

## 구조

```
web_agent/
├── __init__.py   # 패키지 진입점
├── state.py      # WebAgentState (TypedDict) 정의
├── tools.py      # Playwright 비동기 도구 (navigate, click, input, extract, manual help)
└── agent.py      # LangGraph StateGraph 정의 및 컴파일
```

## 설치

```bash
pip install -r requirements.txt
playwright install --with-deps chromium
```

## 사용 예시

```python
import asyncio
from web_agent import create_web_agent

agent = create_web_agent()

result = asyncio.run(
    agent.ainvoke({
        "messages": [("human", "https://example.com에 접속해서 링크를 클릭해 주세요.")],
        "current_url": "",
        "page_elements_summary": "",
        "last_action_result": "",
        "error": "",
    })
)
```

> **참고**: `OPENAI_API_KEY` 환경 변수가 설정되어 있어야 LLM 호출이 가능합니다.

## 도구 목록

| 도구 | 설명 |
|------|------|
| `navigate_to_url` | URL 이동 + 렌더링 대기 |
| `click_element` | 요소 클릭 + 렌더링 대기 |
| `input_text` | 입력 필드에 텍스트 입력 |
| `extract_interactable_elements` | 화면의 상호작용 가능 요소 추출 |
| `request_manual_help` | Manual Agent에게 도움 요청 |
