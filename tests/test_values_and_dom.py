# -*- coding: utf-8 -*-
"""Canonical values and the small DOM."""
import unittest

import helpers  # noqa: F401
from designkit import cssval, dom


class ValueTest(unittest.TestCase):
    def test_lengths_colours_and_calc(self):
        self.assertEqual(cssval.norm("padding", "6rem 1.5rem"), "96px 24px")
        self.assertEqual(cssval.norm("color", "hsl(210 50% 40% / .5)"), "rgba(51,102,153,0.5)")
        self.assertEqual(cssval.norm("color", "#ABC"), "#aabbcc")
        self.assertEqual(cssval.norm("background", "White"), "#ffffff")
        self.assertEqual(cssval.norm("margin", "calc(1.5rem * .5)"), "12px")
        self.assertEqual(cssval.norm("margin", "calc(100% - 24px)"), "calc(100% - 24px)")
        self.assertEqual(cssval.norm("font-family", '"Inter", system-ui'), "inter,system-ui")
        self.assertEqual(cssval.norm("margin-top", "calc(1.5rem * calc(1 - 0))"), "24px")  # Tailwind's space-y

    def test_shorthands_open_up(self):
        self.assertEqual(cssval.longhands("padding", "6rem 1.5rem"),
                         [("padding-top", "96px"), ("padding-right", "24px"), ("padding-bottom", "96px"), ("padding-left", "24px")])
        self.assertEqual(cssval.longhands("flex", "1"), [("flex-grow", "1"), ("flex-shrink", "1"), ("flex-basis", "0%")])
        self.assertEqual(cssval.longhands("grid-column", "1 / -1"), [("grid-column-start", "1"), ("grid-column-end", "-1")])
        self.assertEqual(cssval.longhands("gap", "24px"), [("row-gap", "24px"), ("column-gap", "24px")])
        self.assertIn(("border-left-color", "rgba(0,0,0,0.1)"), cssval.longhands("border", "1px solid RGBA(0,0,0,.1)"))
        self.assertEqual(cssval.longhands("margin-inline-start", "8px"), [("margin-left", "8px")])

    def test_variables_resolve(self):
        self.assertEqual(cssval.resolve("var(--a) var(--b, 4px)", {"--a": ["1px", "2px"]}), ["1px 4px", "2px 4px"])

    def test_categories(self):
        self.assertEqual(cssval.category("grid-template-columns"), cssval.LAYOUT)
        self.assertEqual(cssval.category("letter-spacing"), cssval.TYPE)
        self.assertEqual(cssval.category("background-color"), cssval.COLOR)
        self.assertEqual(cssval.category("border-radius"), cssval.SHAPE)
        self.assertEqual(cssval.category("transition"), cssval.MOTION)
        self.assertEqual(cssval.category("--brand"), cssval.VARS)


class DomTest(unittest.TestCase):
    def test_implied_end_tags(self):
        root = dom.parse("<div><p>one<p>two</div><ul><li>a<li>b</ul>")
        self.assertEqual([p.text() for p in root.find_all("p")], ["one", "two"])
        self.assertEqual(len(root.find("ul").elements()), 2)

    def test_svg_self_closing(self):
        root = dom.parse('<svg viewBox="0 0 1 1"><path d="M0"/><circle r="1"/></svg><p>after</p>')
        self.assertEqual([c.tag for c in root.find("svg").elements()], ["path", "circle"])
        self.assertEqual(root.find("p").parent.tag, "#document")

    def test_text_keeps_inline_pieces_together(self):
        root = dom.parse("<h2>작은 식당의 <span>38%</span>가</h2><ul><li>하나</li><li>둘</li></ul>")
        self.assertEqual(root.find("h2").text(), "작은 식당의 38%가")
        self.assertEqual(root.find("ul").text(), "하나 둘")

    def test_serialize_and_skeleton(self):
        root = dom.parse('<section class="a"><div><h1>T <em>x</em></h1></div><img src="a.png"></section>')
        out = dom.serialize(root.find("section"))
        self.assertIn('<h1>T <em>x</em></h1>', out)
        self.assertEqual(dom.skeleton(root.find("section")), ["section", "div", "h1", "em", ")", ")", ")", "img", ")", ")"])


if __name__ == "__main__":
    unittest.main()
