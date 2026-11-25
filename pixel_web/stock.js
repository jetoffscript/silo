// The farm's tally is cumulative. Only a recorded loss at today's handover
// changes the field itself; past misses remain on the field tally rail.
export function paintHarvest(g, fixture, tile, count, today) {
  const x = fixture.x * tile,
    y = fixture.y * tile,
    w = fixture.w * tile,
    h = fixture.h * tile;
  const left = x + 5,
    right = x + w - 5,
    bottom = y + h - 4;
  if (today) {
    const top = bottom - 47;
    g.r(left, top, right - left, 40, "#504a35");
    for (let furrow = 0; furrow < 2; furrow++) {
      const fx = left + 4 + furrow * 14;
      g.r(fx, top + 2, 6, 33, "#5c543b");
      g.r(fx + 1, top + 3, 2, 31, "#79674a");
      // Pale cut stems among the soil, and the leaves actually taken off
      // the water-starved greens. No disease or permanent death is assumed.
      for (let j = 0; j < 3; j++) {
        const cy = top + 5 + j * 10,
          cx = fx + (j % 2);
        g.line(cx, cy + 4, cx, cy, "#89926a", 2);
        g.line(cx, cy + 3, cx + 3, cy + 1, "#6e8159");
        g.r(cx, cy, 2, 1, "#cec494");
        if (j === 1) {
          g.line(cx + 1, cy + 2, cx + 4, cy + 3, "#839164", 2);
          g.line(cx + 4, cy + 3, cx + 5, cy + 7, "#778359", 2);
        }
      }
    }
    const bx = right - 13,
      by = top + 22;
    g.shade(bx, by, 13, 10, "#584a37", "#957958", "#c0a279");
    for (let j = 0; j < 3; j++) {
      g.oval(
        bx + 3 + j * 3,
        by + 2 + (j % 2),
        2,
        2,
        ["#8f9b62", "#6e8154", "#9da46b"][j],
      );
    }
    g.r(bx + 1, by + 6, 11, 1, "#675941");
  }
  // A punched field slip for each missed harvest. Five fit across the rail.
  const railY = bottom - 13;
  g.shade(x + 2, railY, w - 4, 14, "#3c4939", "#716b4b", "#b2a67c");
  g.r(x + 4, railY + 3, w - 8, 2, "#424e3c");
  for (let j = 0; j < 5; j++) g.r(x + 5 + j * 6, railY + 3, 2, 2, "#c3bc98");
  for (let j = 0; j < Math.min(10, count); j++) {
    const px = x + 4 + (j % 5) * 6,
      py = railY + 2 + Math.floor(j / 5) * 5;
    g.r(px + 1, py + 1, 5, 6, "#58573f");
    g.r(px, py, 5, 6, "#d9c590");
    g.r(px + 1, py, 2, 1, "#766c4d");
    g.line(px + 1, py + 2, px + 3, py + 4, "#886849");
    g.r(px + 4, py + 5, 1, 1, "#716b4b");
  }
  return {
    kind: "harvest",
    x,
    y,
    w,
    h,
    label: "查看青菜畦收成记录，累计失收" + count + "畦",
  };
}

function repairTray(g, x, y, stack) {
  // The wrapped component has no inferred fault, serial number or owner.
  // A banded pack holds five job slips when the rails fill up.
  g.r(x, y + 8, 9, 4, "#354238");
  g.r(x + 1, y + 9, 7, 2, "#91a193");
  g.poly(
    [
      [x, y + 7],
      [x + 2, y + 4],
      [x + 6, y + 3],
      [x + 8, y + 5],
      [x + 8, y + 8],
      [x, y + 9],
    ],
    "#88968a",
  );
  g.line(x + 1, y + 7, x + 5, y + 4, "#b6b9a1");
  if (stack) {
    for (let k = 2; k >= 0; k--)
      g.r(x + 1 + k, y - k, 5, 8, k % 2 ? "#bba77d" : "#e3d1aa");
    g.r(x + 1, y + 4, 7, 2, "#976f50");
  } else {
    g.r(x + 4, y + 1, 4, 6, "#d6c492");
    g.r(x + 5, y + 2, 2, 1, "#80765a");
    g.r(x + 4, y + 6, 3, 1, "#a99872");
  }
}

export function paintRepairQueue(g, fixture, tile, count, hasLamp) {
  const x = fixture.x * tile,
    y = fixture.y * tile,
    w = fixture.w * tile,
    h = fixture.h * tile;
  const yy = y + h - 17;
  g.shade(x + 1, yy - 4, w - 2, 20, "#354338", "#636b58", "#a4a58a");
  g.r(x + 4, yy - 1, w - 8, 13, "#39493d");
  g.r(x + 4, yy + 11, w - 8, 2, "#b2a284");
  g.r(x + 4, yy + 13, w - 8, 2, "#4a5142");
  for (let dx = 6; dx < w - 5; dx += 10) {
    g.r(x + dx, yy + 9, 6, 1, "#76836b");
  }
  const bundles = count > 10 ? Math.floor(count / 5) : 0;
  const singles = count - bundles * 5,
    tickets = bundles + singles;
  const maxVisible = 10;
  for (let i = 0; i < Math.min(tickets, maxVisible); i++) {
    const secondRow = tickets > 5;
    const px = x + 4 + (i % 5) * 10 + (secondRow && i < 5 ? 2 : 0);
    const py = yy + (secondRow && i < 5 ? -5 : 0);
    repairTray(g, px, py, i < bundles);
  }
  // Lamp inspection occupies the upper right-hand end of the same table.
  // Its hit region stays separate from the queues in the front rack.
  const hitY = hasLamp ? yy - 1 : y;
  return {
    kind: "backlog",
    x: x + 1,
    y: hitY,
    w: w - 2,
    h: y + h - hitY,
    label: "查看检修台工单，待修" + count + "件",
  };
}
