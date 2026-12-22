"""
Selector tests for cssselect backend
"""

from __future__ import annotations

import gc
import pickle
import weakref
from abc import ABC, abstractmethod
from typing import Any

import pytest
from cssselect import __version__ as CSSSELECT_VERSION_STRING
from cssselect.parser import SelectorSyntaxError
from cssselect.xpath import ExpressionError
from cssselect.xpath import XPathExpr as OriginalXPathExpr
from packaging.version import Version

from parsel import Selector, css2xpath
from parsel.csstranslator import (
    GenericTranslator,
    HTMLTranslator,
    TranslatorProtocol,
    XPathExpr,
)

CSSSELECT_VERSION = Version(CSSSELECT_VERSION_STRING)

HTMLBODY = """
<html>
<body>
<div>
 <a id="name-anchor" name="foo"></a>
 <a id="tag-anchor" rel="tag" href="http://localhost/foo">link</a>
 <a id="nofollow-anchor" rel="nofollow" href="https://example.org"> link</a>
 <p id="paragraph">
   lorem ipsum text
   <b id="p-b">hi</b> <em id="p-em">there</em>
   <b id="p-b2">guy</b>
   <input type="checkbox" id="checkbox-unchecked" />
   <input type="checkbox" id="checkbox-disabled" disabled="" />
   <input type="text" id="text-checked" checked="checked" />
   <input type="hidden" />
   <input type="hidden" disabled="disabled" />
   <input type="checkbox" id="checkbox-checked" checked="checked" />
   <input type="checkbox" id="checkbox-disabled-checked"
          disabled="disabled" checked="checked" />
   <fieldset id="fieldset" disabled="disabled">
     <input type="checkbox" id="checkbox-fieldset-disabled" />
     <input type="hidden" />
   </fieldset>
 </p>
 <map name="dummymap">
   <area shape="circle" coords="200,250,25" href="foo.html" id="area-href" />
   <area shape="default" id="area-nohref" />
 </map>
</div>
<div class="cool-footer" id="foobar-div" foobar="ab bc cde">
    <span id="foobar-span">foo ter</span>
</div>
</body></html>
"""


class TestTranslatorBase(ABC):
    @property
    @abstractmethod
    def tr_cls(self) -> type[TranslatorProtocol]:
        raise NotImplementedError

    def c2x(self, css: str) -> str:
        return self.tr_cls().css_to_xpath(css)

    @pytest.mark.parametrize(
        ("css", "xpath"),
        [
            ("::attr(name)", "descendant-or-self::*/@name"),
            ("a::attr(href)", "descendant-or-self::a/@href"),
            (
                "a ::attr(img)",
                "descendant-or-self::a/descendant-or-self::*/@img",
            ),
            ("a > ::attr(class)", "descendant-or-self::a/*/@class"),
            (
                r"a::attr(\:foo)",
                "descendant-or-self::a/attribute::*[name() = ':foo']",
            ),
            (
                r"a::attr(foo\:bar)",
                "descendant-or-self::a/attribute::*[name() = 'foo:bar']",
            ),
        ],
    )
    def test_attr_function(self, css: str, xpath: str) -> None:
        assert self.c2x(css) == xpath, css

    @pytest.mark.parametrize(
        ("css", "exc"),
        [
            ("::attr(12)", ExpressionError),
            ("::attr(34test)", ExpressionError),
            ("::attr(@href)", SelectorSyntaxError),
        ],
    )
    def test_attr_function_exception(self, css: str, exc: type[Exception]) -> None:
        with pytest.raises(exc):
            self.c2x(css)

    @pytest.mark.parametrize(
        ("css", "xpath"),
        [
            ("::text", "descendant-or-self::text()"),
            ("p::text", "descendant-or-self::p/text()"),
            ("p ::text", "descendant-or-self::p/descendant-or-self::text()"),
            ("#id::text", "descendant-or-self::*[@id = 'id']/text()"),
            ("p#id::text", "descendant-or-self::p[@id = 'id']/text()"),
            (
                "p#id ::text",
                "descendant-or-self::p[@id = 'id']/descendant-or-self::text()",
            ),
            ("p#id > ::text", "descendant-or-self::p[@id = 'id']/*/text()"),
            (
                "p#id ~ ::text",
                "descendant-or-self::p[@id = 'id']/following-sibling::*/text()",
            ),
            ("a[href]::text", "descendant-or-self::a[@href]/text()"),
            (
                "a[href] ::text",
                "descendant-or-self::a[@href]/descendant-or-self::text()",
            ),
            (
                "p::text, a::text",
                "descendant-or-self::p/text() | descendant-or-self::a/text()",
            ),
        ],
    )
    def test_text_pseudo_element(self, css: str, xpath: str) -> None:
        assert self.c2x(css) == xpath, css

    @pytest.mark.parametrize(
        ("css", "exc"),
        [
            ("::attribute(12)", ExpressionError),
            ("::text()", ExpressionError),
            ("::attr(@href)", SelectorSyntaxError),
        ],
    )
    def test_pseudo_function_exception(self, css: str, exc: type[Exception]) -> None:
        with pytest.raises(exc):
            self.c2x(css)

    @pytest.mark.parametrize(
        ("css", "exc"),
        [
            ("::text-node", ExpressionError),
        ],
    )
    def test_unknown_pseudo_element(self, css: str, exc: type[Exception]) -> None:
        with pytest.raises(exc):
            self.c2x(css)

    @pytest.mark.parametrize(
        ("css", "exc"),
        [
            (":text", ExpressionError),
            (":attribute(name)", ExpressionError),
        ],
    )
    def test_unknown_pseudo_class(self, css: str, exc: type[Exception]) -> None:
        with pytest.raises(exc):
            self.c2x(css)


class TestHTMLTranslator(TestTranslatorBase):
    tr_cls = HTMLTranslator


class TestGenericTranslator(TestTranslatorBase):
    tr_cls = GenericTranslator


@pytest.mark.parametrize("tr_cls", [GenericTranslator, HTMLTranslator])
class TestTranslatorCache:
    def test_cache(self, tr_cls: type[GenericTranslator | HTMLTranslator]) -> None:
        tr = tr_cls()
        assert tr.css_to_xpath("a::text") == tr.css_to_xpath("a::text")
        assert tr._cache.cache_info().hits == 1

    def test_garbage_collection(
        self, tr_cls: type[GenericTranslator | HTMLTranslator]
    ) -> None:
        tr = tr_cls()
        tr.css_to_xpath("a::text")
        ref = weakref.ref(tr)
        del tr
        gc.collect()
        assert ref() is None

    def test_pickle(self, tr_cls: type[GenericTranslator | HTMLTranslator]) -> None:
        tr = pickle.loads(pickle.dumps(tr_cls()))  # noqa: S301
        assert tr.css_to_xpath("a::text") == "descendant-or-self::a/text()"


def test_css2xpath() -> None:
    prefilter = (
        "contains(@class, 'some-class') and "
        if CSSSELECT_VERSION >= Version("1.6.0")
        else ""
    )
    expected_xpath = (
        f"descendant-or-self::*[@class and {prefilter}contains("
        "concat(' ', normalize-space(@class), ' '), ' some-class ')]"
    )
    assert css2xpath(".some-class") == expected_xpath


def test_xpathexpr_join_wrong_type() -> None:
    expr = XPathExpr(path="foo")
    with pytest.raises(ValueError, match="can only join expressions"):
        expr.join("/", OriginalXPathExpr(path="bar"))


class TestCSSSelector:
    sel = Selector(text=HTMLBODY)

    def x(self, *a: Any, **kw: Any) -> list[str]:
        return [v.strip() for v in self.sel.css(*a, **kw).extract() if v.strip()]

    def test_selector_simple(self) -> None:
        for x in self.sel.css("input"):
            assert isinstance(x, self.sel.__class__), x
        assert self.sel.css("input").extract() == [
            x.extract() for x in self.sel.css("input")
        ]

    def test_text_pseudo_element(self) -> None:
        assert self.x("#p-b2") == ['<b id="p-b2">guy</b>']
        assert self.x("#p-b2::text") == ["guy"]
        assert self.x("#p-b2 ::text") == ["guy"]
        assert self.x("#paragraph::text") == ["lorem ipsum text"]
        assert self.x("#paragraph ::text") == ["lorem ipsum text", "hi", "there", "guy"]
        assert self.x("p::text") == ["lorem ipsum text"]
        assert self.x("p ::text") == ["lorem ipsum text", "hi", "there", "guy"]

    def test_attribute_function(self) -> None:
        assert self.x("#p-b2::attr(id)") == ["p-b2"]
        assert self.x(".cool-footer::attr(class)") == ["cool-footer"]
        assert self.x(".cool-footer ::attr(id)") == ["foobar-div", "foobar-span"]
        assert self.x('map[name="dummymap"] ::attr(shape)') == ["circle", "default"]

    @pytest.mark.parametrize("attribute", ["href", "HREF", "HrEf", '"HREF"'])
    def test_attribute_function_case(self, attribute: str) -> None:
        assert self.x(f"#tag-anchor::attr({attribute})") == ["http://localhost/foo"]

    def test_nested_selector(self) -> None:
        assert self.sel.css("p").css("b::text").extract() == ["hi", "guy"]
        assert self.sel.css("div").css("area:last-child").extract() == [
            '<area shape="default" id="area-nohref">'
        ]

    def test_pseudoclass_has(self) -> None:
        assert self.x("p:has(b)::text") == ["lorem ipsum text"]


class TestCSSSelectorBytes(TestCSSSelector):
    sel = Selector(body=bytes(HTMLBODY, encoding="utf-8"))


@pytest.mark.parametrize("attribute", ["data-Ü", "DATA-Ü", '"DATA-Ü"'])
def test_html_attribute_function_non_ascii(attribute: str) -> None:
    sel = Selector(text='<a data-Ü="MixedCase" data-ü="other">link</a>')
    assert sel.css(f"a::attr({attribute})").get() == "MixedCase"
    assert sel.css("a::attr(data-ü)").get() == "other"


@pytest.mark.parametrize(
    "translator", [GenericTranslator(), HTMLTranslator(xhtml=True)]
)
def test_attribute_function_case_sensitive(translator: TranslatorProtocol) -> None:
    sel = Selector(text='<a HREF="upper" href="lower"/>', type="xml")
    assert sel.xpath(translator.css_to_xpath("a::attr(HREF)")).get() == "upper"
    assert sel.xpath(translator.css_to_xpath("a::attr(href)")).get() == "lower"
    assert sel.xpath(translator.css_to_xpath("a::attr(HrEf)")).get() is None
