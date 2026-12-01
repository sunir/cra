import { getDocument } from "pdfjs-dist/legacy/build/pdf.mjs";
import { createCanvas } from "@napi-rs/canvas";

const [pageArg, scaleArg] = process.argv.slice(2);
const pageIndex = Number(pageArg);
const scale = Number(scaleArg);
if (!Number.isInteger(pageIndex) || pageIndex < 0 || !Number.isFinite(scale) || scale <= 0) {
  throw new Error("usage: render_raster_page.mjs PAGE_INDEX SCALE; PDF bytes are read from stdin");
}

const chunks = [];
for await (const chunk of process.stdin) chunks.push(chunk);
const pdfBytes = Buffer.concat(chunks);
const document = await getDocument({
  data: new Uint8Array(pdfBytes),
  useSystemFonts: true,
  verbosity: 0,
}).promise;
try {
  if (pageIndex >= document.numPages) throw new Error(`PDF page ${pageIndex} is missing`);
  const page = await document.getPage(pageIndex + 1);
  const viewport = page.getViewport({ scale });
  const canvas = createCanvas(Math.ceil(viewport.width), Math.ceil(viewport.height));
  const context = canvas.getContext("2d");
  await page.render({ canvasContext: context, viewport }).promise;
  process.stderr.write(`CRA_RASTER_META ${JSON.stringify({
    widthPoints: viewport.width / scale,
    heightPoints: viewport.height / scale,
  })}\n`);
  process.stdout.write(canvas.toBuffer("image/png"));
} finally {
  await document.destroy();
}
