
import {
  ListTodo,
  Clock3,
  CheckCircle2,
  CircleAlert,
  Plus,
  CalendarDays,
} from "lucide-react";

import StatCard from "../components/StatCard";

const sampleTasks = [
  {
    id: 1,
    title: "Prepare database schema",
    assignee: "Ahmed",
    assigner: "Supervisor",
    deadline: "Dec 29, 2026",
    status: "Awaiting",
  },
  {
    id: 2,
    title: "Fix validation on the login page",
    assignee: "Ali",
    assigner: "Maroosha",
    deadline: "Dec 31, 2026",
    status: "In Progress",
  },
  {
    id: 3,
    title: "Investigate the chart issue",
    assignee: "Sara",
    assigner: "Self-assigned",
    deadline: "No deadline",
    status: "Pending",
  },
  {
    id: 4,
    title: "Complete registration module",
    assignee: "Unassigned",
    assigner: "Supervisor",
    deadline: "Dec 30, 2026",
    status: "Unassigned",
  },
];

const statusStyles = {
  Awaiting: "bg-amber-50 text-amber-700",
  "In Progress": "bg-blue-50 text-blue-700",
  Pending: "bg-slate-100 text-slate-700",
  Unassigned: "bg-rose-50 text-rose-700",
};

export default function Dashboard() {
  return (
    <div className="mx-auto max-w-7xl space-y-8">
      {/* Page heading */}
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">
            Good afternoon, Supervisor
          </h1>
          <p className="mt-1 text-sm text-slate-500">
            Here's an overview of your team's tasks and progress.
          </p>
        </div>

        <button className="inline-flex items-center justify-center gap-2 rounded-lg bg-emerald-700 px-4 py-2.5 text-sm font-semibold text-white shadow-sm transition hover:bg-emerald-800">
          <Plus size={18} />
          Import WhatsApp Chat
        </button>
      </div>

      {/* Statistics */}
      <section className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard
          title="Total Tasks"
          value="24"
          description="Across all imported conversations"
          icon={ListTodo}
          iconColor="text-emerald-700"
          iconBackground="bg-emerald-50"
        />

        <StatCard
          title="Pending Tasks"
          value="08"
          description="Tasks awaiting completion"
          icon={Clock3}
          iconColor="text-amber-700"
          iconBackground="bg-amber-50"
        />

        <StatCard
          title="Completed"
          value="12"
          description="Successfully completed tasks"
          icon={CheckCircle2}
          iconColor="text-blue-700"
          iconBackground="bg-blue-50"
        />

        <StatCard
          title="Overdue"
          value="04"
          description="Tasks past their deadlines"
          icon={CircleAlert}
          iconColor="text-rose-700"
          iconBackground="bg-rose-50"
        />
      </section>

      {/* Tasks table */}
      <section className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm">
        <div className="flex flex-col justify-between gap-3 border-b border-slate-100 p-5 sm:flex-row sm:items-center">
          <div>
            <h2 className="font-semibold text-slate-900">
              Recent Tasks
            </h2>
            <p className="mt-1 text-sm text-slate-500">
              A quick look at recently extracted tasks.
            </p>
          </div>

          <button className="text-sm font-semibold text-emerald-700 hover:text-emerald-900">
            View all tasks →
          </button>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full min-w-[750px] text-left text-sm">
            <thead className="bg-slate-50 text-xs uppercase tracking-wider text-slate-500">
              <tr>
                <th className="px-6 py-4 font-semibold">Task</th>
                <th className="px-6 py-4 font-semibold">Assigned To</th>
                <th className="px-6 py-4 font-semibold">Assigned By</th>
                <th className="px-6 py-4 font-semibold">Deadline</th>
                <th className="px-6 py-4 font-semibold">Status</th>
              </tr>
            </thead>

            <tbody className="divide-y divide-slate-100">
              {sampleTasks.map((task) => (
                <tr
                  key={task.id}
                  className="transition hover:bg-slate-50"
                >
                  <td className="px-6 py-4 font-medium text-slate-800">
                    {task.title}
                  </td>

                  <td className="px-6 py-4 text-slate-600">
                    {task.assignee}
                  </td>

                  <td className="px-6 py-4 text-slate-600">
                    {task.assigner}
                  </td>

                  <td className="px-6 py-4">
                    <span className="inline-flex items-center gap-2 text-slate-600">
                      <CalendarDays size={15} className="text-slate-400" />
                      {task.deadline}
                    </span>
                  </td>

                  <td className="px-6 py-4">
                    <span
                      className={`rounded-full px-3 py-1.5 text-xs font-semibold ${statusStyles[task.status]}`}
                    >
                      {task.status}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        <div className="border-t border-slate-100 px-6 py-4 text-xs text-slate-500">
          Showing sample tasks for interface development.
        </div>
      </section>
    </div>
  );
}
