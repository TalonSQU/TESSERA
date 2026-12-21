type StatCardProps = {
  label: string;
  value: string;
  detail?: string;
};

export function StatCard({ label, value, detail }: StatCardProps) {
  return (
    <dl style={{ margin: 0, padding: "1rem", borderRadius: "0.75rem",
      border: "1px solid var(--ui-border, #667085)", background: "var(--ui-surface, #fff)",
      color: "var(--ui-text, #172033)" }}>
      <dt style={{ fontSize: "0.875rem" }}>{label}</dt>
      <dd style={{ margin: "0.35rem 0 0", fontSize: "1.5rem", fontWeight: 700 }}>{value}</dd>
      {detail && <dd style={{ margin: "0.35rem 0 0", fontSize: "0.875rem" }}>{detail}</dd>}
    </dl>
  );
}
