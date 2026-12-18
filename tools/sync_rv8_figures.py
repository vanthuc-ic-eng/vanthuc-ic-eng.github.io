"""Check figure captions against the archived run. Use --write to refresh the page."""
import argparse
import csv
import hashlib
import json
import re
from pathlib import Path
from lxml import html, etree

ROOT = Path(__file__).resolve().parents[1] / "public/rv8bit-report"
PAGE = ROOT / "index.html"
MANIFEST = ROOT / "image-manifest.json"


def report(name):
    return (ROOT / "sources" / name).read_text()


def last(name, pattern):
    hits = re.findall(pattern, report(name), re.M)
    if not hits:
        raise ValueError(f"{name}: missing {pattern}")
    return hits[-1]


def caption_pd(number, capture):
    def pd(file, pattern):
        return last("pd/" + file, pattern)

    if number == 1:
        rows = pd("floorplan.log", r"Added (\d+) rows")
        return f"{rows} standard-cell rows before placement.", "floorplan.log"
    if number == 2:
        pins = pd("pins.def", r"^PINS (\d+) ;")
        return f"{pins} I/O pins along the die boundary.", "pins.def"
    if number == 3:
        taps = pd("tapcell.log", r"Inserted (\d+) tapcells")
        ends = pd("tapcell.log", r"Inserted (\d+) endcaps")
        return f"{taps} tapcells and {ends} row endcaps.", "tapcell.log"
    if number == 4:
        return "met1 rails connect to vertical met4 and horizontal met5 straps.", "pdn.tcl"
    if number in (5, 6, 9):
        count = pd("global_place.log", r"NumPlaceInstances:\s+(\d+)")
        density = pd("global_place.log", r"TargetDensity:\s+([\d.]+)")
        return {5: "Placement with the power grid visible.", 6: f"{count} movable instances.", 9: f"Standard-cell density map. Placement target {float(density):.0%}."}[number], "global_place.log"
    if number == 7:
        length = pd("placement.log", r"legalized HPWL\s+([\d.]+)")
        return f"Legalized placement · HPWL {float(length):,.1f} µm.", "placement.log"
    if number == 8:
        counts = [pd("placement.log", rf"^{group}: (\d+) cells") for group in ("RF", "ALU_WB", "CTL")]
        return "RF {} · ALU_WB {} · CTL {} cells.".format(*counts), "placement.log"
    if number == 10:
        sinks = pd("cts.log", r'Total number of Sinks: (\d+)')
        buffers = pd("cts.log", r'Total number of Buffers Inserted: (\d+)')
        return f"{buffers} inserted clock buffers drive {sinks} sinks.", "cts.log"
    if number == 11:
        usage, overflow = pd("global_route.log", r"^Total\s+\d+\s+\d+\s+([\d.]+)%\s+\d+ /\s*\d+ /\s*(\d+)")
        return f"{usage}% routing resource usage · {overflow} total overflow.", "global_route.log"
    if 12 <= number <= 18:
        file = "detailed_route.log"
        if number == 12:
            length = int(pd(file, r"^Total wire length = (\d+) um"))
            return f"{length:,} µm final routed wirelength.", file
        if number == 18:
            vias = int(pd(file, r"^Total number of vias = (\d+)"))
            return f"Local interconnect detail · {vias:,} vias across the full layout.", file
        layer = number - 12
        length = int(pd(file, rf"^Total wire length on LAYER met{layer} = (\d+) um"))
        return f"met{layer} · {length:,} µm routed on this layer.", file
    if number in (19, 20):
        worst = re.findall(r"^worst slack ([-\d.]+)$", report("pd/post_route_sta.log"), re.M)
        path = capture["displayed_slack_ns"]
        design = float(worst[number - 19])
        return f"Selected path {path:+.3f} ns · design worst {design:+.2f} ns (extracted RC).", "post_route_sta.log"
    if number == 21:
        return "Propagated clock at the FF corner after RC extraction.", "route_FF_hold.rpt"
    if number == 22:
        watts = pd("post_route_sta.log", r"^Total\s+\S+\s+\S+\s+\S+\s+(\S+)\s+100.0%")
        return f"Qualitative density map · TT total {1000*float(watts):.2f} mW at default activity.", "post_route_sta.log"
    raise ValueError(number)


def check_summary_values(doc):
    """Fail if a headline or chart disagrees with its underlying run."""
    def equal(label, actual, expected):
        if actual != expected:
            raise ValueError(f"{label}: page has {actual}, evidence gives {expected}")

    def cards(section):
        return {
            cell.findtext("span"): cell.findtext("strong")
            for cell in doc.xpath(f'//*[@id="{section}"]//div[@class="stat"]')
        }

    metrics = []
    for section, variant in [("baseline", "baseline-hs"), ("v010", "v010")]:
        stat = variant + "/fe/stat.rpt"
        power = variant + "/power/summary.rpt"
        area = float(last(stat, r"Chip area for module .*: ([\d.]+)"))
        count = last(stat, r"Number of cells:\s+(\d+)")
        mw = float(last(power, r"Mixed weighted power \(mW\): ([\d.]+)"))
        cpi = float(last(power, r"Mixed total: .* CPI=([\d.]+)"))
        labels = cards(section)
        for name, value in [("Mapped area", f"{area:,.2f} µm²"), ("Mapped cells", count),
                            ("Power estimate", f"{mw:.3f} mW"), ("Performance", f"{cpi:.3f} CPI")]:
            equal(section + "/" + name, labels[name], value)
        metrics.append([area, mw, cpi])

    chart = doc.xpath('//*[@id="v010-compare"]/following-sibling::div[1]')[0]
    for index, (metric, units, precision) in enumerate([("Area", "µm²", 2), ("Power", "mW", 3), ("CPI", "CPI", 3)]):
        old, new = (values[index] for values in metrics)
        row = chart.xpath('.//div[@class="bar-row"]')[index]
        equal(metric, row.xpath('.//span[@class="bar-value"]/text()'),
              [f"{val:,.{precision}f} {units}" for val in (old, new)])
        equal(metric + " reduction", row.getnext().text_content(),
              f"{metric}: {(1-new/old)*100:.2f}% reduction.")

    timing = report("v010/fe/criteria.rpt")
    rows = doc.xpath('//*[@id="v010-timing"]/following-sibling::div[1]//tbody/tr')
    for row in rows:
        corner = row.findtext("th")[:2].lower()
        setup, hold = re.search(rf"^nom_{corner}_\S+\s+(\S+)\s+(\S+)", timing, re.M).groups()
        equal(corner, row.xpath('./td/span/text()'), [f"{float(x):+.3f} ns" for x in (setup, hold)])

    pd_cards = cards("manual-pd")
    stage_files = ["post_place_sta.log", "cts.log", "global_route.log", "post_route_sta.log"]
    stage_values = [float(re.search(r"^nom_ss_\S+\s+(\S+)", timing, re.M)[1])]
    for file in stage_files:
        stage_values.append(float(re.findall(r"^worst slack ([-\d.]+)", report("pd/" + file), re.M)[0]))
    equal("Setup chart", doc.xpath('//*[@id="manual-pd"]//div[@class="chart"]//span[@class="bar-value"]/text()'),
          [f"{n:+.2f} ns" for n in stage_values])
    for name, value in zip(("Worst setup slack", "Worst hold slack"),
                           re.findall(r"^worst slack ([-\d.]+)", report("pd/post_route_sta.log"), re.M), strict=True):
        equal(name, pd_cards[name], f"{float(value):+.2f} ns")
    equal("Wirelength", pd_cards["Wirelength"], f'{int(last("pd/detailed_route.log", r"^Total wire length = ([0-9]+) um")):,} µm')
    equal("Vias", pd_cards["Vias"], f'{int(last("pd/detailed_route.log", r"^Total number of vias = ([0-9]+)")):,}')
    equal("Routed nets", pd_cards["Routed nets"], last("pd/global_route.log", r"Routed nets: (\d+)"))
    equal("Router violations", pd_cards["Router violations"], last("pd/detailed_route.log", r"DRT violations: (\d+)"))
    watts = float(last("pd/post_route_sta.log", r"^Total\s+\S+\s+\S+\s+\S+\s+(\S+)\s+100.0%"))
    equal("TT power", pd_cards["Post-route power"], f"{watts*1000:.2f} mW")
    area = int(last("pd/post_route_sta.log", r"Design area (\d+) u\^2"))
    equal("Post-route area", pd_cards["Post-route cell area"], f"{area:,} µm²")


def main(write):
    page = PAGE.read_text()
    doc = html.fromstring(page)
    check_summary_values(doc)
    manifest = json.loads(MANIFEST.read_text())
    by_image = {v["file"]: v for v in manifest.values()}
    waves = {Path(w["file"]).name: w for w in json.loads(report("post-layout/image-manifest.json"))["images"]}
    cases = {f"hs-{r['test']}-{r['mode']}-{r['seed']}": r for r in csv.DictReader(report("post-layout/regression_summary.csv").splitlines())}
    refs = {a.get("href")[8:]: a for a in doc.xpath('//*[@id="sources"]//a[starts-with(@href,"sources/")]')}
    pictured = {img.get("src") for img in doc.xpath("//figure//img")}
    physical = {key for key in by_image if key.startswith("images/manual-pd/")}
    wave_images = {"images/post-layout/" + name for name in waves}
    if len(physical) != 22 or len(waves) != 8 or not (physical | wave_images) <= pictured:
        raise ValueError("Missing a mapped PD or GLS figure")
    changed = {}
    for fig in doc.xpath('//figure[figcaption]'):
        img = fig.find('.//img')
        if img is None:
            continue
        src = img.get('src')
        cap = fig.find('figcaption')
        metadata = by_image[src]
        file = None
        if src.startswith('images/manual-pd/'):
            if hashlib.sha256((ROOT / src).read_bytes()).hexdigest() != metadata['capture_sha256']:
                raise ValueError(f'Changed physical capture: {src}')
            desc, file = caption_pd(int(Path(src).name[:2]), metadata)
            file = 'pd/' + file
        elif Path(src).name in waves:
            wave = waves[Path(src).name]
            if hashlib.sha256((ROOT / src).read_bytes()).hexdigest() != wave['sha256']:
                raise ValueError(f'GLS capture checksum mismatch: {src}')
            case = cases[wave['case_id']]
            first, end = wave['window_ns']
            desc = f"Functional GLS · {wave['case_id']} · {first:g}–{end:g} ns. Full test: {case['status']}, {case['cycles']} cycles, {case['gls_retired']} retired."
            file = 'post-layout/regression_summary.csv'
            case_log = report('post-layout/regression.log').split(f"=== {wave['case_id']} ===", 1)[1].split('===', 1)[0]
            if f"PASS replay cycles={case['cycles']} retired={case['gls_retired']}" not in case_log.splitlines():
                raise ValueError(wave['case_id'])
        elif src.endswith('baseline-wave.webp'):
            desc = 'Historical baseline RTL capture. The HS regression results are reported separately.'
        elif src.startswith(('images/frontend/', 'images/v010-', 'images/baseline-handshake-')):
            desc = metadata['description']
        else:
            continue
        before = html.tostring(cap,encoding='unicode',with_tail=False)
        label = cap.find('span')
        label.clear()
        label.text = desc
        if file is None:
            citation = etree.SubElement(label, 'a', href='#ref-image-inventory')
            citation.set('aria-label', 'Image provenance')
            citation.text = ' [ref]'
        if file:
            key = 'ref-' + re.sub(r'[^a-zA-Z0-9]+','-',file).strip('-')
            source = refs[file]
            source.set('id',key)
            cite = etree.SubElement(label,'a',href='#'+key)
            cite.set('class','figure-citation')
            cite.text = ' [ref]'
            cite.set('aria-label','Reference: '+file)
        metadata['description'] = desc
        after = html.tostring(cap,encoding='unicode',with_tail=False)
        if after != before:
            changed[before] = after
    for before, after in changed.items():
        if page.count(before)!=1:
            raise ValueError('Caption markup differs from expected: '+before[:80])
        page=page.replace(before,after)
    for file, source in refs.items():
        if source.get('id') and 'id="'+source.get('id')+'"' not in page:
            start=page.index('href="sources/'+file+'"',page.index('id="sources"'))
            page=page[:start]+'id="'+source.get('id')+'" '+page[start:]
    if write:
        PAGE.write_text(page)
        MANIFEST.write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n')
    elif page!=PAGE.read_text() or manifest!=json.loads(MANIFEST.read_text()):
        raise SystemExit('Stale captions, references or manifest. Review the reports and run with --write.')
    print('Verified 22 physical captures and 8 GLS case captures against archived evidence.')


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write',action='store_true')
    main(parser.parse_args().write)
