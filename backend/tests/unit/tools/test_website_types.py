from brainseg.tools import website_types


def test_the_websites_types_match_the_api() -> None:
    written = website_types.FILE.read_text()

    assert written == website_types.types_as_text(), "Run: make api-types"
