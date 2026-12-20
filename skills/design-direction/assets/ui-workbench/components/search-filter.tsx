import { useId } from "react";

type SearchFilterProps = {
  label: string;
  value: string;
  onChange: (value: string) => void;
  placeholder?: string;
};

export function SearchFilter({ label, value, onChange, placeholder }: SearchFilterProps) {
  const id = useId();
  return (
    <div style={{ display: "grid", gap: "0.4rem", color: "var(--ui-text, #172033)" }}>
      <label htmlFor={id} style={{ fontWeight: 600, fontSize: "0.875rem" }}>{label}</label>
      <div style={{ display: "flex", gap: "0.5rem", alignItems: "center", flexWrap: "wrap" }}>
        <input id={id} type="search" value={value} placeholder={placeholder}
          onChange={(event) => onChange(event.target.value)}
          style={{ flex: "1 1 12rem", minWidth: 0, padding: "0.7rem 0.9rem", borderRadius: "0.6rem",
            border: "1px solid var(--ui-border, #667085)", background: "var(--ui-surface, #fff)",
            color: "inherit", font: "inherit" }} />
        {value !== "" && <button type="button" onClick={() => onChange("")}
          style={{ padding: "0.7rem 0.9rem", borderRadius: "0.6rem", cursor: "pointer", font: "inherit",
            border: "1px solid var(--ui-border, #667085)", background: "var(--ui-surface, #fff)", color: "inherit" }}>
          Clear
        </button>}
      </div>
    </div>
  );
}
