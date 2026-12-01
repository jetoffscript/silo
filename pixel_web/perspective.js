// Only the server decides which records reach the player's seat.
export function updatePerspective(state, switchTo) {
  let select = document.getElementById("perspective");
  if (!select) {
    select = document.createElement("select");
    select.id = "perspective";
    select.setAttribute("aria-label", "观察视角");
    select.title = "旁听可查看居民私信；市长只能查看公开活动和自己的通信。";
    for (const [value, text] of [["observer", "自由旁听"], ["mayor", "市长视角"]]) {
      select.add(new Option(text, value));
    }
    document.querySelector(".file-menu").prepend(select);
  }
  select.value = state.perspective || "observer";
  select.onchange = async () => {
    select.disabled = true;
    try {
      const ok = await switchTo(select.value);
      if (!ok) select.value = state.perspective || "observer";
    } finally {
      select.disabled = false;
    }
  };
}

export function showSource(content, event, events) {
  if (!event.because && !event.selectionSource && !event.replyTo) return;
  const byId = events instanceof Map ? events : new Map(events.map((item) => [item.id, item]));
  if (event.replyTo && event.replyTo !== event.because && byId.has(event.replyTo)) {
    const thread = document.createElement("details");
    thread.dataset.evidence = "mail";
    const heading = document.createElement("summary");
    heading.textContent = "前面的来信";
    thread.append(heading);
    const letters = [];
    let parent = byId.get(event.replyTo);
    const visited = new Set([event.id]);
    while (parent && !visited.has(parent.id)) {
      visited.add(parent.id);
      letters.push(parent);
      parent = byId.get(parent.replyTo);
    }
    for (const entry of letters.reverse()) {
      const line = document.createElement("p");
      line.textContent = `第${entry.day}天 ${entry.time}　${entry.from} → ${entry.to}　${entry.text}`;
      thread.append(line);
    }
    content.append(thread);
  }
  const experience = byId.get(event.selectionSource);
  if (experience) {
    const detail = document.createElement("details");
    detail.dataset.evidence = "selection";
    const title = document.createElement("summary");
    title.textContent = "为什么先找这个人";
    const quote = document.createElement("p");
    quote.textContent = `第${experience.day}天 ${experience.time} · ${experience.from}　${experience.text}`;
    detail.append(title, quote);
    content.append(detail);
  }
  const chain = [];
  const visited = new Set([event.id]);
  let source = byId.get(event.because);
  while (source && !visited.has(source.id)) {
    chain.push(source);
    visited.add(source.id);
    source = byId.get(source.because);
  }
  if (!chain.length) return;
  const details = document.createElement("details");
  details.dataset.evidence = "origin";
  const summary = document.createElement("summary");
  summary.textContent = chain.length === 1 ? "当时怎么说的" : "这件事是怎么传来的";
  details.append(summary);
  for (const entry of chain.reverse()) {
    const quote = document.createElement("p");
    const recipient = entry.to ? ` → ${entry.to}` : "";
    quote.textContent = `第${entry.day}天 ${entry.time} · ${entry.from}${recipient}　${entry.text}`;
    details.append(quote);
  }
  content.append(details);
}

export function closingLetter(inbox, day) {
  return inbox.findLast((event) => event.day === day &&
    event.kind === "letter" && event.to === "市长" &&
    (Number.isInteger(event.meter) || /^水表还剩\d+格|晚班旁通已接上，实测蓄水\d+格/.test(event.text)));
}

export function termDocuments(state) {
  const water = closingLetter(state.inbox, state.day);
  const civic = state.board.findLast((e) =>
    ["resolution", "withdraw", "petition", "local_petition"].includes(e.tag));
  const resident = state.inbox.findLast((e) => e.id !== water?.id &&
    (["lamp_test", "cover_report"].includes(e.tag) || /^完成一小时清滤/.test(e.text)));
  return [water, civic, resident].filter(Boolean);
}

export function closingAccounts(state) {
  const mail = state.inbox.filter((e) => e.to === "市长");
  const rows = [];
  for (const offer of mail.filter(e => e.keepsakeAction === "offer")) {
    const decision = state.events.find(e => e.from === "市长" && e.because === offer.id
      && ["post", "file"].includes(e.keepsakeAction));
    const updates = mail.filter(e => e.keepsake === offer.keepsake && e.keepsakeAction === "update");
    const how = !decision ? "尚未批复" : decision.keepsakeAction === "file" ? "已封存，收据寄给" + offer.from
      : "已贴在" + decision.to;
    const item = offer.itemName || offer.from + "的旧物记录";
    rows.push({line: item + " · " + how + (updates.length ? "，收到复核补记" : "") + "。",
      papers: [offer, decision, ...updates].filter(Boolean)});
  }
  const promises = mail.filter((e) => typeof e.promiseKept === "boolean");
  if (promises.length) {
    const kept = promises.filter((e) => e.promiseKept).length;
    const missed = promises.length - kept;
    rows.push({line:"当事人回签的约定兑现" + kept + "次" + (missed ? "，有" + missed + "次落空" : "") + "。", papers:promises});
  }
  const harvest = mail.filter((e) => e.facilityRecord?.kind === "harvest");
  if (harvest.length) {
    rows.push({line:"收班时，农场累计报来失收" + harvest.at(-1).facilityRecord.count + "畦。",papers:harvest});
  } else {
    const water = mail.filter((e) => e.socialAction === "formal_water" && Number.isInteger(e.added));
    if (water.length) {
      const labor = water.reduce((n,e) => n + e.crew.length,0);
      const inflow = water.reduce((n,e) => n + e.added,0);
      rows.push({line:"清渠支援有" + labor + "人次到岗，累计引水" + inflow + "格。",papers:water});
    }
  }
  const volunteers = mail.filter((e) => e.tag === "cover_report" || e.trainingAction === "dispatch" || e.tableReceipt);
  const story = volunteers.at(-1);
  if (story) {
    const action = story.tableReceipt ? "把晚桌签到抄给了你" : story.trainingAction ? "送来了盲校实习签" : "写来自己替人签班的回执";
    rows.push({line:"第" + story.day + "天，" + story.from + action + "。", papers:[story]});
  }
  return rows;
}
