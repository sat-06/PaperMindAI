import test from "node:test";
import assert from "node:assert/strict";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { build } from "esbuild";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const apiTsPath = path.resolve(__dirname, "../src/services/api.ts");
const papersTsPath = path.resolve(__dirname, "../src/services/papers.ts");

async function loadModules(baseUrl = "https://api.example.com/") {
  const storage = new Map();
  const dispatchedEvents = [];

  globalThis.localStorage = {
    getItem: (k) => (storage.has(k) ? storage.get(k) : null),
    setItem: (k, v) => storage.set(k, String(v)),
    removeItem: (k) => storage.delete(k),
  };

  globalThis.CustomEvent = class CustomEvent {
    constructor(type, init = {}) {
      this.type = type;
      this.detail = init.detail;
    }
  };

  globalThis.window = {
    dispatchEvent: (evt) => {
      dispatchedEvents.push(evt);
      return true;
    },
  };

  const combinedBuild = await build({
    stdin: {
      contents: `export * from ${JSON.stringify(apiTsPath)}; export { papersApi } from ${JSON.stringify(papersTsPath)};`,
      resolveDir: path.dirname(apiTsPath),
      loader: "ts",
    },
    bundle: true,
    write: false,
    format: "esm",
    define: {
      "import.meta.env.VITE_API_BASE_URL": JSON.stringify(baseUrl),
    },
  });
  const combinedCode = combinedBuild.outputFiles[0].text;
  const mod = await import(
    `data:text/javascript;base64,${Buffer.from(combinedCode).toString("base64")}`
  );

  return { mod, papersMod: mod, dispatchedEvents };
}

test("uses VITE_API_BASE_URL without trailing slash and sends auth header", async () => {
  const { mod } = await loadModules("https://papermindai-backend.example.com///");
  assert.equal(mod.API_BASE_URL, "https://papermindai-backend.example.com");

  mod.setAuthToken("jwt-token-123");
  let capturedUrl = "";
  let capturedAuth = "";

  globalThis.fetch = async (url, init) => {
    capturedUrl = String(url);
    capturedAuth = new Headers(init.headers).get("Authorization");
    return new Response(JSON.stringify({ ok: true }), {
      status: 200,
      headers: { "Content-Type": "application/json" },
    });
  };

  const data = await mod.apiRequest("/api/papers");
  assert.deepEqual(data, { ok: true });
  assert.equal(capturedUrl, "https://papermindai-backend.example.com/api/papers");
  assert.equal(capturedAuth, "Bearer jwt-token-123");
});

test("extracts backend HTTP detail and validation array errors", async () => {
  const { mod } = await loadModules("https://api.example.com");

  globalThis.fetch = async () =>
    new Response(JSON.stringify({ detail: "Paper not found." }), {
      status: 404,
      headers: { "Content-Type": "application/json" },
    });

  await assert.rejects(
    () => mod.apiRequest("/api/papers/missing", { retryOnColdStart: false }),
    (err) => {
      assert.equal(err.status, 404);
      assert.equal(err.isNetworkError, false);
      assert.equal(err.message, "Paper not found.");
      return true;
    }
  );

  globalThis.fetch = async () =>
    new Response(
      JSON.stringify({
        detail: [{ msg: "Field required" }, { msg: "Invalid year" }],
      }),
      { status: 422, headers: { "Content-Type": "application/json" } }
    );

  await assert.rejects(
    () => mod.apiRequest("/api/papers/upload", { method: "POST", body: "{}" }),
    (err) => {
      assert.equal(err.status, 422);
      assert.equal(err.message, "Field required; Invalid year");
      return true;
    }
  );
});

test("distinguishes network TypeError (Failed to fetch) from HTTP errors", async () => {
  const { mod } = await loadModules("https://api.example.com");

  globalThis.fetch = async () => {
    throw new TypeError("Failed to fetch");
  };

  await assert.rejects(
    () =>
      mod.apiRequest("/api/papers/upload", {
        method: "POST",
        body: new FormData(),
      }),
    (err) => {
      assert.equal(err.status, 0);
      assert.equal(err.isNetworkError, true);
      assert.equal(err.isTimeout, false);
      assert.ok(!err.message.includes("Failed to fetch"));
      assert.match(err.message, /unable to reach the server/i);
      return true;
    }
  );
});

test("handles request timeouts cleanly with isTimeout=true", async () => {
  const { mod } = await loadModules("https://api.example.com");

  globalThis.fetch = async (_url, init) =>
    new Promise((_resolve, reject) => {
      init.signal.addEventListener("abort", () => {
        reject(new DOMException("The operation was aborted", "AbortError"));
      });
    });

  await assert.rejects(
    () =>
      mod.apiRequest("/api/papers/upload", {
        method: "POST",
        body: "{}",
        timeoutMs: 25,
      }),
    (err) => {
      assert.equal(err.status, 0);
      assert.equal(err.isNetworkError, true);
      assert.equal(err.isTimeout, true);
      assert.match(err.message, /timed out/i);
      return true;
    }
  );
});

test("retries GET once on cold-start 503 but never retries POST even if retryOnColdStart is set", async () => {
  const { mod } = await loadModules("https://api.example.com");

  let getCalls = 0;
  globalThis.fetch = async () => {
    getCalls += 1;
    if (getCalls === 1) {
      return new Response("Waking up", { status: 503 });
    }
    return new Response(JSON.stringify({ status: "healthy" }), { status: 200 });
  };

  const health = await mod.apiRequest("/api/health");
  assert.deepEqual(health, { status: "healthy" });
  assert.equal(getCalls, 2);

  let postCalls = 0;
  globalThis.fetch = async () => {
    postCalls += 1;
    return new Response(JSON.stringify({ detail: "Busy" }), { status: 503 });
  };

  await assert.rejects(
    () =>
      mod.apiRequest("/api/papers/upload", {
        method: "POST",
        body: "{}",
        retryOnColdStart: true,
      }),
    (err) => err.status === 503
  );
  assert.equal(postCalls, 1);
});

test("ensureBackendReady wakes sleeping backend with status notifications and prevents duplicate upload POSTs", async () => {
  const { mod, papersMod } = await loadModules("https://api.example.com");
  mod.resetBackendHealthCache();

  const phases = [];
  const unsub = mod.subscribeBackendStatus((s) => phases.push(s));

  let healthCalls = 0;
  let uploadCalls = 0;

  globalThis.fetch = async (url, init) => {
    const u = String(url);
    if (u.endsWith("/api/health/ready")) {
      healthCalls += 1;
      if (healthCalls < 2) {
        return new Response("Sleeping", { status: 503 });
      }
      return new Response(
        JSON.stringify({ status: "healthy", database_connected: true }),
        { status: 200, headers: { "Content-Type": "application/json" } }
      );
    }
    if (u.endsWith("/api/papers/upload")) {
      assert.equal(init.method, "POST");
      uploadCalls += 1;
      return new Response(JSON.stringify({ id: "paper-1", status: "pending" }), {
        status: 201,
        headers: { "Content-Type": "application/json" },
      });
    }
    throw new Error(`Unexpected URL: ${u}`);
  };

  const res = await papersMod.papersApi.upload(new FormData());
  unsub();

  assert.equal(res.id, "paper-1");
  assert.equal(healthCalls, 2);
  assert.equal(uploadCalls, 1);
  assert.ok(phases.some((p) => p.phase === "waking" && /waking up backend/i.test(p.message)));
  assert.ok(phases.some((p) => p.phase === "ready"));
});

test("ensureBackendReady stops cleanly at maxWaitMs and handles AbortSignal", async () => {
  const { mod } = await loadModules("https://api.example.com");
  mod.resetBackendHealthCache();

  globalThis.fetch = async () => new Response("Booting", { status: 503 });

  await assert.rejects(
    () => mod.ensureBackendReady({ maxWaitMs: 250, forceCheck: true }),
    (err) => {
      assert.equal(err.isTimeout, true);
      assert.match(err.message, /taking longer than expected/i);
      return true;
    }
  );

  const ac = new AbortController();
  ac.abort();
  await assert.rejects(
    () => mod.ensureBackendReady({ signal: ac.signal, forceCheck: true }),
    (err) => err.isAborted === true
  );
});

test("dispatches auth:unauthorized on 401 in apiRequest and apiDownloadBlob", async () => {
  const { mod, dispatchedEvents } = await loadModules("https://api.example.com");

  globalThis.fetch = async () =>
    new Response(JSON.stringify({ detail: "Authentication token has expired." }), {
      status: 401,
      headers: { "Content-Type": "application/json" },
    });

  await assert.rejects(
    () => mod.apiRequest("/api/auth/me"),
    (err) => err.status === 401 && /expired/i.test(err.message)
  );
  await assert.rejects(
    () => mod.apiDownloadBlob("/api/papers/123/download"),
    (err) => err.status === 401 && /expired/i.test(err.message)
  );

  assert.equal(dispatchedEvents.length, 2);
  assert.equal(dispatchedEvents[0].type, "auth:unauthorized");
  assert.equal(dispatchedEvents[1].type, "auth:unauthorized");
});
