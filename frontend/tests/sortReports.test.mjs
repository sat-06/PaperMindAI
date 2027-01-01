import test from "node:test";
import assert from "node:assert/strict";
import { build } from "esbuild";

const result = await build({
  entryPoints: ["src/utils/sortReports.ts"],
  bundle: true,
  format: "esm",
  write: false,
});
const { sortReports } = await import("data:text/javascript;base64," + Buffer.from(result.outputFiles[0].contents).toString("base64"));

test("report ordering keeps missing titles last and leaves history untouched", () => {
  const reports = Object.freeze([
    { id: "c", created_at: "2026-03-01" },
    { id: "b", title: "Beta", created_at: "2026-02-01" },
    { id: "a", title: "alpha", created_at: "2026-02-01" },
    { id: "d", title: null, created_at: "invalid" },
  ]);
  const ids = (order) => sortReports(reports, order).map((report) => report.id);
  assert.deepEqual(ids("title"), ["a", "b", "c", "d"]);
  assert.deepEqual(ids("oldest"), ["a", "b", "c", "d"]);
  assert.deepEqual(ids("newest"), ["c", "a", "b", "d"]);
  assert.deepEqual(sortReports([], "title"), []);
});
