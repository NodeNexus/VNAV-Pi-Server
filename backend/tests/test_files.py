import os
import sys

import pytest

from .conftest import WITH_KEY


@pytest.fixture
def shared(settings):
    root = settings.files_root
    (root / "Notes").mkdir()
    (root / "Notes/list.txt").write_text("milk\nbread ✓\n", "utf-8")
    (root / "a.txt").write_text("a")
    (root / "B.bin").write_bytes(b"\x89PNG\0\0")
    (root / "long.log").write_text("x" * 150_000)
    (root.parent / "secret.txt").write_text("secret")
    (root.parent / "shared-not").mkdir()
    (root.parent / "shared-not/secret.txt").write_text("secret")
    return root


def get(client, what, path=""):
    return client.get(f"/api/files{what}", params={"path": path}, headers=WITH_KEY)


def test_listing(client, shared):
    found = get(client, "").json()
    assert (found["root"], found["path"], found["more"]) == ("shared", "", 0)
    assert [(i["name"], i["kind"], i["size"]) for i in found["items"]] == [("Notes", "folder", None), ("a.txt", "file", 1), ("B.bin", "file", 6), ("long.log", "file", 150_000)]
    assert [i["path"] for i in get(client, "", "Notes").json()["items"]] == ["Notes/list.txt"]


def test_preview(client, shared):
    assert get(client, "/preview", "Notes/list.txt").json() == {"name": "list.txt", "path": "Notes/list.txt", "size": (shared / "Notes/list.txt").stat().st_size, "text": (shared / "Notes/list.txt").read_bytes().decode(), "cut": False}
    assert get(client, "/preview", "B.bin").json()["text"] is None
    long = get(client, "/preview", "long.log").json()
    assert (len(long["text"]), long["cut"], long["size"]) == (100_000, True, 150_000)


def test_download(client, shared):
    answer = get(client, "/download", "B.bin")
    assert answer.content == b"\x89PNG\0\0"
    assert answer.headers["content-disposition"] == 'attachment; filename="B.bin"' and answer.headers["content-type"] == "application/octet-stream"


@pytest.mark.parametrize("path", ["../secret.txt", "Notes/../../secret.txt", "..\\secret.txt", "../shared-not/secret.txt", "/../secret.txt", "//..//secret.txt", "..", "C:\\Windows\\win.ini", "/etc/passwd", "a.txt\0.png"])
def test_nothing_outside(client, shared, path):
    for what in ("", "/preview", "/download"):
        answer = get(client, what, path)
        assert answer.status_code in (403, 404) and "secret" not in answer.text.replace("secret.txt", "")


def link(target, place):
    try:
        os.symlink(target, place, target_is_directory=target.is_dir())
    except OSError:
        pytest.skip("this account may not make links")


def test_links_do_not_lead_outside(client, shared):
    link(shared.parent, shared / "way-out")
    link(shared.parent / "secret.txt", shared / "innocent.txt")
    link(shared / "a.txt", shared / "same.txt")
    link(shared / "nowhere", shared / "broken")
    kinds = {i["name"]: (i["kind"], i["path"]) for i in get(client, "").json()["items"]}
    assert kinds["way-out"] == kinds["innocent.txt"] == kinds["broken"] == ("locked", None)
    assert kinds["same.txt"] == ("file", "same.txt")
    for path in ("way-out", "way-out/secret.txt", "innocent.txt"):
        for what in ("", "/preview", "/download"):
            assert get(client, what, path).status_code == 403
    assert get(client, "/preview", "same.txt").json()["text"] == "a"


@pytest.mark.skipif(sys.platform == "win32", reason="there are no pipes among the files on Windows")
def test_a_pipe_does_not_hang_the_server(client, shared):
    os.mkfifo(shared / "pipe")
    assert {i["name"]: i["kind"] for i in get(client, "").json()["items"]}["pipe"] == "locked"
    assert get(client, "/preview", "pipe").status_code == 404


def test_wrong_kind(client, shared):
    assert get(client, "", "a.txt").status_code == 404
    assert get(client, "/preview", "Notes").status_code == 404
    assert get(client, "/preview", "nothing").status_code == 404


def test_no_shared_folder(settings):
    from dataclasses import replace

    from fastapi.testclient import TestClient

    from app.main import create_app
    with TestClient(create_app(replace(settings, files_root=None))) as client:
        answer = get(client, "")
        assert answer.status_code == 404 and "ALLOWED_ROOT_PATH" in answer.json()["detail"]
