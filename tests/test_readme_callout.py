"""The live-demo link stands out, with a way to ask for a switch-on (owner, 30 Nov 2026).

The owner saw that a reader may click the link, find it does not load, and leave without reading
on. So the visitor section opens with a GitHub callout box (an "IMPORTANT" alert): first that the
demo is usually off, then the link, then how to ask for it to be switched on. The contact route is
a GitHub issue, the owner's choice at T021 (28 Nov 2026). Issues are public, so the box warns
against personal data, and no email address goes in the repository (AGENTS.md rule 2).
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
README = (ROOT / "README.md").read_text(encoding="utf-8")
LINK = "https://riskfilings-analysis-demo.yatabuild.com"


def visitor_section():
    start = README.index("\n## For visitors: try the live demo")
    end = README.find("\n## ", start + 1)
    return README[start:end]


def callout():
    lines = visitor_section().splitlines()[2:]      # skip the empty line and the heading
    body = [l for l in lines if l.strip()]
    assert body[0] == "> [!IMPORTANT]", body[0]
    box = []
    for line in lines[lines.index("> [!IMPORTANT]"):]:
        if not line.startswith(">"):
            break
        box.append(line)
    return "\n".join(box)


def test_the_section_opens_with_a_callout_box():
    box = callout()
    first = box.splitlines()[1]
    # The first line says the demo is usually off, in bold, before the link.
    assert first.startswith("> **") and "switched off most of the time" in first and "does not load" in first
    assert box.index("switched off most of the time") < box.index(LINK)


def test_the_box_holds_the_link_and_the_way_to_ask():
    box = callout()
    for needle in (LINK, "the author switches it on", 'open an issue in this repository titled "Demo request"',
                   "public", "personal data"):
        assert needle in box, needle
    assert "@" not in box.replace(LINK, "")          # no email address


def test_the_link_appears_only_inside_the_box_in_this_section():
    rest = visitor_section().replace(callout(), "")
    assert LINK not in rest


# ---- PR #107 review fixes ----

def test_review_1_one_issue_can_ask_for_both():
    assert "You can ask for both in one issue." in visitor_section()
    assert 'titled "Access code request"' in visitor_section()


def test_review_2_the_request_gives_a_time_zone_and_no_idiom():
    box = callout()
    assert "which days are good for you, and your time zone" in box and "suit" not in box


def test_review_5_the_end_text_also_replaces_the_box():
    assert "replace the callout box and the paragraphs above" in visitor_section()


def test_review_6_the_box_keeps_its_shape():
    lines = callout().splitlines()
    assert lines[1].endswith("**")                      # the bold closes
    assert lines.count(">") >= 2                         # blank lines keep three paragraphs


def test_the_red_helper_mistake_is_logged():
    assert "PR #107" in (ROOT / "docs" / "BUILD_LOG_ROWS.md").read_text(encoding="utf-8")


def test_only_one_important_box_in_the_readme():
    # The disclaimer keeps its WARNING box, so the two boxes look different.
    assert README.count("> [!IMPORTANT]") == 1 and "> [!WARNING]" in README
    assert re.search(r"^> \[!WARNING\]", README, re.M).start() < README.index("> [!IMPORTANT]")
