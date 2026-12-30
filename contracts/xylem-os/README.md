# `contracts/xylem-os/`

Fixtures and reference readers for `XYLEM-OS-1`: what the xylem operating
system gives the frontend it starts (Leaf). The normative text is
[`docs/xylem-os.md`](../../docs/xylem-os.md).

```text
xylem-os/
├── fixtures.json                hand-authored: board files, os-release, the setup
│                                file, root's keys file, a card repair's
│                                result, the update file's manifest, the
│                                commands' answers and the hdmi-active file
└── scripts/validate_fixtures.py the reference readers, and the check that runs them
```

```bash
python3 contracts/xylem-os/scripts/validate_fixtures.py
```

Stdlib-only Python. Every rejection reason in `fixtures.json` has a fixture
and a row in the normative page; the script fails otherwise.

A frontend that parses one of these files pins this repository at a commit
and replays the matching section of `fixtures.json` through its own reader,
as the other contracts here are consumed (see the top-level `README.md`).
