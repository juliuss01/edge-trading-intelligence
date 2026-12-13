import type { ImportStatus } from "@/lib/api";

const LABELS: Record<ImportStatus, { text: string; color: string }> = {
  completed: { text: "Completed", color: "bg-sage" },
  completed_with_warnings: { text: "Has warnings", color: "bg-amber" },
  failed: { text: "Failed", color: "bg-brick" },
  running: { text: "Running", color: "bg-steel" },
};

export function ImportStatusLabel({ status }: { status: ImportStatus }) {
  const { text, color } = LABELS[status] ?? { text: status, color: "bg-muted" };
  return (
    <span className="inline-flex items-center gap-2 whitespace-nowrap">
      <span aria-hidden className={`size-2 rounded-full ${color}`} />
      {text}
    </span>
  );
}
