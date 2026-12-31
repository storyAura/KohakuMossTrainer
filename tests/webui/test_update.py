"""The web UI's update on real git clones: merge, refuse, restore (model-free)."""

import subprocess
from types import SimpleNamespace

import pytest

from kohakumoss.webui import update

USER = ("-c", "user.name=t", "-c", "user.email=t@example.com")


def git(root, *args):
    argv = ["git", "-C", str(root), *USER, *args]
    subprocess.run(argv, check=True, capture_output=True)


def commit(root, name, text):
    path = root / name
    path.parent.mkdir(exist_ok=True)
    path.write_text(text, encoding="utf-8")
    git(root, "add", "-A")
    git(root, "commit", "-m", f"edit {name}")


@pytest.fixture
def repos(tmp_path):
    """(official repository, a clone of it on its own branch without an upstream)."""
    official, clone = tmp_path / "team" / "official", tmp_path / "clone"
    official.mkdir(parents=True)
    git(official, "init", "-b", "main")
    commit(official, "a.txt", "one\n")
    commit(official, "b.txt", "one\n")
    git(tmp_path, "clone", str(official), str(clone))
    git(clone, "config", "user.name", "t")
    git(clone, "config", "user.email", "t@example.com")
    git(clone, "switch", "-c", "local", "--no-track")
    return official, clone


def head(root):
    return update.git(root, "rev-parse", "HEAD")


def test_status_and_merge_keep_local_work(repos):
    official, clone = repos
    assert update.status(clone)["behind"] == 0
    commit(clone, "mine.txt", "mine\n")
    (clone / "b.txt").write_text("not committed\n", encoding="utf-8")
    commit(official, "a.txt", "two\n")
    found = update.status(clone)
    assert (found["behind"], found["source"], found["branch"]) == (
        1,
        "team/official",
        "main",
    )
    assert [c["title"] for c in found["commits"]] == ["edit a.txt"]
    update.update(clone)
    assert (clone / "a.txt").read_text(encoding="utf-8") == "two\n"
    assert (clone / "b.txt").read_text(encoding="utf-8") == "not committed\n"
    assert (clone / "mine.txt").exists() and update.status(clone)["behind"] == 0


@pytest.mark.parametrize("committed", [True, False])
def test_clashing_edits_leave_the_clone_as_it_was(repos, committed):
    official, clone = repos
    commit(official, "a.txt", "theirs\n")
    if committed:
        commit(clone, "a.txt", "mine\n")
    else:
        (clone / "a.txt").write_text("mine\n", encoding="utf-8")
    before = head(clone)
    with pytest.raises(update.UpdateError) as err:
        update.update(clone)
    assert err.value.code == (update.CONFLICT if committed else update.LOCAL_EDITS)
    assert "a.txt" in str(err.value)
    assert head(clone) == before and not update.merging(clone)
    assert (clone / "a.txt").read_text(encoding="utf-8") == "mine\n"


@pytest.mark.parametrize("stop", [update.UpdateError("no disk"), KeyboardInterrupt()])
def test_failed_step_restores_the_code(repos, monkeypatch, stop):
    official, clone = repos
    commit(official, "pyproject.toml", "[project]\n")
    commit(official, "webui/index.html", "new\n")
    (clone / "b.txt").write_text("not committed\n", encoding="utf-8")
    before, ran = head(clone), []

    def build(root, fresh):
        ran.append("build")
        raise stop

    monkeypatch.setattr(update, "install", lambda root, live: ran.append(live))
    monkeypatch.setattr(update, "build", build)
    with pytest.raises(type(stop)):
        update.update(clone, live=True)
    assert ran == [True, "build"] and head(clone) == before
    assert not (clone / "webui" / "index.html").exists()
    assert (clone / "b.txt").read_text(encoding="utf-8") == "not committed\n"
    assert update.status(clone)["behind"] == 2


@pytest.mark.windows
def test_live_install_never_replaces_a_package(tmp_path, monkeypatch):
    ran = []
    plan = SimpleNamespace(stderr="Would install 1 package\n + new==1")
    monkeypatch.setattr(update.shutil, "which", lambda name: name)
    monkeypatch.setattr(update.metadata, "version", lambda name: "2.14.1+cu130")
    monkeypatch.setattr(update, "step", lambda what, argv, cwd: ran.append(argv))
    monkeypatch.setattr(update, "captured", lambda *a: plan)
    update.install(tmp_path, live=True)
    assert ran[0][-4:-2] == ["--extra-index-url", update.TORCH_INDEX + "cu130"]
    plan.stderr = " - torch==2\n + torch==3"
    with pytest.raises(update.UpdateError) as err:
        update.install(tmp_path, live=True)
    assert err.value.code == update.IN_USE and len(ran) == 1
    update.install(tmp_path, live=False)
    assert len(ran) == 2


def test_not_a_clone(tmp_path):
    with pytest.raises(update.UpdateError, match="not a git clone"):
        update.status(tmp_path)
