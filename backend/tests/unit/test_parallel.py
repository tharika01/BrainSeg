"""Work prepared side by side."""

from brainseg.parallel import prepare_ahead


def test_preparing_ahead_keeps_the_order() -> None:
    assert list(prepare_ahead(lambda n: n * 2, range(20), ahead=3)) == [n * 2 for n in range(20)]
