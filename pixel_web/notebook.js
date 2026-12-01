// The oldest hourly saves omit minute. Only merge consecutive quarter-hour observations.
export function notebookStops(stops, day) {
  const rows = stops.filter(s => s.day === day).map(s => ({...s, minuteOfDay:s.hour * 60 + (s.minute || 0)}))
    .sort((a,b) => a.minuteOfDay - b.minuteOfDay);
  const visits = [];
  for (const row of rows) {
    const old = visits.at(-1);
    if (old && old.end + 15 === row.minuteOfDay && old.place === row.place && old.activity === row.activity &&
        old.assignment === row.assignment && old.shift === row.shift) old.end = row.minuteOfDay;
    else visits.push({...row, start:row.minuteOfDay, end:row.minuteOfDay});
  }
  const clock = min => String(Math.floor(min / 60)).padStart(2, "0") + ":" + String(min % 60).padStart(2, "0");
  return visits.map(v => ({time:clock(v.start) + (v.start === v.end ? "" : "–" + clock(v.end)), place:v.place, activity:v.activity}));
}
