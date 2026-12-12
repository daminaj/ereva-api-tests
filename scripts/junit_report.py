#!/usr/bin/env python3
"""Turn JUnit XML results into one self-contained, styled HTML test report.

Standard library only, so it runs on any CI runner without installs.

Usage:
  python scripts/junit_report.py --title "Washr OS" --out site/index.html \
      --group "Chrome=results/cypress-chrome/**/*.xml" \
      --group "Firefox=results/cypress-firefox/**/*.xml" \
      [--subtitle "..."] [--link "Label=url"] [--known "substring"]
"""
import argparse, glob, html, json, os, sys, datetime
import xml.etree.ElementTree as ET


def parse(files):
    suites = {}
    for f in files:
        try:
            root = ET.parse(f).getroot()
        except ET.ParseError:
            continue
        default_file = None
        for ts in root.iter("testsuite"):
            default_file = ts.get("file") or default_file
        for ts in root.iter("testsuite"):
            cases = ts.findall("testcase")
            if not cases:
                continue
            name = ts.get("name") or "Suite"
            file = ts.get("file") or default_file or ""
            key = (name, file)
            bucket = suites.setdefault(key, {"name": name, "file": file, "cases": []})
            for c in cases:
                status, msg = "passed", ""
                for tag in ("failure", "error"):
                    el = c.find(tag)
                    if el is not None:
                        status = "failed"
                        msg = (el.get("message") or "") + ("\n" + el.text if el.text else "")
                if c.find("skipped") is not None:
                    status = "skipped"
                    sk = c.find("skipped")
                    msg = sk.get("message") or ""
                cname = c.get("name") or ""
                if c.get("classname") and c.get("classname") not in cname and "." in (c.get("classname") or ""):
                    cname = f'{c.get("classname").split(".")[-1]} › {cname}'
                bucket["cases"].append({"name": cname, "time": float(c.get("time") or 0), "status": status, "msg": msg.strip()[:4000]})
    return sorted(suites.values(), key=lambda s: (s["file"], s["name"]))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--title", required=True)
    ap.add_argument("--subtitle", default="")
    ap.add_argument("--out", required=True)
    ap.add_argument("--group", action="append", default=[], help="Label=glob")
    ap.add_argument("--link", action="append", default=[], help="Label=url")
    ap.add_argument("--known", action="append", default=[], help="test-name substring that marks a known (tracked) defect")
    a = ap.parse_args()

    groups = []
    for g in a.group:
        label, _, pattern = g.partition("=")
        files = sorted(glob.glob(pattern, recursive=True))
        suites = parse(files)
        if suites:
            groups.append({"label": label, "suites": suites})
    if not groups:
        print("No JUnit results found", file=sys.stderr)

    for g in groups:
        for s in g["suites"]:
            for c in s["cases"]:
                if any(k.lower() in c["name"].lower() for k in a.known) and c["status"] != "passed":
                    c["status"] = "known"

    def count(cases):
        r = {"passed": 0, "failed": 0, "skipped": 0, "known": 0}
        for c in cases:
            r[c["status"]] += 1
        return r

    all_cases = [c for g in groups for s in g["suites"] for c in s["cases"]]
    tot = count(all_cases)
    n = len(all_cases)
    executed = n - tot["skipped"]
    rate = round(100 * tot["passed"] / executed, 1) if executed else 0
    dur = sum(c["time"] for c in all_cases)
    verdict = "pass" if tot["failed"] == 0 and n else "fail"

    server = os.environ.get("GITHUB_SERVER_URL", "https://github.com")
    repo = os.environ.get("GITHUB_REPOSITORY", "")
    run_id = os.environ.get("GITHUB_RUN_ID", "")
    sha = os.environ.get("GITHUB_SHA", "")[:7]
    event = os.environ.get("GITHUB_EVENT_NAME", "local")
    when = datetime.datetime.now(datetime.timezone.utc).strftime("%d %b %Y, %H:%M UTC")
    run_link = f'{server}/{repo}/actions/runs/{run_id}' if repo and run_id else ""

    E = html.escape
    def fmt(t):
        return f"{t:.1f}s" if t < 60 else f"{int(t // 60)}m {int(t % 60)}s"

    links = "".join(f'<a class="pill light" href="{E(u)}">{E(l)} ↗</a>' for l, _, u in (x.partition("=") for x in a.link))
    if run_link:
        links = f'<a class="pill" href="{E(run_link)}">CI run #{E(run_id)} ↗</a>' + links
    if repo:
        links += f'<a class="pill light" href="{server}/{E(repo)}">Source code ↗</a>'

    tabs, panels = [], []
    for i, g in enumerate(groups):
        gc = count([c for s in g["suites"] for c in s["cases"]])
        flag = "bad" if gc["failed"] else "ok"
        tabs.append(f'<button class="tab{" on" if i == 0 else ""}" data-tab="{i}"><span class="dot {flag}"></span>{E(g["label"])}<small>{gc["passed"]}/{sum(gc.values()) - gc["skipped"]}</small></button>')
        rows = []
        for s in sorted(g["suites"], key=lambda s: 0 if any(c["status"] == "failed" for c in s["cases"]) else 1):
            sc = count(s["cases"])
            st = "failed" if sc["failed"] else ("known" if sc["known"] else "passed")
            cases = []
            for c in s["cases"]:
                m = f'<pre>{E(c["msg"])}</pre>' if c["msg"] and c["status"] != "passed" else ""
                cases.append(f'<li class="case {c["status"]}" data-s="{c["status"]}" data-n="{E(c["name"].lower())}"><span class="st {c["status"]}">{ {"passed":"Passed","failed":"Failed","skipped":"Skipped","known":"Known defect"}[c["status"]] }</span><span class="cn">{E(c["name"])}</span><span class="ct">{fmt(c["time"])}</span>{m}</li>')
            fname = f'<small>{E(s["file"])}</small>' if s["file"] else ""
            rows.append(f'<details class="suite" {"open" if st != "passed" else ""}><summary><span class="dot {"bad" if st == "failed" else ("warn" if st == "known" else "ok")}"></span><b>{E(s["name"])}</b>{fname}<span class="sc">{sc["passed"]} passed{f" · {sc["failed"]} failed" if sc["failed"] else ""}{f" · {sc["known"]} known" if sc["known"] else ""}{f" · {sc["skipped"]} skipped" if sc["skipped"] else ""}</span></summary><ul>{"".join(cases)}</ul></details>')
        panels.append(f'<div class="panel{" on" if i == 0 else ""}" data-panel="{i}">{"".join(rows)}</div>')

    ring = 2 * 3.14159 * 54
    off = ring * (1 - rate / 100)
    doc = f'''<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{E(a.title)} · Test report</title>
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Instrument+Serif:ital@0;1&family=Inter:wght@400;500;600;700&display=swap" rel="stylesheet">
<style>
:root{{--card:#f1f1ef;--card2:#e9e9e6;--ink:#111;--ink2:#3a3a3a;--muted:#8a8a87;--line:#e4e4e0;--ok:#1f7a4d;--okb:#e3f4ea;--warn:#9a5b00;--warnb:#fbf0dc;--bad:#b42318;--badb:#fde8e6;--serif:"Instrument Serif",Georgia,serif;--sans:Inter,system-ui,-apple-system,"Segoe UI",sans-serif;--mono:ui-monospace,Menlo,Consolas,monospace}}
*{{box-sizing:border-box;margin:0;padding:0}}body{{font-family:var(--sans);color:var(--ink);background:#fff;-webkit-font-smoothing:antialiased;line-height:1.55}}
a{{color:inherit;text-decoration:none}}.wrap{{max-width:1120px;margin:0 auto;padding:0 24px}}
.top{{display:flex;justify-content:space-between;align-items:center;height:72px;font-size:15px}}
.logo{{display:flex;gap:10px;align-items:center;font-weight:600}}.mark{{width:28px;height:28px;border-radius:50%;background:var(--ink);color:#fff;display:grid;place-items:center;font-family:var(--serif);font-size:17px}}
.top nav{{display:flex;gap:22px;color:var(--ink2)}}
.hero{{background:var(--card);border-radius:28px;padding:44px 48px;display:grid;grid-template-columns:1fr auto;gap:40px;align-items:center;margin-top:12px}}
.kicker{{font-size:13px;color:var(--muted);text-transform:uppercase;letter-spacing:.12em}}
h1{{font-family:var(--serif);font-weight:400;font-size:clamp(40px,5vw,62px);line-height:1;letter-spacing:-.02em;margin:12px 0 10px}}
h1 .soft{{color:#a3a39f;font-style:italic}}.sub{{color:var(--ink2);max-width:560px}}
.verdict{{display:inline-flex;align-items:center;gap:8px;font-weight:600;font-size:14px;border-radius:999px;padding:6px 14px;margin-top:18px}}
.verdict.pass{{background:var(--okb);color:var(--ok)}}.verdict.fail{{background:var(--badb);color:var(--bad)}}
.meta{{display:flex;flex-wrap:wrap;gap:8px;margin-top:22px}}
.pill{{font-weight:500;font-size:14px;height:38px;padding:0 16px;border-radius:999px;display:inline-flex;align-items:center;background:var(--ink);color:#fff}}.pill.light{{background:#fff;color:var(--ink)}}
.ring{{position:relative;width:150px;height:150px}}.ring svg{{transform:rotate(-90deg)}}
.ring b{{position:absolute;inset:0;display:grid;place-items:center;font-family:var(--serif);font-weight:400;font-size:36px;padding-bottom:10px}}
.ring small{{position:absolute;left:0;bottom:34px;width:100%;text-align:center;font-size:12px;color:var(--muted)}}
.stats{{display:grid;grid-template-columns:repeat(5,1fr);gap:12px;margin:16px 0 40px}}
.stat{{border:1px solid var(--line);border-radius:20px;padding:18px 20px}}.stat b{{display:block;font-family:var(--serif);font-weight:400;font-size:38px;line-height:1.05}}.stat span{{font-size:13.5px;color:var(--muted)}}
.stat.ok b{{color:var(--ok)}}.stat.bad b{{color:var(--bad)}}.stat.warn b{{color:var(--warn)}}
.bar{{display:flex;flex-wrap:wrap;gap:10px;justify-content:space-between;align-items:center;margin-bottom:16px}}
.tabs{{display:flex;gap:6px;flex-wrap:wrap}}
.tab{{font:500 14px var(--sans);border:0;background:var(--card);border-radius:999px;height:40px;padding:0 16px;display:inline-flex;gap:8px;align-items:center;cursor:pointer}}
.tab small{{color:var(--muted);font-size:12.5px}}.tab.on{{background:var(--ink);color:#fff}}.tab.on small{{color:#aaa}}
.filters{{display:flex;gap:6px;align-items:center}}
.filters button{{font:500 13px var(--sans);border:1px solid var(--line);background:#fff;border-radius:999px;height:34px;padding:0 12px;cursor:pointer}}.filters button.on{{border-color:var(--ink)}}
.filters input{{font:14px var(--sans);border:1px solid var(--line);border-radius:999px;height:34px;padding:0 14px;width:200px}}
.dot{{width:8px;height:8px;border-radius:50%;flex:none}}.dot.ok{{background:#22a861}}.dot.bad{{background:var(--bad)}}.dot.warn{{background:#d98e04}}
.panel{{display:none}}.panel.on{{display:block}}
.suite{{border:1px solid var(--line);border-radius:18px;margin-bottom:10px;overflow:hidden}}
.suite summary{{list-style:none;cursor:pointer;display:flex;align-items:center;gap:12px;padding:16px 20px;flex-wrap:wrap}}
.suite summary::-webkit-details-marker{{display:none}}.suite summary:hover{{background:#fafaf8}}
.suite summary small{{color:var(--muted);font-family:var(--mono);font-size:12.5px}}.sc{{margin-left:auto;font-size:13.5px;color:var(--muted)}}
.suite ul{{list-style:none;border-top:1px solid var(--line)}}
.case{{display:grid;grid-template-columns:112px 1fr auto;gap:14px;align-items:baseline;padding:11px 20px;border-top:1px solid #f0f0ed;font-size:14.5px}}.case:first-child{{border-top:0}}
.case pre{{grid-column:1/-1;background:#16120f;color:#f3e9e4;border-radius:12px;padding:12px 14px;font:12.5px/1.5 var(--mono);white-space:pre-wrap;word-break:break-word;max-height:260px;overflow:auto}}
.st{{font-size:12px;font-weight:600;border-radius:999px;padding:2px 10px;text-align:center}}
.st.passed{{background:var(--okb);color:var(--ok)}}.st.failed{{background:var(--badb);color:var(--bad)}}.st.skipped{{background:var(--card);color:var(--muted)}}.st.known{{background:var(--warnb);color:var(--warn)}}
.ct{{color:var(--muted);font-size:13px;font-variant-numeric:tabular-nums}}
.empty{{padding:40px;text-align:center;color:var(--muted);border:1px dashed var(--line);border-radius:18px}}
footer{{padding:48px 0;color:var(--muted);font-size:13px;display:flex;justify-content:space-between;flex-wrap:wrap;gap:10px}}
@media (max-width:820px){{.hero{{grid-template-columns:1fr;padding:32px 24px}}.stats{{grid-template-columns:1fr 1fr}}.top nav{{display:none}}.case{{grid-template-columns:1fr auto}}.case .st{{grid-column:1/-1;justify-self:start}}.filters input{{width:100%}}.filters{{flex-wrap:wrap}}}}
</style></head><body>
<div class="wrap">
<header class="top"><a class="logo" href="https://daminaj.github.io/"><span class="mark">D</span>Damilola Najeem</a><nav><a href="https://daminaj.github.io/#work">Projects</a><a href="https://daminaj.github.io/docs/">Docs</a><a href="https://daminaj.github.io/reports/">All test reports</a></nav></header>
<section class="hero"><div>
<div class="kicker">Test report · {E(event)} run · {E(when)}{f" · {E(sha)}" if sha else ""}</div>
<h1>{E(a.title)}<br><span class="soft">test report</span></h1>
<p class="sub">{E(a.subtitle)}</p>
<span class="verdict {verdict}"><span class="dot {"ok" if verdict == "pass" else "bad"}"></span>{"Quality gate passed" if verdict == "pass" else "Quality gate failed"}</span>
<div class="meta">{links}</div></div>
<div class="ring"><svg width="150" height="150"><circle cx="75" cy="75" r="54" fill="none" stroke="#e2e2de" stroke-width="12"/><circle cx="75" cy="75" r="54" fill="none" stroke="{"#22a861" if verdict == "pass" else "#b42318"}" stroke-width="12" stroke-linecap="round" stroke-dasharray="{ring:.1f}" stroke-dashoffset="{off:.1f}"/></svg><b>{rate:g}%</b><small>pass rate</small></div>
</section>
<div class="stats">
<div class="stat"><b>{n}</b><span>Test runs{f" ({len(groups)} browsers)" if len(groups) > 1 else ""}</span></div>
<div class="stat ok"><b>{tot["passed"]}</b><span>Passed</span></div>
<div class="stat {"bad" if tot["failed"] else ""}"><b>{tot["failed"]}</b><span>Failed</span></div>
<div class="stat {"warn" if tot["known"] else ""}"><b>{tot["known"] + tot["skipped"]}</b><span>Known defects / skipped</span></div>
<div class="stat"><b>{fmt(dur)}</b><span>Total test time</span></div>
</div>
<div class="bar"><div class="tabs">{"".join(tabs)}</div>
<div class="filters"><button class="on" data-f="all">All</button><button data-f="failed">Failed</button><button data-f="known">Known</button><input type="search" placeholder="Search tests" aria-label="Search tests"></div></div>
{"".join(panels) or '<div class="empty">No results were produced by this run.</div>'}
<footer><span>Generated from JUnit XML by scripts/junit_report.py</span><span>© Damilola Najeem</span></footer>
</div>
<script>
const $=(s,r=document)=>[...r.querySelectorAll(s)];let F='all',Q='';
$('.tab').forEach(t=>t.onclick=()=>{{$('.tab').forEach(x=>x.classList.toggle('on',x===t));$('.panel').forEach(p=>p.classList.toggle('on',p.dataset.panel===t.dataset.tab));}});
function apply(){{$('.case').forEach(c=>{{c.style.display=((F==='all'||c.dataset.s===F)&&c.dataset.n.includes(Q))?'':'none'}});$('.suite').forEach(s=>{{const v=$('.case',s).some(c=>c.style.display!=='none');s.style.display=v?'':'none';if(F!=='all'||Q)s.open=v;}});}}
$('.filters button').forEach(b=>b.onclick=()=>{{F=b.dataset.f;$('.filters button').forEach(x=>x.classList.toggle('on',x===b));apply();}});
document.querySelector('.filters input').oninput=e=>{{Q=e.target.value.toLowerCase();apply();}};
</script></body></html>'''
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    with open(a.out, "w", encoding="utf-8") as fh:
        fh.write(doc)
    with open(os.path.join(os.path.dirname(os.path.abspath(a.out)), "summary.json"), "w") as fh:
        json.dump({"title": a.title, "total": n, **tot, "pass_rate": rate, "duration_s": round(dur, 1), "generated": when, "run": run_link, "sha": sha}, fh)
    print(f"Wrote {a.out}: {n} tests, {tot['passed']} passed, {tot['failed']} failed, {tot['known']} known, {tot['skipped']} skipped")


if __name__ == "__main__":
    main()
