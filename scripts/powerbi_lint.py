#!/usr/bin/env python3
"""Deterministic lint checks for Power BI PBIP/TMDL/PBIR project files.

This script intentionally avoids Power BI Desktop automation. It checks file
presence, JSON shape, PBIR/PBIR-Legacy structure, static TMDL symbols, visual
references where possible, layout overlap, theme metadata, and privacy risks.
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

UNSUPPORTED_TMDL_PATTERNS = [
    ("relationship cardinality", re.compile(r"^\s*cardinality\s*:", re.MULTILINE)),
    ("culture contentType", re.compile(r"^\s*contentType\s*:", re.MULTILINE)),
    ("direct table description", re.compile(r"^table\s+.+\n(?:\t.+\n)*\tdescription\s*:", re.MULTILINE)),
]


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
    for name in ("database.tmdl", "model.tmdl", "relationships.tmdl"):
        if not (definition / name).exists():
            ctx.error("missing_tmdl_file", f"Required TMDL file {name} is missing.", definition / name)
    table_files = sorted((definition / "tables").glob("*.tmdl")) if (definition / "tables").exists() else []
    if not table_files:
        ctx.error("missing_tmdl_tables", "TMDL tables folder has no table .tmdl files.", definition / "tables")
    for tmdl_path in sorted(definition.rglob("*.tmdl")):
        lint_tmdl_file(ctx, tmdl_path)
    ctx.metrics["tmdl_table_files"] = len(table_files)


def lint_tmdl_file(ctx: LintContext, path: Path) -> None:
    try:
        text = path.read_text(encoding="utf-8")
    except Exception as exc:
        ctx.error("tmdl_read_failed", f"Could not read TMDL file: {exc}", path)
        return
    for name, pattern in UNSUPPORTED_TMDL_PATTERNS:
        if pattern.search(text):
            ctx.error("unsupported_tmdl_property", f"Unsupported or risky Desktop TMDL property found: {name}.", path)
    table_match = re.search(r"^table\s+('([^']+)'|([^\s]+))", text, re.MULTILINE)
    if table_match:
        table_name = table_match.group(2) or table_match.group(3)
        table_symbols = ctx.symbols.setdefault(table_name, {"columns": set(), "measures": set()})
        for column in re.finditer(r"^\s*column\s+('([^']+)'|([^\s]+))", text, re.MULTILINE):
            table_symbols["columns"].add(column.group(2) or column.group(3))
        for measure in re.finditer(r"^\s*measure\s+('([^']+)'|([^=]+?))\s*=", text, re.MULTILINE):
            table_symbols["measures"].add((measure.group(2) or measure.group(3)).strip())
        if "partition " not in text:
            ctx.warn("table_missing_partition", "Table TMDL does not contain a partition expression.", path)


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
    if (report_dir / "definition").exists():
        lint_folder_pbir(ctx, report_dir)
    if (report_dir / "report.json").exists():
        lint_legacy_report(ctx, report_dir / "report.json")
    if not (report_dir / "definition").exists() and not (report_dir / "report.json").exists():
        ctx.error("missing_report_definition", "Report folder contains neither PBIR definition folder nor PBIR-Legacy report.json.", report_dir)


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
    pages = read_json(ctx, pages_dir / "pages.json")
    page_order = pages.get("pageOrder", []) if isinstance(pages, dict) else []
    if not isinstance(page_order, list) or not page_order:
        ctx.error("pbir_empty_page_order", "PBIR pages.json pageOrder must be a non-empty array.", pages_dir / "pages.json")
        return
    visual_count = 0
    for page_name in page_order:
        page_dir = pages_dir / str(page_name)
        page_json_path = page_dir / "page.json"
        page = read_json(ctx, page_json_path)
        if isinstance(page, dict) and page.get("name") != page_name:
            ctx.error("pbir_page_name_mismatch", "PBIR page.json name does not match page folder/pageOrder.", page_json_path)
        visuals_dir = page_dir / "visuals"
        if not visuals_dir.exists():
            ctx.warn("pbir_page_no_visuals", "PBIR page has no visuals folder.", visuals_dir)
            continue
        for visual_dir in sorted(item for item in visuals_dir.iterdir() if item.is_dir()):
            visual_count += 1
            visual_json_path = visual_dir / "visual.json"
            visual = read_json(ctx, visual_json_path)
            if isinstance(visual, dict) and visual.get("name") != visual_dir.name:
                ctx.error("pbir_visual_name_mismatch", "PBIR visual.json name does not match visual folder.", visual_json_path)
            if isinstance(visual, dict):
                lint_json_query_refs(ctx, visual, visual_json_path)
    ctx.metrics["pbir_pages"] = len(page_order)
    ctx.metrics["pbir_visuals"] = visual_count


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
    if not single_visual.get("visualType"):
        ctx.error("legacy_visual_missing_type", f"Visual {section_index}.{visual_index} missing visualType.", report_path)
    if "projections" not in single_visual:
        ctx.error("legacy_visual_missing_projections", f"Visual {section_index}.{visual_index} missing projections.", report_path)
    if "prototypeQuery" not in single_visual:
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


def lint_project(root: Path) -> dict[str, Any]:
    ctx = LintContext(root=find_project_root(root))
    pbip_path, report_dir, _pbip = lint_pbip(ctx)
    if report_dir is not None:
        definition_pbir_path = report_dir / "definition.pbir"
        definition_pbir = read_json(ctx, definition_pbir_path)
        if isinstance(definition_pbir, dict):
            # lint_report also lints semantic model after resolving datasetReference.
            lint_report(ctx, report_dir)
    privacy_scan(ctx)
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
