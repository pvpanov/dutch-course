"""Deterministic Google Docs tab builder for theme preparation tabs in a shared lesson document.

Subcommands:
  create  <spec.json> --out <file.json>
      Emit the addDocumentTab batchUpdate request array.
  fill    <spec.json> --tab-id <tabId> --out <file.json>
      Emit a single atomic batchUpdate request array (insertText at index 1 +
      paragraph/text styles with exact UTF-16 ranges).
  expect  <spec.json> --out <file.txt>
      Emit the expected plain text for post-write readback and later harvest diffing.
  preview <spec.json> --out <file.html>
      Render a local HTML preview of the tab.
  harvest <expect.txt> <exported.txt>
      Print lines present in exported.txt that were added after the clean tab snapshot.
  selftest
      Run unit checks on UTF-16 range calculation, non-BMP safety, and guards.
"""
from __future__ import annotations

import argparse
import difflib
import html
import json
import sys
from pathlib import Path


def utf16_len(text: str) -> int:
    return len(text.encode("utf-16-le")) // 2


def parse_runs(block: dict) -> list[dict]:
    if "runs" in block:
        runs = block["runs"]
    else:
        runs = [{"text": block.get("text", "")}]
    out = []
    for run in runs:
        if isinstance(run, str):
            out.append({"text": run})
        else:
            out.append(dict(run))
    return out


def build_document_model(spec: dict) -> tuple[str, list[dict]]:
    """Return (full_text, paragraph_records) with exact 1-based UTF-16 ranges."""
    blocks = spec.get("blocks", [])
    if not blocks:
        raise ValueError("Spec has no blocks")
    parts: list[str] = []
    records: list[dict] = []
    pos = 1  # Google Docs body index starts at 1

    for blk in blocks:
        kind = blk.get("kind", "p")
        runs = parse_runs(blk)
        p_start = pos
        run_spans: list[dict] = []
        line_chunks: list[str] = []
        for run in runs:
            txt = run.get("text", "")
            if "\n" in txt:
                raise ValueError(f"Newline inside run text not allowed (split into separate blocks): {txt!r}")
            r_start = pos
            pos += utf16_len(txt)
            r_end = pos
            line_chunks.append(txt)
            run_spans.append({
                "start": r_start,
                "end": r_end,
                "bold": bool(run.get("bold", False)),
                "italic": bool(run.get("italic", False)),
                "url": run.get("url"),
                "muted": bool(run.get("muted", False)),
            })
        line_text = "".join(line_chunks)
        parts.append(line_text + "\n")
        pos += 1  # newline is 1 UTF-16 code unit
        p_end = pos
        records.append({
            "kind": kind,
            "start": p_start,
            "end": p_end,
            "text_end": p_end - 1,
            "text": line_text,
            "runs": run_spans,
        })

    full_text = "".join(parts)
    # Remove the trailing newline because Google Docs empty body already ends with a terminal newline
    if full_text.endswith("\n"):
        full_text_insert = full_text[:-1]
    else:
        full_text_insert = full_text
    return full_text_insert, records


def make_create_requests(spec: dict) -> list[dict]:
    props: dict = {"title": spec["title"]}
    if spec.get("parentTabId"):
        props["parentTabId"] = spec["parentTabId"]
    if spec.get("index") is not None:
        props["index"] = int(spec["index"])
    return [{"addDocumentTab": {"tabProperties": props}}]


def make_fill_requests(spec: dict, tab_id: str) -> list[dict]:
    if not tab_id or not tab_id.strip():
        raise ValueError("tab_id is required")
    full_text, records = build_document_model(spec)
    reqs: list[dict] = [
        {
            "insertText": {
                "location": {"index": 1, "tabId": tab_id},
                "text": full_text,
            }
        }
    ]

    muted_color = {"color": {"rgbColor": {"red": 0.40, "green": 0.45, "blue": 0.50}}}
    note_color = {"color": {"rgbColor": {"red": 0.35, "green": 0.42, "blue": 0.48}}}

    for rec in records:
        kind = rec["kind"]
        p_rng = {"startIndex": rec["start"], "endIndex": rec["end"], "tabId": tab_id}
        t_rng = {"startIndex": rec["start"], "endIndex": rec["text_end"], "tabId": tab_id}

        if kind == "h1":
            reqs.append({
                "updateParagraphStyle": {
                    "range": p_rng,
                    "paragraphStyle": {
                        "namedStyleType": "HEADING_1",
                        "spaceAbove": {"magnitude": 4, "unit": "PT"},
                        "spaceBelow": {"magnitude": 4, "unit": "PT"},
                    },
                    "fields": "namedStyleType,spaceAbove,spaceBelow",
                }
            })
        elif kind == "h2":
            reqs.append({
                "updateParagraphStyle": {
                    "range": p_rng,
                    "paragraphStyle": {
                        "namedStyleType": "HEADING_2",
                        "spaceAbove": {"magnitude": 10, "unit": "PT"},
                        "spaceBelow": {"magnitude": 3, "unit": "PT"},
                    },
                    "fields": "namedStyleType,spaceAbove,spaceBelow",
                }
            })
        elif kind == "chunk":
            reqs.append({
                "updateParagraphStyle": {
                    "range": p_rng,
                    "paragraphStyle": {
                        "spaceAbove": {"magnitude": 0, "unit": "PT"},
                        "spaceBelow": {"magnitude": 1, "unit": "PT"},
                        "indentStart": {"magnitude": 12, "unit": "PT"},
                    },
                    "fields": "spaceAbove,spaceBelow,indentStart",
                }
            })
            if rec["text_end"] > rec["start"]:
                reqs.append({
                    "updateTextStyle": {
                        "range": t_rng,
                        "textStyle": {
                            "fontSize": {"magnitude": 9.5, "unit": "PT"},
                            "foregroundColor": muted_color,
                        },
                        "fields": "fontSize,foregroundColor",
                    }
                })
        elif kind == "note":
            reqs.append({
                "updateParagraphStyle": {
                    "range": p_rng,
                    "paragraphStyle": {
                        "spaceAbove": {"magnitude": 0, "unit": "PT"},
                        "spaceBelow": {"magnitude": 6, "unit": "PT"},
                        "indentStart": {"magnitude": 12, "unit": "PT"},
                    },
                    "fields": "spaceAbove,spaceBelow,indentStart",
                }
            })
            if rec["text_end"] > rec["start"]:
                reqs.append({
                    "updateTextStyle": {
                        "range": t_rng,
                        "textStyle": {
                            "foregroundColor": note_color,
                        },
                        "fields": "foregroundColor",
                    }
                })
        elif kind == "meta":
            reqs.append({
                "updateParagraphStyle": {
                    "range": p_rng,
                    "paragraphStyle": {
                        "spaceAbove": {"magnitude": 0, "unit": "PT"},
                        "spaceBelow": {"magnitude": 3, "unit": "PT"},
                    },
                    "fields": "spaceAbove,spaceBelow",
                }
            })
            if rec["text_end"] > rec["start"]:
                reqs.append({
                    "updateTextStyle": {
                        "range": t_rng,
                        "textStyle": {
                            "fontSize": {"magnitude": 10, "unit": "PT"},
                            "foregroundColor": muted_color,
                        },
                        "fields": "fontSize,foregroundColor",
                    }
                })
        elif kind in ("p", "bullet", "q"):
            space_below = 2 if kind == "q" else 3
            reqs.append({
                "updateParagraphStyle": {
                    "range": p_rng,
                    "paragraphStyle": {
                        "spaceAbove": {"magnitude": 2 if kind == "q" else 0, "unit": "PT"},
                        "spaceBelow": {"magnitude": space_below, "unit": "PT"},
                    },
                    "fields": "spaceAbove,spaceBelow",
                }
            })

        # Inline run styles
        for run in rec["runs"]:
            if run["end"] <= run["start"]:
                continue
            style: dict = {}
            fields: list[str] = []
            if run["bold"]:
                style["bold"] = True
                fields.append("bold")
            if run["italic"]:
                style["italic"] = True
                fields.append("italic")
            if run["url"]:
                style["link"] = {"url": run["url"]}
                fields.append("link")
            if run["muted"]:
                style["foregroundColor"] = muted_color
                fields.append("foregroundColor")
            if fields:
                reqs.append({
                    "updateTextStyle": {
                        "range": {"startIndex": run["start"], "endIndex": run["end"], "tabId": tab_id},
                        "textStyle": style,
                        "fields": ",".join(fields),
                    }
                })

    return reqs


def render_expect(spec: dict) -> str:
    full_text, _ = build_document_model(spec)
    return full_text + "\n"


def render_preview(spec: dict) -> str:
    _, records = build_document_model(spec)
    html_parts = [
        "<!doctype html><html lang='nl'><head><meta charset='utf-8'>",
        f"<title>{html.escape(spec['title'])}</title>",
        "<style>",
        "body{font:15px/1.55 system-ui,sans-serif;max-width:48rem;margin:24px auto;padding:0 16px;color:#1b2328;background:#f7f9fa}",
        ".sheet{background:#fff;border:1px solid #d8dfe3;border-radius:8px;padding:24px 28px}",
        "h1{font-size:1.4rem;margin:0 0 8px}h2{font-size:1.1rem;margin:18px 0 6px;color:#0f6e78;border-bottom:1px solid #e5ecef;padding-bottom:3px}",
        "p{margin:3px 0}.meta{color:#5a6872;font-size:.92rem}.chunk{color:#5a6872;font-size:.86rem;margin:0 0 2px 14px}",
        ".note{color:#6a7a86;margin:0 0 10px 14px;min-height:1.2em;border-bottom:1px dashed #e1e8ec}.q{margin-top:8px}",
        "a{color:#0f6e78}",
        "</style></head><body><div class='sheet'>",
    ]
    for rec in records:
        kind = rec["kind"]
        runs_html = []
        raw_text = rec["text"]
        # Re-slice from original spec runs? Easier: rebuild from spec directly
        runs_html = None
        if kind == "h1":
            tag, cls = "h1", ""
        elif kind == "h2":
            tag, cls = "h2", ""
        else:
            tag, cls = "p", kind
        # Reconstruct inline formatting from rec['runs'] using UTF-16 slice helper
        u16 = raw_text.encode("utf-16-le")
        chunks = []
        for r in rec["runs"]:
            s_off = (r["start"] - rec["start"]) * 2
            e_off = (r["end"] - rec["start"]) * 2
            txt = html.escape(u16[s_off:e_off].decode("utf-16-le"))
            if r["bold"]:
                txt = f"<strong>{txt}</strong>"
            if r["italic"]:
                txt = f"<em>{txt}</em>"
            if r["url"]:
                txt = f"<a href='{html.escape(r['url'], quote=True)}'>{txt}</a>"
            chunks.append(txt)
        inner = "".join(chunks) or "&nbsp;"
        cls_attr = f" class='{cls}'" if cls else ""
        html_parts.append(f"<{tag}{cls_attr}>{inner}</{tag}>")
    html_parts.append("</div></body></html>")
    return "\n".join(html_parts)


def harvest_diff(expect_text: str, exported_text: str) -> list[str]:
    exp_lines = [ln.strip() for ln in expect_text.splitlines() if ln.strip()]
    got_lines = [ln.strip() for ln in exported_text.splitlines() if ln.strip()]
    exp_set = set(exp_lines)
    added = []
    for ln in got_lines:
        if ln not in exp_set:
            added.append(ln)
    return added


def run_selftest() -> None:
    sample = {
        "title": "Test (voorbereiding)",
        "parentTabId": "t.parent123",
        "index": 0,
        "blocks": [
            {"kind": "h1", "text": "Thema: test"},
            {"kind": "q", "runs": [{"text": "1. Vraag ", "bold": True}, {"text": "😀 "}, {"text": "link", "url": "https://example.com"}]},
            {"kind": "chunk", "text": "stuk A · stuk B"},
            {"kind": "note", "text": "→ "},
        ],
    }
    create = make_create_requests(sample)
    assert create[0]["addDocumentTab"]["tabProperties"]["parentTabId"] == "t.parent123"
    assert create[0]["addDocumentTab"]["tabProperties"]["index"] == 0
    full_text, records = build_document_model(sample)
    # Verify UTF-16 offset after non-BMP emoji 😀 (2 UTF-16 code units!)
    q_rec = records[1]
    link_run = q_rec["runs"][2]
    u16_full = full_text.encode("utf-16-le")
    s_b = (link_run["start"] - 1) * 2
    e_b = (link_run["end"] - 1) * 2
    assert u16_full[s_b:e_b].decode("utf-16-le") == "link", u16_full[s_b:e_b].decode("utf-16-le")
    fill = make_fill_requests(sample, "t.abc123")
    total_end = 1 + utf16_len(full_text) + 1  # terminal body newline
    for req in fill[1:]:
        body = next(iter(req.values()))
        rng = body["range"]
        assert rng["tabId"] == "t.abc123"
        assert 1 <= rng["startIndex"] < rng["endIndex"] <= total_end, (rng, total_end)
    added = harvest_diff("Line A\nLine B\n", "Line A\nLine B\n→ nieuwe noot\n")
    assert added == ["→ nieuwe noot"], added
    print("lesson_doc_tab.py selftest: OK")


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_c = sub.add_parser("create")
    p_c.add_argument("spec")
    p_c.add_argument("--out", required=True)

    p_f = sub.add_parser("fill")
    p_f.add_argument("spec")
    p_f.add_argument("--tab-id", required=True)
    p_f.add_argument("--out", required=True)

    p_e = sub.add_parser("expect")
    p_e.add_argument("spec")
    p_e.add_argument("--out", required=True)

    p_p = sub.add_parser("preview")
    p_p.add_argument("spec")
    p_p.add_argument("--out", required=True)

    p_h = sub.add_parser("harvest")
    p_h.add_argument("expect_file")
    p_h.add_argument("exported_file")

    sub.add_parser("selftest")

    args = ap.parse_args()
    if args.cmd == "selftest":
        run_selftest()
        return 0
    if args.cmd == "harvest":
        added = harvest_diff(
            Path(args.expect_file).read_text(encoding="utf-8"),
            Path(args.exported_file).read_text(encoding="utf-8"),
        )
        for ln in added:
            print(ln)
        return 0

    spec = json.loads(Path(args.spec).read_text(encoding="utf-8"))
    if args.cmd == "create":
        out = json.dumps(make_create_requests(spec), ensure_ascii=False, indent=2)
    elif args.cmd == "fill":
        out = json.dumps(make_fill_requests(spec, args.tab_id), ensure_ascii=False, indent=2)
    elif args.cmd == "expect":
        out = render_expect(spec)
    elif args.cmd == "preview":
        out = render_preview(spec)
    else:
        raise AssertionError(args.cmd)

    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(out, encoding="utf-8")
    print(f"Wrote {args.out} ({len(out)} chars)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
