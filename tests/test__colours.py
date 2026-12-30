import pytest

from github_manager import colours


@pytest.mark.parametrize(
    "text, colour, expected",
    [
        ("empty", "", f"empty{colours.RESET}"),
        ("red", colours.RED, f"{colours.RED}red{colours.RESET}"),
        ("blue + bold", colours.BLUE + colours.BOLD, f"{colours.BLUE + colours.BOLD}blue + bold{colours.RESET}"),
    ],
)
def test__colour(text: str, colour: str, expected: str):
    assert expected == colours.colour(text, colour)
