
import { useRef, useState } from "react";
import {
  MessageSquare,
  Upload,
  FileText,
  CheckCircle2,
  Clock3,
  UserRound,
  CalendarDays,
  LoaderCircle,
  AlertCircle,
  RotateCcw,
  X,
} from "lucide-react";

const API_URL = import.meta.env.VITE_API_URL || "http://127.0.0.1:8000";

// Each person keeps one colour, so their tasks are easy to spot.
const COLORS = ["bg-violet-600", "bg-teal-600", "bg-rose-600", "bg-amber-600", "bg-sky-600", "bg-fuchsia-600"];
const colorFor = (name) =>
  COLORS[[...name].reduce((sum, letter) => sum + letter.charCodeAt(0), 0) % COLORS.length];

function getStatus(task) {
  if (task.status === "completed") {
    return { label: "Completed", style: "bg-emerald-50 text-emerald-700" };
  }

  if (task.confirmation === "accepted") {
    return { label: "Accepted", style: "bg-emerald-50 text-emerald-700" };
  }

  if (task.confirmation === "awaiting") {
    return { label: "Awaiting confirmation", style: "bg-amber-50 text-amber-700" };
  }

  return { label: "Unassigned", style: "bg-slate-100 text-slate-600" };
}

function TaskCard({ task, index, confirmed, onConfirm, onDismiss }) {
  const status = getStatus(task);
  const needsReview =
    !confirmed && (!task.assigned_to || task.title?.includes(" ("));

  return (
    <article className="rounded-2xl bg-white p-4 ring-1 ring-slate-200/70 transition hover:shadow-md sm:p-5">
      <div className="flex items-start gap-4">
        <div
          title={task.assigned_to || `Task ${index + 1}: no owner`}
          className={`flex h-11 w-11 shrink-0 items-center justify-center rounded-full text-sm font-bold ${
            task.assigned_to ? `${colorFor(task.assigned_to)} text-white` : "bg-slate-100 text-slate-400"
          }`}
        >
          {task.assigned_to
            ? task.assigned_to.split(/\s+/).slice(0, 2).map((word) => word[0]).join("").toUpperCase()
            : "?"}
        </div>

        <div className="min-w-0 flex-1">
          <h3 className="break-words text-base font-semibold leading-6 text-slate-900">
            {task.title || "Untitled task"}
          </h3>

          <div className="mt-4 grid gap-3 sm:grid-cols-2">
            <div className="flex items-center gap-2 text-sm text-slate-600">
              <UserRound size={16} className="text-slate-700" />
              <span>
                <span className="text-slate-400">Assigned to: </span>
                {task.assigned_to || "Unassigned"}
              </span>
            </div>

            <div className="flex items-center gap-2 text-sm text-slate-600">
              <CalendarDays size={16} className="text-slate-700" />
              <span>
                <span className="text-slate-400">Deadline: </span>
                {task.deadline
                  ? `${task.deadline}${task.deadline_text ? ` (${task.deadline_text})` : ""}`
                  : task.deadline_text || "Not specified"}
              </span>
            </div>

            <div className="flex items-center gap-2 text-sm text-slate-600">
              <MessageSquare size={16} className="text-slate-700" />
              <span>
                <span className="text-slate-400">Assigned by: </span>
                {task.assigned_by || (
                  task.assignment_type === "self_commitment"
                    ? "Self-commitment"
                    : "Not specified"
                )}
              </span>
            </div>

            <div className="flex items-center gap-2">
              <span className={`rounded-full px-2.5 py-1 text-xs font-medium ${status.style}`}>
                {status.label}
              </span>
              {needsReview && (
                <span className="rounded-full bg-orange-50 px-2.5 py-1 text-xs font-medium text-orange-700">
                  Needs review
                </span>
              )}
            </div>
          </div>

          {task.source_message && (
            <details className="mt-4 text-sm">
              <summary className="cursor-pointer font-medium text-slate-700">
                Why this task?
              </summary>
              <div className="mt-2 space-y-2 rounded-xl bg-slate-50 p-3 text-slate-600">
                {(task.context || [{ message: task.source_message, is_source: true }]).map((line, i) => (
                  <p
                    key={i}
                    className={`whitespace-pre-wrap break-words rounded-lg px-2 py-1 ${
                      line.is_source ? "bg-amber-100 text-slate-900" : ""
                    }`}
                  >
                    {line.sender && <span className="font-medium">{line.sender}: </span>}
                    {line.message}
                  </p>
                ))}
                {task.confirmation_message && (
                  <p className="whitespace-pre-wrap break-words">
                    <span className="text-slate-400">Accepted with: </span>
                    {task.confirmation_message}
                  </p>
                )}
              </div>
            </details>
          )}

          {needsReview && (
            <div className="mt-4 flex flex-wrap gap-2">
              <button
                type="button"
                onClick={onConfirm}
                className="rounded-xl bg-slate-900 px-3 py-1.5 text-xs font-medium text-white hover:bg-slate-700"
              >
                Looks correct
              </button>
              <button
                type="button"
                onClick={onDismiss}
                className="rounded-xl border border-slate-200 px-3 py-1.5 text-xs font-medium text-slate-600 hover:bg-slate-100"
              >
                Not a task
              </button>
            </div>
          )}
        </div>
      </div>
    </article>
  );
}

export default function Dashboard() {
  const fileInputRef = useRef(null);

  const [file, setFile] = useState(null);
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [dragging, setDragging] = useState(false);
  // Review choices are kept only while the page is open.
  const [confirmed, setConfirmed] = useState([]);
  const [dismissed, setDismissed] = useState([]);
  const [person, setPerson] = useState(null);

  function selectFile(selectedFile) {
    if (!selectedFile) return;

    if (!selectedFile.name.toLowerCase().endsWith(".txt")) {
      setError("Please select a WhatsApp exported .txt file.");
      return;
    }

    setError("");
    setResult(null);
    setFile(selectedFile);
  }

  async function handleUpload() {
    if (!file) {
      setError("Please select a chat file first.");
      return;
    }

    setLoading(true);
    setError("");
    setResult(null);
    setConfirmed([]);
    setDismissed([]);
    setPerson(null);

    try {
      const formData = new FormData();
      formData.append("file", file);

      const response = await fetch(`${API_URL}/extract-tasks-ai`, {
        method: "POST",
        body: formData,
      });

      const data = await response.json();

      if (!response.ok || data.success === false) {
        throw new Error(data.detail || data.message || "Task extraction failed.");
      }

      setResult(data);
    } catch (err) {
      setError(
        err.message === "Failed to fetch"
          ? "Could not connect to the NLP service. Make sure your FastAPI server is running."
          : err.message
      );
    } finally {
      setLoading(false);
    }
  }

  function reset() {
    setFile(null);
    setResult(null);
    setError("");

    if (fileInputRef.current) {
      fileInputRef.current.value = "";
    }
  }

  const tasks = result?.tasks || [];
  const people = [...new Set(tasks.map((task) => task.assigned_to).filter(Boolean))];

  return (
    <main className="min-h-screen bg-slate-50 text-slate-800">
      <div className="mx-auto max-w-3xl px-5 py-8 sm:px-8 sm:py-12">

        <header className="mb-10">
          <p className="flex items-center gap-2 text-sm font-semibold text-slate-900">
            <span className="h-2.5 w-2.5 rounded-full bg-emerald-500" />
            ChatTask
          </p>
          {!result && (
            <>
              <h1 className="mt-6 text-4xl font-semibold leading-tight tracking-tight text-slate-950 sm:text-5xl">
                Who said they’d do what?
              </h1>
              <p className="mt-3 text-base text-slate-500">
                Drop in a WhatsApp chat export, Roman Urdu or English, and get the task list.
              </p>
            </>
          )}
        </header>

        {/* Upload */}
        {!result && (
          <section className="rounded-xl border border-slate-200 bg-white p-5 sm:p-8">
            <div className="mb-5">
              <h3 className="font-semibold text-slate-900">
                Import a WhatsApp conversation
              </h3>
              <p className="mt-1 text-sm text-slate-500">
                Select the .txt file exported from WhatsApp.
              </p>
            </div>

            <input
              ref={fileInputRef}
              type="file"
              accept=".txt,text/plain"
              className="hidden"
              onChange={(e) => selectFile(e.target.files?.[0])}
            />

            <button
              type="button"
              onClick={() => fileInputRef.current?.click()}
              onDragOver={(e) => {
                e.preventDefault();
                setDragging(true);
              }}
              onDragLeave={() => setDragging(false)}
              onDrop={(e) => {
                e.preventDefault();
                setDragging(false);
                selectFile(e.dataTransfer.files?.[0]);
              }}
              className={`flex min-h-52 w-full flex-col items-center justify-center rounded-xl border-2 border-dashed px-5 py-8 text-center transition ${
                dragging
                  ? "border-slate-500 bg-slate-50"
                  : "border-slate-300 bg-slate-50 hover:border-slate-400 hover:bg-slate-50/50"
              }`}
            >
              <div className="mb-4 flex h-14 w-14 items-center justify-center rounded-xl bg-white text-slate-700">
                <Upload size={25} />
              </div>

              <p className="font-semibold text-slate-800">
                Drop your chat file here
              </p>
              <p className="mt-1 text-sm text-slate-500">
                or click to browse your files
              </p>
              <span className="mt-4 rounded-xl bg-white px-3 py-1.5 text-xs font-medium text-slate-500">
                WhatsApp .txt export
              </span>
            </button>

            {file && (
              <div className="mt-4 flex items-center justify-between gap-3 rounded-xl border border-slate-100 bg-slate-50/60 p-3">
                <div className="flex min-w-0 items-center gap-3">
                  <FileText className="shrink-0 text-slate-700" size={22} />
                  <div className="min-w-0">
                    <p className="truncate text-sm font-medium text-slate-800">
                      {file.name}
                    </p>
                    <p className="text-xs text-slate-500">
                      {(file.size / 1024).toFixed(1)} KB
                    </p>
                  </div>
                </div>

                <button
                  type="button"
                  onClick={() => {
                    setFile(null);
                    if (fileInputRef.current) fileInputRef.current.value = "";
                  }}
                  className="rounded-xl p-2 text-slate-400 hover:bg-white hover:text-slate-700"
                  aria-label="Remove selected file"
                >
                  <X size={18} />
                </button>
              </div>
            )}

            {error && (
              <div className="mt-4 flex items-start gap-2 rounded-xl bg-red-50 p-3 text-sm text-red-700">
                <AlertCircle size={18} className="mt-0.5 shrink-0" />
                {error}
              </div>
            )}

            <button
              type="button"
              onClick={handleUpload}
              disabled={!file || loading}
              className="mt-6 flex w-full items-center justify-center gap-2 rounded-xl bg-slate-900 px-5 py-3.5 text-sm font-semibold text-white transition hover:bg-slate-700 disabled:cursor-not-allowed disabled:opacity-50"
            >
              {loading ? (
                <>
                  <LoaderCircle size={18} className="animate-spin" />
                  Analyzing conversation...
                </>
              ) : (
                <>
                  Extract tasks
                </>
              )}
            </button>

            <p className="mt-4 text-center text-xs text-slate-400">
              Your uploaded conversation is processed by the ChatTask NLP service.
            </p>
          </section>
        )}

        {/* Results */}
        {result && (
          <section>
            <div className="mb-6 flex flex-wrap items-center justify-between gap-3">
              <div>
                <div className="flex items-center gap-2 text-sm font-medium text-slate-700">
                  <CheckCircle2 size={17} />
                  Extraction completed
                </div>
                <h3 className="mt-2 text-2xl font-bold text-slate-900">
                  Extracted tasks
                </h3>
                <p className="mt-1 text-sm text-slate-500">
                  Results from {file?.name}
                </p>
              </div>

              <button
                type="button"
                onClick={reset}
                className="flex items-center gap-2 rounded-xl border border-slate-200 bg-white px-4 py-2.5 text-sm font-medium text-slate-600 transition hover:bg-slate-100"
              >
                <RotateCcw size={16} />
                Upload another chat
              </button>
            </div>

            {/* Summary */}
            <div className="mb-6 grid grid-cols-2 gap-3 sm:grid-cols-3">
              <div className="rounded-xl border border-slate-200 bg-white p-4">
                <div className="mb-3 flex h-9 w-9 items-center justify-center rounded-xl bg-slate-50 text-slate-700">
                  <MessageSquare size={18} />
                </div>
                <p className="text-2xl font-bold text-slate-900">
                  {result.total_messages ?? "—"}
                </p>
                <p className="mt-1 text-xs text-slate-500">Messages analyzed</p>
              </div>

              <div className="rounded-xl border border-slate-200 bg-white p-4">
                <div className="mb-3 flex h-9 w-9 items-center justify-center rounded-xl bg-slate-50 text-slate-700">
                  <CheckCircle2 size={18} />
                </div>
                <p className="text-2xl font-bold text-slate-900">
                  {result.total_tasks ?? tasks.length}
                </p>
                <p className="mt-1 text-xs text-slate-500">Tasks extracted</p>
              </div>

              <div className="col-span-2 rounded-xl border border-slate-200 bg-white p-4 sm:col-span-1">
                <div className="mb-3 flex h-9 w-9 items-center justify-center rounded-xl bg-amber-50 text-amber-600">
                  <Clock3 size={18} />
                </div>
                <p className="text-2xl font-bold text-slate-900">
                  {result.processing_time_ms != null
                    ? `${(result.processing_time_ms / 1000).toFixed(1)}s`
                    : "—"}
                </p>
                <p className="mt-1 text-xs text-slate-500">Processing time</p>
              </div>
            </div>

            {result.llm_available === false && (
              <p className="mb-4 rounded-xl bg-amber-50 p-3 text-sm text-amber-700">
                The AI could not read all of this chat, so some results come from English-only rules.
                {result.llm_error ? ` (${result.llm_error})` : ""}
              </p>
            )}

            {tasks.length > 0 ? (
              <div className="space-y-3">
                {people.length > 1 && (
                  <div className="flex flex-wrap gap-2 pb-2">
                    {[null, ...people].map((name) => (
                      <button
                        key={name || "everyone"}
                        type="button"
                        onClick={() => setPerson(name)}
                        className={`rounded-full px-4 py-1.5 text-sm font-medium ${
                          person === name ? "bg-slate-900 text-white" : "bg-white text-slate-600 ring-1 ring-slate-200"
                        }`}
                      >
                        {name || "Everyone"}
                      </button>
                    ))}
                  </div>
                )}
                {dismissed.length > 0 && (
                  <div className="flex items-center justify-between rounded-xl bg-slate-100 p-3 text-sm text-slate-600">
                    <span>{dismissed.length} hidden as not a task</span>
                    <button
                      type="button"
                      onClick={() => setDismissed(dismissed.slice(0, -1))}
                      className="font-medium text-slate-700"
                    >
                      Undo
                    </button>
                  </div>
                )}
                {tasks.map((task, index) =>
                  dismissed.includes(index) || (person && task.assigned_to !== person) ? null : (
                    <TaskCard
                      key={`${task.title}-${index}`}
                      task={task}
                      index={index}
                      confirmed={confirmed.includes(index)}
                      onConfirm={() => setConfirmed([...confirmed, index])}
                      onDismiss={() => setDismissed([...dismissed, index])}
                    />
                  )
                )}
              </div>
            ) : (
              <div className="rounded-xl border border-slate-200 bg-white px-5 py-12 text-center">
                <FileText className="mx-auto mb-3 text-slate-400" size={32} />
                <h4 className="font-semibold text-slate-800">
                  No tasks found
                </h4>
                <p className="mt-1 text-sm text-slate-500">
                  No actionable tasks were identified in this conversation.
                </p>
              </div>
            )}

            {error && (
              <p className="mt-4 text-sm text-red-600">{error}</p>
            )}
          </section>
        )}

        <footer className="mt-12 border-t border-slate-200 pt-5 text-center text-xs text-slate-400">
          ChatTask · WhatsApp Chat-to-Task Management
        </footer>
      </div>
    </main>
  );
}
