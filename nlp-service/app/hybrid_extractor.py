"""
Rules first, AI only where rules cannot cope.

The English rules in task_extractor.py read every message. The AI sees only
messages in Roman Urdu or English that the rules find unclear, plus a little
context. Its answers are checked before they are used.
"""
import re
from concurrent.futures import ThreadPoolExecutor, wait
from datetime import datetime, timedelta

from app import llm_extractor
from app.llm_extractor import LLMExtractionError, request_tasks, setting
from app.task_extractor import (
    ACK_WINDOW, extract_deadline, extract_mentions, extract_tasks,
    get_participants, match_participant,
)

CHUNK = 60         # unclear messages per request
MAX_REQUESTS = 4   # per upload, so one chat cannot empty the daily quota
BEFORE, AFTER = 2, 2   # neighbouring messages sent as context

# Words that are common in Roman Urdu and not English words.
ROMAN_URDU = re.compile(
    r"\b(?:kar|karo|karna|karni|karen|karein|kardo|kardena|karunga|karungi|karta|"
    r"karti|krna|krdo|kro|bhej|bhejo|bhejna|dena|dega|degi|dunga|dungi|hai|hain|"
    r"hun|hoon|kal|aaj|parson|tak|yar|yaar|koi|bana|banao|banana|dekh|lena|lunga|"
    r"lungi|chahiye|theek|thik|acha|nahi|nai|mera|meri|apna|pehle|aap|mujhe|wala|"
    r"raha|rahi|gaya|gayi|diya|liya|hoga|hogi|jaye|jayega|"
    r"kr|krti|krty|krta|krni|krne|kry|krein|kryn|krlo|hy|hyn|ny|nhi|kl|gy|gi|"
    r"dy|dyn|dein|dety|lety|leti|lein|pehly|phir|bta|btao|bhi|kia|kya|kyun|"
    r"mein|mn|hum|sy|py)\b",
    re.IGNORECASE,
)
# English that hints at work without being a clear request.
UNCLEAR = re.compile(
    r"\b(?:someone|somebody|make sure|needs? to be|has to be|have to be)\b",
    re.IGNORECASE,
)
VAGUE_TITLE = re.compile(
    r"^\w+(?: (?:into|on|over|up))? (?:it|them|this|that)\b", re.IGNORECASE
)


def mostly_roman_urdu(messages):
    spoken = [m["message"] for m in messages if not m.get("is_system_message")]
    hits = sum(bool(ROMAN_URDU.search(text)) for text in spoken)
    return len(spoken) > 0 and hits / len(spoken) >= 0.3


def unclear_messages(messages, rule_tasks):
    """Indexes the rules cannot be trusted with."""
    spoken = [i for i, m in enumerate(messages) if not m.get("is_system_message")]
    # In a chat that is largely Roman Urdu, no spelling list is complete,
    # so the AI checks every message.
    if mostly_roman_urdu(messages):
        return spoken

    found = {t["source_message_index"] for t in rule_tasks
             if VAGUE_TITLE.match(t["title"]) and "(" not in t["title"]}
    with_task = {t["source_message_index"] for t in rule_tasks}
    for i, message in enumerate(messages):
        if message.get("is_system_message"):
            continue
        text = message["message"]
        if ROMAN_URDU.search(text) or (i not in with_task and UNCLEAR.search(text)):
            found.add(i)
    return sorted(found)


def deadline_from_words(words, timestamp):
    """Code, not the model, turns "kal" or "Friday se pehle" into a date."""
    text = words.lower()
    before = bool(re.search(r"\bse (?:pehle|pehlay|phle)\b|\bbefore\b", text))
    for pattern, english in (
        (r"\b(?:aaj|aj)\b", "today"), (r"\bkal\b", "tomorrow"),
        (r"\b(?:jumma|juma|jumay)\b", "friday"), (r"\b(?:peer|pir)\b", "monday"),
        (r"\b(?:itwar|itwaar)\b", "sunday"),
    ):
        text = re.sub(pattern, english, text)
    text = re.sub(r"\bbefore\b", "", text)

    if re.search(r"\b(?:parson|parso)\b", text):
        try:
            day = datetime.fromisoformat(timestamp).date() + timedelta(days=2)
        except (TypeError, ValueError):
            return None
    else:
        found = extract_deadline(text, timestamp)[0]
        if not found:
            return None
        day = datetime.fromisoformat(found).date()

    return (day - timedelta(days=1) if before else day).isoformat()


def number(value):
    return value if type(value) is int else None


def check_owner(name, message, participants):
    """
    Keep a name only if it belongs to a real participant AND that person sent
    the message or is named in it. Nothing is carried over from elsewhere.
    """
    person = match_participant(name, participants)
    if not person:
        return None
    text = message["message"]
    mentioned = [match_participant(m, participants)
                 for m in extract_mentions(text, participants)]
    named = re.search(rf"(?<!\w){re.escape(person.split()[0])}(?!\w)", text, re.I)
    return person if person == message["sender"] or named or person in mentioned else None


def build_task(item, messages, participants, new_range):
    """Return a safe task, or None if the item cannot be tied to the chat."""
    index = number(item.get("message_number"))
    title = item.get("title")
    if index not in new_range or not isinstance(title, str):
        return None
    message = messages[index]
    title = title.strip()
    if message.get("is_system_message") or not 0 < len(title) <= 120:
        return None

    owner = check_owner(item.get("assigned_to"), message, participants)
    own = owner == message["sender"]

    words = item.get("deadline_words")
    deadline = None
    if isinstance(words, str) and words.strip().lower() in message["message"].lower():
        words = words.strip()
        deadline = deadline_from_words(words, message.get("timestamp"))
    else:
        words = None

    reply = number(item.get("accepted_message_number"))
    accepted_by_reply = (
        owner and not own and reply is not None
        and index < reply <= index + ACK_WINDOW and reply < len(messages)
        and messages[reply]["sender"] == owner
    )

    task = {
        "title": title,
        "assigned_to": owner,
        "assigned_by": None if own else message["sender"],
        "assignment_type": ("self_commitment" if own
                            else "direct_assignment" if owner else "unassigned"),
        "deadline": deadline,
        "deadline_text": words,
        "status": "pending",
        "confirmation": ("accepted" if own or accepted_by_reply
                         else "awaiting" if owner else "unassigned"),
        "source_message": message["message"],
        "source_message_index": index,
        "confidence": 0.8 if owner else 0.5,
        "extraction_method": "ai",
    }
    if accepted_by_reply:
        task["confirmation_message"] = messages[reply]["message"]
        task["confirmation_message_index"] = reply
    return task


def ask_about(messages, targets):
    """Send one batch of unclear messages with their neighbours."""
    wanted = {j for i in targets for j in range(i - BEFORE, i + AFTER + 1)}
    lines = [
        f"{i} | {m['sender']}: {' '.join(m['message'].split())}"
        for i, m in enumerate(messages)
        if i in wanted and not m.get("is_system_message")
    ]
    return request_tasks(lines)


def ask_all(messages, batches):
    """Run the batches together and stop waiting at the time limit."""
    pool = ThreadPoolExecutor(max_workers=len(batches))
    futures = [pool.submit(ask_about, messages, batch) for batch in batches]
    done, _ = wait(futures, timeout=llm_extractor.BUDGET_SECONDS)
    pool.shutdown(wait=False, cancel_futures=True)

    replies = []
    for future in futures:
        if future not in done:
            replies.append(([], "The AI took too long."))
            continue
        try:
            replies.append((future.result(), None))
        except LLMExtractionError as error:
            replies.append(([], str(error)))
    return replies


def result(tasks, available, error, skip_reason=None):
    return {
        "tasks": tasks,
        "llm_candidates": [],
        "llm_available": available,
        "llm_error": error,
        "llm_skipped": skip_reason is not None,
        "llm_skip_reason": skip_reason,
    }


# Words that do not say what the work is.
EMPTY_WORDS = {
    "this", "that", "these", "those", "it", "them", "one", "ones", "some",
    "please", "plz", "pls", "here", "there", "too", "also", "me", "us", "now",
    "the", "a", "an", "details", "bro", "guys", "just", "all",
}


def says_nothing(task):
    """An unowned "Add this one" or "Share" gives nobody anything to do."""
    if task["assigned_to"]:
        return False
    words = re.findall(r"[a-z]+", task["title"].lower())[1:]  # skip the verb
    return all(word in EMPTY_WORDS for word in words)


def drop_unreliable(tasks, mostly_urdu):
    """
    The English rules often mistake Roman Urdu for an instruction ("Share krti
    hun"). Without an owner or an AI check, such a task is not shown.
    """
    return [t for t in tasks
            if t.get("extraction_method") == "ai" or t["assigned_to"]
            or not (mostly_urdu or ROMAN_URDU.search(t["source_message"]))]


def add_context(tasks, messages):
    """Attach the messages around each task, for the "Why this task?" panel."""
    spoken = [i for i, m in enumerate(messages) if not m.get("is_system_message")]
    for task in tasks:
        at = spoken.index(task["source_message_index"])
        task["context"] = [
            {"sender": messages[i]["sender"], "message": messages[i]["message"],
             "is_source": i == task["source_message_index"]}
            for i in spoken[max(0, at - 2):at + 2]
        ]


def extract_hybrid_tasks(messages):
    output = find_tasks(messages)
    add_context(output["tasks"], messages)
    return output


def find_tasks(messages):
    rule_tasks = extract_tasks(messages)
    unclear = unclear_messages(messages, rule_tasks)
    rule_tasks = drop_unreliable(rule_tasks, mostly_roman_urdu(messages))
    rule_tasks = [t for t in rule_tasks if not says_nothing(t)]

    if not unclear:
        return result(rule_tasks, None, None, "The rules handled every message.")
    if not (setting("GEMINI_API_KEY") or setting("OPENROUTER_API_KEY")):
        reason = "No API key set, so only the English rules were used."
        return result(rule_tasks, False, reason, reason)

    participants = get_participants(messages)
    # If there is too much to check, prefer the newest messages.
    checked = unclear[-CHUNK * MAX_REQUESTS:]
    batches = [checked[i:i + CHUNK] for i in range(0, len(checked), CHUNK)]

    tasks, errors, seen = list(rule_tasks), [], set()
    if len(checked) < len(unclear):
        errors.append(f"{len(unclear) - len(checked)} older messages were not checked by the AI.")

    for batch, (items, error) in zip(batches, ask_all(messages, batches)):
        if error:
            errors.append(error)   # keep the rule results for these messages
            continue

        answers = {}
        for item in items:
            task = build_task(item, messages, participants, set(batch))
            if task:
                key = (task["source_message_index"], task["assigned_to"],
                       task["title"].lower())
                if key not in seen:
                    seen.add(key)
                    answers.setdefault(task["source_message_index"], []).append(task)

        # The AI's answer replaces the rules' answer. Its silence removes a
        # rule task only for Roman Urdu, which the rules cannot judge.
        replaced = set(answers) | {
            i for i in batch if ROMAN_URDU.search(messages[i]["message"])}
        tasks = [t for t in tasks if t["source_message_index"] not in replaced]
        tasks += [t for found in answers.values() for t in found]

    tasks = [t for t in tasks if not says_nothing(t)]
    tasks.sort(key=lambda t: t["source_message_index"])
    return result(tasks, not errors, errors[0] if errors else None)
