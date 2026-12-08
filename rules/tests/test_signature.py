from catcore.rules import signature

# The example in GitHub's documentation ("Validating webhook deliveries").
SECRET = b"It's a Secret to Everybody"
BODY = b"Hello, World!"
HEADER = "sha256=757107ea0eb2509fc211221cce984b8a37570b6d7586c22c46f4379c8b043e17"


def test_githubs_documented_example() -> None:
    assert signature.expected(SECRET, BODY) == HEADER
    assert signature.is_valid(SECRET, BODY, HEADER)


def test_what_is_refused() -> None:
    assert not signature.is_valid(SECRET, BODY + b"!", HEADER)
    assert not signature.is_valid(b"another secret", BODY, HEADER)
    assert not signature.is_valid(SECRET, BODY, None)
    assert not signature.is_valid(SECRET, BODY, "")
    assert not signature.is_valid(SECRET, BODY, HEADER.removeprefix("sha256="))
    assert not signature.is_valid(b"", BODY, signature.expected(b"", BODY))
