"""Inline SVG charts (no external assets). Series are distinguished by hue AND dash pattern."""

from __future__ import annotations

from datetime import date

from markupsafe import Markup, escape


def trusted_html(s: str) -> Markup:
    """Wrap HTML we built ourselves; every dynamic piece is escaped or numeric at the call sites."""
    return Markup(s)  # noqa: S704  # nosec B704


def line_chart(title: str, series: list[dict], width: int = 640, height: int = 260, unit: str = "") -> Markup:
    """series: [{label, points: [(date, number)]}]. Step lines (prices hold until the next observation)."""
    pts = [p for s in series for p in s["points"]]
    if not pts:
        return trusted_html("")
    ml, mr, mt, mb = 56, 14, 14, 34
    xs = [d.toordinal() for d, _ in pts]
    x0, x1 = min(xs), max(xs)
    if x1 == x0:
        x1 = x0 + 1
    ys = [v for _, v in pts]
    y0, y1 = min(0, min(ys)), max(ys)
    if y1 == y0:
        y1 = y0 + 1

    def X(d: date) -> float:
        return ml + (d.toordinal() - x0) / (x1 - x0) * (width - ml - mr)

    def Y(v: float) -> float:
        return height - mb - (v - y0) / (y1 - y0) * (height - mt - mb)

    out = [
        f'<svg class="chart" viewBox="0 0 {width} {height}" role="img" aria-label="{escape(title)}: line chart; a data table follows">'
    ]
    for i in range(5):
        v = y0 + (y1 - y0) * i / 4
        y = Y(v)
        out.append(f'<line class="gr" x1="{ml}" x2="{width - mr}" y1="{y:.1f}" y2="{y:.1f}"/>')
        out.append(
            f'<text x="{ml - 6}" y="{y + 4:.1f}" text-anchor="end">{escape(f"{v:,.0f}" if y1 > 20 else f"{v:.1f}")}</text>'
        )
    out.append(
        f'<line class="ax" x1="{ml}" x2="{ml}" y1="{mt}" y2="{height - mb}"/><line class="ax" x1="{ml}" x2="{width - mr}" y1="{height - mb}" y2="{height - mb}"/>'
    )
    for d in (min(d for d, _ in pts), max(d for d, _ in pts)):
        out.append(f'<text x="{X(d):.1f}" y="{height - 10}" text-anchor="middle">{d.isoformat()}</text>')
    for k, s in enumerate(series):
        n = k % 4 + 1
        sp = sorted(s["points"])
        if not sp:
            continue
        path = f"M{X(sp[0][0]):.1f},{Y(sp[0][1]):.1f}"
        for (_, pv), (d2, v2) in zip(sp, sp[1:], strict=False):
            path += f" L{X(d2):.1f},{Y(pv):.1f} L{X(d2):.1f},{Y(v2):.1f}"
        out.append(f'<path class="ln c-ser{n}" d="{path}"/>')
        for d, v in sp:
            out.append(f'<circle class="dot{n}" cx="{X(d):.1f}" cy="{Y(v):.1f}" r="3"/>')
    out.append("</svg>")
    leg = "".join(
        f'<span class="row"><svg width="28" height="10" aria-hidden="true"><line class="c-ser{k % 4 + 1}" x1="0" x2="28" y1="5" y2="5" stroke-width="3"/></svg>{escape(s["label"])}</span>'
        for k, s in enumerate(series)
    )
    return trusted_html("".join(out) + f'<div class="legend">{leg}</div>')


def share_bars(rows: list[tuple[str, int]]) -> Markup:
    """Horizontal share bars; value in basis points."""
    out = ['<div role="img" aria-label="Market shares; table below">']
    for name, bp in rows:
        w = max(1, bp // 100)
        out.append(
            f'<div class="row between"><span>{escape(name)}</span><span class="num">{bp / 100:.1f}%</span></div>'
            f'<svg width="100%" height="12" viewBox="0 0 100 12" preserveAspectRatio="none" aria-hidden="true"><rect x="0" y="0" width="100" height="12" rx="4" fill="var(--line)"/><rect class="sh" x="0" y="0" width="{w}" height="12" rx="4"/></svg>'
        )
    out.append("</div>")
    return trusted_html("".join(out))
