#!/usr/bin/env python3
"""Render a short animated README walkthrough from a real deterministic experiment."""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from chaos_factory.engine import run_experiment
from chaos_factory.scenario import load_scenario

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "docs" / "chaos-factory-demo.gif"
WIDTH, HEIGHT = 960, 540
BG = "#080d18"
PANEL = "#111b2c"
PANEL_ALT = "#0d1625"
TEXT = "#e8f0ff"
MUTED = "#8292ad"
CYAN = "#4dd9e8"
GREEN = "#62e6a6"
ORANGE = "#ffb86b"
RED = "#ff7185"
GRID = "#24344c"


def font(size: int, mono: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = (
        ["/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
         "/usr/share/fonts/truetype/liberation2/LiberationMono-Regular.ttf"]
        if mono else
        ["/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
         "/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf"]
    )
    for candidate in candidates:
        if Path(candidate).exists():
            return ImageFont.truetype(candidate, size)
    return ImageFont.load_default()


FONTS = {size: font(size) for size in (13, 15, 17, 20, 25, 31)}
MONO = {size: font(size, True) for size in (13, 15, 17)}


def label(draw: ImageDraw.ImageDraw, xy: tuple[int, int], value: str,
          size: int = 15, fill: str = TEXT, mono: bool = False) -> None:
    draw.text(xy, value, font=(MONO if mono else FONTS)[size], fill=fill)


def rounded(draw: ImageDraw.ImageDraw, box: tuple[int, int, int, int],
            fill: str = PANEL, outline: str | None = None, radius: int = 15) -> None:
    draw.rounded_rectangle(box, radius=radius, fill=fill, outline=outline, width=1)


def render(report: object, progress: float, stage: int, cursor: bool) -> Image.Image:
    image = Image.new("RGB", (WIDTH, HEIGHT), BG)
    draw = ImageDraw.Draw(image)
    draw.rectangle((0, 0, WIDTH, 5), fill=CYAN)
    label(draw, (34, 24), "VANTACORE  /  SYSTEMS LAB", 13, CYAN, True)
    label(draw, (34, 51), "CHAOS FACTORY", 31)
    label(draw, (36, 94), "DETERMINISTIC RESILIENCE EXPERIMENT", 13, MUTED, True)
    rounded(draw, (758, 35, 924, 72), PANEL, GRID, 18)
    draw.ellipse((776, 49, 786, 59), fill=GREEN)
    label(draw, (797, 46), "SIMULATION", 13, GREEN, True)

    rounded(draw, (32, 132, 928, 207), PANEL_ALT, GRID)
    label(draw, (52, 148), "EXPERIMENT / COMMAND", 13, MUTED, True)
    command = "chaos-factory run degraded-checkout --seed 42"
    visible = command[: int(len(command) * min(1.0, progress * 2.3))]
    label(draw, (52, 174), "$ " + visible + ("▌" if cursor else ""), 17, CYAN, True)

    # Metric values are sourced from the actual engine report.
    metrics = [
        ("RESILIENCE", f"{report.resilience_score:.1f}", "/ 100", CYAN),
        ("AVAILABILITY", f"{report.availability * 100:.1f}", "%", GREEN),
        ("ACCEPTED", f"{report.total_accepted:,}", "requests", TEXT),
        ("DROPPED", f"{report.total_dropped:,}", "requests", ORANGE),
    ]
    card_w = 210
    for index, (title, value, unit, accent) in enumerate(metrics):
        x = 32 + index * 226
        rounded(draw, (x, 225, x + card_w, 315), PANEL, GRID)
        label(draw, (x + 16, 240), title, 13, MUTED, True)
        label(draw, (x + 16, 265), value, 25, accent)
        label(draw, (x + 16, 294), unit, 13, MUTED)

    # Throughput graph progressively reveals the real per-second samples.
    rounded(draw, (32, 333, 622, 508), PANEL, GRID)
    label(draw, (52, 349), "REQUEST THROUGHPUT", 13, MUTED, True)
    label(draw, (52, 372), "Offered  /  Accepted  /  Dropped", 13, TEXT)
    chart = (62, 402, 596, 477)
    for tick in range(4):
        y = chart[3] - tick * (chart[3] - chart[1]) / 3
        draw.line((chart[0], y, chart[2], y), fill=GRID, width=1)
    samples = report.samples
    count = max(2, min(len(samples), int(len(samples) * progress)))
    visible_samples = samples[:count]
    max_value = max(1, max(sample.offered for sample in samples))

    def points(key: str) -> list[tuple[float, float]]:
        result = []
        for i, sample in enumerate(visible_samples):
            x = chart[0] + i * (chart[2] - chart[0]) / max(1, len(samples) - 1)
            y = chart[3] - getattr(sample, key) / max_value * (chart[3] - chart[1])
            result.append((x, y))
        return result

    for key, color in (("offered", CYAN), ("accepted", GREEN), ("dropped", ORANGE)):
        line_points = points(key)
        if len(line_points) > 1:
            draw.line(line_points, fill=color, width=3, joint="curve")
        if line_points:
            px, py = line_points[-1]
            draw.ellipse((px - 4, py - 4, px + 4, py + 4), fill=color)

    rounded(draw, (642, 333, 928, 508), PANEL, GRID)
    label(draw, (662, 349), "FAULT INJECTION", 13, MUTED, True)
    events = report.events
    rows = [
        ("LATENCY", "elevated response time", ORANGE),
        ("REQUEST LOSS", "partial request loss", RED),
        ("CAPACITY", "reduced service capacity", CYAN),
    ]
    for i, (name, detail, accent) in enumerate(rows):
        y = 385 + i * 38
        active = min(1.0, progress * 1.35) > (i * 0.22)
        draw.ellipse((662, y + 3, 672, y + 13), fill=accent if active else GRID)
        label(draw, (682, y), name, 13, accent if active else MUTED, True)
        label(draw, (682, y + 17), detail, 13, MUTED)

    label(draw, (34, 518), "SEE THE FAILURE. MEASURE THE IMPACT. REPLAY THE RUN.", 13, MUTED, True)
    return image


def main() -> None:
    scenario = load_scenario(ROOT / "examples" / "degraded-checkout.json")
    report = run_experiment(scenario, 42)
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    frames: list[Image.Image] = []
    # Reveal the command, then the measured dashboard, and hold the completed result.
    for step in range(24):
        frames.append(render(report, step / 23, 0, step % 2 == 0))
    for step in range(1, 19):
        frames.append(render(report, 1.0, 1, False))
    frames[0].save(
        OUTPUT,
        save_all=True,
        append_images=frames[1:],
        duration=[90] * 23 + [110] + [120] * 17 + [1500],
        loop=0,
        optimize=True,
        disposal=2,
    )
    check = Image.open(OUTPUT)
    if check.format != "GIF" or getattr(check, "n_frames", 1) < 30:
        raise RuntimeError("README demo asset is not a valid animated GIF")
    print(f"Rendered {OUTPUT.relative_to(ROOT)}: {check.size}, {check.n_frames} frames")


if __name__ == "__main__":
    main()
