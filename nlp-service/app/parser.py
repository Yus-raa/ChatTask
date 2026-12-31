
import re
from datetime import datetime
from typing import Optional


# Supports common WhatsApp Android and iOS export formats.
MESSAGE_PATTERN = re.compile(
    r"^(?:"
    r"\[(?P<bracket_timestamp>\d{1,2}[/-][^\]]+)\]:?"
    r"|(?P<plain_timestamp>"
    r"\d{1,2}[/-]\d{1,2}[/-]\d{2,4},\s*"
    r"\d{1,2}:\d{2}(?::\d{2})?\s*(?:AM|PM|am|pm)?"
    r"(?=\s*[-–])"
    r")"
    r")\s*(?:[-–]\s*)?(?P<content>.*)$"
)


def detect_day_first(timestamps: list[str]) -> bool:
    """
    A WhatsApp export uses one date order throughout, so decide it once per
    file. Defaults to day/month when every date is ambiguous.
    """
    for value in timestamps:
        match = re.match(r"\s*(\d{1,2})[/-](\d{1,2})", value)
        if match:
            if int(match.group(1)) > 12:
                return True
            if int(match.group(2)) > 12:
                return False
    return True


def parse_timestamp(value: str, day_first: bool = True) -> Optional[datetime]:
    """
    Parse WhatsApp timestamps.
    Normalize Unicode spaces before parsing.
    """
    value = "".join(" " if c.isspace() else c for c in value.strip())
    value = re.sub(r"(?i)\b([ap])\.\s?m\.", r"\1m", value)
    value = value.replace("-", "/")

    orders = ["%d/%m", "%m/%d"] if day_first else ["%m/%d", "%d/%m"]
    times = ["%I:%M %p", "%H:%M", "%I:%M:%S %p", "%H:%M:%S"]

    for order in orders:
        for year in ("%y", "%Y"):
            for time_format in times:
                try:
                    return datetime.strptime(value, f"{order}/{year}, {time_format}")
                except ValueError:
                    continue

    return None


def decode_chat(content: bytes) -> str:
    """
    Decode an uploaded export. UTF-16 is only attempted when its byte order
    mark is present, because it silently "succeeds" on other encodings.
    """
    if content.startswith((b"\xff\xfe", b"\xfe\xff")):
        return content.decode("utf-16", errors="replace")
    try:
        return content.decode("utf-8-sig")
    except UnicodeDecodeError:
        return content.decode("cp1252", errors="replace")


def parse_message_content(content: str) -> tuple[str, str]:
    """
    Separate sender and message text.

    Example:
    'Ali: Complete the report'

    Returns:
    ('Ali', 'Complete the report')
    """

    if ": " in content:
        sender, message = content.split(": ", 1)

        if sender.strip():
            return sender.strip(), message.strip()

    # WhatsApp system notifications may not have a sender.
    return "System", content.strip()


def parse_whatsapp_chat(chat_text: str) -> list[dict]:
    """
    Parse an exported WhatsApp chat into structured messages.

    Supports multiline messages by appending lines
    to the previously detected message.
    """

    messages = []
    current_message = None

    lines = [line.lstrip("\ufeff\u200e\u200f") for line in chat_text.splitlines()]
    day_first = detect_day_first([
        m.group("bracket_timestamp") or m.group("plain_timestamp")
        for m in map(MESSAGE_PATTERN.match, lines) if m
    ])

    for line in lines:

        match = MESSAGE_PATTERN.match(line)

        if match:

            # Save the previous message before starting a new one.
            if current_message:
                messages.append(current_message)

            timestamp_text = (
                match.group("bracket_timestamp")
                or match.group("plain_timestamp")
            )

            content = match.group("content")

            timestamp = parse_timestamp(timestamp_text, day_first)

            sender, message_text = parse_message_content(content)

            current_message = {
                "timestamp": timestamp.isoformat() if timestamp else None,
                "sender": sender,
                "message": message_text,
                "raw_timestamp": timestamp_text,
                "is_system_message": sender == "System"
            }

        elif current_message:
            # Continuation of a multiline WhatsApp message.
            current_message["message"] += "\n" + line

    # Save the final message.
    if current_message:
        messages.append(current_message)

    return messages
