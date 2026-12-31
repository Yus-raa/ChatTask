
from app.parser import parse_whatsapp_chat
from app.task_extractor import extract_tasks


SAMPLE_CHAT = """\
12/28/26, 12:55 PM - Messages and calls are end-to-end encrypted. Only people in this chat can read, listen to, or share them. Learn more
12/28/26, 12:55 PM - You created this group
12/28/26, 12:57 PM - Maroosha CMIT: @\u2068yushh\u2069 please create the login and registration UI. Deadline is 30 December.
12/28/26, 12:57 PM - yushh: Sure, I'll do that.
12/28/26, 12:58 PM - yushh: @\u2068Maroosha CMIT\u2069 plz review the existing database schema and suggest improvements by tomorrow evening.
12/28/26, 12:59 PM - Maroosha CMIT: @\u2068yushh\u2069 ok I'll do that
"""


def test_extract_two_tasks():

    messages = parse_whatsapp_chat(SAMPLE_CHAT)
    tasks = extract_tasks(messages)

    assert len(tasks) == 2


def test_first_task_assignment():

    messages = parse_whatsapp_chat(SAMPLE_CHAT)
    tasks = extract_tasks(messages)

    task = tasks[0]

    assert task["assigned_to"] == "yushh"
    assert task["assigned_by"] == "Maroosha CMIT"

    assert task["deadline"] == "2026-12-30"

    assert task["confirmation"] == "accepted"


def test_second_task_assignment():

    messages = parse_whatsapp_chat(SAMPLE_CHAT)
    tasks = extract_tasks(messages)

    task = tasks[1]

    assert task["assigned_to"] == "Maroosha CMIT"
    assert task["assigned_by"] == "yushh"

    assert task["deadline"] == "2026-12-29"

    assert task["confirmation"] == "accepted"


def test_acknowledgements_do_not_create_tasks():

    messages = parse_whatsapp_chat(SAMPLE_CHAT)
    tasks = extract_tasks(messages)

    # Only two tasks, not four messages classified as tasks.
    assert len(tasks) == 2


def test_task_titles():

    messages = parse_whatsapp_chat(SAMPLE_CHAT)
    tasks = extract_tasks(messages)

    assert "login and registration ui" in tasks[0]["title"].lower()

    assert "database schema" in tasks[1]["title"].lower()
