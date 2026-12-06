"""Validate one paper's evidence record and render its two reader files."""

import argparse
import base64
from datetime import date
from html import escape
import json
from pathlib import Path
import re
from urllib.parse import quote as url_quote, urlsplit


def require(condition, message):
    if not condition:
        raise ValueError(message)


def index_by_id(records, name):
    index = {}
    for row in records:
        key = row["id"]
        require(isinstance(key, str) and re.fullmatch(r"[a-z][a-z0-9-]*", key), f"{name}: invalid id {key!r}")
        require(key not in index, f"{name}: duplicate id {key}")
        index[key] = row
    return index


def text(value, field):
    require(isinstance(value, str) and bool(value.strip()), f"{field}: provide nonempty text")
    return value


def lines(values, field):
    require(isinstance(values, list), f"{field}: expected a list")
    for item in values:
        text(item, field)


def validate(record):
    meta = record["metadata"]
    for key in ("title", "subtitle"):
        text(meta[key], f"metadata.{key}")
        require(len(meta[key].splitlines()) == 1, f"metadata.{key}: must fit on one line")
    lines(meta["authors"], "metadata.authors")
    lines(meta.get("tags", []), "metadata.tags")
    if meta.get("year") is not None:
        year = str(meta["year"])
        if not re.fullmatch(r"[0-9]{4}", year):
            require(re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", year), "metadata.year: use YYYY-MM-DD or YYYY")
            date.fromisoformat(year)
    if meta.get("url"):
        url = urlsplit(meta["url"])
        require(url.scheme in {"https", "http"} and url.hostname, "metadata.url: expected an HTTP(S) link")
    sections = index_by_id(record["sections"], "sections")
    evidence = index_by_id(record["evidence"], "evidence")
    visuals = index_by_id(record.get("visuals", []), "visuals")
    profile = record.get("profile")
    if profile:
        require(profile in {"corporate-finance", "asset-pricing", "mixed"}, "unknown finance profile")
        checks = record["reading_checks"]
        require([row["step"] for row in checks] == list(range(1, 8)), "reading_checks: require seven ordered steps")
        for row in checks:
            text(row["question"], "reading_checks.question")
            text(row["answer"], "reading_checks.answer")
            lines(row["evidence"], "reading_checks.evidence")
            require(bool(row["evidence"]) and set(row["evidence"]) <= set(evidence), "reading_checks: missing or unknown evidence")
    require(bool(sections), "provide at least one reading section")
    for key, section in sections.items():
        for field in ("title", "claim"):
            text(section[field], f"{key}.{field}")
        lines(section["evidence"], f"{key}.evidence")
        require(set(section["evidence"]) <= set(evidence), f"{key}: unknown evidence")
        lines(section["notes"], f"{key}.notes")
        for subsection in section.get("subsections", []):
            text(subsection["title"], f"{key}.subsection.title")
            lines(subsection["notes"], f"{key}.subsection.notes")
    for key, item in evidence.items():
        for field in ("loc", "kind", "statement"):
            text(item[field], f"{key}.{field}")
        if item.get("limit"):
            text(item["limit"], f"{key}.limit")
        if profile or item.get("assessment"):
            text(item.get("assessment"), f"{key}.assessment")
        refs = item.get("visuals", [])
        lines(refs, f"{key}.visuals")
        require(len(refs) == len(set(refs)) and set(refs) <= set(visuals), f"{key}: duplicate or unknown visual")
        if item.get("visual_gap"):
            text(item["visual_gap"], f"{key}.visual_gap")
        if profile and re.search(r"(?:[图表]|\b(?:Fig(?:ure)?\.?|Table))\s*(?:IA\s*)?\d", item["loc"], re.IGNORECASE):
            require(bool(refs) or bool(item.get("visual_gap")), f"{key}: attach figure/table photos or explain the visual gap")
    for key, item in visuals.items():
        for field in ("label", "caption", "file", "credit"):
            text(item[field], f"{key}.{field}")
    overview = record["overview"]
    overview_ids = [step["section"] for step in overview]
    require(overview_ids and set(overview_ids) <= set(sections), "overview: missing or unknown sections")
    require(len(overview_ids) == len(set(overview_ids)), "overview: repeated section")
    order = {"opening": 0, "evidence": 1, "closing": 2}
    if any("band" in step for step in overview):
        require(all(step.get("band") in order for step in overview), "overview: assign a valid band to every step")
        bands = [order[step["band"]] for step in overview]
        require(bands == sorted(bands), "overview: use opening, evidence, closing order")
    for step in overview:
        if step.get("map_label"):
            text(step["map_label"], "overview.map_label")
    for step in overview[:-1]:
        text(step.get("transition"), "overview.transition")
    require(not overview[-1].get("transition"), "overview: omit the final transition")
    detail_ids = []
    for detail in record["details"]:
        text(detail["title"], "details.title")
        lines(detail["sections"], "details.sections")
        require(bool(detail["sections"]), "details: groups must have at least one section")
        detail_ids.extend(detail["sections"])
    require(sorted(detail_ids) == sorted(sections), "details: each section must belong to one group")
    lines(record.get("incomplete", []), "incomplete")
    return sections, evidence, visuals


def prepare_visuals(visuals, record_dir, stem):
    prepared = {}
    for key, item in visuals.items():
        path = (record_dir / item["file"]).resolve()
        require(path.is_relative_to(record_dir), f"{key}: visual must be inside the record folder")
        data = path.read_bytes()
        if data.startswith(b"\x89PNG\r\n\x1a\n"):
            suffix, mime = ".png", "image/png"
        elif data.startswith(b"\xff\xd8\xff"):
            suffix, mime = ".jpg", "image/jpeg"
        else:
            raise ValueError(f"{key}: expected a PNG or JPEG visual")
        prepared[key] = {
            **item,
            "relative": Path(f"{stem} assets") / (key + suffix),
            "bytes": data,
            "mime": mime,
        }
    return prepared


def markdown(record, sections, evidence, visuals):
    meta = record["metadata"]
    quote = lambda value: json.dumps(value, ensure_ascii=False)
    result = ["---", "cssclasses:", "  - paper-note", f"title: {quote(meta['title'])}"]
    result += ["authors:", f"  - {quote(', '.join(meta['authors']))}"] if meta["authors"] else ["authors: []"]
    result += [f"year: {meta.get('year') or 'null'}"]
    tags = meta.get("tags", [])
    result += ["tags:", *(f"  - {quote(tag)}" for tag in tags)] if tags else ["tags: []"]
    result += [f"链接: {quote(meta['url'])}" if meta.get("url") else "链接: null", "---", "", f"# {meta['subtitle']}", ""]
    if record.get("incomplete"):
        result.extend(["> [!warning] 研读范围", *(f"> - {item}" for item in record["incomplete"]), ""])
    result.extend(["> [!abstract] 论证导读", *(f"> - **{sections[step['section']]['title']}** · {sections[step['section']]['claim']}" for step in record["overview"]), ""])
    shown = set()
    for number, section in enumerate(sections.values(), 1):
        result.extend([f"## {number} {section['title']}", "", section["claim"], ""])
        for paragraph in section["notes"]:
            result.extend([paragraph, ""])
        for subnumber, subsection in enumerate(section.get("subsections", []), 1):
            result.extend([f"### {number}.{subnumber} {subsection['title']}", ""])
            for paragraph in subsection["notes"]:
                result.extend([paragraph, ""])
        if section["evidence"]:
            for key in section["evidence"]:
                item = evidence[key]
                result.append(f"- **{item['loc']} · {item['kind']}** {item['statement']}")
                if item.get("assessment"):
                    result.append(f"  - **证据裁定** {item['assessment']}")
                if item.get("limit"):
                    result.append(f"  - 解读范围 {item['limit']}")
                if item.get("visual_gap"):
                    result.append(f"  - 图表缺口 {item['visual_gap']}")
                for visual_id in item.get("visuals", []):
                    visual = visuals[visual_id]
                    if visual_id in shown:
                        result.append(f"  - 图表见 [图表索引条目](#visual-{visual_id})。")
                        continue
                    shown.add(visual_id)
                    target = url_quote(visual["relative"].as_posix())
                    label = visual["label"].replace("[", "").replace("]", "")
                    result.extend(["", f'<a id="visual-{visual_id}"></a>', f"![{label}]({target})", "",
                                   f"*{visual['label']}｜{visual['caption']} {visual['credit']}*", ""])
            result.append("")
    if record.get("reading_checks"):
        result.extend([f"## {len(sections) + 1} 七步复核", ""])
        for row in record["reading_checks"]:
            result.extend([f"### {len(sections) + 1}.{row['step']} {row['question']}", "", row["answer"], "",
                           "定位 · " + "；".join(evidence[key]["loc"] for key in row["evidence"]), ""])
    return "\n".join(result).rstrip() + "\n"


def editable(tag, key, value, css=""):
    return f'<{tag} class="{css}" data-edit="{key}">{escape(value)}</{tag}>'


def html_map(record, sections, evidence, visuals):
    meta = record["metadata"]
    overview = record["overview"]
    transitions = {
        (step["section"], following["section"]): step["transition"]
        for step, following in zip(overview, overview[1:])
    }
    buttons = ['<button type="button" data-tab="overview" aria-controls="overview">一页总图</button>']
    panels = []
    for i, part in enumerate(record["details"], 1):
        name = f"part-{i}"
        buttons.append(f'<button type="button" data-tab="{name}" aria-controls="{name}">{escape(part["title"])}</button>')
        cards = []
        for position, key in enumerate(part["sections"]):
            section = sections[key]
            card = [editable("h3", f"{key}-title", section["title"]), editable("p", f"{key}-claim", section["claim"], "claim")]
            card += [editable("p", f"{key}-note-{j}", note) for j, note in enumerate(section["notes"])]
            for j, subsection in enumerate(section.get("subsections", [])):
                card.append(editable("h4", f"{key}-sub-{j}", subsection["title"]))
                card += [editable("p", f"{key}-sub-{j}-{k}", note) for k, note in enumerate(subsection["notes"])]
            for ref in section["evidence"]:
                item = evidence[ref]
                header = editable("span", f"e-{ref}-loc", item["loc"]) + " · " + editable("span", f"e-{ref}-kind", item["kind"])
                body = editable("p", f"e-{ref}-claim", item["statement"])
                if item.get("assessment"):
                    body += editable("p", f"e-{ref}-assessment", item["assessment"], "assessment")
                if item.get("limit"):
                    body += editable("p", f"e-{ref}-limit", item["limit"], "limitation")
                if item.get("visual_gap"):
                    body += editable("p", f"e-{ref}-gap", item["visual_gap"], "limitation")
                body += "".join(visual_card(visuals[vid], vid) for vid in item.get("visuals", []))
                card.append(f'<details class="evidence" id="{key}-ref-{ref}"><summary>{header}</summary>{body}</details>')
            cards.append(f'<article class="detail-card" id="section-{key}">{"".join(card)}</article>')
            if position + 1 < len(part["sections"]):
                transition = transitions.get((key, part["sections"][position + 1]))
                if transition:
                    cards.append(transition_html(key, transition))
        panels.append(f'<section class="sheet panel detail-panel" id="{name}" hidden><header class="mast"><h2>{escape(part["title"])}</h2></header>{"".join(cards)}</section>')

    bands = {"opening": [], "evidence": [], "closing": []}
    spine = []
    for i, step in enumerate(overview):
        key = step["section"]
        section = sections[key]
        short_name = step.get("map_label") or section["title"].split("｜", 1)[0]
        spine.append(editable("span", f"{key}-map-label", short_name))
        locators = "".join(
            f'<a href="#{key}-ref-{ref}">{editable("span", f"e-{ref}-loc", evidence[ref]["loc"])}</a>'
            for ref in section["evidence"]
        )
        title = editable("h3", f"{key}-map-label", short_name)
        claim = editable("p", f"{key}-claim", section["claim"], "claim")
        connection = editable("p", f"{key}-transition", step["transition"], "why-next") if step.get("transition") else ""
        band = step.get("band") or ("opening" if i < 2 else ("closing" if i == len(overview) - 1 else "evidence"))
        bands[band].append(f'<article class="step map-card">{title}<div class="map-body">{claim}{connection}<div class="links">{locators}<a href="#section-{key}" class="expand">展开</a></div></div></article>')
    gaps = "".join(f"<li>{editable('span', f'gap-{i}', item)}</li>" for i, item in enumerate(record.get("incomplete", [])))
    notice = f'<aside class="notice"><strong>研读范围</strong><ul>{gaps}</ul></aside>' if gaps else ""
    source = f'<a class="source" href="{escape(meta["url"])}" target="_blank" rel="noopener noreferrer">论文原文 ↗</a>' if meta.get("url") else ""
    masthead = editable("p", "original-title", meta["title"], "english") + editable("h1", "paper-title", meta["subtitle"]) + source
    opening = map_row("map-row top-row", bands["opening"])
    middle_cards = map_row("method-grid", bands["evidence"])
    middle = f'<section class="method-row"><h2>实证路径与关键证据</h2>{middle_cards}</section>' if middle_cards else ""
    gallery_keys = sorted(visuals, key=lambda key: not visuals[key]["label"].startswith("图"))[:3]
    gallery = map_row("evidence-gallery", [visual_card(visuals[key], key) for key in gallery_keys])
    closing = map_row("map-row bottom-row", bands["closing"])
    arrow = '<span class="strip-arrow" aria-hidden="true">→</span>'
    overview_panel = f'<section class="sheet panel overview" id="overview"><header class="mast">{masthead}</header>{notice}<p class="logic-strip">{arrow.join(spine)}</p>{opening}{middle}{gallery}{closing}</section>'
    if record.get("reading_checks"):
        checks = []
        for row in record["reading_checks"]:
            j = row["step"]
            locator = "；".join(evidence[key]["loc"] for key in row["evidence"])
            checks.append(f'<details class="evidence"><summary>{editable("span", f"check-{j}-q", row["question"])}</summary>{editable("p", f"check-{j}-a", row["answer"])}<p class="limitation">{escape(locator)}</p></details>')
        buttons.append('<button type="button" data-tab="reading-checks" aria-controls="reading-checks">七步复核</button>')
        panels.append(f'<section class="sheet panel" id="reading-checks" hidden><h2>七步复核</h2>{"".join(checks)}</section>')

    # Store one data URL per photo and let the viewer reuse it across all evidence cards.
    pictures = {
        key: f'data:{item["mime"]};base64,{base64.b64encode(item["bytes"]).decode("ascii")}'
        for key, item in visuals.items()
    }
    template = (Path(__file__).resolve().parents[1] / "assets" / "map.html").read_text(encoding="utf-8")
    slots = {
        "TITLE": escape(meta["subtitle"]),
        "NAV": "".join(buttons),
        "PANELS": overview_panel + "".join(panels),
        "VISUALS": json.dumps(pictures, ensure_ascii=True),
    }
    return re.sub(r"@@([A-Z]+)@@", lambda match: slots[match[1]], template)


def transition_html(key, text):
    transition = editable("p", f"{key}-transition", text)
    return f'<div class="transition"><span aria-hidden="true">↓</span>{transition}</div>'


def map_row(css, items):
    return f'<div class="{css}" style="--columns:{len(items)}">{"".join(items)}</div>' if items else ""


def visual_card(item, key):
    caption = editable("span", f"v-{key}-caption", item["label"] + "｜" + item["caption"])
    credit = editable("small", f"v-{key}-credit", item["credit"])
    return (f'<figure class="visual-card"><button class="figure-button" type="button" data-visual="{key}" '
            f'aria-label="放大{escape(item["label"])}"><img data-picture="{key}" alt="{escape(item["label"])}"></button>'
            f'<figcaption>{caption}{credit}</figcaption></figure>')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("record", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args()
    try:
        record = json.loads(args.record.read_text(encoding="utf-8-sig"))
        sections, evidence, visual_records = validate(record)
        stem = re.sub(r'[<>:"/\\|?*\x00-\x1f]', " ", record["metadata"]["title"]).strip(" .")[:110].rstrip(" .")
        stem = stem or "论文"
        name = re.fullmatch(r"(?i)(CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(?:\..*)?", stem)
        if name:
            stem = "论文 " + stem
        visuals = prepare_visuals(visual_records, args.record.resolve().parent, stem)
        outputs = {
            args.output / f"{stem}.md": markdown(record, sections, evidence, visuals).encode("utf-8"),
            args.output / f"{stem} - 逻辑图.html": html_map(record, sections, evidence, visuals).encode("utf-8"),
        }
        outputs.update({args.output / item["relative"]: item["bytes"] for item in visuals.values()})
        if not args.overwrite:
            existing = [str(path) for path in outputs if path.exists()]
            require(not existing, "output already exists: " + ", ".join(existing))
        for path, content in outputs.items():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)
            if path.suffix in {".md", ".html"}:
                print(path)
    except (OSError, KeyError, TypeError, ValueError) as error:
        parser.exit(2, f"{error}\n")


if __name__ == "__main__":
    main()
