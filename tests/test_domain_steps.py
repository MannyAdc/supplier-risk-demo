"""The owner's domain guide, deploy/DOMAIN_STEPS.md (M3 task T018), and the T016 decision record.

T016 found that AWS credits cannot pay for a Route 53 domain, and that the Free plan says "No
charges incur during usage" [read, 27 Nov 2026]. So the owner buys the domain at Porkbun, outside
AWS, and keeps DNS in a Route 53 hosted zone made once by hand (owner's choice, 27 Nov 2026,
docs/DECISIONS.md D39). The guide follows the same form as the other owner guides.
"""
import re
from pathlib import Path

from test_owner_docs import ordered, read, step_text, step_with, steps

ROOT = Path(__file__).resolve().parent.parent
NAME = "DOMAIN_STEPS.md"
DECISIONS = (ROOT / "docs" / "DECISIONS.md").read_text(encoding="utf-8")
RESEARCH = (ROOT / "specs" / "002-aws-deploy" / "research.md").read_text(encoding="utf-8")
PRICE_GATE = (ROOT / "specs" / "002-aws-deploy" / "price-gate.md").read_text(encoding="utf-8")


def test_the_guide_has_numbered_one_line_steps_and_marks_unchecked_names():
    lines = steps(NAME)
    assert len(lines) >= 8
    assert [int(l.split(".", 1)[0]) for l in lines] == list(range(1, len(lines) + 1))
    for line in lines:
        assert len(line) <= 400, line[:60]
        # Each quoted button name carries its own source right after it (PR #67 review).
        for match in re.finditer(r'\*\*"[^"]+"\*\*', line):
            after = line[match.end():].lstrip()
            assert after.startswith(("(from memory)", "[read")), match.group(0)


def test_the_guide_has_no_email_address_or_banned_word():
    text = read(NAME)
    assert not re.search(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", text)
    for word in ("production", "scalable", "—"):
        assert word not in text.lower(), word


def test_the_zone_comes_first_then_the_name_servers_then_the_wait_and_the_check():
    assert ordered(NAME, "two-factor", "Create hosted zone", "Hosted zone details",
                   '"Save Nameservers"', "48 hours", "Resolve-DnsName")


def test_the_elastic_ip_is_checked_and_released_before_the_domain_is_paid():
    # PR #67 review: no official page says whether a classic Free plan account may allocate an
    # Elastic IP. The owner checks it before paying for a domain the setup might not use.
    assert ordered(NAME, "Allocate Elastic IP address", "Release Elastic IP addresses", "USD 11.81")
    check = step_text(NAME, step_with(NAME, "Allocate Elastic IP address"))
    assert "upgrade" in check and "stop" in check.lower()


def test_the_account_and_the_domain_are_hardened():
    text = read(NAME)
    for needle in ("backup codes", "lock icon", "privacy"):
        assert needle in text, needle


def test_the_guide_ends_with_the_steps_before_the_free_plan_ends():
    # PR #67 review: when the account closes, the zone goes, but Porkbun still names its name
    # servers, so the domain could be taken over, and auto renew would charge again.
    last = steps(NAME)[-1]
    for needle in ("Free plan ends", "TEARDOWN.md", "name servers", "auto renew", "taken over"):
        assert needle in last, needle
    r13 = RESEARCH[RESEARCH.index("## R13."):RESEARCH.index("## R14.")]
    for needle in ("Porkbun", "name servers", "auto renew", "taken over"):
        assert needle in r13, needle


def test_restore_names_the_right_range_of_domain_steps():
    restore = read("RESTORE.md")
    first, last = map(int, re.search(r"DOMAIN_STEPS\.md steps (\d+) to (\d+)", restore).groups())
    assert "Create hosted zone" in step_text(NAME, first)
    assert "Send Claude" in step_text(NAME, last)
    step = step_text("RESTORE.md", step_with("RESTORE.md", "In a new account, the domain"))
    assert "old account" in step and "delete" in step.lower()   # the old zone, once the new one works


def test_the_guide_names_the_price_the_payment_and_the_renewal():
    text = read(NAME)
    for needle in ("Porkbun", "USD 11.81", "GST", "privacy", "PayPal", "auto renew", "D39"):
        assert needle.lower() in text.lower(), needle
    zone = step_text(NAME, step_with(NAME, "Create hosted zone"))
    assert "Public" in zone and "USD 0.50" in zone
    # The pricing page gives the price. That credits pay it is an inference (PR #67 review).
    assert "paid from credits [inference" in zone
    # D45: the .com page's "year after year" is not a fixed renewal price. The agreement and help
    # article 201 say the price can rise [read, 27 Nov 2026], so the guide says so before payment.
    renewal = step_with(NAME, "may be higher or lower")
    assert renewal is not None and renewal < step_with(NAME, "Pay by card")
    line = step_text(NAME, renewal)
    for needle in ("about 7% every year", "non-refundable", "one year"):
        assert needle in line, needle
    assert "premium" in step_text(NAME, step_with(NAME, "USD 11.81")).lower()
    assert "year after year" not in text   # the page's wording, without the caveat, misled once


def test_the_demo_runs_on_a_subdomain_of_the_one_domain_bought():
    # Owner's choice (27 Nov 2026, D45): buy one domain and run the demo on a subdomain of it.
    first = steps(NAME)[0]
    assert "subdomain" in first and "only the domain" in first
    assert "yourdomain.com" in first   # a placeholder: the real name stays out until it is bought
    zone = step_text(NAME, step_with(NAME, "Create hosted zone"))
    assert "not the subdomain" in zone
    send = step_text(NAME, step_with(NAME, "Send Claude"))
    assert "DomainName (the subdomain)" in send and "HostedZoneId" in send
    owner = step_text("OWNER_STEPS.md", step_with("OWNER_STEPS.md", "DomainName ="))
    assert "DomainName = the demo's subdomain" in owner
    # PR #77 review: OWNER_STEPS names the DOMAIN_STEPS step that sends both values.
    pointed = int(re.search(r"DOMAIN_STEPS\.md step (\d+)", owner).group(1))
    assert "Send Claude" in step_text(NAME, pointed)
    template = (ROOT / "deploy" / "template.yaml").read_text(encoding="utf-8")
    domain = template[template.index("  DomainName:"):template.index("  HostedZoneId:")]
    assert "subdomain" in domain


def test_auto_renew_is_the_owners_choice_with_its_notices():
    line = step_text(NAME, step_with(NAME, "Auto renew is on by default"))
    for needle in ("your choice", "1 month and 1 week", "final"):
        assert needle in line, needle
    assert "TEARDOWN.md turns it off" not in line
    # PR #77 review: the notices are in the agreement's renewal notification policy [read]. No
    # page says that letting the domain end is free [not found], so the guide must not say it.
    assert "renewal notification policy" in line
    assert "costs nothing" not in line and "[not found]" in line


def test_the_domain_says_it_sends_no_email_before_it_is_delegated():
    # D45: SPF "-all" (RFC 7208), DMARC p=reject also covering subdomains (RFC 9989), and a null
    # MX (RFC 7505), made in the zone before Porkbun points the domain at it.
    assert ordered(NAME, "Hosted zone details", "v=spf1 -all", "_dmarc", "`0 .`", '"Save Nameservers"')
    assert '`"v=spf1 -all"`' in read(NAME) and '`"v=DMARC1; p=reject"`' in read(NAME)
    mx = step_text(NAME, step_with(NAME, "`0 .`"))
    assert "Settled in D46" in mx and "tell Claude" in mx   # T023 audit: accepted at T018
    # PR #77 review: the Route 53 button names say which page they were read on.
    assert "resource-record-sets-creating" in step_text(NAME, step_with(NAME, "v=spf1 -all"))


def test_other_projects_on_the_domain_keep_the_zone_and_auto_renew():
    last = steps(NAME)[-1]
    assert "another project" in last and "the check" in last
    choice = step_text("TEARDOWN.md", step_with("TEARDOWN.md", "Choose first whether to keep"))
    assert "another project" in choice and "D45" in choice
    # PR #77 review, finding 1: if the account is closing, the zone goes with it, so a kept zone
    # would leave the domain naming deleted name servers.
    assert "account stays open" in choice and "ask Claude first" in choice
    for needle in ('"Use Our Default Nameservers"', "auto-renew"):
        line = step_text("TEARDOWN.md", step_with("TEARDOWN.md", needle))
        assert line.split(". ", 1)[1].startswith("Only if no other project uses the domain"), needle
    # Finding 2: the zone now holds the three no-email records too, so "only NS and SOA" is wrong.
    zone = step_text("TEARDOWN.md", step_with("TEARDOWN.md", "Hosted zones"))
    assert "no-email records" in zone and "DOMAIN_STEPS.md steps 14 to 16" in zone
    assert "v=spf1 -all" in step_text(NAME, 14) and "`0 .`" in step_text(NAME, 16)
    # Finding 3: once the name servers are Porkbun's again, the no-email records no longer apply.
    check = step_text("TEARDOWN.md", step_with("TEARDOWN.md", "Resolve-DnsName"))
    assert "no-email records" in check


def test_the_t018_results_are_recorded_and_settle_the_open_points():
    # T018, done by the owner on 28 Nov 2026: the Elastic IP check, the purchase, the zone, the
    # records, the name servers and the credit. Each result settles a point left open before.
    d46 = DECISIONS[DECISIONS.index("## D46."):]
    for needle in ("yatabuild.com", "riskfilings-analysis-demo.yatabuild.com", "Elastic IP",
                   "[tested", "`0 .`", "115.65", "15 Apr 2027", "Resolve-DnsName", "awsdns",
                   "Secrets Manager"):
        assert needle in d46, needle
    d39 = DECISIONS[DECISIONS.index("## D39."):DECISIONS.index("## D40.")]
    assert d39.count("settled in D46") == 2   # the Elastic IP and the credit left
    d45 = DECISIONS[DECISIONS.index("## D45."):DECISIONS.index("## D46.")]
    assert "settled in D46" in d45   # the null MX
    block = RESEARCH[RESEARCH.index("## Open questions before stage 2"):]
    for number in (5, 6):   # the Elastic IP and the credit left (PR #79 review, finding 1)
        item = re.search(rf"^{number}\. (.*)$", block, re.M).group(1)
        assert item.startswith("Settled (T018") and "D46" in item, number
    assert "Before that, it was settled" not in block   # finding 5
    # PR #79 review, findings 2 and 3: what the owner saw on screen has one tag, and the end
    # date names the screenshot it was read from.
    tag = "[tested by the owner, seen in a screenshot"
    assert d46.count(tag) >= 4
    assert "[read: the owner's screenshots]" not in d46 and "[tested: the owner's console]" not in d46
    assert "(Apr 15, 2027)" in d46
    # Finding 6: the price was read again before the purchase.
    assert DECISIONS.count("Claude reads them again just before the purchase (done in D46)") == 2
    tasks = (ROOT / "specs" / "002-aws-deploy" / "tasks.md").read_text(encoding="utf-8")
    t018 = next(l for l in tasks.splitlines() if re.match(r"- \[[ x]\] T018 ", l))
    assert t018.startswith("- [x] T018") and "Done 28 Nov 2026 (docs/DECISIONS.md D46)" in t018


def test_the_renewal_correction_is_recorded_and_pointed_to():
    d45 = DECISIONS[DECISIONS.index("## D45."):]
    for needle in ("subdomain", "may be higher or lower", "about 7% every year", "12.64",
                   "spoof", "another project", "RFC 7208", "RFC 9989", "RFC 7505", "[read",
                   "[inference]"):
        assert needle in d45, needle
    limits = d45[d45.index("**Limits:**"):]
    # PR #77 review, findings 3 and 6: the gaps the records leave are stated.
    assert "not the subdomain" in limits and "Porkbun's own name servers" in limits
    assert "costs nothing" not in d45   # not found on any Porkbun page (PR #77 review)
    assert "obsoletes RFCs 7489 and 9091" in d45   # RFC 9989, read again for the review
    d39 = DECISIONS[DECISIONS.index("## D39."):DECISIONS.index("## D40.")]
    assert "corrected in D45" in d39
    registrars = PRICE_GATE[PRICE_GATE.index("**Registrars compared**"):]
    assert "corrected in D45" in registrars.splitlines()[1]
    log = (ROOT / "docs" / "BUILD_LOG_ROWS.md").read_text(encoding="utf-8")
    assert "year after year" in log and "(D45" in log


def test_the_guide_feeds_the_deploy_steps():
    text = read(NAME)
    assert "HostedZoneId" in text and "DomainName" in text and "OWNER_STEPS.md" in text


def test_the_decision_is_recorded_with_its_reasons_and_sources():
    d39 = DECISIONS[DECISIONS.index("## D39."):]
    for needle in ("Porkbun", "Route 53", "Cloudflare", "Namecheap", "FilterExpression",
                   "CostTypes", "not both", "Registrar-Global", "USD 11.81", "credits",
                   "infrastructure as code", "[read", "[inference]"):
        assert needle in d39, needle


def test_every_open_question_is_settled_or_says_who_settles_it():
    block = RESEARCH[RESEARCH.index("## Open questions before stage 2"):]
    items = re.findall(r"^\d+\. (.*)$", block, re.M)
    assert len(items) >= 10
    for item in items:
        assert item.startswith(("Settled", "Still open")), item[:60]


def test_the_price_gate_records_the_t016_reads():
    t016 = PRICE_GATE[PRICE_GATE.index("## 17."):]
    for needle in ("Porkbun", "11.81", "Cloudflare", "Let's Encrypt", "184 days", "Always Free"):
        assert needle in t016, needle
    assert "Still not read: whether the Free plan allows Route 53 domain registration" not in PRICE_GATE
