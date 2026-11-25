// Traverse the grid between tile centres. An open threshold admits light;
// meeting wall corners seal the seam even on a perfect diagonal.
export function reachesTile(rows, x, y, goalX, goalY) {
  const wall = (col, row) => !rows[row]?.[col] || rows[row][col] === "#";
  if (wall(x, y) || wall(goalX, goalY)) return false;
  const dx = Math.abs(goalX - x), dy = Math.abs(goalY - y);
  const sx = Math.sign(goalX - x), sy = Math.sign(goalY - y);
  let crossedX = 0, crossedY = 0;
  while (x !== goalX || y !== goalY) {
    const nextX = (2 * crossedX + 1) * dy;
    const nextY = (2 * crossedY + 1) * dx;
    if (nextX === nextY && wall(x + sx, y) && wall(x, y + sy)) return false;
    if (nextX <= nextY) { x += sx; crossedX++; }
    if (nextY <= nextX) { y += sy; crossedY++; }
    if (wall(x, y)) return false;
  }
  return true;
}

// A clip on the cached background layer. People and room names are drawn
// separately and keep their original contrast.
export function clipLamp(ctx, rows, x, y, radius, size) {
  const col = Math.floor(x / size), row = Math.floor(y / size);
  const left = Math.max(0, Math.floor((x - radius) / size));
  const top = Math.max(0, Math.floor((y - radius) / size));
  const right = Math.min(rows[0].length - 1, Math.floor((x + radius) / size));
  const bottom = Math.min(rows.length - 1, Math.floor((y + radius) / size));
  ctx.beginPath();
  for (let j = top; j <= bottom; j++) {
    for (let i = left; i <= right; i++) {
      if (reachesTile(rows, col, row, i, j)) ctx.rect(i * size, j * size, size, size);
    }
  }
  ctx.clip();
}
