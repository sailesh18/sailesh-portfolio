"""Professional inline SVG icon set (stroke style, currentColor) — no emoji anywhere.

svg(name, ...)  -> inline <svg> markup for the HTML components
mask_url(name)  -> CSS url(data:...) for mask/-webkit-mask, so CSS can paint an icon any colour
bg_url(name, c) -> CSS url(data:...) with a fixed stroke colour
"""
import urllib.parse

_P = {
    "target": '<circle cx="12" cy="12" r="8.5"/><circle cx="12" cy="12" r="4.2"/><circle cx="12" cy="12" r="1.1" fill="currentColor" stroke="none"/>',
    "briefcase": '<rect x="3" y="7.5" width="18" height="12.5" rx="2.5"/><path d="M9 7.5V6a2 2 0 0 1 2-2h2a2 2 0 0 1 2 2v1.5"/><path d="M3 12.5h18"/>',
    "pin": '<path d="M12 21s-6.5-5.3-6.5-9.8a6.5 6.5 0 0 1 13 0C18.5 15.7 12 21 12 21z"/><circle cx="12" cy="11" r="2.3"/>',
    "clock": '<circle cx="12" cy="12" r="8.5"/><path d="M12 7.5V12l3 2"/>',
    "calendar": '<rect x="3.5" y="5" width="17" height="15.5" rx="2.5"/><path d="M3.5 9.5h17M8 3v4M16 3v4"/>',
    "arrow": '<path d="M7 17L17 7M9.5 7H17v7.5"/>',
    "check": '<path d="M4.5 12.5l5 5L19.5 7"/>',
    "x": '<path d="M6.5 6.5l11 11M17.5 6.5l-11 11"/>',
    "spark": '<path d="M12 3.5v3.2M12 17.3v3.2M3.5 12h3.2M17.3 12h3.2M6 6l2.2 2.2M15.8 15.8L18 18M18 6l-2.2 2.2M8.2 15.8L6 18"/>',
    "user": '<circle cx="12" cy="8.2" r="3.7"/><path d="M4.8 20.2c1.2-3.4 3.9-5.2 7.2-5.2s6 1.8 7.2 5.2"/>',
    "chart": '<path d="M5 20v-8M11 20V5M17 20v-5.5"/><path d="M3 20h18"/>',
    "file-text": '<path d="M6 22a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h8a2.4 2.4 0 0 1 1.704.706l3.588 3.588A2.4 2.4 0 0 1 20 8v12a2 2 0 0 1-2 2z"/><path d="M14 2v5a1 1 0 0 0 1 1h5"/><path d="M10 9H8"/><path d="M16 13H8"/><path d="M16 17H8"/>',
    "sliders": '<path d="M10 5H3"/><path d="M12 19H3"/><path d="M14 3v4"/><path d="M16 17v4"/><path d="M21 12h-9"/><path d="M21 19h-5"/><path d="M21 5h-7"/><path d="M8 10v4"/><path d="M8 12H3"/>',
    "rotate-ccw": '<path d="M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8"/><path d="M3 3v5h5"/>',
}


def svg(name, size=14, sw=1.8, cls=""):
    p = _P.get(name)
    if p is None:
        return ""
    return (f'<svg class="ic {cls}" width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" '
            f'stroke="currentColor" stroke-width="{sw}" stroke-linecap="round" stroke-linejoin="round" '
            f'aria-hidden="true">{p}</svg>')


def _icon_svg(name, color, sw):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="{color}" '
            f'stroke-width="{sw}" stroke-linecap="round" stroke-linejoin="round">{_P.get(name, "")}</svg>')


def mask_url(name, sw=2):
    """CSS mask image: paint the glyph any colour via `background: currentColor` + mask."""
    return 'url("data:image/svg+xml,' + urllib.parse.quote(_icon_svg(name, "black", sw)) + '")'


def bg_url(name, color="#5b6585", sw=2):
    """Coloured SVG as a CSS background image (for glyphs on a separate background colour)."""
    return 'url("data:image/svg+xml,' + urllib.parse.quote(_icon_svg(name, color, sw)) + '")'
