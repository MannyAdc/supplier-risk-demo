"""Apply this checkout's existing Claude deny rules and Codex-specific guards."""

import fnmatch
import json
from pathlib import Path
import re
import sys


ROOT = Path(__file__).resolve().parent.parent
PROTECTED_PATH = re.compile(
    r"(?:^|[\s/:'\"])(?:\.aws(?:/|[\s'\"]|$)|"
    r"\.env(?:\.(?!example(?:[\s'\"]|$))[\w.-]+)?(?:[\s'\"]|$)|"
    r"names_denylist\.txt(?:[\s'\"]|$)|find_my_secrets\.py(?:[\s'\"]|$))",
    re.IGNORECASE,
)
GIT_OVERRIDE = re.compile(r"core\.hookspath|(?:^|\s)--no-verify(?:\s|$)", re.IGNORECASE)
GIT_PUSH = re.compile(r"\bgit(?:\.exe)?(?:\s+(?:-C|--git-dir|--work-tree)\s+(?:\"[^\"]+\"|'[^']+'|\S+))*\s+push\b([^;|&\r\n]*)", re.IGNORECASE)
UNSAFE_PUSH = re.compile(
    r"(?:^|\s)(?:--(?:force[\w-]*|delete|prune|mirror|all|no-verify)(?:\s|=|$)|-[fd](?:\s|$)|[+:])"
    r"|(?:^|[\s:])(?:refs/heads/)?main(?:\s|$)", re.IGNORECASE,
)
AWS_CLI = re.compile(
    r"\baws(?:\.exe)?(?:\s+--(?:profile|region|output|endpoint-url)(?:\s+|=)"
    r"(?:\"[^\"]+\"|'[^']+'|\S+)|\s+--no-cli-pager)*\s+([\w-]+)\s+([\w-]+)",
    re.IGNORECASE,
)
LISTS = {
    "": "test_set_seal.json",
    "_m5": "test_set_m5_seal.json",
    "_m6": "test_set_m6_seal.json",
    "_m7": "test_set_m7_seal.json",
    "_m8": "test_set_m8_seal.json",
}
ALWAYS_PAID = {"embed_chunks.py", "eval_retrieval.py", "smoke_test.py", "model_probe.py"}
DEVELOPMENT_CONTEXT = (
    "Use the full AGENTS.md as the authority. Before edits, identify the approved milestone or named exception "
    "and the spec and tasks. For new code, use Spec Kit analyze before implementation, red before green for new "
    "behavior, and converge before review. Before each push or PR body edit, post the changed-line self-check "
    "and give it to the fresh reviewer. Verify corresponding records and BUILD_LOG rows. Before ready, require "
    "two fresh clean reviews of the final version, local checks and the PR body checker. Verify post-ready CI "
    "before reporting readiness. The owner merges. Read AGENTS.md for the exact rules and exceptions."
)


def strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for item in value.values():
            yield from strings(item)
    elif isinstance(value, list):
        for item in value:
            yield from strings(item)


def existing_rule(command, tool):
    settings = json.loads((ROOT / ".claude/settings.json").read_text(encoding="utf-8-sig"))
    for rule in settings["permissions"]["deny"]:
        rule_tool, separator, pattern = rule.partition("(")
        if separator and rule_tool in tool:
            if fnmatch.fnmatchcase(command.lower(), pattern[:-1].lower()):
                return True
    return False


def block_reason(event):
    name = event["tool_name"].lower()
    args = list(strings(event["tool_input"]))
    command = " ".join(args)
    normalized = command.replace("\\", "/")
    if PROTECTED_PATH.search(normalized):
        return "This command names a protected file or directory. See AGENTS.md."

    for suffix, seal_file in LISTS.items():
        if not re.search(rf"\beval/sealed{suffix}(?![\w])", normalized, re.IGNORECASE):
            continue
        seal = ROOT / "eval" / seal_file
        if not seal.is_file() or json.loads(seal.read_text(encoding="utf-8"))["unsealed"] is not True:
            return "The requested evaluation set is sealed. See AGENTS.md."

    if name == "bash":
        for push in GIT_PUSH.findall(command):
            push_args = push.replace('"', "").replace("'", "").strip()
            operands = [word for word in push_args.split() if not word.startswith("-")]
            if len(operands) < 2 or UNSAFE_PUSH.search(push_args):
                return "The repository prohibits implicit, force, deletion and main pushes."
        for candidate in (command, normalized):
            if existing_rule(candidate, {"Bash", "PowerShell"}):
                return "The shared repository deny rules block this command. See AGENTS.md."
        if GIT_OVERRIDE.search(command):
            return "Git hook settings and hook bypasses are reserved for the owner."
        if re.search(r"\bgh(?:\.exe)?\s+pr\s+merge\b|\bgh(?:\.exe)?\s+repo\s+(?:edit|delete)\b", command, re.I):
            return "Only the owner can merge pull requests or change repository settings."
        for service, operation in AWS_CLI.findall(command):
            service, operation = service.lower(), operation.lower()
            if service == "sts" and operation == "get-caller-identity":
                continue
            if service not in {"configure", "sso", "sts", "secretsmanager", "ssm"} and operation.startswith(
                    ("describe-", "list-", "get-")):
                continue
            return "AWS account operations, resource changes and model runs are owner-gated."

        money = next(line for line in (ROOT / "AGENTS.md").read_text(encoding="utf-8").splitlines()
                     if line.startswith("6. **Money.**"))
        scripts = set(re.findall(r"\b[\w-]+\.py\b", money))
        invoked = scripts.intersection(re.findall(r"\b[\w-]+\.py\b", normalized.lower()))
        if invoked & ALWAYS_PAID or (invoked and "--confirm-cost" in command.lower()):
            return "Paid scripts require an owner-approved run and merged design. This local hook blocks direct calls."

    if name in {"apply_patch", "edit", "write"}:
        for path in re.findall(r"(?m)^\*\*\* (?:Add File: |Update File: |Delete File: |Move to: )(.+)$", normalized):
            if existing_rule(path, {"Edit"}):
                return "The shared repository deny rules protect this file from editing."

    if name.startswith("mcp__"):
        path_actions = {"Edit"} if re.search(r"(?:edit|write|move|delete)_file", name) else {"Read"}
        if any(existing_rule(value.replace("\\", "/").removeprefix("./"), path_actions) for value in args):
            return "The shared repository deny rules protect this path from connector access."
        if re.search(r"github.*(?:merge_pull_request|delete_(?:branch|ref|repository)|update_repo(?:sitory)?(?:$|_settings))", name):
            return "Only the owner can merge, delete branches, or change repository settings."
        if re.search(r"mcp__.*(?:aws|bedrock)", name) and not re.search(r"(?:__|_)(?:get|list|describe)_", name):
            return "AWS account operations, resource changes and model runs are owner-gated."
    return None


if __name__ == "__main__":
    try:
        event = json.load(sys.stdin)
        if event.get("hook_event_name") == "SessionStart":
            print(json.dumps({"hookSpecificOutput": {
                "hookEventName": "SessionStart",
                "additionalContext": DEVELOPMENT_CONTEXT,
            }}))
            sys.exit(0)
        reason = block_reason(event)
    except (KeyError, OSError, ValueError, StopIteration):
        reason = "Could not read the repository policy or the tool request."
    if reason:
        print(json.dumps({"hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": reason,
        }}))
