import pytest

from app import hybrid_extractor, llm_extractor
from app.parser import parse_whatsapp_chat, decode_chat
from app.task_extractor import extract_tasks

PEOPLE = ["Ayesha", "Bilal", "Hamza", "Usman", "Sara", "Maroosha CMIT"]


def run(*lines):
    """lines are (sender, text). Everyone says hello first."""
    chat = [f"28/12/2026, 09:00 - {name}: hello" for name in PEOPLE]
    chat += [f"28/12/2026, 10:{i:02d} - {s}: {t}" for i, (s, t) in enumerate(lines)]
    return extract_tasks(parse_whatsapp_chat("\n".join(chat)))


@pytest.mark.parametrize("text", [
    "Good morning everyone! Let's use this group to coordinate our project.",
    "Morning! I'll organize today's work and keep track of the tasks.",
    "I sent Bilal the list of components needing test IDs.",
    "Database schema review is complete. I have added suggestions to the document.",
    "Deployment guide is complete. I included the section but no secret values.",
    "Can someone check whether we need pagination in the product list?",
    "Hamza, any update on the validation bug?",
    "Should I prepare the deployment guide too?",
    "Reminder: final review meeting at 11 AM today.",
    "Report export issue fixed and tested.",
    "Create and read routes are working. Update and delete are remaining.",
    "Automated API tests are added and passing. Product CRUD is complete.",
    "Great, Sara. Mark the schema review as completed.",
    "I can review the guide if needed.",
    "Sure, I'll do that.",
    "Test results look good.",
    "Build failed again.",
])
def test_not_a_task(text):
    assert run(("Ayesha", text)) == []


@pytest.mark.parametrize("text, owner, title", [
    ("Hamza, please set up the Express server.", "Hamza", "Set up the Express server"),
    ("Hamza please set up the server", "Hamza", "Set up the server"),
    ("Bilal, kindly fix the navigation.", "Bilal", "Fix the navigation"),
    ("Yes, Usman, please prepare a deployment guide.", "Usman", "Prepare a deployment guide"),
    ("We need a demo. Usman, please prepare 5 slides.", "Usman", "Prepare 5 slides"),
    ("Small change: Bilal, please hand over the tests to Sara.", "Bilal", "Hand over the tests to Sara"),
    ("@Maroosha CMIT plz review the schema", "Maroosha CMIT", "Review the schema"),
])
def test_direct_assignment(text, owner, title):
    [task] = run(("Ayesha", text))
    assert (task["assigned_to"], task["title"]) == (owner, title)
    assert task["assignment_type"] == "direct_assignment"


@pytest.mark.parametrize("text, title", [
    ("Okay, I'll check the environment variables.", "Check the environment variables"),
    ("Great. I'll work on the dashboard layout.", "Work on the dashboard layout"),
    ("Yes, I'll create a chart.", "Create a chart"),
    ("A category is missing. I'll document the schema changes.", "Document the schema changes"),
    ("Routes now work. I\u2019ll test the API responses.", "Test the API responses"),
])
def test_self_commitment(text, title):
    [task] = run(("Sara", text))
    assert (task["assigned_to"], task["title"], task["confirmation"]) == ("Sara", title, "accepted")


@pytest.mark.parametrize("text", [
    "Review the slides.", "Fix the report export issue.",
    "Update the empty-state wording today.",
])
def test_imperative_has_no_owner(text):
    [task] = run(("Ayesha", text))
    assert task["assigned_to"] is None and task["assigned_by"] == "Ayesha"


def test_unrelated_ack_does_not_accept_old_task():
    lines = [("Ayesha", "Hamza, please set up the server.")]
    lines += [("Bilal", "nice")] * 8 + [("Hamza", "Sure.")]
    assert run(*lines)[0]["confirmation"] == "awaiting"


def test_follow_up_sentence_stays_one_task():
    [task] = run(("Ayesha", "Hamza, set up the server. Please finish it by 31 December."))
    assert (task["assigned_to"], task["deadline"]) == ("Hamza", "2026-12-31")


@pytest.mark.parametrize("phrase, expected", [
    ("today", "2026-12-28"), ("tomorrow", "2026-12-29"),
    ("by tomorrow evening", "2026-12-29"), ("by Friday", "2027-01-01"),
    ("before Friday", "2026-12-31"), ("by 2 January", "2027-01-02"),
    ("by 30 December", "2026-12-30"), ("at 5 PM", "2026-12-28"),
    ("by 31 February", None), ("soon", None),
])
def test_deadlines(phrase, expected):
    [task] = run(("Ayesha", f"Bilal, please fix the chart {phrase}."))
    assert task["deadline"] == expected


def test_parser_ios_us_dates_and_encodings():
    [m] = parse_whatsapp_chat("\u200e[28/12/2026, 10:15:00\u202fAM] Ali Khan: Fix it")
    assert (m["sender"], m["timestamp"]) == ("Ali Khan", "2026-12-28T10:15:00")
    us = parse_whatsapp_chat("1/5/27, 9:00 AM - A: hi\n1/13/27, 9:00 AM - A: hi")
    assert us[0]["timestamp"].startswith("2027-01-05")
    assert decode_chat("caf\u00e9!".encode("cp1252")) == "caf\u00e9!"
    assert decode_chat("hi".encode("utf-16")) == "hi"


def chat(*lines):
    return parse_whatsapp_chat("\n".join(
        f"28/12/2026, 10:{i:02d} - {who}: {text}" for i, (who, text) in enumerate(lines)))


ROMAN = [("Ali", "Sara yar kal tak report bhej dena"),
         ("Sara", "theek hai kar dungi"),
         ("Bilal", "koi server check kar le")]


def ai(monkeypatch, reply):
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")
    monkeypatch.setattr(hybrid_extractor, "request_tasks", reply)
    return hybrid_extractor.extract_hybrid_tasks(chat(*ROMAN))


def item(**changes):
    return {"message_number": 0, "title": "Send the report", "assigned_to": "Sara",
            "deadline_words": "kal tak", "accepted_message_number": 1, **changes}


def test_ai_task_is_checked_and_dated_by_code(monkeypatch):
    [task] = ai(monkeypatch, lambda lines: [item()])["tasks"]
    assert (task["assigned_to"], task["deadline"], task["confirmation"]) == (
        "Sara", "2026-12-29", "accepted")


def test_ai_cannot_invent_names_dates_or_messages(monkeypatch):
    bad = [item(message_number=2, title="Check server", assigned_to="Sara",
                deadline_words="Friday"),
           item(message_number=99), item(message_number="0")]
    [task] = ai(monkeypatch, lambda lines: bad)["tasks"]
    assert (task["assigned_to"], task["deadline"]) == (None, None)


def test_ai_failure_falls_back_to_rules(monkeypatch):
    def fail(lines):
        raise llm_extractor.LLMExtractionError("busy")
    result = ai(monkeypatch, fail)
    assert result["llm_available"] is False and result["llm_error"] == "busy"


def test_bad_reply_is_an_extraction_error(monkeypatch):
    def fake_open(*args, **kwargs):
        raise TimeoutError()
    monkeypatch.setattr(llm_extractor.urllib.request, "urlopen", fake_open)
    monkeypatch.setattr(llm_extractor, "RETRY_WAIT_SECONDS", 0)
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")
    with pytest.raises(llm_extractor.LLMExtractionError):
        llm_extractor.request_tasks(["0 | Ali: hi"])


@pytest.mark.parametrize("words, expected", [
    ("aaj", "2026-12-28"), ("kal tak", "2026-12-29"), ("parson", "2026-12-30"),
    ("Friday se pehle", "2026-12-31"), ("jumma tak", "2027-01-01"),
    ("30 December se pehle", "2026-12-29"), ("jaldi", None),
])
def test_roman_urdu_dates(words, expected):
    assert hybrid_extractor.deadline_from_words(words, "2026-12-28T10:00:00") == expected


def test_busy_model_moves_to_the_next(monkeypatch):
    tried = []

    def fake(model, lines):
        tried.append(model)
        if len(tried) == 1:
            raise OSError("429")
        return []

    monkeypatch.setattr(llm_extractor, "ask_model", fake)
    monkeypatch.setenv("OPENROUTER_MODEL", "a,b")
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")
    assert llm_extractor.request_tasks(["0 | Ali: hi"]) == []
    assert tried == ["a", "b"]


def test_only_unclear_messages_reach_the_ai(monkeypatch):
    sent = []
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")
    monkeypatch.setattr(hybrid_extractor, "request_tasks",
                        lambda lines: sent.extend(lines) or [])
    lines = [("Ali", "Fix the login page.")] * 10 + [("Sara", "koi server check kar le")]
    result = hybrid_extractor.extract_hybrid_tasks(chat(*lines))
    assert len(sent) == 3 and len(result["tasks"]) == 10


def test_roman_urdu_is_not_guessed_by_english_rules():
    result = hybrid_extractor.extract_hybrid_tasks(chat(("Sara", "Share krti hun just a minute")))
    assert result["tasks"] == []
