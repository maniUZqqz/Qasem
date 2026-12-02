// check_comments_only_tokens.mjs — کمکِ tools/check_comments_only.py
// ورودی (stdin): JSON ِ [{path, old, new}]؛ آرگومانِ اول: مسیرِ typescript.js
// خروجی (stdout): JSON ِ {path: true|false} — آیا دنبالهٔ توکن‌های درختِ TypeScript (بدونِ کامنت/JSDoc) یکی است؟
import { createRequire } from 'module';
import fs from 'fs';
const tsPath = process.argv[2];
const ts = (await import(tsPath)).default;
const input = JSON.parse(fs.readFileSync(0, 'utf8'));

function kindFor(p) {
  if (p.endsWith('.tsx') || p.endsWith('.jsx')) return ts.ScriptKind.TSX;
  if (p.endsWith('.ts')) return ts.ScriptKind.TS;
  return ts.ScriptKind.JS;
}
function tokens(path, text) {
  const sf = ts.createSourceFile(path, text, ts.ScriptTarget.Latest, true, kindFor(path));
  const out = [];
  const visit = (n) => {
    if (n.kind >= ts.SyntaxKind.FirstJSDocNode && n.kind <= ts.SyntaxKind.LastJSDocNode) return;
    const ch = n.getChildren(sf);
    if (ch.length === 0) {
      if (n.kind !== ts.SyntaxKind.EndOfFileToken) out.push(n.kind + ':' + n.getText(sf));
    } else for (const c of ch) visit(c);
  };
  visit(sf);
  return out;
}
const res = {};
for (const it of input) {
  try {
    const a = tokens(it.path, it.old);
    const b = tokens(it.path, it.new);
    let same = a.length === b.length;
    if (same) for (let i = 0; i < a.length; i++) if (a[i] !== b[i]) { same = false; break; }
    res[it.path] = same;
  } catch (e) {
    res[it.path] = false;
  }
}
process.stdout.write(JSON.stringify(res));
