// Each coordinate is one source pixel. Shared lighting and a small palette keep
// the three workshops readable at the same scale as their residents.
import { icon } from "./icons.js";
export const WIDTH = 636,
  HEIGHT = 328;
const tops = { 3: 18, 2: 120, 1: 222 };
const floors = { 3: "IT 部", 2: "农场", 1: "机械部" };
const palettes = {
  3: ["#192725", "#28403e", "#375553", "#54716a", "#72968a", "#a3bfa6"],
  2: ["#222b20", "#33402d", "#48563a", "#68744b", "#9ba56a", "#c6cb91"],
  1: ["#282720", "#39362a", "#504a38", "#6e624a", "#948062", "#b09a73"],
};
function painter(canvas) {
  const c = canvas.getContext("2d");
  c.imageSmoothingEnabled = false;
  const r = (x, y, w, h, color) => {
    c.fillStyle = color;
    c.fillRect(Math.round(x), Math.round(y), Math.round(w), Math.round(h));
  };
  function line(x1, y1, x2, y2, color, size = 1) {
    const n = Math.max(Math.abs(x2 - x1), Math.abs(y2 - y1), 1);
    for (let i = 0; i <= n; i++)
      r(x1 + ((x2 - x1) * i) / n, y1 + ((y2 - y1) * i) / n, size, size, color);
  }
  function shade(x, y, w, h, edge, body, light) {
    r(x, y, w, h, edge);
    r(x + 1, y + 1, w - 2, h - 2, body);
    r(x + 1, y + 1, w - 2, 1, light);
    r(x + 1, y + 2, 1, h - 3, light);
  }
  function poly(points, color) {
    const ys = points.map((p) => p[1]);
    for (let y = Math.min(...ys); y < Math.max(...ys); y++) {
      const xs = [];
      for (let i = 0; i < points.length; i++) {
        const [x1, y1] = points[i],
          [x2, y2] = points[(i + 1) % points.length];
        if ((y1 <= y && y2 > y) || (y2 <= y && y1 > y))
          xs.push(x1 + ((y - y1) * (x2 - x1)) / (y2 - y1));
      }
      xs.sort((a, b) => a - b);
      for (let n = 0; n + 1 < xs.length; n += 2)
        r(
          Math.ceil(xs[n]),
          y,
          Math.ceil(xs[n + 1]) - Math.ceil(xs[n]),
          1,
          color,
        );
    }
  }
  function oval(x, y, rx, ry, col) {
    for (let dy = -ry; dy <= ry; dy++) {
      const dx = Math.floor(rx * Math.sqrt(1 - (dy * dy) / (ry * ry)));
      r(x - dx, y + dy, dx * 2 + 1, 1, col);
    }
  }
  return { c, r, line, shade, poly, oval };
}
function random(seed) {
  return () => {
    seed = (Math.imul(1664525, seed) + 1013904223) >>> 0;
    return seed / 4294967296;
  };
}
function geology(g) {
  const { r, poly, line } = g,
    rng = random(183007);
  r(0, 0, WIDTH, HEIGHT, "#1a1e1b");
  const colors = [
    "#242822",
    "#2c3028",
    "#393b30",
    "#32352c",
    "#454435",
    "#242922",
    "#3c4035",
  ];
  for (let i = 0; i < 2400; i++) {
    let x = Math.floor(rng() * WIDTH),
      y = Math.floor(rng() * HEIGHT),
      w = 3 + Math.floor(rng() * 19),
      h = 2 + Math.floor(rng() * 7);
    if (x > 49 && x < 602 && y > 18 && y < 307) continue;
    const k = colors[Math.floor(rng() * colors.length)];
    poly(
      [
        [x, y + 1],
        [x + 4, y],
        [x + w, y],
        [x + w + 1, y + 2],
        [x + w - 4, y + h],
        [x - 2, y + h],
      ],
      k,
    );
    if (i % 4 === 0)
      line(x + 2, y, x + w - 3, y, k === "#393b30" ? "#505040" : "#393c30");
  }
  for (let i = 0; i < 55; i++) {
    const x = i % 2 ? Math.floor(rng() * 21) : 608 + Math.floor(rng() * 28),
      y = Math.floor(rng() * HEIGHT);
    line(x, y, x + 5, y + 3, "#171c18");
    line(x + 5, y + 3, x + 2, y + 8, "#171c18");
  }
}
function light(g, x, y, w, color, shape) {
  const { r, poly } = g;
  poly(
    [
      [x, y + 4],
      [x + w, y + 4],
      [x + w + 13, y + shape],
      [x - 13, y + shape],
    ],
    color + "0b",
  );
  poly(
    [
      [x + 3, y + 4],
      [x + w - 3, y + 4],
      [x + w + 3, y + shape - 7],
      [x - 3, y + shape - 7],
    ],
    color + "08",
  );
  r(x + 2, y - 4, 1, 5, "#111b18");
  r(x + w - 3, y - 4, 1, 5, "#111b18");
  r(x - 2, y, w + 4, 4, "#19231d");
  r(x, y + 1, w, 1, "#707966");
  r(x + 1, y + 3, w - 2, 2, color);
  r(x + 3, y + 5, w - 6, 1, color + "55");
}
function pipe(g, x, y, w, color, lightColor) {
  g.r(x, y, w, 6, "#1b201b");
  g.r(x, y + 1, w, 4, color);
  g.r(x, y + 1, w, 1, lightColor);
  for (let i = x + 6; i < x + w - 2; i += 26) {
    g.r(i, y - 1, 3, 8, "#282c25");
    g.r(i, y, 1, 6, lightColor);
  }
}
function duct(g, x, y, w, p) {
  const { r } = g;
  r(x, y, w, 12, p[0]);
  r(x + 1, y + 1, w - 2, 10, p[3]);
  for (let i = 3; i < w - 3; i += 4) {
    r(x + i, y + 3, 2, 7, p[1]);
    r(x + i, y + 2, 1, 1, p[4]);
  }
}
function door(g, x, y, p) {
  const { r, shade } = g;
  shade(x, y, 30, 37, p[0], p[2], p[3]);
  r(x + 3, y + 3, 24, 32, p[0]);
  shade(x + 4, y + 4, 21, 30, p[1], p[2], p[3]);
  r(x + 8, y + 9, 12, 8, p[1]);
  r(x + 9, y + 10, 10, 5, p[3]);
  r(x + 10, y + 10, 5, 1, p[4]);
  r(x + 20, y + 21, 3, 2, p[4]);
  r(x - 1, y + 36, 32, 2, p[3]);
}
function crate(g, x, y, w, h, p) {
  const { r, shade, line } = g;
  shade(x, y, w, h, p[0], p[2], p[4]);
  r(x + 3, y + 2, 2, h - 5, p[3]);
  r(x + w - 6, y + 2, 2, h - 5, p[1]);
  r(x + 2, y + h - 5, w - 4, 2, p[3]);
  line(x + 5, y + h - 5, x + w - 7, y + 3, p[3], 2);
  r(x + w - 10, y + 4, 4, 2, p[5]);
}
function notes(g, x, y, w, p) {
  const { r, shade } = g;
  shade(x, y, w, 17, p[0], p[2], p[3]);
  for (let j = 0; j < 3; j++) {
    r(x + 3 + j * (w / 3 - 1), y + 3 + (j % 2), 5, 8, p[(j % 2) + 4]);
    r(x + 4 + j * (w / 3 - 1), y + 6 + (j % 2), 3, 1, p[2]);
  }
}
function shelf(g, x, y, w, p, books = false) {
  const { r, shade } = g;
  r(x, y, w, 35, p[0]);
  r(x + 2, y + 1, w - 4, 31, p[1]);
  for (let j = 0; j < 2; j++) {
    for (let i = 0; i < Math.floor((w - 6) / 6); i++) {
      const h = 7 + ((i * 3 + j) % 5),
        dx = x + 4 + i * 6,
        dy = y + j * 15 + 15 - h;
      shade(
        dx,
        dy,
        5,
        h,
        p[1],
        books
          ? ["#68674e", "#555d53", "#4b6963", "#75705b"][(i + j) % 4]
          : p[2],
        p[3],
      );
      r(dx + 1, dy + 2, 3, 1, p[4]);
    }
    r(x + 1, y + 15 + j * 15, w - 2, 2, p[3]);
    r(x + 1, y + 17 + j * 15, w - 2, 1, p[0]);
  }
  r(x, y, 2, 36, p[3]);
  r(x + w - 2, y, 2, 36, p[3]);
}
function wall(g, f, y) {
  const { r, shade, line } = g,
    p = palettes[f],
    rng = random(890 + f);
  r(47, y - 3, 559, 94, "#131913");
  shade(48, y - 2, 557, 91, "#242b24", p[0], p[3]);
  r(52, y + 2, 549, 81, p[1]);
  for (let row = 0; row < 4; row++) {
    for (let col = 0; col < 17; col++) {
      const x = 53 + col * 36 - (row % 2) * 13;
      if (x < 51 || x > 582) continue;
      const yy = y + 3 + row * 15;
      r(x, yy, 32, 13, rng() > 0.52 ? p[1] : p[2] + "88");
      r(x, yy + 13, 33, 1, p[0] + "80");
      r(x + 32, yy + 1, 1, 12, p[0] + "85");
      r(x + 1, yy + 1, 2, 1, p[3] + "85");
    }
  }
  for (let j = 0; j < 170; j++) {
    let x = 53 + Math.floor(rng() * 545),
      yy = y + 3 + Math.floor(rng() * 62);
    r(x, yy, 1 + Math.floor(rng() * 3), 1, p[0] + "66");
  }
  r(51, y + 60, 550, 4, p[0]);
  r(51, y + 61, 550, 1, p[3]);
  r(51, y + 64, 550, 18, p[2]);
  for (let j = 0; j < 4; j++) {
    r(51, y + 65 + j * 5, 550, 1, j === 3 ? p[4] : p[3]);
    for (let i = 0; i < 19; i++)
      r(51 + i * 30 + (j % 2) * 13, y + 66 + j * 5, 1, 3, p[1]);
  }
  r(50, y + 80, 551, 3, p[4]);
  r(46, y + 83, 559, 6, "#202821");
  r(48, y + 83, 555, 1, "#7c7961");
  r(48, y + 86, 554, 1, "#41473b");
  r(49, y - 3, 554, 3, p[3]);
  r(49, y, 554, 2, p[0]);
  for (let i = 53; i < 598; i += 37) {
    r(i, y - 2, 2, 1, p[5]);
    r(i, y + 84, 2, 1, "#716f59");
  }
  for (let x of [51, 202, 368, 596]) {
    r(x, y + 2, 4, 60, p[0]);
    r(x + 1, y + 2, 1, 59, p[3]);
    r(x - 2, y + 2, 9, 3, p[2]);
    line(x + 3, y + 3, x + 11, y + 11, p[2], 2);
    r(x - 1, y + 57, 6, 5, p[2]);
  }
}
function itFloor(g, y) {
  const { r, shade, line } = g,
    p = palettes[3];
  for (let x of [76, 111, 146]) {
    shade(x, y + 18, 29, 45, p[0], "#202e2b", "#60726b");
    r(x + 2, y + 20, 25, 2, "#344c46");
    for (let j = 0; j < 5; j++) {
      const yy = y + 23 + j * 7;
      shade(x + 3, yy, 23, 6, "#142220", "#3c504b", "#526761");
      r(x + 5, yy + 2, 10, 1, "#1a2926");
      r(x + 5, yy + 4, 7, 1, "#273832");
      r(x + 19, yy + 2, 2, 2, ["#91bb8c", "#b69e63", "#77a79a"][(j + x) % 3]);
      r(x + 23, yy + 1, 1, 3, "#26352e");
    }
    r(x + 2, y + 62, 25, 2, p[0]);
  }
  for (let j = 0; j < 3; j++) {
    line(81 + j * 10, y + 16, 81 + j * 10, y + 9, "#546860");
    r(81 + j * 10, y + 8, 90 - j * 5, 2, "#1e302b");
    r(81 + j * 10, y + 8, 90 - j * 5, 1, "#62776b");
  }
  duct(g, 171, y + 15, 24, p);
  door(g, 207, y + 27, p);
  notes(g, 245, y + 21, 25, p);
  function terminal(x, yy, w) {
    shade(x, yy, w, 19, "#152320", "#51645c", "#819182");
    r(x + 3, yy + 3, w - 6, 12, "#1b302a");
    r(x + 4, yy + 4, w - 8, 9, "#315446");
    r(x + 5, yy + 5, w - 12, 1, "#779b77");
    for (let j = 0; j < 3; j++)
      r(
        x + 6,
        yy + 7 + j * 2,
        3 + ((j * 5) % Math.max(4, w - 12)),
        1,
        "#91b88b",
      );
    r(x + w - 5, yy + 16, 2, 1, "#a7c697");
    r(x + w / 2 - 2, yy + 19, 4, 3, "#34463c");
    r(x + w / 2 - 6, yy + 21, 13, 1, "#849184");
  }
  for (let x of [278, 328, 387]) {
    r(x, y + 51, 42, 4, p[0]);
    r(x, y + 51, 42, 1, p[4]);
    r(x + 3, y + 55, 3, 9, p[3]);
    r(x + 36, y + 55, 3, 9, p[2]);
    terminal(x + 3, y + 29, 26);
    r(x + 12, y + 49, 20, 2, "#879181");
    r(x + 18, y + 48, 12, 1, "#445e50");
  }
  shade(442, y + 18, 27, 45, p[0], p[2], p[3]);
  for (let j = 0; j < 4; j++) {
    shade(444, y + 20 + j * 10, 23, 9, p[1], p[3], p[4]);
    r(452, y + 23 + j * 10, 6, 2, p[1]);
  }
  shelf(g, 481, y + 26, 65, p, true);
  shelf(g, 554, y + 28, 35, p, true);
  duct(g, 535, y + 8, 39, p);
  light(g, 134, y + 7, 41, "#c3d2af", 51);
  light(g, 292, y + 7, 63, "#c3d9c0", 51);
  light(g, 446, y + 7, 43, "#d3d7b0", 50);
}
function farmFloor(g, y) {
  const { r, shade, poly, oval, line } = g,
    p = palettes[2];
  pipe(g, 57, y + 11, 132, "#53664c", "#829076");
  door(g, 68, y + 27, p);
  notes(g, 108, y + 25, 32, p);
  shelf(g, 150, y + 29, 38, p);
  const rng = random(7821);
  function plantBed(x, yy, w, tall, sow) {
    shade(x, yy, w, 8, "#233022", "#6b6442", "#b2a36a");
    r(x + 3, yy + 1, w - 6, 2, "#3f432a");
    r(x + 4, yy + 7, 3, 6, "#38442c");
    r(x + w - 7, yy + 7, 3, 6, "#38442c");
    for (let i = 6; i < w - 4; i += 7) {
      const h = 5 + Math.round(rng() * tall),
        px = x + i;
      line(px, yy + 1, px - 1, yy - h, "#98a851");
      for (let j = 0; j < h; j += 3) {
        let spread = 3 + Math.floor(rng() * 4);
        const py = yy - j;
        poly(
          [
            [px, py],
            [px - spread, py - 1],
            [px - spread - 1, py - 4],
            [px - 3, py - 4],
          ],
          sow ? "#6e9253" : "#73944e",
        );
        poly(
          [
            [px, py - 1],
            [px + 1, py - 5],
            [px + spread, py - 6],
            [px + spread, py - 3],
          ],
          sow ? "#97ac64" : "#96a85d",
        );
        r(px - 3, py - 3, 2, 1, "#a4ba6e");
      }
      if (!sow && i % 3) {
        r(px + 1, yy - 3, 2, 3, "#c38e4c");
        r(px + 1, yy - 3, 1, 1, "#e0b96d");
      }
    }
  }
  for (let x of [209, 286, 369]) {
    shade(x, y + 18, 70, 31, p[0], "#35452e", "#698060");
    for (let j = 0; j < 4; j++) {
      r(x + 3 + j * 16, y + 20, 13, 26, "#435c3b");
      r(x + 4 + j * 16, y + 21, 2, 23, "#5b714b");
      line(x + 5 + j * 16, y + 34, x + 12 + j * 16, y + 23, "#4c6842");
    }
    r(x + 2, y + 43, 66, 2, "#7d8960");
    plantBed(x + 2, y + 55, 66, 8, x === 209);
    plantBed(x + 6, y + 61, 62, 5, x === 209);
  }
  for (let x of [223, 302, 383]) light(g, x, y + 11, 44, "#e4df9c", 44);
  shade(456, y + 29, 25, 33, "#263825", "#5b7053", "#93a278");
  oval(468, y + 30, 12, 4, "#819177");
  r(457, y + 41, 23, 3, "#354b3a");
  r(457, y + 56, 23, 2, "#3a503b");
  pipe(g, 476, y + 50, 20, "#697755", "#9da081");
  shelf(g, 499, y + 26, 47, p);
  for (let x of [551, 575]) crate(g, x, y + 47, 20, 15, p);
  crate(g, 554, y + 33, 20, 14, p);
  r(471, y + 15, 98, 2, "#70795a");
  r(472, y + 17, 1, 9, "#929b72");
  light(g, 92, y + 7, 40, "#d8d2a0", 49);
  light(g, 517, y + 7, 36, "#e3d9a3", 47);
}
function mechanicalFloor(g, y) {
  const { r, shade, oval, line } = g,
    p = palettes[1];
  const iron = ["#252921", "#494a3e", "#646250", "#85806a", "#aaa084"];
  pipe(g, 56, y + 13, 140, "#715d43", "#9b8566");
  for (let x of [76, 119, 161]) {
    r(x, y + 17, 8, 17, "#252921");
    r(x + 1, y + 17, 5, 17, "#79654d");
    r(x + 2, y + 17, 1, 17, "#9b8464");
    r(x - 1, y + 28, 9, 3, "#4b493b");
  }
  function pump(x, yy, s) {
    r(x - s - 2, yy + 10, s * 2 + 20, 8, iron[0]);
    shade(x - s, yy + 10, s * 2 + 15, 5, iron[0], iron[2], iron[3]);
    shade(x, yy - 8, s + 15, 17, iron[0], iron[2], iron[3]);
    for (let i = 0; i < 5; i++) r(x + s - 1 + i * 3, yy - 7, 1, 14, iron[1]);
    oval(x, yy, s, s, iron[0]);
    oval(x, yy, s - 2, s - 2, iron[3]);
    oval(x, yy, s - 4, s - 4, iron[1]);
    for (let i = 0; i < 7; i++) {
      const a = (i * Math.PI * 2) / 7;
      line(
        x + 3 * Math.cos(a),
        yy + 3 * Math.sin(a),
        x + (s - 6) * Math.cos(a + 0.4),
        yy + (s - 6) * Math.sin(a + 0.4),
        iron[2],
        2,
      );
    }
    oval(x, yy, 4, 4, iron[3]);
    oval(x, yy, 2, 2, iron[1]);
    r(x - s - 9, yy - 2, 10, 5, iron[2]);
    r(x - s - 8, yy - 3, 2, 7, iron[3]);
  }
  pump(102, y + 48, 16);
  pump(153, y + 48, 13);
  duct(g, 179, y + 31, 18, p);
  notes(g, 211, y + 22, 29, p);
  door(g, 247, y + 26, p);
  shade(295, y + 23, 52, 25, p[0], "#635a42", "#958266");
  for (let j = 0; j < 6; j++) {
    r(301 + j * 7, y + 27, 2, 11 - (j % 3) * 2, "#292f28");
    r(301 + j * 7, y + 26, 3, 3, j % 2 ? "#9a9681" : "#9c7850");
  }
  r(290, y + 50, 66, 5, iron[0]);
  r(290, y + 50, 66, 2, "#a18b67");
  r(295, y + 55, 4, 10, p[2]);
  r(348, y + 55, 4, 10, p[2]);
  crate(g, 316, y + 54, 20, 10, p);
  for (let x of [379, 401, 423]) {
    shade(x, y + 26, 19, 34, p[0], iron[1], iron[3]);
    oval(x + 9, y + 33, 5, 5, "#2e342a");
    oval(x + 9, y + 33, 4, 4, "#b7ac83");
    line(x + 9, y + 33, x + 11, y + 30, "#534c38");
    r(x + 4, y + 45, 11, 2, p[0]);
    r(x + 5, y + 50, 3, 3, "#ad8256");
    r(x + 10, y + 50, 3, 3, "#87946d");
  }
  pipe(g, 446, y + 12, 150, "#665844", "#8e7b61");
  shelf(g, 460, y + 27, 50, p);
  for (let x of [524, 554, 576]) crate(g, x, y + 47, 22, 16, p);
  crate(g, 546, y + 31, 27, 16, p);
  crate(g, 577, y + 35, 18, 12, p);
  for (let x of [83, 141, 311, 396, 525]) light(g, x, y + 5, 25, "#e0be83", 50);
  for (let x = 94; x < 165; x += 9) {
    line(x, y + 74, x + 5, y + 71, "#aa8a50", 2);
  }
}
function shaft(g) {
  const { r, shade, line } = g;
  const x = 23;
  shade(x, 14, 25, 300, "#24291f", "#222923", "#6e705b");
  r(x + 4, 17, 2, 294, "#595e4b");
  r(x + 19, 17, 2, 294, "#636550");
  for (let y = 18; y < 311; y += 10) {
    r(x + 6, y, 12, 2, "#6c715b");
    r(x + 7, y + 2, 10, 1, "#343c30");
  }
  for (let f = 1; f <= 3; f++) {
    let y = tops[f];
    r(x - 2, y + 75, 27, 4, "#7e8069");
    r(x - 1, y + 78, 26, 4, "#3e4739");
    for (let i = 0; i < 5; i++)
      line(x + i * 5, y + 80, x + i * 5 + 3, y + 77, "#aa9864");
    r(x - 2, y + 32, 6, 12, "#1c241e");
    r(x - 1, y + 34, 3, 3, "#9fba8c");
    r(x - 1, y + 40, 3, 2, "#6b7660");
  }
  for (let y of [16, 118, 220, 311]) {
    r(19, y, 32, 2, "#74745d");
    r(20, y + 2, 30, 3, "#3e4437");
  }
  for (let x of [51, 600]) {
    r(x, 14, 3, 295, "#424439");
    for (let y = 16; y < 309; y += 19) {
      r(x - 1, y, 5, 3, "#555748");
      r(x, y, 1, 1, "#939078");
    }
  }
}
function workshopDetails(g) {
  const { r, poly, line, oval, shade } = g;
  // Split lighting at the ceiling. Pipes, trays and cable runs connect the work bays.
  let y = tops[3];
  for (let x of [77, 112, 147]) {
    for (let j = 0; j < 5; j++) {
      const row = y + 25 + j * 7;
      r(x + 4, row, 5 + (j % 3) * 2, 1, "#637e73");
      r(x + 17, row, 1, 1, "#b9d3a2");
      if ((x + j) % 3 === 0) r(x + 22, row + 1, 1, 1, "#ceaa66");
    }
    line(x + 6, y + 63, x + 8, y + 66, "#2b392f");
    r(x + 9, y + 66, 14, 1, "#2b392f");
  }
  for (const x of [281, 331, 390]) {
    r(x + 4, y + 33, 18, 1, "#3f6552");
    r(x + 6, y + 35, 8, 1, "#a7cf95");
    r(x + 6, y + 37, 5, 1, "#81ad7f");
    r(x + 7, y + 40, 10, 1, "#6a9d77");
    r(x + 6, y + 46, 2, 1, "#b3c194");
  }
  shade(256, y + 7, 16, 5, "#25342c", "#506253", "#748071");
  r(258, y + 9, 3, 1, "#bbbc83");
  for (const x of [315, 343, 419]) {
    r(x, y + 56, 2, 6, "#34473c");
    r(x - 2, y + 62, 6, 1, "#384b40");
  }
  y = tops[2];
  // The open irrigation channel and different crop ages are visible from the aisle.
  poly(
    [
      [425, y + 65],
      [464, y + 65],
      [473, y + 69],
      [431, y + 69],
    ],
    "#283e35",
  );
  line(425, y + 65, 463, y + 65, "#a3a474");
  line(432, y + 70, 474, y + 70, "#858467");
  for (const [dx, dy, len] of [
    [430, 66, 9],
    [442, 67, 7],
    [454, 66, 7],
    [460, 68, 5],
    [433, 68, 6],
  ])
    r(dx, y + dy, len, 1, "#789c7e");
  for (let i = 0; i < 17; i++) {
    const x = 291 + ((i * 13) % 59),
      yy = y + 43 + ((i * 7) % 12);
    r(x, yy, 2, 3, ["#b67c46", "#c08c51", "#cc995b"][i % 3]);
    r(x, yy, 1, 1, "#dcb471");
    r(x + 1, yy - 1, 1, 1, "#859651");
  }
  for (let i = 0; i < 11; i++) {
    const x = 376 + i * 5,
      yy = y + 46 + ((i * 3) % 9);
    line(x, yy, x + 3, yy - 9, "#a5a65a");
    r(x + 2, yy - 8, 2, 3, "#bec175");
    r(x, yy - 6, 2, 2, "#b2b86c");
  }
  for (let i = 0; i < 8; i++) r(213 + i * 7, y + 57, 3, 1, "#8f9b62");
  r(465, y + 11, 2, 14, "#7e8263");
  r(463, y + 22, 6, 2, "#3c4b35");
  r(560, y + 31, 8, 2, "#9c8858");
  r(577, y + 45, 6, 2, "#ae9a67");
  y = tops[1];
  for (const x of [100, 151]) {
    const radius = x === 100 ? 10 : 8;
    oval(x + 2, y + 48, radius, radius, "#42473a");
    for (let i = 0; i < 6; i++) {
      const a = (i * Math.PI) / 3;
      const pt = (dist, da) => [
        Math.round(x + 2 + Math.cos(a + da) * dist),
        Math.round(y + 48 + Math.sin(a + da) * dist),
      ];
      poly(
        [pt(3, 0), pt(radius, 0.12), pt(radius, 0.54), pt(radius - 3, 0.66)],
        "#9c7e57",
      );
      const h = pt(radius - 1, 0.24);
      r(h[0], h[1], 1, 1, "#c2a16d");
    }
    oval(x + 2, y + 48, 3, 3, "#706e54");
    r(x + 1, y + 47, 2, 1, "#aaa482");
  }
  pipe(g, 270, y + 12, 44, "#7c5c43", "#a68158");
  for (let i = 0; i < 10; i++) r(320 + i * 3, y + 11, 1, 2, "#716956");
  shade(455, y + 14, 12, 9, "#31372c", "#655744", "#948066");
  r(458, y + 17, 2, 3, "#c49261");
  r(361, y + 7, 2, 21, "#514f3c");
  r(359, y + 27, 5, 2, "#9a8566");
  r(359, y + 28, 1, 3, "#a18c69");
  r(360, y + 30, 4, 1, "#a18c69");
  for (let x of [382, 404, 426]) {
    r(x, y + 49, 2, 2, "#c08c65");
    r(x + 6, y + 49, 2, 2, "#9aa77b");
  }
}
function prepareBackground() {
  const canvas = document.createElement("canvas");
  canvas.width = WIDTH;
  canvas.height = HEIGHT;
  const g = painter(canvas);
  geology(g);
  for (const f of [3, 2, 1]) wall(g, f, tops[f]);
  itFloor(g, tops[3]);
  farmFloor(g, tops[2]);
  mechanicalFloor(g, tops[1]);
  workshopDetails(g);
  shaft(g);
  return canvas;
}
// Coat, undershirt, hair, complexion, headwear and personal tool remain stable
// when a resident transfers to another department or a saved game is reopened.
const cast = {
  雪莉: ["#bc8651", "#424f49", "#553f2e", "#d1a27c", "bun", "key"],
  季师傅: ["#839980", "#4d554e", "#aaa394", "#bd926e", "cap", "wrench"],
  阿岚: ["#5e9399", "#ac895a", "#363833", "#dfae85", "band", "wrench"],
  陈冬: ["#b77a4f", "#626b58", "#483a2f", "#bb8763", "helmet", "lamp"],
  吴禾: ["#99906f", "#465a51", "#564136", "#c69976", "bob", "book"],
  卢青: ["#7d9398", "#6d6955", "#37362c", "#ac7858", "visor", "meter"],
  苏牧: ["#957887", "#4e6559", "#634d3b", "#d7ab7d", "curly", "bag"],
  柏宁: ["#8e9b62", "#6d624b", "#3e3630", "#c49578", "scarf", "box"],
  农场值班员: ["#789858", "#a69b65", "#65513b", "#be8f67", "cap", "book"],
  晚班领班: ["#ab8762", "#6e7457", "#433b31", "#d1a37c", "band", "key"],
  林禾: ["#819956", "#5e7261", "#372f28", "#bf9069", "straw", "spade"],
  唐梅: ["#a27583", "#738853", "#5d4534", "#dcad83", "bun", "plant"],
  罗川: ["#ad9b70", "#546953", "#443c30", "#af7e5e", "visor", "book"],
  周梨: ["#b69c58", "#73875e", "#5f4533", "#e0b080", "braid", "plant"],
  何晓: ["#779589", "#6f6652", "#35352e", "#c89670", "bob", "box"],
  许澄: ["#a9795a", "#6f7c67", "#685243", "#bb8b68", "curly", "bag"],
  档案值班员: ["#688c90", "#859889", "#534b3d", "#cfa07b", "visor", "book"],
  顾言: ["#899c95", "#60777b", "#333a35", "#bf906d", "part", "book"],
  林澈: ["#a3a273", "#567c79", "#594735", "#dab08b", "helmet", "lamp"],
  秦雨: ["#977a88", "#4d7477", "#39352f", "#b88a66", "braid", "meter"],
  孟兰: ["#b2a18d", "#657e75", "#51432f", "#d3a17e", "bun", "book"],
  江柏: ["#83939c", "#7f7258", "#494137", "#ba8966", "cap", "box"],
  沈安: ["#718c75", "#789596", "#3a3632", "#dfa77a", "band", "wrench"],
  童宁: ["#9299b0", "#627780", "#68503a", "#cba182", "bob", "bag"],
};
const hash = (s) =>
  Array.from(s).reduce((a, c) => (a * 31 + c.charCodeAt(0)) >>> 0, 0);
function tint(color, factor) {
  const n = parseInt(color.slice(1), 16);
  return (
    "#" +
    [n >> 16, (n >> 8) & 255, n & 255]
      .map((v) =>
        Math.min(255, Math.round(v * factor))
          .toString(16)
          .padStart(2, "0"),
      )
      .join("")
  );
}
function personSprite(g, name, x, feet, pose = 0, flip = false) {
  const data = cast[name] || Object.values(cast)[hash(name) % 24];
  const [coat, shirt, hair, skin, hat, tool] = data;
  const { c } = g;
  c.save();
  c.translate(Math.round(x), Math.round(feet));
  if (flip) c.scale(-1, 1);
  const h = hash(name),
    tall = h % 3,
    body = -13 - tall,
    head = body - 9,
    ink = "#242b24",
    pants = tint(shirt, 0.7),
    shoe = "#373a2f",
    arm = pose === 3 ? -2 : 0;
  const r = (x, y, w, hh, col) => g.r(x, y, w, hh, col);
  // Each pose preserves one solid outline so a moving worker reads over busy gear.
  r(-4, -8, 9, 6, ink);
  r(-4, -7, 4, 6, pants);
  r(1, -7, 4, 6, shirt);
  r(-4 + (pose === 1 ? -2 : 0), -3, 4, 3, ink);
  r(1 + (pose === 2 ? 2 : 0), -3, 4, 3, ink);
  r(-4 + (pose === 1 ? -2 : 0), -2, 4, 1, shoe);
  r(1 + (pose === 2 ? 2 : 0), -2, 4, 1, shoe);
  r(-5, body, 10, -body - 7, ink);
  r(-6, body + 2, 12, 6, ink);
  r(-4, body + 1, 8, -body - 8, coat);
  r(-5, body + 2, 3, 5, tint(coat, 1.18));
  r(2, body + 2, 3, 5, tint(coat, 0.78));
  r(-4, -9, 9, 2, tint(coat, 0.78));
  r(-1, body + 1, 3, 4, shirt);
  r(0, body + 5, 1, 4, shirt);
  r(-3, body + 6, 2, 1, tint(coat, 1.22));
  r(-6, body + 5, 3, 4, tint(coat, 0.86));
  r(-6, body + 8, 2, 2, skin);
  r(4, body + 5 + arm, 3, 4, coat);
  r(5, body + 8 + arm, 2, 2, skin);
  r(-4, head + 1, 9, 8, ink);
  r(-3, head, 6, 2, hair);
  r(-3, head + 2, 7, 6, skin);
  r(2, head + 4, 3, 2, skin);
  r(-3, head + 6, 2, 2, tint(skin, 0.78));
  r(0, head + 8, 3, 2, tint(skin, 0.85));
  r(2, head + 4, 1, 1, "#36382d");
  r(-4, head + 2, 2, 4, hair);
  r(-3, head + 1, 6, 2, hair);
  r(-1, head, 3, 1, tint(hair, 1.24));
  if (hat === "helmet" || hat === "straw" || hat === "cap") {
    const base =
      hat === "helmet"
        ? "#c0a86b"
        : hat === "straw"
          ? "#bbaa6a"
          : tint(coat, 0.8);
    r(-4, head - 1, 8, 3, ink);
    r(-3, head - 2, 6, 3, base);
    r(-4, head, 9, 2, base);
    r(
      hat === "straw" ? -6 : -4,
      head + 2,
      hat === "straw" ? 13 : 10,
      1,
      tint(base, 1.17),
    );
    r(-1, head - 2, 2, 1, tint(base, 1.24));
    if (hat === "helmet") r(2, head, 2, 2, "#e8d694");
  }
  if (hat === "bun") {
    r(-6, head, 4, 4, hair);
    r(-5, head - 1, 3, 2, tint(hair, 1.2));
    r(-4, head + 2, 2, 5, hair);
  }
  if (hat === "braid") {
    r(-5, head + 3, 3, 5, hair);
    r(-6, head + 7, 3, 4, hair);
    r(-6, head + 10, 2, 1, coat);
  }
  if (hat === "bob") {
    r(-5, head + 2, 3, 7, hair);
    r(-4, head + 7, 3, 2, tint(hair, 1.2));
    r(2, head + 2, 2, 2, hair);
  }
  if (hat === "band") {
    r(-4, head + 2, 9, 2, tint(shirt, 1.32));
    r(-6, head + 4, 3, 2, shirt);
  }
  if (hat === "visor") {
    r(-2, head + 4, 6, 1, "#414a3d");
    r(0, head + 4, 1, 1, "#b2c9aa");
    r(3, head + 4, 1, 1, "#b2c9aa");
  }
  if (hat === "curly") {
    r(-5, head, 9, 3, hair);
    r(-4, head - 1, 3, 2, hair);
    r(0, head - 2, 3, 3, tint(hair, 1.2));
  }
  if (hat === "scarf") {
    r(-3, body, 7, 2, "#be8b61");
    r(-3, body + 2, 2, 4, "#ad7953");
  }
  const ty = body + 8 + arm;
  if (tool === "wrench") {
    r(6, ty - 1, 1, 5, "#adb09a");
    r(5, ty - 3, 1, 3, "#adb09a");
    r(7, ty - 3, 1, 3, "#adb09a");
    r(5, ty - 1, 3, 1, "#adb09a");
  }
  if (tool === "book") {
    r(4, ty - 2, 5, 6, "#494c38");
    r(5, ty - 2, 3, 4, "#d5c79d");
    r(5, ty, 2, 1, "#8a896c");
  }
  if (tool === "bag" || tool === "box") {
    r(3, ty, 6, 5, "#705e40");
    r(4, ty, 5, 1, "#b09768");
    r(5, ty - 2, 3, 2, "#907b51");
  }
  if (tool === "spade") {
    r(7, ty - 8, 1, 15, "#a28d68");
    r(6, ty + 5, 3, 3, "#737e66");
    r(7, ty + 8, 1, 1, "#8f9a7f");
  }
  if (tool === "plant") {
    r(6, ty - 3, 1, 5, "#809a57");
    r(4, ty - 5, 2, 2, "#a6b873");
    r(7, ty - 6, 2, 3, "#90a666");
    r(5, ty + 1, 4, 3, "#ad7957");
  }
  if (tool === "meter" || tool === "lamp") {
    r(5, ty - 1, 4, 5, "#414c3e");
    r(6, ty, 2, 2, tool === "lamp" ? "#e9c67e" : "#acbb94");
  }
  if (tool === "key") {
    r(6, ty, 2, 2, "#cfb880");
    r(7, ty + 2, 1, 3, "#b39b6d");
  }
  c.restore();
}
export function portrait(name) {
  const c = document.createElement("canvas");
  c.width = 20;
  c.height = 28;
  c.className = "portrait";
  c.setAttribute("aria-hidden", "true");
  personSprite(painter(c), name, 9, 27);
  return c;
}
const stationX = {
  农场值班室: 118,
  农场门口: 77,
  中层水渠: 455,
  中层苗圃: 230,
  中层仓房: 537,
  中层种植区: 320,
  中层种子库: 578,
  中层值班室: 171,
  中层换班板: 134,
  机械部: 212,
  主水表间: 383,
  机械部夜班室: 251,
  机械部工具间: 306,
  下层泵房: 109,
  下层工单室: 208,
  下层仪表间: 422,
  下层休息室: 487,
  下层库房: 568,
  下层换班板: 229,
  上层档案室: 507,
  上层登记台: 270,
  上层灯具间: 180,
  上层线路间: 104,
  上层文书室: 393,
  上层仓房: 572,
  上层接线台: 320,
  上层资料室: 452,
  上层换班板: 252,
};
function positions(people) {
  const out = new Map();
  for (const f of [1, 2, 3]) {
    const row = people.filter((p) => Number(p.floor) === f);
    const used = [];
    for (const p of row.sort(
      (a, b) =>
        (stationX[a.place] || 300) - (stationX[b.place] || 300) ||
        a.name.localeCompare(b.name, "zh"),
    )) {
      let x = stationX[p.place] || 75 + (hash(p.place || p.name) % 499);
      let choices = [0];
      for (let d = 20; d < 550; d += 20) choices.push(d, -d);
      x =
        choices
          .map((delta) => x + delta)
          .find(
            (px) =>
              px >= 65 &&
              px <= 586 &&
              used.every((u) => Math.abs(u - px) >= 19),
          ) ?? x;
      used.push(x);
      out.set(p.name, {
        x,
        y: tops[f] + 73 + (hash(p.name) % 5),
        floor: f,
        place: p.place,
      });
    }
  }
  return out;
}
export class SiloMap {
  constructor(canvas, container, tags, onPick) {
    this.g = painter(canvas);
    this.container = container;
    this.onPick = onPick;
    this.bg = prepareBackground();
    this.routes = new Map();
    this.buttons = new Map();
    this.locations = new Map();
    this.selected = "";
    this.raf = 0;
    this.running = false;
    for (const f of [3, 2, 1]) {
      const tag = document.createElement("span");
      tag.className = "floor-tag f" + f;
      tag.style.top = ((tops[f] + 3) / HEIGHT) * 100 + "%";
      const b = document.createElement("b");
      b.textContent = "0" + f;
      tag.append(b, document.createTextNode(floors[f]));
      tags.append(tag);
    }
  }
  update(people, reset = false) {
    const now = performance.now(),
      next = positions(people);
    for (const p of people) {
      const old = this.locations.get(p.name),
        end = next.get(p.name);
      if (!end) continue;
      const start = this.at(p.name, now) || old;
      if (!reset && start && old && old.place !== end.place) {
        const points =
          old.floor === end.floor
            ? [start, end]
            : [start, { x: 36, y: start.y }, { x: 36, y: end.y }, end];
        this.routes.set(p.name, {
          points,
          time: now,
          duration: old.floor === end.floor ? 530 : 1050,
        });
      } else if (reset || !old || old.x !== end.x || old.y !== end.y)
        this.routes.delete(p.name);
      if (!this.buttons.has(p.name)) {
        const el = document.createElement("button");
        el.className = "resident-hit";
        el.type = "button";
        el.dataset.name = p.name;
        el.addEventListener("click", () => this.onPick(p.name));
        this.container.append(el);
        this.buttons.set(p.name, el);
      }
      const el = this.buttons.get(p.name);
      el.setAttribute("aria-label", `跟随${p.name}，${p.place}`);
      el.title = `${p.name} · ${p.role} · ${p.place}`;
      el.classList.toggle("selected", this.selected === p.name);
      el.setAttribute("aria-pressed", String(this.selected === p.name));
    }
    for (const [name, el] of this.buttons)
      if (!next.has(name)) {
        el.remove();
        this.buttons.delete(name);
        this.routes.delete(name);
      }
    this.people = people;
    this.locations = next;
    this.draw();
  }
  observe(events, day, time) {
    // A marker belongs to the speaker or correspondent in the timestamped event.
    // Letters stay at the sender's own position, even across floors.
    const recent = new Map();
    for (const e of events)
      if (
        e.day === day &&
        e.time === time &&
        ["letter", "talk", "report"].includes(e.kind)
      ) {
        const name = this.buttons.has(e.from)
          ? e.from
          : this.buttons.has(e.to)
            ? e.to
            : null;
        if (name) recent.set(name, e);
      }
    for (const [name, b] of this.buttons) {
      const e = recent.get(name);
      b.replaceChildren();
      if (!e) continue;
      const sign = document.createElement("span");
      sign.className = "activity-sign " + e.kind;
      sign.setAttribute("aria-hidden", "true");
      sign.append(
        icon(
          e.kind === "talk" ? "talk" : e.kind === "letter" ? "mail" : "file",
        ),
      );
      b.append(sign);
      b.title += ` · ${e.kind === "talk" ? "当面交谈" : e.kind === "letter" ? "私信" : "送达报告"}：${e.from} → ${e.to}`;
    }
  }
  at(name, now) {
    const route = this.routes.get(name);
    if (!route) return this.locations.get(name);
    let t = Math.min(1, (now - route.time) / route.duration);
    if (t >= 1) {
      this.routes.delete(name);
      return this.locations.get(name);
    }
    const vertices = route.points;
    const lengths = vertices
      .slice(1)
      .map((p, i) => Math.hypot(p.x - vertices[i].x, p.y - vertices[i].y));
    let d = t * lengths.reduce((a, b) => a + b, 0);
    for (let i = 0; i < lengths.length; i++) {
      if (d <= lengths[i] || i === lengths.length - 1) {
        const q = lengths[i] ? d / lengths[i] : 1;
        return {
          x: vertices[i].x + (vertices[i + 1].x - vertices[i].x) * q,
          y: vertices[i].y + (vertices[i + 1].y - vertices[i].y) * q,
          walking: true,
          flip: vertices[i + 1].x < vertices[i].x,
        };
      }
      d -= lengths[i];
    }
  }
  draw() {
    cancelAnimationFrame(this.raf);
    const now = performance.now(),
      g = this.g;
    g.c.drawImage(this.bg, 0, 0);
    const sorted = (this.people || [])
      .map((p) => ({ p, pos: this.at(p.name, now) }))
      .filter((s) => s.pos)
      .sort((a, b) => a.pos.y - b.pos.y);
    for (const { p, pos } of sorted) {
      const x = pos.x,
        y = pos.y;
      g.oval(Math.round(x), Math.round(y), 8, 2, "#18201880");
      if (this.selected === p.name) {
        g.r(x - 7, y + 1, 15, 1, "#f4cf7e");
        g.r(x - 8, y, 1, 1, "#f4cf7e");
        g.r(x + 8, y, 1, 1, "#f4cf7e");
      }
      const working = /清点|检修|查验|修理|核对|登记|清理|校准|抄写|整理/.test(
        p.activity || "",
      );
      const cycle = Math.floor((now + (hash(p.name) % 733)) / 300);
      const pose = pos.walking
        ? 1 + (cycle % 2)
        : this.running && working && cycle % 6 === 0
          ? 3
          : 0;
      personSprite(
        g,
        p.name,
        x,
        y,
        pose,
        pos.walking ? pos.flip : hash(p.name) % 4 === 0,
      );
      const el = this.buttons.get(p.name);
      el.style.left = (x / WIDTH) * 100 + "%";
      el.style.top = (y / HEIGHT) * 100 + "%";
    }
    if (this.routes.size || this.running)
      this.raf = requestAnimationFrame(() => this.draw());
  }
  select(name) {
    this.selected = name || "";
    for (const [n, el] of this.buttons) {
      el.classList.toggle("selected", n === name);
      el.setAttribute("aria-pressed", String(n === name));
    }
    this.draw();
  }
  reveal(name) {
    const scroller = this.container.parentElement.parentElement,
      el = this.buttons.get(name);
    if (!el || scroller.clientWidth >= scroller.scrollWidth) return;
    scroller.scrollLeft = el.offsetLeft - scroller.clientWidth / 2;
  }
}
