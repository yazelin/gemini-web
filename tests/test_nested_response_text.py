"""回應裡的網址小卡不能蓋掉整段回答

2026-12-22 實測：開搜尋的回答只要帶網址，Gemini 會把每個網址包成
`response-element`（裡面是 link-block），而且這些小卡放在主回答
`message-content` 的「裡面」。`_last_response_text` 取「最後一個非空元素」，
於是讀到最後一張網址小卡，呼叫端拿到的整個回答只剩一個網址
（格莉奇的看新聞 12-17 起幾乎全失敗，就是這個）。
"""
import asyncio

import pytest

from src.gemini import _last_response_text

pw = pytest.importorskip("playwright.async_api")

ANSWER = '{"新聞":[{"標題":"甲","網址":"https://a.example/1"},{"標題":"乙","網址":"https://b.example/2"}]}'

# 結構照 12-22 從真的 Gemini 頁面傾印下來的樣子簡化
NESTED_LINKS = f"""
<model-response>
  <message-content><div class="markdown"><p>{ANSWER.replace('https://a.example/1', '<response-element class="no-md"><link-block>https://a.example/1</link-block></response-element>').replace('https://b.example/2', '<response-element class="no-md"><link-block>https://b.example/2</link-block></response-element>')}</p></div></message-content>
</model-response>
"""

# 2026-08-22 的反例：答案後面掛一個空的引用晶片，晶片自己也命中 message-content
EMPTY_CHIP_AFTER = """
<model-response>
  <message-content><div class="markdown"><p>林亞澤</p></div></message-content>
  <message-content></message-content>
</model-response>
"""

TWO_TURNS = """
<model-response><message-content><p>舊的回答</p></message-content></model-response>
<model-response><message-content><p>新的回答</p></message-content></model-response>
"""


def _read(html: str) -> str:
    async def run():
        async with pw.async_playwright() as p:
            try:
                browser = await p.chromium.launch(headless=True)
            except Exception as e:  # CI 沒裝瀏覽器
                pytest.skip(f"沒有可用的 Chromium：{str(e)[:80]}")
            page = await browser.new_page()
            await page.set_content(html)
            text, _ = await _last_response_text(page)
            await browser.close()
            return text

    return asyncio.run(run())


def test_nested_link_cards_keep_whole_answer():
    text = _read(NESTED_LINKS)
    assert '"新聞"' in text, text
    assert "https://a.example/1" in text and "https://b.example/2" in text


def test_empty_chip_after_answer_still_reads_answer():
    assert _read(EMPTY_CHIP_AFTER) == "林亞澤"


def test_latest_turn_wins():
    assert _read(TWO_TURNS) == "新的回答"
