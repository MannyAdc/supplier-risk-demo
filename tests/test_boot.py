"""Starting the demo on every boot of the AWS instance (M3 task T013).

Owner's choice (27 Nov 2026): the start files travel inside the API image. The template's user
data installs Docker, Compose and a systemd unit on the first boot. The unit runs
procrisk-start on every boot: it schedules the 4-hour stop first, pulls the image the owner chose, copies
deploy/ out of it, and runs boot.sh. boot.sh reads the two parameters, starts the database,
runs restore_db.sh, and recreates the API and Caddy.

Facts read on 27 Nov 2026 (sources in docs/DECISIONS.md, D37). The run tests replace aws,
docker and shutdown with stand-in scripts. They are skipped on Windows: a stray Windows
`shutdown -h` would hibernate the laptop. CI runs them on Linux.
"""
import os
import re
import shutil
import stat
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

from test_template import RESOURCES
from test_template import TEXT as TEMPLATE_TEXT

ROOT = Path(__file__).resolve().parent.parent
DEPLOY = ROOT / "deploy"
BOOT = DEPLOY / "boot.sh"
RESTORE = DEPLOY / "restore_db.sh"

INSTANCE = RESOURCES["Instance"]["Properties"]
USER_DATA = INSTANCE.get("UserData", {}).get("Fn::Base64", {}).get("Fn::Sub", "")
CLOUD = yaml.safe_load(USER_DATA) if USER_DATA else {}
FILES = {f["path"]: f for f in CLOUD.get("write_files", [])}

START = "/usr/local/bin/procrisk-start"
INSTALL = "/usr/local/bin/procrisk-install"
UNIT = "/etc/systemd/system/procrisk.service"
STOP_UNIT = "/etc/systemd/system/procrisk-stop.service"
STACK_ENV = "/etc/procrisk/stack.env"

# Docker Compose has no Amazon Linux 2023 package [read: AL2023.12 package list], so the first
# boot downloads one pinned release and checks it against the SHA-256 the release publishes
# (docker-compose-linux-aarch64.sha256, read 27 Nov 2026).
COMPOSE_URL = "https://github.com/docker/compose/releases/download/v5.8.0/docker-compose-linux-aarch64"
COMPOSE_SHA256 = "1a9c918b2fb49b9c87f0018c64b5abd0d30715155e98dc939779fbaee6c414d3"

on_linux_only = pytest.mark.skipif(sys.platform == "win32", reason="runs shell scripts with a stand-in shutdown; CI runs it on Linux")


# The user data in the template

def test_the_user_data_is_cloud_config_with_the_start_files():
    assert USER_DATA.startswith("#cloud-config\n")
    assert set(FILES) == {STACK_ENV, START, INSTALL, UNIT, STOP_UNIT}
    assert FILES[START]["permissions"] == "0755" and FILES[INSTALL]["permissions"] == "0755"


def test_only_stack_values_are_substituted_into_the_user_data():
    # Fn::Sub replaces every ${...}, so the scripts use $name only [read: Fn::Sub page].
    used = set(re.findall(r"\$\{([^}]*)\}", USER_DATA))
    assert used == {"AWS::Region", "AWS::AccountId", "ImageRepository", "DumpBucket", "DomainName"}
    env = dict(line.split("=", 1) for line in FILES[STACK_ENV]["content"].splitlines() if line)
    assert set(env) == {"AWS_REGION", "ECR_REGISTRY", "ECR_REPOSITORY", "DUMP_BUCKET", "DOMAIN"}


def test_the_first_boot_schedules_the_stop_and_enables_it_before_installing_anything():
    # PR #64 review: if the install fails, user data never runs again, so the stop unit must
    # already be enabled for every later boot.
    run = CLOUD["runcmd"]
    assert run == [["shutdown", "-h", "+240"], ["systemctl", "daemon-reload"],
                   ["systemctl", "enable", "procrisk-stop.service"], [INSTALL]]


def test_the_stop_unit_does_not_depend_on_docker():
    # PR #64 review. systemd.unit: with After= on a unit that fails, "this unit will not be
    # started" [read]. So the stop has no link to Docker or to the start unit.
    text = FILES[STOP_UNIT]["content"]
    lines = text.splitlines()
    for line in ("Type=oneshot", "ExecStart=/usr/sbin/shutdown -h +240", "WantedBy=multi-user.target"):
        assert line in lines, line
    assert "docker" not in text.lower() and "procrisk.service" not in text
    # The start unit no longer schedules the stop, so there is one schedule per boot.
    assert "shutdown" not in FILES[START]["content"]


def test_the_install_checks_the_compose_download_before_using_it():
    text = FILES[INSTALL]["content"]
    assert text.startswith("#!/bin/bash\nset -euo pipefail\n")
    assert "dnf install -y docker" in text
    assert COMPOSE_URL in text and COMPOSE_SHA256 in text
    # The checksum is checked before the file is moved to where Docker finds plugins.
    assert text.index("sha256sum -c") < text.index("/usr/local/lib/docker/cli-plugins/docker-compose")
    assert "systemctl enable docker procrisk.service" in text
    assert "systemctl start --no-block procrisk.service" in text


def test_the_unit_runs_the_start_on_every_boot_after_docker_and_the_network():
    lines = FILES[UNIT]["content"].splitlines()
    for line in ("Type=oneshot", "Wants=network-online.target", "Requires=docker.service",
                 "After=network-online.target docker.service", f"ExecStart={START}",
                 "WantedBy=multi-user.target",
                 # $HOME is "only set for the units that have User= set" [read: systemd.exec],
                 # and docker login writes under it (PR #64 review).
                 "Environment=HOME=/root"):
        assert line in lines, line


def test_the_start_stops_on_errors_and_removes_its_copy_container():
    text = FILES[START]["content"]
    assert text.startswith("#!/bin/bash\n")
    body = [l for l in text.splitlines() if l.strip() and not l.lstrip().startswith("#")]
    assert body[0] == "set -euo pipefail"
    # A failed docker cp still removes the container (PR #64 review).
    assert """trap 'docker rm "$cid" >/dev/null 2>&1 || true' EXIT""" in text


def test_a_user_data_change_is_documented_as_needing_a_new_instance():
    # "The new user data is visible on your instance after you start it; however, user data
    # scripts are not run" [read: EC2 user guide]. PR #64 review.
    decisions = (ROOT / "docs" / "DECISIONS.md").read_text(encoding="utf-8")
    d37 = decisions[decisions.index("## D37."):]
    assert "user data scripts are not run" in d37
    assert "Changing the user data later restarts the instance" not in TEMPLATE_TEXT
    tasks = (ROOT / "specs" / "002-aws-deploy" / "tasks.md").read_text(encoding="utf-8")
    t014 = next(line for line in tasks.splitlines() if line.startswith(("- [ ] T014", "- [x] T014")))
    assert "new instance" in t014


def test_the_start_runs_only_the_image_tag_the_owner_chose():
    # Security review 2, finding 1: the newest push to main is not trusted on its own. The start
    # reads the commit the owner chose and accepts only a full 40-character commit hash, the tag
    # the push job writes (`github.sha`).
    text = FILES[START]["content"]
    assert "aws ssm get-parameter --region \"$AWS_REGION\" --name /proc-risk-assess/image-tag" in text
    assert '|| tag=""' not in text and "grep -q ParameterNotFound" in text   # PR #71 review
    assert "imagePushedAt" not in text and "describe-images" not in text
    assert '[[ "$tag" =~ ^[0-9a-f]{40}$ ]]' in text


def test_the_api_image_carries_the_deploy_files():
    dockerfile = (ROOT / "Dockerfile").read_text(encoding="utf-8")
    assert "COPY --chmod=0755 deploy/boot.sh deploy/restore_db.sh deploy/" in dockerfile
    assert "COPY deploy/compose.aws.yml deploy/Caddyfile deploy/" in dockerfile
    assert "deploy/template.yaml" not in dockerfile


# Trying the start again (29 Nov 2026, docs/DECISIONS.md D48). At the second switch-on, the
# start ran 2 seconds after boot and docker login failed: "dial udp 172.31.0.2:53: connect:
# network is unreachable" [tested by the owner: journalctl]. network-online.target did not
# mean the network was usable. systemd: "For Type=oneshot, Restart=always and Restart=on-success
# are not allowed", so on-failure is allowed, and StartLimitIntervalSec= and StartLimitBurst=
# are [Unit] options [read: systemd.service and systemd.unit man pages, 29 Nov 2026].

RETRY_UNIT = ("StartLimitIntervalSec=14400", "StartLimitBurst=12")
RETRY_SERVICE = ("Restart=on-failure", "RestartSec=10s")
DROP_IN = "/etc/systemd/system/procrisk.service.d/retry.conf"


def unit_sections(text):
    sections, name = {}, None
    for line in text.splitlines():
        if line.startswith("[") and line.endswith("]"):
            name = line[1:-1]
            sections[name] = []
        elif name and line.strip():
            sections[name].append(line.strip())
    return sections


def test_the_start_unit_tries_again_at_most_12_starts_per_boot():
    sections = unit_sections(FILES[UNIT]["content"])
    for line in RETRY_UNIT:
        assert line in sections["Unit"], line
    for line in RETRY_SERVICE:
        assert line in sections["Service"], line
    # PR #85 review, findings 1 and 2: the start limit window resets once the interval has
    # passed [read: systemd.unit], so a window shorter than the instance's life lets slow
    # failures retry until the 4-hour stop. The window must cover the whole boot.
    values = dict(line.split("=", 1) for line in sections["Unit"] if "=" in line and not line.startswith("#"))
    stop_minutes = int(re.search(r"shutdown -h \+(\d+)", FILES[STOP_UNIT]["content"]).group(1))
    assert int(values["StartLimitIntervalSec"]) >= stop_minutes * 60
    assert int(values["StartLimitBurst"]) == 12
    comment = FILES[UNIT]["content"]
    assert "at most 12 starts" in comment and "12 times" not in comment   # finding 5


def test_the_owner_steps_add_the_same_retry_to_the_running_instance():
    # The running instance read its user data once, so it needs a drop-in file (D48).
    steps = (DEPLOY / "OWNER_STEPS.md").read_text(encoding="utf-8")
    assert DROP_IN in steps
    printf = next(line for line in steps.splitlines() if "| sudo tee " + DROP_IN in line)
    for line in (*RETRY_UNIT, *RETRY_SERVICE):
        assert line + "\\n" in printf, line
    assert printf.index("[Unit]") < printf.index("StartLimitBurst") < printf.index("[Service]") < printf.index("Restart=")
    assert "sudo systemctl daemon-reload" in steps
    # PR #85 review, finding 3: the check shows whether systemd accepted the unit, and the
    # test start records whether a retry happened.
    show = "systemctl show procrisk.service -p LoadState -p Restart -p RestartUSec -p StartLimitBurst -p StartLimitIntervalUSec -p NRestarts"
    assert show in steps and "LoadState=loaded" in steps
    numbered = {int(l.split(".", 1)[0]): l for l in steps.splitlines() if re.match(r"^\d+\. ", l)}
    # The last step of the retry section itself: a later section (D136) has its own steps.
    retry = steps.split("## Once: add the start retry", 1)[1].split("\n## ", 1)[0]
    last = max(int(l.split(".", 1)[0]) for l in retry.splitlines() if re.match(r"^\d+\. ", l))
    assert "NRestarts" in numbered[last]
    # Finding 7: right after the reload, a step restarts the start if the page is down.
    reload_step = next(n for n, l in numbered.items() if "sudo systemctl daemon-reload" in l)
    assert "sudo systemctl restart procrisk.service" in numbered[reload_step + 1]
    # The fallback if the page is still down, and the reset after the limit is hit.
    assert "sudo systemctl restart procrisk.service" in steps
    assert "sudo systemctl reset-failed procrisk.service" in steps
    assert '"Start request repeated too quickly"' in steps   # finding 6


def test_the_retry_is_recorded():
    decisions = (ROOT / "docs" / "DECISIONS.md").read_text(encoding="utf-8")
    d48 = decisions[decisions.index("## D48."):]
    for needle in ("network is unreachable", "25.0.18", "25.0.5", "GHSA-mq39-4gv4-mvpx", DROP_IN,
                   "StartLimitIntervalSec=14400", "at most 12 starts"):
        assert needle in d48, needle
    assert "12 times" not in d48 and "StartLimitIntervalSec=600" not in d48   # findings 1 and 5
    # Findings 4 and 8: the row's time comes from git, and the check reads that one row.
    build_log = (ROOT / "docs" / "BUILD_LOG_ROWS.md").read_text(encoding="utf-8")
    row = next(l for l in build_log.splitlines() if l.startswith("| 29 Nov") and "network-online.target" in l)
    assert row.startswith("| 29 Nov, 12:50 (`git log`, commit 3ab4683")
    assert "12 times" not in row
    agents = (ROOT / "AGENTS.md").read_text(encoding="utf-8")
    assert 'about 49.5 hours for the start-up retry fix ("Approve 2 hours", 29 Nov 2026)' in agents
    tasks = (ROOT / "specs" / "002-aws-deploy" / "tasks.md").read_text(encoding="utf-8")
    # 30 Nov 2026 (D54): the owner added the drop-in and tested a stop and start, so T024 is done.
    assert any(line.startswith("- [x] T024") and "D48" in line and "D54" in line for line in tasks.splitlines())
    assert "about 49.5 hours" in tasks


def test_the_start_retry_was_checked_on_the_server():
    # D54: OWNER_STEPS steps 42 to 48 on 30 Nov 2026 [tested by the owner, output pasted in chat].
    decisions = (ROOT / "docs" / "DECISIONS.md").read_text(encoding="utf-8")
    start = decisions.index("## D54.")
    nxt = decisions.find("\n## D", start + 1)
    d54 = decisions[start:nxt if nxt != -1 else len(decisions)]   # PR #100 review, finding 9
    for needle in ("LoadState=loaded", "Restart=on-failure", "RestartUSec=10s", "StartLimitBurst=12",
                   "StartLimitIntervalUSec=4h", "NRestarts=0", "657cc8f", "1914a63"):
        assert needle in d54, needle
    steps = (ROOT / "deploy" / "OWNER_STEPS.md").read_text(encoding="utf-8")
    assert "## Once: add the start retry to the running server (D48, done 30 Nov 2026, D54)" in steps
    # PR #100 review: claim only what was seen.
    heading = d54.splitlines()[0]
    assert "accepted on the server" in heading and "works on the server" not in heading     # finding 1
    limits = d54[d54.index("**Limits"):]
    assert "step 29" in limits and "searches" in limits                                       # finding 2
    assert "retry" in limits and "not seen" in limits                                         # finding 9
    assert "4 page files and their tests" in d54 or "four page files and one test file" in d54  # finding 3
    assert "M4 SC-006 is judged met by the owner on one phone, not measured" in d54          # finding 4
    assert "48.25" in d54 and "M3" in d54                                                     # finding 5
    assert "authored by the owner's noreply address" in d54                                   # finding 7
    assert "536,986" in d54 and "line ending" in d54                                          # finding 8
    for tag in ("[tested by the owner, seen in the console]", "[the owner's words in chat]"):
        assert tag in d54, tag                                                                # finding 6
    tasks = (ROOT / "specs" / "002-aws-deploy" / "tasks.md").read_text(encoding="utf-8")
    # T020 stayed open until the cost reading, and closed on 30 Nov 2026 (D57).
    assert any(line.startswith("- [x] T020") and "D57" in line for line in tasks.splitlines())   # finding 9
    build_log = (ROOT / "docs" / "BUILD_LOG_ROWS.md").read_text(encoding="utf-8")
    assert any(l.startswith("| 30 Nov") and "step 29" in l and "searches" in l for l in build_log.splitlines())


# The scripts in deploy/

def script_lines(path):
    return [l for l in path.read_text(encoding="utf-8").splitlines() if l.strip() and not l.lstrip().startswith("#")]


@pytest.mark.parametrize("path", [BOOT, RESTORE], ids=["boot", "restore"])
def test_the_scripts_stop_on_errors_and_never_print_secrets(path):
    text = path.read_text(encoding="utf-8")
    assert text.startswith("#!/bin/bash\n")
    assert script_lines(path)[0] == "set -euo pipefail"
    assert "set -x" not in text and "xtrace" not in text
    for line in text.splitlines():
        if re.search(r"\b(echo|printf)\b", line):
            assert "ACCESS_CODE" not in line and "POSTGRES_PASSWORD" not in line, line
    assert "> " not in text.replace("2>&1", "").replace(">&2", "")   # writes no file


def test_period_start_uses_the_format_the_api_accepts():
    assert "PERIOD_START=$(date -u +%Y-%m-%dT%H:%M:%S+00:00)" in BOOT.read_text(encoding="utf-8")


def test_restore_is_all_or_nothing_and_only_once():
    text = RESTORE.read_text(encoding="utf-8")
    # -1: "either all the commands complete successfully, or no changes are applied" [read:
    # pg_restore]. So a restored chunks table means a complete restore.
    # --no-privileges: a GRANT to a role missing on AWS would roll back the whole restore
    # (PR #64 review). The flag exists in the pinned image [tested: pg_restore --help].
    assert "pg_restore -U filings -d filings --no-owner --no-privileges --single-transaction" in text
    # Run by hand, Compose still needs every value boot.sh sets (PR #64 review).
    assert "needs every value that boot.sh sets" in text
    assert "to_regclass('public.chunks')" in text
    assert 's3://$DUMP_BUCKET/filings.dump' in text


# Running the scripts with stand-in commands

def stubs(tmp_path, aws_out=None, psql_out="f", aws_fail="", aws_err=""):
    """Writes aws, docker and shutdown stand-ins that log each call to calls.log. A call that
    matches `aws_fail` prints `aws_err` to stderr and fails."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    log = tmp_path / "calls.log"
    aws_out = aws_out or {}
    cases = "\n".join(f'  *"{key}"*) printf "%s\\n" \'{value}\' ;;' for key, value in aws_out.items())
    scripts = {
        "shutdown": 'echo "shutdown $*" >> "$CALLS"\n',
        "aws": f'echo "aws $*" >> "$CALLS"\n'
               f'case "$*" in *"{aws_fail or "NEVER"}"*) echo \'{aws_err}\' >&2; exit 254 ;; esac\n'
               f'case "$*" in\n{cases}\n  *) ;;\nesac\n',
        "docker": 'echo "docker $*" >> "$CALLS"\n'
                  'case "$*" in\n'
                  '  "create "*) echo cid123 ;;\n'
                  f'  *psql*) echo "{psql_out}" ;;\n'
                  '  *"cp cid123:/app/deploy/."*) dest="${@: -1}"; mkdir -p "$dest";'
                  ' printf \'#!/bin/bash\\necho "boot.sh API_IMAGE=$API_IMAGE DOMAIN=$DOMAIN" >> "$CALLS"\\n\' > "$dest/boot.sh" ;;\n'
                  '  *) cat > /dev/null 2>&1 || true ;;\n'
                  'esac\n',
    }
    for name, body in scripts.items():
        p = bin_dir / name
        p.write_text("#!/bin/bash\n" + body, encoding="utf-8", newline="\n")
        p.chmod(p.stat().st_mode | stat.S_IEXEC)
    env = {**os.environ, "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}", "CALLS": str(log)}
    return env, log


def run(args, env, cwd=None):
    return subprocess.run(["bash", *args], env=env, cwd=cwd, capture_output=True, text=True, timeout=60)


def write_start(tmp_path):
    start = tmp_path / "procrisk-start"
    start.write_text(FILES[START]["content"], encoding="utf-8", newline="\n")
    stack = tmp_path / "stack.env"
    stack.write_text("AWS_REGION=ap-southeast-2\nECR_REGISTRY=111.dkr.ecr.example\nECR_REPOSITORY=repo\n"
                     "DUMP_BUCKET=bucket\nDOMAIN=demo.example\n", encoding="utf-8", newline="\n")
    return start, stack


SHA = "0123456789abcdef0123456789abcdef01234567"


@on_linux_only
def test_with_no_image_tag_chosen_the_start_logs_it_and_exits_cleanly(tmp_path):
    # Before the owner sets the parameter, get-parameter fails with ParameterNotFound.
    env, log = stubs(tmp_path, aws_fail="image-tag",
                     aws_err="An error occurred (ParameterNotFound) when calling the GetParameter operation")
    start, stack = write_start(tmp_path)
    out = run([str(start), str(stack), str(tmp_path / "deploy")], env)
    assert out.returncode == 0, out.stderr
    calls = log.read_text().splitlines()
    assert not any(c.startswith(("docker pull", "shutdown")) for c in calls)   # the stop unit stops
    assert "no image tag chosen" in out.stdout + out.stderr


@on_linux_only
def test_any_other_read_error_is_reported_and_starts_nothing(tmp_path):
    # PR #71 and #72 reviews: access denied (for example on a replaced instance before the
    # Elastic IP moves), throttling or no network must not look like "no tag chosen".
    env, log = stubs(tmp_path, aws_fail="image-tag",
                     aws_err="An error occurred (AccessDeniedException) when calling the GetParameter operation")
    start, stack = write_start(tmp_path)
    out = run([str(start), str(stack), str(tmp_path / "deploy")], env)
    assert out.returncode != 0
    assert not any(c.startswith("docker pull") for c in log.read_text().splitlines())
    assert "AccessDeniedException" in out.stderr and "could not read the image tag" in out.stderr
    assert "no image tag chosen" not in out.stdout + out.stderr


@on_linux_only
def test_a_tag_that_is_not_a_commit_hash_is_refused(tmp_path):
    env, log = stubs(tmp_path, aws_out={"image-tag": "latest"})
    start, stack = write_start(tmp_path)
    out = run([str(start), str(stack), str(tmp_path / "deploy")], env)
    assert out.returncode != 0
    calls = log.read_text().splitlines()
    assert not any(c.startswith("docker pull") for c in calls)
    assert not any("get-login-password" in c for c in calls)   # the check comes before the login
    assert "not a commit hash" in out.stdout + out.stderr and "type String" in out.stdout + out.stderr


@on_linux_only
def test_with_a_chosen_tag_the_start_pulls_it_and_runs_its_boot_sh(tmp_path):
    env, log = stubs(tmp_path, aws_out={"image-tag": SHA, "get-login-password": "token"})
    start, stack = write_start(tmp_path)
    out = run([str(start), str(stack), str(tmp_path / "deploy")], env)
    assert out.returncode == 0, out.stderr
    calls = log.read_text().splitlines()
    image = f"111.dkr.ecr.example/repo:{SHA}"
    order = [f"docker pull {image}", f"docker create {image}", "docker rm cid123",
             f"boot.sh API_IMAGE={image} DOMAIN=demo.example"]
    positions = [next(i for i, c in enumerate(calls) if c.startswith(o)) for o in order]
    assert positions == sorted(positions)


def write_deploy(tmp_path):
    deploy = tmp_path / "deploy"
    deploy.mkdir()
    for path in (BOOT, RESTORE, DEPLOY / "compose.aws.yml"):
        shutil.copy(path, deploy / path.name)
    shutil.copy(ROOT / "db" / "schema.sql", deploy / "schema.sql")   # the image's deploy/ has it
    return deploy


SCHEMA_CALL = "docker compose -f compose.aws.yml exec -T db psql -X -q -v ON_ERROR_STOP=1 -U filings -d filings"


def test_boot_applies_the_schema_only_after_a_good_restore():
    # Security review 2, finding 6: a table added to db/schema.sql later must reach a server
    # that already has data. Every statement is IF NOT EXISTS. Only after a good restore: an
    # empty chunks table would make restore_db.sh skip every later restore.
    text = BOOT.read_text(encoding="utf-8")
    assert "if ./restore_db.sh; then" in text
    block = text[text.index("if ./restore_db.sh; then"):text.index("\nfi", text.index("if ./restore_db.sh; then"))]
    assert "-U filings -d filings < schema.sql" in block.split("else")[0]
    # PR #74 review: a failed apply is recorded as a limit for the README (T022).
    tasks = (ROOT / "specs" / "002-aws-deploy" / "tasks.md").read_text(encoding="utf-8")
    assert "applying schema.sql fails" in tasks and "spend_log lives in the database volume" in tasks
    dockerfile = (ROOT / "Dockerfile").read_text(encoding="utf-8")
    assert "COPY db/schema.sql deploy/" in dockerfile
    # PR #74 review: an allow-list per statement, so an ALTER, DROP, INSERT or a CREATE without
    # IF NOT EXISTS (any case, any spacing) fails the test before it can fail every boot.
    schema = (ROOT / "db" / "schema.sql").read_text(encoding="utf-8")
    body = re.sub(r"--[^\n]*", "", schema)
    statements = [s.strip() for s in body.split(";") if s.strip()]
    assert statements
    allowed = re.compile(r"(?is)^CREATE\s+(EXTENSION|TABLE|(UNIQUE\s+)?INDEX)\s+IF\s+NOT\s+EXISTS\b")
    for statement in statements:
        assert allowed.match(statement), statement[:60]
    # The header says the file is applied on the live server, and how to add a column.
    assert "boot.sh" in schema and "ADD COLUMN IF NOT EXISTS" in schema
    assert "psql -X -q -v ON_ERROR_STOP=1" in text


BOOT_ENV = {"API_IMAGE": "111.dkr.ecr.example/repo:abc123", "AWS_REGION": "ap-southeast-2",
            "DOMAIN": "demo.example", "DUMP_BUCKET": "bucket"}
SECRETS = {"access-code": "code-not-to-print", "db-password": "password-not-to-print"}


@on_linux_only
def test_boot_reads_the_parameters_restores_and_recreates_the_api(tmp_path):
    env, log = stubs(tmp_path, aws_out=SECRETS)
    deploy = write_deploy(tmp_path)
    out = run([str(deploy / "boot.sh")], {**env, **BOOT_ENV})
    assert out.returncode == 0, out.stderr
    for secret in SECRETS.values():
        assert secret not in out.stdout + out.stderr
    calls = log.read_text().splitlines()
    order = ["aws ssm get-parameter --region ap-southeast-2 --name /proc-risk-assess/access-code --with-decryption",
             "docker compose -f compose.aws.yml up -d --wait db",
             "docker compose -f compose.aws.yml exec -T db psql",
             "docker compose -f compose.aws.yml exec -T db pg_restore",
             SCHEMA_CALL,
             "docker compose -f compose.aws.yml up -d --force-recreate --no-deps api caddy"]
    positions = [next(i for i, c in enumerate(calls) if c.startswith(o)) for o in order]
    assert positions == sorted(positions)


@on_linux_only
def test_a_failed_restore_still_starts_the_api(tmp_path):
    # The API then answers "starting", which the owner sees, instead of nothing at all.
    env, log = stubs(tmp_path, aws_out=SECRETS, aws_fail="s3 cp")
    deploy = write_deploy(tmp_path)
    out = run([str(deploy / "boot.sh")], {**env, **BOOT_ENV})
    assert out.returncode == 0, out.stderr
    assert "restore failed" in out.stderr
    assert "docker compose -f compose.aws.yml up -d --force-recreate --no-deps api caddy" in log.read_text()
    assert SCHEMA_CALL not in log.read_text()   # no empty tables after a failed restore


@on_linux_only
def test_restore_is_skipped_when_the_data_is_there(tmp_path):
    env, log = stubs(tmp_path, psql_out="t")
    deploy = write_deploy(tmp_path)
    out = run([str(deploy / "restore_db.sh")], {**env, **BOOT_ENV})
    assert out.returncode == 0, out.stderr
    calls = log.read_text()
    assert "s3 cp" not in calls and "pg_restore" not in calls


@on_linux_only
def test_the_written_period_start_passes_the_api_check(tmp_path, monkeypatch):
    value = run(["-c", "date -u +%Y-%m-%dT%H:%M:%S+00:00"], dict(os.environ)).stdout.strip()
    from procrisk import spend
    monkeypatch.setenv("PERIOD_START", value)
    spend.require_period_start(True)   # raises on a bad or future value
