// Contact, weight over that foot, opposite contact, weight over the other foot.
// Phases zero and three belong to standing and working poses.
const phases = [1, 4, 2, 5];
export function walkFrame(tick, from, to) {
  if (from.floor !== to.floor || (from.x === to.x && from.y === to.y)) return 0;
  return phases[Math.floor(tick * 4) % phases.length];
}

export function stride(r, facing, phase, ink, pants, fabric, shoe) {
  const profile = facing === "west" || facing === "east";
  const rightLeads = phase === 1 || phase === 4;
  const weightOverFoot = phase >= 4;
  for (const right of [false, true]) {
    const forward = right === rightLeads;
    const hip = right ? 1 : -4;
    const reach = weightOverFoot ? 0 : forward ? 2 : -2;
    // In profile the shoe projects along the floor. From front and back,
    // foreshortening shows the raised heel to either side of the planted toe.
    const x = hip + (profile ? reach : 0);
    const lift = weightOverFoot && !forward ? 2 : 0;
    const y = (profile ? 0 : (facing === "south" ? reach : -reach) / 2) - lift;
    const cloth = right ? fabric : pants;
    r(hip, -8, 4, 4, ink);
    r(hip + 1, -7, 2, 3, cloth);
    r(Math.min(x, hip), -5, 3 + Math.abs(x - hip), 3, ink);
    r(x, -4, 3, 3 + y, cloth);
    r(x, -2 + y, 4, 2, ink);
    r(x + (profile ? 2 : 0), -2 + y, profile ? 2 : 3, 1, shoe);
  }
}
