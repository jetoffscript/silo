// A foot may shift within a walkable tread or aisle. The route, event tick,
// landing and final position still come exclusively from the simulation.
function openFoot(level, x, y, size) {
  const col = Math.floor(x / size),
    row = Math.floor(y / size);
  return (
    level.tiles[row]?.[col] &&
    level.tiles[row][col] !== "#" &&
    !level.blocked.has(col + "," + row)
  );
}

export function stairStep(route, tick) {
  if (!route?.length || !Number.isFinite(tick) || tick >= route.length - 1)
    return 0;
  const i = Math.min(Math.floor(tick), route.length - 1);
  const p = route[i],
    prev = route[i - 1],
    next = route[i + 1];
  const phase = tick - i;
  if (next && p.floor !== next.floor) return (p.floor - next.floor) * 4 * phase;
  if (prev && p.floor !== prev.floor)
    return (p.floor - prev.floor) * 4 * Math.max(0, 1 - phase * 2);
  return 0;
}

function limitShift(delta, current, low, high) {
  if (delta > 0) return Math.min(delta, Math.max(0, high - current));
  return Math.max(delta, Math.min(0, low - current));
}

export function arrangeFeet(people, level, size) {
  for (const o of people) {
    o.giveX = 0;
    o.giveY = 0;
    o.neighbors = 0;
  }
  for (let i = 0; i < people.length; i++) {
    const a = people[i];
    for (const b of people.slice(i + 1)) {
      const dx = a.footX - b.footX,
        dy = a.footY - b.footY;
      const proximity = 1 - Math.max(Math.abs(dx) / 15, Math.abs(dy) / 13);
      if (proximity <= 0) continue;
      a.neighbors++;
      b.neighbors++;
      // The separate passing animation already puts opposing walkers on
      // different sides of wide passages. Avoid steering them a second time.
      if (a.passingSide || b.passingSide) continue;
      const horizontal = [a, b].some(
        (o) => o.pose.moving && ["east", "west"].includes(o.pose.facing),
      );
      const lateral = horizontal ? dy : dx;
      const sign =
        Math.abs(lateral) > 2
          ? Math.sign(lateral)
          : a.p.name.localeCompare(b.p.name, "zh-CN") < 0
            ? -1
            : 1;
      const strength = proximity * proximity * (3 - 2 * proximity);
      for (const [o, other, dir] of [
        [a, b, sign],
        [b, a, -sign],
      ]) {
        // A passing visitor goes around a person already standing at a post.
        // If two occupants share the same saved tile, fan their feet in place.
        if (!o.pose.moving && other.pose.moving) continue;
        const push =
          dir * strength * (other.pose.moving === o.pose.moving ? 4.5 : 6);
        // People sharing a route tick stay level in their direction of
        // travel. A side-step must never imply one entered a door first.
        if (o.pose.stepX) o.giveY += push;
        else o.giveX += push;
      }
    }
  }
  // Friends can share an entire section of route with identical timestamps.
  // Keep a separate lane for each of those walkers even beside a stationary
  // crowd: their pairwise offsets would otherwise both saturate on one side.
  const parallel = new Map();
  for (const o of people) {
    if (!o.neighbors || (!o.pose.stepX && !o.pose.stepY)) continue;
    const key = [
      Math.round(o.footX * 8),
      Math.round(o.footY * 8),
      o.pose.stepX,
      o.pose.stepY,
    ].join(",");
    if (!parallel.has(key)) parallel.set(key, []);
    parallel.get(key).push(o);
  }
  for (const lane of parallel.values()) {
    if (lane.length < 2) continue;
    lane.sort((a, b) => a.p.name.localeCompare(b.p.name, "zh-CN"));
    lane.forEach((o, i) => {
      const side = -6 + (12 * i) / (lane.length - 1);
      if (o.pose.stepX) o.giveY = side;
      else o.giveX = side;
    });
  }
  for (const o of people) {
    let dx = Math.max(-7, Math.min(7, o.giveX)),
      dy = Math.max(-6, Math.min(6, o.giveY));
    const ox = o.footX,
      oy = o.footY;
    // At a narrow door feet stay between its jambs. On the stairs each foot
    // stays on the pictured tread, even when other residents use the landing.
    const col = Math.floor(ox / size),
      row = Math.floor(oy / size),
      tile = level.tiles[row]?.[col];
    if (tile === "+" || tile === "=") {
      dx = limitShift(dx, ox, col * size + 4, (col + 1) * size - 4);
      dy = limitShift(dy, oy, row * size + 3, (row + 1) * size - 3);
    }
    if (!openFoot(level, ox + dx, oy + dy, size)) {
      if (openFoot(level, ox + dx, oy, size)) dy = 0;
      else if (openFoot(level, ox, oy + dy, size)) dx = 0;
      else {
        dx = 0;
        dy = 0;
      }
    }
    o.footX += dx;
    o.footY += dy;
  }
  people.sort(
    (a, b) => a.footY - b.footY || a.p.name.localeCompare(b.p.name, "zh-CN"),
  );
}

const overlaps = (a, b, margin = 0) =>
  a.x < b.x + b.w + margin &&
  b.x < a.x + a.w + margin &&
  a.y < b.y + b.h + margin &&
  b.y < a.y + a.h + margin;
const anchors = [
  "north",
  "south",
  "west",
  "east",
  "nw",
  "ne",
  "sw",
  "se",
  "high",
  "high-left",
  "high-right",
  "low",
];
function candidate(kind, x, y, w, h, body) {
  const top = body.y - h - 2,
    bottom = y + 4,
    left = x - w / 2;
  switch (kind) {
    case "north":
      return { x: left, y: top, w, h };
    case "south":
      return { x: left, y: bottom, w, h };
    case "west":
      return { x: body.x - w - 4, y: body.y + body.h * 0.25 - h / 2, w, h };
    case "east":
      return {
        x: body.x + body.w + 4,
        y: body.y + body.h * 0.25 - h / 2,
        w,
        h,
      };
    case "nw":
      return { x: x - w - 6, y: top - h * 0.45, w, h };
    case "ne":
      return { x: x + 6, y: top - h * 0.45, w, h };
    case "sw":
      return { x: x - w - 6, y: bottom + h * 0.3, w, h };
    case "se":
      return { x: x + 6, y: bottom + h * 0.3, w, h };
    case "high":
      return { x: left, y: top - h - 3, w, h };
    case "high-left":
      return { x: left - w * 0.75, y: top - h - 3, w, h };
    case "high-right":
      return { x: left + w * 0.75, y: top - h - 3, w, h };
    default:
      return { x: left, y: bottom + h + 3, w, h };
  }
}

export function fitActivityMark(body, size, occupied, view) {
  const x = body.x + body.w / 2, y = body.y + body.h;
  for (const direction of ["north", "east", "west", "south"]) {
    const box = candidate(direction, x, y, size.w, size.h, body);
    if (box.x >= view.left + 1 && box.x + box.w <= view.right - 1 &&
        box.y >= 1 && box.y + box.h <= view.height - 1 &&
        !occupied.some(other => overlaps(box, other, 1))) return box;
  }
}

function placeActivityMarks(people, options, reserved) {
  const { scale, marks } = options;
  const bodies = people.map(({footX, footY}) => ({
    x: (footX - 8) * scale, y: (footY - 27) * scale, w: 16 * scale, h: 27 * scale,
  }));
  const occupied = [...bodies, ...reserved];
  // Measure together before changing any styles. Duty labels can be wider
  // than an envelope and mobile touch targets are larger than the sprite.
  const signs = people.map(({p}) => marks.get(p.name)?.firstElementChild);
  const sizes = signs.map(sign => sign && {w: sign.offsetWidth, h: sign.offsetHeight});
  people.forEach(({footX, footY, neighbors}, i) => {
    const sign = signs[i], size = sizes[i];
    if (!size?.w || neighbors) return;
    const box = fitActivityMark(bodies[i], size, occupied, options);
    sign.style.visibility = box ? "" : "hidden";
    if (!box) return;
    occupied.push(box);
    sign.style.left = `calc(50% + ${Math.round(box.x - footX * scale)}px)`;
    sign.style.top = `calc(98% + ${Math.round(box.y - footY * scale)}px)`;
    sign.style.bottom = "auto";
  });
}

export class CrowdNames {
  constructor(stage) {
    this.nodes = new Map();
    this.last = new Map();
    this.layer = document.createElement("div");
    this.layer.className = "crowd-names";
    stage.append(this.layer);
  }
  place(people, options) {
    const {
      width,
      height,
      scale,
      left,
      right,
      show,
      highlight,
      selected,
      speakers,
      objects,
      pick,
    } = options;
    const font = Math.max(10, Math.min(15, width * 0.014)),
      h = Math.round(font * 1.3) + 6;
    const bodies = people.map((o) => ({
      x: (o.footX - 7) * scale,
      y: (o.footY - 21) * scale,
      w: 14 * scale,
      h: 21 * scale,
    }));
    const priority = (name, moving) =>
      name === highlight
        ? 0
        : name === selected
          ? 1
          : speakers.has(name)
            ? 2
            : moving
              ? 3
              : 4;
    const reserved = objects.map((o) => ({
      x: (o.x + o.w / 2 - 5) * scale,
      y: (o.y + o.h / 2 - 5) * scale,
      w: 10 * scale,
      h: 10 * scale,
    }));
    const visible = people
      .map((o, i) => ({ o, b: bodies[i], name: o.p.name }))
      .filter(
        ({ name, b }) =>
          (show || priority(name) < 2) && b.x + b.w >= left && b.x <= right,
      );
    visible.sort(
      (a, b) =>
        priority(a.name, a.o.pose.moving) - priority(b.name, b.o.pose.moving) ||
        a.name.localeCompare(b.name, "zh-CN"),
    );
    const placed = [],
      shown = new Set();
    for (const { o, b, name } of visible) {
      const w = Math.ceil(name.length * font) + 10;
      const x = o.footX * scale,
        y = o.footY * scale;
      // Prefer the previous frame’s side while moving so two readers do not swap
      // labels every frame. Isolated people return to their own nameplate.
      const recent = this.last.get(name);
      const choices =
        recent && o.neighbors
          ? [recent, ...anchors.filter((a) => a !== recent)]
          : anchors;
      let rect, anchor;
      for (const dir of choices) {
        const box = candidate(dir, x, y, w, h, b);
        if (
          box.x < left + 1 ||
          box.x + w > right - 1 ||
          box.y < 1 ||
          box.y + h > height - 1 ||
          placed.some((p) => overlaps(p, box, 2)) ||
          bodies.some((body) => overlaps(body, box, 1)) ||
          reserved.some((p) => overlaps(p, box, 1))
        )
          continue;
        rect = box;
        anchor = dir;
        break;
      }
      if (!rect) continue;
      this.last.set(name, anchor);
      placed.push(rect);
      shown.add(name);
      let tag = this.nodes.get(name);
      if (!tag) {
        tag = document.createElement("span");
        tag.className = "crowd-name";
        tag.textContent = name;
        tag.dataset.labelFor = name;
        // Keyboard nav stays on the real resident buttons in the scene.
        tag.setAttribute("aria-hidden", "true");
        tag.addEventListener("pointerdown", (e) => e.preventDefault());
        tag.onclick = () => pick(name);
        this.layer.append(tag);
        this.nodes.set(name, tag);
      }
      tag.hidden = false;
      tag.classList.toggle("chosen", name === selected || name === highlight);
      tag.style.left = Math.round(rect.x) + "px";
      tag.style.top = Math.round(rect.y) + "px";
      tag.style.width = w + "px";
      tag.style.height = h + "px";
      tag.dataset.anchor = anchor;
      if (anchor !== "north") {
        const tx = Math.max(rect.x + 2, Math.min(rect.x + rect.w - 2, x));
        const ty = Math.max(
          rect.y + 1,
          Math.min(rect.y + rect.h - 1, b.y + b.h * 0.45),
        );
        const dx = x - tx,
          dy =
            (anchor === "low" || anchor[0] === "s" ? y + 1 : b.y + b.h * 0.3) -
            ty;
        // The line ends at the person's silhouette. Its arrow-free shape
        // cannot be mistaken for a route or a conversation between residents.
        tag.style.setProperty("--line-x", tx - rect.x + "px");
        tag.style.setProperty("--line-y", ty - rect.y + "px");
        tag.style.setProperty(
          "--length",
          Math.max(0, Math.hypot(dx, dy) - b.w * 0.28) + "px",
        );
        tag.style.setProperty(
          "--angle",
          "rotate(" + Math.atan2(dy, dx) + "rad)",
        );
      }
    }
    for (const [name, tag] of this.nodes)
      if (!shown.has(name)) tag.hidden = true;
    if (!show && options.marks)
      placeActivityMarks(people, options, [...reserved, ...placed]);
  }
}

// A tap between coincident bodies can belong to more than one resident. Take
// the candidates from that exact rendered frame so nobody must swap positions.
export function tappedPeople(positions, point, scale) {
  const hits = positions
    .map((o) => {
      const x = (o.footX - point.x) * scale,
        y = (o.footY - 10 - point.y) * scale;
      return { name: o.p.name, d: Math.hypot(x, y * 0.78) };
    })
    .filter((h) => h.d <= Math.max(10, 12 * scale))
    .sort((a, b) => a.d - b.d);
  return hits
    .filter((h) => h.d <= hits[0].d + Math.max(4, 5 * scale))
    .map((h) => h.name);
}

export class CrowdPicker {
  constructor(stage, choose, release) {
    this.stage = stage;
    this.menu = document.createElement("div");
    this.menu.className = "crowd-pick";
    this.menu.hidden = true;
    this.menu.setAttribute("role", "group");
    this.menu.setAttribute("aria-label", "选择要跟随的居民");
    stage.append(this.menu);
    this.choose = choose;
    this.release = release;
    document.addEventListener(
      "pointerdown",
      (e) => {
        if (!this.menu.hidden && !this.menu.contains(e.target))
          this.close(false);
      },
      true,
    );
    this.menu.addEventListener("focusout", () =>
      queueMicrotask(() => {
        if (!this.menu.contains(document.activeElement)) this.close(false);
      }),
    );
    this.menu.addEventListener("keydown", (e) => {
      if (e.key === "Escape") {
        e.preventDefault();
        this.close(true);
        return;
      }
      const dir = ["ArrowLeft", "ArrowUp"].includes(e.key)
        ? -1
        : ["ArrowRight", "ArrowDown"].includes(e.key)
          ? 1
          : 0;
      if (!dir) return;
      e.preventDefault();
      const buttons = [...this.menu.querySelectorAll("button")];
      buttons[
        (buttons.indexOf(document.activeElement) + buttons.length + dir) %
          buttons.length
      ].focus({ preventScroll: true });
    });
  }
  open(names, x, y, trigger, choose = this.choose) {
    this.trigger = trigger;
    const buttons = names.map((name) => {
      const b = document.createElement("button");
      b.type = "button";
      b.textContent = name;
      b.onclick = () => {
        this.close(false);
        choose(name);
      };
      return b;
    });
    const close = document.createElement("button");
    close.type = "button";
    close.className = "crowd-dismiss";
    close.textContent = "×";
    close.setAttribute("aria-label", "关闭选人");
    close.onclick = () => this.close(true);
    this.menu.replaceChildren(...buttons, close);
    this.menu.hidden = false;
    const viewport = this.stage.parentElement,
      min = viewport.scrollLeft + 3;
    this.menu.style.maxWidth = viewport.clientWidth - 6 + "px";
    this.menu.style.left =
      Math.max(
        min,
        Math.min(
          min + viewport.clientWidth - this.menu.offsetWidth - 6,
          x - this.menu.offsetWidth / 2,
        ),
      ) + "px";
    const above = y - 17 - this.menu.offsetHeight;
    this.menu.style.top =
      Math.max(
        3,
        above > 0
          ? above
          : Math.min(
              y + 20,
              this.stage.clientHeight - this.menu.offsetHeight - 3,
            ),
      ) + "px";
    buttons[0].focus({ preventScroll: true });
  }
  close(restore) {
    if (this.menu.hidden) return;
    this.menu.hidden = true;
    if (restore) this.trigger?.focus({ preventScroll: true });
    this.release();
  }
}
