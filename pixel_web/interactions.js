// An intention or private letter never creates an encounter pose. Both people
// must still occupy neighbouring cells at the recorded place and clock.
export function displayedKeepsake(e) {
  return e?.kind === "talk" && ["ticket", "ruler", "wrapper"].includes(e.keepsake)
    && ["show", "inspect"].includes(e.keepsakeAction) ? e.keepsake : "";
}

export function visiblePairs(events, people, day, time) {
  const residents = new Map(people.map((p) => [p.name, p])),
    poses = new Map();
  function pair(a, b, place, receipt, item, inspect = false) {
    const first = residents.get(a),
      second = residents.get(b);
    if (
      !first?.position ||
      !second?.position ||
      first.place !== place ||
      second.place !== place
    )
      return;
    const x = second.position.x - first.position.x,
      y = second.position.y - first.position.y;
    if (
      first.position.floor !== second.position.floor ||
      Math.abs(x) + Math.abs(y) > 1
    )
      return;
    // A physical handoff is the most specific event at this clock.
    if (!receipt && (poses.get(a)?.receipt || poses.get(b)?.receipt)) return;
    // Replacing either participant's pose ends their previous pairing. Both
    // people still keep that earlier exchange in the event record.
    for (const name of [a, b]) {
      const previous = poses.get(name);
      if (previous) {
        poses.delete(previous.partner);
        poses.delete(name);
      }
    }
    const facing =
      x > 0
        ? "east"
        : x < 0
          ? "west"
          : y > 0
            ? "south"
            : y < 0
              ? "north"
              : "east";
    const opposite = {
      east: "west",
      west: "east",
      south: "north",
      north: "south",
    };
    poses.set(a, {
      facing,
      partner: b,
      gesture: receipt ? "offer" : "speak",
      receipt,
    });
    poses.set(b, {
      facing: opposite[facing],
      partner: a,
      gesture: inspect ? "examine" : receipt ? "receive" : "listen",
      item,
      receipt,
    });
  }
  for (const e of events) {
    if (e.day !== day || e.time !== time || !e.place || e.duringWalk) continue;
    if (e.kind === "talk") {
      const item = displayedKeepsake(e);
      pair(e.from, e.to, e.place, Boolean(item), item || undefined, Boolean(item) && e.keepsakeAction === "inspect");
      continue;
    }
    const exchange =
      e.kind === "action" &&
      e.place === "中层食堂" &&
      e.text.match(/^到中层食堂赴约，亲手接过(.+?)递来的(.+?)。$/);
    if (exchange) pair(exchange[1], e.from, e.place, true, exchange[2]);
  }
  return poses;
}
export function drawReceivedItem(g, x, y, name) {
  // Unrecognised objects keep the handover pose and retain their exact wording
  // in the record. Each icon below depicts an item explicitly named on a receipt.
  if (name === "ticket") {
    g.shade(x - 5, y - 3, 10, 6, "#564634", "#ceb48b", "#ead7b0");
    g.r(x - 3, y - 1, 2, 2, "#806653");
    g.r(x, y - 1, 3, 1, "#795f48");
    g.r(x + 3, y + 1, 2, 2, "#514a40");
  } else if (name === "ruler") {
    g.line(x - 5, y + 2, x, y - 3, "#6b5033", 2);
    g.line(x, y - 3, x + 5, y + 1, "#b08c52", 2);
    g.line(x - 5, y + 1, x, y - 4, "#d5b36e");
    g.r(x, y - 3, 2, 2, "#ece1b1");
    g.r(x + 3, y, 1, 1, "#604c35");
  } else if (name === "wrapper") {
    g.r(x - 4, y - 3, 8, 6, "#577987");
    g.r(x - 3, y - 3, 6, 1, "#9fbab9");
    g.line(x - 3, y - 1, x - 1, y + 1, "#e6e2bd");
    g.line(x - 1, y + 1, x + 2, y - 2, "#cbd7c9");
    g.r(x + 2, y + 1, 2, 2, "#bdab81");
  } else if (/豆荚/.test(name)) {
    g.line(x - 3, y + 2, x + 2, y - 1, "#a3ad62", 2);
    g.r(x - 1, y, 1, 1, "#d1cf82");
    g.r(x + 2, y - 2, 2, 1, "#818850");
  } else if (/手抄|一册/.test(name)) {
    g.r(x - 3, y - 2, 6, 5, "#ddd2a9");
    g.r(x - 2, y - 1, 4, 1, "#97906c");
    g.r(x - 2, y + 1, 3, 1, "#97906c");
  } else if (/汤/.test(name)) {
    g.oval(x, y, 4, 2, "#c4baa0");
    g.oval(x, y - 1, 3, 1, "#ab844f");
    g.r(x - 2, y + 2, 4, 1, "#8f9179");
  } else if (/扳手/.test(name)) {
    g.line(x - 2, y + 2, x + 2, y - 2, "#bcc6aa", 2);
    g.r(x + 2, y - 3, 1, 2, "#adbd9f");
  } else if (/手灯|灯罩/.test(name)) {
    g.r(x - 2, y - 3, 5, 6, "#687264");
    g.r(x - 1, y - 2, 3, 3, "#d9be7a");
  } else if (/灯线/.test(name)) {
    g.line(x - 3, y - 1, x + 2, y + 1, "#b6ad88");
    g.line(x - 3, y + 1, x + 1, y + 3, "#a68a66");
  } else if (/干种子/.test(name)) {
    g.r(x - 2, y - 2, 5, 4, "#b19b70");
    g.r(x - 1, y - 3, 3, 1, "#d1bc8f");
  }
}

// Positive, witnessed actions at a named workstation. A promised shift and a
// letter about signing do not establish that a pen or a document is in hand.
export function documentGesture(event) {
  if (event.kind !== "action" || !event.place) return "";
  if (event.trainingAction === "verified") return "sign";
  const text = event.text || "";
  if (
    /^翻开.+值班簿，替.+签收晚班。$|^把刚和.+修亮的手灯挂到工具间公用架，签了两人的名字。$|我把名字签在换班板的申诉页上。$|^在.+留下原岗签到，拒绝这一次借班。$|^借调点名到场，签领.+的工具。$/.test(
      text,
    )
  )
    return "sign";
  if (/^查见架签：|看过灯架签条。$/.test(text)) return "check";
  return "";
}
