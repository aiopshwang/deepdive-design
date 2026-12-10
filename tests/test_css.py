# -*- coding: utf-8 -*-
"""The CSS reader: parsing, printing, nesting, selectors, media and the cascade."""
import unittest

import helpers  # noqa: F401
from designkit import css, cssval, dom


class ParseTest(unittest.TestCase):
    def test_minified_and_pretty_read_the_same(self):
        pretty = """
        :root { --brand: #5E6AD2; }
        .hero { display: grid; grid-template-columns: 1.1fr .9fr; gap: 4rem; }
        @media (min-width: 768px) { .card > img { border-radius: 8px 8px 0 0 } }
        """
        mini = ":root{--brand:#5E6AD2}.hero{display:grid;grid-template-columns:1.1fr .9fr;gap:4rem}@media (min-width:768px){.card>img{border-radius:8px 8px 0 0}}"

        def bag(text):
            return sorted((d.prop, cssval.norm(d.prop, d.value)) for s, r, c in css.walk_rules(css.parse(text)) for d in r.decls)

        self.assertEqual(bag(pretty), bag(mini))

    def test_strings_urls_and_brackets_do_not_end_a_rule(self):
        items = css.parse('@font-face{font-family:"A;B";src:url(data:font/woff2;base64,AA{};x) format("woff2")}.a{content:"}"}.b{color:red}')
        faces = list(css.at_rules(items, ("font-face",)))
        self.assertEqual(len(faces), 1)
        self.assertEqual(dict((d.prop, d.value) for d in faces[0].decls)["font-family"], '"A;B"')
        selectors = [s for s, r, c in css.walk_rules(items)]
        self.assertEqual(selectors, [".a", ".b"])

    def test_dump_keeps_values_and_important(self):
        out = css.dump(css.parse(".x{color:RGBA(0,0,0,.5)!important;margin:0 auto}"))
        self.assertIn("color: RGBA(0,0,0,.5) !important;", out)
        self.assertIn("margin: 0 auto;", out)

    def test_nesting_is_written_out(self):
        items = css.parse(".nest{color:red;&:hover{color:blue}.child{margin:0}@media (min-width:900px){padding:10px}}")
        found = [(s, [d.prop for d in r.decls], [a.prelude for a in c]) for s, r, c in css.walk_rules(items)]
        self.assertIn((".nest:hover", ["color"], []), found)
        self.assertIn((".nest .child", ["margin"], []), found)
        self.assertIn((".nest", ["padding"], ["(min-width:900px)"]), found)

    def test_keyframe_steps_are_not_style_rules(self):
        items = css.parse("@keyframes spin{from{transform:rotate(0)}to{transform:rotate(360deg)}}.a{animation:spin 1s}")
        self.assertEqual([s for s, r, c in css.walk_rules(items)], [".a"])


class SelectorTest(unittest.TestCase):
    def setUp(self):
        self.root = dom.parse('<div id="app" class="wrap"><ul><li class="a md:grid-cols-3">1</li><li class="b">2</li>'
                              '<li class="c w-[92%]" data-x="yes">3</li></ul><p>t</p></div>')

    def pick(self, selector):
        return [n.text() for n in dom.select(self.root, selector)]

    def test_escaped_utility_class_names(self):
        self.assertEqual(self.pick(".md\\:grid-cols-3"), ["1"])
        self.assertEqual(self.pick(".w-\\[92\\%\\]"), ["3"])

    def test_structural_and_logical_pseudo_classes(self):
        self.assertEqual(self.pick("li:nth-child(2)"), ["2"])
        self.assertEqual(self.pick("li:not(.a):not(.c)"), ["2"])
        self.assertEqual(self.pick(":is(.a, .c)"), ["1", "3"])
        self.assertEqual(self.pick("li:last-child"), ["3"])
        self.assertEqual(self.pick("[data-x=yes]"), ["3"])

    def test_combinators(self):
        self.assertEqual(self.pick("#app > ul > .b"), ["2"])
        self.assertEqual(self.pick(".a + li"), ["2"])
        self.assertEqual(self.pick(".a ~ li"), ["2", "3"])
        self.assertEqual(self.pick(".wrap p"), ["t"])

    def test_states_count_as_could_apply(self):
        self.assertEqual(self.pick("li.b:hover"), ["2"])

    def test_specificity(self):
        self.assertEqual(css.specificity(css.parse_selector("#a .b li:hover")), (1, 2, 1))
        self.assertEqual(css.specificity(css.parse_selector(":where(#a) .b")), (0, 1, 0))
        self.assertEqual(css.specificity(css.parse_selector(":is(#a, .b) p")), (1, 0, 1))


class MediaAndCascadeTest(unittest.TestCase):
    def test_media_queries(self):
        self.assertTrue(css.media_applies("(min-width:768px)", 1440))
        self.assertFalse(css.media_applies("(min-width:768px)", 390))
        self.assertTrue(css.media_applies("screen and (max-width: 600px)", 390))
        self.assertFalse(css.media_applies("print", 1440))
        self.assertTrue(css.media_applies("(width >= 48rem)", 1440))
        self.assertTrue(css.media_applies("(400px <= width <= 900px)", 600))

    def test_effective_values_change_with_width(self):
        sheet = css.parse(".hero{display:grid;grid-template-columns:1fr 1fr}@media (max-width:600px){.hero{grid-template-columns:1fr}}"
                          ".hero:hover{display:block}")
        root = dom.parse('<section class="hero" style="gap:8px"></section>')
        el = dom.select(root, ".hero")[0]
        index = css.StyleIndex([sheet])
        wide, narrow = index.effective(el, 1440), index.effective(el, 390)
        self.assertEqual(wide["grid-template-columns"], "1fr 1fr")
        self.assertEqual(narrow["grid-template-columns"], "1fr")
        self.assertEqual(wide["display"], "grid")  # :hover is not the element at rest
        self.assertEqual(wide["gap"], "8px")  # the style attribute wins


if __name__ == "__main__":
    unittest.main()
