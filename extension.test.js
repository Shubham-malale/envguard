const test = require("node:test");
const assert = require("node:assert/strict");
const {lint, isEnv, issueRange} = require("./extension");
test("supports BOM, comments and embedded equals", () =>
  assert.deepEqual(lint("\uFEFF# sample\r\nA.B=x=y\nB_C=\nD-2=x"), []));
test("reports duplicates using first line", () =>
  assert.deepEqual(lint(" A =1\nA=2\nA=3").map(x => x[0]), [1, 2]));
test("does not echo malformed input", () => {
  const issues = lint("private_marker\nbad key=private_marker");
  assert.equal(issues.length, 2);
  assert.ok(!JSON.stringify(issues).includes("private_marker"));
});
test("limits checks to dotenv files", () => {
  for (const file of [".env", ".env.local", "demo.env"]) assert.ok(isEnv(file));
  for (const file of [".env.schema.json", "notes.txt"]) assert.ok(!isEnv(file));
});
test("highlights full key or malformed line span", () => {
  assert.deepEqual(issueRange("  PORT=8080"), [2, 6]);
  assert.deepEqual(issueRange("A=1"), [0, 1]);
  assert.deepEqual(issueRange("  BROKEN_LINE  "), [2, 13]);
});

test("export prefixes are opt-in and ordinary keys stay intact", () => {
  assert.equal(require("./package.json").contributes.configuration
    .properties["envguard.allowExport"].default, false);
  assert.deepEqual(lint("export PORT=1"), [[0, "Invalid key name"]]);
  assert.deepEqual(lint("export\tPORT=1\r\nexport=2\nexport_mode=3", true), []);
  assert.deepEqual(lint("PORT=1\n  export  PORT = 2", true),
    [[1, "Duplicate key. First defined on line 1"]]);
  assert.deepEqual(issueRange("  export  PORT = 2", true), [10, 14]);
  assert.deepEqual(issueRange("export_mode=3", true), [0, 11]);
});

test("malformed export lines remain private and invalid", () => {
  for (const line of ["export =private_marker", "export private_marker",
    "export export A=private_marker", "EXPORT B=private_marker", "export #private_marker"]) {
    const issues = lint(line, true);
    assert.equal(issues.length, 1);
    assert.ok(!JSON.stringify(issues).includes("private_marker"));
  }
});
