# Basic usage of the Selector, strongly typed to test the typing of parsel's API.
from __future__ import annotations

import re

from parsel import Selector


def correct() -> None:
    selector = Selector(
        text="<html><body><ul><li>1</li><li>2</li><li>3</li></ul></body></html>"
    )

    li_values: list[str] = selector.css("li").getall()
    li_first: str | None = selector.css("li").get()
    li_first_default: str = selector.css("li").get("")
    li_first_default.strip()
    selector.re_first(re.compile(r"[32]"), "").strip()
    xpath_values: list[str] = selector.xpath(
        "//somens:a/text()", namespaces={"somens": "http://scrapy.org"}
    ).extract()

    json_selector = Selector(text='{"a": 1, "b": [2, 3]}')
    json_val: int | None = json_selector.jmespath("a").get()
    json_val_default: int = json_selector.jmespath("a").get(0)
    json_list: list[int] = json_selector.jmespath("b").getall()
    json_single_list: list[int] = json_selector.jmespath("a")[0].getall()
    _ = json_selector.jmespath("a").get() == 1
    _ = json_selector.jmespath("b").getall() == [2, 3]
    _ = json_selector.jmespath("a")[0].getall() == [1]

    class MySelector(Selector):
        def my_own_func(self) -> int:
            return 3

    my_selector = MySelector()
    res: int = my_selector.my_own_func()
    sub_res: int = my_selector.xpath("//somens:a/text()")[0].my_own_func()
    jsonpath_res: int = my_selector.jsonpath("$.a")[0].my_own_func()


# Negative checks: all the code lines below have typing errors.
# the "# type: ignore" comment makes sure that mypy identifies them as errors.


def incorrect() -> None:
    selector = Selector(
        text="<html><body><ul><li>1</li><li>2</li><li>3</li></ul></body></html>"
    )

    # Wrong query type in css.
    selector.css(5).getall()  # type: ignore[arg-type]

    # Cannot assign a list to an int.
    li_values: int = selector.css("li").getall()  # type: ignore[assignment]
    single_values: int = selector.css("li")[0].getall()  # type: ignore[assignment]

    # get() without a default may return None.
    li_first: str = selector.css("li").get()  # type: ignore[assignment]
    selector.css("li").get().strip()  # type: ignore[union-attr]

    # Default type is preserved in get()'s return type.
    li_wrong_default: int = selector.css("li").get("")  # type: ignore[arg-type]
    selector.css("li").get("").nonexistent()  # type: ignore[union-attr]

    # Cannot use a string to define namespaces in xpath.
    selector.xpath(
        "//somens:a/text()",
        namespaces='{"somens": "http://scrapy.org"}',  # type: ignore[arg-type]
    ).extract()

    # Typo in the extract method name.
    selector.css("li").extact()  # type: ignore[attr-defined]

    class MySelector(Selector):
        def my_own_func(self) -> int:
            return 3

    my_selector = MySelector()
    res: str = my_selector.my_own_func()  # type: ignore[assignment]
    sub_res: str = my_selector.xpath("//somens:a/text()")[0].my_own_func()  # type: ignore[assignment]
