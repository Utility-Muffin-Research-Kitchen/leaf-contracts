#!/usr/bin/env python3
"""Check every XYLEM-OS-1 fixture against the reference readers below.

The readers are what a frontend does with the files and answers the OS gives
it: the board file, os-release, the setup file, root's keys file, a card
repair's result, and the answers of xylem-radio, xylem-video, xylem-ssh, xylem-display, kmsgrab and
xylem-update info, the hdmi-active file, and the update file's manifest. The normative
text is docs/xylem-os.md; if it and a reader disagree, the page wins.

Each section of fixtures.json declares its rejection reasons. Every declared
reason must have a fixture, every reason a fixture names must be declared,
and every declared reason must appear in docs/xylem-os.md as `reason`.

Exit 0 with a summary line per section; on any mismatch, the offending
fixture is printed and the exit code is 1. Stdlib only.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
CONTRACT = os.path.dirname(HERE)
REPO = os.path.dirname(os.path.dirname(CONTRACT))
FIXTURES = os.path.join(CONTRACT, "fixtures.json")
PAGE = os.path.join(REPO, "docs", "xylem-os.md")

FAILURES: list[str] = []


class Rejected(Exception):
    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


def fail(msg: str) -> None:
    FAILURES.append(msg)
    print(f"FAIL: {msg}")


def ok(msg: str) -> None:
    print(f"ok:   {msg}")


def text_lines(text: str) -> list[str]:
    """Lines without a UTF-8 byte-order mark on the first or Windows line ends."""
    if text.startswith("\ufeff"):
        text = text[1:]
    return [line[:-1] if line.endswith("\r") else line for line in text.split("\n")]


# ---------------------------------------------------------------------------
# The board file (/etc/xylem/board)

BOARD_KEYS = (
    "XYLEM_BOARD",
    "XYLEM_ROMS_MMC",
    "XYLEM_TOP_CONNECTOR",
    "XYLEM_PA_CARDS",
    "XYLEM_SPLASH_TURN",
    "XYLEM_CABLE",
    "XYLEM_USB_PORT",
)
BOARD_MAY_BE_EMPTY = ("XYLEM_ROMS_MMC", "XYLEM_SPLASH_TURN")
ASSIGNMENT = re.compile(r"^([A-Z_][A-Z0-9_]*)=(.*)$")
EXPANSION = re.compile(r"[$`\\]")


def read_board(text: str) -> dict:
    values: dict[str, str] = {}
    quoted: dict[str, bool] = {}
    for line in text_lines(text):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        m = ASSIGNMENT.match(line)
        if not m:
            raise Rejected("not-assignment")
        key, raw = m.group(1), m.group(2)
        if EXPANSION.search(raw):
            raise Rejected("shell-expansion")
        if raw.startswith('"'):
            if len(raw) < 2 or not raw.endswith('"') or '"' in raw[1:-1]:
                raise Rejected("shell-expansion")
            values[key], quoted[key] = raw[1:-1], True
        elif "'" in raw or '"' in raw:
            raise Rejected("shell-expansion")
        elif re.search(r"\s", raw):
            raise Rejected("not-assignment")
        else:
            values[key], quoted[key] = raw, False
    for key in BOARD_KEYS:
        if key not in values:
            raise Rejected("missing-key")
    for key in BOARD_KEYS:
        if key not in BOARD_MAY_BE_EMPTY and values[key] == "":
            raise Rejected("empty-key")
    if not re.fullmatch(r"[a-z0-9]+", values["XYLEM_BOARD"]):
        raise Rejected("bad-board-id")
    if values["XYLEM_SPLASH_TURN"] not in ("", "1") or (
        values["XYLEM_SPLASH_TURN"] and quoted["XYLEM_SPLASH_TURN"]
    ):
        raise Rejected("bad-splash-turn")
    cable = values["XYLEM_CABLE"]
    if not re.fullmatch(r"[0-9]{2}", cable) or not 60 <= int(cable) <= 99:
        raise Rejected("bad-board-cable")
    return values


# ---------------------------------------------------------------------------
# /etc/os-release

RELEASE_REQUIRED = ("NAME", "ID", "VERSION", "VERSION_ID", "BUILD_ID", "VARIANT_ID")


def os_release_value(raw: str) -> str:
    raw = raw.rstrip(" \t")
    if len(raw) >= 2 and raw[0] in "\"'" and raw[-1] == raw[0]:
        inner = raw[1:-1]
        if raw[0] == '"':
            inner = re.sub(r"\\([\"\\$`])", r"\1", inner)
        return inner
    return raw


def read_os_release(text: str) -> dict:
    values: dict[str, str] = {}
    for line in text_lines(text):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        m = re.match(r"^([A-Z_][A-Z0-9_]*)=(.*)$", line)
        if m:
            values[m.group(1)] = os_release_value(m.group(2))
    if values.get("ID") != "xylem":
        raise Rejected("not-xylem")
    for key in RELEASE_REQUIRED:
        if not values.get(key):
            raise Rejected("missing-release-key")
    version_id = values["VERSION_ID"]
    if version_id == "beta1":
        # Beta 1's images, before versions were numbers (Older names)
        ordered = "0.1"
    elif version_id == "dev":
        ordered = None
    elif re.fullmatch(r"[0-9]+(\.[0-9]+)*", version_id):
        ordered = version_id
    else:
        raise Rejected("bad-version-id")
    # What Leaf shows: NAME VERSION, else PRETTY_NAME, else NAME
    if values.get("NAME") and values.get("VERSION"):
        shown = f"{values['NAME']} {values['VERSION']}"
    else:
        shown = values.get("PRETTY_NAME") or values.get("NAME", "")
    return {"keys": values, "shown": shown, "version": ordered}


# ---------------------------------------------------------------------------
# xylem-setup.txt

HOSTNAME = re.compile(r"[A-Za-z0-9]([A-Za-z0-9-]{0,61}[A-Za-z0-9])?")


BOARD_CABLES = ("60", "61", "62")


def read_setup(text: str, own_cable: str) -> dict:
    """`own_cable` is the board's XYLEM_CABLE."""
    out: dict = {"hostname": None, "ssh": None, "cable": None, "skipped": []}
    for line in text_lines(text):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if "=" not in line:
            out["skipped"].append("not-key-value")
            continue
        key, value = line.split("=", 1)
        key = key.rstrip().lower()
        value = value.lstrip()
        if key == "hostname":
            if HOSTNAME.fullmatch(value):
                out["hostname"] = value
            else:
                out["skipped"].append("bad-hostname")
        elif key == "ssh":
            v = value.lower()
            if v in ("on", "yes", "1"):
                out["ssh"] = "on"
            elif v in ("off", "no", "0"):
                out["ssh"] = "off"
            else:
                out["skipped"].append("bad-ssh")
        elif key == "cable":
            if value == own_cable or re.fullmatch(r"6[3-9]|[7-9][0-9]", value):
                out["cable"] = int(value)
            elif value in BOARD_CABLES:
                out["skipped"].append("reserved-cable")
            else:
                out["skipped"].append("bad-cable")
        # unknown keys are ignored
    return out


# ---------------------------------------------------------------------------
# authorized_keys

KEY_LINE = re.compile(
    r"(^|\s)(ssh-(ed25519|rsa|dss)|ecdsa-sha2-nistp(256|384|521)|"
    r"sk-(ssh-ed25519|ecdsa-sha2-nistp256)@openssh\.com) [A-Za-z0-9+/]+=*"
)


def read_keys(text: str) -> dict:
    n = sum(1 for line in text_lines(text) if KEY_LINE.search(line))
    if n:
        return {"keys": n}
    if "PRIVATE KEY" in text:
        raise Rejected("private-key")
    raise Rejected("no-public-key")


# ---------------------------------------------------------------------------
# A card repair's result (results/REQUEST.summary)

REPAIR_VALUE = re.compile(r"[A-Za-z0-9._:/-]+")
REPAIR_PASSED = ("clean", "repaired")
REPAIR_OUTCOMES = REPAIR_PASSED + (
    "verify-failed", "failed", "timed-out", "interrupted", "not-found", "ambiguous", "busy",
    "unsupported", "power-required",
)


def read_repair_result(text: str, uuid: str, request: str) -> dict:
    values: dict[str, str] = {}
    for line in text_lines(text):
        key, sep, value = line.partition("=")
        if sep and key not in values:
            values[key] = value if REPAIR_VALUE.fullmatch(value) else ""
    outcome = values.get("outcome", "")
    if values.get("uuid") != uuid or values.get("request_id") != request or not outcome:
        raise Rejected("bad-repair-result")
    if outcome not in REPAIR_OUTCOMES:
        outcome = "failed"
    changes = values.get("reported_changes", "")
    return {
        "outcome": outcome,
        "passed": outcome in REPAIR_PASSED,
        "mode": values.get("mode", ""),
        "origin": values.get("origin") or "user-request",
        "trigger": values.get("trigger", ""),
        "mount_state": values.get("mount_state", ""),
        "reported_changes": int(changes) if changes.isdigit() else 0,
        "changes_complete": values.get("changes_complete") == "true",
    }


# ---------------------------------------------------------------------------
# The commands' answers


def read_radio_status(text: str) -> dict:
    first = text_lines(text)[0].strip()
    if first not in ("on", "off", "none"):
        raise Rejected("unknown-radio-status")
    return {"status": first}


def read_video_status(text: str) -> dict:
    first = text_lines(text)[0].strip()
    if first not in ("on", "off"):
        raise Rejected("unknown-video-status")
    return {"status": first}


def read_info(text: str, required: tuple[str, ...]) -> dict:
    values: dict[str, str] = {}
    for line in text_lines(text):
        if "=" in line:
            key, value = line.split("=", 1)
            values[key] = value
    for key in required:
        if key not in values:
            raise Rejected("missing-info-key")
    return values


def read_ssh_info(text: str) -> dict:
    return read_info(text, ("state", "running", "port", "keys", "fingerprint"))


TEMPERATURE_MIN = 4000
TEMPERATURE_MAX = 10000


def read_temperature(value: str) -> int:
    if not re.fullmatch(r"[0-9]+", value):
        raise Rejected("bad-temperature")
    k = int(value)
    if not TEMPERATURE_MIN <= k <= TEMPERATURE_MAX:
        raise Rejected("bad-temperature")
    return k


HDMI_KEYS = ("hdmi-connected", "hdmi-active", "hdmi-mode", "hdmi-picture")
HDMI_WORDS = ("off", "tv", "both")


def read_hdmi_mode(active: str, mode: str) -> list[int] | None:
    """What the screens show, and the TV's mode with it: whole numbers, and
    none without a TV on."""
    if active not in HDMI_WORDS:
        raise Rejected("bad-hdmi")
    m = re.fullmatch(r"([1-9][0-9]*)x([1-9][0-9]*)@([1-9][0-9]*)", mode)
    if (active == "off" and mode) or (active != "off" and not m):
        raise Rejected("bad-hdmi")
    return [int(n) for n in m.groups()] if m else None


def read_hdmi_active(text: str) -> dict:
    """/run/xylem/display/hdmi-active: one line, a word and with a TV on its
    mode."""
    active, space, mode = text.removesuffix("\n").partition(" ")
    if space and not mode:
        raise Rejected("bad-hdmi")
    return {"hdmi_active": active, "hdmi_mode": read_hdmi_mode(active, mode)}


def read_hdmi(v: dict) -> dict:
    """The five hdmi keys. hdmi-active may trail the choice and the plug for
    a moment, so they aren't checked against each other; it and hdmi-mode
    are one answer, so they are."""
    if any(key not in v for key in HDMI_KEYS):
        raise Rejected("missing-info-key")
    active, mode = v["hdmi-active"], v["hdmi-mode"]
    if v["hdmi"] not in HDMI_WORDS or v["hdmi-connected"] not in ("0", "1"):
        raise Rejected("bad-hdmi")
    if v["hdmi-picture"] not in ("on", "off"):
        raise Rejected("bad-hdmi")
    return {
        "hdmi": v["hdmi"],
        "hdmi_connected": v["hdmi-connected"] == "1",
        "hdmi_active": active,
        "hdmi_mode": read_hdmi_mode(active, mode),
        # A panel that was off for a TV stays off with the picture, also when
        # the TV has gone: "on" is only sure with the picture on
        "panel_on": active != "tv",
        "picture_on": v["hdmi-picture"] == "on",
    }


def read_display_info(text: str) -> dict:
    v = read_info(text, ("rates", "rate", "running"))
    rates = [int(r) for r in v["rates"].split()]
    got = {
        "rates": rates,
        "rate": v["rate"],
        "running": v["running"],
        "choice_offered": len(rates) >= 2,
        "temperature_offered": "temperature" in v,
        "hdmi_offered": "hdmi" in v,
    }
    # Colour temperature: both keys or neither. An image without the
    # feature has neither, and a frontend shows no choice.
    if "temperature" in v:
        if "temperature-applied" not in v:
            raise Rejected("missing-info-key")
        got["temperature"] = read_temperature(v["temperature"])
        applied = v["temperature-applied"]
        got["temperature_applied"] = read_temperature(applied) if applied else None
    # A TV: all five keys or none
    if "hdmi" in v:
        got.update(read_hdmi(v))
    # The rate a client's frames follow, for a frontend that tells a program
    got["client_rate"] = int(v["running"]) if v["running"] else None
    if got.get("hdmi_mode"):
        tv = got["hdmi_mode"][2]
        got["client_rate"] = max(tv, got["client_rate"] or tv) if got["panel_on"] else tv
    return got


def read_kmsgrab(case: dict) -> dict:
    stderr = case["stderr"]
    if not case.get("crtc"):
        m = re.search(r"Valid crtcs:[ \t]*([0-9]+)?", stderr)
        return {"crtc": int(m.group(1)) if m and m.group(1) else None}
    m = re.search(r"size=([0-9]+)x([0-9]+)\(([0-9]+)\)", stderr)
    if case.get("exit") == 0 and not m:
        raise Rejected("no-size-line")
    if case.get("exit") != 0:
        return {"ok": False}
    return {"ok": True, "width": int(m.group(1)), "height": int(m.group(2)), "pitch": int(m.group(3))}


# ---------------------------------------------------------------------------
# The update file's manifest, checked as a unit would: `unit` is the unit's
# board, chain, running version and build, the size of its slot not in use,
# and its history (manifest SHA-256s it had before).

UPDATE_MEMBERS = ("root.ext4.gz", "kernel", "devicetree", "boot.scr")
VERSION = re.compile(r"[0-9]+(\.[0-9]+)*")


def version_cmp(a: str, b: str) -> int:
    x = [int(n) for n in a.split(".")]
    y = [int(n) for n in b.split(".")]
    n = max(len(x), len(y))
    x += [0] * (n - len(x))
    y += [0] * (n - len(y))
    return (x > y) - (x < y)


def read_manifest(case: dict) -> dict:
    data = case["text"].encode("ascii")
    if len(data) > 8192:
        raise Rejected("not-an-update")
    unit = case["unit"]
    lines = data.decode("ascii").split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    if not lines or not lines[0].startswith("xylem-update "):
        raise Rejected("not-an-update")
    if lines[0] != "xylem-update 1":
        raise Rejected("unknown-format")
    fields: dict[str, str] = {}
    members: dict[str, list[str]] = {}
    for line in lines[1:]:
        name, _, value = line.partition(" ")
        if name == "member":
            members.setdefault(value.split(" ")[0], []).append(value)
        else:
            fields[name] = value
    if fields.get("board") != unit["board"]:
        raise Rejected("wrong-board")
    if fields.get("chain") != unit["chain"]:
        raise Rejected("wrong-chain")
    version = fields.get("version", "")
    if not VERSION.fullmatch(version):
        raise Rejected("bad-version")
    # A running dev build takes any numbered version
    if unit["version"] != "dev":
        order = version_cmp(version, unit["version"])
        if order < 0 or (order == 0 and fields.get("build") == unit["build"]):
            raise Rejected("not-newer")
    manifest_id = hashlib.sha256(data).hexdigest()
    if manifest_id in unit.get("history", []):
        raise Rejected("in-history")
    slot, root = fields.get("slot_size", ""), fields.get("root_size", "")
    if not (slot.isdigit() and root.isdigit() and int(slot) == unit["slot_size"] and int(root) <= int(slot)):
        raise Rejected("wrong-slot-size")
    sizes = {}
    for m in UPDATE_MEMBERS:
        lines_for = members.get(m, [])
        if len(lines_for) != 1 or not re.fullmatch(rf"{re.escape(m)} [0-9]+ [0-9a-f]{{64}}", lines_for[0]):
            raise Rejected("bad-member")
        sizes[m] = int(lines_for[0].split(" ")[1])
    return {"id": manifest_id, "version": version, "name": fields.get("name"), "sizes": sizes}


def read_update_info(text: str) -> dict:
    return read_info(text, ("slot", "chain", "version", "build", "state"))


# "Programs the root holds": the files of a root, each with its leading /
PYTHON = "/usr/bin/python3"
PYTHON_MODULES = ("_ssl", "_sqlite3")
LOADER_32 = "/lib/ld-linux-armhf.so.3"
LIB32 = (
    "ld-linux-armhf.so.3", "libc.so.6", "libm.so.6", "libdl.so.2", "libpthread.so.0",
    "librt.so.1", "libresolv.so.2", "libutil.so.1",
    "libstdc++.so.6", "libgcc_s.so.1",
    "libEGL.so.1", "libGLESv1_CM.so.1", "libGLESv2.so.2", "libgbm.so.1",
    "libSDL2-2.0.so.0",
    "libasound.so.2", "libpulse.so.0",
    "libfreetype.so.6", "libxkbcommon.so.0",
)


def read_root(paths: list[str]) -> dict:
    have = set(paths)
    if PYTHON not in have:
        raise Rejected("missing-python")
    dynload = {}
    for p in have:
        m = re.fullmatch(r"/usr/lib/(python3\.[0-9]+)/lib-dynload/(_?[a-z0-9_]+)\.[^/]*so", p)
        if m:
            dynload.setdefault(m.group(1), set()).add(m.group(2))
    if not any(set(PYTHON_MODULES) <= mods for mods in dynload.values()):
        raise Rejected("missing-python-module")
    if not any(p.startswith("/etc/ssl/certs/") for p in have):
        raise Rejected("missing-ca-certificates")
    if LOADER_32 not in have:
        raise Rejected("missing-32-bit-loader")
    if any(f"/usr/lib32/{name}" not in have for name in LIB32):
        raise Rejected("missing-32-bit-library")
    return {"python": sorted(dynload)[-1], "lib32": len(LIB32)}


# ---------------------------------------------------------------------------

READERS = {
    "board-file": lambda c: read_board(c["text"]),
    "os-release": lambda c: read_os_release(c["text"]),
    "setup-file": lambda c: read_setup(c["text"], c["own_cable"]),
    "authorized-keys": lambda c: read_keys(c["text"]),
    "repair-result": lambda c: read_repair_result(c["text"], c["uuid"], c["request"]),
    "radio-status": lambda c: read_radio_status(c["text"]),
    "video-status": lambda c: read_video_status(c["text"]),
    "ssh-info": lambda c: read_ssh_info(c["text"]),
    "display-info": lambda c: read_display_info(c["text"]),
    "hdmi-active": lambda c: read_hdmi_active(c["text"]),
    "kmsgrab": read_kmsgrab,
    "update-manifest": read_manifest,
    "update-info": lambda c: read_update_info(c["text"]),
    "image-root": lambda c: read_root(c["paths"]),
}


def subset(expect, got) -> bool:
    """Every key in expect has its value in got (dicts compared recursively)."""
    if isinstance(expect, dict):
        return isinstance(got, dict) and all(k in got and subset(v, got[k]) for k, v in expect.items())
    return expect == got


def check_section(name: str, section: dict, page: str) -> None:
    reader = READERS.get(name)
    if reader is None:
        fail(f"{name}: no reader for this section")
        return
    declared = set(section.get("reasons", []))
    used: set[str] = set()
    names: set[str] = set()
    by_name = {c["name"]: c for c in section["cases"]}
    for case in section["cases"]:
        # A case may take an earlier case's paths, less `drop`, plus `add`
        if "paths_from" in case:
            base = by_name[case["paths_from"]]["paths"]
            case = dict(case, paths=[p for p in base if p not in case.get("drop", [])] + case.get("add", []))
        cname = case["name"]
        if cname in names:
            fail(f"{name}/{cname}: duplicate fixture name")
        names.add(cname)
        try:
            got = reader(case)
            rejected = None
        except Rejected as r:
            got, rejected = None, r.reason
        if "reason" in case:
            used.add(case["reason"])
            if rejected != case["reason"]:
                fail(f"{name}/{cname}: expected rejection {case['reason']}, got {rejected or got}")
            continue
        if rejected:
            fail(f"{name}/{cname}: rejected ({rejected}), expected {case.get('expect')}")
            continue
        if not subset(case.get("expect", {}), got):
            fail(f"{name}/{cname}: expected {case.get('expect')}, got {got}")
        if isinstance(got, dict):
            used.update(got.get("skipped", []) or [])
    for r in sorted(used - declared):
        fail(f"{name}: reason {r} used by a fixture but not declared")
    for r in sorted(declared - used):
        fail(f"{name}: reason {r} declared but no fixture proves it")
    for r in sorted(declared):
        if f"`{r}`" not in page:
            fail(f"{name}: reason {r} isn't in docs/xylem-os.md")
    ok(f"{name}: {len(section['cases'])} fixture(s), {len(declared)} reason(s)")


def main() -> None:
    with open(FIXTURES, encoding="utf-8") as f:
        fixtures = json.load(f)
    with open(PAGE, encoding="utf-8") as f:
        page = f.read()
    if fixtures.get("contract") != "xylem-os-1":
        fail("fixtures.json: contract isn't xylem-os-1")
    for name, section in fixtures["sections"].items():
        check_section(name, section, page)
    for name in READERS:
        if name not in fixtures["sections"]:
            fail(f"fixtures.json: no section {name}")
    print()
    if FAILURES:
        print(f"{len(FAILURES)} FAILURE(S)")
        sys.exit(1)
    print("All fixtures validated.")


if __name__ == "__main__":
    main()
