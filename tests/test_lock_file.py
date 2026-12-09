"""The image installs exact, checksummed packages (M3 task T009, security review 1 finding 8).

requirements.txt gives minimum versions. requirements.lock pins every package, direct and
indirect, to one version with its SHA-256 hashes. It is made with uv as one file for every
platform (`--universal`), so the laptop, CI (x86_64) and the image (arm64) install the same
versions [read: `uv pip compile --help`, uv 0.13.10]. pip then refuses any file whose hash does
not match (`--require-hashes`). The base image is pinned by digest, not by a tag that can move.
"""
import re
from pathlib import Path

from packaging.requirements import Requirement
from packaging.utils import canonicalize_name

ROOT = Path(__file__).resolve().parent.parent
LOCK = ROOT / "requirements.lock"


def lock_pins() -> dict:
    """name -> (version, number of hashes), from the lock file."""
    text = re.sub(r"\\\r?\n\s*", " ", LOCK.read_text(encoding="utf-8"))
    pins = {}
    for line in text.splitlines():
        line = line.split(" #", 1)[0].strip()
        if not line or line.startswith("#"):
            continue
        m = re.match(r"([A-Za-z0-9_.\-\[\]]+)==([^\s;]+)", line)
        assert m, f"not pinned with ==: {line[:80]}"
        name = canonicalize_name(re.sub(r"\[.*\]", "", m.group(1)))
        hashes = re.findall(r"--hash=sha256:[0-9a-f]{64}", line)
        pins[name] = (m.group(2), len(hashes))
    return pins


def direct_requirements() -> list[Requirement]:
    reqs = []
    for line in (ROOT / "requirements.txt").read_text(encoding="utf-8").splitlines():
        line = line.split("#", 1)[0].strip()
        if line:
            reqs.append(Requirement(line))
    return reqs


def test_every_locked_package_is_pinned_with_hashes():
    pins = lock_pins()
    assert len(pins) > 20
    for name, (version, hashes) in pins.items():
        assert hashes >= 1, name


def test_every_direct_requirement_is_locked_at_an_allowed_version():
    pins = lock_pins()
    for req in direct_requirements():
        name = canonicalize_name(req.name)
        assert name in pins, req.name
        assert req.specifier.contains(pins[name][0], prereleases=True), (req.name, pins[name][0])


def test_the_lock_says_how_it_was_made():
    head = LOCK.read_text(encoding="utf-8")[:1500]
    assert "uv pip compile" in head and "--universal" in head and "--generate-hashes" in head
    assert "--python-version 3.13" in head


def test_the_image_installs_only_the_locked_hashed_packages():
    dockerfile = (ROOT / "Dockerfile").read_text(encoding="utf-8")
    assert "COPY requirements.lock ." in dockerfile and "COPY requirements.txt" not in dockerfile
    assert "--require-hashes -r requirements.lock" in dockerfile


def test_the_base_image_is_pinned_by_digest():
    dockerfile = (ROOT / "Dockerfile").read_text(encoding="utf-8")
    assert re.search(r"^FROM python:3\.13-slim@sha256:[0-9a-f]{64}\s*$", dockerfile, flags=re.M)


def test_ci_tests_the_same_locked_packages():
    workflow = (ROOT / ".github" / "workflows" / "checks.yml").read_text(encoding="utf-8")
    assert "pip install --require-hashes -r requirements.lock" in workflow


def test_the_lock_tool_is_pinned_in_the_dev_requirements():
    dev = (ROOT / "requirements-dev.txt").read_text(encoding="utf-8")
    assert re.search(r"^uv==\d+\.\d+\.\d+$", dev, flags=re.M)
    assert "(requirements.lock)" in dev.splitlines()[0]   # the first line names the image's file


# PR #60 review

def test_langchain_core_stays_at_the_version_level3_was_evaluated_with():
    # DECISIONS.md records langchain-core 1.8.4 for the frozen Level 3 runs. The lock had picked
    # 1.8.5. It is pinned in requirements.txt so the deployed agent runs what was evaluated.
    assert lock_pins()["langchain-core"][0] == "1.8.4"
    assert re.search(r"^langchain-core==1\.8\.4\b", (ROOT / "requirements.txt").read_text(encoding="utf-8"),
                     flags=re.M)


def dev_lock_pins() -> dict:
    global LOCK
    saved, LOCK = LOCK, ROOT / "requirements-dev.lock"
    try:
        return lock_pins()
    finally:
        LOCK = saved


def test_the_dev_tools_are_locked_too_and_agree_with_the_image_lock():
    dev = dev_lock_pins()
    assert {"cfn-lint", "uv"} <= set(dev)
    image = lock_pins()
    for name, (version, _) in dev.items():
        if name in image:
            assert image[name][0] == version, name   # built with -c requirements.lock
    head = (ROOT / "requirements-dev.lock").read_text(encoding="utf-8")[:1500]
    assert "-c requirements.lock" in head and "--generate-hashes" in head


def test_ci_and_the_readme_install_the_dev_lock_with_hashes():
    workflow = (ROOT / ".github" / "workflows" / "checks.yml").read_text(encoding="utf-8")
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "pip install --require-hashes -r requirements-dev.lock" in workflow
    assert "--require-hashes -r requirements-dev.lock" in readme


def test_ci_fails_when_a_lock_no_longer_matches_its_requirements():
    workflow = (ROOT / ".github" / "workflows" / "checks.yml").read_text(encoding="utf-8")
    for lock in ("requirements.lock", "requirements-dev.lock"):
        command = (ROOT / lock).read_text(encoding="utf-8").splitlines()[1].lstrip("# ").strip()
        assert command in workflow, lock   # CI reruns the exact command from the file's header
    assert "git diff --exit-code requirements.lock requirements-dev.lock" in workflow


def test_the_update_steps_are_written_down():
    decisions = (ROOT / "docs" / "DECISIONS.md").read_text(encoding="utf-8")
    entry = decisions[decisions.index("## D34."):]
    for needle in ("uv pip compile", "-P ", "-U", "hub.docker.com", "1.8.4"):
        assert needle in entry, needle
