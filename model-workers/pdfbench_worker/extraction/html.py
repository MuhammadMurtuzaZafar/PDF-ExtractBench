"""Small HTML readers for models that answer in HTML. Standard library only."""

import re
from html.parser import HTMLParser

SKIP = {"script", "style"}
BLOCKS = {"p", "div", "li", "tr", "br", "h1", "h2", "h3", "h4", "h5", "h6", "table", "ul", "ol"}
MAX_SPAN = 100


class _Tables(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.tables: list[list[list[str]]] = []
        self.stack: list[dict] = []

    def handle_starttag(self, tag, attrs):
        if tag == "table":
            self.stack.append({"rows": [], "spans": {}, "row": None, "cell": None})
        elif not self.stack:
            return
        table = self.stack[-1]
        if tag == "tr":
            self._end_row(table)
            table["row"] = []
        elif tag in ("td", "th"):
            self._end_cell(table)
            if table["row"] is None:
                table["row"] = []
            values = dict(attrs)
            table["cell"] = [[], self._span(values, "colspan"), self._span(values, "rowspan")]
        elif tag == "br" and table["cell"]:
            table["cell"][0].append(" ")

    @staticmethod
    def _span(values, name):
        value = values.get(name) or "1"
        return min(int(value), MAX_SPAN) if value.isdigit() and int(value) else 1

    def handle_data(self, data):
        if self.stack and self.stack[-1]["cell"]:
            self.stack[-1]["cell"][0].append(data)

    def handle_endtag(self, tag):
        if not self.stack:
            return
        table = self.stack[-1]
        if tag in ("td", "th"):
            self._end_cell(table)
        elif tag == "tr":
            self._end_row(table)
        elif tag == "table":
            self._end_row(table)
            self.stack.pop()
            if table["rows"]:
                self.tables.append(table["rows"])

    def _fill(self, table):
        """Place cells that reach down from the rows above."""
        while table["spans"].get(len(table["row"]), 0):
            table["spans"][len(table["row"])] -= 1
            table["row"].append("")

    def _end_cell(self, table):
        if not table["cell"]:
            return
        parts, colspan, rowspan = table["cell"]
        table["cell"] = None
        self._fill(table)
        for index in range(colspan):
            if rowspan > 1:
                table["spans"][len(table["row"])] = rowspan - 1
            table["row"].append(" ".join("".join(parts).split()) if index == 0 else "")

    def _end_row(self, table):
        self._end_cell(table)
        if table["row"]:
            self._fill(table)
            table["rows"].append(table["row"])
        table["row"] = None


def html_tables(html: str) -> list[list[list[str]]]:
    parser = _Tables()
    parser.feed(html)
    parser.close()
    while parser.stack:
        parser.handle_endtag("table")
    return parser.tables


class _Text(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.skipping = 0

    def handle_starttag(self, tag, attrs):
        self.skipping += tag in SKIP
        if tag in BLOCKS:
            self.parts.append("\n")
        elif tag in ("td", "th"):
            self.parts.append(" ")

    def handle_endtag(self, tag):
        if tag in SKIP and self.skipping:
            self.skipping -= 1
        elif tag in BLOCKS:
            self.parts.append("\n")

    def handle_data(self, data):
        if not self.skipping:
            self.parts.append(data)


def html_text(html: str) -> str:
    parser = _Text()
    parser.feed(html)
    parser.close()
    lines = (" ".join(line.split()) for line in "".join(parser.parts).splitlines())
    return "\n".join(line for line in lines if line)


def table_markdown(rows: list[list[str]]) -> str:
    if not rows:
        return ""
    width = max(len(row) for row in rows)

    def line(row):
        cells = [" ".join(str(c).split()).replace("|", "\\|") for c in row]
        return "| " + " | ".join(cells + [""] * (width - len(cells))) + " |"

    return "\n".join([line(rows[0]), "|" + " --- |" * width, *map(line, rows[1:])])


def html_markdown(html: str) -> str:
    """Markdown for one block of model output: tables, headings, lists and paragraphs."""
    pieces = []
    for part in re.split(r"(<table\b.*?</table>)", html, flags=re.S | re.I):
        if part[:6].lower() == "<table":
            pieces += [table_markdown(rows) for rows in html_tables(part)]
            continue
        part = re.sub(r"<h([1-6])\b[^>]*>", lambda m: "\n" + "#" * int(m[1]) + " ", part)
        part = re.sub(r"<li\b[^>]*>", "\n- ", part)
        part = re.sub(r"</?(b|strong)\b[^>]*>", "**", part)
        pieces += html_text(part).splitlines()
    return "\n\n".join(piece for piece in pieces if piece)


def markdown_tables(markdown: str) -> list[list[list[str]]]:
    """Pipe tables and HTML tables found in Markdown."""
    tables = html_tables(markdown) if "<table" in markdown.lower() else []
    rows: list[list[str]] = []
    ruled = False
    for line in [*markdown.splitlines(), ""]:
        line = line.strip()
        if line.startswith("|"):
            cells = re.split(r"(?<!\\)\|", line.strip("|") if line != "|" else "")
            cells = [c.strip().replace("\\|", "|") for c in cells]
            if all(re.fullmatch(r":?-+:?", c) for c in cells):
                ruled = True
            else:
                rows.append(cells)
        else:
            if ruled and rows:
                tables.append(rows)
            rows, ruled = [], False
    return tables


def markdown_text(markdown: str) -> str:
    text = re.sub(r"<!--.*?-->", "", markdown, flags=re.S)
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", text)
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"^\s{0,3}#{1,6}\s+", "", text, flags=re.M)
    text = re.sub(r"(\*\*|__|`)", "", text)
    text = re.sub(r"^\|[\s:|-]+\|$\n?", "", text, flags=re.M)
    text = re.sub(r"\s*(?<!\\)\|\s*", " ", text)
    if "<" in text:
        text = re.sub(r"</?(table|tr|td|th|tbody|thead|br|p|div|sup|sub|b|i)\b[^>]*>", " ", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip()
