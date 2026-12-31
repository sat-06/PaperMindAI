import { after, test } from "node:test";
import assert from "node:assert/strict";
import { JSDOM } from "jsdom";
import { createServer } from "vite";
import { act, createElement as h } from "react";

const dom = new JSDOM('<button id="trigger">Open</button><main></main>');
const { window } = dom;
Object.assign(globalThis, {
  window, document: window.document, HTMLElement: window.HTMLElement,
  getComputedStyle: window.getComputedStyle.bind(window),
  IS_REACT_ACT_ENVIRONMENT: true,
});

const { createRoot } = await import("react-dom/client");
const vite = await createServer({
  configFile: false,
  server: { middlewareMode: true, hmr: false, watch: null },
  esbuild: { jsx: "automatic" },
  optimizeDeps: { noDiscovery: true },
});
after(async () => {
  await vite.close();
  window.close();
});

const { Modal } = await vite.ssrLoadModule("/src/components/ui/Modal.tsx");
const { ConfirmDialog } = await vite.ssrLoadModule("/src/components/ui/ConfirmDialog.tsx");

function key(key, shiftKey = false) {
  const event = new window.KeyboardEvent("keydown", { key, shiftKey, bubbles: true, cancelable: true });
  act(() => { document.activeElement.dispatchEvent(event); });
  return event.defaultPrevented;
}

function setup(t, Component, children = h("button", null, "Last")) {
  const root = createRoot(document.querySelector("main"));
  t.after(() => act(() => root.unmount()));
  const trigger = document.querySelector("#trigger");
  trigger.focus();
  let dismissed = 0;
  function render(open, loading = false) {
    const close = () => { dismissed++; };
    act(() => root.render(h(Component, {
      open, title: "Example", onClose: close, onCancel: close,
      loading, message: "Proceed?", onConfirm() {},
    }, children)));
  }
  render(true);
  const dialog = document.querySelector('[role="dialog"]');
  const [first, last] = dialog.querySelectorAll("button");
  return { trigger, render, dialog, first, last, dismissals: () => dismissed };
}

for (const Component of [Modal, ConfirmDialog]) {
  test(Component.name + " wraps Tab in both directions and restores focus only on close", (t) => {
    const { trigger, render, first, last, dismissals } = setup(t, Component);
    assert.ok(document.activeElement === first, "expected focus on first");
    assert.equal(key("Tab"), false); // Leave interior movement to the browser.
    assert.equal(key("Tab", true), true);
    assert.ok(document.activeElement === last, "expected focus on last");
    render(true);
    assert.ok(document.activeElement === last, "expected focus on last");
    assert.equal(key("Tab"), true);
    assert.ok(document.activeElement === first, "expected focus on first");
    key("Escape");
    assert.equal(dismissals(), 1);
    assert.ok(document.activeElement === first, "expected focus on first");
    render(false);
    assert.ok(document.activeElement === trigger, "expected focus on trigger");
  });
}

test("ConfirmDialog keeps focus and blocks dismissal during loading", (t) => {
  const { trigger, render, dialog, first, last, dismissals } = setup(t, ConfirmDialog);
  last.focus();
  render(true, true);
  assert.ok(first.disabled && last.disabled);
  assert.ok(document.activeElement === dialog, "expected focus on dialog");
  assert.equal(key("Tab"), true);
  assert.equal(key("Tab", true), true);
  key("Escape");
  act(() => dialog.parentElement.click());
  assert.equal(dismissals(), 0);
  assert.ok(document.activeElement === dialog, "expected focus on dialog");
  render(true, false);
  assert.ok(document.activeElement === first, "expected focus on first");
  act(() => dialog.parentElement.click());
  assert.equal(dismissals(), 1);
  render(false);
  assert.ok(document.activeElement === trigger, "expected focus on trigger");
  render(true, true);
  assert.ok(document.activeElement === document.querySelector('[role="dialog"]'));
  render(false);
  assert.ok(document.activeElement === trigger, "expected focus on trigger");
});

test("Modal follows positive tabIndex order before normal controls and preserves ties", (t) => {
  const { dialog } = setup(t, Modal, h("div", null,
    h("button", { tabIndex: 3 }, "Later"),
    h("button", { tabIndex: 1 }, "First"),
    h("button", { tabIndex: 1 }, "Second"),
    h("button", { tabIndex: -1 }, "Skipped"),
  ));
  // Close comes first in the DOM but last in sequential focus order.
  const [close, later, first] = dialog.querySelectorAll("button");
  assert.ok(document.activeElement === first);
  assert.equal(key("Tab", true), true);
  assert.ok(document.activeElement === close);
  assert.equal(key("Tab"), true);
  assert.ok(document.activeElement === first);
  later.focus();
  assert.equal(key("Tab"), false);
});
