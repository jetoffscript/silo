// A reader can bookmark the time printed on a visible invitation.
// On a rewind this can ring again. Knowing the invitation never guarantees attendance.
export function appointment(event) {
  if (event.appointment) return event.appointment;
  if (event.gathering) return { ...event.gathering, minute: 19 * 60 };
  return null;
}
export function eventKey(state, event) {
  return JSON.stringify([state.mode, state.seed, state.opening, event.id, event.day, event.from, event.text]);
}
export function duePapers(state, before, saved) {
  const now = state.day * 1440 + state.minute;
  return state.events.filter((event) => {
    const date = appointment(event);
    if (!date || !saved.has(eventKey(state, event))) return false;
    const target = date.day * 1440 + date.minute;
    return before < target && target <= now;
  });
}

export function appointmentResults(events, paper) {
  const date = appointment(paper);
  if (!date || !events.some(e => e.id === paper.id)) return [];
  const hour = Math.floor(date.minute / 60);
  const time = String(hour).padStart(2, "0") + ":" + String(date.minute % 60).padStart(2, "0");
  const receipts = events.filter(e => e.day === date.day && e.time === time &&
    (e.because === paper.id || e.posting === paper.id) && ["action","letter","report"].includes(e.kind));
  const results = receipts.filter(e => e.socialAction !== "arrived" && e.tableAction !== "arrive");
  return results.length ? results : receipts;
}
