from typing import Any

import pytest

from parsel import Selector


@pytest.mark.parametrize(
    "kwargs",
    [
        {"text": "<p>hello</p>", "type": "text"},
        {"body": b"<p>hello</p>", "type": "text"},
        {"root": "<p>hello</p>", "type": "text"},
    ],
    ids=["text", "body", "root"],
)
def test_text_selector_uses_root_for_xpath(kwargs: dict[str, Any]) -> None:
    selector = Selector(**kwargs)
    assert selector.get() == "<p>hello</p>"
    assert selector.xpath("//p/text()").getall() == ["hello"]
    assert selector.css("p::text").getall() == ["hello"]
