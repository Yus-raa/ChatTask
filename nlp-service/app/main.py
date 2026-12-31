from fastapi.middleware.cors import CORSMiddleware
import time

from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.concurrency import run_in_threadpool

from app.task_extractor import extract_tasks
from app.hybrid_extractor import extract_hybrid_tasks
from app.parser import parse_whatsapp_chat, decode_chat


app = FastAPI(
    title="ChatTask NLP Service",
    description="WhatsApp conversation processing and task extraction service",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/")
def home():
    return {
        "message": "ChatTask NLP Service is running",
        "status": "healthy"
    }


@app.post("/parse-chat")
async def parse_chat(file: UploadFile = File(...)):

    if not file.filename or not file.filename.lower().endswith(".txt"):
        raise HTTPException(
            status_code=400,
            detail="Please upload a WhatsApp .txt export file."
        )

    content = await file.read()

    if not content:
        raise HTTPException(
            status_code=400,
            detail="The uploaded file is empty."
        )

    chat_text = decode_chat(content)

    messages = parse_whatsapp_chat(chat_text)

    if not messages:
        raise HTTPException(
            status_code=422,
            detail="No WhatsApp messages could be identified."
        )

    return {
        "success": True,
        "total_messages": len(messages),
        "messages": messages
    }


@app.post("/extract-tasks")
async def extract_chat_tasks(file: UploadFile = File(...)):

    if not file.filename or not file.filename.lower().endswith(".txt"):
        raise HTTPException(
            status_code=400,
            detail="Please upload a WhatsApp .txt export file."
        )

    content = await file.read()

    if not content:
        raise HTTPException(
            status_code=400,
            detail="The uploaded file is empty."
        )

    chat_text = decode_chat(content)

    messages = parse_whatsapp_chat(chat_text)

    if not messages:
        raise HTTPException(
            status_code=422,
            detail="No WhatsApp messages could be identified."
        )

    tasks = extract_tasks(messages)

    return {
        "success": True,
        "total_messages": len(messages),
        "total_tasks": len(tasks),
        "tasks": tasks
    }


@app.post("/extract-tasks-ai")
async def extract_chat_tasks_ai(file: UploadFile = File(...)):

    if not file.filename or not file.filename.lower().endswith(".txt"):
        raise HTTPException(
            status_code=400,
            detail="Please upload a WhatsApp .txt export file."
        )

    content = await file.read()

    if not content:
        raise HTTPException(
            status_code=400,
            detail="The uploaded file is empty."
        )

    chat_text = decode_chat(content)

    # Start timing parsing and extraction.
    start_time = time.perf_counter()

    messages = parse_whatsapp_chat(chat_text)

    if not messages:
        raise HTTPException(
            status_code=422,
            detail="No WhatsApp messages could be identified."
        )

    # Run synchronous extraction in a thread so that
    # the FastAPI event loop is not blocked by Ollama.
    result = await run_in_threadpool(
        extract_hybrid_tasks,
        messages
    )

    # Includes parsing and hybrid extraction, including
    # the Ollama request when the LLM is used.
    processing_time_ms = round(
        (time.perf_counter() - start_time) * 1000,
        2
    )

    return {
        "success": True,

        "total_messages": len(messages),

        "total_tasks": len(result["tasks"]),
        "tasks": result["tasks"],

        "total_llm_candidates": len(result["llm_candidates"]),
        "llm_candidates": result["llm_candidates"],

        "llm_available": result["llm_available"],
        "llm_error": result["llm_error"],

        "llm_skipped": result.get("llm_skipped", False),
        "llm_skip_reason": result.get("llm_skip_reason"),

        "processing_time_ms": processing_time_ms
    }
