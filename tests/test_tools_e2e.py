"""Playwright 도구 통합 테스트 — 실제 브라우저로 도구 동작 검증.

``pytest tests/test_tools_e2e.py -v`` 로 실행합니다.
Playwright chromium이 설치되어 있어야 합니다.
"""

import pytest

from web_agent.tools import (
    BrowserManager,
    click_element,
    extract_interactable_elements,
    input_text,
    navigate_to_url,
)


@pytest.mark.asyncio
async def test_all_tools_e2e():
    """모든 도구를 순차적으로 검증하는 통합 테스트.

    BrowserManager 싱글턴이 이벤트 루프에 종속되므로
    단일 async 함수에서 모든 도구를 검증합니다.
    """
    try:
        # 1) navigate_to_url
        result = await navigate_to_url.ainvoke({"url": "https://example.com"})
        assert "성공" in result, f"navigate 실패: {result}"
        assert "example.com" in result

        # 2) extract_interactable_elements
        result = await extract_interactable_elements.ainvoke({})
        assert "요소 발견" in result or "상호작용" in result

        # 3) click_element (번호로 클릭)
        result = await click_element.ainvoke({"selector": "1"})
        assert "성공" in result, f"click 실패: {result}"

        # 4) input_text 에러 핸들링 (존재하지 않는 셀렉터 → 30초 타임아웃)
        await navigate_to_url.ainvoke({"url": "https://example.com"})
        result = await input_text.ainvoke({"selector": "#nonexistent", "text": "hello"})
        assert "실패" in result, f"타임아웃 방어 실패: {result}"

    finally:
        await BrowserManager.close()
