"""Regression tests. No API key or network needed."""

import os
from unittest.mock import AsyncMock, patch

from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

FAKE_TOKEN = "123456:sahte-token"


def test_set_webhook_does_not_leak_token():
    """The /set_webhook page is public, so it must never show the bot token."""
    with patch.dict(os.environ, {"TELEGRAM_BOT_TOKEN": FAKE_TOKEN}):
        from bot import bot

    with patch.object(bot, "TELEGRAM_TOKEN", FAKE_TOKEN), \
         patch.object(bot, "WEBHOOK_URL", "https://example.com"), \
         patch.object(bot, "Bot") as mock_bot:
        mock_bot.return_value.set_webhook = AsyncMock()
        response = bot.app.test_client().get("/set_webhook")

    assert response.status_code == 200
    assert FAKE_TOKEN not in response.get_data(as_text=True)
    mock_bot.return_value.set_webhook.assert_awaited_once_with(
        f"https://example.com/{FAKE_TOKEN}"
    )


def test_tools_run_after_draft_is_rejected():
    """When reflection rejects a draft, the agent's new tool calls must run."""
    import react_agent as ra

    agent_replies = iter([
        AIMessage(content="ilk taslak"),
        AIMessage(content="", tool_calls=[
            {"name": "quick_answer", "args": {"question": "test"}, "id": "1"}
        ]),
        AIMessage(content="ikinci taslak"),
    ])
    reviews = iter([AIMessage(content="DEVAM: veri ekle"), AIMessage(content="TAMAM")])

    with patch.object(ra, "RATE_LIMIT_DELAY", 0), \
         patch.object(ra, "get_llm_with_tools") as agent_llm, \
         patch.object(ra, "get_llm") as review_llm:
        agent_llm.return_value.invoke.side_effect = lambda _: next(agent_replies)
        review_llm.return_value.invoke.side_effect = lambda _: next(reviews)
        result = ra.react_agent.invoke({
            "messages": [HumanMessage(content="soru")],
            "user_query": "soru",
            "iteration": 0,
            "draft_answer": "",
            "final_report": "",
            "needs_more_work": False,
        })

    assert any(isinstance(m, ToolMessage) for m in result["messages"])
    assert result["final_report"] == "ikinci taslak"
