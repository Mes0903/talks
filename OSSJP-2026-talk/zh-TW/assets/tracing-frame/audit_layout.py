"""Check connector styles and text crossed by connectors or borders."""

import argparse
import json
from pathlib import Path


def intersects_segment(bounds, start, end):
    x, y, w, h = (bounds[key] for key in ("x", "y", "w", "h"))
    left, top, right, bottom = x + 2, y + 2, x + w - 2, y + h - 2
    low, high = 0.0, 1.0
    for origin, delta, minimum, maximum in (
        (start[0], end[0] - start[0], left, right),
        (start[1], end[1] - start[1], top, bottom),
    ):
        if abs(delta) < 1e-9:
            if not minimum <= origin <= maximum:
                return False
        else:
            a, b = sorted(((minimum - origin) / delta, (maximum - origin) / delta))
            low, high = max(low, a), min(high, b)
            if low > high:
                return False
    return True


def audit(entry, scene):
    labels = entry["text_bounds"]
    issues = []
    for index, first in enumerate(labels):
        for second in labels[index + 1:]:
            overlap_x = min(first["x"] + first["w"], second["x"] + second["w"]) - max(first["x"], second["x"])
            overlap_y = min(first["y"] + first["h"], second["y"] + second["h"]) - max(first["y"], second["y"])
            if overlap_x > 3 and overlap_y > 3:
                issues.append({"kind": "text-overlap", "text": first["text"], "other": second["text"]})

    elements = scene["elements"]
    for element_index, element in enumerate(elements):
        kind = element["type"]
        x, y = element["x"], element["y"]
        if kind == "arrow" and len(element.get("points", [])) > 2:
            if element.get("elbowed"):
                issues.append({"kind": "connector-uses-automatic-routing", "element": element["id"]})
            elif element.get("roundness") is not None:
                issues.append({"kind": "connector-has-rounded-bends", "element": element["id"]})
        if kind in ("line", "arrow") and element.get("points"):
            if kind != "arrow" and not element.get("endArrowhead"):
                continue
            points = [(x + px, y + py) for px, py in element["points"]]
            segments = list(zip(points, points[1:]))
            reason = "connector-crosses-text"
        elif kind == "rectangle" and element["width"] >= 100 and element["height"] >= 40:
            w, h = element["width"], element["height"]
            points = [(x, y), (x + w, y), (x + w, y + h), (x, y + h), (x, y)]
            segments = list(zip(points, points[1:]))
            reason = "border-crosses-text"
        else:
            continue
        for bounds in labels:
            # A later opaque card can intentionally cover a background border.
            covered = any(
                later["type"] == "rectangle"
                and later.get("backgroundColor") not in (None, "transparent")
                and later["x"] <= bounds["x"]
                and later["y"] <= bounds["y"]
                and later["x"] + later["width"] >= bounds["x"] + bounds["w"]
                and later["y"] + later["height"] >= bounds["y"] + bounds["h"]
                for later in elements[element_index + 1:]
            )
            if covered:
                continue
            if any(intersects_segment(bounds, start, end) for start, end in segments):
                issues.append({"kind": reason, "text": bounds["text"], "element": element["id"]})
    return issues


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, default=Path(__file__).with_name("render-manifest.json"))
    parser.add_argument("--scene-dir", type=Path, default=Path(__file__).parent)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    report = []
    for entry in json.loads(args.manifest.read_text()):
        if entry.get("kind") == "video":
            continue
        path = args.scene_dir / f'{entry["page"]:02d}.excalidraw'
        issues = audit(entry, json.loads(path.read_text()))
        report.append({"page": entry["page"], "issues": issues})
    content = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        args.output.write_text(content)
    else:
        print(content, end="")
    print(f'Checked {len(report)} diagrams; found {sum(len(page["issues"]) for page in report)} possible layout/style issues.')


if __name__ == "__main__":
    main()
