type StatusMessageProps = {
  title: string;
  message: string;
};

export function StatusMessage({ title, message }: StatusMessageProps) {
  return (
    <div role="status" style={{ padding: "0.85rem 1rem", borderRadius: "0.75rem",
      border: "1px solid var(--ui-border, #667085)", background: "var(--ui-surface, #fff)",
      color: "var(--ui-text, #172033)" }}>
      <strong>{title}</strong>
      <p style={{ margin: "0.35rem 0 0", lineHeight: 1.5 }}>{message}</p>
    </div>
  );
}
