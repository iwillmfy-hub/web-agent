"""LangGraph StateGraph 정의 및 컴파일.

Web Automation Sub-agent의 노드, 라우팅, 그래프를 구성합니다.

그래프 흐름::

    START ─► agent ──► (조건 분기)
                        ├─ tools  ──► agent   (일반 도구 실행 후 재판단)
                        ├─ manual ──► agent   (Manual Agent 응답 후 재판단)
                        └─ __end__            (작업 완료)
"""

from __future__ import annotations

from typing import Literal

from langchain_core.messages import AIMessage, SystemMessage, ToolMessage
from langchain_openai import ChatOpenAI
from langgraph.graph import END, StateGraph
from langgraph.prebuilt import ToolNode

from web_agent.state import WebAgentState
from web_agent.tools import all_tools

# ---------------------------------------------------------------------------
# System Prompt
# ---------------------------------------------------------------------------

SYSTEM_PROMPT = """\
당신은 웹 브라우저를 제어하는 Web Automation 전문 에이전트입니다.

## 역할
사용자의 요청을 이해하고, 제공된 도구(Tools)를 활용하여 React SPA 웹 애플리케이션을 자동으로 조작합니다.

## 작업 원칙
1. **항상 현재 화면 상태를 먼저 파악하세요**: 행동 전에 `extract_interactable_elements`를 호출하여 현재 화면의 요소를 확인합니다.
2. **한 번에 하나의 행동만 수행하세요**: 클릭이나 입력 후 결과를 확인한 뒤 다음 행동을 결정합니다.
3. **React SPA 특성을 기억하세요**: 모든 행동 후 화면이 다시 렌더링될 수 있으므로, 행동 후에는 요소를 다시 추출해야 합니다.
4. **모르면 물어보세요**: 화면 조작 방법을 모를 경우 `request_manual_help`를 통해 Manual Agent에게 도움을 요청하세요.
5. **작업이 끝나면 결과를 보고하세요**: 최종 결과를 사용자에게 자연어로 보고합니다.

## 요소 참조 방법
- `extract_interactable_elements` 결과의 번호를 `click_element`나 `input_text`의 selector로 사용합니다.
- 예: "3: 로그인 [버튼]" → `click_element(selector="3")`
"""


# ---------------------------------------------------------------------------
# Model Factory
# ---------------------------------------------------------------------------


def _create_model(model_name: str = "gpt-4o") -> ChatOpenAI:
    """도구가 바인딩된 ChatOpenAI 모델 인스턴스를 생성합니다."""
    llm = ChatOpenAI(model=model_name, temperature=0)
    return llm.bind_tools(all_tools)


# ---------------------------------------------------------------------------
# Nodes
# ---------------------------------------------------------------------------


def agent_node(state: WebAgentState) -> dict:
    """LLM이 현재 상태를 분석하고 다음 행동(도구 호출 여부)을 결정합니다."""
    model = _create_model()
    messages = list(state["messages"])

    if not messages or not isinstance(messages[0], SystemMessage):
        messages = [SystemMessage(content=SYSTEM_PROMPT)] + messages

    response = model.invoke(messages)
    return {"messages": [response]}


def manual_agent_node(state: WebAgentState) -> dict:
    """Manual Agent에게 질문을 전달하고 응답을 받는 노드.

    Supervisor 아키텍처에서 이 노드를 실제 Manual Agent Sub-graph 호출로
    교체하면 매뉴얼/문서 기반 답변을 받을 수 있습니다.
    현재는 플레이스홀더로 구현되어 있습니다.
    """
    last_message = state["messages"][-1]

    question = ""
    tool_call_id = ""
    if isinstance(last_message, AIMessage) and last_message.tool_calls:
        for tc in last_message.tool_calls:
            if tc["name"] == "request_manual_help":
                question = tc["args"].get("question", "")
                tool_call_id = tc["id"]
                break

    placeholder = (
        f"[Manual Agent 응답 — 플레이스홀더]\n"
        f"질문: {question}\n"
        f"→ 실제 환경에서는 Manual Agent가 매뉴얼/문서를 참조하여 답변합니다."
    )

    return {
        "messages": [ToolMessage(content=placeholder, tool_call_id=tool_call_id)],
    }


# ---------------------------------------------------------------------------
# Routing
# ---------------------------------------------------------------------------


def route_after_agent(
    state: WebAgentState,
) -> Literal["tools", "manual", "__end__"]:
    """``agent`` 노드 이후 분기 로직.

    - ``request_manual_help`` 호출 → ``manual`` 노드
    - 다른 도구 호출 → ``tools`` 노드
    - 도구 호출 없음 → 그래프 종료
    """
    last_message = state["messages"][-1]

    if not isinstance(last_message, AIMessage) or not last_message.tool_calls:
        return "__end__"

    tool_names = {tc["name"] for tc in last_message.tool_calls}

    if "request_manual_help" in tool_names:
        return "manual"

    return "tools"


# ---------------------------------------------------------------------------
# Graph Builder
# ---------------------------------------------------------------------------


def build_graph() -> StateGraph:
    """Web Automation Sub-agent의 StateGraph를 구성합니다."""
    execution_tools = [t for t in all_tools if t.name != "request_manual_help"]
    tool_node = ToolNode(execution_tools)

    graph = StateGraph(WebAgentState)

    graph.add_node("agent", agent_node)
    graph.add_node("tools", tool_node)
    graph.add_node("manual", manual_agent_node)

    graph.set_entry_point("agent")

    graph.add_conditional_edges(
        "agent",
        route_after_agent,
        {
            "tools": "tools",
            "manual": "manual",
            "__end__": END,
        },
    )

    graph.add_edge("tools", "agent")
    graph.add_edge("manual", "agent")

    return graph


def create_web_agent():
    """컴파일된 Web Automation Agent를 반환합니다.

    Returns:
        ``langgraph.graph.CompiledGraph`` — ``.invoke()`` 또는
        ``.astream()``으로 실행할 수 있습니다.
    """
    return build_graph().compile()
