"""Small explicit math tree -> native Office Math, without rasterization.

Strings are literal mathematical text, not LaTeX. Each operator is structural.
For expressions outside this vocabulary use a reviewed native OMML file.
"""
from lxml import etree
from docx.oxml import OxmlElement

M = "http://schemas.openxmlformats.org/officeDocument/2006/math"


def element(tag, *children):
    node = OxmlElement("m:" + tag)
    for child in children:
        node.append(child)
    return node


def nodes(value):
    if isinstance(value, str):
        t = element("t")
        t.text = value
        t.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
        return [element("r", t)]
    if isinstance(value, list):
        return [node for part in value for node in nodes(part)]
    if not isinstance(value, dict) or len(value) != 1:
        raise ValueError("Math must be text, a sequence, or a single operator object")
    kind, args = next(iter(value.items()))
    if kind in ("frac", "sup", "sub"):
        if not isinstance(args, list) or len(args) != 2:
            raise ValueError(f"{kind} requires two arguments")
        if kind == "frac":
            return [element("f", element("num", *nodes(args[0])), element("den", *nodes(args[1])))]
        return [element("sSup" if kind == "sup" else "sSub",
                        element("e", *nodes(args[0])), element(kind, *nodes(args[1])))]
    if kind == "sqrt":
        hide = element("degHide")
        hide.set("{" + M + "}val", "1")
        return [element("rad", element("radPr", hide), element("deg"), element("e", *nodes(args)))]
    raise ValueError(f"Unsupported math operator: {kind}")


def math(value):
    return element("oMath", *nodes(value))


def read_math(path):
    parser = etree.XMLParser(resolve_entities=False, no_network=True, load_dtd=False)
    root = etree.parse(str(path), parser).getroot()
    if root.tag != "{" + M + "}oMath":
        raise ValueError("Native math file must have m:oMath as its root")
    allowed_ns = {M, "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
    for node in root.iter():
        if not isinstance(node.tag, str) or etree.QName(node).namespace not in allowed_ns:
            raise ValueError("Math file contains non-math namespaces")
        if etree.QName(node).localname in {"object", "drawing", "pict", "altChunk", "hyperlink"}:
            raise ValueError("External objects are not allowed in native math")
    return root
