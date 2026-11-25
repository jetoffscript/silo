// The simulation stays on its original tiles. These offsets let two walkers
// use opposite sides of a wide landing while their real routes cross.
function clearStep(a, b, landings) {
  if (a.floor !== b.floor) return null;
  const level = landings.get(a.floor);
  if (!level || level.row < 0) return null;
  const dx = b.x - a.x,
    dy = b.y - a.y;
  if (Math.abs(dx) + Math.abs(dy) !== 1) return null;
  const open = (x, y) =>
    level.tiles[y]?.[x] === "." && !level.blocked.has(x + "," + y);
  for (const p of [a, b]) {
    if (
      (!level.openPlan && Math.abs(p.y - level.row) > 1) ||
      !open(p.x, p.y) ||
      !open(p.x + dy, p.y - dx) ||
      !open(p.x - dy, p.y + dx)
    )
      return null;
  }
  return dx || dy * 2; // Signed horizontal or vertical travel.
}
const sameCell = (a, b) => a.floor === b.floor && a.x === b.x && a.y === b.y;
function windowFor(steps, i, center) {
  let first = i,
    last = i;
  while (first > 0 && center - first < 1.1 && steps[first - 1] === steps[i])
    first--;
  while (
    last + 1 < steps.length &&
    last + 1 - center < 1.1 &&
    steps[last + 1] === steps[i]
  )
    last++;
  return [Math.max(first, center - 1.1), Math.min(last + 1, center + 1.1)];
}
export function planPassing(routes, map) {
  const plans = new Map();
  if (!map?.floors) return plans;
  const landings = new Map(
    map.floors.map((level) => [
      level.floor,
      {
        tiles: level.tiles,
        openPlan: Boolean(level.fixtures),
        row: level.tiles.findIndex((row) => row.includes("=")),
        blocked: new Set((level.obstacles || []).map(([x, y]) => x + "," + y)),
      },
    ]),
  );
  const walkers = Array.from(routes, ([name, route]) => ({
    name,
    route,
    steps: route.slice(1).map((b, i) => clearStep(route[i], b, landings)),
  })).filter((w) => w.steps.some(Boolean));
  for (let a = 0; a < walkers.length; a++)
    for (let b = a + 1; b < walkers.length; b++) {
      const left = walkers[a],
        right = walkers[b];
      for (
        let i = 0;
        i < Math.min(left.steps.length, right.steps.length);
        i++
      ) {
        const dir = left.steps[i];
        if (!dir || right.steps[i] !== -dir) continue;
        const from = left.route[i],
          next = left.route[i + 1],
          other = right.route[i + 1];
        let center;
        if (sameCell(from, other) && sameCell(next, right.route[i]))
          center = i + 0.5;
        else if (
          sameCell(next, other) &&
          left.steps[i + 1] === dir &&
          right.steps[i + 1] === -dir
        )
          center = i + 1;
        else continue;
        // The walker farther from a door can give way sooner. Each person
        // returns to the centre of their real track before reaching a threshold.
        for (const walker of [left, right]) {
          const [start, end] = windowFor(walker.steps, i, center);
          if (!plans.has(walker.name)) plans.set(walker.name, []);
          plans
            .get(walker.name)
            .push({ start, center, end, dir: walker.steps[i] });
        }
      }
    }
  return plans;
}
export function passingOffset(plans, tick) {
  let strength = 0,
    direction = 0,
    nearCrossing = false;
  for (const pass of plans || []) {
    if (tick <= pass.start || tick >= pass.end) continue;
    const u =
      tick < pass.center
        ? (tick - pass.start) / (pass.center - pass.start)
        : (pass.end - tick) / (pass.end - pass.center);
    const smooth = u * u * (3 - 2 * u);
    if (smooth > strength) {
      strength = smooth;
      direction = pass.dir;
      // The names need space only while the two sprites are within one tile.
      nearCrossing = Math.abs(tick - pass.center) < 0.46;
    }
  }
  // Feet start at (0.5, 0.7) in a tile; the lower half has less room.
  return {
    nearCrossing,
    x: Math.abs(direction) === 2 ? -Math.sign(direction) * 0.31 * strength : 0,
    y:
      direction === 1
        ? 0.23 * strength
        : direction === -1
          ? -0.44 * strength
          : 0,
  };
}
