import { useLayoutEffect, useRef } from "react";

function tabStops(dialog: HTMLElement) {
  return Array.from(dialog.querySelectorAll<HTMLElement>(
    "a[href], button, input, select, textarea, [tabindex], [contenteditable=true]",
  )).filter((el) => {
    if (el.tabIndex < 0 || el.matches(":disabled, input[type=hidden]")) return false;
    if (el.closest("[hidden], [inert]")) return false;
    for (let node: HTMLElement | null = el; node; node = node.parentElement) {
      const style = getComputedStyle(node);
      if (style.display === "none" || style.visibility === "hidden") return false;
      if (node === dialog) break;
    }
    return true;
  }).sort((a, b) => {
    // Stable sort keeps DOM order for ties. Zero follows all positive indices.
    if (a.tabIndex === b.tabIndex) return 0;
    if (a.tabIndex === 0) return 1;
    if (b.tabIndex === 0) return -1;
    return a.tabIndex - b.tabIndex;
  });
}

export function useDialogFocus(open: boolean, loading = false) {
  const ref = useRef<HTMLDivElement>(null);

  // Keep the original trigger across loading transitions and callback changes.
  useLayoutEffect(() => {
    const dialog = ref.current;
    if (!open || !dialog) return;
    const trigger = document.activeElement;

    function trap(event: KeyboardEvent) {
      if (event.key !== "Tab" || event.defaultPrevented || !dialog) return;
      const stops = tabStops(dialog);
      const first = stops[0];
      const last = stops[stops.length - 1];
      const active = document.activeElement;
      if (!first || !dialog.contains(active) || active === dialog ||
          active === (event.shiftKey ? first : last)) {
        event.preventDefault();
        ((event.shiftKey ? last : first) ?? dialog).focus();
      }
    }

    document.addEventListener("keydown", trap);
    return () => {
      document.removeEventListener("keydown", trap);
      if (trigger instanceof HTMLElement && trigger.isConnected) trigger.focus();
    };
  }, [open]);

  useLayoutEffect(() => {
    const dialog = ref.current;
    if (!open || !dialog) return;
    // Cancel is first in ConfirmDialog. Both buttons are disabled while loading.
    const target = loading ? dialog : tabStops(dialog)[0] ?? dialog;
    target.focus();
  }, [open, loading]);

  return ref;
}
