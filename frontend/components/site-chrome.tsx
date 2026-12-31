"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { cn } from "@/lib/utils";

const GITHUB =
  process.env.NEXT_PUBLIC_GITHUB_URL ?? "https://github.com/MuhammadMurtuzaZafar/PDF-ExtractBench";
const LINKS = [
  { href: "/leaderboard", label: "Leaderboard" },
  { href: "/analytics", label: "Analytics" },
];
const link = "flex min-h-11 items-center px-2 text-sm hover:text-primary sm:px-3";

export function SiteHeader() {
  const path = usePathname();
  return (
    <header className="border-b bg-card">
      <div className="mx-auto flex max-w-6xl items-center justify-between gap-2 px-4">
        <Link href="/" className="flex min-h-14 items-center text-[15px] font-semibold tracking-tight sm:text-base">
          PDF-<span className="rounded-sm bg-marker px-1 text-marker-foreground">Extract</span>Bench
        </Link>
        <nav aria-label="Main" className="flex">
          {LINKS.map(({ href, label }) => (
            <Link
              key={href}
              href={href}
              aria-current={path === href ? "page" : undefined}
              className={cn(link, path === href && "font-semibold")}
            >
              {label}
            </Link>
          ))}
          <a href={GITHUB} className={cn(link, "hidden sm:flex")}>
            GitHub
          </a>
        </nav>
      </div>
    </header>
  );
}

export function SiteFooter() {
  return (
    <footer className="mt-16 border-t">
      <div className="mx-auto flex max-w-6xl flex-wrap justify-between gap-x-6 gap-y-2 px-4 py-6 text-sm text-muted-foreground">
        <p>Open source under Apache 2.0. Models keep their own licences.</p>
        <a href={GITHUB} className="underline underline-offset-4 hover:text-foreground">
          Source code and self-hosting guide
        </a>
      </div>
    </footer>
  );
}
