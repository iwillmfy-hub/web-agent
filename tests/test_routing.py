"""그래프 라우팅 로직 단위 테스트."""

from langchain_core.messages import AIMessage
from web_agent.agent import route_after_agent

_BASE_STATE = {
    "current_url": "",
    "page_elements_summary": "",
    "last_action_result": "",
    "error": "",
}


def test_route_to_end():
    state = {**_BASE_STATE, "messages": [AIMessage(content="완료")]}
    assert route_after_agent(state) == "__end__"


def test_route_to_tools():
    msg = AIMessage(
        content="",
        tool_calls=[
            {
                "id": "c1",
                "name": "navigate_to_url",
                "args": {"url": "https://example.com"},
            }
        ],
    )
    state = {**_BASE_STATE, "messages": [msg]}
    assert route_after_agent(state) == "tools"


def test_route_to_manual():
    msg = AIMessage(
        content="",
        tool_calls=[
            {
                "id": "c2",
                "name": "request_manual_help",
                "args": {"question": "도움"},
            }
        ],
    )
    state = {**_BASE_STATE, "messages": [msg]}
    assert route_after_agent(state) == "manual"
