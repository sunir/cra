import { createHash } from "node:crypto";
import { readFile } from "node:fs/promises";
import { createCanvas, DOMMatrix, ImageData, Path2D } from "@napi-rs/canvas";
import { getDocument, version } from "pdfjs-dist/legacy/build/pdf.mjs";

globalThis.DOMMatrix = DOMMatrix;
globalThis.ImageData = ImageData;
globalThis.Path2D = Path2D;

const args = new Map();
for (let index = 2; index < process.argv.length; index += 2) {
  const key = process.argv[index];
  if (!key.startsWith("--") || index + 1 >= process.argv.length) {
    throw new Error(`expected --name value arguments, got ${process.argv.slice(index).join(" ")}`);
  }
  args.set(key.slice(2), process.argv[index + 1]);
}
if (!["baseline-pdf", "pdf", "checks-json"].every(name => args.has(name))) {
  throw new Error("usage: check_static_visual.mjs --baseline-pdf BLANK.pdf --pdf FILLED.pdf --checks-json CHECKS.json");
}

const baselineBytes = await readFile(args.get("baseline-pdf"));
const filledBytes = await readFile(args.get("pdf"));
const checks = JSON.parse(await readFile(args.get("checks-json"), "utf8"));
if (!Array.isArray(checks) || checks.length === 0) throw new Error("checks JSON must be a non-empty array");
const standardFontDataUrl = new URL("./node_modules/pdfjs-dist/standard_fonts/", `file://${process.cwd()}/`).href;

async function renderedPage(bytes, pageIndex, scale) {
  const documentProxy = await getDocument({
    data: new Uint8Array(bytes), useSystemFonts: true, standardFontDataUrl,
  }).promise;
  try {
    if (pageIndex < 0 || pageIndex >= documentProxy.numPages) throw new Error("page index is out of bounds");
    const page = await documentProxy.getPage(pageIndex + 1);
    const viewport = page.getViewport({ scale });
    const canvas = createCanvas(Math.ceil(viewport.width), Math.ceil(viewport.height));
    const context = canvas.getContext("2d");
    await page.render({ canvas, canvasContext: context, viewport }).promise;
    return { width: canvas.width, height: canvas.height,
      data: context.getImageData(0, 0, canvas.width, canvas.height).data,
      page_width: viewport.width, page_height: viewport.height };
  } finally {
    await documentProxy.destroy();
  }
}

const scale = 2;
const pages = [];
for (const check of checks) {
  if (!Array.isArray(check.bbox) || check.bbox.length !== 4 || !check.bbox.every(Number.isFinite)) {
    throw new Error("each check must include a four-number bbox");
  }
  const [before, after] = await Promise.all([
    renderedPage(baselineBytes, check.page_index, scale),
    renderedPage(filledBytes, check.page_index, scale),
  ]);
  if (before.width !== after.width || before.height !== after.height) {
    throw new Error("baseline and filled page render dimensions differ");
  }
  const [x0, y0, x1, y1] = check.bbox.map(value => value * scale);
  let changedPixels = 0;
  let changedInside = 0;
  let changedOutside = 0;
  for (let y = 0; y < before.height; y += 1) {
    for (let x = 0; x < before.width; x += 1) {
      const offset = (y * before.width + x) * 4;
      if (Math.abs(before.data[offset] - after.data[offset]) <= 8
          && Math.abs(before.data[offset + 1] - after.data[offset + 1]) <= 8
          && Math.abs(before.data[offset + 2] - after.data[offset + 2]) <= 8) continue;
      changedPixels += 1;
      if (x >= x0 - 3 && x <= x1 + 3 && y >= y0 - 3 && y <= y1 + 3) changedInside += 1;
      else changedOutside += 1;
    }
  }
  pages.push({ page_index: check.page_index, bbox: check.bbox,
    changed_pixels: changedPixels, changed_pixels_inside_bbox: changedInside,
    changed_pixels_outside_bbox: changedOutside,
    page_width: before.page_width, page_height: before.page_height,
    pass: changedInside > 0 && changedOutside <= Math.max(8, changedPixels * 0.01) });
}

const report = {
  renderer: `Mozilla PDF.js ${version} with @napi-rs/canvas`,
  baseline_sha256: createHash("sha256").update(baselineBytes).digest("hex"),
  pdf_sha256: createHash("sha256").update(filledBytes).digest("hex"),
  pages,
  pass: pages.every(page => page.pass),
};
process.stdout.write(`${JSON.stringify(report)}\n`);
if (!report.pass) process.exitCode = 2;
