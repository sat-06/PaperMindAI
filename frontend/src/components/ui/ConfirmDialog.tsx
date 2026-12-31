import { useEffect, useId, useRef } from "react";
import { Button } from "./Button";
import { getFocusableElements, cycleTabTarget } from "./dialogFocus";

export function ConfirmDialog({
  open,
  title,
  message,
  confirmLabel = "Delete",
  loading = false,
  onConfirm,
  onCancel,
}: {
  open: boolean;
  title: string;
  message: string;
  confirmLabel?: string;
  loading?: boolean;
  onConfirm: () => void;
  onCancel: () => void;
}) {
  const titleId = useId();
  const dialogRef = useRef<HTMLDivElement>(null);
  const restoreRef = useRef<HTMLElement | null>(null);

  useEffect(() => {
    if (!open) return;
    // Remember the trigger so focus returns to it after the dialog closes.
    restoreRef.current = document.activeElement as HTMLElement | null;
    const dialog = dialogRef.current;
    const focusables = dialog ? getFocusableElements(dialog) : [];
    (focusables[0] ?? dialog)?.focus();

    const onKeyDown = (e: KeyboardEvent) => {
      // While the destructive action is loading the dialog must not be
      // dismissed; Escape and the backdrop click stay blocked.
      if (e.key === "Escape") {
        if (!loading) onCancel();
        return;
      }
      if (e.key !== "Tab" || !dialog) return;
      const target = cycleTabTarget(
        getFocusableElements(dialog),
        document.activeElement,
        e.shiftKey,
      );
      if (target) {
        e.preventDefault();
        (target as HTMLElement).focus();
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => {
      window.removeEventListener("keydown", onKeyDown);
      restoreRef.current?.focus?.();
    };
  }, [open, loading, onCancel]);

  if (!open) return null;
  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-zinc-950/35 backdrop-blur-[1px] p-4"
      onClick={(e) => {
        if (!loading && e.target === e.currentTarget) onCancel();
      }}
    >
      <div
        ref={dialogRef}
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        tabIndex={-1}
        className="bg-white border border-zinc-200 rounded-2xl shadow-card max-w-md w-full p-6"
      >
        <h3 id={titleId} className="text-base font-semibold text-ink">
          {title}
        </h3>
        <p className="text-sm text-ink-secondary mt-2 leading-relaxed">{message}</p>
        <div className="flex justify-end gap-2 mt-6">
          <Button variant="outline" onClick={onCancel} disabled={loading}>
            Cancel
          </Button>
          <Button variant="danger" onClick={onConfirm} loading={loading}>
            {confirmLabel}
          </Button>
        </div>
      </div>
    </div>
  );
}
