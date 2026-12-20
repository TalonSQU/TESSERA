import type { ReactNode } from "react";

type DisclosureProps = { title: string; children: ReactNode; initiallyOpen?: boolean };

export function Disclosure({ title, children, initiallyOpen = false }: DisclosureProps) {
  return (
    <details open={initiallyOpen} style={{ border: "1px solid var(--ui-border, #667085)", borderRadius: "0.75rem",
      background: "var(--ui-surface, #fff)", color: "var(--ui-text, #172033)" }}>
      <summary style={{ padding: "0.85rem 1rem", fontWeight: 600, cursor: "pointer" }}>{title}</summary>
      <div style={{ padding: "0 1rem 1rem", lineHeight: 1.5 }}>{children}</div>
    </details>
  );
}
