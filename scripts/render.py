"""Validate one paper's evidence record and render its two reader files."""

import argparse
from datetime import date
from html import escape
import json
from pathlib import Path
import re
from urllib.parse import urlsplit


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
    overview = record["overview"]
    overview_ids = [step["section"] for step in overview]
    require(overview_ids and set(overview_ids) <= set(sections), "overview: missing or unknown sections")
    require(len(overview_ids) == len(set(overview_ids)), "overview: repeated section")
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
    return sections, evidence


def markdown(record, sections, evidence):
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
                if item.get("limit"):
                    result.append(f"  - 解读范围 {item['limit']}")
            result.append("")
    return "\n".join(result).rstrip() + "\n"


def editable(tag, key, value, css=""):
    return f'<{tag} class="{css}" data-edit="{key}">{escape(value)}</{tag}>'


def html_map(record, sections, evidence):
    meta = record["metadata"]
    overview = record["overview"]
    transitions = {
        (step["section"], following["section"]): step["transition"]
        for step, following in zip(overview, overview[1:])
    }
    buttons = ['<button type="button" data-tab="overview" aria-controls="overview">总览</button>']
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
                if item.get("limit"):
                    body += editable("p", f"e-{ref}-limit", item["limit"], "limitation")
                card.append(f'<details class="evidence" id="{key}-ref-{ref}"><summary>{header}</summary>{body}</details>')
            cards.append(f'<article class="detail-card" id="section-{key}">{"".join(card)}</article>')
            if position + 1 < len(part["sections"]):
                transition = transitions.get((key, part["sections"][position + 1]))
                if transition:
                    cards.append(transition_html(key, transition))
        panels.append(f'<section class="panel" id="{name}" hidden><h2>{escape(part["title"])}</h2>{"".join(cards)}</section>')

    chain = []
    for step in overview:
        key = step["section"]
        section = sections[key]
        locators = "".join(
            f'<a href="#{key}-ref-{ref}">{editable("span", f"e-{ref}-loc", evidence[ref]["loc"])}</a>'
            for ref in section["evidence"]
        )
        title = editable("h3", f"{key}-title", section["title"])
        claim = editable("p", f"{key}-claim", section["claim"], "claim")
        chain.append(f'<article class="step">{title}{claim}<div class="links">{locators}<a href="#section-{key}" class="expand">展开</a></div></article>')
        if step.get("transition"):
            chain.append(transition_html(key, step["transition"]))
    gaps = "".join(f"<li>{editable('span', f'gap-{i}', item)}</li>" for i, item in enumerate(record.get("incomplete", [])))
    notice = f'<aside class="notice"><strong>研读范围</strong><ul>{gaps}</ul></aside>' if gaps else ""
    source = f'<a class="source" href="{escape(meta["url"])}" target="_blank" rel="noopener noreferrer">论文原文 ↗</a>' if meta.get("url") else ""
    template = (Path(__file__).resolve().parents[1] / "assets" / "map.html").read_text(encoding="utf-8")
    slots = {
        "TITLE": escape(meta["subtitle"]),
        "MASTHEAD": editable("p", "original-title", meta["title"], "original-title") + editable("h1", "paper-title", meta["subtitle"]) + source,
        "NAV": "".join(buttons),
        "PANELS": f'<section class="panel" id="overview"><h2>论证总览</h2><div class="chain">{"".join(chain)}</div></section>' + "".join(panels),
        "NOTICE": notice,
    }
    return re.sub(r"@@([A-Z]+)@@", lambda match: slots[match[1]], template)


def transition_html(key, text):
    transition = editable("p", f"{key}-transition", text)
    return f'<div class="transition"><span aria-hidden="true">↓</span>{transition}</div>'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("record", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args()
    try:
        record = json.loads(args.record.read_text(encoding="utf-8-sig"))
        sections, evidence = validate(record)
        stem = re.sub(r'[<>:"/\\|?*\x00-\x1f]', " ", record["metadata"]["title"]).strip(" .")[:110].rstrip(" .")
        stem = stem or "论文"
        name = re.fullmatch(r"(?i)(CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(?:\..*)?", stem)
        if name:
            stem = "论文 " + stem
        outputs = {
            args.output / f"{stem}.md": markdown(record, sections, evidence),
            args.output / f"{stem} - 逻辑图.html": html_map(record, sections, evidence),
        }
        if not args.overwrite:
            existing = [str(path) for path in outputs if path.exists()]
            require(not existing, "output already exists: " + ", ".join(existing))
        args.output.mkdir(parents=True, exist_ok=True)
        for path, content in outputs.items():
            path.write_text(content, encoding="utf-8", newline="\n")
            print(path)
    except (OSError, KeyError, TypeError, ValueError) as error:
        parser.exit(2, f"{error}\n")


if __name__ == "__main__":
    main()
