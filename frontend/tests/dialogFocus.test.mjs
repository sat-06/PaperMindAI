import test from "node:test";
import assert from "node:assert/strict";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { build } from "esbuild";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const dialogFocusPath = path.resolve(__dirname, "../src/components/ui/dialogFocus.ts");

async function loadHelpers() {
  const combined = await build({
    stdin: {
      contents: `export * from ${JSON.stringify(dialogFocusPath)};`,
      resolveDir: path.dirname(dialogFocusPath),
      loader: "ts",
    },
    bundle: true,
    write: false,
    format: "esm",
  });
  return import(
    `data:text/javascript;base64,${Buffer.from(combined.outputFiles[0].text).toString("base64")}`
  );
}

const makeEl = (tagName, opts = {}) => ({
  tagName,
  disabled: opts.disabled ?? false,
  hasAttribute: (name) => Object.prototype.hasOwnProperty.call(opts, name),
  getAttribute: (name) => (opts[name] === undefined ? null : opts[name]),
});

test("focusable elements: excludes disabled and tabindex=-1 controls", async () => {
  const { isFocusable } = await loadHelpers();
  const btn = makeEl("BUTTON");
  const disabledBtn = makeEl("BUTTON", { disabled: true });
  const hiddenTab = makeEl("BUTTON", { tabindex: "-1" });
  const link = makeEl("A", { href: "#" });
  assert.equal(isFocusable(btn), true);
  assert.equal(isFocusable(link), true);
  assert.equal(isFocusable(disabledBtn), false);
  assert.equal(isFocusable(hiddenTab), false);
});

test("Tab forward wraps from the last control back to the first", async () => {
  const { cycleTabTarget } = await loadHelpers();
  const first = makeEl("BUTTON");
  const last = makeEl("BUTTON");
  assert.equal(cycleTabTarget([first, last], last, false), first);
  assert.equal(cycleTabTarget([first, last], first, false), null);
});

test("Shift+Tab wraps from the first control back to the last", async () => {
  const { cycleTabTarget } = await loadHelpers();
  const first = makeEl("BUTTON");
  const last = makeEl("BUTTON");
  assert.equal(cycleTabTarget([first, last], first, true), last);
  assert.equal(cycleTabTarget([first, last], last, true), null);
});

test("stays put on a middle control and defaults to first when nothing is focused", async () => {
  const { cycleTabTarget } = await loadHelpers();
  const a = makeEl("BUTTON");
  const b = makeEl("BUTTON");
  const c = makeEl("BUTTON");
  assert.equal(cycleTabTarget([a, b, c], b, false), null);
  assert.equal(cycleTabTarget([a, b, c], b, true), null);
  assert.equal(cycleTabTarget([a, b, c], null, false), a);
  assert.equal(cycleTabTarget([a, b, c], null, true), c);
  assert.equal(cycleTabTarget([], a, false), null);
});
