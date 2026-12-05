const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const ts = require("typescript");

const sourcePath = path.join(
  __dirname,
  "../src/features/statements/status.ts"
);
const source = fs.readFileSync(sourcePath, "utf8");
const compiled = ts.transpileModule(source, {
  compilerOptions: { module: ts.ModuleKind.CommonJS },
}).outputText;
const loadedModule = { exports: {} };

new Function(
  "exports",
  "require",
  "module",
  "__filename",
  "__dirname",
  compiled
)(
  loadedModule.exports,
  require,
  loadedModule,
  sourcePath,
  path.dirname(sourcePath)
);

const { isStatementConfirmed } = loadedModule.exports;

assert.equal(
  isStatementConfirmed({ processingStatus: "DATA_CONFIRMED" }),
  true,
  "recognizes the backend FinancialStatementResponse field"
);
assert.equal(isStatementConfirmed({ status: "DATA_CONFIRMED" }), true);
assert.equal(
  isStatementConfirmed({
    status: "COMPLETED",
    processingStatus: "DATA_CONFIRMED",
  }),
  true,
  "prefers the backend status when the legacy status field conflicts"
);
assert.equal(
  isStatementConfirmed({
    status: "COMPLETED",
    processingStatus: "COMPLETED",
  }),
  false
);

console.log("Statement status contract checks passed.");
