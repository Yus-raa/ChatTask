
from app.parser import (
    parse_whatsapp_chat,
    parse_timestamp
)


def test_parse_regular_messages():

    chat = """
28/12/26, 10:15 AM - Ali: Complete the report.
28/12/26, 10:20 AM - Sara: I will handle the frontend.
"""

    messages = parse_whatsapp_chat(chat)

    assert len(messages) == 2
    assert messages[0]["sender"] == "Ali"
    assert messages[0]["message"] == "Complete the report."


def test_parse_multiline_message():

    chat = """28/12/26, 10:15 AM - Ali: We need to finish the module.
Please check the API as well.
"""

    messages = parse_whatsapp_chat(chat)

    assert len(messages) == 1

    assert "Please check the API as well." in messages[0]["message"]


def test_parse_empty_chat():

    messages = parse_whatsapp_chat("")

    assert messages == []


def test_parse_timestamp():

    result = parse_timestamp("28/12/26, 10:15 AM")

    assert result is not None
    assert result.day == 28
    assert result.month == 12
    assert result.year == 2026
