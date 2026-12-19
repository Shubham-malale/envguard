"use strict";
const path = require("node:path");

function lint(text) {
  const seen = new Map();
  const issues = [];
  text.split(/\r\n?|\n/).forEach((raw, line) => {
    const input = raw.trim();
    if (!input || input.startsWith("#")) return;
    const eq = input.indexOf("=");
    const key = input.slice(0, eq).trim();
    if (eq < 0) issues.push([line, "Expected KEY=value"]);
    else if (!/^[A-Za-z_][A-Za-z0-9_.-]*$/.test(key)) issues.push([line, "Invalid key name"]);
    else if (seen.has(key)) issues.push([line, "Duplicate key. First defined on line " + (seen.get(key) + 1)]);
    else seen.set(key, line);
  });
  return issues;
}

function isEnv(name) {
  const file = path.basename(name);
  return !file.endsWith(".json") && (/^\.env(?:\..+)?$/.test(file) || file.endsWith(".env"));
}

function activate(context) {
  const vscode = require("vscode");
  const diagnostics = vscode.languages.createDiagnosticCollection("envguard");
  function check(doc) {
    if (!doc || !isEnv(doc.fileName)) return;
    const issues = lint(doc.getText());
    diagnostics.set(doc.uri, issues.map(([line, message]) =>
      new vscode.Diagnostic(new vscode.Range(line, 0, line, 1), message, vscode.DiagnosticSeverity.Error)));
    return issues.length;
  }
  context.subscriptions.push(diagnostics,
    vscode.workspace.onDidOpenTextDocument(check),
    vscode.workspace.onDidChangeTextDocument(event => check(event.document)),
    vscode.workspace.onDidCloseTextDocument(doc => diagnostics.delete(doc.uri)),
    vscode.commands.registerCommand("envguard.check", () => {
      const count = check(vscode.window.activeTextEditor?.document);
      vscode.window.showInformationMessage(count === undefined ? "Open a dotenv file first." :
        "EnvGuard found " + count + " syntax or duplicate key issues.");
    }));
  vscode.workspace.textDocuments.forEach(check);
}
module.exports = {activate, lint, isEnv};
