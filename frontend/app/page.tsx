import { SystemStatus } from "@/components/system-status";

export default function Home() {
  return (
    <main className="flex flex-1 flex-col items-center justify-center gap-8 p-8">
      <div className="text-center">
        <h1 className="text-4xl font-bold tracking-tight">EDGE</h1>
        <p className="mt-2 text-zinc-400">Trading research and evaluation platform</p>
      </div>
      <SystemStatus />
    </main>
  );
}
