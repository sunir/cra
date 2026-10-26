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

const baselinePdfPath = args.get("baseline-pdf");
const pdfPath = args.get("pdf");
const fieldsPath = args.get("fields-json");
if (!baselinePdfPath || !pdfPath || !fieldsPath) {
  throw new Error("usage: render_batch_check.mjs --baseline-pdf BLANK.pdf --pdf FILLED.pdf --fields-json EXPECTED_FIELDS.json");
}
const expectedFields = JSON.parse(await readFile(resolve(fieldsPath), "utf8"));
if (!Array.isArray(expectedFields) || expectedFields.length === 0) {
  throw new Error("expected-fields JSON must be a non-empty array");
}
const names = new Set();
const normalizeWidgetName = value => value.replace(/\[\d+\]/g, "");
let previousPage = -1;
for (const [index, item] of expectedFields.entries()) {
  const hasFieldName = typeof item.field_name === "string" && item.field_name.length > 0;
  const hasFieldNames = Array.isArray(item.field_names) && item.field_names.length > 0
    && item.field_names.every(name => typeof name === "string" && name.length > 0);
  const fieldNames = hasFieldNames ? item.field_names : hasFieldName ? [item.field_name] : [];
  const hasValue = typeof item.expected_value === "string";
  const hasChecked = typeof item.expected_checked === "boolean";
  const hasSelectedIndex = Number.isInteger(item.expected_selected_index) && item.expected_selected_index >= 0;
  const hasRadioIndex = Number.isInteger(item.expected_radio_index) && item.expected_radio_index >= 0;
  const hasInitialValue = typeof item.expected_initial_value === "string";
  if (Object.hasOwn(item, "visibility_required") && typeof item.visibility_required !== "boolean") {
    throw new Error(`expected-fields entry ${index} visibility_required must be boolean`);
  }
  if (Object.hasOwn(item, "expected_initial_value") && (!hasValue || !hasInitialValue)) {
    throw new Error(`expected-fields entry ${index} may use expected_initial_value only with a string expected_value`);
  }
  if (hasFieldName === hasFieldNames || fieldNames.length === 0
      || fieldNames.some(name => !name)
      || (fieldNames.length > 1 && !hasSelectedIndex)
      || [hasValue, hasChecked, hasSelectedIndex, hasRadioIndex].filter(Boolean).length !== 1
      || !Number.isInteger(item.page_index)) {
    throw new Error(`expected-fields entry ${index} needs field_name or ordered field_names, exactly one expected value/control state, and integer page_index`);
  }
  const identity = fieldNames.map(normalizeWidgetName).join("\u0000");
  if (names.has(identity)) throw new Error(`duplicate expected field entry: ${fieldNames.join(", ")}`);
  if (item.page_index < previousPage) throw new Error("expected-fields entries must be sorted by page_index");
  names.add(identity);
  previousPage = item.page_index;
}

const baselinePdfBytes = await readFile(resolve(baselinePdfPath));
const pdfBytes = await readFile(resolve(pdfPath));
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
      response.writeHead(200, { "content-type": `${contentType}; charset=utf-8` }).end(data);
      return;
    }
    response.writeHead(404).end("not found");
  } catch (error) {
    response.writeHead(500).end(String(error));
  }
});

const viewerHtml = `<!doctype html>
<html><head><meta charset="utf-8"><link rel="stylesheet" href="/pdfjs/web/pdf_viewer.css">
<style>html,body{margin:0;width:100%;height:100%;overflow:hidden;background:#888}#viewerContainer{position:absolute;inset:0;overflow:auto;background:#888}.pdfViewer{width:max-content;margin:auto}</style>
</head><body><div id="viewerContainer"><div id="viewer" class="pdfViewer"></div></div><script type="module">
import * as pdfjsLib from "/pdfjs/build/pdf.mjs";
import {EventBus,PDFViewer,PDFLinkService} from "/pdfjs/web/pdf_viewer.mjs";
pdfjsLib.GlobalWorkerOptions.workerSrc="/pdfjs/build/pdf.worker.mjs";
const eventBus=new EventBus();const linkService=new PDFLinkService({eventBus});
const viewer=new PDFViewer({container:document.getElementById("viewerContainer"),eventBus,linkService});
linkService.setViewer(viewer);
window.pdfjsRenderReady=new Promise(async(resolve,reject)=>{try{
const source=new URLSearchParams(location.search).get("source")||"filled";
const documentProxy=await pdfjsLib.getDocument({url:"/input.pdf?source="+source,enableXfa:true}).promise;
eventBus.on("pagesloaded",()=>resolve({pageCount:documentProxy.numPages,pureXfa:documentProxy.isPureXfa}));
viewer.setDocument(documentProxy);linkService.setDocument(documentProxy);
}catch(error){reject(String(error))}});
</script></body></html>`;

await new Promise((resolveListen, reject) => {
  server.once("error", reject);
  server.listen(0, "127.0.0.1", resolveListen);
});
let browser;
try {
  browser = await chromium.launch({ headless: true });
  const consoleErrors = [];
  const normalizeName = value => value.replace(/\[\d+\]/g, "");
  const inspect = async source => {
    const page = await browser.newPage({ viewport: { width: 1500, height: 1100 } });
    page.on("pageerror", error => consoleErrors.push(error.message));
    page.on("console", message => { if (message.type() === "error") consoleErrors.push(message.text()); });
    page.on("requestfailed", request => consoleErrors.push(`${request.url()}: ${request.failure()?.errorText}`));
    await page.goto(`http://127.0.0.1:${server.address().port}/?source=${source}`);
    try {
      await page.waitForFunction(() => window.pdfjsRenderReady !== undefined, null, { timeout: 10000 });
    } catch (error) {
      throw new Error(`PDF.js initialization failed for ${source}: ${consoleErrors.join("; ")}`, { cause: error });
    }
    const info = await page.evaluate(() => window.pdfjsRenderReady);
    if (!info || !Number.isInteger(info.pageCount)) throw new Error(`PDF.js did not report page readiness for ${source}`);
    const fields = [];
    for (const expected of expectedFields) {
      // XFA array instances can have distinct source widget names which collapse
      // to the same PDF.js DOM name after removing occurrence indices. Keep the
      // rendered control set unique so a multi-widget choice is counted once.
      const targetNames = [...new Set((expected.field_names ?? [expected.field_name]).map(normalizeName))];
      const targetLabel = expected.field_name ?? expected.field_names.join(", ");
      let found = false;
      for (let attempt = 0; attempt < info.pageCount * 2; attempt += 1) {
        found = await page.locator("input, textarea, select").evaluateAll((elements, targets) =>
          targets.every(name => elements.some(element =>
            element.name.replace(/\[\d+\]/g, "") === name)), targetNames);
        if (found) break;
        await page.evaluate(() => {
          const container = document.getElementById("viewerContainer");
          container.scrollTop = Math.min(container.scrollTop + container.clientHeight * 0.8, container.scrollHeight);
        });
        await page.waitForTimeout(150);
      }
      if (!found) {
        const available = await page.locator("input, textarea, select").evaluateAll(elements => elements.map(element => element.name));
        throw new Error(`could not find rendered field ${targetLabel}; available controls: ${JSON.stringify(available)}`);
      }
      await page.locator("input, textarea, select").evaluateAll((elements, targets) => {
        elements.find(element => targets.includes(element.name.replace(/\[\d+\]/g, "")))
          ?.scrollIntoView({ block: "center", inline: "center" });
      }, targetNames);
      await page.waitForTimeout(30);
      const observed = await page.locator("input, textarea, select").evaluateAll((elements, targets) => {
        const matches = targets.flatMap(name =>
          elements.filter(item => item.name.replace(/\[\d+\]/g, "") === name));
        const element = matches[0];
        if (!element) return null;
        const rect = element.getBoundingClientRect();
        const isRadioGroup = matches.length > 1 && matches.every(item =>
          item instanceof HTMLInputElement && item.type === "radio");
        const isCheckboxGroup = matches.length > 1 && matches.every(item =>
          item instanceof HTMLInputElement && item.type === "checkbox");
        const visible = (isRadioGroup || isCheckboxGroup ? matches : [element]).some(item => {
          const rect = item.getBoundingClientRect();
          const style = getComputedStyle(item);
          return style.display !== "none" && style.visibility !== "hidden"
            && Number(style.opacity) > 0 && rect.width > 0 && rect.height > 0
            && rect.right > 0 && rect.bottom > 0 && rect.left < innerWidth && rect.top < innerHeight;
        });
        return {
          name: element.name,
          value: isRadioGroup ? null : element.value,
          checked: isRadioGroup || isCheckboxGroup ? matches.some(item => item.checked)
            : element instanceof HTMLInputElement && ["checkbox", "radio"].includes(element.type)
            ? element.checked : null,
          checked_indices: isCheckboxGroup
            ? matches.flatMap((item, index) => item.checked ? [index] : []) : null,
          control_type: isRadioGroup ? "radio_group"
            : isCheckboxGroup ? "checkbox_group"
            : element instanceof HTMLInputElement ? element.type : element.tagName.toLowerCase(),
          radio_selected_index: isRadioGroup ? matches.findIndex(item => item.checked) : null,
          visible,
          bbox_viewport_css_px: [rect.x, rect.y, rect.width, rect.height],
        };
      }, targetNames);
      if (!observed) throw new Error(`rendered field disappeared while inspecting: ${targetLabel}`);
      fields.push({
        field_name: observed.name,
        value: observed.value,
        checked: observed.checked,
        checked_indices: observed.checked_indices,
        control_type: observed.control_type,
        radio_selected_index: observed.radio_selected_index,
        visible: observed.visible,
        bbox_viewport_css_px: observed.bbox_viewport_css_px,
      });
    }
    await page.close();
    return { info, fields };
  };

  const baseline = await inspect("baseline");
  const rendered = await inspect("filled");
  for (let index = 0; index < expectedFields.length; index += 1) {
    const expected = expectedFields[index];
    const before = baseline.fields[index];
    const after = rendered.fields[index];
    if (typeof expected.expected_value === "string") {
      if (typeof expected.expected_initial_value === "string") {
        if (before.value !== expected.expected_initial_value) {
          throw new Error(`baseline value mismatch for ${expected.field_name}: expected ${JSON.stringify(expected.expected_initial_value)}, got ${JSON.stringify(before.value)}`);
        }
      } else if (before.value.trim() !== "") {
        throw new Error(`baseline field is not blank: ${expected.field_name} = ${JSON.stringify(before.value)}`);
      }
      if (after.value !== expected.expected_value) {
        throw new Error(`rendered value mismatch for ${expected.field_name}: expected ${JSON.stringify(expected.expected_value)}, got ${JSON.stringify(after.value)}`);
      }
    } else if (typeof expected.expected_checked === "boolean") {
      if (before.checked !== false) throw new Error(`baseline input is not unchecked: ${expected.field_name} = ${JSON.stringify(before.checked)}`);
      if (!["checkbox", "radio"].includes(after.control_type)) {
        throw new Error(`expected rendered checkbox or radio input for ${expected.field_name}, got ${after.control_type}`);
      }
      if (after.checked !== expected.expected_checked) {
        throw new Error(`rendered checkbox mismatch for ${expected.field_name}: expected ${expected.expected_checked}, got ${JSON.stringify(after.checked)}`);
      }
    } else if (Number.isInteger(expected.expected_selected_index)) {
      const baselineUnselected = before.control_type === "radio_group"
        ? before.radio_selected_index === -1
        : before.control_type === "checkbox_group" && JSON.stringify(before.checked_indices) === "[]";
      if (!baselineUnselected) {
        throw new Error(`baseline choice group has a selected option for ${expected.field_name}`);
      }
      const correctSelection = after.control_type === "radio_group"
        ? after.radio_selected_index === expected.expected_selected_index
        : after.control_type === "checkbox_group"
          && JSON.stringify(after.checked_indices) === JSON.stringify([expected.expected_selected_index]);
      if (!correctSelection) {
        throw new Error(`rendered choice selection mismatch for ${expected.field_name ?? expected.field_names.join(", ")}: expected option ${expected.expected_selected_index}, got ${JSON.stringify({ control_type: after.control_type, checked_indices: after.checked_indices, radio_selected_index: after.radio_selected_index })}`);
      }
    } else {
      if (before.control_type !== "radio_group" || before.radio_selected_index !== -1) {
        throw new Error(`baseline radio group has a selected option for ${expected.field_name}: ${JSON.stringify(before.radio_selected_index)}`);
      }
      if (after.control_type !== "radio_group" || after.radio_selected_index !== expected.expected_radio_index) {
        throw new Error(`rendered radio selection mismatch for ${expected.field_name}: expected ${expected.expected_radio_index}, got ${JSON.stringify(after.radio_selected_index)}`);
      }
    }
    if (expected.visibility_required !== false && !after.visible) {
      throw new Error(`rendered field is not visible: ${expected.field_name}`);
    }
  }
  if (consoleErrors.length) throw new Error(`PDF.js page errors: ${consoleErrors.join("; ")}`);
  console.log(JSON.stringify({
    renderer: "Mozilla PDF.js",
    renderer_version: (await readFile(join(packageRoot, "package.json"), "utf8")).match(/"version"\s*:\s*"([^"]+)/)?.[1],
    template_sha256: createHash("sha256").update(baselinePdfBytes).digest("hex"),
    input_sha256: createHash("sha256").update(pdfBytes).digest("hex"),
    page_count: rendered.info.pageCount,
    xfa_mode: rendered.info.pureXfa ? "pure_xfa" : "hybrid_pdf_with_xfa",
    checked_field_count: expectedFields.length,
    appearance_status: expectedFields.some(item => item.visibility_required === false)
      ? "expected_values_match_with_hidden_controls"
      : expectedFields.some(item => typeof item.expected_checked === "boolean"
      || Number.isInteger(item.expected_selected_index)
      || Number.isInteger(item.expected_radio_index))
      ? "all_expected_values_and_states_visible" : "all_expected_values_visible",
    fields: rendered.fields,
  }, null, 2));
} finally {
  if (browser) await browser.close();
  await new Promise(resolveClose => server.close(resolveClose));
}
