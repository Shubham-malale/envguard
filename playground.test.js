const test = require("node:test");
const assert = require("node:assert/strict");
const {readFileSync} = require("node:fs");
const {inspectSample} = require("./docs/playground");
const html = readFileSync("docs/index.html", "utf8");
const {api} = JSON.parse(html.split('<script id="presets" type="application/json">')[1].split("</script>")[0]);
const inspect = text => inspectSample(text, api);

test("missing keys need an explicit fill after the blank is added", () => {
  const missing = inspect(api.sample.split("\n").slice(0, -1).join("\n"));
  assert.equal(missing.exit, 1);
  assert.ok(missing.next.endsWith("\nAPI_URL="));
  const empty = inspect(missing.next);
  assert.equal(empty.exit, 1);
  assert.equal(inspect(empty.next).exit, 0);
});

test("demo catches invalid types and restores a passing sample", () => {
  for (const [old, bad] of [["8080", "+65536"], ["8080", "१२"], ["8080", "1_000"],
    ["dev", "private-marker"], ["false", "private-marker"], ["https://example.org", "http://"],
    ["https://example.org", "https://example.org:0"]]) {
    const result = inspect(api.sample.replace(old, bad));
    assert.equal(result.exit, 1);
    assert.ok(!result.message.includes("private-marker"));
    assert.equal(inspect(result.next).exit, 0);
  }
  assert.equal(inspect(api.sample.replace("8080", "+65535")).exit, 0);
});

test("the demonstration reports the first error and leaves unrelated lines intact", () => {
  for (const [bad, code] of [["PORT=private-marker", 2], ["bad line", 2],
    ["__proto__=private-marker", 1], ["UNKNOWN=private-marker", 1]]) {
    const result = inspect(api.sample + "\n" + bad);
    assert.equal(result.exit, code);
    assert.equal(result.next, api.sample);
    assert.ok(!result.message.includes("private-marker"));
  }
  assert.equal(inspect("# demo\r\n" + api.sample.replace("dev", "'dev'")).exit, 0);
});
