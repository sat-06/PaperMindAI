import test from "node:test";
import assert from "node:assert/strict";
import { build } from "esbuild";

const result = await build({
  entryPoints: ["src/utils/loadLatest.ts"],
  bundle: true,
  format: "esm",
  write: false,
});
const { loadLatest } = await import("data:text/javascript;base64," + Buffer.from(result.outputFiles[0].contents).toString("base64"));

test("only the current library request updates results and loading", async () => {
  for (const oldFirst of [true, false]) {
    const events = [];
    let releaseOld, releaseNew;
    const start = (promise) => loadLatest(
      () => promise,
      (result) => events.push(result),
      () => events.push("error"),
      () => events.push("done"),
    );
    const retire = start(new Promise((resolve) => { releaseOld = resolve; }));
    retire();
    start(new Promise((resolve) => { releaseNew = resolve; }));
    if (oldFirst) {
      releaseOld("stale");
      await Promise.resolve();
      assert.deepEqual(events, []);
    }
    releaseNew("latest");
    await Promise.resolve();
    if (!oldFirst) releaseOld("stale");
    const unmount = start(Promise.reject(new Error("obsolete")));
    unmount();
    await Promise.resolve();
    assert.deepEqual(events, ["latest", "done"]);
  }
});
