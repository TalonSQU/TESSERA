import { useId } from "react";

type EmptyStateProps = {
  title: string;
  description: string;
  actionLabel?: string;
  onAction?: () => void;
};

export function EmptyState({ title, description, actionLabel, onAction }: EmptyStateProps) {
  const titleId = useId();
  return (
    <section aria-labelledby={titleId} style={{ display: "grid", justifyItems: "center", gap: "0.75rem",
      padding: "clamp(1.5rem, 5vw, 3rem)", textAlign: "center", borderRadius: "1rem",
      border: "1px solid var(--ui-border, #667085)", background: "var(--ui-surface, #fff)",
      color: "var(--ui-text, #172033)" }}>
      <span aria-hidden="true" style={{ width: "2.5rem", height: "0.4rem", borderRadius: "1rem",
        background: "var(--ui-accent, #3155b7)" }} />
      <h2 id={titleId} style={{ margin: 0, fontSize: "1.25rem" }}>{title}</h2>
      <p style={{ margin: 0, maxWidth: "42ch", lineHeight: 1.5 }}>{description}</p>
      {actionLabel && onAction && <button type="button" onClick={onAction}
        style={{ marginTop: "0.25rem", padding: "0.7rem 1rem", border: 0, borderRadius: "0.6rem",
          background: "var(--ui-accent, #3155b7)", color: "var(--ui-on-accent, #fff)",
          font: "inherit", fontWeight: 600, cursor: "pointer" }}>{actionLabel}</button>}
    </section>
  );
}
