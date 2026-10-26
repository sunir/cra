import { createHash } from "node:crypto";
import { createServer } from "node:http";
import { readFile } from "node:fs/promises";
import { dirname, extname, join, normalize, resolve, sep } from "node:path";
import { fileURLToPath } from "node:url";

import { chromium } from "playwright";

const args = new Map();
for (let i = 2; i < process.argv.length; i += 2) {
  const key = process.argv[i];
  if (!key.startsWith("--") || i + 1 >= process.argv.length) {
    throw new Error(`expected --name value arguments, got ${process.argv.slice(i).join(" ")}`);
  }
  args.set(key.slice(2), process.argv[i + 1]);
}

const pdfPath = args.get("pdf");
const baselinePdfPath = args.get("baseline-pdf");
const fieldName = args.get("field-name");
const fieldLabel = args.get("field-label");
const fieldMatchIndexArgument = args.get("field-match-index");
const fieldMatchIndex = fieldMatchIndexArgument === undefined ? 0 : Number(fieldMatchIndexArgument);
const radioGroup = args.get("radio-group") === "true";
const templatePath = args.get("template-path");
const expectedValue = args.get("expected");
const expectedDisplay = args.get("expected-display");
const expectedCheckedArgument = args.get("expected-checked");
const expectedChecked = expectedCheckedArgument === undefined
  ? undefined : expectedCheckedArgument === "true";
const expectedCheckedIndexArgument = args.get("expected-checked-index");
const expectedCheckedIndex = expectedCheckedIndexArgument === undefined
  ? undefined : Number(expectedCheckedIndexArgument);
const expectedCheckedIndicesArgument = args.get("expected-checked-indices");
const expectedCheckedIndices = expectedCheckedIndicesArgument === undefined
  ? undefined : expectedCheckedIndicesArgument.split(",").map(Number);
const expectedRadioIndexArgument = args.get("expected-radio-index");
const expectedRadioIndex = expectedRadioIndexArgument === undefined
  ? undefined : Number(expectedRadioIndexArgument);
const screenshotPath = args.get("screenshot");
if (!pdfPath || !baselinePdfPath || Boolean(fieldName) === Boolean(fieldLabel) || (expectedValue === undefined && expectedChecked === undefined && expectedCheckedIndex === undefined && expectedCheckedIndices === undefined && expectedRadioIndex === undefined)) {
  throw new Error("usage: render_check.mjs --baseline-pdf BLANK.pdf --pdf FILLED.pdf (--field-name PDF_FIELD_PATH | --field-label XFA_ARIA_LABEL) (--expected VALUE | --expected-checked true|false | --expected-checked-index INDEX | --expected-checked-indices INDEX,...) [--expected-radio-index INDEX] [--screenshot PNG]");
}
if (expectedCheckedArgument !== undefined && !["true", "false"].includes(expectedCheckedArgument)) {
  throw new Error("--expected-checked must be true or false");
}
if (expectedRadioIndexArgument !== undefined && (!Number.isInteger(expectedRadioIndex) || expectedRadioIndex < 0)) {
  throw new Error("--expected-radio-index must be a non-negative integer");
}
if (expectedCheckedIndexArgument !== undefined && (!Number.isInteger(expectedCheckedIndex) || expectedCheckedIndex < 0)) {
  throw new Error("--expected-checked-index must be a non-negative integer");
}
if (expectedCheckedIndicesArgument !== undefined && (
  expectedCheckedIndices.length === 0
  || expectedCheckedIndices.some(index => !Number.isInteger(index) || index < 0)
  || new Set(expectedCheckedIndices).size !== expectedCheckedIndices.length
)) {
  throw new Error("--expected-checked-indices must be a comma-separated list of unique non-negative integers");
}
if (expectedCheckedIndex !== undefined && expectedCheckedIndices !== undefined) {
  throw new Error("use only one expected checkbox index argument");
}
if (!Number.isInteger(fieldMatchIndex) || fieldMatchIndex < 0) {
  throw new Error("--field-match-index must be a non-negative integer");
}

const absolutePdfPath = resolve(pdfPath);
const pdfBytes = await readFile(absolutePdfPath);
const baselinePdfBytes = await readFile(resolve(baselinePdfPath));
const packageRoot = dirname(dirname(fileURLToPath(import.meta.resolve("pdfjs-dist/build/pdf.mjs"))));
const server = createServer(async (request, response) => {
  try {
    const pathname = new URL(request.url, "http://localhost").pathname;
    if (pathname === "/") {
      response.writeHead(200, { "content-type": "text/html; charset=utf-8" });
      response.end(viewerHtml);
      return;
    }
    if (pathname === "/input.pdf") {
      const bytes = new URL(request.url, "http://localhost").searchParams.get("source") === "baseline"
        ? baselinePdfBytes : pdfBytes;
      response.writeHead(200, { "content-type": "application/pdf", "content-length": bytes.length });
      response.end(bytes);
      return;
    }
    if (pathname.startsWith("/pdfjs/")) {
      const relative = normalize(pathname.slice("/pdfjs/".length));
      const resource = resolve(packageRoot, relative);
      if (!resource.startsWith(`${packageRoot}${sep}`)) {
        response.writeHead(400).end("invalid resource path");
        return;
      }
      const data = await readFile(resource);
      const contentType = extname(resource) === ".css" ? "text/css" : "text/javascript";
      response.writeHead(200, { "content-type": `${contentType}; charset=utf-8` });
      response.end(data);
      return;
    }
    response.writeHead(404).end("not found");
  } catch (error) {
    response.writeHead(500).end(String(error));
  }
});

const viewerHtml = `<!doctype html>
<html><head><meta charset="utf-8">
<link rel="stylesheet" href="/pdfjs/web/pdf_viewer.css">
<style>
html,body { margin:0; width:100%; height:100%; overflow:hidden; background:#888; }
#viewerContainer { position:absolute; inset:0; overflow:auto; background:#888; }
.pdfViewer { width:max-content; margin:auto; }
</style></head><body>
<div id="viewerContainer"><div id="viewer" class="pdfViewer"></div></div>
<script type="module">
import * as pdfjsLib from "/pdfjs/build/pdf.mjs";
import { EventBus, PDFViewer, PDFLinkService } from "/pdfjs/web/pdf_viewer.mjs";
pdfjsLib.GlobalWorkerOptions.workerSrc = "/pdfjs/build/pdf.worker.mjs";
const eventBus = new EventBus();
const linkService = new PDFLinkService({ eventBus });
const viewer = new PDFViewer({ container: document.getElementById("viewerContainer"), eventBus, linkService });
linkService.setViewer(viewer);
window.pdfjsRenderReady = new Promise(async (resolve, reject) => {
  try {
    const source = new URLSearchParams(location.search).get("source") || "filled";
    const documentProxy = await pdfjsLib.getDocument({ url: "/input.pdf?source=" + source, enableXfa: true }).promise;
    eventBus.on("pagesloaded", () => resolve({
      pageCount: documentProxy.numPages,
      pureXfa: documentProxy.isPureXfa,
      scale: viewer.currentScale,
    }));
    viewer.setDocument(documentProxy);
    linkService.setDocument(documentProxy);
  } catch (error) { reject(String(error)); }
});
</script></body></html>`;

await new Promise((resolveListen, reject) => {
  server.once("error", reject);
  server.listen(0, "127.0.0.1", resolveListen);
});
const address = server.address();
let browser;
try {
  browser = await chromium.launch({ headless: true });
  const consoleErrors = [];
  const normalizeName = value => value.replace(/\[\d+\]/g, "");
  const targetField = {
    name: fieldName ? normalizeName(fieldName) : null,
    label: fieldLabel ?? null,
    normalizedLabel: fieldLabel?.replace(/\s+/g, " ").trim() ?? null,
    matchIndex: fieldMatchIndex,
    radioGroup,
  };
  const inspect = async source => {
    const page = await browser.newPage({ viewport: { width: 1500, height: 1100 } });
    page.on("pageerror", error => consoleErrors.push(error.message));
    await page.goto(`http://127.0.0.1:${address.port}/?source=${source}`);
    const info = await page.evaluate(() => window.pdfjsRenderReady);
    await page.evaluate(() => {
      window.craFieldMatchesTarget = (element, target) => {
        if (target.label === null) {
          return element.name.replace(/\[\d+\]/g, "") === target.name;
        }
        const normalize = value => value.replace(/\s+/g, " ").trim();
        const labelMatches = candidate => {
          const ariaLabel = normalize(candidate.getAttribute("aria-label") ?? "");
          if (ariaLabel === target.normalizedLabel) return true;
          const caption = candidate.closest(".xfaLabel")
            ?.querySelector(".xfaCaptionForCheckButton")?.innerText ?? "";
          return ariaLabel === "" && normalize(caption) === target.normalizedLabel;
        };
        if (labelMatches(element)) return true;
        if (target.radioGroup && element instanceof HTMLInputElement && element.type === "radio") {
          const anchor = Array.from(document.querySelectorAll("input[type=radio]"))
            .find(labelMatches);
          return Boolean(anchor?.name) && element.name === anchor.name;
        }
        return false;
      };
    });
    // PDFViewer virtualizes XFA controls by scroll position. Search each viewport
    // before declaring a later-page field missing.
    for (let attempt = 0; attempt < info.pageCount * 2; attempt += 1) {
      const found = await page.locator("input, textarea, select").evaluateAll((elements, target) =>
        elements.filter(element => window.craFieldMatchesTarget(element, target)).length > target.matchIndex,
      targetField);
      if (found) break;
      await page.evaluate(() => {
        const container = document.getElementById("viewerContainer");
        container.scrollTop = Math.min(container.scrollTop + container.clientHeight * 0.8, container.scrollHeight);
      });
      await page.waitForTimeout(250);
    }
    try {
      await page.waitForFunction(target => Array.from(document.querySelectorAll("input, textarea, select"))
        .filter(element => window.craFieldMatchesTarget(element, target)).length > target.matchIndex,
      targetField, { timeout: 5000 });
    } catch (error) {
      const controls = await page.locator("input, textarea, select").evaluateAll((elements, target) => ({
        count: elements.length,
        labels_matching_target_prefix: target.label === null ? [] : elements
          .map(element => element.getAttribute("aria-label")
            || element.closest(".xfaLabel")?.querySelector(".xfaCaptionForCheckButton")?.innerText)
          .filter(label => label?.toLocaleLowerCase().includes(target.label.split(".")[0].toLocaleLowerCase())),
        first: elements.slice(0, 12).map(element => {
          const rect = element.getBoundingClientRect();
          return {
            name: element.name,
            id: element.id,
            type: element.type ?? element.tagName.toLowerCase(),
            value: element.value,
            aria_label: element.getAttribute("aria-label"),
            title: element.title,
            field_id: element.getAttribute("fieldId"),
            data_id: element.getAttribute("dataId"),
            xfa_on: element.getAttribute("xfaOn"),
            xfa_off: element.getAttribute("xfaOff"),
            class_name: element.className,
            bbox_viewport_css_px: [rect.x, rect.y, rect.width, rect.height],
            parent_html: element.parentElement?.outerHTML.slice(0, 600),
          };
        }),
        last_labels: elements.slice(-20).map(element => element.getAttribute("aria-label")),
      }), targetField);
      throw new Error(
        `could not find rendered field ${fieldLabel ?? fieldName}; document=${JSON.stringify(info)}; browser errors=${JSON.stringify(consoleErrors)}; first rendered controls: ${JSON.stringify(controls)}`,
        { cause: error },
      );
    }
    const count = await page.locator("input, textarea, select").evaluateAll((elements, target) =>
      elements.filter(item => window.craFieldMatchesTarget(item, target)).length, targetField);
    const isRadioGroup = await page.locator("input, textarea, select").evaluateAll((elements, target) => {
      const matches = elements.filter(item => window.craFieldMatchesTarget(item, target));
      return matches.length > 1 && matches.every(item => item instanceof HTMLInputElement && item.type === "radio");
    }, targetField);
    const isCheckboxGroup = await page.locator("input, textarea, select").evaluateAll((elements, target) => {
      const matches = elements.filter(item => window.craFieldMatchesTarget(item, target));
      return matches.length > 1 && matches.every(item => item instanceof HTMLInputElement && item.type === "checkbox");
    }, targetField);
    if (count <= fieldMatchIndex && !isRadioGroup
        && !(isCheckboxGroup && (expectedCheckedIndex !== undefined || expectedCheckedIndices !== undefined))) {
      throw new Error(`expected one rendered field, a radio group, or an indexed checkbox group for ${fieldName} in ${source}, found ${count}`);
    }
    await page.evaluate(target => {
      const element = Array.from(document.querySelectorAll("input, textarea, select"))
        .filter(item => window.craFieldMatchesTarget(item, target))[target.matchIndex];
      element?.scrollIntoView({ block: "center", inline: "center" });
    }, targetField);
    await page.waitForTimeout(100);
    const field = await page.locator("input, textarea, select").evaluateAll((elements, target) => {
      const matches = elements.filter(item => window.craFieldMatchesTarget(item, target));
      const element = matches[target.matchIndex];
      const rect = element.getBoundingClientRect();
      const pageElement = element.closest(".page");
      const pageRect = pageElement?.getBoundingClientRect();
      const canvasRect = pageElement?.querySelector("canvas")?.getBoundingClientRect();
      const style = getComputedStyle(element);
      const viewport = { width: innerWidth, height: innerHeight };
      const inViewport = rect.right > 0 && rect.bottom > 0 && rect.left < viewport.width && rect.top < viewport.height;
      const isRadioGroup = matches.length > 1 && matches.every(item =>
        item instanceof HTMLInputElement && item.type === "radio");
      const isCheckboxGroup = matches.length > 1 && matches.every(item =>
        item instanceof HTMLInputElement && item.type === "checkbox");
      return {
        name: element.name,
        value: element.value,
        checked: isRadioGroup || isCheckboxGroup ? matches.some(item => item.checked)
          : element instanceof HTMLInputElement && ["checkbox", "radio"].includes(element.type)
            ? element.checked : null,
        checked_indices: isCheckboxGroup ? matches.flatMap((item, index) => item.checked ? [index] : []) : null,
        control_type: isRadioGroup ? "radio_group" : isCheckboxGroup ? "checkbox_group"
          : element instanceof HTMLInputElement ? element.type : null,
        radio_options: isRadioGroup ? matches.map(item => ({ value: item.value, checked: item.checked })) : null,
        radio_selected_index: isRadioGroup ? matches.findIndex(item => item.checked) : null,
        xfa_on: element.getAttribute("xfaOn"),
        xfa_off: element.getAttribute("xfaOff"),
        xfa_field_id: element.getAttribute("fieldId"),
        xfa_data_id: element.getAttribute("dataId"),
        display_value: element instanceof HTMLSelectElement
          ? element.selectedOptions[0]?.textContent?.trim() ?? element.value
          : element.value,
        rendered_options: element instanceof HTMLSelectElement
          ? Array.from(element.options, option => ({
            value: option.value,
            label: option.textContent?.trim() ?? "",
            selected: option.selected,
            disabled: option.disabled,
          })) : null,
        visible: isRadioGroup || isCheckboxGroup ? matches.some(item => {
          const itemRect = item.getBoundingClientRect();
          const itemStyle = getComputedStyle(item);
          return itemStyle.display !== "none" && itemStyle.visibility !== "hidden"
            && Number(itemStyle.opacity) > 0 && itemRect.width > 0 && itemRect.height > 0
            && itemRect.right > 0 && itemRect.bottom > 0 && itemRect.left < viewport.width && itemRect.top < viewport.height;
        }) : style.display !== "none" && style.visibility !== "hidden" && Number(style.opacity) > 0
          && rect.width > 0 && rect.height > 0 && inViewport,
        bbox_viewport_css_px: [rect.x, rect.y, rect.width, rect.height],
        page_index: pageElement?.dataset.pageNumber
          ? Number(pageElement.dataset.pageNumber) - 1 : null,
        page_bbox_viewport_css_px: pageRect
          ? [pageRect.x, pageRect.y, pageRect.width, pageRect.height] : null,
        bbox_page_css_px: pageRect
          ? [rect.x - pageRect.x, rect.y - pageRect.y, rect.width, rect.height] : null,
        page_canvas_viewport_css_px: canvasRect
          ? [canvasRect.x, canvasRect.y, canvasRect.width, canvasRect.height] : null,
        bbox_page_canvas_css_px: canvasRect
          ? [rect.x - canvasRect.x, rect.y - canvasRect.y, rect.width, rect.height] : null,
      };
    }, targetField);
    return { page, info, field };
  };
  const baseline = await inspect("baseline");
  const rendered = await inspect("filled");
  if (expectedValue !== undefined && baseline.field.display_value.trim() !== "") {
    throw new Error(`baseline field does not display blank: ${JSON.stringify(baseline.field.display_value)}`);
  }
  if (expectedChecked !== undefined && baseline.field.checked !== false) {
    throw new Error(`baseline checkbox is not unchecked: ${JSON.stringify(baseline.field.checked)}`);
  }
  if ((expectedCheckedIndex !== undefined || expectedCheckedIndices !== undefined) && baseline.field.checked_indices?.length !== 0) {
    throw new Error(`baseline checkbox group has a selected option: ${JSON.stringify(baseline.field.checked_indices)}`);
  }
  if (expectedRadioIndex !== undefined && rendered.field.control_type !== "radio_group") {
    throw new Error(`expected a rendered radio group for ${fieldName}`);
  }
  if (expectedRadioIndex !== undefined && baseline.field.radio_selected_index !== -1) {
    throw new Error(`baseline radio group has a selected option: ${JSON.stringify(baseline.field.radio_options)}`);
  }
  const screenshot = screenshotPath ? resolve(screenshotPath) : null;
  if (screenshot) {
    const targetElementHandle = await rendered.page.evaluateHandle(target =>
      Array.from(document.querySelectorAll("input, textarea, select"))
        .filter(element => window.craFieldMatchesTarget(element, target))[target.matchIndex], targetField);
    await targetElementHandle.asElement().screenshot({ path: screenshot });
  }
  if (expectedValue !== undefined && rendered.field.value !== expectedValue) {
    throw new Error(`rendered field value mismatch: expected ${JSON.stringify(expectedValue)}, got ${JSON.stringify(rendered.field.value)}`);
  }
  if (expectedChecked !== undefined && rendered.field.checked !== expectedChecked) {
    throw new Error(`rendered checkbox mismatch: expected ${expectedChecked}, got ${rendered.field.checked}`);
  }
  if (expectedCheckedIndex !== undefined && JSON.stringify(rendered.field.checked_indices) !== JSON.stringify([expectedCheckedIndex])) {
    throw new Error(`rendered checkbox selection mismatch: expected option ${expectedCheckedIndex}, got ${JSON.stringify(rendered.field.checked_indices)}`);
  }
  if (expectedCheckedIndices !== undefined && JSON.stringify(rendered.field.checked_indices) !== JSON.stringify(expectedCheckedIndices)) {
    throw new Error(`rendered checkbox selection mismatch: expected options ${JSON.stringify(expectedCheckedIndices)}, got ${JSON.stringify(rendered.field.checked_indices)}`);
  }
  if (expectedRadioIndex !== undefined && rendered.field.radio_selected_index !== expectedRadioIndex) {
    throw new Error(`rendered radio selection mismatch: expected option ${expectedRadioIndex}, got ${rendered.field.radio_selected_index}`);
  }
  if (expectedDisplay !== undefined && rendered.field.display_value !== expectedDisplay) {
    throw new Error(`rendered field label mismatch: expected ${JSON.stringify(expectedDisplay)}, got ${JSON.stringify(rendered.field.display_value)}`);
  }
  if (!rendered.field.visible) throw new Error(`rendered field is not visible: ${fieldName}`);
  if (consoleErrors.length) throw new Error(`PDF.js page errors: ${consoleErrors.join("; ")}`);
  const cssPixelsPerPdfPoint = rendered.info.scale * 96 / 72;
  const bboxPagePdfPoints = rendered.field.bbox_page_canvas_css_px?.map(value => value / cssPixelsPerPdfPoint) ?? null;
  const pageSizePdfPoints = rendered.field.page_canvas_viewport_css_px
    ? rendered.field.page_canvas_viewport_css_px.slice(2).map(value => value / cssPixelsPerPdfPoint)
    : null;
  const report = {
    renderer: "Mozilla PDF.js",
    renderer_version: (await readFile(join(packageRoot, "package.json"), "utf8")).match(/"version"\s*:\s*"([^"]+)/)?.[1],
    template_sha256: createHash("sha256").update(baselinePdfBytes).digest("hex"),
    input_sha256: createHash("sha256").update(pdfBytes).digest("hex"),
    page_count: rendered.info.pageCount,
    xfa_mode: rendered.info.pureXfa ? "pure_xfa" : "hybrid_pdf_with_xfa",
    field_label: fieldLabel ?? null,
    template_path: templatePath ?? null,
    field_name: rendered.field.name,
    xfa_on: rendered.field.xfa_on,
    xfa_off: rendered.field.xfa_off,
    xfa_field_id: rendered.field.xfa_field_id,
    xfa_data_id: rendered.field.xfa_data_id,
    baseline_value: baseline.field.value,
    baseline_display_value: baseline.field.display_value,
    value: rendered.field.value,
    checked: rendered.field.checked,
    control_type: rendered.field.control_type,
    checked_indices: rendered.field.checked_indices,
    radio_options: rendered.field.radio_options,
    radio_selected_index: rendered.field.radio_selected_index,
    display_value: rendered.field.display_value,
    rendered_options: rendered.field.rendered_options,
    visible: rendered.field.visible,
    bbox_viewport_css_px: rendered.field.bbox_viewport_css_px,
    page_index: rendered.field.page_index,
    page_bbox_viewport_css_px: rendered.field.page_bbox_viewport_css_px,
    bbox_page_css_px: rendered.field.bbox_page_css_px,
    page_canvas_viewport_css_px: rendered.field.page_canvas_viewport_css_px,
    bbox_page_canvas_css_px: rendered.field.bbox_page_canvas_css_px,
    geometry_coordinate_space: "xfa_page_top_left_pdf_points",
    bbox_page_top_left_pdf_points: bboxPagePdfPoints,
    page_size_pdf_points: pageSizePdfPoints,
    css_pixels_per_pdf_point: cssPixelsPerPdfPoint,
    appearance_status: expectedCheckedIndex !== undefined || expectedCheckedIndices !== undefined
      ? "visible_checkbox_selection_matched"
      : expectedRadioIndex !== undefined
      ? "visible_radio_group_selection_matched"
      : expectedChecked !== undefined
      ? rendered.field.control_type === "radio_group"
        ? "visible_radio_group_selection_matched"
        : "visible_checkbox_state_matched"
      : expectedDisplay === undefined ? "visible_value_matched" : "visible_value_and_label_matched",
    screenshot: screenshotPath || null,
  };
  console.log(JSON.stringify(report, null, 2));
} finally {
  if (browser) await browser.close();
  await new Promise(resolveClose => server.close(resolveClose));
}
