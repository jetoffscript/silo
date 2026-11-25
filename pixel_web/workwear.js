// Proportions and worn kit belong to the resident. Equipment earned during a
// shift is drawn separately from these everyday clothes.
export const workwear = {
  雪莉: {
    height: 1,
    shoulder: 1.17,
    stance: 1,
    lean: 0,
    coat: "vest",
    kit: "toolBelt",
  },
  季师傅: {
    height: -1,
    shoulder: 0.96,
    stance: 0,
    lean: 2,
    coat: "cardigan",
    kit: "shopCloth",
  },
  阿岚: {
    height: 2,
    shoulder: 0.85,
    stance: 0,
    lean: 1,
    coat: "bib",
    kit: "gauntlets",
  },
  陈冬: {
    height: 2,
    shoulder: 1.24,
    stance: 1,
    lean: 0,
    coat: "slicker",
    kit: "neckGuard",
  },
  吴禾: {
    height: -1,
    shoulder: 0.9,
    stance: 0,
    lean: 0,
    coat: "shirt",
    kit: "sleeveCovers",
  },
  卢青: {
    height: 3,
    shoulder: 0.91,
    stance: 0,
    lean: 1,
    coat: "vest",
    kit: "loupe",
  },
  苏牧: {
    height: -2,
    shoulder: 1.18,
    stance: 1,
    lean: 1,
    coat: "smock",
    kit: "jacketRoll",
  },
  柏宁: {
    height: 0,
    shoulder: 1.23,
    stance: 1,
    lean: 0,
    coat: "apron",
    kit: "sidePouches",
  },
  农场值班员: {
    height: -1,
    shoulder: 0.97,
    stance: 0,
    lean: 1,
    coat: "smock",
    kit: "headWrap",
  },
  晚班领班: {
    height: 2,
    shoulder: 1.16,
    stance: 1,
    lean: 0,
    coat: "vest",
    kit: "crossSash",
  },
  林禾: {
    height: 1,
    shoulder: 0.94,
    stance: 1,
    lean: 0,
    coat: "waders",
    kit: "hatCord",
  },
  唐梅: {
    height: -2,
    shoulder: 1.01,
    stance: 0,
    lean: 0,
    coat: "apron",
    kit: "doubleBun",
  },
  罗川: {
    height: -1,
    shoulder: 1.04,
    stance: 1,
    lean: 2,
    coat: "shirt",
    kit: "tallyBoard",
  },
  周梨: {
    height: 1,
    shoulder: 0.92,
    stance: 0,
    lean: 1,
    coat: "bib",
    kit: "basket",
  },
  何晓: {
    height: -2,
    shoulder: 1.12,
    stance: 1,
    lean: 0,
    coat: "smock",
    kit: "tinBelt",
  },
  许澄: {
    height: 3,
    shoulder: 0.85,
    stance: 1,
    lean: 0,
    coat: "shirt",
    kit: "waistKnot",
  },
  档案值班员: {
    height: 3,
    shoulder: 0.87,
    stance: 0,
    lean: 0,
    coat: "longCoat",
    kit: "folio",
  },
  顾言: {
    height: 1,
    shoulder: 0.83,
    stance: 0,
    lean: 1,
    coat: "cardigan",
    kit: "elbowBoard",
  },
  林澈: {
    height: 0,
    shoulder: 0.94,
    stance: 1,
    lean: 0,
    coat: "bib",
    kit: "hood",
  },
  秦雨: {
    height: 2,
    shoulder: 1.02,
    stance: 0,
    lean: 0,
    coat: "shirt",
    kit: "cableLoop",
  },
  孟兰: {
    height: 0,
    shoulder: 0.95,
    stance: 0,
    lean: 0,
    coat: "longCoat",
    kit: "shawl",
  },
  江柏: {
    height: -1,
    shoulder: 1.21,
    stance: 1,
    lean: 0,
    coat: "shirt",
    kit: "earFlap",
  },
  沈安: {
    height: 0,
    shoulder: 1.09,
    stance: 1,
    lean: 2,
    coat: "bib",
    kit: "hipRoll",
  },
  童宁: {
    height: 3,
    shoulder: 0.82,
    stance: 0,
    lean: 0,
    coat: "cardigan",
    kit: "messengerBag",
  },
};

// Shapes use a few large masses, then one-pixel stitches. The ledger boards are
// closed, the harvest basket is empty, and no one carries the plot's repaired lamp.
const motifs = {
  shopCloth: [".abb", "aabb", "abb.", "abb.", "bbb.", "bb.."],
  gauntlets: ["ab.ab", "aa.ab", "aa.aa", "ba.ab", "bb.bb"],
  jacketRoll: [
    "..####..",
    ".#baab#.",
    "#bcaabb#",
    "#bbaabb#",
    "#bcbbab#",
    ".#bbbb#.",
    "..####..",
  ],
  sidePouches: ["####.###", "baab.ba#", "bcab.bc#", "bbbb.bbb", ".bb..bb."],
  headWrap: [
    "...aaaaa..",
    ".acaaaaaa.",
    "acaaaaaabb",
    "abbbbba...",
    "bba.......",
    ".ba.......",
  ],
  crossSash: ["aa..", "aac.", ".aac", "..aa"],
  hatCord: ["a...a", "a...a", ".a.a.", "..a.."],
  doubleBun: [".aa..", "abba.", "abba.", ".ab.."],
  tallyBoard: [
    "...#####",
    "..#cccab",
    ".#ccccab",
    "#ccccab.",
    "#bcbbb..",
    ".###....",
  ],
  basket: [
    "..aaa..",
    ".a...a.",
    "a.....a",
    "#######",
    "ababbab",
    "bababab",
    ".ababa.",
    ".bbbbb.",
  ],
  tinBelt: ["###.###", "aca.acb", "aba.abb", "bbb.bbb", ".b...b."],
  waistKnot: [
    "aaaaa..",
    "abcaa..",
    "aabaac.",
    "aab.aca",
    "bbb..ab",
    ".ba...b",
    ".ab....",
    "..b....",
  ],
  folio: [
    ".#####",
    "#aaaab",
    "#bacab",
    "#baaab",
    "#baaab",
    "#baaab",
    "#baaab",
    ".bbbb.",
  ],
  elbowBoard: ["######", "caaaab", "caaaab", "caaaab", ".bbbb."],
  hood: ["aa....", "abaa..", "abbbaa", ".abbba", "..abba", "...ab."],
  cableLoop: [
    "..aaa..",
    ".ab.ba.",
    "ab.a.ba",
    "ab.a.ba",
    "ab.a.ba",
    ".ab.ba.",
    "..aaa..",
    "...ba..",
  ],
  shawl: [
    ".ccccc..",
    "caaaaac.",
    "baaaabac",
    "bbbaaaab",
    ".bbbaaab",
    "...bbaab",
    "....bbab",
    ".....bbb",
  ],
  earFlap: ["aaaaaa", "bbbaaa", "..aabb", "..acbb", "..aabb", "...bb."],
  hipRoll: [".######.", "acabaabb", "abababbb", "abababbb", ".bbbbbb."],
  messengerBag: [
    ".######.",
    "aacaaaab",
    "abbbbcab",
    "acaaaabb",
    "acaaaabb",
    "abbbbbbb",
    ".bbbbbb.",
  ],
  toolBelt: ["###.###", "cab.acb", "bbb.bbb", "bb..bb."],
};
function stamp(r, x, y, shape, colors) {
  for (let row = 0; row < shape.length; row++) {
    const line = shape[row];
    let left = 0;
    while (left < line.length) {
      const token = line[left];
      let right = left + 1;
      while (right < line.length && line[right] === token) right++;
      if (colors[token]) r(x + left, y + row, right - left, 1, colors[token]);
      left = right;
    }
  }
}
export function paintWorkwear(r, style, body, head, palette, back) {
  const { coat, shirt, skin, hair, light, shadow } = palette;
  const ink = "#30372d",
    thread = "#d5bf88",
    leather = "#a9845c";
  const patch = (key, x, y, a = leather, b = "#655640", c = thread) =>
    stamp(r, x, y, motifs[key], { a, b, c, "#": ink });
  const cut = style.coat;
  if (cut === "longCoat" || cut === "cardigan") {
    const hem = cut === "longCoat" ? -4 : -6;
    r(-5, -10, 10, hem + 10, shadow);
    r(-5, -10, 4, hem + 10, coat);
    r(1, -10, 4, hem + 10, coat);
    r(-5, hem, 4, 1, shadow);
    r(1, hem, 4, 1, shadow);
    if (!back) {
      r(-2, body + 1, 1, 6, light);
      r(1, body + 1, 1, 6, light);
    }
  } else if (cut === "apron" || cut === "bib" || cut === "waders") {
    r(-3, body + 1, 2, 5, shirt);
    r(2, body + 1, 2, 5, shirt);
    r(-3, body + 4, 7, 4, shirt);
    r(-4, -10, 9, 4, shirt);
    if (cut === "apron") {
      r(-5, -7, 11, 3, shirt);
      r(-4, -5, 9, 1, light);
    }
    if (cut === "waders") {
      r(-4, -7, 4, 6, shadow);
      r(1, -7, 4, 6, shadow);
      r(-4, -7, 4, 2, light);
      r(1, -7, 4, 2, light);
    }
  } else if (cut === "smock" || cut === "slicker") {
    r(-6, -11, 12, 5, coat);
    if (cut === "smock") {
      r(-6, -7, 12, 2, shadow);
      r(-5, -7, 10, 1, light);
    } else {
      r(-5, -7, 4, 2, shadow);
      r(1, -7, 4, 2, shadow);
      r(-3, -10, 7, 2, shirt);
      r(1, -10, 2, 1, thread);
    }
    if (cut === "slicker") {
      r(-5, body + 2, 10, 2, light);
      r(-5, -5, 4, 4, ink);
      r(1, -5, 4, 4, ink);
    }
  } else if (cut === "vest") {
    r(-5, body + 2, 4, 6, shadow);
    r(2, body + 2, 3, 6, shadow);
    r(-4, body + 3, 2, 1, light);
  }
  switch (style.kit) {
    case "toolBelt":
      patch("toolBelt", -4, -10);
      r(-7, body, 5, 3, shadow);
      r(-7, body, 5, 1, light);
      r(-7, head - 2, 4, 4, hair);
      r(-6, head - 3, 3, 2, hair);
      break;
    case "shopCloth":
      patch("shopCloth", -7, -11, "#bbaf84", "#807e68");
      r(-3, head + 4, 2, 3, "#d0cbb9");
      r(-2, head + 7, 2, 1, "#cabba0");
      break;
    case "gauntlets":
      patch("gauntlets", -5, -11, "#b18d58", "#766a4d");
      r(-7, head + 3, 3, 2, shirt);
      r(-8, head + 5, 3, 2, shirt);
      break;
    case "neckGuard":
      r(-3, head - 2, 7, 3, "#b6975c");
      r(0, head - 3, 2, 4, "#d6c18a");
      r(-6, head + 2, 13, 2, "#c0aa76");
      r(-6, head + 4, 4, 5, "#756d4a");
      r(-6, head + 8, 5, 2, "#8e8966");
      break;
    case "sleeveCovers":
      r(-7, body + 4, 3, 5, "#678779");
      r(4, body + 3, 4, 5, "#678779");
      r(-7, body + 4, 3, 1, "#b2bc9d");
      r(5, head, 3, 1, thread);
      break;
    case "loupe":
      if (!back) {
        r(-2, head + 3, 8, 2, ink);
        r(2, head + 3, 5, 4, ink);
        r(3, head + 4, 3, 2, "#b8d4bd");
      }
      r(-5, body + 3, 2, 5, "#a9a97c");
      break;
    case "jacketRoll":
      patch("jacketRoll", -9, body - 2, "#9b8c70", "#5e6558", "#b6aa85");
      r(-7, body + 5, 3, 3, shadow);
      r(-5, body + 1, 3, 2, thread);
      break;
    case "sidePouches":
      patch("sidePouches", -7, -11);
      break;
    case "headWrap":
      patch("headWrap", -6, head - 2, "#9ca575", "#697b55", "#c1c88b");
      r(-7, head + 2, 3, 7, "#8b9568");
      r(-7, head + 7, 5, 2, "#9fa979");
      break;
    case "crossSash":
      for (let j = 0; j < 3; j++)
        patch(
          "crossSash",
          -4 + j * 2,
          body + 1 + j * 3,
          "#bea672",
          "#8c7b59",
          "#d6c18c",
        );
      r(-6, head + 3, 3, 4, shirt);
      r(-8, head + 5, 3, 2, shirt);
      r(-9, head + 7, 2, 2, light);
      r(-6, body + 6, 2, 3, skin);
      break;
    case "hatCord":
      r(-8, head + 2, 17, 2, "#b9a96e");
      r(-5, head + 4, 3, 1, "#897449");
      patch("hatCord", -2, head + 6, "#a79b71");
      break;
    case "doubleBun":
      patch("doubleBun", -6, head - 3, hair, shadow, light);
      patch("doubleBun", 1, head - 2, hair, shadow, light);
      r(-4, -9, 3, 2, light);
      r(1, -9, 3, 2, light);
      break;
    case "tallyBoard":
      patch("tallyBoard", 2, body + 4, "#aea276", "#695c3e", "#ded3a1");
      r(5, body + 4, 3, 2, ink);
      r(-4, head + 1, 12, 2, "#ad9d6b");
      r(5, head + 3, 4, 2, "#d0c08c");
      break;
    case "basket":
      patch("basket", -9, body + 1, "#b59a60", "#716440", "#c8b078");
      r(-5, head + 9, 2, 4, hair);
      break;
    case "tinBelt":
      patch("tinBelt", -7, -10, "#82958a", "#4b665a", "#bcbaa0");
      r(-5, head + 1, 9, 1, light);
      r(-6, head + 3, 2, 4, hair);
      break;
    case "waistKnot":
      r(-4, -10, 8, 2, "#bea179");
      patch("waistKnot", -9, -10, "#b99a70", "#755f4c", "#ddc394");
      r(-5, -5, 4, 2, "#b5ac89");
      r(1, -5, 4, 2, "#b5ac89");
      break;
    case "folio":
      patch("folio", -8, body + 5, "#807662", "#504e42", "#b3a47e");
      if (!back) {
        r(-3, head + 4, 7, 1, ink);
        r(-2, head + 4, 2, 1, "#b9d2c9");
      }
      r(-4, body - 1, 2, 3, light);
      break;
    case "elbowBoard":
      patch("elbowBoard", 2, body + 5, "#8c8061", "#5c5848", "#baaa82");
      r(4, body + 4, 3, 2, coat);
      break;
    case "hood":
      patch("hood", -7, head + 5, shirt, shadow, light);
      r(-4, head, 9, 2, "#474f40");
      r(-3, head, 3, 1, "#aec7af");
      r(2, head, 2, 1, "#aec7af");
      break;
    case "cableLoop":
      patch("cableLoop", -8, body + 3, "#91a393", "#536b60", "#a2baa4");
      r(-5, head + 9, 2, 5, hair);
      break;
    case "shawl":
      patch("shawl", -6, body, "#c3b49c", "#8b8b77", "#d4c7ac");
      r(-5, head - 3, 4, 4, hair);
      break;
    case "earFlap":
      patch("earFlap", -5, head + 1, shirt, shadow, light);
      patch("toolBelt", 1, -10);
      break;
    case "hipRoll":
      patch("hipRoll", -8, -11, "#9d8b69", "#6e6650", "#b6a57e");
      r(-6, head + 4, 2, 4, shirt);
      break;
    case "messengerBag":
      r(-3, body + 2, 2, 3, leather);
      r(-1, body + 4, 2, 3, leather);
      r(1, body + 6, 2, 3, leather);
      r(3, body + 8, 2, 3, leather);
      patch("messengerBag", 4, -9, "#ae9070", "#665948", "#dbc49a");
      r(-5, body, 3, 5, shirt);
      r(-6, body + 4, 3, 5, shirt);
      r(-6, body + 8, 2, 2, light);
      break;
  }
}
