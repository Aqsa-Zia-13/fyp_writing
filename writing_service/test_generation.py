"""Structured Gemini prompts and validation for IELTS writing tests."""
import json

from .scoring import MODEL_ID, ScoringError, _gemini_json


TASK1_SCHEMA = {'type': 'OBJECT', 'properties': {
    'prompt': {'type': 'STRING'}, 'chart_type': {'type': 'STRING'},
    'title': {'type': 'STRING'}, 'labels': {'type': 'ARRAY', 'items': {'type': 'STRING'}},
    'series': {'type': 'ARRAY', 'items': {'type': 'OBJECT', 'properties': {
        'name': {'type': 'STRING'}, 'values': {'type': 'ARRAY', 'items': {'type': 'NUMBER'}}},
        'required': ['name', 'values']}},
}, 'required': ['prompt', 'chart_type', 'title', 'labels', 'series']}
TASK2_SCHEMA = {'type': 'OBJECT', 'properties': {
    'prompt': {'type': 'STRING'}, 'question_type': {'type': 'STRING'}},
    'required': ['prompt', 'question_type']}


def generate_task1():
    value = _gemini_json(
        'Create a fresh, original IELTS Academic Writing Task 1 question on a varied topic and internally consistent visual data. '
        'Use a grouped bar chart with 4-8 categories and 1-3 series; set chart_type to "bar". Each series value must '
        'match every label. Include standard instruction to summarize key information, select and report '
        'main features, and make comparisons where relevant; say write at least 150 words. Return JSON.', TASK1_SCHEMA)
    labels, series = value['labels'], value['series']
    if (not isinstance(value['prompt'], str) or not value['prompt'].strip() or value['chart_type'] != 'bar'
            or not isinstance(labels, list) or len(labels) < 2 or not all(isinstance(label, str) and label.strip() for label in labels)
            or not isinstance(series, list) or not series or any(
                not isinstance(s, dict) or not isinstance(s.get('name'), str) or not isinstance(s.get('values'), list)
                or len(s['values']) != len(labels) or any(isinstance(n, bool) or not isinstance(n, (int, float)) for n in s['values'])
                for s in series)):
        raise ScoringError('Gemini returned incomplete Task 1 content or mismatched chart data.')
    return value


def generate_task2():
    value = _gemini_json(
        'Create one fresh, original IELTS Academic Writing Task 2 essay prompt on a varied topic. Choose one authentic type '
        '(opinion, discussion, advantages/disadvantages, or problem/solution), clearly state all parts '
        'the candidate must address, and instruct write at least 250 words. Return JSON.', TASK2_SCHEMA)
    if not isinstance(value['prompt'], str) or not value['prompt'].strip() or value['question_type'] not in {'opinion', 'discussion', 'advantages/disadvantages', 'problem/solution'}:
        raise ScoringError('Gemini returned incomplete Task 2 content.')
    return value


def render_chart(chart, filepath):
    """Write a self-contained SVG bar chart from validated generated data."""
    import html
    width, height = 840, 480
    labels, series = chart['labels'], chart['series']
    values = [float(value) for group in series for value in group['values']]
    maximum = max(values) or 1
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
             '<rect width="100%" height="100%" fill="white"/>',
             f'<text x="420" y="34" text-anchor="middle" font-size="20" font-family="Arial">{html.escape(chart["title"])}</text>']
    plot_left, plot_top, plot_height = 70, 65, 330
    group_width = 700 / len(labels)
    colors = ['#2366a8', '#db8a24', '#4d956c']
    for index, label in enumerate(labels):
        center = plot_left + group_width * (index + .5)
        parts.append(f'<text x="{center:.1f}" y="{plot_top + plot_height + 25}" text-anchor="middle" font-size="12" font-family="Arial">{html.escape(str(label))}</text>')
        bar_width = min(26, group_width / (len(series) + 1))
        for sindex, group in enumerate(series):
            value = float(group['values'][index])
            bar_height = value / maximum * (plot_height - 25)
            x = center + (sindex - (len(series) - 1) / 2) * (bar_width + 3) - bar_width / 2
            y = plot_top + plot_height - bar_height
            parts.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{bar_width:.1f}" height="{bar_height:.1f}" fill="{colors[sindex % len(colors)]}"/>')
            parts.append(f'<text x="{x + bar_width / 2:.1f}" y="{y - 4:.1f}" text-anchor="middle" font-size="10" font-family="Arial">{value:g}</text>')
    parts.append(f'<path d="M {plot_left} {plot_top + plot_height} H 780" stroke="#333"/>')
    legend_x = 100
    for i, group in enumerate(series):
        parts.append(f'<rect x="{legend_x}" y="440" width="14" height="14" fill="{colors[i % len(colors)]}"/><text x="{legend_x + 20}" y="452" font-size="12" font-family="Arial">{html.escape(group["name"])}</text>')
        legend_x += 180
    parts.append('</svg>')
    filepath.write_text(''.join(parts), encoding='utf-8')
