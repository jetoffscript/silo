export function boardPapers(records, floor, stage) {
  const board = ["", "下层换班板", "中层换班板", "上层换班板"][floor];
  const local = records.filter(e => !e.postedAt || e.postedAt === "三层换班板" || e.postedAt === board);
  const tag = {petition: "petition", resolution: "resolution", takeover: "resolution"}[stage];
  const priority = tag && local.findLast(e => e.tag === tag);
  const recent = local.filter(e => e !== priority).slice(-3).reverse();
  return priority ? [priority, ...recent] : recent;
}

// Stamped sheets share a clip on the edge of the board. The petition or
// resolution in the middle remains visible when a mayor has also posted.
export function paintMayorNotices(g, x, y, count) {
  for (let i = count - 1; i >= 0; i--) {
    const px = x - i * 2, py = y + i * 2;
    g.shade(px, py, 12, 12, "#5f5743", "#d6cca6", "#eee1ba");
  }
  g.r(x + 2, y + 3, 8, 1, "#918771");
  g.r(x + 2, y + 5, 6, 1, "#a59a7f");
  g.r(x + 7, y + 7, 4, 4, "#975943");
  g.r(x + 8, y + 8, 2, 2, "#d69b77");
  g.r(x + 4, y - 1, 4, 3, "#445b53");
  g.r(x + 5, y - 1, 2, 1, "#bdd0ad");
}
