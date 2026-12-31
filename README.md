# ChatTask

Turns an exported WhatsApp group chat (`.txt`) into a list of tasks. 

For each task it shows the title, assignee, assigner, deadline and confirmation status.

## Features

- Upload a WhatsApp export (Android or iOS format)
- Finds direct requests, `@mentions`, self-commitments and unassigned instructions
- Reads deadlines such as “tomorrow”, “by 2 January” or “kal tak”
- Marks a task accepted when the assignee confirms it
- Handles English with rules, and uses an AI model for unclear and Roman Urdu messages
- “Why this task?” shows the source message with its surrounding messages
- Review flagged tasks, dismiss wrong ones and filter by person

## Architecture

```text
React upload → FastAPI → Parser → English rules → AI (unclear messages) → Checks → Results
```

| File | Role |
|---|---|
| `nlp-service/app/main.py` | API endpoints |
| `nlp-service/app/parser.py` | Splits the export into time, sender and message |
| `nlp-service/app/task_extractor.py` | Rule-based task detection and deadlines |
| `nlp-service/app/hybrid_extractor.py` | Chooses messages for the AI and checks its answers |
| `nlp-service/app/llm_extractor.py` | Calls Google Gemini or OpenRouter |
| `client/src/pages/Dashboard.jsx` | User interface |

The rules read every message. The AI receives unclear and Roman Urdu messages with a little context, or every message if the chat is largely Roman Urdu (up to 240 messages to check per upload). Code rejects owners who are not supported by the chat and calculates the dates. If the AI fails, the app shows a warning.

**Tech stack:** Python 3.12, FastAPI, React, Vite, Tailwind CSS.

## Setup

### Backend

```bash
cd nlp-service
python -m venv venv
source venv/Scripts/activate   # Git Bash on Windows; use venv/bin/activate on macOS or Linux
pip install -r requirements.txt
```

Create `nlp-service/.env`. Both keys are optional; without them only the English rules run.

```text
GEMINI_API_KEY=your-key
OPENROUTER_API_KEY=your-key
```

```bash
python -m uvicorn app.main:app --reload
```

### Frontend

```bash
cd client
npm install
npm run dev
```

Open `http://localhost:5173`.

For deployment, set `VITE_API_URL` (frontend) to the backend address and `ALLOWED_ORIGINS` (backend) to the frontend address.

## API

`POST /extract-tasks-ai` accepts a `.txt` file and returns the tasks and processing information.

## Tests

```bash
cd nlp-service
python -m pytest -q
```

The tests do not call the AI services.

## Limitations

- Tasks can be missed, duplicated or wrongly extracted, especially in long, informal or Roman Urdu chats.
- Free AI services have rate limits and can be slow or unavailable.
- AI-written titles should be checked against the source message.
- Review choices are not saved, and task completion is not tracked.
- There is no login, so a public deployment can be used by anyone with the link.

## Privacy

With an API key set, selected messages (or the whole chat) are sent to Google or OpenRouter. Free tiers may use this data to improve their services. Use made-up chats, or get everyone’s permission first.
