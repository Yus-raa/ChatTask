"""
Rule-based task extraction.

A message is split into clauses, and each clause is classified on its own.
A task needs positive evidence: a named or mentioned person being asked to act,
a first-person commitment, or an imperative. Nothing is inherited from
earlier messages.
"""
import re
from datetime import datetime, timedelta


# --------------------------------------------------
# 1. Vocabulary
# --------------------------------------------------

TASK_VERBS = [
    "take a look", "take over", "take them over", "take it over", "hand over",
    "look into", "work on", "set up", "create", "develop", "build", "complete",
    "finish", "prepare", "review", "update", "fix", "design", "implement",
    "submit", "check", "handle", "investigate", "analyze", "analyse",
    "troubleshoot", "research", "resolve", "coordinate", "test", "write",
    "document", "suggest", "improve", "deploy", "organize", "verify",
    "inspect", "monitor", "include", "add", "remove", "delete", "send",
    "share", "push", "list", "confirm", "report", "explain", "configure",
    "install", "connect", "revise", "mark", "assign", "merge",
]

VERB = (
    r"(?:" + "|".join(re.escape(v) for v in sorted(TASK_VERBS, key=len, reverse=True))
    + r")(?![\w'-])"
)
VERB_START = re.compile(r"^" + VERB, re.IGNORECASE)

# Words that open a sentence but are never part of the instruction.
INTRO = re.compile(
    r"^(?:(?:okay|ok|great|yes|yeah|actually|well|sure|alright|right|thanks|"
    r"thank you|good|got it|also|and|so|now|just|for now|small change)"
    r"(?![\w'])[\s,!.:;-]*)+",
    re.IGNORECASE,
)

POLITE = re.compile(
    r"^(?:(?:please|plz|pls|kindly|can you|could you|don't forget to|now|also|just)"
    r"(?![\w'])[\s,]*)+",
    re.IGNORECASE,
)
HAS_POLITE = re.compile(r"^(?:please|plz|pls|kindly|can you|could you)\b", re.IGNORECASE)

NOT_NAMES = {
    "please", "plz", "kindly", "team", "everyone", "everybody", "guys", "all",
    "someone", "anyone", "we", "i", "you", "they", "he", "she", "it", "yes",
    "no", "okay", "ok", "thanks", "great", "good", "sure", "hello", "hi",
    "morning", "reminder", "note", "update", "also", "now", "today",
    "tomorrow", "monday", "tuesday", "wednesday", "thursday", "friday",
    "saturday", "sunday", "should i", "product", "actually", "well", "alright",
    "finally", "next", "first", "then",
}

COMMITMENT = re.compile(
    r"\b(?:i'll|i will|i can|i shall|i am going to|i'm going to|let me)\s+"
    r"(?:(?:also|just|then)\s+)?",
    re.IGNORECASE,
)

REMINDER = re.compile(r"^(?:reminder|announcement|fyi)\b\s*:", re.IGNORECASE)

# Progress and completion reports that happen to begin with a task word.
REPORT = re.compile(
    r"^(?:create and read|update and delete|(?:report|build|design|test|review|"
    r"list|document|update|deploy)\b(?!\s+(?:the|a|an|this|that|these|my|our|"
    r"your|whether|if)\b)[\w\s-]{0,40}?\b(?:is|are|has|have|was|were|looks?|went|seems?|failed|passed)\b)"
    r"|\b(?:fixed|tested|completed|pushed|passed)(?:\s+and\s+\w+ed)?\s*$",
    re.IGNORECASE,
)

# Housekeeping about the status of an existing task, not new work.
ADMIN = re.compile(
    r"^(?:mark\b.*\b(?:completed?|resolved|done)$"
    r"|keep\b.*\bin progress\b"
    r"|revise\b.*\bdeadline\b"
    r"|include (?:that|this) in your\b)",
    re.IGNORECASE,
)

# Announcing that you will coordinate is not a work item.
COORDINATION = re.compile(
    r"\bkeep track of\b|^organi[sz]e\b.*\bwork\b", re.IGNORECASE
)

PRONOUN_TAIL = re.compile(
    r"^[a-z]+(?: (?:into|on|over|up))? (?:it|them|this|that)(?: over)?$|"
    r"^take (?:it|them|this) over\b",
    re.IGNORECASE,
)

ACK_START = re.compile(
    r"^(?:sure|okay|ok|yes|yep|alright|got it|will do)(?![\w'])", re.IGNORECASE
)
PURE_ACK = re.compile(
    r"^(?:(?:sure|okay|ok|yes|yep|alright|got it|will do|noted|done)[\s,!.:-]*)*"
    r"(?:(?:i'll|i will|i can|i shall) (?:do|handle|take care of|update|fix|"
    r"check|take|work on|add) (?:it|that|this)(?: to my work)?)?[\s.!]*$",
    re.IGNORECASE,
)
ACK_WINDOW = 6  # how many messages back an acknowledgement may refer


# --------------------------------------------------
# 2. Deadlines (only from the task's own message)
# --------------------------------------------------

WEEKDAYS = ["monday", "tuesday", "wednesday", "thursday", "friday",
            "saturday", "sunday"]
MONTHS = ["january", "february", "march", "april", "may", "june", "july",
          "august", "september", "october", "november", "december"]
_DATE = (
    r"today(?!'s)|tonight|tomorrow(?:\s+(?:morning|afternoon|evening|night))?|"
    r"(?:(?:next|this)\s+)?(?:" + "|".join(WEEKDAYS) + r")|"
    r"\d{1,2}(?:st|nd|rd|th)?\s+(?:" + "|".join(MONTHS) + r")(?:\s+\d{4})?|"
    r"(?:" + "|".join(MONTHS) + r")\s+\d{1,2}(?:st|nd|rd|th)?(?:,?\s+\d{4})?"
)
_TIME = r"\d{1,2}(?::\d{2})?\s*(?:am|pm)"
DEADLINE_PATTERN = re.compile(
    r"\b(?:(?P<relation>deadline\s*(?:is|:|to)?|due(?:\s+(?:on|by|before))?|"
    r"no later than|by|before|on)\s+)?"
    r"(?P<date>" + _DATE + r")(?:\s+at\s+" + _TIME + r")?\b"
    r"|\b(?:at|by|before)\s+(?P<time>" + _TIME + r")\b",
    re.IGNORECASE,
)


def _resolve_date(text, reference):
    text = text.lower()
    if text.startswith(("today", "tonight")):
        return reference
    if text.startswith("tomorrow"):
        return reference + timedelta(days=1)

    for number, day in enumerate(WEEKDAYS):
        if text.endswith(day):
            ahead = (number - reference.weekday()) % 7
            if ahead == 0 and not text.startswith("this"):
                ahead = 7
            return reference + timedelta(days=ahead)

    month = next(i for i, m in enumerate(MONTHS, 1) if m in text)
    numbers = [int(n) for n in re.findall(r"\d+", text)]
    day = next(n for n in numbers if n <= 31)
    year = next((n for n in numbers if n > 31), None)
    try:
        result = reference.replace(year=year or reference.year, month=month, day=day)
        if year is None and result < reference:
            result = result.replace(year=reference.year + 1)
    except ValueError:
        return None  # e.g. "31 February"
    return result


def extract_deadline(message, message_timestamp):
    match = DEADLINE_PATTERN.search(message)
    if not match:
        return None, None

    time_only = match.group("time")
    deadline_text = f"at {time_only}" if time_only else match.group("date").strip()

    try:
        reference = datetime.fromisoformat(message_timestamp).date()
    except (ValueError, TypeError):
        return None, deadline_text

    # A bare clock time means the day the message was sent.
    result = reference if time_only else _resolve_date(deadline_text, reference)
    if result is None:
        return None, deadline_text

    if (match.group("relation") or "").strip().lower() == "before":
        result -= timedelta(days=1)

    return result.isoformat(), deadline_text


# --------------------------------------------------
# 3. Names and mentions
# --------------------------------------------------

MENTION = re.compile(r"(?<!\w)@(?:\u2068(.*?)\u2069|([^\s,:;]+))")


def get_participants(messages):
    return sorted(
        {m["sender"] for m in messages if not m.get("is_system_message")},
        key=len, reverse=True,
    )


def match_participant(name, participants):
    """Return the real participant for a full or unique first name, else None."""
    if not isinstance(name, str) or not name.strip():
        return None
    wanted = name.replace("\u2068", "").replace("\u2069", "").strip(" @").casefold()
    for person in participants:
        if person.casefold() == wanted:
            return person
    firsts = [p for p in participants if p.split()[0].casefold() == wanted]
    return firsts[0] if len(firsts) == 1 else None


def mark_mentions(message, participants):
    """Exports may lack the invisible markers: "@Maroosha CMIT please ..."."""
    for person in participants:
        message = re.sub(
            r"(?<!\w)@" + re.escape(person) + r"(?!\w)",
            lambda _: f"@\u2068{person}\u2069", message, flags=re.IGNORECASE,
        )
    return message


def extract_mentions(message, participants=()):
    found = MENTION.findall(mark_mentions(message, participants))
    return [(a or b).strip(" .!?") for a, b in found if (a or b).strip()]


def clean_message(message):
    """Remove mention markup and normalise apostrophes and spacing."""
    message = MENTION.sub("", message).replace("\u2019", "'")
    return re.sub(r"[ \t]+", " ", message).strip()


def _split_clauses(message):
    parts = re.split(r"(?<=[.!?;])\s+|\n+", message)
    return [p.strip() for p in parts if p.strip()]


def _find_named(clause, participants):
    """
    "Name, please ..." / "Name please ..." / "Name, <verb> ..." /
    "Name will <verb>". Returns (assignee, instruction) or (None, None).
    """
    names = [re.escape(p) for p in participants]
    names += [re.escape(p.split()[0]) for p in participants if " " in p]
    known = "|".join(sorted(names, key=len, reverse=True)) or r"(?!)"

    patterns = [
        rf"^(?P<name>{known})(?!\w)(?:\s*[,:-]\s*|\s+(?=(?:please|plz|pls|kindly|can you|could you)\b))",
        rf"^(?P<name>{known})\s+(?:will|should)\s+(?=(?P<third>{VERB}))",
        # Someone who has not spoken yet: require "Name, ..."
        r"^(?P<name>(?-i:[A-Z][a-z'-]+(?: [A-Z][a-z'-]+)?))\s*,\s*",
    ]
    for pattern in patterns:
        match = re.match(pattern, clause, re.IGNORECASE)
        if not match:
            continue
        raw = match.group("name")
        if raw.casefold() in NOT_NAMES or VERB_START.match(raw):
            continue
        rest = POLITE.sub("", clause[match.end():])
        if VERB_START.match(rest):
            return match_participant(raw, participants) or raw, rest
    return None, None


# --------------------------------------------------
# 4. Classify one message
# --------------------------------------------------

def find_task_candidates(message, sender="", participants=()):
    """
    Return the tasks stated in one message, at most one per owner.
    Follow-up clauses for the same owner are merged into the first task.
    """
    message = mark_mentions(message, participants)
    mentions = extract_mentions(message)
    mentioned = (
        match_participant(mentions[0], participants) or mentions[0]
        if mentions else None
    )
    text = clean_message(message)
    if not text or REMINDER.match(text):
        return []

    clauses = _split_clauses(text)
    found = {}

    for position, clause in enumerate(clauses):
        body = INTRO.sub("", clause)
        name, instruction = _find_named(body, participants)
        kind = "direct_assignment"

        if not name:
            is_question = clause.endswith("?") and not re.match(
                r"^(?:please|plz|pls|kindly|can you|could you)\b", body, re.IGNORECASE)
            commitment = COMMITMENT.search(body)

            if commitment and not is_question:
                rest = body[commitment.end():]
                conditional = re.search(r"\bif\b", rest, re.IGNORECASE)
                trivial = re.search(r"\bin a (?:few )?(?:minutes?|bit)\b", rest)
                offer = (commitment.group().lower().startswith("i can")
                         and re.search(r"\b(?:once|when)\b", rest, re.IGNORECASE))
                if (conditional or trivial or offer
                        or not re.match(rf"(?:{VERB}|do\b)", rest, re.IGNORECASE)):
                    continue
                instruction, kind = rest, "self_commitment"
            else:
                polite = bool(HAS_POLITE.match(body))
                rest = POLITE.sub("", body)
                if not VERB_START.match(rest) or (is_question and not (polite and mentioned)):
                    continue
                if not polite and REPORT.search(rest.rstrip(" .!")):
                    continue
                instruction = rest
                name = mentioned
                kind = "direct_assignment" if mentioned else "unassigned"

        instruction = re.sub(
            r",?\s*(?:and )?then mark\b.*$|\s+before marking\b.*$", "",
            instruction, flags=re.IGNORECASE)
        bare = instruction.rstrip(" .!?")
        if ADMIN.match(bare) or COORDINATION.search(bare):
            continue

        # "Hamza, set up X. Please finish it by Friday." is one task.
        if kind == "unassigned" and any(
                c["assignment_type"] == "direct_assignment" for c in found.values()):
            continue

        owner = sender if kind == "self_commitment" else name
        if owner not in found:
            found[owner] = {
                "instruction": instruction,
                "assigned_to": owner,
                "assignment_type": kind,
                "clause": clause,
                "position": position,
                "context": clauses[position - 1] if position else None,
            }

    return list(found.values())


def get_task_instruction(message, sender="", participants=()):
    candidates = find_task_candidates(message, sender, participants)
    return candidates[0] if candidates else None


def is_task_message(message):
    return get_task_instruction(message) is not None


# --------------------------------------------------
# 5. Titles
# --------------------------------------------------

def _clean_title(instruction):
    title = DEADLINE_PATTERN.sub("", instruction)
    title = re.split(r"(?<=[.!?;])\s+", title)[0]
    title = re.sub(
        r"\b(?:high|medium|low)\s+priority\b|\bas planned\b|\bas well\b|"
        r"\bfor now\b|(?<=screen) too\b",
        "", title, flags=re.IGNORECASE)
    title = re.sub(r"\s+", " ", title).strip(" .,!?:;-")
    return title[:1].upper() + title[1:]


def extract_task_title(candidate):
    title = _clean_title(candidate["instruction"])
    # "Add it" is meaningless alone. Quote the sentence before it from the
    # SAME message rather than guessing what "it" refers to.
    if PRONOUN_TAIL.match(title.split(" (")[0]) and candidate.get("context"):
        context = INTRO.sub("", candidate["context"]).strip(" .!?")
        context = re.sub(r"^\w+,\s*(?:(?:please|plz|kindly)\s+)?", "", context)
        context = context[:1].upper() + context[1:]
        if context:
            title = f"{title} ({context})"
    return title


# --------------------------------------------------
# 6. Acknowledgements
# --------------------------------------------------

STOPWORDS = {"the", "and", "for", "with", "this", "that", "them", "our", "your",
             "all", "into", "from", "to", "of", "in", "on", "it", "is", "do"}


def _content_words(text):
    return {w for w in re.findall(r"[a-z]+", text.lower())
            if len(w) > 1 and w not in STOPWORDS}


def is_generic_acknowledgement(message):
    text = clean_message(message)
    return bool(text) and bool(PURE_ACK.match(text))


def _pending_task(tasks, sender, index):
    for task in reversed(tasks):
        if (
            task["assigned_to"] == sender
            and task["confirmation"] == "awaiting"
            and index - task["source_message_index"] <= ACK_WINDOW
        ):
            return task
    return None


def _accept(task, text, index):
    task["confirmation"] = "accepted"
    task["confirmation_message"] = text
    task["confirmation_message_index"] = index


def update_confirmation(tasks, sender, text, index):
    task = _pending_task(tasks, sender, index)
    if task:
        _accept(task, text, index)


# --------------------------------------------------
# 7. Main extraction
# --------------------------------------------------

def extract_tasks(messages):
    tasks = []
    participants = get_participants(messages)

    for index, message in enumerate(messages):
        if message.get("is_system_message"):
            continue

        sender = message["sender"]
        text = message["message"]

        if is_generic_acknowledgement(mark_mentions(text, participants)):
            update_confirmation(tasks, sender, text, index)
            continue

        candidates = find_task_candidates(text, sender, participants)
        pending = _pending_task(tasks, sender, index)
        starts_as_reply = bool(ACK_START.match(clean_message(mark_mentions(text, participants))))

        # "Got it. I'll start with ..." / "Yes, I'll take the tests."
        if pending and starts_as_reply and not candidates:
            _accept(pending, text, index)
            continue

        full_text = clean_message(mark_mentions(text, participants))

        # "Name, can you add it?" then "Yes, I'll create a chart." is one task.
        if (
            pending
            and len(candidates) == 1
            and candidates[0]["assignment_type"] == "self_commitment"
            and re.match(r"(?:yes|sure)\b", full_text, re.IGNORECASE)
            and pending["source_message_index"] == index - 1
            and re.search(r"\b(?:can|could) you\b[^.!]*\?", pending["source_message"], re.IGNORECASE)
        ):
            if PRONOUN_TAIL.match(pending["title"].split(" (")[0]):
                pending["title"] = extract_task_title(candidates[0])
            _accept(pending, text, index)
            continue

        for number, candidate in enumerate(candidates):
            # A commitment restating the sender's pending task accepts it.
            if candidate["assignment_type"] == "self_commitment" and pending:
                shared = _content_words(candidate["instruction"]) & _content_words(pending["title"])
                if len(shared) >= 2:
                    _accept(pending, text, index)
                    continue

            title = extract_task_title(candidate)
            if not title:
                continue
            
            # "I'll look into it" alone says nothing: quote the message just
            # before it, if someone else sent it. Owner and date are unchanged.
            previous = messages[index - 1] if index else None
            if (
                candidate["assignment_type"] == "self_commitment"
                and PRONOUN_TAIL.match(title)
                and previous
                and not previous.get("is_system_message")
                and previous["sender"] != sender
            ):
                topic = clean_message(previous["message"]).strip(" .!?")
                if 0 < len(topic) <= 100:
                    title = f"{title} (re: {topic})"

            # Deadline scope: from this task's clause up to the next task's,
            # otherwise a sentence in this message that says "deadline".
            clauses = _split_clauses(full_text)
            start = candidate["position"]
            end = (candidates[number + 1]["position"]
                   if number + 1 < len(candidates) else len(clauses))
            scope = [c for i, c in enumerate(clauses[start:end])
                     if i == 0 or re.match(r"(?:deadline|due|please)\b", INTRO.sub("", c), re.I)]
            scope += [c for c in clauses if re.search(r"\bdeadline\b", c, re.I)]

            deadline, deadline_text = None, None
            for clause in scope:
                deadline, deadline_text = extract_deadline(clause, message.get("timestamp"))
                if deadline_text:
                    break

            assigned_to = candidate["assigned_to"]

            # The same person repeating a promise: keep only the newer one.
            if candidate["assignment_type"] == "self_commitment":
                words = _content_words(title.partition(" ")[2])
                tasks[:] = [
                    old for old in tasks
                    if not (
                        old["assignment_type"] == "self_commitment"
                        and old["assigned_to"] == assigned_to
                        and old["deadline"] is None
                        and index - old["source_message_index"] <= ACK_WINDOW
                        and len(words & _content_words(old["title"].partition(" ")[2])) >= 2
                    )
                ]
            kind = candidate["assignment_type"]

            if assigned_to and deadline:
                confidence = 0.95
            elif assigned_to:
                confidence = 0.85
            elif deadline:
                confidence = 0.65
            else:
                confidence = 0.50

            tasks.append({
                "title": title,
                "assigned_to": assigned_to,
                "assigned_by": None if kind == "self_commitment" else sender,
                "assignment_type": kind,
                "deadline": deadline,
                "deadline_text": deadline_text,
                "status": "pending",
                "confirmation": (
                    "accepted" if kind == "self_commitment"
                    else "awaiting" if assigned_to
                    else "unassigned"
                ),
                "source_message": text,
                "source_message_index": index,
                "confidence": confidence,
            })

    return tasks