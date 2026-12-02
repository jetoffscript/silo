export function currentDeskLetters(state) {
  const residents = new Set(state.people.map(person => person.name));
  return state.inbox.filter(e => e.kind === "letter" && e.from && residents.has(e.from)
    && e.to === "市长" && e.day === state.day && e.time === state.time);
}

export function pendingKeepsakes(state) {
  const choicesByItem = new Map();
  for (const order of state.orders) {
    const [kind, item, action] = order.id.split("/");
    if (kind !== "keepsake" || !["post", "file"].includes(action)) continue;
    if (!choicesByItem.has(item)) choicesByItem.set(item, []);
    choicesByItem.get(item).push(order);
  }
  if (!choicesByItem.size) return [];
  return state.inbox.filter(paper => paper.keepsakeAction === "offer" && paper.to === "市长" && choicesByItem.has(paper.keepsake))
    .map(paper => ({paper, choices: choicesByItem.get(paper.keepsake)}));
}

export function deskContacts(state) {
  const people = new Map(state.people.map(p => [p.name, p]));
  const representatives = state.people.filter(p => p.role.includes("代表")).sort((a,b) => b.floor - a.floor);
  const today = state.inbox.filter(e => e.day === state.day && e.to === "市长" && e.kind === "letter").reverse();
  const pending = pendingKeepsakes(state).reverse();
  const names = new Set([
    ...(state.startingOpening === "archive" ? state.inbox.filter(e => e.archiveAct && e.to === "市长")
      .reverse().flatMap(e => [e.from, ...(e.mentionedResidents || [])]) : []),
    ...today.filter(e => e.time === state.time).map(e => e.from),
    ...pending.map(entry => entry.paper.from),
    ...today.map(e => e.from),
    ...representatives.map(p => p.name),
  ]);
  return [...names].filter(name => people.has(name)).slice(0, 3).map(name => people.get(name));
}

export function letterOpenings(opening, paper, inbox = []) {
  let first = {label:"问近况", text:"你接下来有什么安排？"};
  if (paper?.keepsakeAction === "offer" || paper?.keepsakeAction === "update") {
    first = {label:"问亲见", text:"关于" + (paper.itemName || "这件旧物") + "，你亲眼看见了什么？"};
  } else if (opening === "photo") {
    first = {label:"问来源", text:"关于旧照片，你亲眼看过原件，还是听谁说的？"};
  }
  const ideas = [first, {label:"问熟人", text:"你平常跟哪些居民比较熟？"}];
  const signed = inbox.filter(e => e.to === "市长" && e.kind === "letter" && ["offer", "update"].includes(e.keepsakeAction));
  const source = signed.findLast(e => e.keepsake === paper?.keepsake) || signed.at(-1);
  if (source) {
    const item = source.itemName || signed.findLast(e => e.keepsake === source.keepsake && e.itemName)?.itemName;
    ideas.push({label:"问外面", text:"关于" + (item || "这件旧物") + "的记录，这件事让你想亲自去看看外面的世界吗？"});
  }
  return ideas;
}

function invitesReply(e) {
  return e.keepsakeAction === "offer" || ["request", "enquiry"].includes(e.photo) || /[？?]\s*$/.test(e.text);
}

export function deskLetter(letters) {
  return letters.findLast(e => e.replyTo || invitesReply(e)) || letters.at(-1);
}

export function replyRequest(state, seen) {
  const residents = new Set(state.people.map(p => p.name));
  return state.inbox.findLast(e => !seen.has(e.id) && e.kind === "letter" && e.to === "市长" && residents.has(e.from)
    && (invitesReply(e) || e.replyTo && state.events?.some(sent => sent.id === e.replyTo
      && sent.kind === "letter" && sent.from === "市长" && sent.to === e.from)));
}

// A salutation, a passing resemblance, or an unseen provenance record is not
// enough to identify someone. Link a named acquaintance or an attributed speaker.
export function namedContacts(text, people, mentioned = []) {
  const names = new Set(people.map(person => person.name));
  const contacts = [];
  const introductions = /平常我跟([^。！？；\n]+?)有来往|(?:签到页|晚桌签到)：([^。！？；\n]+)|在路上告诉我|写私信告诉我|告诉我|跟我讲过|回信说|写来(?=：)/gu;
  for (const match of text.matchAll(introductions)) {
    const list = match[1] || match[2];
    if (list) {
      let start = match.index + match[0].indexOf(list);
      for (const name of list.split("、")) {
        if (names.has(name)) contacts.push({start, name});
        start += name.length + 1;
      }
    } else {
      const before = text.slice(0, match.index);
      for (const name of names) {
        if (!before.endsWith(name)) continue;
        const start = match.index - name.length;
        if (!/(?:^|是|[，。；：“！？\s])$/u.test(before.slice(0, start))) continue;
        contacts.push({start, name});
        break;
      }
    }
  }
  for (const name of mentioned) {
    const start = text.indexOf(name);
    if (names.has(name) && start >= 0 && !contacts.some(p => p.start === start)) contacts.push({start,name});
  }
  return contacts.sort((a,b) => a.start - b.start);
}

export function custodySummary(events) {
  const stamp = e => "第" + e.day + "天 " + e.time;
  const lines = [];
  let borrowed = false, returned = false;
  for (const e of events) {
    if (e.archiveAct === "invite") lines.push(stamp(e) + "，" + e.sender + "邀请" + e.recipient + "上楼。");
    if (e.archiveAct === "errand") lines.push(stamp(e) + "，" + e.sender + "私下托" + e.recipient + "取件。");
    if (e.archiveAct === "pickup") {
      borrowed = true;
      lines.push(stamp(e) + "，" + e.recipient + "从柜里取走原件。");
    }
    if (e.archiveAct === "view") lines.push(stamp(e) + "，" + e.sender + (e.place ? "在" + e.place : "") + "当面辨认，" + e.recipient + "在场。");
    if (e.archiveAct === "return") {
      returned = true;
      lines.push(stamp(e) + "，" + e.sender + "归还了原件。");
    }
  }
  if (!borrowed) lines.push("尚无原件离柜记录。");
  else if (!returned) lines.push("尚无归还记录。");
  return lines.join(" ");
}

export function archiveInterruption(state, previous) {
  if (!["formal","archive"].includes(state.startingOpening)) return;
  return state.inbox.find(e => !previous.has(e.id) && e.to === "市长" &&
    (e.archiveAct === "verify" || state.startingOpening === "formal" && ["opening","request"].includes(e.archiveAct)));
}

export function archiveLetterOpenings(state, original) {
  if (original?.archiveAct === "request" && original.day === state.day && state.minute < 16 * 60) {
    return [
      {label:"准许破例", text:"可以，你这次可以外借原件，交班前送回。"},
      {label:"仍然留柜", text:"不同意这次外借，照片原件留在档案室。"},
    ];
  }
  if (original?.archiveAct === "verify" && original.day === state.day && state.minute < 16 * 60) {
    return [
      {label:"准许取件", text:"允许你把照片原件带去食堂，交班前请送回档案室。"},
      {label:"先别取件", text:"照片原件请留在档案室，你先别去取。"},
    ];
  }
  return [
    {label:"问去向", text:"你最后一次亲眼看到照片原件，是在哪里？"},
    {label:"问托付", text:"你为了这张照片找过谁？"},
    {label:"催归还", text:"请把照片原件送回档案室，送到后告诉我。"},
  ];
}
