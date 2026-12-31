"""Stitch map data file for diagrams/_shared/build_skillmap.py."""
import html, json, re
from data import *
import gen
from pathlib import Path

e = html.escape
commands = {c[0]: c for c in C}
CMDS = "|".join(sorted(commands, key=len, reverse=True))

def chipify(t):
    return re.sub(r"\b(" + CMDS + r")\b", r"[[\1]]", t) if t not in ("Done. Ship it",) else t

def step(cid, t):
    h = HOWH.get(cid)
    if h and h in t:
        t = t.replace(h, "==" + h + "==", 1)
    elif len(t.split(" ")[0]) > 3:
        t = "**" + t.split(" ")[0] + "**" + t[len(t.split(" ")[0]):]
    return t

def name(cid):
    return commands[cid][1]

MODELS = {}
for cid, c in commands.items():
    B = [
        {"label": "When to use it", "key": "when", "type": "when", "v": WHENL[cid]},
        {"label": "What it is", "key": "is", "type": "p", "v": ONE[cid]},
        {"label": "How it works", "key": "how", "type": "ol", "v": [step(cid, t) for t in HOW[cid]]},
    ]
    sit, typ, steps, get = EX2[cid]
    B.append({"label": "Example", "key": "ex", "type": "example", "note": "Example. A realistic prompt for this Stitch skill.",
              "v": [["Situation", sit], ["You type", typ, "code"], ["What happens", steps], ["You get", get]]})
    if cid == "router":
        B.append({"label": "How it picks", "key": "picks", "type": "flows", "v": ROUTE_PICKS})
        B.append({"label": "Or just say it in words", "key": "picks", "type": "flows", "v": ROUTE_WORDS})
    else:
        B.append({"label": "Behind the scenes", "key": "bts", "type": "flows", "v": FLOWS[cid]})
    if cid in CALLS:
        B.append({"label": "Calls these", "key": "calls", "type": "flows", "v": [[name(cid), ["@" + k for k, _ in CALLS[cid]]]]})
    B.append({"label": "What you get", "key": "get", "type": "p", "v": GET[cid]})
    if NEXT[cid]:
        B.append({"label": "Next", "key": "next", "type": "p", "v": chipify(NEXT[cid])})
    pack_tag = "Official Stitch Plugin" if PACK[cid] == "official" else "stitch-skills bundle"
    stage_tag = "router" if cid == "router" else dict((g[0], g[1]) for g in GROUPS)[c[2]].split(" · ")[0]
    MODELS[cid] = {
        "title": name(cid),
        "accent": "g-rt" if cid == "router" else "g-" + c[2],
        "tags": [[TRIG[cid], 1], [stage_tag], [pack_tag]],
        "blocks": B,
    }

for group, title, subtitle, ids in STAGES:
    x = STAGEX[group]
    sit, typ, steps, get = STAGE_EX2[group]
    MODELS["stage_" + group] = {
        "title": title,
        "accent": "g-" + group,
        "tags": [["STAGE · GROUP", 1]],
        "blocks": [
            {"label": "What this stage is for", "key": "grp", "type": "p", "v": x["for"]},
            {"label": "Not a command", "key": "warn", "type": "note", "v": '**You cannot run "' + title + '".** It is a **group label**. You run the **skills inside it**.'},
            {"label": "When X → pick Y", "key": "when", "type": "when", "v": STAGE_WHEN[group]},
            {"label": "How to pick", "key": "picks", "type": "p", "v": x["run"]},
            {"label": "Example", "key": "ex", "type": "example", "note": "Example. A realistic Stitch workflow.", "v": [["Situation", sit], ["You type", typ, "code"], ["What happens", steps], ["You get", get]]},
        ],
    }

COLORS = "".join(f".g-{g[0]}{{--c:var(--{g[0]})}}" for g in GROUPS) + ".g-rt{--c:var(--rt)}"
LIGHT = "--found:#ea580c;--imp:#c2410c;--des:#0891b2;--ref:#e11d48;--bld:#059669;--rt:#7c3aed;--util:#d97706;"
DARK = "--found:#fbbf24;--imp:#fb923c;--des:#22d3ee;--ref:#fb7185;--bld:#34d399;--rt:#a78bfa;--util:#a78bfa;"
PAGECSS = (
    ":root{" + LIGHT + "}\n@media (prefers-color-scheme:dark){:root:not([data-theme=\"light\"]){" + DARK + "}}\n:root[data-theme=\"dark\"]{" + DARK + "}\n" + COLORS + "\n"
    + r'''
svg.map text{font-family:inherit;fill:var(--fg)}
.r rect{fill:none;stroke:var(--c);stroke-opacity:.55;stroke-dasharray:5 5}
.r text{font-size:12px;font-weight:700;fill:var(--c);text-transform:uppercase;letter-spacing:.04em}
.n{cursor:pointer;outline:none}
.n rect{fill:color-mix(in srgb,var(--c) 13%,var(--card));stroke:var(--c);stroke-width:1.5}
.n.stage rect{fill:color-mix(in srgb,var(--c) 24%,var(--card));stroke-width:2}
.n:hover rect,.n:focus-visible rect{stroke-width:3} .n.sel rect{stroke-width:3.5;fill:color-mix(in srgb,var(--c) 30%,var(--card))}
.t1{font:600 13px ui-monospace,Menlo,monospace} .t1.long{font:600 10.8px ui-monospace,Menlo,monospace} .t2{font-size:10.5px;fill:var(--muted)!important}
.arrow{stroke:var(--muted);stroke-width:1.6;fill:none} .ahead{fill:var(--muted)}
.stagehead{cursor:pointer;outline:none} .stagehead .s1{font-size:9.5px;letter-spacing:.08em;font-weight:700;fill:var(--muted)!important}
.stagehead .s2{font-size:17px;font-weight:800;fill:var(--c)!important} .stagehead .s3{font-size:11px;fill:var(--muted)!important;font-weight:400}
.stagehead .bar{fill:var(--c);opacity:.8} .stagehead:hover .s2,.stagehead:focus-visible .s2,.stagehead.sel .s2{text-decoration:underline}
.router{cursor:pointer;outline:none} .router rect{fill:color-mix(in srgb,var(--rt) 18%,var(--card));stroke:var(--rt);stroke-width:3} .router .s1{font-size:10px;letter-spacing:.1em;font-weight:800;fill:var(--rt)!important}
.router:hover rect,.router:focus-visible rect,.router.sel rect{stroke-width:4.5} .bus{stroke:var(--rt);stroke-width:1.6;fill:none;stroke-dasharray:4 3;opacity:.8}
'''
)

def build():
    base = Path(__file__).parent
    paths = json.loads((base / "paths.json").read_text())
    words = {cid: " ".join([commands[cid][1], TRIG[cid], ONE[cid], DEF[cid], PACK[cid]]) for cid in commands}
    search = {cid: words[cid] for cid in commands}
    for group, title, subtitle, ids in STAGES:
        search["stage_" + group] = title + " " + subtitle + " " + " ".join(ids)
    filt = {cid: [PACK[cid]] for cid in commands}
    js = (
        "var MODELS=" + json.dumps(MODELS)
        + ";var NAMES=" + json.dumps({k: name(k) for k in commands})
        + ";SMPAGE={model:function(id){return MODELS[id]},label:function(id){return NAMES[id]||id}};"
        + "window.SMDATA={search:" + json.dumps(search) + ",filt:" + json.dumps(filt) + "};"
    )
    order = [
        ("1", "Foundation", "enhance-prompt · design-md · site-md", "g-found"),
        ("2", "Import", "code-to-design · extract-static-html", "g-imp"),
        ("3", "Explore", "explore-designs · generate-design · stitch-loop", "g-des"),
        ("4", "Refine", "design-critique · edit-design", "g-ref"),
        ("5", "Build & share", "design-to-code · react-components · visual-boards", "g-bld"),
    ]
    return dict(
        key="stitch",
        title="Stitch skill paths",
        version=f"{len(paths)} paths · {sum(len(path['steps']) for path in paths)} cards",
        subtitle="9 official Stitch Design plugin skills + 16 <code>stitch-skills</code> commands, routed from <code>stitch-plugin</code>. Read left to right, then tap anything to see how it works.",
        svg=gen.svg,
        mapw=gen.MAPW,
        css=PAGECSS + (base / "paths.css").read_text(),
        js=js + "\n" + (base / "paths.js").read_text().replace("/*PATHS*/", json.dumps(paths)),
        order=order,
        filter=None,
        legend="",
        footer='Mapped from the <strong>Official Stitch Design plugin</strong> (9 skills) and <a href="https://github.com/google-labs-code/stitch-skills">google-labs-code/stitch-skills</a> (16 skills across <code>stitch-design</code>, <code>stitch-build</code>, and <code>stitch-utilities</code>).',
    )
