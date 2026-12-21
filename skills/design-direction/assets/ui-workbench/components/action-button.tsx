import type { MouseEventHandler } from "react";

type ActionButtonProps = {
  label: string;
  disabled?: boolean;
  onClick?: MouseEventHandler<HTMLButtonElement>;
};

export function ActionButton({ label, disabled = false, onClick }: ActionButtonProps) {
  return (
    <button type="button" disabled={disabled} onClick={onClick}
      style={{ padding: "0.7rem 1rem", borderRadius: "0.6rem", border: "1px solid transparent",
        background: "var(--ui-accent, #3155b7)", color: "var(--ui-on-accent, #fff)",
        font: "inherit", fontWeight: 600, cursor: disabled ? "not-allowed" : "pointer",
        opacity: disabled ? 0.65 : 1 }}>
      {label}
    </button>
  );
}
