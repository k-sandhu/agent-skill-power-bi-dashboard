#!/usr/bin/env python3
"""Deterministic lint checks for Power BI PBIP/TMDL/PBIR project files.

This script intentionally avoids Power BI Desktop automation. It checks file
presence, JSON shape, PBIR/PBIR-Legacy structure, static TMDL symbols, visual
references where possible, generated Power Query M red flags, measure/column
collisions, measure metadata pollution, layout overlap, report density, theme
metadata, stale validation artifacts, and privacy risks.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


SECRET_PATTERNS = [
    r"password\s*[:=]",
    r"pwd\s*[:=]",
    r"secret\s*[:=]",
    r"api[_-]?key\s*[:=]",
    r"access[_-]?token\s*[:=]",
    r"refresh[_-]?token\s*[:=]",
    r"private\s+key",
    r"AccountKey\s*=",
    r"SharedAccessKey\s*=",
]

PII_PATTERNS = [
    ("email", r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b"),
    ("us_ssn", r"\b\d{3}-\d{2}-\d{4}\b"),
    ("credit_card_like", r"\b(?:\d[ -]*?){13,19}\b"),
]

PBIR_NAME_PATTERN = re.compile(r"^[A-Za-z0-9_-]+$")
TEXT_PROJECT_SUFFIXES = {".json", ".tmdl", ".pbip", ".pbir", ".pbism", ".bim"}
FABRIC_GIT_MAX_PATH = 250
DESKTOP_MAX_PATH = 260
FABRIC_GIT_MAX_FILE_SIZE = 25 * 1024 * 1024
PBIR_SERVICE_MAX_REPORT_SIZE = 300 * 1024 * 1024
PBIR_SERVICE_MAX_RESOURCE_FILES = 1000
PBIR_SERVICE_MAX_PAGES = 1000
PBIR_SERVICE_MAX_VISUALS_PER_PAGE = 1000
GENERATED_REPORT_VISUAL_DENSITY_WARN_THRESHOLD = 12

# Visual types that legitimately have no field bindings. These are exempt from
# projections/prototypeQuery requirements but still need layout and tab order.
NON_DATA_VISUAL_TYPES = {
    "textbox",
    "shape",
    "basicShape",
    "image",
    "actionButton",
}

UNSUPPORTED_TMDL_PATTERNS = [
    ("relationship cardinality", re.compile(r"^\s*cardinality\s*:", re.MULTILINE)),
    ("culture contentType", re.compile(r"^\s*contentType\s*:", re.MULTILINE)),
    ("direct table description", re.compile(r"^table\s+.+\n(?:\t.+\n)*\tdescription\s*:", re.MULTILINE)),
]

M_SUSPICIOUS_DOUBLE_INDEX_PATTERN = re.compile(r"(?:\w+|\]|\))\s*\{\{\s*\d+\s*\}\}")
M_FUNCTIONS_TO_VALIDATE = {
    "Table.SelectColumns": {
        "min_args": 2,
        "preferred_list_args": (1,),
    },
    "Table.TransformColumnTypes": {
        "min_args": 2,
        "list_args": (1,),
        "nested_list_args": (1,),
    },
    "Table.ExpandTableColumn": {
        "min_args": 3,
        "list_args": (2,),
    },
}
MEASURE_METADATA_TOKENS = ("formatString:", "displayFolder:", "description:", "SYNTAXERROR")


@dataclass
class Finding:
    level: str
    code: str
    message: str
    path: str | None = None


@dataclass
class LintContext:
    root: Path
    findings: list[Finding] = field(default_factory=list)
    metrics: dict[str, Any] = field(default_factory=dict)
    symbols: dict[str, dict[str, set[str]]] = field(default_factory=dict)
    symbol_paths: dict[str, Path] = field(default_factory=dict)
    query_groups: dict[str, Path] = field(default_factory=dict)
    query_group_refs: list[tuple[str, Path, str]] = field(default_factory=list)
    measure_expressions: list[tuple[str, str, str, Path]] = field(default_factory=list)

    def error(self, code: str, message: str, path: Path | str | None = None) -> None:
        self.findings.append(Finding("ERROR", code, message, str(path) if path is not None else None))

    def warn(self, code: str, message: str, path: Path | str | None = None) -> None:
        self.findings.append(Finding("WARN", code, message, str(path) if path is not None else None))

    def info(self, code: str, message: str, path: Path | str | None = None) -> None:
        self.findings.append(Finding("INFO", code, message, str(path) if path is not None else None))


def read_json(ctx: LintContext, path: Path) -> Any | None:
    if not path.exists():
        ctx.error("missing_json", "Required JSON file is missing.", path)
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        ctx.error("invalid_json", f"JSON parse failed: {exc}", path)
        return None


def parse_string_json(ctx: LintContext, text: Any, code: str, path: Path) -> Any | None:
    if not isinstance(text, str):
        ctx.error(code, "Expected stringified JSON.", path)
        return None
    try:
        return json.loads(text)
    except Exception as exc:
        ctx.error(code, f"Stringified JSON parse failed: {exc}", path)
        return None


def rel(root: Path, path: Path) -> str:
    try:
        return str(path.relative_to(root))
    except Exception:
        return str(path)


def find_project_root(path: Path) -> Path:
    path = path.resolve()
    if path.is_file():
        return path.parent
    return path


def safe_read_json(path: Path) -> Any | None:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


def find_report_dir(ctx: LintContext, pbip: dict[str, Any], pbip_path: Path) -> Path | None:
    artifacts = pbip.get("artifacts")
    if isinstance(artifacts, list):
        for artifact in artifacts:
            report = artifact.get("report") if isinstance(artifact, dict) else None
            if isinstance(report, dict) and report.get("path"):
                report_dir = pbip_path.parent / str(report["path"])
                if report_dir.exists():
                    return report_dir
                ctx.error("missing_report_dir", "PBIP report path does not exist.", report_dir)
                return None
    candidates = sorted(ctx.root.glob("*.Report"))
    if len(candidates) == 1:
        ctx.warn("pbip_missing_report_pointer", "PBIP did not expose a report artifact path; inferred report folder.", candidates[0])
        return candidates[0]
    ctx.error("report_dir_unresolved", "Could not resolve a single report folder from PBIP or project root.", ctx.root)
    return None


def find_semantic_dir(ctx: LintContext, report_dir: Path, definition_pbir: dict[str, Any]) -> Path | None:
    ref = definition_pbir.get("datasetReference")
    if not isinstance(ref, dict):
        ctx.error("missing_dataset_reference", "definition.pbir missing datasetReference.", report_dir / "definition.pbir")
        return None
    by_path = ref.get("byPath")
    if isinstance(by_path, dict) and by_path.get("path"):
        semantic_dir = (report_dir / str(by_path["path"]).replace("/", "\\")).resolve()
        if semantic_dir.exists():
            return semantic_dir
        ctx.error("missing_semantic_model_dir", "definition.pbir byPath does not resolve to an existing semantic model folder.", semantic_dir)
        return None
    if ref.get("byConnection"):
        ctx.warn("live_semantic_model", "Report uses byConnection; local semantic model folder may not be present.", report_dir / "definition.pbir")
        return None
    ctx.error("unsupported_dataset_reference", "datasetReference must contain byPath or byConnection.", report_dir / "definition.pbir")
    return None


def lint_pbip(ctx: LintContext) -> tuple[Path | None, Path | None, dict[str, Any] | None]:
    pbip_files = sorted(ctx.root.glob("*.pbip"))
    if not pbip_files:
        ctx.error("missing_pbip", "Project root contains no .pbip file.", ctx.root)
        return None, None, None
    if len(pbip_files) > 1:
        ctx.warn("multiple_pbip", "Project root contains multiple .pbip files; using the first sorted file.", ctx.root)
    pbip_path = pbip_files[0]
    pbip = read_json(ctx, pbip_path)
    if not isinstance(pbip, dict):
        return pbip_path, None, None
    if "$schema" not in pbip:
        ctx.warn("pbip_missing_schema", ".pbip file has no $schema declaration.", pbip_path)
    if str(pbip.get("version")) != "1.0":
        ctx.warn("pbip_version_unexpected", f".pbip version is {pbip.get('version')!r}; expected 1.0 unless Microsoft schema changed.", pbip_path)
    report_dir = find_report_dir(ctx, pbip, pbip_path)
    return pbip_path, report_dir, pbip


def lint_semantic_model(ctx: LintContext, semantic_dir: Path | None) -> None:
    if semantic_dir is None:
        return
    pbism_path = semantic_dir / "definition.pbism"
    pbism = read_json(ctx, pbism_path)
    if isinstance(pbism, dict):
        version = str(pbism.get("version", ""))
        if not version:
            ctx.error("pbism_missing_version", "definition.pbism missing version.", pbism_path)
        elif version not in {"1.0", "4.0"} and not version.startswith("4."):
            ctx.warn("pbism_version_unexpected", f"definition.pbism version {version!r} is not a known project model version.", pbism_path)
    definition = semantic_dir / "definition"
    if not definition.exists():
        ctx.error("missing_tmdl_definition", "TMDL definition folder is missing.", definition)
        return
    # Desktop omits relationships.tmdl entirely when a model has no relationships,
    # so only database.tmdl and model.tmdl are required.
    for name in ("database.tmdl", "model.tmdl"):
        if not (definition / name).exists():
            ctx.error("missing_tmdl_file", f"Required TMDL file {name} is missing.", definition / name)
    lint_model_desktop_idiom(ctx, definition)
    relationships_path = definition / "relationships.tmdl"
    if relationships_path.exists():
        try:
            relationships_text = relationships_path.read_text(encoding="utf-8")
        except Exception as exc:
            ctx.error("tmdl_read_failed", f"Could not read TMDL file: {exc}", relationships_path)
            relationships_text = None
        if relationships_text is not None and not re.search(r"^\s*relationship\s+\S", relationships_text, re.MULTILINE):
            # Observed on Desktop 2.155: a relationships.tmdl with no relationship
            # objects (comments/blank only) makes Desktop silently abandon the whole
            # project load and open a blank Untitled window instead.
            ctx.error(
                "empty_relationships_tmdl",
                "relationships.tmdl contains no relationship objects; delete the file or define a relationship "
                "(Desktop silently fails to load the project otherwise).",
                relationships_path,
            )
    table_files = sorted((definition / "tables").glob("*.tmdl")) if (definition / "tables").exists() else []
    if not table_files:
        ctx.error("missing_tmdl_tables", "TMDL tables folder has no table .tmdl files.", definition / "tables")
    for tmdl_path in sorted(definition.rglob("*.tmdl")):
        lint_tmdl_file(ctx, tmdl_path)
    validate_query_group_refs(ctx)
    ctx.metrics["tmdl_table_files"] = len(table_files)


def lint_model_desktop_idiom(ctx: LintContext, definition: Path) -> None:
    """Check database.tmdl/model.tmdl against the Desktop-generated idiom.

    Deviations here make Desktop 2.155 silently abandon the project load and
    open a blank Untitled window with no error dialog, so each is an error.
    """
    database_path = definition / "database.tmdl"
    if database_path.exists():
        try:
            database_text = database_path.read_text(encoding="utf-8")
        except Exception:
            database_text = ""
        if database_text and not re.search(r"^\s*compatibilityLevel\s*:", database_text, re.MULTILINE):
            ctx.error(
                "database_missing_compatibility_level",
                "database.tmdl has no compatibilityLevel; Desktop-generated projects always set one (e.g. 1567).",
                database_path,
            )

    model_path = definition / "model.tmdl"
    model_text = ""
    if model_path.exists():
        try:
            model_text = model_path.read_text(encoding="utf-8")
        except Exception:
            model_text = ""
    if model_text:
        # Boolean model properties are single bare lines in TMDL; expanding one
        # into an indented block (e.g. discourageImplicitMeasures with a nested
        # 'discourageImplicitMeasures: true') is malformed.
        for prop in ("discourageImplicitMeasures", "timeIntelligenceEnabled"):
            if re.search(rf"^\t{prop}[ \t]*\r?\n\t\t+\S", model_text, re.MULTILINE):
                ctx.error(
                    "tmdl_boolean_property_as_block",
                    f"model.tmdl declares {prop} as an indented block; write it as a single bare line.",
                    model_path,
                )
        # model.tmdl must reference every table file; TMDL folder deserialization
        # attaches children through these refs.
        ref_names = set(re.findall(r"^ref table\s+(?:'([^']+)'|(\S+))\s*$", model_text, re.MULTILINE))
        ref_names = {a or b for a, b in ref_names}
        tables_dir = definition / "tables"
        if tables_dir.exists():
            for table_file in sorted(tables_dir.glob("*.tmdl")):
                try:
                    table_text = table_file.read_text(encoding="utf-8")
                except Exception:
                    continue
                table_match = re.search(r"^table\s+(?:'([^']+)'|(\S+))", table_text, re.MULTILINE)
                if not table_match:
                    continue
                table_name = table_match.group(1) or table_match.group(2)
                if table_name not in ref_names:
                    ctx.error(
                        "model_missing_table_ref",
                        f"model.tmdl has no 'ref table {table_name}' line for {table_file.name}.",
                        model_path,
                    )


def lint_tmdl_file(ctx: LintContext, path: Path) -> None:
    try:
        text = path.read_text(encoding="utf-8")
    except Exception as exc:
        ctx.error("tmdl_read_failed", f"Could not read TMDL file: {exc}", path)
        return
    for name, pattern in UNSUPPORTED_TMDL_PATTERNS:
        if pattern.search(text):
            ctx.error("unsupported_tmdl_property", f"Unsupported or risky Desktop TMDL property found: {name}.", path)
    lint_power_query_m(ctx, text, path)
    collect_query_group_metadata(ctx, text, path)
    table_match = re.search(r"^table\s+('([^']+)'|([^\s]+))", text, re.MULTILINE)
    if table_match:
        table_name = table_match.group(2) or table_match.group(3)
        table_symbols = ctx.symbols.setdefault(table_name, {"columns": set(), "measures": set()})
        ctx.symbol_paths.setdefault(table_name, path)
        for column in re.finditer(r"^\s*column\s+('([^']+)'|([^\s]+))", text, re.MULTILINE):
            table_symbols["columns"].add(column.group(2) or column.group(3))
        for measure in re.finditer(r"^\s*measure\s+('([^']+)'|([^=]+?))\s*=\s*(.*)$", text, re.MULTILINE):
            measure_name = (measure.group(2) or measure.group(3)).strip()
            expression = measure.group(4).strip()
            table_symbols["measures"].add(measure_name)
            ctx.measure_expressions.append((table_name, measure_name, expression, path))
            lint_measure_expression(ctx, table_name, measure_name, expression, path)
        if "partition " not in text:
            ctx.warn("table_missing_partition", "Table TMDL does not contain a partition expression.", path)


def lint_power_query_m(ctx: LintContext, text: str, path: Path) -> None:
    if "partition " not in text and not any(function in text for function in M_FUNCTIONS_TO_VALIDATE):
        return
    if M_SUSPICIOUS_DOUBLE_INDEX_PATTERN.search(text):
        ctx.error(
            "power_query_suspicious_double_index",
            "Power Query M contains a suspicious double-brace row/index expression such as Column{{0}}; use a single row selector like Table{0} or a valid list literal.",
            path,
        )
    for function_name, rule in M_FUNCTIONS_TO_VALIDATE.items():
        for call_text, start in extract_function_calls(text, function_name):
            if not call_text.endswith(")"):
                ctx.error("power_query_malformed_function_call", f"{function_name} call appears to have unbalanced parentheses.", path)
                continue
            args = split_top_level_args(call_text[len(function_name) + 1 : -1])
            if len(args) < rule["min_args"]:
                ctx.error(
                    "power_query_malformed_function_call",
                    f"{function_name} call has {len(args)} top-level argument(s); expected at least {rule['min_args']}.",
                    path,
                )
                continue
            if any(not arg.strip() for arg in args):
                ctx.error("power_query_malformed_function_call", f"{function_name} call contains an empty top-level argument.", path)
            for index in rule.get("list_args", ()):
                if index < len(args) and not args[index].lstrip().startswith("{"):
                    ctx.error(
                        "power_query_expected_list_argument",
                        f"{function_name} argument {index + 1} should be a list expression for Desktop-compatible generated M.",
                        path,
                    )
            for index in rule.get("preferred_list_args", ()):
                if index < len(args) and not args[index].lstrip().startswith("{"):
                    ctx.warn(
                        "power_query_prefer_list_argument",
                        f"{function_name} argument {index + 1} is not a list expression; generated M should use an explicit column list for reviewability.",
                        path,
                    )
            for index in rule.get("nested_list_args", ()):
                if index < len(args):
                    compact = re.sub(r"\s+", "", args[index])
                    if not compact.startswith("{{"):
                        ctx.error(
                            "power_query_expected_nested_list_argument",
                            f"{function_name} argument {index + 1} should be a nested list such as {{ {{\"Column\", type text}} }}.",
                            path,
                        )
            if has_unbalanced_delimiters(call_text):
                ctx.error("power_query_unbalanced_delimiters", f"{function_name} call has unbalanced delimiters.", path)
            ctx.metrics["power_query_checked_calls"] = ctx.metrics.get("power_query_checked_calls", 0) + 1


def extract_function_calls(text: str, function_name: str) -> list[tuple[str, int]]:
    calls: list[tuple[str, int]] = []
    search_from = 0
    needle = function_name + "("
    while True:
        start = text.find(needle, search_from)
        if start == -1:
            return calls
        index = start + len(needle)
        depth = 1
        in_string = False
        while index < len(text):
            char = text[index]
            if in_string:
                if char == '"':
                    if index + 1 < len(text) and text[index + 1] == '"':
                        index += 2
                        continue
                    in_string = False
                index += 1
                continue
            if char == '"':
                in_string = True
            elif char == "(":
                depth += 1
            elif char == ")":
                depth -= 1
                if depth == 0:
                    calls.append((text[start : index + 1], start))
                    search_from = index + 1
                    break
            index += 1
        else:
            calls.append((text[start:], start))
            search_from = len(text)


def split_top_level_args(text: str) -> list[str]:
    args: list[str] = []
    current: list[str] = []
    stack: list[str] = []
    pairs = {"(": ")", "{": "}", "[": "]"}
    closing = set(pairs.values())
    in_string = False
    index = 0
    while index < len(text):
        char = text[index]
        if in_string:
            current.append(char)
            if char == '"':
                if index + 1 < len(text) and text[index + 1] == '"':
                    current.append(text[index + 1])
                    index += 2
                    continue
                in_string = False
            index += 1
            continue
        if char == '"':
            in_string = True
        elif char in pairs:
            stack.append(pairs[char])
        elif char in closing:
            if stack and stack[-1] == char:
                stack.pop()
        elif char == "," and not stack:
            args.append("".join(current).strip())
            current = []
            index += 1
            continue
        current.append(char)
        index += 1
    args.append("".join(current).strip())
    return args


def has_unbalanced_delimiters(text: str) -> bool:
    stack: list[str] = []
    pairs = {"(": ")", "{": "}", "[": "]"}
    closing = set(pairs.values())
    in_string = False
    index = 0
    while index < len(text):
        char = text[index]
        if in_string:
            if char == '"':
                if index + 1 < len(text) and text[index + 1] == '"':
                    index += 2
                    continue
                in_string = False
            index += 1
            continue
        if char == '"':
            in_string = True
        elif char in pairs:
            stack.append(pairs[char])
        elif char in closing:
            if not stack or stack.pop() != char:
                return True
        index += 1
    return in_string or bool(stack)


def lint_measure_expression(ctx: LintContext, table_name: str, measure_name: str, expression: str, path: Path) -> None:
    label = f"{table_name}.{measure_name}"
    if not expression:
        ctx.error(
            "measure_expression_not_single_line",
            f"Measure {label!r} has no expression after '='. For Desktop-compatible generated TMDL, serialize DAX on the same line as the measure declaration.",
            path,
        )
        return
    for token in MEASURE_METADATA_TOKENS:
        if token in expression:
            ctx.error(
                "measure_expression_metadata_pollution",
                f"Measure {label!r} expression contains metadata token {token!r}; Desktop may interpret TMDL metadata as DAX.",
                path,
            )


def collect_query_group_metadata(ctx: LintContext, text: str, path: Path) -> None:
    current_object = ""
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        declaration = re.match(r"^(expression|partition|queryGroup)\s+(.+?)(?:\s*=\s*.*)?$", line)
        if declaration:
            object_type = declaration.group(1)
            object_name = parse_tmdl_identifier(declaration.group(2))
            if object_type == "queryGroup":
                ctx.query_groups[object_name] = path
                current_object = f"queryGroup {object_name}"
            else:
                current_object = f"{object_type} {object_name}"
            continue
        reference = re.match(r"^queryGroup\s*:\s*(.+)$", line)
        if reference:
            group_name = parse_tmdl_identifier(reference.group(1))
            ctx.query_group_refs.append((group_name, path, current_object or "unknown object"))


def parse_tmdl_identifier(text: str) -> str:
    value = text.split("//", 1)[0].strip()
    if value.startswith("'"):
        chars = []
        index = 1
        while index < len(value):
            char = value[index]
            if char == "'":
                if index + 1 < len(value) and value[index + 1] == "'":
                    chars.append("'")
                    index += 2
                    continue
                break
            chars.append(char)
            index += 1
        return "".join(chars)
    return value.split()[0] if value.split() else ""


def validate_query_group_refs(ctx: LintContext) -> None:
    for group_name, path, object_label in ctx.query_group_refs:
        if not group_name:
            ctx.error("tmdl_query_group_empty", f"{object_label} has an empty queryGroup reference.", path)
        elif group_name not in ctx.query_groups:
            ctx.error(
                "tmdl_query_group_unresolved",
                f"{object_label} references missing queryGroup {group_name!r}; define a matching queryGroup object or remove the queryGroup property.",
                path,
            )


def lint_report(ctx: LintContext, report_dir: Path | None) -> None:
    if report_dir is None:
        return
    definition_pbir_path = report_dir / "definition.pbir"
    definition_pbir = read_json(ctx, definition_pbir_path)
    if not isinstance(definition_pbir, dict):
        return
    version = str(definition_pbir.get("version", ""))
    if version not in {"1.0", "4.0"} and not version.startswith("4."):
        ctx.warn("pbir_version_unexpected", f"definition.pbir version {version!r} is not a known project report version.", definition_pbir_path)
    semantic_dir = find_semantic_dir(ctx, report_dir, definition_pbir)
    lint_semantic_model(ctx, semantic_dir)
    has_folder_pbir = (report_dir / "definition").exists()
    has_legacy_report = (report_dir / "report.json").exists()
    validate_report_storage_shape(ctx, report_dir, version, has_folder_pbir, has_legacy_report)
    if has_folder_pbir:
        lint_folder_pbir(ctx, report_dir)
    if has_legacy_report:
        lint_legacy_report(ctx, report_dir / "report.json")
    if not has_folder_pbir and not has_legacy_report:
        ctx.error("missing_report_definition", "Report folder contains neither PBIR definition folder nor PBIR-Legacy report.json.", report_dir)
    lint_report_size_limits(ctx, report_dir)


def check_measure_column_collisions(ctx: LintContext) -> None:
    column_index: dict[str, list[tuple[str, str]]] = {}
    for table, symbols in ctx.symbols.items():
        for column in symbols["columns"]:
            column_index.setdefault(column.lower(), []).append((table, column))

    for table, symbols in ctx.symbols.items():
        for measure in symbols["measures"]:
            collisions = column_index.get(measure.lower(), [])
            if not collisions:
                continue

            collision_text = ", ".join(
                f"{collision_table}.{column}"
                for collision_table, column in collisions
            )
            ctx.error(
                "measure_column_collision",
                f"Measure {table}.{measure!r} collides with column name(s): {collision_text}. Rename the measure or column and update DAX/report references.",
                ctx.root,
            )


def check_measure_references(ctx: LintContext) -> None:
    measure_names = {
        measure.lower()
        for symbols in ctx.symbols.values()
        for measure in symbols["measures"]
    }
    for table, measure, expression, path in ctx.measure_expressions:
        for table_name, object_name in find_dax_table_references(expression):
            symbols = ctx.symbols.get(table_name)
            if symbols is None:
                ctx.warn("dax_ref_unknown_table", f"Measure {table}.{measure!r} references unknown table {table_name!r}.", path)
                continue
            if object_name not in symbols["columns"] and object_name not in symbols["measures"]:
                ctx.warn(
                    "dax_ref_unknown_object",
                    f"Measure {table}.{measure!r} references {table_name}[{object_name}], which is not present in static TMDL symbols.",
                    path,
                )
        for measure_ref in find_unqualified_measure_references(expression):
            if measure_ref.lower() not in measure_names:
                ctx.warn("dax_ref_unknown_measure", f"Measure {table}.{measure!r} references unknown measure [{measure_ref}].", path)


def find_dax_table_references(expression: str) -> list[tuple[str, str]]:
    refs: list[tuple[str, str]] = []
    pattern = re.compile(r"(?:'((?:[^']|'')+)'|([A-Za-z_][A-Za-z0-9_ ]*))\[([^\]]+)\]")
    for match in pattern.finditer(expression):
        table_name = (match.group(1) or match.group(2) or "").replace("''", "'").strip()
        object_name = match.group(3).strip()
        if table_name and object_name:
            refs.append((table_name, object_name))
    return refs


def find_unqualified_measure_references(expression: str) -> list[str]:
    refs: list[str] = []
    for match in re.finditer(r"\[([^\]]+)\]", expression):
        before = expression[: match.start()].rstrip()
        if before.endswith("'") or re.search(r"[A-Za-z0-9_]\s*$", before):
            continue
        refs.append(match.group(1).strip())
    return refs


def validate_report_storage_shape(
    ctx: LintContext,
    report_dir: Path,
    version: str,
    has_folder_pbir: bool,
    has_legacy_report: bool,
) -> None:
    definition_pbir_path = report_dir / "definition.pbir"
    if version == "1.0":
        if not has_legacy_report:
            ctx.error(
                "pbir_version_shape_mismatch",
                "definition.pbir version 1.0 expects PBIR-Legacy root report.json with sections[].visualContainers[].",
                definition_pbir_path,
            )
        if has_folder_pbir:
            ctx.warn(
                "pbir_legacy_version_has_folder_definition",
                "definition.pbir version 1.0 is a PBIR-Legacy compatibility shape; definition/ may be ignored by Desktop.",
                definition_pbir_path,
            )
    if version.startswith("4.") and has_folder_pbir:
        ctx.warn(
            "pbir_folder_requires_open_validation",
            "PBIR folder format can be schema-valid while Desktop still fails hydration; Desktop/Fabric open validation is required for render claims.",
            definition_pbir_path,
        )
    if has_folder_pbir and has_legacy_report:
        ctx.warn(
            "mixed_report_storage",
            "Report folder contains both PBIR definition/ and root report.json; verify the intended storage mode before opening in Desktop.",
            report_dir,
        )


def lint_folder_pbir(ctx: LintContext, report_dir: Path) -> None:
    definition = report_dir / "definition"
    pages_dir = definition / "pages"
    required = [definition / "report.json", definition / "version.json", pages_dir / "pages.json"]
    for path in required:
        if not path.exists():
            ctx.error("missing_pbir_file", "Required PBIR file is missing.", path)
    report_json = read_json(ctx, definition / "report.json")
    if isinstance(report_json, dict) and "$schema" not in report_json:
        ctx.warn("pbir_report_missing_schema", "PBIR report.json has no $schema declaration.", definition / "report.json")
    if isinstance(report_json, dict):
        lint_report_version_at_import(ctx, report_json, definition / "report.json")
        lint_folder_report_theme_resources(ctx, report_json, definition / "report.json")
        lint_custom_visual_declarations(ctx, report_json, definition / "report.json", report_dir)
    pages = read_json(ctx, pages_dir / "pages.json")
    page_order = pages.get("pageOrder", []) if isinstance(pages, dict) else []
    if not isinstance(page_order, list) or not page_order:
        ctx.error("pbir_empty_page_order", "PBIR pages.json pageOrder must be a non-empty array.", pages_dir / "pages.json")
        return
    if len(page_order) > PBIR_SERVICE_MAX_PAGES:
        ctx.error("pbir_page_limit_exceeded", "PBIR service limit is 1,000 pages per report.", pages_dir / "pages.json")
    if isinstance(pages, dict) and isinstance(pages.get("activePageName"), str) and pages["activePageName"] not in page_order:
        ctx.warn("pbir_active_page_invalid", "PBIR pages.json activePageName is not listed in pageOrder and may be auto-fixed by Desktop.", pages_dir / "pages.json")
    visual_count = 0
    for page_name in page_order:
        lint_pbir_object_name(ctx, str(page_name), pages_dir / "pages.json", "PBIR pageOrder entry")
        page_dir = pages_dir / str(page_name)
        page_json_path = page_dir / "page.json"
        page = read_json(ctx, page_json_path)
        if isinstance(page, dict) and page.get("name") != page_name:
            ctx.error("pbir_page_name_mismatch", "PBIR page.json name does not match page folder/pageOrder.", page_json_path)
        if isinstance(page, dict) and isinstance(page.get("name"), str):
            lint_pbir_object_name(ctx, page["name"], page_json_path, "PBIR page name")
        visuals_dir = page_dir / "visuals"
        if not visuals_dir.exists():
            ctx.warn("pbir_page_no_visuals", "PBIR page has no visuals folder.", visuals_dir)
            continue
        page_visual_count = 0
        for visual_dir in sorted(item for item in visuals_dir.iterdir() if item.is_dir()):
            visual_count += 1
            page_visual_count += 1
            lint_pbir_object_name(ctx, visual_dir.name, visual_dir, "PBIR visual folder")
            visual_json_path = visual_dir / "visual.json"
            visual = read_json(ctx, visual_json_path)
            if isinstance(visual, dict) and visual.get("name") != visual_dir.name:
                ctx.error("pbir_visual_name_mismatch", "PBIR visual.json name does not match visual folder.", visual_json_path)
            if isinstance(visual, dict):
                if isinstance(visual.get("name"), str):
                    lint_pbir_object_name(ctx, visual["name"], visual_json_path, "PBIR visual name")
                lint_json_query_refs(ctx, visual, visual_json_path)
        if page_visual_count > PBIR_SERVICE_MAX_VISUALS_PER_PAGE:
            ctx.error("pbir_visual_limit_exceeded", "PBIR service limit is 1,000 visuals per page.", page_dir)
        elif page_visual_count > GENERATED_REPORT_VISUAL_DENSITY_WARN_THRESHOLD:
            ctx.warn(
                "pbir_page_visual_density_high",
                f"Page {page_name!r} has {page_visual_count} visuals; generated reports should document the performance/design reason for dense pages.",
                page_dir,
            )
    lint_pbir_page_bindings(ctx, definition)
    ctx.metrics["pbir_pages"] = len(page_order)
    ctx.metrics["pbir_visuals"] = visual_count
    if visual_count == 0:
        ctx.warn(
            "report_has_no_visuals",
            "Report has pages but no visuals. This is only acceptable for an explicitly model-only deliverable or empty template.",
            report_dir,
        )


def lint_pbir_object_name(ctx: LintContext, name: str, path: Path, label: str) -> None:
    if not PBIR_NAME_PATTERN.fullmatch(name):
        ctx.error("pbir_object_name_invalid", f"{label} {name!r} must contain only letters, digits, underscores, or hyphens.", path)


def lint_report_version_at_import(ctx: LintContext, report_json: dict[str, Any], path: Path) -> None:
    schema = str(report_json.get("$schema", ""))
    expected = "object" if "/report/3." in schema else "string" if "/report/1." in schema else None
    for location, value in find_key_paths(report_json, "reportVersionAtImport"):
        if expected == "string" and not isinstance(value, str):
            ctx.error(
                "pbir_report_version_at_import_not_string",
                f"PBIR report.json {location} must be a string for the declared report schema.",
                path,
            )
        elif expected == "object":
            if not isinstance(value, dict) or not {"visual", "report", "page"}.issubset(value):
                ctx.error(
                    "pbir_report_version_at_import_not_object",
                    f"PBIR report.json {location} must be an object with visual/report/page for the declared report schema.",
                    path,
                )
        elif not isinstance(value, (str, dict)):
            ctx.warn(
                "pbir_report_version_at_import_unknown_type",
                f"PBIR report.json {location} has type {type(value).__name__}; rely on exact declared schema validation.",
                path,
            )


def find_key_paths(data: Any, key_name: str, prefix: str = "$") -> list[tuple[str, Any]]:
    found: list[tuple[str, Any]] = []
    if isinstance(data, dict):
        for key, value in data.items():
            location = f"{prefix}.{key}"
            if key == key_name:
                found.append((location, value))
            found.extend(find_key_paths(value, key_name, location))
    elif isinstance(data, list):
        for index, value in enumerate(data):
            found.extend(find_key_paths(value, key_name, f"{prefix}[{index}]"))
    return found


def lint_folder_report_theme_resources(ctx: LintContext, report_json: dict[str, Any], path: Path) -> None:
    theme_collection = report_json.get("themeCollection")
    if not isinstance(theme_collection, dict):
        ctx.warn("pbir_report_missing_theme_collection", "PBIR report.json has no themeCollection; Desktop may add or repair theme metadata.", path)
        return
    resource_names = set()
    for package in report_json.get("resourcePackages", []) or []:
        if not isinstance(package, dict):
            continue
        for item in package.get("items", []) or []:
            if isinstance(item, dict) and isinstance(item.get("name"), str):
                resource_names.add(item["name"])
    for theme_key in ("baseTheme", "customTheme"):
        theme = theme_collection.get(theme_key)
        if isinstance(theme, dict) and isinstance(theme.get("name"), str) and resource_names and theme["name"] not in resource_names:
            ctx.warn("pbir_theme_resource_missing", f"PBIR {theme_key} {theme['name']!r} has no matching resourcePackages item.", path)


def lint_custom_visual_declarations(ctx: LintContext, report_json: dict[str, Any], path: Path, report_dir: Path) -> None:
    custom_visuals = report_json.get("publicCustomVisuals")
    if not custom_visuals:
        return
    if not isinstance(custom_visuals, list) or not all(isinstance(item, str) for item in custom_visuals):
        ctx.error("pbir_custom_visuals_invalid", "PBIR publicCustomVisuals must be an array of custom visual names.", path)
        return
    has_custom_visual_assets = (report_dir / "CustomVisuals").exists() or (report_dir / "StaticResources").exists()
    if not has_custom_visual_assets:
        ctx.warn("pbir_custom_visual_assets_missing", "Report declares publicCustomVisuals but no CustomVisuals or StaticResources folder was found.", path)


def lint_pbir_page_bindings(ctx: LintContext, definition_dir: Path) -> None:
    seen: dict[str, Path] = {}
    for json_path in sorted(definition_dir.rglob("*.json")):
        data = safe_read_json(json_path)
        for name in find_page_binding_names(data):
            if name in seen:
                ctx.error("pbir_page_binding_name_duplicate", f"Duplicate pageBinding.name {name!r}; values must be unique.", json_path)
            else:
                seen[name] = json_path


def find_page_binding_names(data: Any) -> list[str]:
    names: list[str] = []
    if isinstance(data, dict):
        page_binding = data.get("pageBinding")
        if isinstance(page_binding, dict) and isinstance(page_binding.get("name"), str):
            names.append(page_binding["name"])
        for value in data.values():
            names.extend(find_page_binding_names(value))
    elif isinstance(data, list):
        for item in data:
            names.extend(find_page_binding_names(item))
    return names


def lint_legacy_report(ctx: LintContext, report_path: Path) -> None:
    report = read_json(ctx, report_path)
    if not isinstance(report, dict):
        return
    for key in ("config", "layoutOptimization", "resourcePackages", "sections"):
        if key not in report:
            ctx.error("legacy_report_missing_key", f"PBIR-Legacy report.json missing top-level key {key}.", report_path)
    config = parse_string_json(ctx, report.get("config"), "legacy_report_config_invalid", report_path)
    if isinstance(config, dict):
        if "version" not in config:
            ctx.error("legacy_report_config_missing_version", "PBIR-Legacy top-level config missing version.", report_path)
        theme = config.get("themeCollection")
        if not isinstance(theme, dict) or not isinstance(theme.get("baseTheme"), dict):
            ctx.error("legacy_report_missing_theme", "Desktop-targeted PBIR-Legacy config missing themeCollection.baseTheme.", report_path)
    resource_packages = report.get("resourcePackages")
    if not isinstance(resource_packages, list):
        ctx.error("legacy_resource_packages_invalid", "PBIR-Legacy resourcePackages must be an array.", report_path)
    elif not resource_packages:
        ctx.error("legacy_resource_packages_empty", "Desktop-targeted PBIR-Legacy report should include theme/shared resourcePackages.", report_path)
    sections = report.get("sections")
    if not isinstance(sections, list) or not sections:
        ctx.error("legacy_sections_invalid", "PBIR-Legacy sections must be a non-empty array.", report_path)
        return
    visual_count = 0
    for section_index, section in enumerate(sections):
        if not isinstance(section, dict):
            ctx.error("legacy_section_invalid", f"Section {section_index} is not an object.", report_path)
            continue
        for key in ("name", "displayName", "width", "height", "filters", "config", "visualContainers"):
            if key not in section:
                ctx.error("legacy_section_missing_key", f"Section {section_index} missing {key}.", report_path)
        containers = section.get("visualContainers")
        if not isinstance(containers, list):
            ctx.error("legacy_visual_containers_invalid", f"Section {section_index} visualContainers must be an array.", report_path)
            continue
        validate_layout(ctx, report_path, section, containers)
        for visual_index, container in enumerate(containers):
            visual_count += 1
            lint_legacy_visual_container(ctx, report_path, section_index, visual_index, container)
    ctx.metrics["legacy_pages"] = len(sections)
    ctx.metrics["legacy_visuals"] = visual_count
    if len(sections) > PBIR_SERVICE_MAX_PAGES:
        ctx.error("legacy_page_limit_exceeded", "PBIR service limit is 1,000 pages per report.", report_path)
    for section_index, section in enumerate(sections):
        containers = section.get("visualContainers") if isinstance(section, dict) else None
        if isinstance(containers, list) and len(containers) > PBIR_SERVICE_MAX_VISUALS_PER_PAGE:
            ctx.error("legacy_visual_limit_exceeded", f"PBIR service limit is 1,000 visuals per page; section {section_index} exceeds it.", report_path)
        elif isinstance(containers, list) and len(containers) > GENERATED_REPORT_VISUAL_DENSITY_WARN_THRESHOLD:
            ctx.warn(
                "legacy_page_visual_density_high",
                f"Section {section_index} has {len(containers)} visuals; generated reports should document the performance/design reason for dense pages.",
                report_path,
            )
    if visual_count == 0:
        ctx.warn(
            "report_has_no_visuals",
            "Report has pages but no visuals. This is only acceptable for an explicitly model-only deliverable or empty template.",
            report_path,
        )


def lint_legacy_visual_container(ctx: LintContext, report_path: Path, section_index: int, visual_index: int, container: Any) -> None:
    if not isinstance(container, dict):
        ctx.error("legacy_visual_invalid", f"Visual {section_index}.{visual_index} is not an object.", report_path)
        return
    for key in ("config", "filters", "x", "y", "z", "width", "height"):
        if key not in container:
            ctx.error("legacy_visual_missing_key", f"Visual {section_index}.{visual_index} missing {key}.", report_path)
    for key in ("x", "y", "z", "width", "height"):
        if key in container and not isinstance(container[key], (int, float)):
            ctx.error("legacy_visual_layout_not_numeric", f"Visual {section_index}.{visual_index} {key} is not numeric.", report_path)
    config = parse_string_json(ctx, container.get("config"), "legacy_visual_config_invalid", report_path)
    if not isinstance(config, dict):
        return
    single_visual = config.get("singleVisual")
    if not isinstance(single_visual, dict):
        ctx.error("legacy_visual_missing_singleVisual", f"Visual {section_index}.{visual_index} missing singleVisual.", report_path)
        return
    visual_type = single_visual.get("visualType")
    if not visual_type:
        ctx.error("legacy_visual_missing_type", f"Visual {section_index}.{visual_index} missing visualType.", report_path)
    # Decorative and navigation visuals (titles, shapes, images, buttons) carry no
    # field bindings, so projections/prototypeQuery are only required for data visuals.
    is_data_visual = visual_type not in NON_DATA_VISUAL_TYPES
    if is_data_visual and "projections" not in single_visual:
        ctx.error("legacy_visual_missing_projections", f"Visual {section_index}.{visual_index} missing projections.", report_path)
    if is_data_visual and "prototypeQuery" not in single_visual:
        ctx.error("legacy_visual_missing_query", f"Visual {section_index}.{visual_index} missing prototypeQuery.", report_path)
    layouts = config.get("layouts")
    position = None
    if isinstance(layouts, list) and layouts and isinstance(layouts[0], dict):
        position = layouts[0].get("position")
    if not isinstance(position, dict) or "tabOrder" not in position:
        ctx.warn("legacy_visual_missing_tab_order", f"Visual {section_index}.{visual_index} missing layouts[0].position.tabOrder.", report_path)
    lint_legacy_query_refs(ctx, single_visual, report_path)


def lint_legacy_query_refs(ctx: LintContext, single_visual: dict[str, Any], path: Path) -> None:
    projections = single_visual.get("projections")
    if not isinstance(projections, dict):
        return
    selected = set()
    prototype_query = single_visual.get("prototypeQuery")
    if isinstance(prototype_query, dict):
        for select in prototype_query.get("Select", []) or []:
            if isinstance(select, dict) and isinstance(select.get("Name"), str):
                selected.add(select["Name"])
    for refs in projections.values():
        if not isinstance(refs, list):
            continue
        for ref in refs:
            if not isinstance(ref, dict):
                continue
            query_ref = ref.get("queryRef")
            if not isinstance(query_ref, str):
                ctx.error("visual_query_ref_invalid", "Visual projection queryRef is missing or non-string.", path)
                continue
            if selected and query_ref not in selected:
                ctx.warn("visual_query_ref_not_selected", f"Projection queryRef {query_ref!r} not found in prototypeQuery.Select.", path)
            check_symbol_ref(ctx, query_ref, path)


def lint_json_query_refs(ctx: LintContext, data: Any, path: Path) -> None:
    if isinstance(data, dict):
        for key, value in data.items():
            if key == "queryRef" and isinstance(value, str):
                check_symbol_ref(ctx, value, path)
            else:
                lint_json_query_refs(ctx, value, path)
    elif isinstance(data, list):
        for item in data:
            lint_json_query_refs(ctx, item, path)


def check_symbol_ref(ctx: LintContext, query_ref: str, path: Path) -> None:
    if "." not in query_ref or not ctx.symbols:
        return
    table, name = query_ref.split(".", 1)
    symbols = ctx.symbols.get(table)
    if symbols is None:
        ctx.warn("visual_ref_unknown_table", f"Visual reference table {table!r} was not found in static TMDL symbols.", path)
        return
    if name not in symbols["columns"] and name not in symbols["measures"]:
        ctx.warn("visual_ref_unknown_field", f"Visual reference {query_ref!r} was not found in static TMDL symbols.", path)


def validate_layout(ctx: LintContext, path: Path, section: dict[str, Any], containers: list[Any]) -> None:
    boxes = []
    page_width = section.get("width")
    page_height = section.get("height")
    for index, container in enumerate(containers):
        if not isinstance(container, dict):
            continue
        try:
            box = {
                "index": index,
                "x": float(container["x"]),
                "y": float(container["y"]),
                "width": float(container["width"]),
                "height": float(container["height"]),
            }
        except Exception:
            continue
        if isinstance(page_width, (int, float)) and box["x"] + box["width"] > float(page_width):
            ctx.error("visual_out_of_bounds", f"Visual {index} exceeds page width.", path)
        if isinstance(page_height, (int, float)) and box["y"] + box["height"] > float(page_height):
            ctx.error("visual_out_of_bounds", f"Visual {index} exceeds page height.", path)
        boxes.append(box)
    for left_index, left in enumerate(boxes):
        for right in boxes[left_index + 1 :]:
            if rectangles_overlap(left, right):
                ctx.error("visual_overlap", f"Visual {left['index']} overlaps visual {right['index']}.", path)


def rectangles_overlap(left: dict[str, float], right: dict[str, float]) -> bool:
    return not (
        left["x"] + left["width"] <= right["x"]
        or right["x"] + right["width"] <= left["x"]
        or left["y"] + left["height"] <= right["y"]
        or right["y"] + right["height"] <= left["y"]
    )


def privacy_scan(ctx: LintContext) -> None:
    patterns = [(pattern, re.compile(pattern, re.IGNORECASE)) for pattern in SECRET_PATTERNS]
    pii_patterns = [(label, re.compile(pattern, re.IGNORECASE)) for label, pattern in PII_PATTERNS]
    for path in ctx.root.rglob("*"):
        if not path.is_file():
            continue
        if any(part in {".git", ".pbi"} for part in path.parts):
            continue
        if path.suffix.lower() in {".png", ".jpg", ".jpeg", ".gif", ".pbix", ".abf", ".zip"}:
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except Exception:
            continue
        for label, pattern in patterns:
            if pattern.search(text):
                ctx.error("privacy_secret_pattern", f"Potential secret pattern found: {label}", path)
        for label, pattern in pii_patterns:
            if pattern.search(text):
                ctx.warn("privacy_pii_pattern", f"Potential persisted PII pattern found: {label}", path)


def lint_validation_artifacts(ctx: LintContext) -> None:
    validation_dir = ctx.root / "validation"
    if not validation_dir.exists():
        return
    desktop_smoke = validation_dir / "powerbi_desktop_smoke.json"
    open_validation = validation_dir / "open_validation.json"
    dax_execution = validation_dir / "dax_execution_smoke.json"
    dax_validation = validation_dir / "dax_validation.json"
    manifest = ctx.root / "BUILD_MANIFEST.md"

    if desktop_smoke.exists():
        smoke_data = safe_read_json(desktop_smoke)
        if not open_validation.exists():
            ctx.warn("open_validation_missing", "Desktop smoke output exists but validation/open_validation.json is missing.", desktop_smoke)
        else:
            warn_if_stale(ctx, open_validation, desktop_smoke, "open_validation_stale", "open_validation.json is older than the Desktop smoke output.")
            open_data = safe_read_json(open_validation)
            if isinstance(smoke_data, dict) and str(smoke_data.get("status", "")).upper() == "PASS" and contains_not_run(open_data):
                ctx.warn("open_validation_not_run_after_smoke_pass", "Desktop smoke passed but open_validation.json still contains NOT RUN/NOT_RUN.", open_validation)

    screenshot_files = list(validation_dir.glob("*.png"))
    for screenshot in screenshot_files:
        if open_validation.exists():
            warn_if_stale(ctx, open_validation, screenshot, "open_validation_stale", "open_validation.json is older than a validation screenshot.")

    if dax_execution.exists():
        if not dax_validation.exists():
            ctx.warn("dax_validation_missing", "DAX execution smoke output exists but validation/dax_validation.json is missing.", dax_execution)
        else:
            warn_if_stale(ctx, dax_validation, dax_execution, "dax_validation_stale", "dax_validation.json is older than dax_execution_smoke.json.")
            dax_data = safe_read_json(dax_validation)
            if contains_not_run(dax_data):
                ctx.warn("dax_validation_not_run_after_execution", "DAX execution smoke output exists but dax_validation.json still contains NOT RUN/NOT_RUN.", dax_validation)

    if manifest.exists():
        for artifact in validation_dir.glob("*.json"):
            warn_if_stale(ctx, manifest, artifact, "manifest_stale", "BUILD_MANIFEST.md is older than a validation JSON artifact.")


def warn_if_stale(ctx: LintContext, target: Path, source: Path, code: str, message: str) -> None:
    try:
        if target.stat().st_mtime + 1 < source.stat().st_mtime:
            ctx.warn(code, message, target)
    except OSError:
        return


def contains_not_run(data: Any) -> bool:
    if isinstance(data, dict):
        return any(contains_not_run(value) for value in data.values())
    if isinstance(data, list):
        return any(contains_not_run(item) for item in data)
    if isinstance(data, str):
        normalized = data.upper().replace(" ", "_")
        return "NOT_RUN" in normalized
    return False


def lint_project_support_files(ctx: LintContext) -> None:
    gitignore = ctx.root / ".gitignore"
    if not gitignore.exists():
        ctx.warn("missing_gitignore", "Project root has no .gitignore; .pbi local files and caches may be accidentally shipped.", ctx.root)
    else:
        try:
            text = gitignore.read_text(encoding="utf-8")
            if "localSettings.json" not in text:
                ctx.warn("gitignore_missing_local_settings", ".gitignore should exclude **/.pbi/localSettings.json.", gitignore)
            if "cache.abf" not in text:
                ctx.warn("gitignore_missing_cache_abf", ".gitignore should exclude **/.pbi/cache.abf.", gitignore)
        except Exception as exc:
            ctx.warn("gitignore_read_failed", f"Could not read .gitignore: {exc}", gitignore)

    platform_ids: dict[str, Path] = {}
    for path in sorted(ctx.root.rglob("*")):
        if not path.is_file():
            continue
        if any(part == ".git" for part in path.parts):
            continue
        check_file_constraints(ctx, path)
        if path.name in {"localSettings.json", "cache.abf"} and path.parent.name == ".pbi":
            ctx.warn("local_pbi_file_present", f"{path.name} is local/user-specific and should be excluded from deliverables and source control.", path)
        if path.name == "unappliedChanges.json" and path.parent.name == ".pbi":
            ctx.warn("unapplied_power_query_changes", "unappliedChanges.json can overwrite externally edited Power Query expressions when applied in Desktop.", path)
        if path.name == ".platform":
            data = safe_read_json(path)
            if isinstance(data, dict):
                logical_id = data.get("config", {}).get("logicalId") if isinstance(data.get("config"), dict) else None
                if isinstance(logical_id, str):
                    if logical_id in platform_ids:
                        ctx.error("duplicate_platform_logical_id", "Duplicate .platform logicalId found; Fabric Git treats matching logicalIds as the same item.", path)
                    else:
                        platform_ids[logical_id] = path
            if (path.parent / "item.metadata.json").exists() or (path.parent / "item.config.json").exists():
                ctx.error("mixed_fabric_system_files", ".platform cannot coexist with item.metadata.json or item.config.json in the same item directory.", path)


def check_file_constraints(ctx: LintContext, path: Path) -> None:
    absolute = str(path.resolve())
    if len(absolute) > DESKTOP_MAX_PATH:
        ctx.error("desktop_path_too_long", f"Path length {len(absolute)} exceeds the default Windows/Desktop limit of {DESKTOP_MAX_PATH} characters.", path)
    elif len(absolute) > FABRIC_GIT_MAX_PATH:
        ctx.warn("fabric_git_path_too_long", f"Path length {len(absolute)} exceeds the Fabric Git documented limit of {FABRIC_GIT_MAX_PATH} characters.", path)
    try:
        size = path.stat().st_size
    except OSError:
        return
    if size > FABRIC_GIT_MAX_FILE_SIZE:
        ctx.error("fabric_git_file_too_large", "File exceeds the Fabric Git 25 MB per-file limit.", path)
    if path.suffix.lower() in TEXT_PROJECT_SUFFIXES:
        try:
            if path.read_bytes().startswith(b"\xef\xbb\xbf"):
                ctx.error("utf8_bom", "Project text files should be saved as UTF-8 without BOM.", path)
        except OSError:
            return


def lint_report_size_limits(ctx: LintContext, report_dir: Path) -> None:
    total_size = 0
    resource_size = 0
    resource_file_count = 0
    for path in report_dir.rglob("*"):
        if not path.is_file():
            continue
        try:
            size = path.stat().st_size
            total_size += size
        except OSError:
            continue
        if "StaticResources" in path.parts:
            resource_file_count += 1
            resource_size += size
    ctx.metrics["report_file_size_bytes"] = total_size
    ctx.metrics["report_resource_file_size_bytes"] = resource_size
    if total_size > PBIR_SERVICE_MAX_REPORT_SIZE:
        ctx.error("pbir_report_size_limit_exceeded", "PBIR service limit is 300 MB for all report files.", report_dir)
    if resource_size > PBIR_SERVICE_MAX_REPORT_SIZE:
        ctx.error("pbir_resource_size_limit_exceeded", "PBIR service limit is 300 MB for all resource package files.", report_dir)
    if resource_file_count > PBIR_SERVICE_MAX_RESOURCE_FILES:
        ctx.error("pbir_resource_file_limit_exceeded", "PBIR service limit is 1,000 resource package files per report.", report_dir)


def lint_project(root: Path) -> dict[str, Any]:
    ctx = LintContext(root=find_project_root(root))
    lint_project_support_files(ctx)
    pbip_path, report_dir, _pbip = lint_pbip(ctx)
    if report_dir is not None:
        definition_pbir_path = report_dir / "definition.pbir"
        definition_pbir = read_json(ctx, definition_pbir_path)
        if isinstance(definition_pbir, dict):
            # lint_report also lints semantic model after resolving datasetReference.
            lint_report(ctx, report_dir)
    check_measure_column_collisions(ctx)
    check_measure_references(ctx)
    privacy_scan(ctx)
    lint_validation_artifacts(ctx)
    errors = [finding for finding in ctx.findings if finding.level == "ERROR"]
    warnings = [finding for finding in ctx.findings if finding.level == "WARN"]
    status = "FAIL" if errors else "WARN" if warnings else "PASS"
    return {
        "status": status,
        "root": str(ctx.root),
        "metrics": ctx.metrics,
        "symbol_tables": {
            table: {
                "columns": sorted(values["columns"]),
                "measures": sorted(values["measures"]),
            }
            for table, values in sorted(ctx.symbols.items())
        },
        "counts": {
            "errors": len(errors),
            "warnings": len(warnings),
            "info": sum(1 for finding in ctx.findings if finding.level == "INFO"),
        },
        "findings": [finding.__dict__ for finding in ctx.findings],
    }


def format_text(result: dict[str, Any]) -> str:
    lines = [
        f"Power BI lint: {result['status']}",
        f"Root: {result['root']}",
        f"Counts: {result['counts']}",
    ]
    for finding in result["findings"]:
        location = f" [{finding['path']}]" if finding.get("path") else ""
        lines.append(f"{finding['level']} {finding['code']}: {finding['message']}{location}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lint Power BI PBIP/TMDL/PBIR project files.")
    parser.add_argument("path", help="PBIP project root, version folder, or file inside the project.")
    parser.add_argument("--format", choices=["json", "text"], default="text")
    parser.add_argument("--output", help="Optional output file path.")
    args = parser.parse_args(argv)

    result = lint_project(Path(args.path))
    output = json.dumps(result, indent=2, ensure_ascii=True) + "\n" if args.format == "json" else format_text(result) + "\n"
    if args.output:
        output_path = Path(args.output)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(output, encoding="utf-8")
    else:
        sys.stdout.write(output)
    return 1 if result["status"] == "FAIL" else 0


if __name__ == "__main__":
    raise SystemExit(main())
