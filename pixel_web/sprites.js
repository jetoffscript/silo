import { workwear, paintWorkwear } from "./workwear.js";
import { stride } from "./stride.js";
export function painter(canvas) {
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
export function random(seed) {
  return () => {
    seed = (Math.imul(1664525, seed) + 1013904223) >>> 0;
    return seed / 4294967296;
  };
}
// Coat, undershirt, hair, complexion and headwear remain stable
// when a resident transfers to another department or a saved game is reopened.
const cast = {
  雪莉: ["#bc8651", "#424f49", "#553f2e", "#d1a27c", "bun"],
  季师傅: ["#839980", "#4d554e", "#aaa394", "#bd926e", "cap"],
  阿岚: ["#5e9399", "#ac895a", "#363833", "#dfae85", "band"],
  陈冬: ["#b77a4f", "#626b58", "#483a2f", "#bb8763", "helmet"],
  吴禾: ["#99906f", "#465a51", "#564136", "#c69976", "bob"],
  卢青: ["#7d9398", "#6d6955", "#37362c", "#ac7858", "visor"],
  苏牧: ["#957887", "#4e6559", "#634d3b", "#d7ab7d", "curly"],
  柏宁: ["#8e9b62", "#6d624b", "#3e3630", "#c49578", "scarf"],
  农场值班员: ["#789858", "#a69b65", "#65513b", "#be8f67", "wrap"],
  晚班领班: ["#ab8762", "#6e7457", "#433b31", "#d1a37c", "band"],
  林禾: ["#819956", "#5e7261", "#372f28", "#bf9069", "straw"],
  唐梅: ["#a27583", "#738853", "#5d4534", "#dcad83", "bun"],
  罗川: ["#ad9b70", "#546953", "#443c30", "#af7e5e", "visor"],
  周梨: ["#b69c58", "#73875e", "#5f4533", "#e0b080", "braid"],
  何晓: ["#779589", "#6f6652", "#35352e", "#c89670", "bob"],
  许澄: ["#a9795a", "#6f7c67", "#685243", "#bb8b68", "curly"],
  档案值班员: ["#688c90", "#859889", "#534b3d", "#cfa07b", "visor"],
  顾言: ["#899c95", "#60777b", "#333a35", "#bf906d", "part"],
  林澈: ["#a3a273", "#567c79", "#594735", "#dab08b", "helmet"],
  秦雨: ["#977a88", "#4d7477", "#39352f", "#b88a66", "braid"],
  孟兰: ["#b2a18d", "#657e75", "#51432f", "#d3a17e", "bun"],
  江柏: ["#83939c", "#7f7258", "#494137", "#ba8966", "cap"],
  沈安: ["#718c75", "#789596", "#3a3632", "#dfa77a", "band"],
  童宁: ["#9299b0", "#627780", "#68503a", "#cba182", "bob"],
};
const castNames = Object.keys(cast);
export const hash = (s) =>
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
export function personSprite(
  g,
  name,
  x,
  feet,
  pose = 0,
  facing = "east",
  gesture = "",
) {
  const identity = Object.hasOwn(cast, name)
    ? name
    : castNames[hash(name) % castNames.length];
  const [coat, shirt, hair, skin, hat] = cast[identity];
  const style = workwear[identity];
  const { c } = g;
  c.save();
  c.translate(Math.round(x), Math.round(feet));
  if (facing === "west") c.scale(-1, 1);
  const walking = pose === 1 || pose === 2 || pose === 4 || pose === 5;
  const body = -13 - style.height - (pose >= 4 ? 1 : 0),
    head = body - 9 + (["check", "sign", "examine"].includes(gesture) ? 2 : 0),
    ink = "#242b24",
    pants = tint(shirt, 0.7),
    shoe = "#373a2f",
    passing = gesture === "pass",
    arm = pose === 3 || passing ? -2 : pose === 1 ? 1 : pose === 2 ? -1 : 0;
  function r(x, y, w, height, color) {
    const profile = facing === "east" || facing === "west";
    if (y >= body && y < -6) {
      const left = Math.round(x * style.shoulder),
        right = Math.round((x + w) * style.shoulder);
      x = left;
      w = Math.max(1, right - left);
    } else if (y < body && profile) x += style.lean;
    else if (y >= -6) x += x < 0 ? -style.stance : style.stance;
    if (passing && y < -7) {
      // Feet stay planted on their real lane. Turn the shoulders, draw the
      // carried tool close and lead with the head when slipping past someone.
      const left = x < -3 ? x + 1 : x;
      const right = x + w > 4 ? x + w - 1 : x + w;
      const lean = y < body ? 2 : 0;
      g.r(left + lean, y, Math.max(1, right - left), height, color);
    } else g.r(x, y, w, height, color);
  }
  // Each pose preserves one solid outline so a moving worker reads over busy gear.
  if (walking) {
    stride(r, facing, pose, ink, pants, shirt, shoe);
  } else {
    r(-4, -8, 9, 6, ink);
    r(-4, -7, 4, 6, pants);
    r(1, -7, 4, 6, shirt);
    r(-4, -3, 4, 3, ink);
    r(1, -3, 4, 3, ink);
    r(-4, -2, 4, 1, shoe);
    r(1, -2, 4, 1, shoe);
  }
  r(-5, body, 10, -body - 7, ink);
  r(-6, body + 2, 12, 6, ink);
  r(-4, body + 1, 8, -body - 8, coat);
  r(-5, body + 2, 3, 5, tint(coat, 1.18));
  r(2, body + 2, 3, 5, tint(coat, 0.78));
  r(-4, -9, 9, 2, tint(coat, 0.78));
  r(-1, body + 1, 3, 4, shirt);
  r(0, body + 5, 1, 4, shirt);
  r(-3, body + 6, 2, 1, tint(coat, 1.22));
  const farSwing = walking ? -arm : 0;
  r(-6, body + 5 + farSwing, 3, 4, tint(coat, 0.86));
  r(-6, body + 8 + farSwing, 2, 2, skin);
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
  if (facing === "north") {
    r(-4, head + 3, 8, 5, hair);
    r(-3, head + 4, 6, 2, tint(hair, 1.18));
    r(3, head + 4, 2, 2, hair);
    r(-3, head + 7, 6, 2, hair);
    r(-3, body + 2, 7, 5, coat);
    r(-3, body + 2, 7, 1, tint(coat, 1.22));
    if (hat === "braid") r(-1, head + 7, 2, 5, hair);
  } else if (facing === "south") {
    r(-3, head + 4, 7, 4, skin);
    r(-2, head + 4, 1, 1, ink);
    r(2, head + 4, 1, 1, ink);
    r(0, head + 5, 1, 2, tint(skin, 0.84));
    r(-1, head + 7, 2, 1, tint(skin, 0.8));
    if (hat === "visor") {
      r(-3, head + 4, 7, 1, ink);
      r(-2, head + 4, 1, 1, "#a9c2b0");
      r(2, head + 4, 1, 1, "#a9c2b0");
    }
    r(-3, body + 2, 2, 2, tint(coat, 1.1));
    r(1, body + 2, 2, 2, tint(coat, 1.1));
  }
  paintWorkwear(
    r,
    style,
    body,
    head,
    {
      coat,
      shirt,
      hair,
      skin,
      light: tint(coat, 1.22),
      shadow: tint(coat, 0.68),
    },
    facing === "north",
  );
  if (gesture === "offer" || gesture === "receive") {
    const lift = facing === "north" ? -2 : 0;
    const wrist = body + (gesture === "offer" ? 5 : 7) + lift;
    r(4, wrist - 1, 4, 3, coat);
    r(7, wrist, 3, 2, skin);
    if (gesture === "receive") {
      r(5, wrist + 2, 4, 1, skin);
      r(8, wrist - 1, 1, 2, skin);
    }
  } else if (gesture === "examine") {
    r(4, body + 3, 3, 3, coat);
    r(6, body + 3, 3, 2, skin);
    r(3, body + 7, 5, 2, coat);
    r(7, body + 6, 3, 2, skin);
  } else if (gesture === "speak") {
    r(4, body + 2, 3, 3, coat);
    r(6, body + 1, 2, 3, skin);
    r(7, body - 1, 2, 3, skin);
  } else if (gesture === "sign" || gesture === "check") {
    // The board sits beyond the coat silhouette. Keep the dark rim even under
    // a desk light so the sheet reads on a light floor as well as at night.
    const top = body + 4;
    g.shade(2, top, 10, 8, ink, "#b09a70", "#c6ad81");
    g.r(3, top + 1, 8, 5, "#e9deba");
    g.r(5, top, 4, 2, "#66756a");
    g.r(5, top + 3, 4, 1, "#a79e7e");
    g.r(2, top + 5, 3, 2, skin);
    if (gesture === "sign") {
      g.line(8, top + 5, 13, top - 2, "#39443b", 2);
      g.line(10, top + 2, 13, top - 2, "#d5a168");
      g.r(9, top + 4, 2, 2, skin);
    } else {
      g.r(9, top + 5, 3, 2, skin);
    }
  }
  c.restore();
}
export function portrait(name) {
  const c = document.createElement("canvas");
  c.width = 26;
  c.height = 32;
  c.className = "portrait";
  c.setAttribute("aria-hidden", "true");
  personSprite(painter(c), name, 12, 30);
  return c;
}
