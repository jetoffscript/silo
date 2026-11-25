const paths = {
  layers: "M2 3h12v3H2z M2 8h12v2H2z M2 12h12v2H2z",
  people:
    "M5 2h4v1h1v4H9v1H5V7H4V3h1z M3 9h8v1h1v4H2v-4h1z M11 3h2v1h1v3h-1v1h-2z M13 9h1v1h1v4h-2z",
  desk: "M2 3h12v8H9v2h3v1H4v-1h3v-2H2z M4 5v4h8V5z",
  save: "M2 2h10l2 2v10H2z M4 3v4h7V3z M5 9v4h6V9z",
  folder: "M1 4h5l2 2h7v2H4l-1 4h10l1-4h1l-1 6H1z",
  new: "M3 1h7l3 3v3h-2V5H9V3H5v10h3v2H3z M11 8h2v2h2v2h-2v2h-2v-2H9v-2h2z",
  tag: "M1 3h8l6 6-5 5-9-8z M4 4v2h2V4z",
  chevron: "M5 2h2v2h2v2h2v4H9v2H7v2H5v-3h2V9h2V7H7V5H5z",
  file: "M3 1h7l3 3v11H3z M5 3v10h6V6H8V3z M6 8h4v1H6z M6 10h4v1H6z",
  stamp: "M6 1h4v1h1v3l-1 1v2h3v2h1v3H2v-3h1V8h3V6L5 5V2h1z M2 14h12v1H2z",
  broadcast: "M2 6h4l5-3h2v10h-2l-5-3H5l1 4H4l-2-5z M14 6h1v4h-1z",
  mail: "M1 3h14v10H1z M3 5v1l5 4 5-4V5L8 8z M3 8v3h3z M13 8l-3 3h3z",
  log: "M3 1h10v14H3z M5 3v10h6V3z M6 5h4v1H6z M6 7h4v1H6z M6 9h3v1H6z",
  play: "M4 2h2v1h2v2h2v1h2v1h2v2h-2v1h-2v1H8v2H6v1H4z",
  pause: "M3 2h4v12H3z M9 2h4v12H9z",
  step: "M2 3h2v1h2v2h2v1h2v2H8v1H6v2H4v1H2z M12 3h2v10h-2z",
  forward:
    "M1 3h2v1h2v2h2v1h1V3h2v1h2v2h2v1h1v2h-1v1h-2v2h-2v1H8V9H7v1H5v2H3v1H1z",
  sun: "M7 1h2v3H7z M7 12h2v3H7z M1 7h3v2H1z M12 7h3v2h-3z M5 5h6v6H5z M2 3l1-1 2 2-1 1z M11 12l1-1 2 2-1 1z M11 4l2-2 1 1-2 2z M2 13l2-2 1 1-2 2z",
  close: "M3 2l5 5 5-5 1 1-5 5 5 5-1 1-5-5-5 5-1-1 5-5-5-5z",
  talk: "M1 2h14v9H7l-4 3v-3H1z M3 4v5h10V4z",
  action: "M4 2h2v4h3V2h2v1h1v4h-1v2H9v5H6V9H4V8H3V3h1z",
  flag: "M3 1h2v1h8l-2 4 2 3H5v6H3z",
  check: "M1 8l2-2 3 3 7-7 2 2-9 9z",
  eye: "M1 7l4-4h6l4 4v2l-4 4H5L1 9z M3 8l3 3h4l3-3-3-3H6z M7 6h2v4H7z",
  time: "M5 1h6v1h2v2h1v8h-1v2h-2v1H5v-1H3v-2H2V4h1V2h2z M5 3v1H4v8h1v1h6v-1h1V4h-1V3z M7 4h2v4h2v2H7z",
};
export function icon(name) {
  const s = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  s.setAttribute("viewBox", "0 0 16 16");
  s.setAttribute("aria-hidden", "true");
  s.setAttribute("fill-rule", "evenodd");
  const path = document.createElementNS(s.namespaceURI, "path");
  path.setAttribute("d", paths[name] || paths.file);
  s.append(path);
  return s;
}
export function glyph(name) {
  const s = document.createElement("span");
  s.className = "icon";
  s.append(icon(name));
  return s;
}
