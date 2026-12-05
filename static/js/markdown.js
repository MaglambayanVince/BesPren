// Small, dependency-free Markdown renderer. All text is HTML-escaped FIRST, then formatting
// is applied, so notes can never inject scripts or HTML into the page.
function escapeHtml(s) {
  return s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
          .replace(/"/g, "&quot;").replace(/'/g, "&#39;");
}

function mdInline(t) {
  const codes = [];
  t = t.replace(/`([^`]+)`/g, (_, c) => { codes.push(c); return "\u0000" + (codes.length - 1) + "\u0000"; });
  t = t.replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>");
  t = t.replace(/(^|[^*])\*([^*\s][^*]*)\*/g, "$1<em>$2</em>");
  t = t.replace(/\[([^\]]+)\]\((https?:\/\/[^\s)]+|mailto:[^\s)]+)\)/g,
    '<a href="$2" target="_blank" rel="noopener noreferrer">$1</a>');
  return t.replace(/\u0000(\d+)\u0000/g, (_, i) => "<code>" + codes[i] + "</code>");
}

function mdToHtml(source) {
  const lines = escapeHtml(String(source || "").replace(/\r\n/g, "\n")).split("\n");
  const isBullet = (l) => /^\s*[-*]\s+/.test(l);
  const isOrdered = (l) => /^\s*\d+[.)]\s+/.test(l);
  const isQuote = (l) => /^&gt;\s?/.test(l);
  const isBlock = (l) => /^```/.test(l) || /^#{1,4}\s+/.test(l) || isBullet(l) || isOrdered(l) ||
    isQuote(l) || /^(-{3,}|\*{3,})\s*$/.test(l);
  const out = [];
  let i = 0;
  while (i < lines.length) {
    const line = lines[i];
    let m;
    if (/^```/.test(line)) {
      const buf = [];
      i++;
      while (i < lines.length && !/^```/.test(lines[i])) buf.push(lines[i++]);
      i++;
      out.push("<pre><code>" + buf.join("\n") + "</code></pre>");
    } else if ((m = line.match(/^(#{1,4})\s+(.*)$/))) {
      out.push("<h" + m[1].length + ">" + mdInline(m[2]) + "</h" + m[1].length + ">");
      i++;
    } else if (/^(-{3,}|\*{3,})\s*$/.test(line)) {
      out.push("<hr>");
      i++;
    } else if (isQuote(line)) {
      const buf = [];
      while (i < lines.length && isQuote(lines[i])) buf.push(lines[i++].replace(/^&gt;\s?/, ""));
      out.push("<blockquote>" + mdInline(buf.join(" ")) + "</blockquote>");
    } else if (isBullet(line) || isOrdered(line)) {
      const ordered = isOrdered(line);
      const test = ordered ? isOrdered : isBullet;
      const items = [];
      while (i < lines.length && test(lines[i])) {
        items.push("<li>" + mdInline(lines[i++].replace(/^\s*(?:[-*]|\d+[.)])\s+/, "")) + "</li>");
      }
      out.push((ordered ? "<ol>" : "<ul>") + items.join("") + (ordered ? "</ol>" : "</ul>"));
    } else if (!line.trim()) {
      i++;
    } else {
      const buf = [];
      while (i < lines.length && lines[i].trim() && !isBlock(lines[i])) buf.push(lines[i++]);
      out.push("<p>" + mdInline(buf.join("<br>")) + "</p>");
    }
  }
  return out.join("\n");
}

if (typeof module !== "undefined") module.exports = { mdToHtml };
