import { createHash } from "node:crypto";
import { createServer } from "node:http";
import { readFile, writeFile } from "node:fs/promises";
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
const discoveryMode = args.get("discover-controls") === "true";
if (!baselinePdfPath || (!discoveryMode && (!pdfPath || !fieldsPath))) {
  throw new Error("usage: render_batch_check.mjs --baseline-pdf BLANK.pdf [--pdf FILLED.pdf --fields-json EXPECTED_FIELDS.json] [--discover-controls true]");
}
const expectedFields = discoveryMode ? [] : JSON.parse(await readFile(resolve(fieldsPath), "utf8"));
if (!discoveryMode && (!Array.isArray(expectedFields) || expectedFields.length === 0)) {
  throw new Error("expected-fields JSON must be a non-empty array");
}
const names = new Map();
const normalizeWidgetName = value => value.replace(/\[\d+\]/g, "");
let previousPage = -1;
for (const [index, item] of expectedFields.entries()) {
  const hasFieldName = typeof item.field_name === "string" && item.field_name.length > 0;
  const hasFieldNames = Array.isArray(item.field_names) && item.field_names.length > 0
    && item.field_names.every(name => typeof name === "string" && name.length > 0);
  const hasFieldLabel = typeof item.field_label === "string" && item.field_label.trim().length > 0;
  const fieldNames = hasFieldNames ? item.field_names : hasFieldName ? [item.field_name] : [];
  const hasValue = typeof item.expected_value === "string";
  const hasChecked = typeof item.expected_checked === "boolean";
  const hasSelectedIndex = Number.isInteger(item.expected_selected_index) && item.expected_selected_index >= 0;
  const hasRadioIndex = Number.isInteger(item.expected_radio_index) && item.expected_radio_index >= 0;
  const hasInitialValue = typeof item.expected_initial_value === "string";
  const hasWidgetOccurrence = Number.isInteger(item.widget_occurrence) && item.widget_occurrence >= 0;
  const hasFieldMatchIndex = Number.isInteger(item.field_match_index) && item.field_match_index >= 0;
  if (Object.hasOwn(item, "visibility_required") && typeof item.visibility_required !== "boolean") {
    throw new Error(`expected-fields entry ${index} visibility_required must be boolean`);
  }
  if (Object.hasOwn(item, "expected_initial_value") && (!hasValue || !hasInitialValue)) {
    throw new Error(`expected-fields entry ${index} may use expected_initial_value only with a string expected_value`);
  }
  if (Number(hasFieldName || hasFieldNames) + Number(hasFieldLabel) !== 1
      || (hasFieldName && hasFieldNames) || (fieldNames.length === 0 && !hasFieldLabel)
      || fieldNames.some(name => !name)
      || (fieldNames.length > 1 && !hasSelectedIndex)
      || (hasWidgetOccurrence && (fieldNames.length !== 1 || hasSelectedIndex || hasRadioIndex || hasChecked))
      || (hasFieldMatchIndex && !hasFieldLabel)
      || [hasValue, hasChecked, hasSelectedIndex, hasRadioIndex].filter(Boolean).length !== 1
      || !Number.isInteger(item.page_index)) {
    throw new Error(`expected-fields entry ${index} needs exactly one field_name, field_names, or field_label selector; one expected value/control state; and integer page_index`);
  }
  if (hasFieldLabel && (typeof item.template_path !== "string" || !item.template_path)) {
    throw new Error(`expected-fields entry ${index} needs template_path when selected by field_label`);
  }
  const identity = hasFieldLabel
    ? `label:${item.field_label}\u0000${item.template_path}`
    : `name:${fieldNames.map(normalizeWidgetName).join("\u0000")}`;
  const selector = hasWidgetOccurrence ? `widget:${item.widget_occurrence}`
    : hasFieldMatchIndex ? `label:${item.field_match_index}` : "group";
  const selectors = names.get(identity) ?? new Set();
  if (selectors.has("group") || (selector === "group" && selectors.size > 0)
      || selectors.has(selector)) {
    throw new Error(`duplicate expected field entry: ${hasFieldLabel ? item.field_label : fieldNames.join(", ")}`);
  }
  if (item.page_index < previousPage) throw new Error("expected-fields entries must be sorted by page_index");
  selectors.add(selector);
  names.set(identity, selectors);
  previousPage = item.page_index;
}

const baselinePdfBytes = await readFile(resolve(baselinePdfPath));
const pdfBytes = discoveryMode ? baselinePdfBytes : await readFile(resolve(pdfPath));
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
eventBus.on("pagesloaded",()=>resolve({pageCount:documentProxy.numPages,pureXfa:documentProxy.isPureXfa,scale:viewer.currentScale}));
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
    await page.evaluate(() => {
      window.craBatchFieldMatches = (element, target) => {
        if (target.label !== null) {
          const normalize = value => value.replace(/\s+/g, " ").trim();
          const ariaLabel = normalize(element.getAttribute("aria-label") ?? "");
          if (ariaLabel === target.label) return true;
          const caption = element.closest(".xfaLabel")
            ?.querySelector(".xfaCaptionForCheckButton")?.innerText ?? "";
          return ariaLabel === "" && normalize(caption) === target.label;
        }
        return target.names.includes(element.name.replace(/\[\d+\]/g, ""));
      };
    });
    if (discoveryMode) {
      const discovered = new Map();
      let previousScrollTop = -1;
      await page.waitForTimeout(300);
      for (let step = 0; step < info.pageCount * 4 + 20; step += 1) {
        const batch = await page.locator("input, textarea, select").evaluateAll(elements =>
          elements.flatMap(element => {
            const pageElement = element.closest(".page");
            if (!pageElement) return [];
            const rect = element.getBoundingClientRect();
            const pageCanvas = pageElement.querySelector(".canvasWrapper")
              ?? pageElement.querySelector("canvas");
            if (!pageCanvas) return [];
            const pageRect = pageCanvas.getBoundingClientRect();
            const style = getComputedStyle(element);
            const visible = style.display !== "none" && style.visibility !== "hidden"
              && Number(style.opacity) > 0 && rect.width > 0 && rect.height > 0
              && rect.right > 0 && rect.bottom > 0 && rect.left < innerWidth && rect.top < innerHeight;
            if (!visible || pageRect.width <= 0 || pageRect.height <= 0) return [];
            const caption = element.closest(".xfaLabel")
              ?.querySelector(".xfaCaptionForCheckButton")?.innerText ?? "";
            return [{
              field_name: element.name ?? "",
              xfa_field_id: element.getAttribute("fieldId"),
              field_label: (element.getAttribute("aria-label") || caption).replace(/\s+/g, " ").trim(),
              control_type: element instanceof HTMLInputElement ? element.type : element.tagName.toLowerCase(),
              page_index: pageElement.dataset.pageNumber ? Number(pageElement.dataset.pageNumber) - 1 : null,
              bbox_css_px: [rect.x - pageRect.x, rect.y - pageRect.y, rect.width, rect.height],
              page_size_css_px: [pageRect.width, pageRect.height],
            }];
          }),
        );
        for (const field of batch) {
          if (!Number.isInteger(field.page_index)) continue;
          const key = JSON.stringify([field.page_index, field.field_name, field.xfa_field_id,
            field.field_label, field.bbox_css_px.map(value => Math.round(value * 100) / 100)]);
          discovered.set(key, field);
        }
        const position = await page.evaluate(() => {
          const container = document.getElementById("viewerContainer");
          const next = Math.min(container.scrollTop + container.clientHeight * 0.75,
            container.scrollHeight - container.clientHeight);
          container.scrollTop = Math.max(0, next);
          return { top: container.scrollTop, max: container.scrollHeight - container.clientHeight };
        });
        if (position.top >= position.max || position.top === previousScrollTop) break;
        previousScrollTop = position.top;
        // XFA subforms can append additional controls after the page canvas is
        // visible. Let the layer settle before snapshotting the next viewport.
        await page.waitForTimeout(350);
      }
      const fields = [...discovered.values()].map(field => ({
        ...field,
        bbox_page_top_left_pdf_points: field.bbox_css_px.map(value => value / (info.scale * 96 / 72)),
        page_size_pdf_points: field.page_size_css_px.map(value => value / (info.scale * 96 / 72)),
        geometry_coordinate_space: "xfa_page_top_left_pdf_points",
        visible: true,
      })).sort((left, right) => left.page_index - right.page_index
        || left.bbox_page_top_left_pdf_points[1] - right.bbox_page_top_left_pdf_points[1]
        || left.bbox_page_top_left_pdf_points[0] - right.bbox_page_top_left_pdf_points[0]);
      await page.close();
      return { info, fields };
    }
    for (const expected of expectedFields) {
      // XFA array instances can have distinct source widget names which collapse
      // to the same PDF.js DOM name after removing occurrence indices. Keep the
      // rendered control set unique so a multi-widget choice is counted once.
      const targetNames = expected.field_label ? []
        : [...new Set((expected.field_names ?? [expected.field_name]).map(normalizeName))];
      const targetMatch = {
        names: targetNames,
        label: expected.field_label?.replace(/\s+/g, " ").trim() ?? null,
        matchIndex: expected.field_match_index ?? expected.widget_occurrence ?? 0,
      };
      const targetLabel = expected.field_label ?? expected.field_name ?? expected.field_names.join(", ");
      let found = false;
      for (let attempt = 0; attempt < info.pageCount * 2; attempt += 1) {
        found = await page.locator("input, textarea, select").evaluateAll((elements, target) =>
          elements.filter(element => window.craBatchFieldMatches(element, target)).length > target.matchIndex,
        targetMatch);
        if (found) break;
        await page.evaluate(() => {
          const container = document.getElementById("viewerContainer");
          container.scrollTop = Math.min(container.scrollTop + container.clientHeight * 0.8, container.scrollHeight);
        });
        await page.waitForTimeout(150);
      }
      if (!found) {
        const available = await page.locator("input, textarea, select").evaluateAll(elements => elements.map(element => ({
          name: element.name, label: element.getAttribute("aria-label"),
        })));
        throw new Error(`could not find rendered field ${targetLabel}; available controls: ${JSON.stringify(available)}`);
      }
      await page.locator("input, textarea, select").evaluateAll((elements, { target, occurrence }) => {
        const matches = elements.filter(element => window.craBatchFieldMatches(element, target));
        matches[occurrence ?? 0]?.scrollIntoView({ block: "center", inline: "center" });
      }, { target: targetMatch, occurrence: targetMatch.matchIndex });
      await page.waitForTimeout(30);
      const observed = await page.locator("input, textarea, select").evaluateAll((elements, { target, occurrence }) => {
        const matches = elements.filter(item => window.craBatchFieldMatches(item, target));
        const element = matches[occurrence ?? 0];
        if (!element) return null;
        const rect = element.getBoundingClientRect();
        const pageElement = element.closest(".page");
        const pageRect = pageElement?.getBoundingClientRect();
        const groupedMatches = occurrence === undefined ? matches : [element];
        const isRadioGroup = groupedMatches.length > 1 && groupedMatches.every(item =>
          item instanceof HTMLInputElement && item.type === "radio");
        const isCheckboxGroup = groupedMatches.length > 1 && groupedMatches.every(item =>
          item instanceof HTMLInputElement && item.type === "checkbox");
        const visible = (isRadioGroup || isCheckboxGroup ? groupedMatches : [element]).some(item => {
          const rect = item.getBoundingClientRect();
          const style = getComputedStyle(item);
          return style.display !== "none" && style.visibility !== "hidden"
            && Number(style.opacity) > 0 && rect.width > 0 && rect.height > 0
            && rect.right > 0 && rect.bottom > 0 && rect.left < innerWidth && rect.top < innerHeight;
        });
        return {
          name: element.name,
          xfa_field_id: element.getAttribute("fieldId"),
          value: isRadioGroup ? null : element.value,
          checked: isRadioGroup || isCheckboxGroup ? groupedMatches.some(item => item.checked)
            : element instanceof HTMLInputElement && ["checkbox", "radio"].includes(element.type)
            ? element.checked : null,
          checked_indices: isCheckboxGroup
            ? groupedMatches.flatMap((item, index) => item.checked ? [index] : []) : null,
          control_type: isRadioGroup ? "radio_group"
            : isCheckboxGroup ? "checkbox_group"
            : element instanceof HTMLInputElement ? element.type : element.tagName.toLowerCase(),
          radio_selected_index: isRadioGroup ? groupedMatches.findIndex(item => item.checked) : null,
          visible,
          bbox_viewport_css_px: [rect.x, rect.y, rect.width, rect.height],
          page_index: pageElement?.dataset.pageNumber
            ? Number(pageElement.dataset.pageNumber) - 1 : null,
          page_bbox_viewport_css_px: pageRect
            ? [pageRect.x, pageRect.y, pageRect.width, pageRect.height] : null,
          bbox_page_css_px: pageRect
            ? [rect.x - pageRect.x, rect.y - pageRect.y, rect.width, rect.height] : null,
        };
      }, { target: targetMatch, occurrence: targetMatch.matchIndex });
      if (!observed) throw new Error(`rendered field disappeared while inspecting: ${targetLabel}`);
      fields.push({
        field_name: observed.name,
        template_path: expected.template_path ?? null,
        field_label: expected.field_label ?? null,
        xfa_field_id: observed.xfa_field_id,
        value: observed.value,
        checked: observed.checked,
        checked_indices: observed.checked_indices,
        control_type: observed.control_type,
        radio_selected_index: observed.radio_selected_index,
        visible: observed.visible,
        bbox_viewport_css_px: observed.bbox_viewport_css_px,
        page_index: observed.page_index,
        bbox_page_css_px: observed.bbox_page_css_px,
        page_size_css_px: observed.page_bbox_viewport_css_px?.slice(2) ?? null,
        bbox_page_top_left_pdf_points: observed.bbox_page_css_px?.map(
          value => value / (info.scale * 96 / 72),
        ) ?? null,
        page_size_pdf_points: observed.page_bbox_viewport_css_px?.slice(2).map(
          value => value / (info.scale * 96 / 72),
        ) ?? null,
      });
    }
    await page.close();
    return { info, fields };
  };

  const baseline = await inspect("baseline");
  if (discoveryMode) {
    if (consoleErrors.length) throw new Error(`PDF.js page errors: ${consoleErrors.join("; ")}`);
    const report = {
      renderer: "Mozilla PDF.js",
      renderer_version: (await readFile(join(packageRoot, "package.json"), "utf8")).match(/"version"\s*:\s*"([^"]+)/)?.[1],
      template_sha256: createHash("sha256").update(baselinePdfBytes).digest("hex"),
      input_sha256: createHash("sha256").update(baselinePdfBytes).digest("hex"),
      page_count: baseline.info.pageCount,
      xfa_mode: baseline.info.pureXfa ? "pure_xfa" : "hybrid_pdf_with_xfa",
      geometry_discovery_status: "controls_discovered",
      geometry_coordinate_space: "xfa_page_top_left_pdf_points",
      css_pixels_per_pdf_point: baseline.info.scale * 96 / 72,
      discovered_control_count: baseline.fields.length,
      fields: baseline.fields,
    };
    const serialized = JSON.stringify(report, null, 2);
    if (args.has("output-json")) await writeFile(resolve(args.get("output-json")), serialized);
    else console.log(serialized);
  } else {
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
    geometry_coordinate_space: "xfa_page_top_left_pdf_points",
    css_pixels_per_pdf_point: rendered.info.scale * 96 / 72,
    fields: rendered.fields,
  }, null, 2));
  }
} finally {
  if (browser) await browser.close();
  await new Promise(resolveClose => server.close(resolveClose));
}
