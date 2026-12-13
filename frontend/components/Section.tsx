"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";

export type TabDef = { href: string; label: string; badge?: number };

/** Standard page frame: title, one-line purpose, optional actions, then route-based tabs. */
export default function Section({ title, desc, tabs, actions, children }:
  { title: string; desc: string; tabs?: TabDef[]; actions?: React.ReactNode; children: React.ReactNode }) {
  const path = usePathname();
  return (
    <main className="page">
      <header className="pagehead">
        <div><h1>{title}</h1><p>{desc}</p></div>
        {actions}
      </header>
      {tabs && (
        <nav className="tabs" aria-label={`${title} sections`}>
          {tabs.map((t) => (
            <Link key={t.href} href={t.href} aria-current={path === t.href ? "page" : undefined}>
              {t.label}{!!t.badge && <span className="count">{t.badge}</span>}
            </Link>
          ))}
        </nav>
      )}
      <div className="section-body">{children}</div>
    </main>
  );
}
