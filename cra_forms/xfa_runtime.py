"""Conservative access to existing XFA dataset value nodes.

Paths are dot-separated local XML names relative to ``xfa:datasets/xfa:data``.
This intentionally does not execute XFA scripts or attempt layout rendering.
"""

from __future__ import annotations

import re
import os
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Mapping, Sequence

from pypdf import PdfReader, PdfWriter
from pypdf.generic import ArrayObject, BooleanObject, DecodedStreamObject, NameObject, TextStringObject

# XFA local element names may use Unicode letters (for example ``Rangée`` in
# French CRA templates).  Python's Unicode-aware ``\w`` keeps those names
# intact while excluding XML punctuation and digits at the first position.
_PATH_PART = re.compile(r"^[^\W\d][\w.-]*$")
_XFA_DATA_NS = "http://www.xfa.org/schema/xfa-data/1.0/"


def _packet_array(reader: PdfReader):
    root = reader.trailer["/Root"].get_object()
    acroform_ref = root.get("/AcroForm")
    if acroform_ref is None:
        raise ValueError("PDF has no AcroForm")
    acroform = acroform_ref.get_object()
    packets = acroform.get("/XFA")
    if not isinstance(packets, (ArrayObject, list, tuple)) or len(packets) % 2:
        raise ValueError("XFA packet array is missing or malformed")
    return acroform, packets


def _read_packet_data(packets, packet_name: str) -> tuple[int, bytes]:
    for i in range(0, len(packets), 2):
        if str(packets[i]) == packet_name:
            stream = packets[i + 1].get_object()
            if not hasattr(stream, "get_data"):
                raise ValueError(f"XFA {packet_name} packet is not a stream")
            return i + 1, stream.get_data()
    raise ValueError(f"XFA {packet_name} packet is missing")


def _split_escaped_path(path: str) -> list[str]:
    parts: list[str] = []
    current: list[str] = []
    escaped = False
    for character in path:
        if escaped:
            current.append(character)
            escaped = False
        elif character == "\\":
            escaped = True
        elif character == ".":
            parts.append("".join(current))
            current = []
        else:
            current.append(character)
    if escaped:
        raise ValueError(f"invalid XFA dataset path: {path!r}")
    parts.append("".join(current))
    return parts


def _path_parts(path: str) -> list[str]:
    parts = _split_escaped_path(path)
    if not parts or any(not _PATH_PART.fullmatch(part) for part in parts):
        raise ValueError(f"invalid XFA dataset path: {path!r}")
    return parts


def _data_root(data_xml: bytes) -> ET.Element:
    try:
        root = ET.fromstring(data_xml)
    except ET.ParseError as exc:
        raise ValueError("XFA datasets packet is invalid XML") from exc
    if not root.tag.endswith("datasets"):
        raise ValueError("XFA datasets packet has an unexpected root")
    data = next((child for child in root if child.tag.endswith("data")), None)
    if data is None:
        raise ValueError("XFA datasets packet has no data element")
    return data


def _dataset_document(data_xml: bytes) -> tuple[ET.Element, ET.Element]:
    try:
        root = ET.fromstring(data_xml)
    except ET.ParseError as exc:
        raise ValueError("XFA datasets packet is invalid XML") from exc
    if not root.tag.endswith("datasets"):
        raise ValueError("XFA datasets packet has an unexpected root")
    data = next((child for child in root if child.tag.endswith("data")), None)
    if data is None:
        raise ValueError("XFA datasets packet has no data element")
    return root, data


def _find_node(data_root: ET.Element, path: str) -> ET.Element:
    node = data_root
    for part in _path_parts(path):
        matches = [child for child in node if child.tag.rsplit("}", 1)[-1] == part]
        if len(matches) != 1:
            raise ValueError(f"XFA data node {path!r} is missing or ambiguous")
        node = matches[0]
    if node.get(f"{{{_XFA_DATA_NS}}}dataNode") == "dataGroup" or len(node):
        raise ValueError(f"XFA data node {path!r} is a data node group, not a value field")
    return node


def _find_repeated_nodes(data_root: ET.Element, path: str) -> list[ET.Element]:
    """Resolve repeated sibling value elements at the final dataset path segment."""
    parts = _path_parts(path)
    parent = data_root
    for part in parts[:-1]:
        matches = [child for child in parent if child.tag.rsplit("}", 1)[-1] == part]
        if len(matches) != 1:
            raise ValueError(f"XFA repeated data path {path!r} has a missing or ambiguous parent")
        parent = matches[0]
    nodes = [child for child in parent if child.tag.rsplit("}", 1)[-1] == parts[-1]]
    if len(nodes) < 2 or any(node.get(f"{{{_XFA_DATA_NS}}}dataNode") == "dataGroup" or len(node) for node in nodes):
        raise ValueError(f"XFA data path {path!r} is not a repeated leaf value")
    return nodes


def read_xfa_values(pdf_path: Path | str, dataset_paths: Sequence[str]) -> dict[str, str | None]:
    """Read existing leaf value nodes, returning ``None`` for blank elements."""
    values, errors = read_xfa_values_with_errors(pdf_path, dataset_paths)
    if errors:
        raise ValueError(next(iter(errors.values())))
    return values


def read_xfa_values_with_errors(
    pdf_path: Path | str, dataset_paths: Sequence[str],
) -> tuple[dict[str, str | None], dict[str, str]]:
    """Read each leaf independently so malformed paths do not hide other values."""
    reader = PdfReader(pdf_path, strict=True)
    if reader.is_encrypted and not reader.decrypt(""):
        raise ValueError("encrypted PDF cannot be opened with the empty password")
    _, packets = _packet_array(reader)
    _, datasets = _read_packet_data(packets, "datasets")
    data_root = _data_root(datasets)
    result: dict[str, str | None] = {}
    errors: dict[str, str] = {}
    for path in dataset_paths:
        if path in result:
            raise ValueError(f"duplicate XFA dataset path: {path}")
        try:
            result[path] = _find_node(data_root, path).text or None
        except ValueError as exc:
            errors[path] = str(exc)
    return result, errors


def read_xfa_repeated_values(pdf_path: Path | str, dataset_paths: Sequence[str]) -> dict[str, list[str | None]]:
    """Read ordered repeated sibling XFA leaf values by their shared path."""
    values, errors = read_xfa_repeated_values_with_errors(pdf_path, dataset_paths)
    if errors:
        raise ValueError(next(iter(errors.values())))
    return values


def read_xfa_repeated_values_with_errors(
    pdf_path: Path | str, dataset_paths: Sequence[str],
) -> tuple[dict[str, list[str | None]], dict[str, str]]:
    """Read each repeated path independently while retaining its failure reason."""
    reader = PdfReader(pdf_path, strict=True)
    if reader.is_encrypted and not reader.decrypt(""):
        raise ValueError("encrypted PDF cannot be opened with the empty password")
    _, packets = _packet_array(reader)
    _, datasets = _read_packet_data(packets, "datasets")
    data_root = _data_root(datasets)
    result: dict[str, list[str | None]] = {}
    errors: dict[str, str] = {}
    for path in dataset_paths:
        if path in result:
            raise ValueError(f"duplicate repeated XFA dataset path: {path}")
        try:
            result[path] = [node.text or None for node in _find_repeated_nodes(data_root, path)]
        except ValueError as exc:
            errors[path] = str(exc)
    return result, errors


def fill_xfa_values(
    source_pdf: Path | str,
    output_pdf: Path | str,
    values: Mapping[str, str],
    *,
    pdf_field_names: Mapping[str, str] | None = None,
    pdf_checkbox_states: Mapping[str, Mapping[str, str]] | None = None,
    pdf_checkbox_groups: Mapping[str, Sequence[Mapping[str, str]]] | None = None,
    repeated_values: Mapping[str, Sequence[str]] | None = None,
    pdf_field_path_aliases: Sequence[str] = (),
    acroform_values: Mapping[str, str] | None = None,
    acroform_radio_groups: Mapping[str, Mapping[str, Any]] | None = None,
) -> None:
    """Write XFA leaves, explicit native bindings, and proven AcroForm-only values."""
    repeated_values = repeated_values or {}
    acroform_values = acroform_values or {}
    acroform_radio_groups = acroform_radio_groups or {}
    pdf_field_path_aliases = set(pdf_field_path_aliases)
    if not values and not repeated_values and not acroform_values and not acroform_radio_groups:
        raise ValueError("at least one XFA dataset or native AcroForm value is required")
    if any(not isinstance(path, str) or not isinstance(value, str) for path, value in values.items()):
        raise TypeError("XFA dataset paths and values must be strings")
    if any(not isinstance(name, str) or not isinstance(value, str)
           for name, value in acroform_values.items()):
        raise TypeError("native AcroForm field names and values must be strings")
    if any(not isinstance(name, str) or not isinstance(group, Mapping)
           for name, group in acroform_radio_groups.items()):
        raise TypeError("native AcroForm radio groups must map field names to group mappings")
    pdf_field_names = pdf_field_names or {}
    pdf_checkbox_states = pdf_checkbox_states or {}
    pdf_checkbox_groups = pdf_checkbox_groups or {}
    if any(not isinstance(path, str) or not isinstance(items, Sequence) or isinstance(items, str)
           or not all(isinstance(value, str) for value in items) for path, items in repeated_values.items()):
        raise TypeError("repeated XFA dataset values must map string paths to sequences of strings")
    if set(values) & set(repeated_values):
        raise ValueError("a dataset path cannot be written as both a single value and repeated values")
    if (any(not isinstance(path, str) for path in pdf_field_path_aliases)
            or not pdf_field_path_aliases.issubset(values)):
        raise ValueError("PDF field path aliases must name supplied XFA dataset paths")
    if any(path not in values for path in pdf_field_names):
        raise ValueError("PDF field mappings must refer to supplied XFA dataset values")
    if any(path not in pdf_field_names for path in pdf_checkbox_states):
        raise ValueError("checkbox state mappings require an explicit PDF field mapping")
    if any(path not in values and path not in repeated_values for path in pdf_checkbox_groups):
        raise ValueError("checkbox group mappings must refer to supplied XFA dataset values")
    if set(pdf_checkbox_groups) & set(pdf_field_names):
        raise ValueError("checkbox group paths cannot also use a single PDF field mapping")
    if any(not isinstance(path, str) or not isinstance(name, str) for path, name in pdf_field_names.items()):
        raise TypeError("PDF field mappings must contain string paths")
    for dataset_path, pdf_field_name in pdf_field_names.items():
        dataset_leaf = _path_parts(dataset_path)[-1]
        pdf_leaf = re.sub(r"\[\d+\]$", "", _split_escaped_path(pdf_field_name)[-1])
        if dataset_leaf != pdf_leaf and dataset_path not in pdf_field_path_aliases:
            raise ValueError("PDF field path leaf must match the XFA dataset value name")
    for dataset_path, widgets in pdf_checkbox_groups.items():
        dataset_leaf = _path_parts(dataset_path)[-1]
        if not widgets:
            raise ValueError("checkbox group mapping must include at least one widget")
        for widget in widgets:
            name = widget.get("pdf_field_name")
            if (not isinstance(name, str)
                    or re.sub(r"\[\d+\]$", "", _split_escaped_path(name)[-1]) != dataset_leaf):
                raise ValueError("PDF checkbox path leaf must match the XFA dataset value name")
    if Path(source_pdf).resolve() == Path(output_pdf).resolve():
        raise ValueError("output PDF must not overwrite its source")

    reader = PdfReader(source_pdf, strict=True)
    if reader.is_encrypted and not reader.decrypt(""):
        raise ValueError("encrypted PDF cannot be opened with the empty password")
    _, packets = _packet_array(reader)
    packet_index, datasets = _read_packet_data(packets, "datasets")
    document_root, data_root = _dataset_document(datasets)
    for path, value in values.items():
        _find_node(data_root, path).text = value
    for path, repeated in repeated_values.items():
        nodes = _find_repeated_nodes(data_root, path)
        if len(nodes) != len(repeated):
            raise ValueError(f"XFA repeated data path {path!r} has {len(nodes)} nodes, expected {len(repeated)}")
        for node, value in zip(nodes, repeated, strict=True):
            node.text = value

    serialized = (ET.tostring(document_root, encoding="utf-8", xml_declaration=True)
                  if values or repeated_values else None)
    writer = PdfWriter()
    # append() rebuilds the document into an unencrypted writer while retaining
    # AcroForm/XFA; clone_from currently cannot clone some encrypted CRA streams.
    writer.append(reader)
    source_root = reader.trailer["/Root"].get_object()
    if source_root.get("/NeedsRendering") is not None:
        writer._root_object[NameObject("/NeedsRendering")] = BooleanObject(
            bool(source_root["/NeedsRendering"])
        )
    if source_root.get("/Lang") is not None:
        writer._root_object[NameObject("/Lang")] = source_root["/Lang"]
    writer_acroform = writer._root_object["/AcroForm"].get_object()
    if serialized is not None:
        writer_packets = writer_acroform["/XFA"]
        stream = DecodedStreamObject()
        stream.set_data(serialized)
        writer_packets[packet_index] = writer._add_object(stream)
        writer_acroform[NameObject("/XFA")] = ArrayObject(writer_packets)
    pdf_fields = writer.get_fields() or {}
    for dataset_path, pdf_field_name in pdf_field_names.items():
        pdf_field = pdf_fields.get(pdf_field_name)
        if pdf_field is None:
            raise ValueError(f"PDF field {pdf_field_name!r} is missing")
        field_object = pdf_field.indirect_reference.get_object()
        field_type = str(field_object.get("/FT"))
        if field_type == "/Btn":
            mapping = pdf_checkbox_states.get(dataset_path)
            if mapping is None:
                raise ValueError(f"PDF checkbox {pdf_field_name!r} has no verified XFA state mapping")
            xfa_value = values[dataset_path]
            if xfa_value == mapping.get("xfa_on"):
                pdf_state = mapping.get("pdf_on")
            elif xfa_value == mapping.get("xfa_off"):
                pdf_state = mapping.get("pdf_off")
            else:
                raise ValueError(f"XFA checkbox value for {pdf_field_name!r} is outside its verified states")
            if pdf_state not in {str(state) for state in (pdf_field.get("/_States_") or [])}:
                raise ValueError(f"PDF checkbox state for {pdf_field_name!r} is not declared by the widget")
            field_object[NameObject("/V")] = NameObject(pdf_state)
            if mapping.get("widget_kind") == "radio_group":
                kids = field_object.get("/Kids") or []
                if len(kids) != 2:
                    raise ValueError(f"PDF radio group {pdf_field_name!r} must have exactly two widgets")
                for kid_ref in kids:
                    kid = kid_ref.get_object()
                    normal = kid.get("/AP", {}).get("/N", {})
                    on_states = [str(state) for state in normal.keys() if str(state) != "/Off"]
                    if len(on_states) != 1:
                        raise ValueError(f"PDF radio widget in {pdf_field_name!r} has ambiguous appearance states")
                    kid[NameObject("/AS")] = NameObject(on_states[0] if on_states[0] == pdf_state else "/Off")
            else:
                field_object[NameObject("/AS")] = NameObject(pdf_state)
            continue
        if field_type not in {"/Tx", "/Ch"}:
            raise ValueError(f"PDF field {pdf_field_name!r} is not a supported text or choice field")
        field_object[NameObject("/V")] = TextStringObject(values[dataset_path])
    for dataset_path, widgets in pdf_checkbox_groups.items():
        if dataset_path in values:
            selected_value = values[dataset_path]
            selected_values = set(selected_value) if not isinstance(selected_value, str) else {selected_value}
            checked_by_option = {widget["option_value"]: widget["option_value"] in selected_values
                                 for widget in widgets}
        else:
            repeated = repeated_values[dataset_path]
            if len(repeated) != len(widgets):
                raise ValueError("repeated XFA checkbox values and widget mappings must have equal lengths")
            checked_by_option = {}
            for widget, xfa_value in zip(widgets, repeated, strict=True):
                if xfa_value == widget.get("xfa_on"):
                    checked = True
                elif xfa_value == widget.get("xfa_off"):
                    checked = False
                else:
                    raise ValueError(f"XFA checkbox value for {widget['pdf_field_name']!r} is outside its mapped states")
                checked_by_option[widget["option_value"]] = checked
        for widget in widgets:
            pdf_field_name = widget["pdf_field_name"]
            pdf_field = pdf_fields.get(pdf_field_name)
            if pdf_field is None or str(pdf_field.get("/FT")) != "/Btn":
                raise ValueError(f"PDF checkbox {pdf_field_name!r} is missing or is not a button")
            pdf_state = widget["pdf_on"] if checked_by_option[widget["option_value"]] else widget["pdf_off"]
            available_states = {str(state) for state in (pdf_field.get("/_States_") or [])}
            if pdf_state not in available_states:
                raise ValueError(f"PDF checkbox state for {pdf_field_name!r} is not declared by the widget")
            field_object = pdf_field.indirect_reference.get_object()
            field_object[NameObject("/V")] = NameObject(pdf_state)
            field_object[NameObject("/AS")] = NameObject(pdf_state)
    for name, value in acroform_values.items():
        pdf_field = pdf_fields.get(name)
        if pdf_field is None:
            raise ValueError(f"PDF field {name!r} is missing")
        field_object = pdf_field.indirect_reference.get_object()
        if str(field_object.get("/FT")) == "/Btn":
            annotations = field_object.get("/Kids") or [pdf_field.indirect_reference]
            if len(annotations) != 1:
                raise ValueError(f"AcroForm-only button {name!r} must have exactly one widget")
            annotation = annotations[0].get_object()
            normal = annotation.get("/AP")
            normal = normal.get_object().get("/N") if normal is not None else None
            normal = normal.get_object() if normal is not None else None
            allowed = {str(state) for state in (pdf_field.get("/_States_") or [])}
            if normal is None or value not in allowed or value not in {str(state) for state in normal.keys()}:
                raise ValueError(f"AcroForm-only button state for {name!r} is not declared by its widget")
            annotation[NameObject("/AS")] = NameObject(value)
            field_object[NameObject("/V")] = NameObject(value)
            continue
        if str(field_object.get("/FT")) not in {"/Tx", "/Ch"}:
            raise ValueError(f"AcroForm-only field {name!r} is not a supported text or choice field")
        field_object[NameObject("/V")] = TextStringObject(value)
    for name, group in acroform_radio_groups.items():
        pdf_field = pdf_fields.get(name)
        if pdf_field is None or str(pdf_field.get("/FT")) != "/Btn":
            raise ValueError(f"PDF radio group {name!r} is missing or is not a button")
        field_object = pdf_field.indirect_reference.get_object()
        kids = field_object.get("/Kids") or []
        on_states = group.get("widget_on_states")
        selected_index = group.get("selected_index")
        if (not isinstance(selected_index, int) or not isinstance(on_states, Sequence)
                or isinstance(on_states, str) or len(kids) != len(on_states)
                or len(kids) < 2 or not 0 <= selected_index < len(kids)):
            raise ValueError(f"PDF radio group {name!r} has an incomplete widget mapping")
        if not int(field_object.get("/Ff", 0)) & (1 << 15):
            raise ValueError(f"PDF field {name!r} is not a radio group")
        selected_state = str(on_states[selected_index])
        for index, (reference, on_state) in enumerate(zip(kids, on_states, strict=True)):
            kid = reference.get_object()
            appearance = kid.get("/AP")
            appearance = appearance.get_object() if hasattr(appearance, "get_object") else appearance
            normal = appearance.get("/N") if appearance else None
            normal = normal.get_object() if hasattr(normal, "get_object") else normal
            if normal is None:
                raise ValueError(f"PDF radio widget mapping for {name!r} has no appearance")
            expected = str(on_state) if index == selected_index else "/Off"
            if index == selected_index and expected not in {str(state) for state in normal.keys()}:
                raise ValueError(f"PDF radio widget mapping for {name!r} is not verified")
            kid[NameObject("/AS")] = NameObject(expected)
        field_object[NameObject("/V")] = NameObject(selected_state)
    output_path = Path(output_pdf)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    temp_path = None
    try:
        with tempfile.NamedTemporaryFile(dir=output_path.parent, prefix=f".{output_path.name}.", suffix=".tmp", delete=False) as output:
            temp_path = Path(output.name)
            writer.write(output)
        os.replace(temp_path, output_path)
    finally:
        if temp_path is not None and temp_path.exists():
            temp_path.unlink()


def fill_acroform_values(
    source_pdf: Path | str,
    output_pdf: Path | str,
    values: Mapping[str, str],
    radio_groups: Mapping[str, Mapping[str, Any]] | None = None,
    button_states: Mapping[str, str] | None = None,
) -> None:
    """Write values through exact native AcroForm field paths, preserving XFA packets."""
    if not values:
        raise ValueError("at least one AcroForm field value is required")
    if any(not isinstance(name, str) or not isinstance(value, str) for name, value in values.items()):
        raise TypeError("AcroForm field names and values must be strings")
    if Path(source_pdf).resolve() == Path(output_pdf).resolve():
        raise ValueError("output PDF must not overwrite its source")
    reader = PdfReader(source_pdf, strict=True)
    if reader.is_encrypted and not reader.decrypt(""):
        raise ValueError("encrypted PDF cannot be opened with the empty password")
    writer = PdfWriter()
    writer.append(reader)
    writer_acroform = writer._root_object["/AcroForm"].get_object()
    pdf_fields = writer.get_fields() or {}
    for name, value in values.items():
        field = pdf_fields.get(name)
        if field is None:
            raise ValueError(f"PDF field {name!r} is missing")
        field_object = field.indirect_reference.get_object()
        if str(field_object.get("/FT")) == "/Btn" and radio_groups and name in radio_groups:
            group = radio_groups[name]
            kids = field_object.get("/Kids") or []
            on_states = group.get("widget_on_states") or []
            selected_index = group.get("selected_index")
            if (not isinstance(selected_index, int) or selected_index < 0
                    or len(kids) != len(on_states) or selected_index >= len(kids)):
                raise ValueError(f"PDF radio group {name!r} has an incomplete widget mapping")
            selected_state = on_states[selected_index]
            for index, (kid_reference, on_state) in enumerate(zip(kids, on_states, strict=True)):
                kid = kid_reference.get_object()
                normal = kid.get("/AP")
                normal = normal.get_object().get("/N") if normal is not None else None
                normal = normal.get_object() if normal is not None else None
                expected_state = str(on_state) if index == selected_index else "/Off"
                if normal is None or (index == selected_index and str(on_state) not in {str(state) for state in normal.keys()}):
                    raise ValueError(f"PDF radio widget mapping for {name!r} is not verified")
                kid[NameObject("/AS")] = NameObject(expected_state)
            field_object[NameObject("/V")] = NameObject(selected_state)
        elif str(field_object.get("/FT")) == "/Btn" and button_states and name in button_states:
            state = button_states[name]
            annotations = field_object.get("/Kids") or [field.indirect_reference]
            if not annotations:
                raise ValueError(f"PDF button field {name!r} has no widget annotation")
            for annotation_reference in annotations:
                annotation = annotation_reference.get_object()
                normal = annotation.get("/AP")
                normal = normal.get_object().get("/N") if normal is not None else None
                normal = normal.get_object() if normal is not None else None
                if normal is None or (state != "/Off" and state not in {str(item) for item in normal.keys()}):
                    raise ValueError(f"PDF button state for {name!r} is not declared by its widget")
                annotation[NameObject("/AS")] = NameObject(state)
                annotation[NameObject("/V")] = NameObject(state)
            field_object[NameObject("/V")] = NameObject(state)
        else:
            if str(field_object.get("/FT")) not in {"/Tx", "/Ch"}:
                raise ValueError(f"PDF field {name!r} is not a supported text or choice field")
            field_object[NameObject("/V")] = TextStringObject(value)
    # Hybrid XFA viewers may otherwise prefer a stale template/default value
    # over the native AcroForm value we just wrote. Ask the viewer to rebuild
    # native appearances from the updated field values.
    writer_acroform[NameObject("/NeedAppearances")] = BooleanObject(True)
    output_path = Path(output_pdf)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    temp_path = None
    try:
        with tempfile.NamedTemporaryFile(dir=output_path.parent, prefix=f".{output_path.name}.", suffix=".tmp", delete=False) as output:
            temp_path = Path(output.name)
            writer.write(output)
        os.replace(temp_path, output_path)
    finally:
        if temp_path is not None and temp_path.exists():
            temp_path.unlink()
