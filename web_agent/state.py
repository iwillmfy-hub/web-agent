"""Web Automation Sub-agent 상태(State) 정의.

Supervisor → Web Agent로 전달되는 메시지와
웹 자동화 수행 중 필요한 컨텍스트를 관리합니다.
"""

from __future__ import annotations

from typing import Annotated

from langchain_core.messages import BaseMessage
from langgraph.graph.message import add_messages
from typing_extensions import TypedDict


class WebAgentState(TypedDict):
    """Web Automation Sub-agent의 공유 상태.

    Attributes:
        messages: LLM과 도구 사이를 오가는 메시지 히스토리.
        current_url: 현재 브라우저가 위치한 URL.
        page_elements_summary: 마지막으로 추출한 화면 요소 요약 텍스트.
        last_action_result: 직전 도구 실행 결과 메시지.
        error: 최근 발생한 에러 메시지 (없으면 빈 문자열).
    """

    messages: Annotated[list[BaseMessage], add_messages]
    current_url: str
    page_elements_summary: str
    last_action_result: str
    error: str
