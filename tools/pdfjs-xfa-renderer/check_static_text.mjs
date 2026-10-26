import fs from "node:fs/promises";
import { createHash } from "node:crypto";
import { pathToFileURL } from "node:url";
import path from "node:path";

const args = process.argv.slice(2);
function argument(name) {
  const index = args.indexOf(name);
  if (index < 0 || !args[index + 1]) throw new Error(`missing ${name}`);
  return args[index + 1];
}

const pdfPath = path.resolve(argument("--pdf"));
const checksPath = path.resolve(argument("--checks-json"));
const pdfjsPath = path.resolve("node_modules/pdfjs-dist/legacy/build/pdf.mjs");
const pdfjs = await import(pathToFileURL(pdfjsPath));
const { getDocument, Util } = pdfjs;
const data = new Uint8Array(await fs.readFile(pdfPath));
const pdfSha256 = createHash("sha256").update(data).digest("hex");
const document = await getDocument({ data, useSystemFonts: true }).promise;
const checks = JSON.parse(await fs.readFile(checksPath, "utf8"));
const results = [];
const pageText = new Map();

for (const check of checks) {
  const pageNumber = check.page_index + 1;
  if (pageNumber < 1 || pageNumber > document.numPages) throw new Error("page index is out of bounds");
  let content = pageText.get(pageNumber);
  if (!content) {
    const page = await document.getPage(pageNumber);
    const viewport = page.getViewport({ scale: 1 });
    content = { viewport, items: (await page.getTextContent()).items };
    pageText.set(pageNumber, content);
  }
  const [x0, y0, x1, y1] = check.bbox;
  const matches = content.items.filter(item => item.str.includes(check.text)).map(item => {
    const transform = Util.transform(content.viewport.transform, item.transform);
    const bbox = [transform[4], transform[5] - item.height, transform[4] + item.width, transform[5]];
    const overlaps = bbox[0] >= x0 - 1 && bbox[2] <= x1 + 1 && bbox[1] >= y0 - 1 && bbox[3] <= y1 + 1;
    return { text: item.str, bbox, overlaps };
  });
  results.push({ page_index: check.page_index, text: check.text, matches: matches.filter(item => item.overlaps) });
}

await document.destroy();
const report = {
  pdf_sha256: pdfSha256,
  renderer: `pdfjs-dist/${pdfjs.version}`,
  pages: results,
  pass: results.every(result => result.matches.length > 0),
};
process.stdout.write(`${JSON.stringify(report)}\n`);
if (!report.pass) process.exitCode = 2;
