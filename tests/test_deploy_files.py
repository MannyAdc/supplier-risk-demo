"""The deploy files for the AWS instance (M3 task T012): deploy/compose.aws.yml and deploy/Caddyfile.

Facts read on 27 Nov 2026 (sources in docs/DECISIONS.md, D36): Caddy's automatic HTTPS, Caddyfile
and reverse_proxy pages, the caddy page on Docker Hub, Docker's restart policy and Compose
depends_on pages, and uvicorn's settings page. boot.sh (T013) sets the variables these files use.
"""
import re
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
COMPOSE_PATH = ROOT / "deploy" / "compose.aws.yml"
CADDY_PATH = ROOT / "deploy" / "Caddyfile"
COMPOSE_TEXT = COMPOSE_PATH.read_text(encoding="utf-8") if COMPOSE_PATH.exists() else ""
CADDY_TEXT = CADDY_PATH.read_text(encoding="utf-8") if CADDY_PATH.exists() else ""
COMPOSE = yaml.safe_load(COMPOSE_TEXT) if COMPOSE_TEXT else {}
SERVICES = COMPOSE.get("services", {})

# Image indexes read from Docker Hub's tags API on 27 Nov 2026. Both include linux/arm64.
CADDY_IMAGE = "caddy:2.11.9@sha256:4851e54a46b206517c574821bb5cc67f170d2156041e9fbc4c9193b45e84a75b"
DB_IMAGE = "pgvector/pgvector:pg18@sha256:38681dc6eaf55308e2a4c6de392d131652dcfac70e1263e35cd9b5ea3fe39782"


def caddy_lines():
    """The Caddyfile without comments and blank lines."""
    out = []
    for line in CADDY_TEXT.splitlines():
        line = line.split("#", 1)[0].strip()
        if line:
            out.append(line)
    return out


def env_example():
    lines = (ROOT / ".env.example").read_text(encoding="utf-8").splitlines()
    return dict(line.split("=", 1) for line in lines if "=" in line and not line.startswith("#"))


def test_the_three_services_exist_with_pinned_images():
    assert COMPOSE_PATH.exists() and CADDY_PATH.exists()
    assert set(SERVICES) == {"db", "api", "caddy"}
    assert SERVICES["caddy"]["image"] == CADDY_IMAGE
    assert SERVICES["db"]["image"] == DB_IMAGE
    # The API image is the one boot.sh pulled from ECR, tagged with a commit (T013).
    assert SERVICES["api"]["image"] == "${API_IMAGE:?boot.sh sets API_IMAGE}"
    assert "build" not in SERVICES["api"]


def test_only_caddy_publishes_ports_and_only_80_and_443():
    assert "ports" not in SERVICES["db"] and "ports" not in SERVICES["api"]
    assert "expose" not in SERVICES["db"] and "network_mode" not in str(COMPOSE)
    # 80 for the certificate check and the redirect, 443 for HTTPS. No UDP: the security
    # group opens TCP only (deploy/template.yaml).
    assert SERVICES["caddy"]["ports"] == ["80:80", "443:443"]


def test_the_api_runs_deployed_with_the_boot_time_as_its_period():
    # Security review 1, findings 11 and 12.
    env = SERVICES["api"]["environment"]
    assert env["DEPLOYED"] == "true"
    assert env["PERIOD_START"] == "${PERIOD_START:?boot.sh sets PERIOD_START}"
    assert "ACCESS_CODE_REQUIRED" not in env   # stays at its default, required


def test_secrets_come_only_from_variables_boot_sh_sets():
    env_api = SERVICES["api"]["environment"]
    env_db = SERVICES["db"]["environment"]
    assert env_api["ACCESS_CODE"] == "${ACCESS_CODE:?boot.sh sets ACCESS_CODE}"
    assert env_api["POSTGRES_PASSWORD"] == "${POSTGRES_PASSWORD:?boot.sh sets POSTGRES_PASSWORD}"
    assert env_db["POSTGRES_PASSWORD"] == env_api["POSTGRES_PASSWORD"]
    assert "env_file" not in SERVICES["api"] and "env_file" not in SERVICES["db"]
    # No AWS files: on the instance the API uses the instance role (research R5).
    assert "volumes" not in SERVICES["api"] and "AWS_PROFILE" not in COMPOSE_TEXT


def test_the_api_reaches_the_database_and_uses_the_model_settings():
    env = SERVICES["api"]["environment"]
    assert env["POSTGRES_HOST"] == "db" and env["POSTGRES_PORT"] == "5432"
    assert env["POSTGRES_USER"] == SERVICES["db"]["environment"]["POSTGRES_USER"]
    assert env["POSTGRES_DB"] == SERVICES["db"]["environment"]["POSTGRES_DB"]
    assert env["AWS_REGION"] == "ap-southeast-2"
    example = env_example()
    template = (ROOT / "deploy" / "template.yaml").read_text(encoding="utf-8")
    for name, param in (("ANSWER_MODEL", "AnswerModel"), ("EMBED_MODEL", "EmbedModel")):
        assert env[name] == example[name], name
        # The template's default must match too, or the role would allow a different model.
        default = re.search(rf"\n  {param}:\n(?:    .*\n)*?    Default: (\S+)\n", template).group(1)
        assert env[name] == default, name


def test_one_uvicorn_worker():
    # "Defaults to the $WEB_CONCURRENCY environment variable if available, or 1" [read:
    # uvicorn settings]. The image's command sets no --workers, so neither may compose.
    assert "command" not in SERVICES["api"] and "entrypoint" not in SERVICES["api"]
    assert "WEB_CONCURRENCY" not in COMPOSE_TEXT and "--workers" not in COMPOSE_TEXT
    dockerfile = (ROOT / "Dockerfile").read_text(encoding="utf-8")
    assert "--workers" not in dockerfile and "WEB_CONCURRENCY" not in dockerfile


def test_no_health_check_can_restart_the_api_during_a_long_restore():
    # PR #47 review: /health answers 503 "starting" until the data is there. Docker only marks
    # a container unhealthy, and Caddy's active and passive checks are off by default [read].
    assert "healthcheck" not in SERVICES["api"]
    assert SERVICES["caddy"]["depends_on"] == {"api": {"condition": "service_started"}}
    for word in ("health_uri", "health_port", "fail_duration", "unhealthy_status", "lb_try_duration"):
        assert word not in CADDY_TEXT, word


def test_containers_restart_on_failure_but_not_on_their_own_at_boot():
    # on-failure "doesn't restart the container if the daemon restarts" [read: Docker, "Start
    # containers automatically"]. So after a stop and start, nothing runs with the old
    # PERIOD_START before boot.sh recreates the containers (T013).
    # Without this, the loop below passes with no services at all (PR #63 review).
    assert set(SERVICES) == {"db", "api", "caddy"}
    for name, service in SERVICES.items():
        assert service["restart"] == "on-failure", name


def test_the_api_waits_for_the_database_and_data_and_certificates_are_kept():
    assert SERVICES["api"]["depends_on"] == {"db": {"condition": "service_healthy"}}
    # Over TCP, not the socket: on an empty volume the image's first, temporary server listens
    # with listen_addresses='' [tested: the pinned image's docker-entrypoint.sh, lines 290 to
    # 297]. A socket check could pass during that phase, before the real start (PR #64 review).
    assert SERVICES["db"]["healthcheck"]["test"] == ["CMD-SHELL", "pg_isready -h 127.0.0.1 -U filings -d filings"]
    # Caddy keeps certificates in /data: "it's very important to persist the data directory"
    # [read: caddy on Docker Hub]. Without it, every start asks Let's Encrypt again.
    volumes = SERVICES["caddy"]["volumes"]
    assert "./Caddyfile:/etc/caddy/Caddyfile:ro" in volumes
    assert "caddy_data:/data" in volumes and "caddy_config:/config" in volumes
    assert "pgdata:/var/lib/postgresql" in SERVICES["db"]["volumes"]
    assert set(COMPOSE["volumes"]) == {"pgdata", "caddy_data", "caddy_config"}
    assert SERVICES["caddy"]["environment"]["DOMAIN"] == "${DOMAIN:?boot.sh sets DOMAIN}"


# The Caddyfile

def test_caddy_serves_the_domain_and_forwards_to_the_api():
    lines = caddy_lines()
    # {$DOMAIN} is replaced "before Caddyfile parsing begins" [read: Caddyfile concepts].
    assert lines.count("{$DOMAIN} {") == 1   # after the global options block
    assert "reverse_proxy api:8000 {" in lines
    assert CADDY_TEXT.count("reverse_proxy") == 1


def test_caddy_sends_hsts():
    # Security review 1, finding 11. No includeSubDomains or preload: they reach beyond this demo.
    assert 'header Strict-Transport-Security "max-age=31536000"' in caddy_lines()


def test_caddy_waits_longer_than_the_page_for_the_answer():
    # PR #56 review: one question can last about 420 s, and the page waits 430 s. Caddy's
    # response_header_timeout has "No timeout" by default [read]. It is set here so a stuck
    # API is still cut, but only after the page has given up.
    found = [l for l in caddy_lines() if l.startswith("response_header_timeout")]
    assert len(found) == 1
    seconds = int(re.fullmatch(r"response_header_timeout (\d+)s", found[0]).group(1))
    assert seconds > 430
    page = (ROOT / "src" / "procrisk" / "static" / "ask.html").read_text(encoding="utf-8")
    assert "AbortSignal.timeout(430000)" in page
    for option in ("read_timeout", "write_timeout", "timeouts"):
        assert option not in CADDY_TEXT, option   # left at "No timeout" [read]


def test_caddy_compresses_the_free_pages_and_the_snapshot_only():
    # M4 task 6: profiles.json is 536,986 bytes, 102,866 with Caddy's gzip [tested]. `encode` takes a
    # matcher and the formats zstd and gzip, and it compresses application/json and text/*
    # by default [read: Caddy docs, "encode" directive, 30 Nov 2026]. Only the free GET paths
    # are matched, so the paid answers at /ask and /search reach the page exactly as before.
    lines = caddy_lines()
    assert "@pages path / /companies /company /question /profiles.json" in lines
    assert "encode @pages zstd gzip" in lines
    assert sum(l.startswith("encode") for l in lines) == 1
    assert sum(l.startswith("@") for l in lines) == 1


def test_caddy_offers_no_http3():
    # The default is "h1 h2 h3" [read: Caddy "Global options"], but UDP 443 is neither
    # published nor open in the security group (PR #63 review).
    lines = caddy_lines()
    assert lines[:3] == ["{", "servers {", "protocols h1 h2"]


def test_caddy_cannot_reach_the_database():
    # Two networks: Caddy and the API on one, the API and the database on the other (PR #63 review).
    networks = {name: set(SERVICES[name]["networks"]) for name in SERVICES}
    assert networks == {"caddy": {"front"}, "api": {"front", "back"}, "db": {"back"}}
    assert set(COMPOSE["networks"]) == {"front", "back"}


def test_the_database_network_has_no_way_out():
    # Security review 2, finding 3: Postgres needs no internet and no AWS credentials. An
    # internal network "lets you create an externally isolated network" [read: Compose networks
    # reference, 27 Nov 2026]. Probed on the laptop: Postgres starts and cannot resolve internet names [tested].
    assert COMPOSE["networks"]["back"] == {"internal": True}
    assert COMPOSE["networks"]["front"] in (None, {})


def test_containers_gain_no_privileges_and_keep_only_what_they_need():
    # Security review 2, finding 10. Probed on the laptop with the pinned images: Caddy with only
    # NET_BIND_SERVICE served HTTPS, Postgres with no-new-privileges started, and the API with a
    # read-only root file system and /tmp in memory answered /health [tested].
    for name in ("db", "api", "caddy"):
        assert SERVICES[name]["security_opt"] == ["no-new-privileges:true"], name
    assert SERVICES["caddy"]["cap_drop"] == ["ALL"]
    assert SERVICES["caddy"]["cap_add"] == ["NET_BIND_SERVICE"]
    # PR #73 review, probed on the laptop [tested]: the API also drops every capability and has
    # a size limit on /tmp. Caddy runs read-only with /tmp in memory (without it, it logged an
    # error writing its local test certificate to /tmp).
    assert SERVICES["api"]["read_only"] is True and SERVICES["api"]["tmpfs"] == ["/tmp:size=64m"]
    assert SERVICES["api"]["cap_drop"] == ["ALL"]
    assert SERVICES["caddy"]["read_only"] is True and SERVICES["caddy"]["tmpfs"] == ["/tmp:size=16m"]


def test_the_network_claims_are_dated_and_not_overstated():
    # PR #73 review: [read] tags carry their date, and "no way out" is about routes; whether DNS
    # is blocked depends on the instance's Docker version (CVE-2024-29018, fixed in 26.0).
    assert "[read: Compose networks reference, 27 Nov 2026]" in COMPOSE_TEXT
    assert "no way out" not in COMPOSE_TEXT and "no route out" in COMPOSE_TEXT
    tasks = (ROOT / "specs" / "002-aws-deploy" / "tasks.md").read_text(encoding="utf-8")
    assert "docker version" in tasks


def test_boot_sh_describes_the_chosen_image_and_where_secrets_are_kept():
    # Security review 2, finding 7 (Docker keeps container settings on the host) and finding 1
    # (the start runs the chosen image, not the newest).
    boot = (ROOT / "deploy" / "boot.sh").read_text(encoding="utf-8")
    assert "No secret is printed or written to a file" not in boot
    assert "root-only" in boot and "newest image" not in boot


def test_deploy_files_keep_unix_line_endings_on_every_checkout():
    # PR #63 review: core.autocrlf on Windows would give CRLF, and boot.sh (T013) fails with it.
    attributes = (ROOT / ".gitattributes").read_text(encoding="utf-8").splitlines()
    assert "deploy/** text eol=lf" in attributes
    files = sorted(p for p in (ROOT / "deploy").rglob("*") if p.is_file())
    assert files
    for path in files:
        assert b"\r\n" not in path.read_bytes(), path.name


def test_the_password_and_restore_limits_are_written_down():
    # The postgres image: its variables "will only have an effect if you start the container
    # with a data directory that is empty" [read: postgres on Docker Hub, 27 Nov 2026].
    decisions = (ROOT / "docs" / "DECISIONS.md").read_text(encoding="utf-8")
    d36 = decisions[decisions.index("## D36."):]
    for needle in ("data directory that is empty", "single file", "June 4, 2025"):
        assert needle in d36, needle
    tasks = (ROOT / "specs" / "002-aws-deploy" / "tasks.md").read_text(encoding="utf-8")
    # Ticked or not: the task lines stay after the tasks are done.
    t013 = next(line for line in tasks.splitlines() if line.startswith(("- [ ] T013", "- [x] T013")))
    t014 = next(line for line in tasks.splitlines() if line.startswith(("- [ ] T014", "- [x] T014")))
    assert "CREATE EXTENSION" in t013   # the AWS file has no db/init mount
    assert "password" in t014


def test_no_email_address_or_secret_in_the_deploy_files():
    for text in (COMPOSE_TEXT, CADDY_TEXT):
        assert not re.search(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", text)
        assert not re.search(r"\b(AKIA|ASIA)[0-9A-Z]{16}\b", text)
    # The ACME email is left out: Caddy calls it "highly recommended", not required [read],
    # and the owner's address must not be in the repository (AGENTS.md rule 2).
    assert not any(line.split()[0] == "email" for line in caddy_lines())   # comments may say why
