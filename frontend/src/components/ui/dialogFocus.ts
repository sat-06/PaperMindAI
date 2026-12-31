// Shared focus management for the shared Modal / ConfirmDialog dialogs.
// The rules are kept plain-element shaped so the Tab/Shift+Tab cycling can be
// exercised under Node without a DOM; the components wire them to the real
// document in an effect.

export const FOCUSABLE_SELECTOR =
  'button, [href], input, select, textarea, [tabindex]:not([tabindex="-1"])';

export function isFocusable(el: Element): boolean {
  if (el.getAttribute("tabindex") === "-1") return false;
  const tag = el.tagName;
  if (tag === "BUTTON" || tag === "INPUT" || tag === "SELECT" || tag === "TEXTAREA") {
    return !(el as HTMLButtonElement).disabled;
  }
  if (el.hasAttribute("disabled")) return false;
  return true;
}

export function getFocusableElements(container: Element): Element[] {
  return Array.from(container.querySelectorAll<Element>(FOCUSABLE_SELECTOR)).filter(isFocusable);
}

// The element focus should move to when Tab/Shift+Tab is pressed while `active`
// is focused inside the dialog; null means the press keeps its current target.
// Wraps at the ends so keyboard navigation stays inside the open dialog.
export function cycleTabTarget(
  focusable: Element[],
  active: Element | null,
  shiftKey: boolean,
): Element | null {
  if (focusable.length === 0) return null;
  const first = focusable[0];
  const last = focusable[focusable.length - 1];
  if (shiftKey) return active === first || active == null ? last : null;
  return active === last || active == null ? first : null;
}
