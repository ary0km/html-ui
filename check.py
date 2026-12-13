#!/usr/bin/env python3
"""HTML UI 规则检查器：python3 check.py 页面.html [--json] [--rules 规则.json]

仅依赖 Python 标准库。退出码：0 = 无不通过；1 = 有规则不通过；2 = 用法或文件错误。
"""
import argparse
import json
import math
import os
import re
import sys
from html.parser import HTMLParser

HERE = os.path.dirname(os.path.abspath(__file__))

# ---------------------------------------------------------------- HTML 解析
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta",
        "param", "source", "track", "wbr"}


class Node:
    __slots__ = ("tag", "attrs", "children", "parent", "order")

    def __init__(self, tag, attrs=None, parent=None):
        self.tag = tag
        self.attrs = dict(attrs or {})
        self.children = []
        self.parent = parent
        self.order = -1

    def elements(self):
        """按文档顺序返回所有后代元素。"""
        out = []
        stack = list(reversed(self.children))
        while stack:
            n = stack.pop()
            if isinstance(n, Node):
                out.append(n)
                stack.extend(reversed(n.children))
        return out

    def text(self, skip_classes=()):
        parts = []
        for c in self.children:
            if isinstance(c, str):
                parts.append(c)
            elif c.tag not in ("script", "style"):
                cls = set(c.attrs.get("class", "").split())
                if cls & set(skip_classes) or c.attrs.get("aria-hidden") == "true":
                    continue
                parts.append(c.text(skip_classes))
        return "".join(parts)

    def ancestors(self):
        p = self.parent
        while p is not None:
            yield p
            p = p.parent

    def classes(self):
        return self.attrs.get("class", "").split()


class DocParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = Node("#document")
        self.cur = self.root
        self.order = 0

    def handle_starttag(self, tag, attrs):
        n = Node(tag, [(k, v if v is not None else "") for k, v in attrs], self.cur)
        n.order = self.order
        self.order += 1
        self.cur.children.append(n)
        if tag not in VOID:
            self.cur = n

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in VOID:
            self.handle_endtag(tag)

    def handle_endtag(self, tag):
        n = self.cur
        while n is not self.root:
            if n.tag == tag:
                self.cur = n.parent
                return
            n = n.parent

    def handle_data(self, data):
        self.cur.children.append(data)


def parse_html(src):
    p = DocParser()
    p.feed(src)
    p.close()
    return p.root


# ---------------------------------------------------------------- 颜色
NAMED = {
    "aliceblue": "f0f8ff", "antiquewhite": "faebd7", "aqua": "00ffff", "aquamarine": "7fffd4",
    "azure": "f0ffff", "beige": "f5f5dc", "bisque": "ffe4c4", "black": "000000",
    "blanchedalmond": "ffebcd", "blue": "0000ff", "blueviolet": "8a2be2", "brown": "a52a2a",
    "burlywood": "deb887", "cadetblue": "5f9ea0", "chartreuse": "7fff00", "chocolate": "d2691e",
    "coral": "ff7f50", "cornflowerblue": "6495ed", "cornsilk": "fff8dc", "crimson": "dc143c",
    "cyan": "00ffff", "darkblue": "00008b", "darkcyan": "008b8b", "darkgoldenrod": "b8860b",
    "darkgray": "a9a9a9", "darkgrey": "a9a9a9", "darkgreen": "006400", "darkkhaki": "bdb76b",
    "darkmagenta": "8b008b", "darkolivegreen": "556b2f", "darkorange": "ff8c00",
    "darkorchid": "9932cc", "darkred": "8b0000", "darksalmon": "e9967a", "darkseagreen": "8fbc8f",
    "darkslateblue": "483d8b", "darkslategray": "2f4f4f", "darkslategrey": "2f4f4f",
    "darkturquoise": "00ced1", "darkviolet": "9400d3", "deeppink": "ff1493",
    "deepskyblue": "00bfff", "dimgray": "696969", "dimgrey": "696969", "dodgerblue": "1e90ff",
    "firebrick": "b22222", "floralwhite": "fffaf0", "forestgreen": "228b22", "fuchsia": "ff00ff",
    "gainsboro": "dcdcdc", "ghostwhite": "f8f8ff", "gold": "ffd700", "goldenrod": "daa520",
    "gray": "808080", "grey": "808080", "green": "008000", "greenyellow": "adff2f",
    "honeydew": "f0fff0", "hotpink": "ff69b4", "indianred": "cd5c5c", "indigo": "4b0082",
    "ivory": "fffff0", "khaki": "f0e68c", "lavender": "e6e6fa", "lavenderblush": "fff0f5",
    "lawngreen": "7cfc00", "lemonchiffon": "fffacd", "lightblue": "add8e6", "lightcoral": "f08080",
    "lightcyan": "e0ffff", "lightgoldenrodyellow": "fafad2", "lightgray": "d3d3d3",
    "lightgrey": "d3d3d3", "lightgreen": "90ee90", "lightpink": "ffb6c1", "lightsalmon": "ffa07a",
    "lightseagreen": "20b2aa", "lightskyblue": "87cefa", "lightslategray": "778899",
    "lightslategrey": "778899", "lightsteelblue": "b0c4de", "lightyellow": "ffffe0",
    "lime": "00ff00", "limegreen": "32cd32", "linen": "faf0e6", "magenta": "ff00ff",
    "maroon": "800000", "mediumaquamarine": "66cdaa", "mediumblue": "0000cd",
    "mediumorchid": "ba55d3", "mediumpurple": "9370db", "mediumseagreen": "3cb371",
    "mediumslateblue": "7b68ee", "mediumspringgreen": "00fa9a", "mediumturquoise": "48d1cc",
    "mediumvioletred": "c71585", "midnightblue": "191970", "mintcream": "f5fffa",
    "mistyrose": "ffe4e1", "moccasin": "ffe4b5", "navajowhite": "ffdead", "navy": "000080",
    "oldlace": "fdf5e6", "olive": "808000", "olivedrab": "6b8e23", "orange": "ffa500",
    "orangered": "ff4500", "orchid": "da70d6", "palegoldenrod": "eee8aa", "palegreen": "98fb98",
    "paleturquoise": "afeeee", "palevioletred": "db7093", "papayawhip": "ffefd5",
    "peachpuff": "ffdab9", "peru": "cd853f", "pink": "ffc0cb", "plum": "dda0dd",
    "powderblue": "b0e0e6", "purple": "800080", "rebeccapurple": "663399", "red": "ff0000",
    "rosybrown": "bc8f8f", "royalblue": "4169e1", "saddlebrown": "8b4513", "salmon": "fa8072",
    "sandybrown": "f4a460", "seagreen": "2e8b57", "seashell": "fff5ee", "sienna": "a0522d",
    "silver": "c0c0c0", "skyblue": "87ceeb", "slateblue": "6a5acd", "slategray": "708090",
    "slategrey": "708090", "snow": "fffafa", "springgreen": "00ff7f", "steelblue": "4682b4",
    "tan": "d2b48c", "teal": "008080", "thistle": "d8bfd8", "tomato": "ff6347",
    "turquoise": "40e0d0", "violet": "ee82ee", "wheat": "f5deb3", "white": "ffffff",
    "whitesmoke": "f5f5f5", "yellow": "ffff00", "yellowgreen": "9acd32",
}
NON_COLOR_WORDS = {"none", "transparent", "inherit", "initial", "unset", "currentcolor",
                   "auto", "normal", "revert", "revert-layer"}
COLOR_PROPS = {"color", "background", "background-color", "background-image", "border",
               "border-color", "border-top", "border-right", "border-bottom", "border-left",
               "border-top-color", "border-right-color", "border-bottom-color",
               "border-left-color", "outline", "outline-color", "fill", "stroke", "stop-color",
               "box-shadow", "text-shadow", "text-decoration", "text-decoration-color",
               "column-rule", "column-rule-color", "caret-color", "accent-color",
               "flood-color", "lighting-color", "border-block", "border-inline"}
SVG_COLOR_ATTRS = ("fill", "stroke", "stop-color", "color", "flood-color", "lighting-color")
DYNAMIC_FUNCS = ("color-mix(", "light-dark(", "oklch(", "oklab(", "lab(", "lch(", "hwb(", "color(")


def _lin(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def to_oklab(rgb):
    r, g, b = (_lin(x) for x in rgb)
    l = (0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b) ** (1 / 3)
    m = (0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b) ** (1 / 3)
    s = (0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b) ** (1 / 3)
    return (0.2104542553 * l + 0.7936177850 * m - 0.0040720468 * s,
            1.9779984951 * l - 2.4285922050 * m + 0.4505937099 * s,
            0.0259040371 * l + 0.7827717662 * m - 0.8086757660 * s)


class Color:
    def __init__(self, rgb, alpha=1.0):
        self.rgb = tuple(rgb)
        self.alpha = alpha
        L, a, b = to_oklab(self.rgb)
        self.lab = (L, a, b)
        self.L = L
        self.C = math.hypot(a, b)
        self.H = math.degrees(math.atan2(b, a)) % 360

    @property
    def hex(self):
        return "#" + "".join("%02x" % round(x * 255) for x in self.rgb)

    def dist(self, other):
        return math.dist(self.lab, other.lab)


def _num(tok, scale=1.0):
    tok = tok.strip()
    if tok == "none":
        return 0.0
    if tok.endswith("%"):
        return float(tok[:-1]) / 100 * scale
    return float(tok)


def _hue(tok):
    tok = tok.strip().lower()
    for suf, k in (("deg", 1), ("grad", 0.9), ("rad", 180 / math.pi), ("turn", 360)):
        if tok.endswith(suf):
            return float(tok[: -len(suf)]) * k
    return float(tok)


def _hsl_to_rgb(h, s, l):
    h = h % 360
    c = (1 - abs(2 * l - 1)) * s
    x = c * (1 - abs((h / 60) % 2 - 1))
    m = l - c / 2
    r, g, b = [(c, x, 0), (x, c, 0), (0, c, x), (0, x, c), (x, 0, c), (c, 0, x)][int(h // 60)]
    return (r + m, g + m, b + m)


def parse_color(tok):
    """解析单个颜色记号，返回 Color；透明返回 'transparent'；无法解析返回 None。"""
    t = tok.strip().lower()
    if t == "transparent":
        return "transparent"
    if t.startswith("#"):
        h = t[1:]
        if len(h) in (3, 4):
            h = "".join(ch * 2 for ch in h)
        if len(h) not in (6, 8) or not re.fullmatch(r"[0-9a-f]+", h):
            return None
        a = int(h[6:8], 16) / 255 if len(h) == 8 else 1.0
        return Color([int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)], a)
    m = re.fullmatch(r"(rgba?|hsla?)\((.*)\)", t, re.S)
    if m:
        body = m.group(2).replace("/", " ").replace(",", " ")
        parts = body.split()
        if len(parts) not in (3, 4):
            return None
        try:
            a = _num(parts[3]) if len(parts) == 4 else 1.0
            if m.group(1).startswith("rgb"):
                rgb = []
                for p in parts[:3]:
                    v = _num(p, 255.0) if p.endswith("%") or p == "none" else float(p) if p != "none" else 0
                    if not p.endswith("%") and p != "none":
                        v = float(p) / 255
                    rgb.append(min(1.0, max(0.0, v)))
            else:
                rgb = _hsl_to_rgb(_hue(parts[0]), min(1, max(0, _num(parts[1]))),
                                  min(1, max(0, _num(parts[2]))))
        except ValueError:
            return None
        return Color(rgb, a)
    if t in NAMED:
        h = NAMED[t]
        return Color([int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)])
    return None


TOKEN_RE = re.compile(
    r"#[0-9a-zA-Z]+|(?:rgba?|hsla?|color-mix|light-dark|oklch|oklab|lab|lch|hwb|color)\([^()]*(?:\([^()]*\)[^()]*)*\)"
    r"|var\(\s*--[\w-]+\s*(?:,[^()]*)?\)|url\([^)]*\)|[a-zA-Z][\w-]*")


def resolve_vars(value, variables, depth=0):
    if depth > 10 or "var(" not in value:
        return value

    def rep(m):
        name = m.group(1)
        if name in variables:
            return variables[name]
        return m.group(2).strip() if m.group(2) is not None else m.group(0)
    new = re.sub(r"var\(\s*(--[\w-]+)\s*(?:,([^()]*))?\)", rep, value)
    return new if new == value else resolve_vars(new, variables, depth + 1)


def colors_in_value(value, variables):
    """返回 (颜色列表, 无法解析的记号列表)。"""
    value = resolve_vars(value, variables)
    found, unknown = [], []
    for m in TOKEN_RE.finditer(value):
        tok = m.group(0)
        low = tok.lower()
        if low.startswith("url(") or low in NON_COLOR_WORDS:
            continue
        if low.startswith(DYNAMIC_FUNCS) or (low.startswith("var(")):
            unknown.append(tok)
            continue
        is_func = low.startswith(("rgb", "hsl"))
        if not (tok.startswith("#") or is_func or low in NAMED):
            continue
        c = parse_color(tok)
        if c is None:
            unknown.append(tok)
        elif c != "transparent" and c.alpha > 0:
            found.append(c)
    return found, unknown


# ---------------------------------------------------------------- CSS 解析
def strip_comments(css):
    return re.sub(r"/\*.*?\*/", "", css, flags=re.S)


def parse_css(css):
    """返回 [(选择器, [(属性, 值)])]，展开 @media 等分组规则；忽略 @keyframes 内容。"""
    css = strip_comments(css)
    rules = []

    def block(s, i, out):
        buf = ""
        while i < len(s):
            ch = s[i]
            if ch == "{":
                head = buf.strip()
                buf = ""
                if head.startswith("@"):
                    name = head.split()[0].lower() if head.split() else head
                    if name in ("@media", "@supports", "@layer", "@container", "@scope"):
                        i = block(s, i + 1, out)
                    else:
                        i = skip(s, i + 1)
                        if name in ("@import", "@font-face"):
                            out.append((head, []))
                    continue
                j = s.find("}", i)
                if j < 0:
                    j = len(s)
                decls = []
                for d in split_decls(s[i + 1:j]):
                    if ":" in d:
                        k, v = d.split(":", 1)
                        decls.append((k.strip().lower(), v.strip()))
                out.append((head, decls))
                i = j + 1
                continue
            if ch == "}":
                return i + 1
            if ch == ";":
                if buf.strip().startswith("@"):
                    out.append((buf.strip(), []))
                buf = ""
            else:
                buf += ch
            i += 1
        return i

    def skip(s, i):
        depth = 1
        while i < len(s) and depth:
            depth += {"{": 1, "}": -1}.get(s[i], 0)
            i += 1
        return i

    block(css, 0, rules)
    return rules


def split_decls(body):
    out, buf, depth = [], "", 0
    for ch in body:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        if ch == ";" and depth == 0:
            out.append(buf)
            buf = ""
        else:
            buf += ch
    if buf.strip():
        out.append(buf)
    return out


def parse_inline(style):
    out = []
    for d in split_decls(style):
        if ":" in d:
            k, v = d.split(":", 1)
            out.append((k.strip().lower(), v.strip()))
    return out


# ---------------------------------------------------------------- 页面模型
class Page:
    def __init__(self, path):
        self.path = path
        with open(path, encoding="utf-8") as f:
            self.src = f.read()
        self.root = parse_html(self.src)
        self.els = self.root.elements()
        self.base = os.path.dirname(os.path.abspath(path))
        self.css_chunks = []      # (来源, css 文本)
        self.local_links = []
        self.external = []
        self.missing_local = []
        for e in self.els:
            if e.tag == "style":
                self.css_chunks.append(("style", "".join(c for c in e.children if isinstance(c, str))))
            elif e.tag == "link" and "stylesheet" in e.attrs.get("rel", "").lower():
                self._ref(e.attrs.get("href", ""), "样式表")
            elif e.tag == "script" and e.attrs.get("src"):
                self._ref(e.attrs["src"], "脚本")
            elif e.tag in ("img", "iframe", "embed", "source", "video", "audio") and e.attrs.get("src"):
                self._ref(e.attrs["src"], e.tag)
        for _, css in list(self.css_chunks):
            for m in re.finditer(r"@import\s+(?:url\()?['\"]?([^'\")\s;]+)", strip_comments(css)):
                self._ref(m.group(1), "@import", is_css=True)
            for m in re.finditer(r"url\(\s*['\"]?([^'\")]+)", strip_comments(css)):
                u = m.group(1)
                if re.match(r"(https?:)?//", u):
                    self.external.append("CSS 外部资源 " + u)
        self.rules = []
        for origin, css in self.css_chunks:
            for sel, decls in parse_css(css):
                self.rules.append((sel, decls))
        self.variables = {}
        for sel, decls in self.rules:
            for k, v in decls:
                if k.startswith("--"):
                    self.variables[k] = v

    def _ref(self, url, kind, is_css=False):
        url = url.strip()
        if not url or url.startswith("data:"):
            return
        if re.match(r"(https?:)?//", url) or re.match(r"^[a-z]+:", url):
            self.external.append(kind + " " + url)
            return
        if kind in ("样式表", "@import"):
            p = os.path.normpath(os.path.join(self.base, url.split("?")[0].split("#")[0]))
            if os.path.isfile(p):
                self.local_links.append(url)
                with open(p, encoding="utf-8") as f:
                    self.css_chunks.append((url, f.read()))
            else:
                self.missing_local.append(url)

    # 选择器匹配（支持 标签、.类、#id、以及三者组合；逗号分隔）
    @staticmethod
    def _match_compound(el, comp):
        m = re.fullmatch(r"([a-zA-Z][\w-]*|\*)?((?:[.#][\w-]+)*)", comp)
        if not m:
            return False
        tag, rest = m.group(1), m.group(2)
        if tag and tag != "*" and el.tag != tag.lower():
            return False
        for kind, name in re.findall(r"([.#])([\w-]+)", rest):
            if kind == "." and name not in el.classes():
                return False
            if kind == "#" and el.attrs.get("id") != name:
                return False
        return True

    def matching_rules(self, el):
        out = []
        for sel, decls in self.rules:
            for part in sel.split(","):
                comps = part.strip().split()
                if comps and self._match_compound(el, comps[-1]):
                    out.append(decls)
                    break
        return out

    def computed(self, el, prop, inherited=False):
        """返回元素上某属性的声明值（就近原则：style 属性 > 样式表顺序），可选沿祖先继承。"""
        node = el
        while node is not None and node.tag != "#document":
            val = None
            for decls in self.matching_rules(node):
                for k, v in decls:
                    if k == prop or (prop == "background-color" and k == "background"):
                        val = v
            for k, v in parse_inline(node.attrs.get("style", "")):
                if k == prop or (prop == "background-color" and k == "background"):
                    val = v
            if val is not None:
                return resolve_vars(val, self.variables)
            if not inherited:
                return None
            node = node.parent
        return None

    def body(self):
        for e in self.els:
            if e.tag == "body":
                return e
        return self.root


# ---------------------------------------------------------------- 检查
PASS, FAIL, MANUAL = "通过", "不通过", "需人工确认"


class Result:
    def __init__(self, rule):
        self.id = rule["编号"]
        self.text = rule["原文"]
        self.checks = []
        self.manual = list(rule.get("人工确认", []))

    def add(self, cid, name, ok, detail, manual=False):
        self.checks.append({"编号": cid, "项": name,
                            "结果": (MANUAL if manual else PASS) if ok else FAIL,
                            "说明": detail})

    @property
    def status(self):
        if any(c["结果"] == FAIL for c in self.checks):
            return FAIL
        if self.manual or any(c["结果"] == MANUAL for c in self.checks):
            return MANUAL
        return PASS


def is_neutral(c, cfg):
    n = cfg["中性色"]
    if c.C <= n["最大彩度C"]:
        return True
    alt = n["或"]
    return c.L >= 0.97 and c.C <= 0.035


def collect_colors(page):
    """返回 [(Color, 来源)] 与无法解析列表。"""
    found, unknown = [], []
    masked = set()
    mask_refs = set()
    for e in page.els:
        if e.tag in ("mask", "clippath"):
            masked.add(id(e))
            for d in e.elements():
                masked.add(id(d))
    # 仅被 <mask>/<clipPath> 引用的渐变只提供透明度，其颜色不计入配色
    for e in page.els:
        if id(e) in masked:
            for v in e.attrs.values():
                mask_refs.update(re.findall(r"url\(#([^)]+)\)", v))
    referenced_elsewhere = set()
    for e in page.els:
        if id(e) in masked:
            continue
        referenced_elsewhere.update(re.findall(r"url\(#([^)]+)\)", " ".join(e.attrs.values())))
    for _, css in page.css_chunks:
        referenced_elsewhere.update(re.findall(r"url\(#([^)]+)\)", css))
    for e in page.els:
        gid = e.attrs.get("id")
        if e.tag in ("lineargradient", "radialgradient") and gid in mask_refs and gid not in referenced_elsewhere:
            masked.add(id(e))
            for d in e.elements():
                masked.add(id(d))

    def scan(value, where):
        cs, un = colors_in_value(value, page.variables)
        found.extend((c, where) for c in cs)
        unknown.extend((u, where) for u in un)

    for sel, decls in page.rules:
        if sel.startswith("@"):
            continue
        for k, v in decls:
            if k in COLOR_PROPS or k.startswith("--"):
                # 自定义属性只在被颜色属性引用时计入；先全部收集再去重，未被引用的变量也算定义的颜色
                scan(v, sel)
    for e in page.els:
        if id(e) in masked or e.tag in ("style", "script"):
            continue
        if "style" in e.attrs:
            for k, v in parse_inline(e.attrs["style"]):
                if k in COLOR_PROPS or k.startswith("--"):
                    scan(v, "style 属性 <%s>" % e.tag)
        for a in SVG_COLOR_ATTRS:
            if a in e.attrs:
                scan(e.attrs[a], "%s=%s" % (a, e.tag))
        if e.tag == "body" or e.tag in ("font",):
            for a in ("bgcolor", "text", "color"):
                if a in e.attrs:
                    scan(e.attrs[a], a)
    return found, unknown


def check_rule1(page, rules, cfg):
    rule = rules["规则"][0]
    res = Result(rule)
    spec = {c["id"]: c for c in rule["自动检查"]}
    body = page.body()
    ff = page.computed(body, "font-family", inherited=True) or ""
    kws = spec["1.1"]["关键词"]
    # 按逗号拆成单个字体名比较；"sans-serif" 不算衬线
    fams = [f.strip().strip("\"'").lower() for f in ff.split(",")]
    ok = any(f != "sans-serif" and any(k in f for k in kws) for f in fams)
    res.add("1.1", "正文衬线字体", ok, "font-family: %s" % (ff or "未声明（默认非宋体衬线）"))

    bg = page.computed(body, "background-color", inherited=True)
    if bg is None and body.attrs.get("bgcolor"):
        bg = body.attrs["bgcolor"]
    cs = colors_in_value(bg, page.variables)[0] if bg else []
    if cs:
        c = cs[0]
        ok = c.L >= spec["1.2"]["最小明度L"] and is_neutral(c, cfg)
        res.add("1.2", "宣纸色背景", ok, "背景 %s，明度 L=%.3f，彩度 C=%.3f" % (c.hex, c.L, c.C))
    else:
        res.add("1.2", "宣纸色背景", False, "未声明页面背景色（浏览器默认为纯白，无宣纸底色）")

    fg = page.computed(body, "color", inherited=True)
    if fg is None and body.attrs.get("text"):
        fg = body.attrs["text"]
    cs = colors_in_value(fg, page.variables)[0] if fg else []
    if cs:
        c = cs[0]
        ok = c.L <= spec["1.3"]["最大明度L"] and is_neutral(c, cfg)
        res.add("1.3", "墨色正文", ok, "文字 %s，明度 L=%.3f，彩度 C=%.3f" % (c.hex, c.L, c.C))
    else:
        res.add("1.3", "墨色正文", False, "未声明正文文字颜色（默认纯黑，非墨色，需显式设置）")
    return res


def cluster(colors, thr):
    groups = []
    for c in colors:
        for g in groups:
            if c.dist(g[0]) < thr:
                g.append(c)
                break
        else:
            groups.append([c])
    return groups


def check_rule2(page, rules, cfg):
    rule = rules["规则"][1]
    res = Result(rule)
    spec = {c["id"]: c for c in rule["自动检查"]}
    found, unknown = collect_colors(page)
    uniq_unknown = sorted(set(u for u, _ in unknown))
    if uniq_unknown:
        res.add("2.1", "颜色可解析", True, "有无法静态解析的颜色，需人工确认：" + "、".join(uniq_unknown), manual=True)
        res.manual.append("确认无法解析的颜色是否符合配色要求")
    else:
        res.add("2.1", "颜色可解析", True, "所有颜色均已解析")

    thr = spec["2.4"]["归并阈值ΔE"]
    groups = cluster([c for c, _ in found], thr)
    reps = [g[0] for g in groups]
    chromatic = [c for c in reps if not is_neutral(c, cfg)]
    maxc = cfg["低饱和"]["最大彩度C"]
    too_sat = [c for c in chromatic if c.C > maxc]
    res.add("2.2", "低饱和", not too_sat,
            ("彩度超过 %.2f：%s" % (maxc, "、".join("%s(C=%.3f)" % (c.hex, c.C) for c in too_sat)))
            if too_sat else "非中性色 %d 种，彩度均 ≤ %.2f" % (len(chromatic), maxc))

    ob, bb = cfg["橙色族"]["色相H"], cfg["蓝色族"]["色相H"]
    bad_hue = [c for c in chromatic if not (ob[0] <= c.H <= ob[1] or bb[0] <= c.H <= bb[1])]
    res.add("2.3", "色相范围", not bad_hue,
            ("不在橙色/蓝色区间：%s" % "、".join("%s(H=%.0f°)" % (c.hex, c.H) for c in bad_hue))
            if bad_hue else "非中性色色相均在橙色 %s° 或蓝色 %s° 区间" % (ob, bb))

    mc, ma = spec["2.4"]["彩色种类上限"], spec["2.4"]["全部颜色种类上限"]
    ok = len(chromatic) <= mc and len(reps) <= ma
    res.add("2.4", "颜色种类少", ok, "彩色 %d 种（上限 %d）：%s；含中性色共 %d 种（上限 %d）" % (
        len(chromatic), mc, "、".join(c.hex for c in chromatic) or "无", len(reps), ma))
    res.colors = {"彩色": [c.hex for c in chromatic], "全部": [c.hex for c in reps]}
    return res


def primary_font(v):
    """取字体栈的第一个字体名，同一主字体的不同回退写法视为一种。"""
    return v.split(",")[0].strip().strip("\"'").lower()


def check_rule3(page, rules, cfg):
    rule = rules["规则"][2]
    res = Result(rule)
    spec = {c["id"]: c for c in rule["自动检查"]}
    body = page.body()
    bels = body.elements()

    ext = len(page.external)
    res.add("3.1", "外部依赖", ext <= spec["3.1"]["上限"],
            "外部依赖 %d 个（上限 %d）%s%s" % (ext, spec["3.1"]["上限"],
                                       "：" + "；".join(page.external) if page.external else "",
                                       "；本地样式表 " + "、".join(page.local_links) if page.local_links else ""))

    styles = [re.sub(r"\s+", "", e.attrs["style"]).strip(";").lower() for e in page.els if "style" in e.attrs]
    counts = {}
    for s in styles:
        counts[s] = counts.get(s, 0) + 1
    rep = max(counts.values()) if counts else 0
    worst = max(counts, key=counts.get) if counts else ""
    res.add("3.2", "内联样式重复", rep <= spec["3.2"]["上限"],
            "同一 style 属性最多重复 %d 次（上限 %d）%s" % (rep, spec["3.2"]["上限"], "：" + worst if rep > 1 else ""))
    res.add("3.3", "style 属性数量", len(styles) <= spec["3.3"]["上限"],
            "style 属性 %d 个（上限 %d）" % (len(styles), spec["3.3"]["上限"]))

    css_all = "\n".join(css for _, css in page.css_chunks) + "\n".join(e.attrs.get("style", "") for e in page.els)
    imp = len(re.findall(r"!\s*important", css_all, re.I))
    res.add("3.4", "!important 数量", imp <= spec["3.4"]["上限"], "!important %d 处（上限 %d）" % (imp, spec["3.4"]["上限"]))

    nonsvg = [e for e in bels if e.tag != "svg" and not any(a.tag == "svg" for a in e.ancestors())]
    lim = spec["3.5"]["上限"]
    res.add("3.5", "非 SVG 元素数量", len(nonsvg) <= lim, "非 SVG 元素 %d 个（上限 %d）" % (len(nonsvg), lim))

    def depth(e):
        return sum(1 for _ in e.ancestors())
    d = max((depth(e) for e in bels), default=0)
    res.add("3.6", "DOM 最大嵌套深度", d <= spec["3.6"]["上限"], "最大嵌套深度 %d（上限 %d）" % (d, spec["3.6"]["上限"]))

    nrules = sum(1 for sel, _ in page.rules if not sel.startswith("@"))
    res.add("3.7", "CSS 规则数量", nrules <= spec["3.7"]["上限"], "CSS 规则 %d 条（上限 %d）" % (nrules, spec["3.7"]["上限"]))

    fams = set()
    for sel, decls in page.rules:
        for k, v in decls:
            if k == "font-family":
                fams.add(primary_font(resolve_vars(v, page.variables)))
    for e in page.els:
        for k, v in parse_inline(e.attrs.get("style", "")):
            if k == "font-family":
                fams.add(primary_font(v))
        if "font-family" in e.attrs:
            fams.add(primary_font(e.attrs["font-family"]))
    res.add("3.8", "字体族数量", len(fams) <= spec["3.8"]["上限"], "字体族声明 %d 种（上限 %d）" % (len(fams), spec["3.8"]["上限"]))

    shadows = 0
    decls_all = [dv for _, decls in page.rules for dv in decls]
    decls_all += [kv for e in page.els for kv in parse_inline(e.attrs.get("style", ""))]
    for k, v in decls_all:
        if k in ("box-shadow", "text-shadow") and v.strip().lower() != "none":
            shadows += 1
        shadows += len(re.findall(r"drop-shadow\(", v))
    res.add("3.9", "投影数量", shadows <= spec["3.9"]["上限"], "投影 %d 处（上限 %d）" % (shadows, spec["3.9"]["上限"]))
    return res


def check_rule4(page, rules, cfg):
    rule = rules["规则"][3]
    res = Result(rule)
    spec = {c["id"]: c for c in rule["自动检查"]}
    headers = [e for e in page.els if e.tag == "header" and not any(a.tag in ("article", "section") for a in e.ancestors())]
    h1s = [e for e in page.els if e.tag == "h1"]
    h1 = None
    if headers:
        inner = [e for e in headers[0].elements() if e.tag == "h1"]
        h1 = inner[0] if inner else None
    ok = bool(headers) and h1 is not None and bool(h1s) and h1 is h1s[0]
    if not headers:
        msg = "缺少 <header> 页眉"
    elif h1 is None:
        msg = "页眉 <header> 中没有 <h1> 标题"
    elif h1 is not h1s[0]:
        msg = "页眉中的 h1 不是页面第一个 h1"
    else:
        msg = "存在页眉 <header> 及其中的 <h1>"
    res.add("4.1", "页眉与标题存在", ok, msg)

    if h1 is not None:
        t = re.sub(r"\s+", "", h1.text(skip_classes=("seal",)))
        lim = spec["4.2"]["最多字符"]
        res.add("4.2", "标题简短", 0 < len(t) <= lim, "标题「%s」共 %d 字（上限 %d）" % (t, len(t), lim))
    else:
        res.add("4.2", "标题简短", False, "无法取得页眉标题")
    res.add("4.3", "标题唯一", len(h1s) == 1, "h1 共 %d 个" % len(h1s))
    return res


NOTE_RE = re.compile(r"(^|[-_\s])(notes?|remarks?|footnotes?|beizhu)([-_\s]|$)", re.I)


def is_note(e):
    if e.tag == "footer":
        return True
    if e.attrs.get("role") == "note":
        return True
    key = e.attrs.get("class", "") + " " + e.attrs.get("id", "")
    return bool(NOTE_RE.search(key))


def visible_after(note, body):
    """备注区之后（文档顺序）是否还有正文内容。"""
    inside = set(id(d) for d in note.elements())
    skip_tags = {"script", "style", "link", "meta", "template", "noscript"}
    after = []
    for e in body.elements():
        if e.order <= note.order or id(e) in inside:
            continue
        if e.tag in skip_tags or any(a.tag in skip_tags for a in e.ancestors()):
            continue
        if any(a.attrs.get("aria-hidden") == "true" or "hidden" in a.attrs for a in [e] + list(e.ancestors())):
            continue
        # 只包含备注区的包装元素不算
        if note in e.elements():
            continue
        if e.text().strip() or e.tag in ("img", "svg", "table", "canvas", "video", "iframe", "input", "button"):
            after.append(e)
    return after


def px_size(v, base=16.0):
    if not v:
        return None
    m = re.match(r"\s*([\d.]+)(px|rem|em|pt)?", v)
    if not m:
        return None
    x, u = float(m.group(1)), m.group(2) or "px"
    return {"px": x, "rem": x * 16, "em": x * base, "pt": x * 4 / 3}[u]


def check_rule5(page, rules, cfg):
    rule = rules["规则"][4]
    res = Result(rule)
    body = page.body()
    notes = [e for e in body.elements() if is_note(e)]
    # 去掉嵌套在其他备注区里的备注元素
    notes = [n for n in notes if not any(is_note(a) for a in n.ancestors())]
    if not notes:
        res.add("5.1", "备注位于最下端", True, "未发现备注区（若页面有需备注的内容，请人工确认）")
        return res
    note = notes[-1]
    after = visible_after(note, body)
    desc = "<%s%s>" % (note.tag, (' class="%s"' % note.attrs["class"]) if note.attrs.get("class") else "")
    if len(notes) > 1:
        earlier = [n for n in notes[:-1]]
        # 前面的备注区后面有内容是正常的，只要最后一个备注区在末尾即可；但备注分散也提示
    res.add("5.1", "备注位于最下端", not after,
            ("备注区 %s 之后还有内容：%s" % (desc, "、".join("<%s>" % e.tag + (e.text().strip()[:12]) for e in after[:3])))
            if after else "备注区 %s 位于页面内容最后" % desc)

    fs_n = px_size(page.computed(note, "font-size", inherited=True))
    fs_b = px_size(page.computed(body, "font-size", inherited=True)) or 16.0
    col_n = page.computed(note, "color", inherited=True)
    col_b = page.computed(body, "color", inherited=True)
    probs, info = [], []
    if fs_n is not None:
        info.append("字号 %gpx（正文 %gpx）" % (fs_n, fs_b))
        if fs_n > fs_b:
            probs.append("备注字号大于正文")
    cn = colors_in_value(col_n, page.variables)[0] if col_n else []
    cb = colors_in_value(col_b, page.variables)[0] if col_b else []
    if cn and cb:
        info.append("颜色 %s（正文 %s）" % (cn[0].hex, cb[0].hex))
        if cn[0].L < cb[0].L - 0.02:
            probs.append("备注颜色深于正文")
    res.add("5.2", "备注样式弱于正文", not probs, "；".join(probs + info) or "未声明备注字号/颜色，跳过")
    return res


def check(path, rules_path=None):
    with open(rules_path or os.path.join(HERE, "rules.json"), encoding="utf-8") as f:
        rules = json.load(f)
    cfg = rules["色彩模型"]
    page = Page(path)
    results = [fn(page, rules, cfg) for fn in (check_rule1, check_rule2, check_rule3, check_rule4, check_rule5)]
    failed = any(r.status == FAIL for r in results)
    out = {
        "文件": path,
        "结论": FAIL if failed else MANUAL,
        "规则": [{"编号": r.id, "原文": r.text, "结果": r.status, "检查": r.checks, "人工确认": r.manual}
               for r in results],
    }
    if page.missing_local:
        out["提示"] = "找不到本地样式表：" + "、".join(page.missing_local)
    return out


def render(out):
    lines = ["检查文件：%s" % out["文件"]]
    if "提示" in out:
        lines.append("提示：" + out["提示"])
    for r in out["规则"]:
        lines.append("")
        lines.append("规则%d「%s」：%s" % (r["编号"], r["原文"], r["结果"]))
        for c in r["检查"]:
            lines.append("  [%s] %s %s：%s" % (c["结果"], c["编号"], c["项"], c["说明"]))
        for m in r["人工确认"]:
            lines.append("  [需人工确认] %s" % m)
    n_fail = sum(1 for r in out["规则"] if r["结果"] == FAIL)
    n_man = sum(1 for r in out["规则"] if r["结果"] == MANUAL)
    lines.append("")
    lines.append("总结：%d 条不通过，%d 条需人工确认，%d 条通过" % (
        n_fail, n_man, len(out["规则"]) - n_fail - n_man))
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser(description="HTML UI 规则检查器")
    ap.add_argument("html", nargs="+", help="要检查的 HTML 文件")
    ap.add_argument("--json", action="store_true", help="以 JSON 输出")
    ap.add_argument("--rules", help="规则数据文件（默认与本脚本同目录的 rules.json）")
    a = ap.parse_args(argv)
    code = 0
    outs = []
    for p in a.html:
        try:
            out = check(p, a.rules)
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as e:
            print("错误：无法检查 %s：%s" % (p, e), file=sys.stderr)
            code = 2
            continue
        outs.append(out)
        if out["结论"] == FAIL and code == 0:
            code = 1
    if a.json:
        print(json.dumps(outs if len(a.html) > 1 else outs[0], ensure_ascii=False, indent=2) if outs else "[]")
    else:
        print("\n\n".join(render(o) for o in outs))
    return code


if __name__ == "__main__":
    sys.exit(main())
