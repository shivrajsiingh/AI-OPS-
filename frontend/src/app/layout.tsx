import type { Metadata } from "next";
import "./globals.css";
import { Providers } from "./providers";

export const metadata: Metadata = {
  title: "AI OPS — Autonomous AI Operations & Infrastructure Intelligence",
  description:
    "Enterprise autonomous AI operations platform for incident investigation, observability, infrastructure digital twin, and approval-gated remediation.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" className="dark">
      <body className="min-h-screen bg-[#090c10] text-slate-100 antialiased">
        <Providers>{children}</Providers>
      </body>
    </html>
  );
}
