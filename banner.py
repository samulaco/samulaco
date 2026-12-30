"""Draws images/banner.svg: a name in squares that runs as Conway's Game of Life.

Squares that stay in place open into flowers. Each flower sends a ripple through the grid when it
opens. At the end the flowers turn into ripples, and the ripples bring the name back.

Run it again after a change:  python3 banner.py
"""
from math import cos, hypot, pi
from pathlib import Path

# What to draw
NAME = "SAMULACO"
COLUMNS, ROWS = 53, 15          # 53 columns, like a year on GitHub
NAME_COLUMN, NAME_ROW = 3, 4    # where the first letter starts
BUD_AGE, FLOWER_AGE = 5, 8      # generations a square stays in place before it opens

# Timing. A step is one generation of the game, or one move of the ripples
NAME_TIME, STEP_TIME = 2.4, 0.1     # seconds
FLOWER_STEPS = 8                    # how long all the flowers are shown before they turn into ripples
SPREAD_STEPS = 26                   # from the first flower that turns to the last

# Ripples, in squares
SPEED = 0.8                         # how far a ripple moves in one step
CREST = 3                           # from one ring to the next
SMALL, LARGE = (8, 1), (12, 1.1)     # how far a ripple reaches and how bright it starts
YELLOW_REACH = 5                    # a ripple keeps the color of its flower this far

# Size, in SVG units
CELL, SQUARE, MARGIN = 24, 19, 14

# Colors
GROUND, EMPTY, LIVE = "#2a8798", "#247a8a", "#f5f2ea"
PETAL, CENTER = "#f8c931", "#c8741a"
SHADES = (0.12, 0.24, 0.6, 0.95)    # how solid a ripple can be

LETTERS = {
    "S": ("01110", "10001", "10000", "01110", "00001", "10001", "01110"),
    "A": ("01110", "10001", "10001", "11111", "10001", "10001", "10001"),
    "M": ("10001", "11011", "10101", "10101", "10001", "10001", "10001"),
    "U": ("10001", "10001", "10001", "10001", "10001", "10001", "01110"),
    "L": ("10000", "10000", "10000", "10000", "10000", "10000", "11111"),
    "C": ("01110", "10001", "10000", "10000", "10000", "10001", "01110"),
    "O": ("01110", "10001", "10001", "10001", "10001", "10001", "01110"),
}


def name_cells():
    """The squares that spell the name."""
    return {
        (NAME_COLUMN + 6 * index + x, NAME_ROW + y)
        for index, letter in enumerate(NAME)
        for y, row in enumerate(LETTERS[letter])
        for x, bit in enumerate(row) if bit == "1"
    }


def next_generation(cells):
    """One step of the Game of Life. Nothing lives outside the grid."""
    neighbors = {}
    for x, y in cells:
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                near = (x + dx, y + dy)
                if (dx or dy) and 0 <= near[0] < COLUMNS and 0 <= near[1] < ROWS:
                    neighbors[near] = neighbors.get(near, 0) + 1
    return {cell for cell, count in neighbors.items() if count == 3 or (count == 2 and cell in cells)}


def generations():
    """Every generation as {square: age}, from the name until only still or blinking shapes are left."""
    history = [{cell: 0 for cell in name_cells()}]
    while len(history) < 400:
        last = history[-1]
        history.append({cell: last.get(cell, -1) + 1 for cell in next_generation(set(last))})
        if len(history) > 3 and set(history[-1]) == set(history[-3]):
            break
    for _ in range(FLOWER_AGE):
        last = history[-1]
        history.append({cell: last.get(cell, -1) + 1 for cell in next_generation(set(last))})
    return history


def groups(cells):
    """Splits squares into the shapes they form."""
    left, found = set(cells), []
    while left:
        shape, edge = set(), [left.pop()]
        while edge:
            x, y = edge.pop()
            shape.add((x, y))
            near = {(x + dx, y + dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1)} & left
            left -= near
            edge += near
        found.append(shape)
    return sorted(found, key=lambda shape: (middle(shape), len(shape)))


def middle(shape):
    """The center of a shape."""
    return sum(x for x, _ in shape) / len(shape), sum(y for _, y in shape) / len(shape)


def opening_ripples(history):
    """A small ripple for each shape whose squares are all flowers, at the step the last one opens: (x, y, step, size)."""
    ripples = []
    for step, generation in enumerate(history):
        for shape in groups(generation):
            ages = [generation[cell] for cell in shape]
            if min(ages) != FLOWER_AGE:
                continue
            x, y = middle(shape)
            if all(hypot(x - rx, y - ry) > 3 or step - start > 12 for rx, ry, start, _ in ripples):
                ripples.append((x, y, step, SMALL))
    return ripples


def ripple_light(ripples, step):
    """How bright each square is, and whether the ripple is still young: {square: (light, young)}."""
    light = {}
    for x, y, start, (reach, strength) in ripples:
        front = (step - start) * SPEED
        if not 0 < front < reach + 2 * CREST:
            continue
        for column in range(COLUMNS):
            for row in range(ROWS):
                distance = hypot(column - x, row - y)
                behind = front - distance
                if not -0.5 < behind < 1.75 * CREST or distance > reach:
                    continue
                wave = max(0, cos(2 * pi * (behind - 0.4) / CREST)) * (1 if behind < CREST / 2 else 0.45)
                bright = strength * wave * (1 - distance / reach) ** 0.7
                light[column, row] = max(light.get((column, row), (0, False)), (bright, distance < YELLOW_REACH))
    return light


def ripple_drawing(light):
    """The squares a ripple lights, grouped by shade and color."""
    shades = {}
    for cell, (bright, young) in light.items():
        shade = sum(bright > limit for limit in (0.08, 0.22, 0.42, 0.68)) - 1
        if shade >= 0:
            yellow = young and shade > 1
            shades.setdefault((shade if yellow else min(shade, 1), yellow), []).append(cell)
    return "".join(
        f'<path class="r{shade}{" y" if yellow else ""}" d="{squares(cells)}"/>'
        for (shade, yellow), cells in sorted(shades.items())
    )


def ending(history):
    """The last steps: flowers turn into ripples one after another, and each ripple uncovers the name it passes."""
    first = len(history)
    shapes = groups(history[-1])
    turns = [FLOWER_STEPS + round(index * 5 % len(shapes) * SPREAD_STEPS / max(1, len(shapes) - 1)) for index in range(len(shapes))]
    ripples = [(*middle(shape), first + turn, LARGE) for shape, turn in zip(shapes, turns)]
    arrival = {
        (x, y): min(start + hypot(x - rx, y - ry) / SPEED for rx, ry, start, _ in ripples) + 1
        for x, y in name_cells()
    }
    steps, generation, step = [], history[-1], first
    while True:
        alive = next_generation(set(generation))
        generation = {cell: generation.get(cell, -1) + 1 for cell in alive}
        waiting = {cell for shape, turn in zip(shapes, turns) if step < first + turn for cell in shape_area(shape)}
        name = {cell for cell, when in arrival.items() if when <= step}
        steps.append(({cell: age for cell, age in generation.items() if cell in waiting}, name))
        step += 1
        if len(name) == len(arrival) and not ripple_light(ripples, step):
            return steps, ripples


def shape_area(shape):
    """A shape and the squares around it, so a blinking shape stays whole."""
    return {(x + dx, y + dy) for x, y in shape for dx in (-1, 0, 1) for dy in (-1, 0, 1)}


def squares(cells):
    """One path with a square for each cell."""
    inset = MARGIN + (CELL - SQUARE) / 2 + 2
    side = SQUARE - 4
    return "".join(f"M{x * CELL + inset:g} {y * CELL + inset:g}h{side}v{side}h-{side}z" for x, y in sorted(cells))


def drawing(generation):
    """The squares, buds and flowers of one generation."""
    young = [cell for cell, age in generation.items() if age < BUD_AGE]
    parts = [f'<path d="{squares(young)}"/>'] if young else []
    for (x, y), age in sorted(generation.items()):
        if age >= BUD_AGE:
            kind = "f" if age >= FLOWER_AGE else "b"
            parts.append(f'<use href="#{kind}" x="{MARGIN + (x + .5) * CELL:g}" y="{MARGIN + (y + .5) * CELL:g}"/>')
    return "".join(parts)


def flower():
    """The bud and the open flower, centered on 0,0."""
    petals = "".join(f'<ellipse cy="-7" rx="3.6" ry="6.2" transform="rotate({angle})"/>' for angle in range(0, 360, 45))
    return (f'<g id="b" fill="{PETAL}" stroke="none"><circle r="6.5"/></g>'
            f'<g id="f" fill="{PETAL}" stroke="none">{petals}<circle r="4.6" fill="{CENTER}"/></g>')


def banner():
    """The whole picture."""
    history = generations()
    last_steps, last_ripples = ending(history)
    ripples = opening_ripples(history) + last_ripples
    steps = [(generation, set()) for generation in history[1:]] + last_steps
    width, height = COLUMNS * CELL + 2 * MARGIN, ROWS * CELL + 2 * MARGIN
    total = NAME_TIME + len(steps) * STEP_TIME
    percent = lambda seconds: f"{100 * seconds / total:.3f}%"

    style = f"""
.name{{animation:name {total:g}s linear infinite}}
.step{{opacity:0;animation:step {total:g}s linear infinite}}
.y{{fill:{PETAL};stroke:{PETAL}}}
{"".join(f".r{index}{{opacity:{shade}}}" for index, shade in enumerate(SHADES))}
@keyframes name{{0%,{percent(NAME_TIME)}{{opacity:1}}{percent(NAME_TIME + STEP_TIME * 2)},99.99%{{opacity:0}}100%{{opacity:1}}}}
@keyframes step{{0%,{percent(STEP_TIME)}{{opacity:1}}{percent(STEP_TIME * 3)},100%{{opacity:0}}}}
@media (prefers-reduced-motion:reduce){{.name,.step{{animation:none}}}}
"""
    moving = []
    for index, (generation, name) in enumerate(steps):
        water = {cell: light for cell, light in ripple_light(ripples, index + 1).items() if cell not in name and cell not in generation}
        shown = ripple_drawing(water) + (f'<path d="{squares(name)}"/>' if name else "") + drawing(generation)
        moving.append(f'<g class="step" style="animation-delay:{NAME_TIME + index * STEP_TIME - total:.2f}s">{shown}</g>\n')
    everything = [(x, y) for x in range(COLUMNS) for y in range(ROWS)]
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" role="img" aria-label="{NAME.lower()}">
<style>{style}</style>
<defs>{flower()}</defs>
<rect width="{width}" height="{height}" rx="18" fill="{GROUND}"/>
<path d="{squares(everything)}" fill="{EMPTY}" stroke="{EMPTY}" stroke-width="4" stroke-linejoin="round"/>
<g fill="{LIVE}" stroke="{LIVE}" stroke-width="4" stroke-linejoin="round">
<g class="name">{drawing(history[0])}</g>
{"".join(moving)}</g>
</svg>
"""


if __name__ == "__main__":
    target = Path(__file__).parent / "images" / "banner.svg"
    target.parent.mkdir(exist_ok=True)
    target.write_text(banner(), encoding="utf-8")
    print(f"{target.name}: {target.stat().st_size // 1024} KB")
