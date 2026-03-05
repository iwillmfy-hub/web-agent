"""Playwright 비동기 도구(Tools) 모음.

모든 도구는 React SPA 특성을 고려하여:
- 행동 후 ``networkidle`` 상태까지 대기합니다.
- 최대 타임아웃을 **30 초(30 000 ms)**로 제한합니다.
- 예외 발생 시 에러 메시지를 문자열로 반환하여 에이전트가 인지할 수 있도록 합니다.
"""

from __future__ import annotations

from playwright.async_api import Browser, BrowserContext, Page, Playwright
from playwright.async_api import async_playwright

from langchain_core.tools import tool

TIMEOUT_MS: int = 30_000


# ---------------------------------------------------------------------------
# Browser Manager (싱글턴)
# ---------------------------------------------------------------------------


class BrowserManager:
    """Playwright 브라우저/페이지 인스턴스를 관리하는 싱글턴 매니저.

    모든 도구가 동일한 브라우저 세션을 공유하며,
    필요 시 자동으로 브라우저를 시작합니다.
    """

    _playwright: Playwright | None = None
    _browser: Browser | None = None
    _context: BrowserContext | None = None
    _page: Page | None = None

    @classmethod
    async def get_page(cls) -> Page:
        """현재 활성 Page를 반환하고, 없으면 새로 생성합니다."""
        if cls._page is None or cls._page.is_closed():
            cls._playwright = await async_playwright().start()
            cls._browser = await cls._playwright.chromium.launch(headless=True)
            cls._context = await cls._browser.new_context(
                viewport={"width": 1280, "height": 720},
                user_agent=(
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/120.0.0.0 Safari/537.36"
                ),
            )
            cls._page = await cls._context.new_page()
        return cls._page

    @classmethod
    async def close(cls) -> None:
        """모든 Playwright 리소스를 정리합니다."""
        if cls._page and not cls._page.is_closed():
            await cls._page.close()
        if cls._context:
            await cls._context.close()
        if cls._browser:
            await cls._browser.close()
        if cls._playwright:
            await cls._playwright.stop()
        cls._page = None
        cls._context = None
        cls._browser = None
        cls._playwright = None


# ---------------------------------------------------------------------------
# Helper
# ---------------------------------------------------------------------------


def _resolve_selector(selector: str) -> str:
    """요소 번호(숫자)를 ``data-agent-idx`` 셀렉터로 변환합니다.

    숫자가 아닌 경우 원본 CSS 셀렉터를 그대로 반환합니다.
    """
    stripped = selector.strip()
    if stripped.isdigit():
        return f'[data-agent-idx="{stripped}"]'
    return stripped


# ---------------------------------------------------------------------------
# Tools
# ---------------------------------------------------------------------------


@tool
async def navigate_to_url(url: str) -> str:
    """특정 URL로 이동한 후 React SPA의 렌더링이 완료될 때까지 대기합니다.

    Args:
        url: 이동할 대상 URL (예: https://example.com)
    """
    try:
        page = await BrowserManager.get_page()
        response = await page.goto(
            url, wait_until="domcontentloaded", timeout=TIMEOUT_MS
        )
        await page.wait_for_load_state("networkidle", timeout=TIMEOUT_MS)
        status = response.status if response else "unknown"
        current = page.url
        return f"성공: '{url}'로 이동 완료 (HTTP {status}).\n현재 URL: {current}"
    except Exception as exc:
        return f"실패: URL 이동 오류 ({url}): {exc}"


@tool
async def click_element(selector: str) -> str:
    """화면의 요소를 클릭한 후 React 렌더링이 완료될 때까지 대기합니다.

    Args:
        selector: 클릭할 요소의 번호(extract_interactable_elements 결과)
                  또는 CSS 셀렉터 문자열
    """
    resolved = _resolve_selector(selector)
    try:
        page = await BrowserManager.get_page()
        element = page.locator(resolved).first
        await element.wait_for(state="visible", timeout=TIMEOUT_MS)
        await element.scroll_into_view_if_needed(timeout=TIMEOUT_MS)
        await element.click(timeout=TIMEOUT_MS)
        await page.wait_for_load_state("networkidle", timeout=TIMEOUT_MS)
        return f"성공: 요소 클릭 완료 (selector: {resolved}).\n현재 URL: {page.url}"
    except Exception as exc:
        return f"실패: 요소 클릭 오류 (selector: {resolved}): {exc}"


@tool
async def input_text(selector: str, text: str) -> str:
    """특정 입력 필드에 텍스트를 입력합니다.

    기존 값을 지우고 새 텍스트를 채웁니다.

    Args:
        selector: 입력할 요소의 번호(extract_interactable_elements 결과)
                  또는 CSS 셀렉터 문자열
        text: 입력할 텍스트
    """
    resolved = _resolve_selector(selector)
    try:
        page = await BrowserManager.get_page()
        element = page.locator(resolved).first
        await element.wait_for(state="visible", timeout=TIMEOUT_MS)
        await element.scroll_into_view_if_needed(timeout=TIMEOUT_MS)
        await element.fill("", timeout=TIMEOUT_MS)
        await element.fill(text, timeout=TIMEOUT_MS)
        await page.wait_for_load_state("networkidle", timeout=TIMEOUT_MS)
        return f"성공: 텍스트 입력 완료 (selector: {resolved}, 값: '{text}')"
    except Exception as exc:
        return f"실패: 텍스트 입력 오류 (selector: {resolved}): {exc}"


_EXTRACT_JS = """
() => {
    // 이전 인덱스 정리
    document.querySelectorAll('[data-agent-idx]').forEach(el => {
        el.removeAttribute('data-agent-idx');
    });

    const SELECTORS = [
        'a', 'button', 'input', 'select', 'textarea',
        '[role="button"]', '[role="link"]', '[role="menuitem"]',
        '[role="tab"]', '[role="checkbox"]', '[role="radio"]',
        '[onclick]', '[tabindex]:not([tabindex="-1"])'
    ].join(', ');

    const allElements = document.querySelectorAll(SELECTORS);
    const results = [];
    let idx = 1;

    for (const el of allElements) {
        const rect = el.getBoundingClientRect();
        const style = window.getComputedStyle(el);

        if (rect.width === 0 || rect.height === 0) continue;
        if (style.display === 'none') continue;
        if (style.visibility === 'hidden') continue;
        if (parseFloat(style.opacity) === 0) continue;

        const tag = el.tagName.toLowerCase();
        const type = el.getAttribute('type') || '';
        const text = (el.innerText || el.textContent || '').trim().substring(0, 80);
        const placeholder = el.getAttribute('placeholder') || '';
        const ariaLabel = el.getAttribute('aria-label') || '';
        const title = el.getAttribute('title') || '';
        const role = el.getAttribute('role') || '';
        const elId = el.id || '';
        const elName = el.getAttribute('name') || '';

        const displayName = ariaLabel || text || placeholder || title || elId || elName || '(이름없음)';

        let kind;
        if (tag === 'a') kind = '링크';
        else if (tag === 'button' || role === 'button') kind = '버튼';
        else if (tag === 'input') {
            const m = {
                text: '텍스트입력', password: '비밀번호입력',
                email: '이메일입력', search: '검색입력',
                number: '숫자입력', tel: '전화입력',
                url: 'URL입력', checkbox: '체크박스',
                radio: '라디오', submit: '제출버튼',
                file: '파일선택', date: '날짜입력'
            };
            kind = m[type] || '입력(' + (type || 'text') + ')';
        }
        else if (tag === 'select') kind = '드롭다운';
        else if (tag === 'textarea') kind = '텍스트영역';
        else if (role === 'checkbox') kind = '체크박스';
        else if (role === 'radio') kind = '라디오';
        else if (role === 'tab') kind = '탭';
        else if (role === 'menuitem') kind = '메뉴항목';
        else kind = '상호작용요소';

        el.setAttribute('data-agent-idx', idx.toString());

        const disabled = el.disabled || el.getAttribute('aria-disabled') === 'true';
        const suffix = disabled ? ' (비활성)' : '';

        results.push(idx + ': ' + displayName + ' [' + kind + ']' + suffix);
        idx++;
    }

    if (results.length === 0) {
        return '상호작용 가능한 요소가 없습니다.';
    }

    return '총 ' + results.length + '개 요소 발견:\\n' + results.join('\\n');
}
"""


@tool
async def extract_interactable_elements() -> str:
    """현재 화면에서 클릭/입력 가능한 요소들을 추출합니다.

    React 가상 DOM 특성을 고려하여 실제 화면에 보이는(visible) 요소만 추출하며,
    각 요소에 고유 번호를 부여합니다. 이 번호는 ``click_element``,
    ``input_text``의 ``selector`` 인자로 사용할 수 있습니다.
    """
    try:
        page = await BrowserManager.get_page()
        await page.wait_for_load_state("networkidle", timeout=TIMEOUT_MS)
        result: str = await page.evaluate(_EXTRACT_JS)
        return result
    except Exception as exc:
        return f"실패: 요소 추출 오류: {exc}"


@tool
async def request_manual_help(question: str) -> str:
    """화면 조작 방법을 모르거나 매뉴얼 참조가 필요할 때 Manual Agent에게 도움을 요청합니다.

    Args:
        question: Manual Agent에게 전달할 질문 내용
    """
    return f"[Manual Agent에게 전달] {question}"


# 외부에서 참조할 전체 도구 리스트
all_tools: list = [
    navigate_to_url,
    click_element,
    input_text,
    extract_interactable_elements,
    request_manual_help,
]
