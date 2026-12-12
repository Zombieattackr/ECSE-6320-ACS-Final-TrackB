"""Build an offline viewer for the SVG plots under results/."""
from html import escape
from itertools import groupby
from pathlib import Path
from urllib.parse import quote
from xml.etree import ElementTree


def plot_title(path):
    svg = ElementTree.parse(path).getroot()
    title = svg.findtext('{*}title') or svg.get('aria-label') or svg.findtext('.//{*}text')
    return title or path.stem


def build_gallery(root):
    figures = sorted((root / 'results').rglob('*.svg'), key=lambda p: (p.parent, p.name))
    if not figures:
        raise SystemExit('No SVG plots found under results/.')
    groups = []
    for directory, paths in groupby(figures, key=lambda p: p.parent):
        label = directory.relative_to(root / 'results').as_posix()
        options = []
        for path in paths:
            url = quote(path.relative_to(root).as_posix())
            options.append(f'<option value="{url}">{escape(plot_title(path))} ({escape(path.stem)})</option>')
        groups.append(f'<optgroup label="{escape(label)}">\n' + '\n'.join(options) + '\n</optgroup>')
    page = TEMPLATE.replace('<!-- plots -->', '\n'.join(groups))
    (root / 'gallery.html').write_text(page, encoding='utf-8')
    print(f'gallery.html includes {len(figures)} plots.')


TEMPLATE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Page migration plots</title>
<style>
body {max-width: 75rem; margin: 2rem auto; padding: 0 1rem; color: #183750; background: #f5f8fa; font: 1rem/1.5 Inter, Arial, sans-serif}
h1 {font-size: 1.8rem} label {display: block; margin: .5rem 0} select {font: inherit; max-width: 100%}
img {display: block; width: 100%; height: auto; margin-top: 1rem} a {color: #126957}
</style></head><body>
<h1>Page migration plots</h1>
<label>Experiment <select id="experiment"></select></label>
<label>Plot <select id="plot"><!-- plots --></select></label>
<a id="open">Open SVG</a> · <a id="save" download>Save SVG</a>
<img id="figure" alt="">
<script>
const experiment = document.querySelector('#experiment');
const plot = document.querySelector('#plot');
const figure = document.querySelector('#figure');
const groups = Array.from(plot.children);
for (const group of groups) experiment.add(new Option(group.label, group.label));
function showPlot() {
    figure.alt = plot.selectedOptions[0].textContent;
    figure.src = plot.value;
    document.querySelector('#open').href = plot.value;
    document.querySelector('#save').href = plot.value;
}
function selectGroup() {
    const group = groups[experiment.selectedIndex];
    plot.replaceChildren(group.cloneNode(true));
    plot.selectedIndex = 0;
    showPlot();
}
const overview = 'results/expanded/figures/workloads.svg';
if (plot.querySelector('option[value="' + overview + '"]')) experiment.value = 'expanded/figures';
selectGroup();
if (plot.querySelector('option[value="' + overview + '"]')) {
    plot.value = overview;
    showPlot();
}
experiment.addEventListener('change', selectGroup);
plot.addEventListener('change', showPlot);
</script></body></html>
"""


if __name__ == '__main__':
    build_gallery(Path(__file__).resolve().parent)
