// The public rack keeps its signed slips after a lamp leaves. Only the lamp's
// current location gets the physical lantern, with its original enamel finish.
export const lampRack = "下层工具间";
export const lampBench = "下层检修台";

export function publicLamps(environment) {
  if (!Array.isArray(environment?.lamps)) return [];
  return environment.lamps.filter(lamp => lamp && (!lamp.kind || lamp.kind === "handlamp"));
}

function lantern(g, x, y, source) {
  const enamel = ["#b28253", "#78998a", "#988565", "#8a9295"];
  const tone = Array.from(String(source || "")).reduce((sum, ch) => sum + ch.codePointAt(0), 0);
  const metal = enamel[tone % enamel.length];
  // Flat handle, domed shade and caged glass read even without colour.
  g.r(x+3,y,5,2,"#d5c7a0");
  g.r(x+2,y+1,2,5,"#a39d80");g.r(x+7,y+1,2,5,"#a39d80");
  g.r(x+2,y+5,7,3,metal);g.r(x+1,y+7,9,2,"#3b473a");
  g.r(x+2,y+9,7,7,"#526055");g.r(x+3,y+9,5,6,"#c2c5a5");
  g.r(x+4,y+9,2,5,"#e3d4a3");g.r(x+6,y+9,1,6,"#89907d");
  g.r(x+1,y+15,9,3,metal);g.r(x+2,y+18,7,1,"#374438");
}

function rowOfLamps(g, x, y, width, lamps) {
  const gap = Math.min(15, (width - 11) / Math.max(1, lamps.length - 1));
  for (const [i, lamp] of lamps.entries()) lantern(g, x + i * gap, y, lamp.source);
}

export function paintLampRack(g, x, y, width, lamps) {
  g.shade(x,y,width,25,"#314137","#6d6650","#a39976");
  g.r(x+2,y+3,width-4,2,"#4b5141");
  for (let peg=6;peg<width-8;peg+=15) {
    g.r(x+peg,y+4,2,4,"#aca58a");g.r(x+peg-2,y+7,4,1,"#b2a98c");
  }
  g.r(x+1,y+23,width-2,3,"#a3885e");
  rowOfLamps(g,x+2,y+4,width-13,lamps.filter(lamp=>lamp.place===lampRack));
  if (lamps.length) {
    // The public slip stays in its brass pocket on the right of the rail.
    g.r(x+width-12,y+10,9,11,"#d1bd8c");g.r(x+width-11,y+12,6,1,"#8e7856");
    g.r(x+width-11,y+15,4,1,"#82714e");g.r(x+width-13,y+19,11,3,"#a3885d");
  }
  return {kind:"lamp-rack",x,y:y-2,w:width,h:29,label:"查看工具间公用灯架"};
}

export function paintBenchLamps(g, site, tile, lamps) {
  const x=site.x*tile+2,y=(site.y-1)*tile+1;
  const width=Math.max(22,Math.min(49,lamps.length*15+7));
  g.r(x,y+17,width,5,"#444e40");g.r(x+1,y+17,width-2,2,"#af9c74");
  rowOfLamps(g,x+4,y-2,width-6,lamps);
  return {kind:"bench-lamps",x:x-2,y:y-4,w:width+4,h:26,label:"查看检修台上的手灯"};
}
