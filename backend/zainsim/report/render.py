"""Render the study report as one self-contained, print-ready HTML page.

No external fonts, scripts or images: the page works offline, prints to A4
and saves to PDF from any browser's print dialog.
"""
from __future__ import annotations

import math
import re
import time
from html import escape

from ..config import VERSION

BAND = {"strong": "Strong", "developing": "Developing", "focus": "Focus area", "none": "Not enough data"}


def e(v) -> str:
    return escape("" if v is None else str(v))


def rich(text: str | None) -> str:
    """Escape, then turn `code` spans into <code>."""
    return re.sub(r"`([^`]+)`", r"<code>\1</code>", e(text))


def pct(v, d=1) -> str:
    return "n/a" if v is None else f"{v:.{d}f}%"


def dur(s) -> str:
    if s is None:
        return "n/a"
    s = int(round(s))
    if s < 60:
        return f"{s} s"
    h, m = divmod(round(s / 60), 60)
    return (f"{h} h {m} min" if m else f"{h} h") if h else f"{m} min"


def when(t) -> str:
    return time.strftime("%d %B %Y, %H:%M", time.localtime(t)) if t else ""


def ring(v: float | None, ok: bool, size=148) -> str:
    r, c = 58, 2 * math.pi * 58
    frac = max(0.0, min(1.0, (v or 0) / 100))
    col = "var(--ok)" if ok else "var(--accent)"
    return (f'<svg class="ring" viewBox="0 0 140 140" width="{size}" height="{size}" role="img" aria-label="Technical score {pct(v)}">'
            f'<circle cx="70" cy="70" r="{r}" fill="none" stroke="var(--track)" stroke-width="11"/>'
            f'<circle cx="70" cy="70" r="{r}" fill="none" stroke="{col}" stroke-width="11" stroke-linecap="round" '
            f'stroke-dasharray="{c * frac:.2f} {c:.2f}" transform="rotate(-90 70 70)"/>'
            f'<text x="70" y="70" text-anchor="middle" class="ring-v">{"n/a" if v is None else f"{v:.1f}"}<tspan class="ring-u">{"" if v is None else "%"}</tspan></text>'
            f'<text x="70" y="92" text-anchor="middle" class="ring-l">TECHNICAL</text></svg>')


def bar(v: float | None, target: float | None = None, tone: str = "") -> str:
    w = 0 if v is None else max(0.0, min(100.0, v))
    t = f'<span class="bar-t" style="left:{target}%"></span>' if target is not None else ""
    return f'<span class="bar {tone}"><span class="bar-f" style="width:{w:.1f}%"></span>{t}</span>'


def tile(label, value, sub="") -> str:
    return f'<div class="tile"><div class="tile-l">{e(label)}</div><div class="tile-v">{e(value)}</div>{f"<div class=tile-s>{e(sub)}</div>" if sub else ""}</div>'


# ------------------------------------------------------------------ sections
def header(d: dict) -> str:
    a = d["attempt"]
    mode = "Exam Mode" if a["mode"] == "exam" else "Try Mode"
    kind = "Targeted retest" if a["kind"] == "retest" else "Full assessment"
    meta = [("Candidate", d["candidate"]), ("Assessment", f'{a["title"]} · {kind}'), ("Mode", mode + (", forward only" if a.get("nav_policy") == "forward" else "")),
            ("Completed", when(a["submitted_at"]) + (" (time expired)" if a["status"] == "expired" else "")), ("Report ID", d["report_id"])]
    return f'''<header class="hd">
  <div class="brand"><svg width="30" height="30" viewBox="0 0 32 32" aria-hidden="true"><rect width="32" height="32" rx="8" fill="var(--ink)"/><path d="M9 10h14l-14 12h14" stroke="#fff" stroke-width="2.6" fill="none" stroke-linecap="round" stroke-linejoin="round"/></svg>
    <div><div class="brand-n">ZainSim</div><div class="brand-s">CCNA 200-301 Assessment</div></div></div>
  <div class="hd-t"><div class="eyebrow">Study Report</div><h1>{e(a["title"])} performance report</h1></div>
</header>
<dl class="meta">{"".join(f"<div><dt>{e(k)}</dt><dd>{e(v)}</dd></div>" for k, v in meta)}</dl>'''


def summary(d: dict) -> str:
    s, b = d["summary"], d["benchmark"] or {}
    passed = bool(b.get("passed"))
    verdict = ("Meets readiness standard", "ok") if passed else ("Below readiness standard", "warn")
    met = sum(c["status"] == "pass" for c in b.get("criteria", []))
    tot = len(b.get("criteria", []))
    limit = f'of {dur(s["limit_seconds"])} allowed' if s.get("limit_seconds") and d["attempt"]["mode"] == "exam" else "untimed practice"
    tiles = [tile("Practical score", pct(s["practical"]), "Config, troubleshooting, labs"),
             tile("Fully correct", f'{s["fully_correct"]} / {s["n"]}', f'{s["answered"]} answered'),
             tile("Hard questions", pct(s["hard_accuracy"]), "Accuracy on hard items"),
             tile("Completion", pct(s["completion"]), "Items with a complete answer"),
             tile("Time taken", dur(s["elapsed_seconds"]), limit),
             tile("Active time", dur(s["active_seconds"]), "Time spent working on items")]
    return f'''<section class="sum">
  <div class="sum-score">{ring(s["technical"], passed)}
    <div class="verdict {verdict[1]}"><span class="dot"></span>{verdict[0]}</div>
    <div class="sum-note">{met} of {tot} benchmark criteria met</div></div>
  <div class="tiles">{"".join(tiles)}</div>
</section>'''


def benchmark(d: dict) -> str:
    b = d["benchmark"]
    if not b:
        return ""
    rows = []
    for c in b["criteria"]:
        st = {"pass": ("Met", "ok"), "fail": ("Not met", "bad")}.get(c["status"], ("Insufficient evidence", "mute"))
        note = c.get("note") or ""
        if c.get("failing"):
            note += f' Below target: {", ".join(c["failing"])}.'
        rows.append(f'<tr><td><div class="cr-n">{e(c["name"])}</div>{f"<div class=small>{e(note)}</div>" if note.strip() else ""}</td>'
                    f'<td class="cr-bar">{bar(c["value"], c["target"], st[1])}</td><td class="num">{pct(c["value"])}</td><td class="num mute">{c["target"]}%</td>'
                    f'<td><span class="pill {st[1]}">{st[0]}</span></td></tr>')
    return f'''<section class="card"><h2>Readiness benchmark</h2>
<table class="tbl cr"><thead><tr><th>Criterion</th><th></th><th class="num">Result</th><th class="num">Target</th><th>Status</th></tr></thead><tbody>{"".join(rows)}</tbody></table>
<p class="small mute">{e(b.get("disclaimer"))}</p></section>'''


def breakdown(d: dict) -> str:
    cats = "".join(f'<div class="row"><div class="row-n">{e(c["name"])} <span class="mute">({c["n"]})</span></div>{bar(c["score"], None, "acc")}<div class="num">{pct(c["score"])}</div></div>' for c in d["categories"])
    types = "".join(f'<tr><td>{e(t["name"])}</td><td class="num">{t["n"]}</td><td class="num">{t["correct"]}</td><td class="num">{pct(t["score"])}</td></tr>' for t in d["by_type"])
    return f'''<div class="grid2">
<section class="card"><h2>Score by category</h2><div class="rows">{cats}</div><p class="small mute">The technical score weights these categories: knowledge 45%, configuration 15%, troubleshooting 20%, labs 20%, each adjusted for difficulty.</p></section>
<section class="card"><h2>Score by question type</h2><table class="tbl"><thead><tr><th>Type</th><th class="num">Items</th><th class="num">Correct</th><th class="num">Score</th></tr></thead><tbody>{types}</tbody></table></section>
</div>'''


def domains(d: dict) -> str:
    rows = "".join(f'<div class="row"><div class="row-n">{e(x["name"])} <span class="mute">({x["n"]})</span></div>{bar(x["mastery"], 75, x["band"])}<div class="num">{pct(x["mastery"], 0)}</div></div>' for x in d["domains"])
    return f'''<section class="card"><h2>Mastery by domain</h2><div class="rows">{rows}</div>
<p class="small mute legend"><span class="lg strong"></span>Strong (85% and above) <span class="lg developing"></span>Developing (60-84%) <span class="lg focus"></span>Focus area (below 60%) <span class="lg-t"></span>Domain target 75%. Difficulty-adjusted, this attempt only.</p></section>'''


def skills(d: dict) -> str:
    body = []
    for x in d["domains"]:
        if not x["skills"]:
            continue
        body.append(f'<tr class="grp"><td colspan="5">{e(x["name"])}</td></tr>')
        for s in x["skills"]:
            body.append(f'<tr><td>{e(s["name"])}</td><td class="num">{s["n"]}</td><td class="cr-bar">{bar(None if s["adjusted"] is None else 100 * s["adjusted"], None, s["band"])}</td>'
                        f'<td class="num">{pct(None if s["adjusted"] is None else 100 * s["adjusted"], 0)}</td><td><span class="pill {s["band"]}">{BAND[s["band"]]}</span></td></tr>')
    return f'''<section class="card brk"><h2>Skill-by-skill breakdown</h2>
<table class="tbl sk"><thead><tr><th>Skill</th><th class="num">Items</th><th></th><th class="num">Score</th><th>Status</th></tr></thead><tbody>{"".join(body)}</tbody></table>
<p class="small mute">Score is difficulty-adjusted for this attempt. A skill needs at least three independent observations across attempts before ZainSim labels it mastered; see the Skills page for the long-term view.</p></section>'''


def plan(d: dict) -> str:
    if not d["focus"] and not d["strengths"]:
        return ""
    items = []
    for i, s in enumerate(d["focus"], 1):
        why = s["inferred"][0] if s["inferred"] else f'{s["n"]} item{"s" if s["n"] != 1 else ""} at {pct(100 * s["adjusted"], 0)} in this attempt.'
        items.append(f'<li><span class="step">{i}</span><div><div class="pl-n">{e(s["name"])} <span class="mute">· {e(s["domain_name"])}</span></div>'
                     f'<div class="small">{e(why)}</div><div class="small pl-a">Study Jeremy\'s IT Lab notes, pages {e(s["pages"])}.</div></div></li>')
    strong = ", ".join(e(s["name"]) for s in d["strengths"]) or "None yet in this attempt."
    first = f'<ol class="steps">{"".join(items)}</ol>' if items else '<p class="small">Every skill seen in this attempt is at or above 85%.</p>'
    return f'''<section class="card pl"><h2>Personal study plan</h2><h3>Work on these first</h3>{first}
<div class="grid2 pl-b"><div><h3>Your strengths</h3><p class="small">{strong}</p></div><div><h3>Suggested next step</h3><p class="small">{e(next_step(d))}</p></div></div></section>'''


def next_step(d: dict) -> str:
    s = d["summary"]
    if d["benchmark"] and d["benchmark"].get("passed"):
        return "Take a different trial in Exam Mode to confirm the result on unseen questions."
    if d["focus"]:
        return f'Review the pages above, then start a targeted retest of the {min(6, len(d["focus"]))} weakest skills from the results page.'
    if (s["completion"] or 0) < 95:
        return "Aim to answer every item: unanswered items score zero."
    return "Take another trial in Exam Mode."


# ------------------------------------------------------------------ missed questions
def answer_html(m: dict) -> str:
    a = m["answer"]
    k = a["kind"]
    if k == "options":
        lis = []
        for o in a["options"]:
            cls = "right" if o["right"] else "wrong" if o["mine"] else ""
            tag = ("<span class=tag>Correct answer</span>" if o["right"] else "") + ("<span class='tag you'>Your answer</span>" if o["mine"] else "")
            lis.append(f'<li class="{cls}"><span class="opt">{o["label"]}</span><span>{e(o["text"])}</span>{tag}</li>')
        return f'<ul class="opts">{"".join(lis)}</ul>' + ("" if a["answered"] else '<p class="small mute">No answer was given.</p>')
    if k == "order":
        mine = a["mine"]
        rows = "".join(f'<tr><td class="num">{i + 1}</td><td>{e(r)}</td><td class="{"ok" if i < len(mine) and mine[i] == r else "bad"}">{e(mine[i]) if i < len(mine) else "—"}</td></tr>' for i, r in enumerate(a["right"]))
        return f'<table class="tbl ans"><thead><tr><th class="num">#</th><th>Correct order</th><th>Your order</th></tr></thead><tbody>{rows}</tbody></table>'
    if k in ("pairs", "blanks"):
        head = ("Item", "Correct match", "Your match") if k == "pairs" else ("Blank", "Correct value", "Your value")
        rows = "".join(f'<tr><td>{e(r["item"])}</td><td>{e(r["right"])}</td><td class="{"ok" if r["ok"] else "bad"}">{e(r["mine"]) if r["mine"] else "—"}</td></tr>' for r in a["rows"])
        tpl = ""
        if k == "blanks" and a.get("template"):
            filled = e(a["template"])
            for r in a["rows"]:
                filled = filled.replace("{{" + e(r["item"]) + "}}", f'<b>{e(r["right"])}</b>')
            tpl = f'<pre class="cli">{filled}</pre>'
        return tpl + f'<table class="tbl ans"><thead><tr>{"".join(f"<th>{h}</th>" for h in head)}</tr></thead><tbody>{rows}</tbody></table>'
    out = []
    if a.get("cause"):
        c = a["cause"]
        out.append(f'<div class="kv"><div><span class="mute">Root cause:</span> {e(c["right"])}</div><div class="{"ok" if c["ok"] else "bad"}"><span class="mute">You chose:</span> {e(c["mine"]) if c["mine"] else "no cause"}</div></div>')
    if m["checks"]:
        lis = "".join(f'<li class="{"ok" if c["passed"] else "bad"}"><span class="ck">{"✓" if c["passed"] else "✗"}</span>{e(c["desc"])}</li>' for c in m["checks"])
        out.append(f'<div class="sub">Graded checks</div><ul class="checks">{lis}</ul>')
    if a.get("doc"):
        rows = "".join(f'<tr><td>{e(r["item"])}</td><td>{e(r["right"])}</td><td class="{"ok" if r["ok"] else "bad"}">{e(r["mine"]) if r["mine"] else "—"}</td></tr>' for r in a["doc"])
        out.append(f'<table class="tbl ans"><thead><tr><th>Documentation</th><th>Expected</th><th>Yours</th></tr></thead><tbody>{rows}</tbody></table>')
    if m.get("reference"):
        blocks = "".join(f'<div class="ref"><div class="ref-d">{e(dev)}</div><pre class="cli">{e(chr(10).join(lines))}</pre></div>' for dev, lines in m["reference"])
        out.append(f'<div class="sub">One working solution</div><div class="refs">{blocks}</div>')
    return "".join(out)


def missed(d: dict) -> str:
    if not d["missed_n"]:
        return '<section class="card"><h2>Missed questions</h2><p>Every question in this attempt was answered fully correctly.</p></section>'
    if not d["missed"]:
        return ""
    cards = []
    for m in d["missed"]:
        score = "Not answered" if not m["answered"] else f'{round(100 * m["score"])}% partial' if m["score"] > 0 else "0%"
        tone = "mute" if not m["answered"] else "warn" if m["score"] > 0 else "bad"
        ex = "".join(f'<div class="exh"><div class="sub">{e(x.get("title") or "Exhibit")}</div><pre class="cli">{e(x.get("text", ""))}</pre></div>' for x in m["exhibits"] if x.get("kind") == "cli" and x.get("text"))
        errs = "".join(f'<p class="small mis"><b>Likely misconception:</b> {e(x)}.</p>' for x in m["errors"])
        cards.append(f'''<article class="mq">
  <div class="mq-h"><span class="qn">Q{m["pos"]}</span><span>{e(m["type_name"])}</span><span class="dotsep"></span><span class="cap">{e(m["difficulty"])}</span><span class="dotsep"></span><span>{e(", ".join(m["skills"]))}</span><span class="pill {tone} mq-s">{score}</span></div>
  <p class="stem">{rich(m["stem"])}</p>{ex}
  {answer_html(m)}{errs}
  <div class="why"><div class="why-h">Explanation</div><p>{rich(m["explanation"])}</p><div class="why-r">Reference: Jeremy's IT Lab CCNA notes, p. {e(m["pages"])} · {e(m["domain"])}</div></div>
</article>''')
    extra = f' {d["partial_n"]} earned partial credit.' if d["partial_n"] else ""
    return f'''<section class="missed brk"><h2 class="sec">Missed questions <span class="mute">({d["missed_n"]})</span></h2>
<p class="small mute">Every item that was not fully correct, with the correct answer, the explanation and where to study it.{extra}</p>{"".join(cards)}</section>'''


def footer(d: dict) -> str:
    return f'''<footer class="ft"><div>Generated {e(when(d["generated_at"]))} by ZainSim {e(VERSION)}, scoring version {e(d["scoring_version"])}. Report ID {e(d["report_id"])}.</div>
<div>The readiness benchmark is an internal ZainSim standard, not a Cisco passing score. Labs run in the ZainSim simulator, not on real Cisco IOS. Study source: Jeremy's IT Lab CCNA 200-301 notes.</div></footer>'''


CSS = """
:root{--ink:#0f172a;--ink2:#334155;--mute:#64748b;--line:#e2e8f0;--soft:#f8fafc;--track:#e8edf3;--accent:#2563eb;--ok:#059669;--okbg:#ecfdf5;--warn:#b45309;--warnbg:#fffbeb;--bad:#dc2626;--badbg:#fef2f2;--dev:#d97706}
*{box-sizing:border-box}html{-webkit-print-color-adjust:exact;print-color-adjust:exact}
body{margin:0;background:#eef1f5;color:var(--ink);font:13px/1.5 -apple-system,BlinkMacSystemFont,"Inter","Segoe UI",Roboto,Helvetica,Arial,sans-serif;font-feature-settings:"tnum" 0}
.bar-top{position:sticky;top:0;z-index:5;display:flex;align-items:center;justify-content:space-between;gap:12px;padding:10px 20px;background:rgba(255,255,255,.85);backdrop-filter:saturate(1.6) blur(14px);-webkit-backdrop-filter:saturate(1.6) blur(14px);border-bottom:1px solid var(--line)}
.bar-top .t{font-weight:600}.bar-top .acts{display:flex;gap:8px;flex-wrap:wrap}
.btn{appearance:none;border:1px solid var(--line);background:#fff;color:var(--ink);border-radius:9px;height:36px;padding:0 14px;font:inherit;font-weight:500;cursor:pointer;text-decoration:none;display:inline-flex;align-items:center;gap:6px}
.btn:hover{background:var(--soft)}.btn.pri{background:var(--ink);border-color:var(--ink);color:#fff}.btn.pri:hover{background:#1e293b}
.btn:focus-visible{outline:2px solid var(--accent);outline-offset:2px}
.page{max-width:210mm;margin:24px auto 48px;background:#fff;padding:16mm 15mm;border-radius:6px;box-shadow:0 1px 3px rgba(15,23,42,.08),0 12px 40px rgba(15,23,42,.08)}
h1{font-size:22px;line-height:1.2;margin:2px 0 0;letter-spacing:-.01em}h2{font-size:14px;margin:0 0 12px;letter-spacing:-.005em}h2.sec{font-size:17px;margin:0 0 4px}h3{font-size:12px;margin:0 0 6px;color:var(--ink2);text-transform:uppercase;letter-spacing:.06em}
.hd{display:flex;align-items:flex-end;justify-content:space-between;gap:16px;padding-bottom:14px;border-bottom:2px solid var(--ink)}
.brand{display:flex;align-items:center;gap:10px}.brand-n{font-weight:700;font-size:15px;letter-spacing:-.01em}.brand-s{font-size:11px;color:var(--mute)}
.hd-t{text-align:right}.eyebrow{font-size:11px;font-weight:600;letter-spacing:.14em;text-transform:uppercase;color:var(--accent)}
.meta{display:grid;grid-template-columns:repeat(5,auto);gap:10px 22px;margin:14px 0 18px;padding:0}.meta div{min-width:0}.meta dt{font-size:10.5px;color:var(--mute);text-transform:uppercase;letter-spacing:.06em}.meta dd{margin:2px 0 0;font-weight:500;overflow-wrap:anywhere}
.sum{display:grid;grid-template-columns:200px 1fr;gap:20px;align-items:center;padding:18px;border:1px solid var(--line);border-radius:12px;background:linear-gradient(180deg,#fbfcfe,#f5f7fb);margin-bottom:16px;break-inside:avoid}
.sum-score{display:flex;flex-direction:column;align-items:center;gap:8px;text-align:center}
.ring-v{font-size:30px;font-weight:700;fill:var(--ink);letter-spacing:-.02em}.ring-u{font-size:15px;fill:var(--mute)}.ring-l{font-size:9px;letter-spacing:.16em;fill:var(--mute);font-weight:600}
.verdict{white-space:nowrap;display:inline-flex;align-items:center;gap:6px;font-weight:600;font-size:12px;padding:4px 10px;border-radius:999px}.verdict .dot{width:7px;height:7px;border-radius:50%;background:currentColor}
.verdict.ok{color:var(--ok);background:var(--okbg)}.verdict.warn{color:var(--warn);background:var(--warnbg)}.sum-note{font-size:11.5px;color:var(--mute)}
.tiles{display:grid;grid-template-columns:repeat(3,1fr);gap:10px}.tile{background:#fff;border:1px solid var(--line);border-radius:10px;padding:10px 12px}
.tile-l{font-size:10.5px;color:var(--mute);text-transform:uppercase;letter-spacing:.06em}.tile-v{font-size:19px;font-weight:650;margin-top:2px;letter-spacing:-.01em;font-variant-numeric:tabular-nums}.tile-s{font-size:11px;color:var(--mute)}
.card{border:1px solid var(--line);border-radius:12px;padding:14px 16px;margin-bottom:14px;break-inside:avoid}
.grid2{display:grid;grid-template-columns:1fr 1fr;gap:14px}.grid2>.card{margin-bottom:14px}
.tbl{width:100%;border-collapse:collapse}.tbl th{font-size:10.5px;font-weight:600;color:var(--mute);text-transform:uppercase;letter-spacing:.05em;text-align:left;padding:4px 8px 6px 0;border-bottom:1px solid var(--line)}
.tbl td{padding:6px 8px 6px 0;border-bottom:1px solid #f1f5f9;vertical-align:middle}.tbl tr:last-child td{border-bottom:0}.num{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}
.cr-bar{width:34%}.cr-n{font-weight:500}.cr td{vertical-align:top}.cr .cr-bar,.cr .num{padding-top:9px}
.tbl.sk tr{break-inside:avoid}.tbl.sk td{padding-top:4px;padding-bottom:4px}.tbl.sk .grp td{font-weight:600;font-size:11px;text-transform:uppercase;letter-spacing:.06em;color:var(--ink2);padding-top:12px;border-bottom:1px solid var(--line)}
.bar{position:relative;display:block;height:8px;border-radius:99px;background:var(--track);overflow:visible}.bar-f{display:block;height:100%;border-radius:99px;background:var(--accent)}
.bar.ok .bar-f,.bar.strong .bar-f{background:var(--ok)}.bar.bad .bar-f,.bar.focus .bar-f{background:var(--bad)}.bar.developing .bar-f{background:var(--dev)}.bar.mute .bar-f{background:#94a3b8}.bar.acc .bar-f{background:var(--accent)}
.bar-t{position:absolute;top:-3px;bottom:-3px;width:2px;margin-left:-1px;background:var(--ink);border-radius:1px}
.rows{display:flex;flex-direction:column;gap:9px}.row{display:grid;grid-template-columns:minmax(130px,38%) 1fr 54px;gap:12px;align-items:center}.row-n{font-size:12.5px}
.pill{display:inline-block;font-size:10.5px;font-weight:600;padding:2px 8px;border-radius:999px;white-space:nowrap;background:var(--soft);color:var(--ink2)}
.pill.ok,.pill.strong{background:var(--okbg);color:var(--ok)}.pill.bad,.pill.focus{background:var(--badbg);color:var(--bad)}.pill.warn,.pill.developing{background:var(--warnbg);color:var(--warn)}.pill.mute,.pill.none{background:#f1f5f9;color:var(--mute)}
.small{font-size:11.5px;color:var(--ink2);margin:6px 0 0}.mute{color:var(--mute)}.cap{text-transform:capitalize}
.legend{display:flex;flex-wrap:wrap;align-items:center;gap:4px 6px}.lg{display:inline-block;width:10px;height:10px;border-radius:3px;margin-left:6px}.lg.strong{background:var(--ok)}.lg.developing{background:var(--dev)}.lg.focus{background:var(--bad)}.lg-t{display:inline-block;width:2px;height:12px;background:var(--ink);margin-left:6px}
.steps{list-style:none;margin:0;padding:0;display:grid;grid-template-columns:1fr 1fr;gap:10px 18px}.steps li{display:flex;gap:10px;break-inside:avoid}
.step{flex:none;width:22px;height:22px;border-radius:50%;background:var(--ink);color:#fff;display:grid;place-items:center;font-size:11px;font-weight:600}.pl-n{font-weight:600}.pl-a{color:var(--accent)}.pl-b{margin-top:14px;padding-top:12px;border-top:1px solid var(--line)}.pl-b p{margin-top:0}
.brk{break-before:page}.missed{margin-top:6px}
.mq{border:1px solid var(--line);border-radius:12px;padding:12px 14px;margin-top:12px;break-inside:avoid}
.mq-h{display:flex;flex-wrap:wrap;align-items:center;gap:6px 8px;font-size:11.5px;color:var(--ink2)}.qn{font-weight:700;color:var(--ink);font-size:12.5px}.dotsep{width:3px;height:3px;border-radius:50%;background:#cbd5e1}.mq-s{margin-left:auto}
.stem{margin:8px 0 10px;font-weight:500;font-size:13px}
.opts{list-style:none;margin:0;padding:0;display:flex;flex-direction:column;gap:5px}.opts li{display:flex;align-items:flex-start;gap:8px;padding:6px 8px;border-radius:8px;border:1px solid #f1f5f9}
.opts li.right{background:var(--okbg);border-color:#a7f3d0}.opts li.wrong{background:var(--badbg);border-color:#fecaca}
.opt{flex:none;width:20px;height:20px;border-radius:6px;background:#fff;border:1px solid var(--line);display:grid;place-items:center;font-size:10.5px;font-weight:700}
.opts li>span:nth-child(2){flex:1}.tag{flex:none;font-size:10px;font-weight:600;color:var(--ok);text-transform:uppercase;letter-spacing:.04em;margin-left:6px;padding-top:2px}.tag.you{color:var(--bad)}.opts li.right .tag.you{color:var(--ok)}
.tbl.ans{margin-top:4px}.tbl.ans td.ok,.ok{color:var(--ok)}.tbl.ans td.bad,.bad{color:var(--bad)}
.kv{display:flex;flex-direction:column;gap:2px;margin-bottom:6px}
.sub{font-size:10.5px;font-weight:600;color:var(--mute);text-transform:uppercase;letter-spacing:.06em;margin:10px 0 4px}
.checks{list-style:none;margin:0;padding:0;display:grid;grid-template-columns:1fr 1fr;gap:3px 14px}.checks li{display:flex;gap:6px;font-size:12px}.ck{font-weight:700;width:12px}
.refs{display:grid;grid-template-columns:repeat(auto-fill,minmax(260px,1fr));gap:8px}.ref-d{font-size:11px;font-weight:600;margin-bottom:2px}
pre.cli,code{font-family:ui-monospace,"SF Mono","JetBrains Mono",Menlo,Consolas,monospace}
pre.cli{margin:0;background:#0f172a;color:#e2e8f0;font-size:10.5px;line-height:1.45;padding:8px 10px;border-radius:8px;white-space:pre-wrap;word-break:break-word}
pre.cli b{color:#86efac;font-weight:600}.exh{margin-bottom:10px}
code{font-size:.92em;background:#f1f5f9;padding:1px 4px;border-radius:4px}
.mis{color:var(--warn)}
.why{margin-top:10px;padding:9px 12px;border-left:3px solid var(--accent);background:#f5f8ff;border-radius:0 8px 8px 0}.why-h{font-size:10.5px;font-weight:700;letter-spacing:.06em;text-transform:uppercase;color:var(--accent)}.why p{margin:2px 0 4px}.why-r{font-size:11px;color:var(--mute)}
.ft{margin-top:22px;padding-top:10px;border-top:1px solid var(--line);font-size:10.5px;color:var(--mute);display:flex;flex-direction:column;gap:3px}
@media (max-width:760px){.page{margin:0;border-radius:0;padding:20px 16px}.sum,.grid2{grid-template-columns:1fr}.tiles{grid-template-columns:1fr 1fr}.meta{grid-template-columns:1fr 1fr}.hd{flex-direction:column;align-items:flex-start}.hd-t{text-align:left}.checks,.steps{grid-template-columns:1fr}.row{grid-template-columns:1fr 1fr 48px}}
@page{size:A4;margin:12mm 12mm 14mm}
@media print{body{background:#fff}.bar-top{display:none}.page{margin:0;max-width:none;padding:0;box-shadow:none;border-radius:0}.card,.mq,.sum{box-shadow:none}a{color:inherit;text-decoration:none}}
"""

JS = """
document.getElementById('pdf').addEventListener('click',function(){window.print()});
if(new URLSearchParams(location.search).get('print')==='1'){window.addEventListener('load',function(){setTimeout(function(){window.print()},350)})}
"""


def render(d: dict) -> str:
    a = d["attempt"]
    page_css = (f'@page{{@bottom-left{{content:"ZainSim study report · {d["report_id"]}";font:9px -apple-system,Helvetica,Arial,sans-serif;color:#64748b}}'
                f'@bottom-right{{content:"Page " counter(page) " of " counter(pages);font:9px -apple-system,Helvetica,Arial,sans-serif;color:#64748b}}}}')
    title = f'ZainSim study report - {a["title"]} - {time.strftime("%Y-%m-%d", time.localtime(a["submitted_at"]))}'
    return f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(title)}</title><style>{CSS}{page_css}</style></head><body>
<div class="bar-top"><div class="t">Study report · {e(a["title"])}</div><div class="acts"><a class="btn" href="/results/{a["id"]}">Back to results</a><button class="btn pri" id="pdf" type="button">Save as PDF</button></div></div>
<main class="page">
{header(d)}{summary(d)}{benchmark(d)}{breakdown(d)}{domains(d)}{plan(d)}{skills(d)}{missed(d)}{footer(d)}
</main><script>{JS}</script></body></html>'''
