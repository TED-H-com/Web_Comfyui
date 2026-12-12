/* Pin the in-file task projection without starting the browser or the server. */
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const bundle = fs.readFileSync(process.argv[2] || path.join(__dirname, "../webui/static/app.js"), "utf8");
const start = bundle.indexOf("function taskTimestampMs(");
const end = bundle.indexOf("function taskTitle(", start);
assert.ok(start >= 0 && end > start, "task projection must exist in the bundle");

const now = Date.parse("2026-12-12T15:00:00Z");
const ttl = 48 * 60 * 60 * 1000;
class FixedDate extends Date { static now() { return now; } }
const job = (promptId, timestamp, fields = {}) => ({ promptId, timestamp, state: "completed", ...fields });
const context = vm.createContext({
  Date: FixedDate,
  ACTIVE_JOB_ERROR_TTL_MS: ttl,
  activeJobsTable: () => [{ promptId: "local-time", ts: now - 8000 }],
  characters: [],
  actionVerb: () => "",
  runtimeGenerationErrorPresentation: (message) => ({ message, code: "synthetic-error" }),
  terminalJobs: [
    job("queue-wins", now - 3000, { feature: "history title" }),
    job("history-stays", now - 2000, { feature: "valid history" }),
    job("overlaid", now - 1000, { feature: "preserved title" }),
    job("cutoff", now - ttl),
    job("too-old", now - ttl - 1),
    job("seconds", (now - 4000) / 1000),
    job("iso", new Date(now - 5000).toISOString()),
    job("created", "invalid", { created: now - 6000 }),
    job("local-time", null),
    job("no-time", null),
    job("", now),
  ],
  queueTerminalJobs: [
    job("queue-wins", now - 700, { feature: "queue title" }),
    job("history-stays", now - ttl - 1, { feature: "stale queue" }),
    job("tied", now - 700),
  ],
  queueRecentErrors: [
    { promptId: "overlaid", message: "recent error" },
    { promptId: "history-stays", timestamp: now - ttl - 1, message: "stale error" },
    { promptId: "error-only", timestamp: now - 200, message: "standalone error" },
  ],
});
vm.runInContext(bundle.slice(start, end), context);

const rows = vm.runInContext("terminalTaskRows()", context);
assert.deepEqual(Array.from(rows, (row) => row.promptId), [
  "error-only", "queue-wins", "tied", "overlaid", "history-stays",
  "seconds", "iso", "created", "local-time", "cutoff",
]);
assert.equal(rows[1].feature, "queue title");
assert.equal(rows[3].feature, "preserved title");
assert.equal(rows[3].message, "recent error");
assert.equal(rows[3].state, "error");
assert.equal(rows[4].feature, "valid history");
assert.equal(rows[4].state, "completed");

context.terminalJobs = Array.from({ length: 25 }, (_, i) => job("job-" + i, now - i * 1000));
context.queueTerminalJobs = [];
context.queueRecentErrors = [];
assert.deepEqual(Array.from(vm.runInContext("terminalTaskRows()", context), (row) => row.promptId),
                 Array.from({ length: 20 }, (_, i) => "job-" + i));
console.log("terminal task row characterization passed");
