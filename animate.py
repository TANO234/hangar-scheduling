"""Draw the planned schedule and the shared-worker schedule as two GIFs."""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from make_data import load_fleet
from schedule import BAYS, WIDE_BAY, load_plan
from workers import WORKER_POOL, allocate

IMAGE_DIR = Path(__file__).parent / "images"
PLAN_GIF = IMAGE_DIR / "bay-allocation.gif"
WORKER_GIF = IMAGE_DIR / "worker-allocation.gif"

MS_PER_DAY = 90
END_HOLD_MS = 3000
MAX_BYTES = 5_000_000

WIDTH, HEIGHT = 720, 420
COLOURS = {"narrow": "#2f6fb0", "wide": "#c4621d"}
INK, MUTED, BACKGROUND, BAY_FILL, BAY_EDGE = "#1d2630", "#66727f", "#f7f8fa", "#ffffff", "#c3cad3"


def occupancy(stays, day):
    """Which aircraft is in each bay on this day. Refuses to hide a clash."""
    bays = {}
    for aircraft, stay in stays.items():
        if stay["start"] <= day < stay["finish"]:
            if stay["bay"] in bays:
                raise ValueError(
                    f"Day {day}: {stay['bay']} holds both {bays[stay['bay']]} and {aircraft}.")
            bays[stay["bay"]] = aircraft
    return bays


def text(draw, xy, words, size, colour=INK, anchor="la"):
    draw.text(xy, words, font=ImageFont.load_default(size=size), fill=colour, anchor=anchor)


def plane(draw, x, y, colour, scale):
    """A small top-down aircraft, nose up."""
    shape = [(0, -30), (5, -20), (5, -7), (31, 8), (31, 14), (5, 6), (4, 19), (13, 27), (13, 31),
             (0, 27), (-13, 31), (-13, 27), (-4, 19), (-5, 6), (-31, 14), (-31, 8), (-5, -7), (-5, -20)]
    draw.polygon([(x + px * scale, y + py * scale) for px, py in shape], fill=colour)


def frame(title, fleet, stays, day, timeline, workers):
    image = Image.new("RGB", (WIDTH, HEIGHT), BACKGROUND)
    draw = ImageDraw.Draw(image)
    body = {a["id"]: a["body"] for a in fleet}
    finished = sum(s["finish"] <= day for s in stays.values())

    text(draw, (24, 16), title, 22)
    text(draw, (WIDTH - 24, 16), f"Day {day}", 22, anchor="ra")
    text(draw, (24, 50), f"Finished: {finished} of {len(fleet)}", 15)
    if workers is not None:
        text(draw, (220, 50), f"Workers in use: {workers} of {WORKER_POOL}", 15)

    bays = occupancy(stays, day)
    for index, bay in enumerate(BAYS):
        x, y = 24 + (index % 3) * 228, 82 + (index // 3) * 148
        draw.rounded_rectangle([x, y, x + 216, y + 136], radius=10, fill=BAY_FILL,
                               outline=BAY_EDGE, width=2)
        text(draw, (x + 12, y + 9), bay + (" (wide or narrow)" if bay == WIDE_BAY else ""), 13, MUTED)
        aircraft = bays.get(bay)
        if aircraft:
            kind = body[aircraft]
            plane(draw, x + 108, y + 68, COLOURS[kind], 1.25 if kind == "wide" else 0.95)
            text(draw, (x + 108, y + 124), aircraft, 15, anchor="ms")
        else:
            text(draw, (x + 108, y + 72), "empty", 13, MUTED, "mm")

    for x, kind in ((24, "narrow"), (130, "wide")):
        draw.rectangle([x, 388, x + 12, 400], fill=COLOURS[kind])
        text(draw, (x + 18, 386), kind, 13, MUTED)
    text(draw, (WIDTH - 24, 386), "Made-up data", 13, MUTED, "ra")
    draw.rectangle([0, HEIGHT - 5, WIDTH * day / timeline, HEIGHT], fill=INK)
    return image, set(bays.values())


def render(path, title, fleet, stays, daily=None, timeline=None):
    """Write one GIF, one frame per day, and check every aircraft was drawn.

    timeline is the day both GIFs are measured against. A schedule that finishes
    sooner holds its last frame, so the two loop in step.
    """
    last_day = max(s["finish"] for s in stays.values())
    timeline = timeline or last_day
    frames, seen = [], set()
    for day in range(last_day + 1):
        workers = None
        if daily is not None:
            workers = sum(daily[day].values()) if day < len(daily) else 0
        image, drawn = frame(title, fleet, stays, day, timeline, workers)
        frames.append(image.quantize(colors=48, dither=Image.Dither.NONE))
        seen |= drawn

    missing = {a["id"] for a in fleet} - seen
    if missing:
        raise ValueError(f"{path.name}: never drawn: {sorted(missing)}")

    path.parent.mkdir(exist_ok=True)
    durations = [MS_PER_DAY] * (len(frames) - 1) + [END_HOLD_MS + (timeline - last_day) * MS_PER_DAY]
    frames[0].save(path, save_all=True, append_images=frames[1:], duration=durations,
                   loop=0, optimize=True)
    size = path.stat().st_size
    if size >= MAX_BYTES:
        raise ValueError(f"{path.name} is {size} bytes; the limit is {MAX_BYTES}.")
    return {"finish_day": last_day, "aircraft_drawn": len(seen), "bytes": size}


def main():
    fleet, plan = load_fleet(), load_plan()["plan"]
    jobs, daily = allocate(fleet, plan)
    timeline = max(s["finish"] for stays in (plan, jobs) for s in stays.values())
    for path, title, stays, log in (
            (PLAN_GIF, "Step 1: planned bays", plan, None),
            (WORKER_GIF, "Step 2: shared workers", jobs, daily)):
        info = render(path, title, fleet, stays, log, timeline)
        print(f"{path.parent.name}/{path.name}: finish day {info['finish_day']}, "
              f"{info['aircraft_drawn']} of {len(fleet)} aircraft drawn, {info['bytes'] / 1e6:.2f} MB")


if __name__ == "__main__":
    main()
