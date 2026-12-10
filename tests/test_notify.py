"""Telegram notifier tests. The HTTP layer is mocked with httpx.MockTransport; no network is used."""
import json

import httpx

from algoguard.notify import NullSender, TelegramSender


def _sender(handler, token="123:ABC", chat_id="42"):
    client = httpx.Client(transport=httpx.MockTransport(handler))
    return TelegramSender(token=token, chat_id=chat_id, client=client)


def test_send_posts_to_bot_endpoint_and_returns_true_on_ok():
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["url"] = str(request.url)
        seen["method"] = request.method
        seen["body"] = json.loads(request.content)
        return httpx.Response(200, json={"ok": True, "result": {}})

    assert _sender(handler).send("HOLD: 10x size typo") is True
    assert seen["method"] == "POST"
    assert seen["url"] == "https://api.telegram.org/bot123:ABC/sendMessage"
    assert seen["body"] == {"chat_id": "42", "text": "HOLD: 10x size typo"}
    assert "reply_markup" not in seen["body"]


def test_send_includes_inline_keyboard_buttons():
    seen = {}

    def handler(request):
        seen["body"] = json.loads(request.content)
        return httpx.Response(200, json={"ok": True})

    buttons = [("Confirm", "https://x/confirm/1"), ("Reject", "https://x/reject/1")]
    assert _sender(handler).send("HOLD", buttons=buttons) is True
    assert seen["body"]["reply_markup"] == {"inline_keyboard": [[
        {"text": "Confirm", "url": "https://x/confirm/1"},
        {"text": "Reject", "url": "https://x/reject/1"},
    ]]}


def test_send_truncates_text_to_4000_chars():
    seen = {}

    def handler(request):
        seen["body"] = json.loads(request.content)
        return httpx.Response(200, json={"ok": True})

    assert _sender(handler).send("a" * 5000) is True
    assert len(seen["body"]["text"]) == 4000


def test_send_returns_false_on_http_error_status():
    def handler(request):
        return httpx.Response(401, json={"ok": False, "description": "Unauthorized"})

    assert _sender(handler).send("x") is False


def test_send_returns_false_when_api_says_not_ok():
    def handler(request):
        return httpx.Response(200, json={"ok": False})

    assert _sender(handler).send("x") is False


def test_null_sender_records_messages_and_reports_not_sent():
    s = NullSender()
    assert s.send("one") is False
    assert s.send("two", buttons=[("a", "http://b")]) is False
    assert s.sent == ["one", "two"]


def test_send_returns_false_on_network_error():
    def handler(request):
        raise httpx.ConnectError("boom", request=request)

    assert _sender(handler).send("x") is False


def test_send_returns_false_on_non_json_reply():
    def handler(request):
        return httpx.Response(200, text="<html>gateway</html>")

    assert _sender(handler).send("x") is False
