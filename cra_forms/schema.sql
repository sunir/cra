PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS forms (
    form_id TEXT PRIMARY KEY,
    family TEXT NOT NULL CHECK(family IN ('T1', 'T2')),
    role TEXT NOT NULL CHECK(role IN ('return', 'supporting_input', 'schedule', 'instruction'))
);

CREATE TABLE IF NOT EXISTS form_localizations (
    form_id TEXT NOT NULL REFERENCES forms(form_id),
    language TEXT NOT NULL CHECK(language IN ('en', 'fr')),
    title TEXT NOT NULL,
    purpose TEXT NOT NULL,
    purpose_status TEXT NOT NULL DEFAULT 'source_text_candidate',
    landing_url TEXT NOT NULL,
    PRIMARY KEY(form_id, language)
);

CREATE TABLE IF NOT EXISTS form_localization_sources (
    form_id TEXT NOT NULL,
    language TEXT NOT NULL,
    metadata_key TEXT NOT NULL CHECK(metadata_key IN ('title', 'purpose')),
    source_url TEXT NOT NULL,
    source_sha256 TEXT NOT NULL,
    source_text TEXT NOT NULL,
    extraction_method TEXT NOT NULL,
    review_status TEXT NOT NULL,
    PRIMARY KEY(form_id, language, metadata_key, source_sha256),
    FOREIGN KEY(form_id, language) REFERENCES form_localizations(form_id, language)
);

CREATE TABLE IF NOT EXISTS editions (
    edition_id TEXT PRIMARY KEY,
    form_id TEXT NOT NULL REFERENCES forms(form_id),
    applicability TEXT NOT NULL,
    published_date TEXT
);

CREATE TABLE IF NOT EXISTS edition_localizations (
    edition_id TEXT NOT NULL REFERENCES editions(edition_id),
    language TEXT NOT NULL CHECK(language IN ('en', 'fr')),
    title TEXT NOT NULL,
    purpose TEXT NOT NULL,
    purpose_status TEXT NOT NULL DEFAULT 'source_text_candidate',
    landing_url TEXT NOT NULL,
    PRIMARY KEY(edition_id, language)
);

CREATE TABLE IF NOT EXISTS edition_localization_sources (
    edition_id TEXT NOT NULL,
    language TEXT NOT NULL,
    metadata_key TEXT NOT NULL CHECK(metadata_key IN ('title', 'purpose')),
    source_url TEXT NOT NULL,
    source_sha256 TEXT NOT NULL,
    source_text TEXT NOT NULL,
    extraction_method TEXT NOT NULL,
    review_status TEXT NOT NULL,
    PRIMARY KEY(edition_id, language, metadata_key, source_sha256),
    FOREIGN KEY(edition_id, language) REFERENCES edition_localizations(edition_id, language)
);

CREATE TABLE IF NOT EXISTS artifacts (
    sha256 TEXT PRIMARY KEY,
    edition_id TEXT NOT NULL REFERENCES editions(edition_id),
    source_url TEXT NOT NULL,
    language TEXT NOT NULL CHECK(language IN ('en', 'fr')),
    byte_size INTEGER NOT NULL CHECK(byte_size > 0),
    media_type TEXT NOT NULL,
    resource_kind TEXT NOT NULL DEFAULT 'fillable_pdf_candidate',
    has_xfa INTEGER NOT NULL CHECK(has_xfa IN (0, 1)),
    xfa_template_sha256 TEXT,
    page_count INTEGER NOT NULL CHECK(page_count > 0),
    field_count INTEGER NOT NULL CHECK(field_count >= 0),
    widget_count INTEGER NOT NULL CHECK(widget_count >= 0),
    signature_status TEXT NOT NULL DEFAULT 'not_assessed',
    signature_evidence_json TEXT NOT NULL DEFAULT '[]',
    UNIQUE(edition_id, language, sha256)
);

-- Layout profiles describe official output documents such as an NOA for which
-- CRA publishes guidance and partial illustrations rather than a blank PDF.
CREATE TABLE IF NOT EXISTS document_layout_profiles (
    profile_id TEXT PRIMARY KEY,
    family TEXT NOT NULL CHECK(family IN ('T1','T2')),
    document_type TEXT NOT NULL,
    role TEXT NOT NULL,
    fill_supported INTEGER NOT NULL CHECK(fill_supported IN (0,1)),
    geometry_status TEXT NOT NULL,
    source_date TEXT NOT NULL,
    profile_sha256 TEXT NOT NULL,
    notes_json TEXT NOT NULL DEFAULT '[]'
);

CREATE TABLE IF NOT EXISTS document_layout_profile_localizations (
    profile_id TEXT NOT NULL REFERENCES document_layout_profiles(profile_id),
    language TEXT NOT NULL CHECK(language IN ('en','fr')),
    title TEXT NOT NULL,
    purpose TEXT NOT NULL,
    source_url TEXT NOT NULL,
    illustration_url TEXT NOT NULL,
    illustration_alt TEXT NOT NULL,
    source_snapshot_sha256 TEXT NOT NULL,
    review_status TEXT NOT NULL,
    PRIMARY KEY(profile_id, language)
);

CREATE TABLE IF NOT EXISTS document_layout_sections (
    profile_id TEXT NOT NULL REFERENCES document_layout_profiles(profile_id),
    section_key TEXT NOT NULL,
    display_order INTEGER NOT NULL CHECK(display_order >= 0),
    optional INTEGER NOT NULL CHECK(optional IN (0,1)),
    location_hint TEXT NOT NULL,
    geometry_status TEXT NOT NULL,
    PRIMARY KEY(profile_id, section_key),
    UNIQUE(profile_id, display_order)
);

CREATE TABLE IF NOT EXISTS document_layout_section_localizations (
    profile_id TEXT NOT NULL,
    section_key TEXT NOT NULL,
    language TEXT NOT NULL CHECK(language IN ('en','fr')),
    title TEXT NOT NULL,
    description TEXT NOT NULL,
    PRIMARY KEY(profile_id, section_key, language),
    FOREIGN KEY(profile_id, section_key)
        REFERENCES document_layout_sections(profile_id, section_key),
    FOREIGN KEY(profile_id, language)
        REFERENCES document_layout_profile_localizations(profile_id, language)
);

CREATE TABLE IF NOT EXISTS document_layout_fields (
    profile_id TEXT NOT NULL,
    field_key TEXT NOT NULL,
    section_key TEXT NOT NULL,
    value_type TEXT NOT NULL,
    cardinality TEXT NOT NULL CHECK(cardinality IN ('one','optional','repeating')),
    sensitivity TEXT NOT NULL,
    normalization_pattern TEXT,
    currency TEXT,
    location_hint TEXT NOT NULL,
    geometry_status TEXT NOT NULL,
    PRIMARY KEY(profile_id, field_key),
    FOREIGN KEY(profile_id, section_key)
        REFERENCES document_layout_sections(profile_id, section_key)
);

CREATE TABLE IF NOT EXISTS document_layout_field_localizations (
    profile_id TEXT NOT NULL,
    field_key TEXT NOT NULL,
    language TEXT NOT NULL CHECK(language IN ('en','fr')),
    label TEXT NOT NULL,
    description TEXT NOT NULL,
    label_status TEXT NOT NULL,
    PRIMARY KEY(profile_id, field_key, language),
    FOREIGN KEY(profile_id, field_key)
        REFERENCES document_layout_fields(profile_id, field_key),
    FOREIGN KEY(profile_id, language)
        REFERENCES document_layout_profile_localizations(profile_id, language)
);

CREATE TABLE IF NOT EXISTS document_layout_field_options (
    profile_id TEXT NOT NULL,
    field_key TEXT NOT NULL,
    option_index INTEGER NOT NULL CHECK(option_index >= 0),
    option_value TEXT NOT NULL,
    PRIMARY KEY(profile_id, field_key, option_index),
    UNIQUE(profile_id, field_key, option_value),
    FOREIGN KEY(profile_id, field_key)
        REFERENCES document_layout_fields(profile_id, field_key)
);

CREATE TABLE IF NOT EXISTS document_layout_field_option_localizations (
    profile_id TEXT NOT NULL,
    field_key TEXT NOT NULL,
    option_index INTEGER NOT NULL,
    language TEXT NOT NULL CHECK(language IN ('en','fr')),
    label TEXT NOT NULL,
    PRIMARY KEY(profile_id, field_key, option_index, language),
    FOREIGN KEY(profile_id, field_key, option_index)
        REFERENCES document_layout_field_options(profile_id, field_key, option_index),
    FOREIGN KEY(profile_id, language)
        REFERENCES document_layout_profile_localizations(profile_id, language)
);

CREATE TABLE IF NOT EXISTS document_layout_item_fields (
    profile_id TEXT NOT NULL,
    parent_field_key TEXT NOT NULL,
    item_key TEXT NOT NULL,
    value_type TEXT NOT NULL,
    normalization_pattern TEXT,
    currency TEXT,
    PRIMARY KEY(profile_id, parent_field_key, item_key),
    FOREIGN KEY(profile_id, parent_field_key)
        REFERENCES document_layout_fields(profile_id, field_key)
);

CREATE TABLE IF NOT EXISTS document_layout_item_field_localizations (
    profile_id TEXT NOT NULL,
    parent_field_key TEXT NOT NULL,
    item_key TEXT NOT NULL,
    language TEXT NOT NULL CHECK(language IN ('en','fr')),
    label TEXT NOT NULL,
    description TEXT NOT NULL,
    PRIMARY KEY(profile_id, parent_field_key, item_key, language),
    FOREIGN KEY(profile_id, parent_field_key, item_key)
        REFERENCES document_layout_item_fields(profile_id, parent_field_key, item_key),
    FOREIGN KEY(profile_id, language)
        REFERENCES document_layout_profile_localizations(profile_id, language)
);

CREATE TABLE IF NOT EXISTS pages (
    sha256 TEXT NOT NULL REFERENCES artifacts(sha256),
    page_index INTEGER NOT NULL CHECK(page_index >= 0),
    width REAL NOT NULL,
    height REAL NOT NULL,
    rotation INTEGER NOT NULL,
    text_content TEXT NOT NULL,
    text_status TEXT NOT NULL,
    media_x0 REAL NOT NULL,
    media_y0 REAL NOT NULL,
    media_x1 REAL NOT NULL,
    media_y1 REAL NOT NULL,
    crop_x0 REAL NOT NULL,
    crop_y0 REAL NOT NULL,
    crop_x1 REAL NOT NULL,
    crop_y1 REAL NOT NULL,
    PRIMARY KEY(sha256, page_index)
);

CREATE TABLE IF NOT EXISTS page_text_spans (
    sha256 TEXT NOT NULL,
    page_index INTEGER NOT NULL,
    span_index INTEGER NOT NULL CHECK(span_index >= 0),
    x0 REAL NOT NULL,
    y0 REAL NOT NULL,
    x1 REAL NOT NULL,
    y1 REAL NOT NULL,
    text TEXT NOT NULL,
    font TEXT,
    font_size REAL,
    font_flags INTEGER,
    color INTEGER,
    coordinate_space TEXT NOT NULL,
    extraction_method TEXT NOT NULL,
    PRIMARY KEY(sha256, page_index, span_index),
    FOREIGN KEY(sha256, page_index) REFERENCES pages(sha256, page_index)
);

CREATE TABLE IF NOT EXISTS page_vector_items (
    sha256 TEXT NOT NULL,
    page_index INTEGER NOT NULL,
    drawing_index INTEGER NOT NULL CHECK(drawing_index >= 0),
    item_index INTEGER NOT NULL CHECK(item_index >= 0),
    item_type TEXT NOT NULL CHECK(item_type IN ('line', 'rect')),
    x0 REAL NOT NULL,
    y0 REAL NOT NULL,
    x1 REAL NOT NULL,
    y1 REAL NOT NULL,
    stroke_json TEXT,
    fill_json TEXT,
    stroke_width REAL,
    coordinate_space TEXT NOT NULL,
    extraction_method TEXT NOT NULL,
    PRIMARY KEY(sha256, page_index, drawing_index, item_index),
    FOREIGN KEY(sha256, page_index) REFERENCES pages(sha256, page_index)
);

CREATE TABLE IF NOT EXISTS static_field_candidates (
    sha256 TEXT NOT NULL,
    field_id TEXT NOT NULL,
    page_index INTEGER NOT NULL,
    identifier_kind TEXT NOT NULL,
    printed_identifier TEXT,
    occurrence INTEGER NOT NULL CHECK(occurrence >= 0),
    value_type TEXT NOT NULL,
    description TEXT NOT NULL,
    x0 REAL NOT NULL,
    y0 REAL NOT NULL,
    x1 REAL NOT NULL,
    y1 REAL NOT NULL,
    decimal_divider_x REAL,
    label_x0 REAL NOT NULL,
    label_y0 REAL NOT NULL,
    label_x1 REAL NOT NULL,
    label_y1 REAL NOT NULL,
    coordinate_space TEXT NOT NULL,
    extraction_method TEXT NOT NULL,
    evidence_json TEXT NOT NULL DEFAULT '{}',
    status TEXT NOT NULL,
    PRIMARY KEY(sha256, field_id),
    FOREIGN KEY(sha256, page_index) REFERENCES pages(sha256, page_index)
);

CREATE TABLE IF NOT EXISTS static_field_candidate_reviews (
    review_id INTEGER PRIMARY KEY AUTOINCREMENT,
    sha256 TEXT NOT NULL,
    field_id TEXT NOT NULL,
    candidate_fingerprint TEXT NOT NULL,
    reviewer TEXT NOT NULL,
    rationale TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY(sha256, field_id) REFERENCES static_field_candidates(sha256, field_id)
        ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS static_field_references (
    sha256 TEXT NOT NULL,
    source_field_id TEXT NOT NULL,
    target_form_id TEXT NOT NULL,
    target_identifier TEXT NOT NULL,
    target_identifier_kind TEXT NOT NULL,
    language TEXT NOT NULL CHECK(language IN ('en', 'fr')),
    relationship TEXT NOT NULL,
    evidence_text TEXT NOT NULL,
    PRIMARY KEY(sha256, source_field_id, target_form_id, target_identifier),
    FOREIGN KEY(sha256, source_field_id) REFERENCES static_field_candidates(sha256, field_id)
);

CREATE TABLE IF NOT EXISTS pdf_fields (
    sha256 TEXT NOT NULL REFERENCES artifacts(sha256),
    field_name TEXT NOT NULL,
    field_type TEXT,
    flags INTEGER,
    raw_value TEXT,
    options_json TEXT,
    PRIMARY KEY(sha256, field_name)
);

CREATE TABLE IF NOT EXISTS xfa_fields (
    sha256 TEXT NOT NULL REFERENCES artifacts(sha256),
    template_path TEXT NOT NULL,
    field_name TEXT NOT NULL,
    input_type TEXT,
    control_type TEXT,
    format_picture TEXT,
    printed_identifier TEXT,
    identifier_kind TEXT,
    accessible_label TEXT,
    native_accessible_label TEXT,
    accessible_label_method TEXT NOT NULL DEFAULT 'none',
    fill_instruction_candidate TEXT,
    instruction_extraction_method TEXT,
    max_length INTEGER,
    control_states_json TEXT,
    bind_match TEXT,
    bind_ref TEXT,
    dataset_path_candidate TEXT,
    dataset_match_status TEXT NOT NULL DEFAULT 'unmapped',
    access TEXT,
    PRIMARY KEY(sha256, template_path)
);

-- XFA may contain multiple positioned field instances with the same template
-- path (for example repeated named checkboxes). Keep each raw instance even
-- when the path-level candidate table cannot represent it as a unique binding.
CREATE TABLE IF NOT EXISTS xfa_field_instances (
    sha256 TEXT NOT NULL REFERENCES artifacts(sha256),
    template_path TEXT NOT NULL,
    instance_index INTEGER NOT NULL CHECK(instance_index >= 0),
    field_name TEXT NOT NULL,
    input_type TEXT,
    control_type TEXT,
    format_picture TEXT,
    printed_identifier TEXT,
    identifier_kind TEXT,
    accessible_label TEXT,
    native_accessible_label TEXT,
    accessible_label_method TEXT NOT NULL DEFAULT 'none',
    fill_instruction_candidate TEXT,
    instruction_extraction_method TEXT,
    max_length INTEGER,
    control_states_json TEXT,
    bind_match TEXT,
    bind_ref TEXT,
    dataset_path_candidate TEXT,
    dataset_match_status TEXT NOT NULL DEFAULT 'unmapped',
    access TEXT,
    PRIMARY KEY(sha256, template_path, instance_index)
);

-- Renderer-derived geometry is separate from the raw XFA template path because
-- layout can paginate into virtual pages that do not exist in the PDF page tree.
CREATE TABLE IF NOT EXISTS xfa_rendered_geometry (
    sha256 TEXT NOT NULL,
    template_path TEXT NOT NULL,
    instance_index INTEGER NOT NULL CHECK(instance_index >= 0),
    renderer TEXT NOT NULL,
    renderer_version TEXT NOT NULL,
    page_index INTEGER NOT NULL CHECK(page_index >= 0),
    x0 REAL NOT NULL,
    y0 REAL NOT NULL,
    x1 REAL NOT NULL,
    y1 REAL NOT NULL,
    page_width_points REAL NOT NULL CHECK(page_width_points > 0),
    page_height_points REAL NOT NULL CHECK(page_height_points > 0),
    coordinate_space TEXT NOT NULL CHECK(coordinate_space='xfa_page_top_left_pdf_points'),
    css_pixels_per_pdf_point REAL NOT NULL CHECK(css_pixels_per_pdf_point > 0),
    pdfjs_field_id TEXT,
    source_label TEXT NOT NULL,
    input_pdf_sha256 TEXT NOT NULL,
    extraction_method TEXT NOT NULL,
    evidence_json TEXT NOT NULL,
    PRIMARY KEY(sha256, template_path, instance_index, renderer, renderer_version),
    FOREIGN KEY(sha256, template_path, instance_index)
        REFERENCES xfa_field_instances(sha256, template_path, instance_index)
);

-- Reviewer corrections are source- and raw-field-version specific. Raw XFA
-- extraction stays unchanged; only the selected normalization candidate is overlaid.
CREATE TABLE IF NOT EXISTS mapping_overrides (
    sha256 TEXT NOT NULL,
    template_path TEXT NOT NULL,
    revision INTEGER NOT NULL CHECK(revision > 0),
    source_fingerprint TEXT NOT NULL,
    identifier_kind TEXT NOT NULL,
    printed_identifier TEXT NOT NULL,
    reviewer TEXT NOT NULL,
    rationale TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    active INTEGER NOT NULL DEFAULT 1 CHECK(active IN (0, 1)),
    PRIMARY KEY(sha256, template_path, revision),
    FOREIGN KEY(sha256, template_path) REFERENCES xfa_fields(sha256, template_path)
);

CREATE TABLE IF NOT EXISTS semantic_fields (
    field_id TEXT PRIMARY KEY,
    form_id TEXT NOT NULL REFERENCES forms(form_id),
    edition_id TEXT NOT NULL REFERENCES editions(edition_id),
    identifier_kind TEXT NOT NULL,
    printed_identifier TEXT,
    occurrence INTEGER NOT NULL CHECK(occurrence >= 0),
    value_type TEXT NOT NULL,
    normalization_status TEXT NOT NULL,
    method_version TEXT NOT NULL,
    UNIQUE(form_id, edition_id, identifier_kind, printed_identifier, occurrence, value_type)
);

CREATE TABLE IF NOT EXISTS field_options (
    sha256 TEXT NOT NULL,
    template_path TEXT NOT NULL,
    option_index INTEGER NOT NULL CHECK(option_index >= 0),
    field_id TEXT REFERENCES semantic_fields(field_id),
    option_value TEXT NOT NULL,
    option_label TEXT NOT NULL,
    is_placeholder INTEGER NOT NULL CHECK(is_placeholder IN (0, 1)),
    is_separator INTEGER NOT NULL CHECK(is_separator IN (0, 1)),
    mapping_status TEXT NOT NULL,
    extraction_method TEXT NOT NULL,
    pdf_export_value TEXT,
    PRIMARY KEY(sha256, template_path, option_index),
    FOREIGN KEY(sha256, template_path) REFERENCES xfa_fields(sha256, template_path)
);

CREATE TABLE IF NOT EXISTS gifi_code_definitions (
    edition_id TEXT NOT NULL REFERENCES editions(edition_id),
    gifi_code TEXT NOT NULL,
    section_key TEXT NOT NULL,
    required_on_schedule INTEGER NOT NULL CHECK(required_on_schedule IN (0, 1)),
    required_by_guide INTEGER NOT NULL DEFAULT 0 CHECK(required_by_guide IN (0, 1)),
    list_scope TEXT NOT NULL,
    review_status TEXT NOT NULL,
    extraction_method TEXT NOT NULL,
    PRIMARY KEY(edition_id, gifi_code)
);

CREATE TABLE IF NOT EXISTS gifi_code_localizations (
    edition_id TEXT NOT NULL,
    gifi_code TEXT NOT NULL,
    language TEXT NOT NULL CHECK(language IN ('en', 'fr')),
    description TEXT NOT NULL,
    sha256 TEXT NOT NULL REFERENCES artifacts(sha256),
    source_page_index INTEGER NOT NULL CHECK(source_page_index >= 0),
    localization_status TEXT NOT NULL,
    PRIMARY KEY(edition_id, gifi_code, language),
    FOREIGN KEY(edition_id, gifi_code) REFERENCES gifi_code_definitions(edition_id, gifi_code)
);

-- Layout candidates for repeatable Schedule 100 GIFI rows. These are kept
-- separate from semantic field bindings because the source XFA cells declare
-- bind=none; the widget paths and rectangles are evidence, not a fill promise.
CREATE TABLE IF NOT EXISTS gifi_row_slots (
    sha256 TEXT NOT NULL REFERENCES artifacts(sha256),
    section_key TEXT NOT NULL,
    row_number INTEGER NOT NULL CHECK(row_number > 0),
    code_template_path TEXT,
    amount_template_path TEXT NOT NULL,
    fixed_gifi_code TEXT,
    code_value_type TEXT NOT NULL CHECK(code_value_type IN ('identifier', 'fixed_identifier')),
    amount_value_type TEXT NOT NULL CHECK(amount_value_type = 'decimal'),
    code_widget_index INTEGER,
    amount_widget_index INTEGER NOT NULL,
    binding_status TEXT NOT NULL,
    extraction_method TEXT NOT NULL,
    PRIMARY KEY(sha256, section_key, row_number),
    FOREIGN KEY(sha256, code_template_path) REFERENCES xfa_fields(sha256, template_path),
    FOREIGN KEY(sha256, amount_template_path) REFERENCES xfa_fields(sha256, template_path),
    FOREIGN KEY(sha256, code_widget_index) REFERENCES widgets(sha256, widget_index),
    FOREIGN KEY(sha256, amount_widget_index) REFERENCES widgets(sha256, widget_index),
    CHECK((code_template_path IS NOT NULL AND fixed_gifi_code IS NULL) OR
          (code_template_path IS NULL AND fixed_gifi_code IS NOT NULL))
);

CREATE TABLE IF NOT EXISTS document_dependencies (
    dependency_id INTEGER PRIMARY KEY,
    source_form_id TEXT NOT NULL REFERENCES forms(form_id),
    target_form_id TEXT REFERENCES forms(form_id),
    target_form_id_candidate TEXT NOT NULL,
    relationship TEXT NOT NULL,
    logic_status TEXT NOT NULL,
    resolution_status TEXT NOT NULL,
    language TEXT NOT NULL CHECK(language IN ('en', 'fr')),
    source_sha256 TEXT NOT NULL REFERENCES artifacts(sha256),
    source_page_index INTEGER NOT NULL,
    evidence_text TEXT NOT NULL,
    extraction_method TEXT NOT NULL,
    UNIQUE(source_sha256, source_page_index, target_form_id_candidate, relationship, evidence_text),
    FOREIGN KEY(source_sha256, source_page_index) REFERENCES pages(sha256, page_index)
);

CREATE TABLE IF NOT EXISTS rules (
    rule_id TEXT PRIMARY KEY,
    form_id TEXT NOT NULL REFERENCES forms(form_id),
    edition_id TEXT NOT NULL REFERENCES editions(edition_id),
    rule_kind TEXT NOT NULL,
    logic_status TEXT NOT NULL,
    extraction_method TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS rule_localizations (
    rule_id TEXT NOT NULL REFERENCES rules(rule_id),
    language TEXT NOT NULL CHECK(language IN ('en', 'fr')),
    sha256 TEXT NOT NULL REFERENCES artifacts(sha256),
    source_page_index INTEGER,
    source_template_path TEXT,
    rule_text TEXT NOT NULL,
    condition_text TEXT,
    evidence_json TEXT NOT NULL DEFAULT '{}',
    localization_status TEXT NOT NULL,
    guide_source_id TEXT REFERENCES guide_sources(guide_source_id),
    PRIMARY KEY(rule_id, language, sha256),
    FOREIGN KEY(sha256, source_page_index) REFERENCES pages(sha256, page_index),
    FOREIGN KEY(sha256, source_template_path) REFERENCES xfa_fields(sha256, template_path)
);

CREATE TABLE IF NOT EXISTS rule_targets (
    rule_id TEXT NOT NULL REFERENCES rules(rule_id),
    target_form_id TEXT REFERENCES forms(form_id),
    target_form_id_candidate TEXT NOT NULL,
    relationship TEXT NOT NULL,
    resolution_status TEXT NOT NULL,
    PRIMARY KEY(rule_id, target_form_id_candidate)
);

CREATE TABLE IF NOT EXISTS rule_field_targets (
    rule_id TEXT NOT NULL REFERENCES rules(rule_id),
    field_id TEXT REFERENCES semantic_fields(field_id),
    target_sha256 TEXT NOT NULL REFERENCES artifacts(sha256),
    target_template_path TEXT NOT NULL,
    identifier_kind TEXT,
    printed_identifier TEXT,
    relationship TEXT NOT NULL,
    PRIMARY KEY(rule_id, target_sha256, target_template_path, field_id),
    FOREIGN KEY(target_sha256, target_template_path) REFERENCES xfa_fields(sha256, template_path)
);

-- Source fields that feed a written-only rule are distinct from its output
-- targets; aggregation instructions commonly connect several boxes to one line.
CREATE TABLE IF NOT EXISTS rule_field_inputs (
    rule_id TEXT NOT NULL REFERENCES rules(rule_id),
    field_id TEXT REFERENCES semantic_fields(field_id),
    source_sha256 TEXT NOT NULL REFERENCES artifacts(sha256),
    source_template_path TEXT NOT NULL,
    identifier_kind TEXT,
    printed_identifier TEXT,
    relationship TEXT NOT NULL,
    PRIMARY KEY(rule_id, source_sha256, source_template_path),
    FOREIGN KEY(source_sha256, source_template_path) REFERENCES xfa_fields(sha256, template_path)
);

-- Static-print fields have no XFA template path, so retain rule inputs and
-- outputs through their explicit static candidate IDs.
CREATE TABLE IF NOT EXISTS rule_static_field_targets (
    rule_id TEXT NOT NULL REFERENCES rules(rule_id),
    sha256 TEXT NOT NULL,
    field_id TEXT NOT NULL,
    relationship TEXT NOT NULL CHECK(relationship IN ('input', 'output')),
    PRIMARY KEY(rule_id, sha256, field_id, relationship),
    FOREIGN KEY(sha256, field_id) REFERENCES static_field_candidates(sha256, field_id)
);

CREATE TABLE IF NOT EXISTS field_localizations (
    field_id TEXT NOT NULL REFERENCES semantic_fields(field_id),
    language TEXT NOT NULL CHECK(language IN ('en', 'fr')),
    sha256 TEXT NOT NULL REFERENCES artifacts(sha256),
    source_template_path TEXT NOT NULL,
    description TEXT,
    description_extraction_method TEXT,
    filling_instructions TEXT,
    localization_status TEXT NOT NULL,
    PRIMARY KEY(field_id, language, sha256),
    FOREIGN KEY(sha256, source_template_path) REFERENCES xfa_fields(sha256, template_path)
);

-- Official guide pages are preserved independently from the form PDF artifact.
-- Extracted sections remain written evidence and candidate field links.
CREATE TABLE IF NOT EXISTS guide_sources (
    guide_source_id TEXT PRIMARY KEY,
    consumer_form_id TEXT NOT NULL REFERENCES forms(form_id),
    consumer_edition_id TEXT NOT NULL REFERENCES editions(edition_id),
    guide_form_id TEXT NOT NULL,
    guide_edition TEXT NOT NULL,
    language TEXT NOT NULL CHECK(language IN ('en', 'fr')),
    title TEXT NOT NULL,
    landing_url TEXT NOT NULL,
    source_url TEXT NOT NULL,
    sha256 TEXT NOT NULL,
    byte_size INTEGER NOT NULL CHECK(byte_size > 0),
    media_type TEXT NOT NULL CHECK(media_type = 'text/html'),
    storage_path TEXT NOT NULL,
    acquired_at TEXT,
    extraction_status TEXT NOT NULL,
    UNIQUE(consumer_edition_id, guide_form_id, guide_edition, language, sha256)
);

CREATE TABLE IF NOT EXISTS guide_sections (
    guide_source_id TEXT NOT NULL REFERENCES guide_sources(guide_source_id),
    section_index INTEGER NOT NULL CHECK(section_index >= 0),
    heading TEXT NOT NULL,
    section_text TEXT NOT NULL,
    printed_identifiers_json TEXT NOT NULL,
    extraction_method TEXT NOT NULL,
    review_status TEXT NOT NULL,
    logic_status TEXT NOT NULL DEFAULT 'not_encoded',
    PRIMARY KEY(guide_source_id, section_index)
);

-- Full bilingual GIFI Appendix A descriptions retain long guidance separately
-- from the short labels printed on Schedule 100.
CREATE TABLE IF NOT EXISTS gifi_code_guide_localizations (
    edition_id TEXT NOT NULL,
    gifi_code TEXT NOT NULL,
    language TEXT NOT NULL CHECK(language IN ('en', 'fr')),
    guide_source_id TEXT NOT NULL,
    section_index INTEGER NOT NULL,
    description TEXT NOT NULL,
    detail_text TEXT NOT NULL,
    section_keys_json TEXT NOT NULL,
    localization_status TEXT NOT NULL,
    extraction_method TEXT NOT NULL,
    PRIMARY KEY(edition_id, gifi_code, language, guide_source_id),
    FOREIGN KEY(edition_id, gifi_code) REFERENCES gifi_code_definitions(edition_id, gifi_code),
    FOREIGN KEY(guide_source_id, section_index) REFERENCES guide_sections(guide_source_id, section_index)
);

CREATE TABLE IF NOT EXISTS guide_section_field_targets (
    guide_source_id TEXT NOT NULL,
    section_index INTEGER NOT NULL,
    field_id TEXT REFERENCES semantic_fields(field_id),
    identifier_kind TEXT NOT NULL,
    printed_identifier TEXT NOT NULL,
    relationship TEXT NOT NULL,
    resolution_status TEXT NOT NULL,
    PRIMARY KEY(guide_source_id, section_index, identifier_kind, printed_identifier),
    FOREIGN KEY(guide_source_id, section_index)
        REFERENCES guide_sections(guide_source_id, section_index)
);

CREATE TABLE IF NOT EXISTS field_bindings (
    field_id TEXT NOT NULL REFERENCES semantic_fields(field_id),
    sha256 TEXT NOT NULL REFERENCES artifacts(sha256),
    template_path TEXT NOT NULL,
    dataset_path_candidate TEXT,
    dataset_match_status TEXT NOT NULL,
    pdf_field_name_candidate TEXT,
    pdf_match_status TEXT NOT NULL,
    binding_status TEXT NOT NULL,
    PRIMARY KEY(field_id, sha256),
    FOREIGN KEY(sha256, template_path) REFERENCES xfa_fields(sha256, template_path)
);

CREATE TABLE IF NOT EXISTS field_references (
    sha256 TEXT NOT NULL,
    source_template_path TEXT NOT NULL,
    source_identifier TEXT NOT NULL,
    target_form_id TEXT NOT NULL,
    target_identifier TEXT NOT NULL,
    target_identifier_kind TEXT NOT NULL,
    language TEXT NOT NULL CHECK(language IN ('en', 'fr')),
    relationship TEXT NOT NULL,
    evidence_text TEXT NOT NULL,
    PRIMARY KEY(sha256, source_template_path, target_form_id, target_identifier),
    FOREIGN KEY(sha256, source_template_path) REFERENCES xfa_fields(sha256, template_path)
);

CREATE TABLE IF NOT EXISTS widgets (
    sha256 TEXT NOT NULL REFERENCES artifacts(sha256),
    widget_index INTEGER NOT NULL,
    field_name TEXT,
    field_type TEXT,
    page_index INTEGER NOT NULL,
    x0 REAL NOT NULL,
    y0 REAL NOT NULL,
    x1 REAL NOT NULL,
    y1 REAL NOT NULL,
    coordinate_space TEXT NOT NULL DEFAULT 'pdf_user_space_bottom_left_points',
    canonical_x0 REAL,
    canonical_y0 REAL,
    canonical_x1 REAL,
    canonical_y1 REAL,
    export_state TEXT,
    appearance_states_json TEXT,
    PRIMARY KEY(sha256, widget_index),
    FOREIGN KEY(sha256, page_index) REFERENCES pages(sha256, page_index)
);

CREATE TABLE IF NOT EXISTS field_binding_widgets (
    field_id TEXT NOT NULL,
    sha256 TEXT NOT NULL,
    widget_index INTEGER NOT NULL,
    PRIMARY KEY(field_id, sha256, widget_index),
    FOREIGN KEY(field_id, sha256) REFERENCES field_bindings(field_id, sha256),
    FOREIGN KEY(sha256, widget_index) REFERENCES widgets(sha256, widget_index)
);

CREATE TABLE IF NOT EXISTS edition_capabilities (
    edition_id TEXT NOT NULL REFERENCES editions(edition_id),
    language TEXT NOT NULL CHECK(language IN ('en', 'fr')),
    capability TEXT NOT NULL CHECK(capability IN ('read', 'fill')),
    status TEXT NOT NULL,
    reason TEXT NOT NULL,
    PRIMARY KEY(edition_id, language, capability)
);

CREATE TABLE IF NOT EXISTS pipeline_runs (
    run_id INTEGER PRIMARY KEY,
    sha256 TEXT NOT NULL REFERENCES artifacts(sha256),
    status TEXT NOT NULL,
    tool_name TEXT NOT NULL,
    tool_version TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- Raw deterministic static-layout candidates are kept separate from semantic
-- field candidates until a reviewer supplies an explicit mapping.
CREATE TABLE IF NOT EXISTS static_layout_runs (
    source_sha256 TEXT NOT NULL,
    extractor_version TEXT NOT NULL,
    page_count INTEGER NOT NULL CHECK(page_count >= 0),
    candidate_count INTEGER NOT NULL CHECK(candidate_count >= 0),
    mapping_status TEXT NOT NULL CHECK(mapping_status = 'review_required'),
    report_json TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY(source_sha256, extractor_version)
);

CREATE TABLE IF NOT EXISTS static_layout_candidates (
    source_sha256 TEXT NOT NULL,
    extractor_version TEXT NOT NULL,
    page_index INTEGER NOT NULL CHECK(page_index >= 0),
    candidate_id TEXT NOT NULL,
    x0 REAL NOT NULL,
    y0 REAL NOT NULL,
    x1 REAL NOT NULL,
    y1 REAL NOT NULL,
    coordinate_space TEXT NOT NULL,
    label_text_candidate TEXT NOT NULL,
    nearby_text TEXT NOT NULL,
    printed_identifier_candidates_json TEXT NOT NULL,
    value_type_guess TEXT NOT NULL,
    review_status TEXT NOT NULL CHECK(review_status = 'review_required'),
    writable INTEGER NOT NULL CHECK(writable = 0),
    candidate_json TEXT NOT NULL,
    PRIMARY KEY(source_sha256, extractor_version, page_index, candidate_id),
    FOREIGN KEY(source_sha256, extractor_version)
        REFERENCES static_layout_runs(source_sha256, extractor_version) ON DELETE CASCADE
);

-- Preserve bbox's complete per-page hierarchy and word geometry alongside the
-- flattened, review-only field candidates derived from it.
CREATE TABLE IF NOT EXISTS bbox_page_layouts (
    source_sha256 TEXT NOT NULL,
    extractor_version TEXT NOT NULL,
    page_index INTEGER NOT NULL CHECK(page_index >= 0),
    coordinate_space TEXT NOT NULL,
    layout_json TEXT NOT NULL,
    provenance_json TEXT NOT NULL,
    PRIMARY KEY(source_sha256, extractor_version, page_index),
    FOREIGN KEY(source_sha256, extractor_version)
        REFERENCES static_layout_runs(source_sha256, extractor_version) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS static_layout_pair_suggestions (
    source_sha256 TEXT NOT NULL,
    extractor_version TEXT NOT NULL,
    page_index INTEGER NOT NULL CHECK(page_index >= 0),
    suggestion_id TEXT NOT NULL,
    candidate_id TEXT NOT NULL,
    printed_identifier TEXT NOT NULL,
    identifier_bbox_json TEXT NOT NULL,
    cell_bbox_json TEXT NOT NULL,
    horizontal_gap REAL NOT NULL,
    vertical_delta REAL NOT NULL,
    pairing_status TEXT NOT NULL CHECK(pairing_status IN ('review_required', 'ambiguous')),
    review_status TEXT NOT NULL CHECK(review_status = 'review_required'),
    writable INTEGER NOT NULL CHECK(writable = 0),
    PRIMARY KEY(source_sha256, extractor_version, suggestion_id),
    FOREIGN KEY(source_sha256, extractor_version, page_index, candidate_id)
        REFERENCES static_layout_candidates(source_sha256, extractor_version, page_index, candidate_id)
        ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS static_layout_mapping_overrides (
    source_sha256 TEXT NOT NULL,
    extractor_version TEXT NOT NULL,
    candidate_id TEXT NOT NULL,
    page_index INTEGER NOT NULL CHECK(page_index >= 0),
    revision INTEGER NOT NULL CHECK(revision > 0),
    source_fingerprint TEXT NOT NULL,
    field_id TEXT NOT NULL,
    identifier_kind TEXT NOT NULL,
    printed_identifier TEXT,
    occurrence INTEGER NOT NULL CHECK(occurrence >= 0),
    value_type TEXT NOT NULL,
    description TEXT NOT NULL,
    reviewer TEXT NOT NULL,
    rationale TEXT NOT NULL,
    active INTEGER NOT NULL DEFAULT 1 CHECK(active IN (0, 1)),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY(source_sha256, extractor_version, candidate_id, revision),
    FOREIGN KEY(source_sha256, extractor_version, page_index, candidate_id)
        REFERENCES static_layout_candidates(source_sha256, extractor_version, page_index, candidate_id)
);
