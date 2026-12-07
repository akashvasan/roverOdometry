"""Preserve the existing native charts and their Excel workbooks after import.

Artifact Tool currently imports the literal chart data but omits the embedded
workbook relationships when re-exporting. Copy the unchanged original chart
parts, relationships and workbooks into the new deck, with data equality checks.
"""
import re
import json
import sys
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

source, candidate, crops_path = map(Path, sys.argv[1:])
ns = {"c": "http://schemas.openxmlformats.org/drawingml/2006/chart"}
ctns = "http://schemas.openxmlformats.org/package/2006/content-types"


def series_data(data):
    tree = ET.fromstring(data)
    return [
        [[v.text for v in ser.findall(f".//c:{axis}//c:pt/c:v", ns)]
         for axis in ("xVal", "yVal")]
        for ser in tree.findall(".//c:ser", ns)
    ]


with zipfile.ZipFile(source) as src, zipfile.ZipFile(candidate) as dst:
    parts = {name: dst.read(name) for name in dst.namelist()}
    charts = [name for name in src.namelist()
              if re.fullmatch(r"ppt/slides/charts/chart\d+\.xml", name)]
    assert len(charts) == 10
    for name in charts:
        assert series_data(src.read(name)) == series_data(dst.read(name)), name
    for name in src.namelist():
        if name.startswith(("ppt/slides/charts/", "ppt/embeddings/")):
            parts[name] = src.read(name)
    types = ET.fromstring(parts["[Content_Types].xml"])
    existing = {(el.tag, el.get("PartName") or el.get("Extension")) for el in types}
    for el in ET.fromstring(src.read("[Content_Types].xml")):
        key = (el.tag, el.get("PartName") or el.get("Extension"))
        if key not in existing and (el.get("Extension") == "xlsx" or
                el.get("PartName", "").startswith(("/ppt/slides/charts/", "/ppt/embeddings/"))):
            types.append(el)
    ET.register_namespace("", ctns)
    parts["[Content_Types].xml"] = ET.tostring(types, encoding="utf-8", xml_declaration=True)

# The exporter also centers cover images even when an explicit crop was given.
# Restore each intended OOXML crop while preserving the complete original image.
for item in json.loads(crops_path.read_text()):
    name = f'ppt/slides/slide{item["slide"]}.xml'
    xml = parts[name].decode("utf-8")
    c = item["crop"]
    attrs = " ".join(f'{short}="{round(c[edge] * 100000)}"' for short, edge in
                     [("l", "left"), ("t", "top"), ("r", "right"), ("b", "bottom")])
    xml, count = re.subn(r'<a:srcRect\b[^>]*/>',
                        '<a:srcRect ' + attrs + ' xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" />', xml)
    assert count == 1, (name, count)
    parts[name] = xml.encode("utf-8")

repaired = candidate.with_suffix(".preserved.pptx")
with zipfile.ZipFile(repaired, "w", zipfile.ZIP_DEFLATED) as out:
    for name, data in parts.items():
        out.writestr(name, data)
repaired.replace(candidate)
print("Preserved 10 original charts and Excel workbooks with matching data.")
