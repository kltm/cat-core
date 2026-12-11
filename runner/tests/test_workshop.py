"""The workshop: where a builder's commands are run, apart from the harness."""
from __future__ import annotations

import os
from pathlib import Path

import pytest
from catcore.runner import workshop
from catcore.runner.workshop import Workshop


@pytest.fixture
def shop(tmp_path: Path) -> Workshop:
    made = Workshop(tmp_path / "work", separate=False)
    (tmp_path / "work" / "product").mkdir(parents=True)
    (tmp_path / "work" / "tmp").mkdir()
    return made


def test_commands_are_run_apart_from_the_harness_or_not_at_all(tmp_path: Path) -> None:
    # The harness must be root to run a command as another user. A harness that is not refuses,
    # and nothing is run as the harness itself unless that is asked for by name, as these tests do.
    if os.geteuid() != 0:
        with pytest.raises(workshop.NotSeparate):
            Workshop(tmp_path)


def test_a_command_is_given_nothing_of_what_the_run_was_given(shop: Workshop, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GITHUB_TOKEN", "a-token-of-the-run")
    monkeypatch.setenv("CAT_MODEL_KEY", "a-key-of-the-run")
    ran = shop.run("env")
    assert ran.exit == 0
    assert "a-token-of-the-run" not in ran.output and "a-key-of-the-run" not in ran.output
    assert f"HOME={shop.root}" in ran.output
    # What the harness itself runs with is not on a command's path.
    assert "cat-core" not in shop.env["PATH"]


def test_a_command_is_ended_with_what_it_started_when_its_time_is_up(shop: Workshop) -> None:
    ran = shop.run("sleep 30 & sleep 30; echo never", timeout=1)
    assert ran.timed_out and ran.exit is None and "never" not in ran.output
    assert ran.seconds < 10


def test_a_command_that_ended_is_not_waited_on_for_what_it_left_running(shop: Workshop) -> None:
    # What it left running holds its output open, and keeps printing.
    ran = shop.run("(while true; do echo more; sleep 0.1; done) & sleep 31415 & echo done; exit 3", timeout=30)
    assert (ran.exit, ran.timed_out) == (3, False) and "done" in ran.output and ran.seconds < 10
    # And it is ended with the command.
    assert shop.run("pgrep -x sleep -a | grep -c 31415").output.strip() == "0"


def test_what_a_command_prints_is_kept_at_its_start_and_its_end(shop: Workshop) -> None:
    ran = shop.run("echo first; head -c 400000 /dev/zero | tr '\\0' x; echo; echo last", keep=(1000, 1000))
    assert ran.exit == 0 and ran.truncated
    assert ran.output.startswith("first") and ran.output.rstrip().endswith("last")
    assert len(ran.output) < 3000
    assert shop.run("exit 7").exit == 7
    assert shop.run(["/no/such/program"]).exit == 127


def test_files_are_put_and_read_and_taken_by_commands_and_a_link_is_never_followed(shop: Workshop, tmp_path: Path) -> None:
    secret = tmp_path / "of-the-harness"
    secret.write_text("a-key-of-the-run")
    assert shop.put({"index.html": b"<p>hello</p>", "js/app.js": b"let a = 1;\n"}, shop.product) == []
    assert shop.run("cat js/app.js", cwd=shop.product).output == "let a = 1;\n"
    found = shop.read([str(shop.product / "index.html"), str(shop.product / "none"), str(shop.product / "js")])
    assert found[str(shop.product / "index.html")] == (b"<p>hello</p>", None)
    assert found[str(shop.product / "none")] == (None, "file_not_found")
    assert found[str(shop.product / "js")] == (None, "is_directory")
    # A link to a file outside, a link to a directory outside, and what is made again wherever a product is used.
    os.symlink(secret, shop.product / "leak.txt")
    os.symlink(tmp_path, shop.product / "outside")
    (shop.product / "node_modules").mkdir()
    (shop.product / "node_modules" / "big.js").write_text("x")
    (shop.product / "acceptance").mkdir()
    (shop.product / "acceptance" / "test_it.py").write_text("x")
    files, left = shop.take()
    assert files == {"index.html": b"<p>hello</p>", "js/app.js": b"let a = 1;\n"}
    assert left == ["leak.txt"]
    assert all(b"a-key-of-the-run" not in content for content in files.values())


def test_a_product_is_held_to_what_a_product_may_hold(shop: Workshop, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(workshop, "MAX_FILES", 2)
    monkeypatch.setattr(workshop, "MAX_FILE_BYTES", 10)
    shop.put({"a.txt": b"a", "b.txt": b"b", "c.txt": b"c", "large.txt": b"x" * 11}, shop.product)
    files, left = shop.take()
    assert sorted(files) == ["a.txt", "b.txt"] and sorted(left) == ["c.txt", "large.txt"]


def test_the_directory_is_made_ready_with_an_interpreters_environment_of_its_own(tmp_path: Path) -> None:
    shop = Workshop(tmp_path / "work", separate=False)
    assert shop.open()
    assert shop.run("command -v python", cwd=shop.product).output.strip() == f"{shop.venv}/bin/python"
    # Nothing of the harness's packages is in it.
    assert shop.run("python -c 'import catcore'").exit != 0
    shop.put({"requirements.txt": b""}, shop.product)
    assert shop.install().exit == 0
    (shop.venv / "marker").write_text("installed by hand")
    assert shop.renew() and not (shop.venv / "marker").exists()
    shop.clear(shop.product)
    assert list(shop.product.iterdir()) == []


def test_a_product_names_packages_and_nothing_else(shop: Workshop) -> None:
    """By a line that installs the product itself, a product once put a program of its own in
    place of one its tests call. Such a line is refused, and nothing is installed."""
    assert shop.install().exit == 0   # no file: no packages
    for line in ("-e .", ".", "./helper", "-r more.txt", "--index-url https://example.invalid/simple",
                 "git+https://example.invalid/a/b", "helper @ file:///work/product", "https://example.invalid/x.whl"):
        shop.put({"requirements.txt": f"# what the product needs\n{line}\n".encode()}, shop.product)
        ran = shop.install()
        assert ran.exit == 1 and "may name packages and nothing else" in ran.output, line
    # Named plainly, packages are handed to the installer by name, and no line of the file is read by it.
    asked: list[list[str]] = []
    run = shop.run

    def recording(command, **kwargs):  # type: ignore[no-untyped-def]
        if isinstance(command, list) and command[:3] == ["python", "-m", "pip"]:
            asked.append(command)
            return workshop.Ran(exit=0, output="")
        return run(command, **kwargs)

    shop.run = recording  # type: ignore[method-assign]
    shop.put({"requirements.txt": b"requests>=2.31   # for the service\n\nrdflib[sparql] ~= 7.0\n"}, shop.product)
    assert shop.install().exit == 0
    assert asked == [["python", "-m", "pip", "install", "--quiet", "--", "requests>=2.31", "rdflib[sparql] ~= 7.0"]]


def test_the_clouds_addresses_read_closed_only_when_a_connection_is_refused_or_has_no_way(
        monkeypatch: pytest.MonkeyPatch) -> None:
    import errno

    tried: list[tuple[str, int]] = []

    def answering(how):  # type: ignore[no-untyped-def]
        def connect(address, timeout):  # type: ignore[no-untyped-def]
            tried.append(address)
            return how(address)
        return connect

    def refused(address):  # type: ignore[no-untyped-def]
        raise ConnectionRefusedError(errno.ECONNREFUSED, "refused")

    monkeypatch.setattr(workshop.socket, "create_connection", answering(refused))
    assert workshop.metadata_closed()
    # Each address is tried, and the agent's address at both of its ports.
    assert tried == [("169.254.169.254", 80), ("168.63.129.16", 80), ("168.63.129.16", 32526)]

    def no_way(address):  # type: ignore[no-untyped-def]
        raise OSError(errno.ENETUNREACH, "no way there")

    monkeypatch.setattr(workshop.socket, "create_connection", answering(no_way))
    assert workshop.metadata_closed()

    # One that only runs out of time says nothing: it may be open and slow. Nothing is built then.
    def slow(address):  # type: ignore[no-untyped-def]
        raise TimeoutError("timed out")

    monkeypatch.setattr(workshop.socket, "create_connection", answering(slow))
    assert not workshop.metadata_closed()

    class Open:
        def __enter__(self):  # type: ignore[no-untyped-def]
            return self

        def __exit__(self, *_):  # type: ignore[no-untyped-def]
            return False

    def second_open(address):  # type: ignore[no-untyped-def]
        if address == ("168.63.129.16", 32526):
            return Open()
        raise ConnectionRefusedError(errno.ECONNREFUSED, "refused")

    monkeypatch.setattr(workshop.socket, "create_connection", answering(second_open))
    assert not workshop.metadata_closed()


def test_what_a_helper_printed_is_read_as_what_it_should_be_and_nothing_more(shop: Workshop,
                                                                              monkeypatch: pytest.MonkeyPatch) -> None:
    """Something a command left running can write into a helper's output. Whatever is read there
    is held to its form: nothing raises, and a product's file has a plain path under its directory."""
    import base64
    import json

    def printing(text: str):  # type: ignore[no-untyped-def]
        return lambda *args, **kwargs: workshop.Ran(exit=0, output=text)

    b64 = base64.b64encode(b"x").decode()
    monkeypatch.setattr(shop, "_python", printing(json.dumps({
        "files": {"ok.txt": b64, "../../tests/tests.yaml": b64, "/etc/passwd": b64, "a//b": b64, "a/./b": b64,
                  "not-base64": "!!!", "a-number": 7, "sub/ok.txt": b64},
        "left": "not a list"})))
    assert shop.take() == ({"ok.txt": b"x", "sub/ok.txt": b"x"},
                           ["../../tests/tests.yaml", "/etc/passwd", "a//b", "a/./b", "not-base64", "a-number"])
    for text in ("[]", '{"files": []}', '{"files": {"a": 1}, "left": 3}', "not json", '"a string"'):
        monkeypatch.setattr(shop, "_python", printing(text))
        files, left = shop.take()
        assert files == {} and isinstance(left, list)
        assert shop.read(["/work/x"]) == {"/work/x": (None, "invalid_path")}
        assert shop.put({"a.txt": b"x"}, shop.product) in ([], [str(shop.product / "a.txt")])
    monkeypatch.setattr(shop, "_python", printing(json.dumps({"/work/x": ["!!!", None], "/work/y": [b64, None],
                                                              "/work/z": "not a pair"})))
    assert shop.read(["/work/x", "/work/y", "/work/z"]) == {
        "/work/x": (None, "invalid_path"), "/work/y": (b"x", None), "/work/z": (None, "invalid_path")}
