"use strict";
const path = require("node:path");

function stripExport(input, allowExport) {
  return allowExport ? input.replace(/^export[ \t]+/, "") : input;
}

function lint(text, allowExport = false) {
  const seen = new Map();
  const issues = [];
  text.split(/\r\n?|\n/).forEach((raw, line) => {
    const trimmed = raw.trim();
    if (!trimmed || trimmed.startsWith("#")) return;
    const input = stripExport(trimmed, allowExport);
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

function issueRange(raw, allowExport = false) {
  const input = stripExport(raw.trimStart(), allowExport);
  if (!input) return [0, Math.min(raw.length, 1)];
  const lead = raw.length - input.length;
  const eq = raw.indexOf("=", lead);
  if (eq < 0) return [lead, raw.trimEnd().length];
  const key = raw.slice(lead, eq).trimEnd();
  return [lead, Math.max(lead + 1, lead + key.length)];
}

function activate(context) {
  const vscode = require("vscode");
  const diagnostics = vscode.languages.createDiagnosticCollection("envguard");
  function check(doc) {
    if (!doc || !isEnv(doc.fileName)) return;
    const allowExport = vscode.workspace.getConfiguration("envguard", doc.uri)
      .get("allowExport", false) === true;
    const issues = lint(doc.getText(), allowExport);
    diagnostics.set(doc.uri, issues.map(([line, message]) => {
      const [start, end] = issueRange(doc.lineAt(line).text, allowExport);
      return new vscode.Diagnostic(new vscode.Range(line, start, line, end), message, vscode.DiagnosticSeverity.Error);
    }));
    return issues.length;
  }
  context.subscriptions.push(diagnostics,
    vscode.workspace.onDidOpenTextDocument(check),
    vscode.workspace.onDidChangeConfiguration(event => {
      if (event.affectsConfiguration("envguard.allowExport")) {
        vscode.workspace.textDocuments.forEach(check);
      }
    }),
    vscode.workspace.onDidChangeTextDocument(event => check(event.document)),
    vscode.workspace.onDidCloseTextDocument(doc => diagnostics.delete(doc.uri)),
    vscode.commands.registerCommand("envguard.check", () => {
      const count = check(vscode.window.activeTextEditor?.document);
      vscode.window.showInformationMessage(count === undefined ? "Open a dotenv file first." :
        "EnvGuard found " + count + " syntax or duplicate key issues.");
    }));
  vscode.workspace.textDocuments.forEach(check);
}
module.exports = {activate, lint, isEnv, issueRange};
