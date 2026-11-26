// A search in the mayor's letter tray includes the mayor's own outgoing originals.
export function mayorMail(state, query) {
  const terms = query.trim().toLocaleLowerCase().split(/\s+/).filter(Boolean);
  if (!terms.length) return state.inbox;
  return state.events.filter(row => {
    if (row.to !== "市长" && !(row.kind === "letter" && row.from === "市长")) return false;
    const sheet = [row.from, row.to, row.text].join(" ").toLocaleLowerCase();
    return terms.every(term => sheet.includes(term));
  });
}
