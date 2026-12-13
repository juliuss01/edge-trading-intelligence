import { SystemStatus } from "@/components/system-status";

export default function StatusPage() {
  return (
    <main className="mx-auto flex w-full max-w-7xl flex-1 flex-col gap-6 px-5 py-10">
      <div>
        <h1 className="text-2xl font-semibold">System status</h1>
        <p className="mt-1 text-muted">Whether the API and the database are reachable.</p>
      </div>
      <SystemStatus />
    </main>
  );
}
