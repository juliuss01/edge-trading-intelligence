import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "EDGE",
  description: "Trading research, backtesting and performance evaluation",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en" className="h-full antialiased">
      <body className="flex min-h-full flex-col bg-zinc-950 text-zinc-100">{children}</body>
    </html>
  );
}
