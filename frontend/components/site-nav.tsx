"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

const LINKS = [
  { href: "/market-data", label: "Market data" },
  { href: "/", label: "System status" },
];

export function SiteNav() {
  const path = usePathname();
  return (
    <header className="border-b border-line">
      <nav className="mx-auto flex max-w-7xl items-center gap-8 px-5 py-3" aria-label="Main">
        <Link href="/market-data" className="text-lg font-semibold tracking-[0.18em]">
          EDGE
        </Link>
        <ul className="flex gap-1 text-sm">
          {LINKS.map((l) => {
            const active = path === l.href;
            return (
              <li key={l.href}>
                <Link
                  href={l.href}
                  aria-current={active ? "page" : undefined}
                  className={`rounded px-3 py-1.5 ${
                    active ? "bg-ink-2 text-text" : "text-muted hover:text-text"
                  }`}
                >
                  {l.label}
                </Link>
              </li>
            );
          })}
        </ul>
      </nav>
    </header>
  );
}
