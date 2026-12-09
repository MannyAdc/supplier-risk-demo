// Runs the question page's renderFilings with a fake DOM (tests/test_route_note.py).
// Usage: node render_route.js <ask.html> <reply JSON>. Prints the text of each line as JSON.
const fs = require("fs");
const page = fs.readFileSync(process.argv[2], "utf8").replace(/\r\n/g, "\n");
const pick = (start, end) => {
  const i = page.indexOf(start);
  if (i < 0) throw new Error("not found: " + start);
  return page.slice(i, page.indexOf(end, i) + end.length);
};
const code = [pick("const VERDICTS", "};"), pick("const PATH_WORDS", "};"), pick("const RELATION_WORDS", "};"),
              pick("function el(", "\n}\n"), pick("function renderFilings(", "\n}\n")].join("\n");
function node(tag) {
  return { tag, text: "", kids: [], className: "",
           set textContent(v) { this.text = v; }, appendChild(k) { this.kids.push(k); } };
}
global.document = { createElement: node };
const renderFilings = new Function(code + "\nreturn renderFilings;")();
const root = node("div");
renderFilings(JSON.parse(process.argv[3]), root);
console.log(JSON.stringify(root.kids.filter(k => k.tag !== "table").map(k => k.text)));
