# XYLEM-OS-1 - What xylem Gives a Frontend: Normative Contract

Date: 2026-12-09

This is the **normative text** for `xylem-os-1`: the interfaces the xylem
operating system gives the frontend it starts at boot (Leaf) and the apps that
frontend runs. xylem is the Linux under Leaf on the Miniloong Pocket 1 and the
Anbernic RG DS Plus.

| Party | Who | Obligation in one line |
| --- | --- | --- |
| **OS** | a xylem card image | mount the card, describe the board, start the frontend, and answer the commands below as written |
| **Frontend** | Leaf: its session script, its daemon (Jawaka's `jawakad`) and the apps it starts | read the board and the OS from the files below, change the system only through the commands below |

This is a **skeleton**. It writes down what xylem already promises a frontend,
as the code does it today, and promises nothing new. It grows with a
companion change here whenever xylem changes one of these interfaces, and it
freezes at beta 2, and the update file's format at beta 1.1 (see
[Change procedure](#change-procedure)).

The machine-checkable half is
[`../contracts/xylem-os/fixtures.json`](../contracts/xylem-os/fixtures.json),
checked by the reference readers in
[`../contracts/xylem-os/scripts/validate_fixtures.py`](../contracts/xylem-os/scripts/validate_fixtures.py).
It covers the files a frontend parses: the board file, `os-release`, the setup
file, a card repair's result, and the commands' answers. If the fixtures and
this file disagree, **this file wins**.

The words **must**, **must not** and **may** are used in their usual
specification sense. "The frontend" means anything Leaf runs, apps included.

---

## Where each interface is

None of this is in xylem's `main` branch yet. Today's images (beta 1) were
built before the move into xylem, under the older names in
[Older names](#older-names). Each interface comes into xylem with one of its
pull request groups:

| Interface | Section | Comes into xylem with |
| --- | --- | --- |
| `/mnt/sdcard`, `/data`, `/roms` | [Storage](#storage) | the base OS |
| `/etc/xylem/board` | [The board file](#the-board-file) | the common layer |
| `/etc/os-release` | [os-release](#os-release) | the common layer; `OS_NAME` with the Leaf layer |
| `/etc/init.d/leaf` | [Starting the frontend](#starting-the-frontend) | the Leaf layer |
| the frontend's environment | [The frontend's environment](#the-frontends-environment) | the Leaf layer |
| `busybox poweroff -f`, `busybox reboot -f` | [Turning the unit off](#turning-the-unit-off) | the base OS |
| the USB storage mark | [USB storage mode](#usb-storage-mode) | the base OS (the mark's variable with the Leaf layer) |
| `/usr/sbin/leaf-storage-repair`, `/data/leaf/storage-repair` | [Card repair](#card-repair-leaf-storage-repair) | the Leaf layer |
| `xylem-setup.txt`, `authorized_keys` | [The setup file](#the-setup-file) | the base OS |
| `/usr/sbin/xylem-ssh` | [SSH](#ssh-xylem-ssh) | the base OS |
| `/usr/sbin/xylem-usb` | [ADB over the cable](#adb-over-the-cable-xylem-usb) | the base OS, after beta 1.1 |
| `/usr/sbin/xylem-radio` | [Wi-Fi and Bluetooth](#wi-fi-and-bluetooth-xylem-radio) | the base OS |
| `/usr/sbin/xylem-display` | [The panel](#the-panel-xylem-display) | the base OS; `hdmi` after beta 1.1 |
| `/usr/bin/kmsgrab` | [Reading the screen](#reading-the-screen-kmsgrab) | the base OS |
| `/usr/bin/python3` | [Python](#python) | the PortMaster floor, which every release image with the Leaf layer has |
| `/lib/ld-linux-armhf.so.3`, `/usr/lib32` | [32-bit programs](#32-bit-programs) | the 32-bit root, which every release image with the Leaf layer has |
| `/usr/sbin/xylem-video` | [Hardware video](#hardware-video-xylem-video) | the base OS, from `0.3` on |
| `/run/pulse/native`, and the unit's own and a Bluetooth headset's sinks | [The sound server](#the-sound-server) | the base OS |
| `leaf_usb`, a sink on the sound server | [USB sound](#usb-sound-leaf_usb) | the base OS, from `0.3` on |
| `xylem-update.json`, on a GitHub release | [The release manifest](#the-release-manifest) | the updater, after beta 1.1 |
| the update file, `/usr/sbin/xylem-update` | [The update file](#the-update-file) | the updater; beta 1.1 already applies format 1 |
| the Leaf zip, `/usr/sbin/leaf-install` | [Installing a Leaf zip](#installing-a-leaf-zip) | the Leaf layer; `min_xylem_version` and install requests after beta 1.1 |

## Conventions

- The OS's commands run as root, and so does the frontend.
- A command run with arguments it doesn't know writes a usage line to stderr
  and exits 2.
- Messages for people go to the kernel log, and some to `xylem.log` at the top
  of the LEAF drive. Neither is an interface: a frontend may show them but
  **must not** parse them.
- A file under `/run` lasts until the unit restarts. A file under `/data`
  lasts across restarts and OS updates.

## Storage

The card in the boot slot holds the OS, a data partition and the games
partition. The OS mounts them before it starts the frontend.

| Mount point | What it is | Promised |
| --- | --- | --- |
| `/mnt/sdcard` | the games partition, labeled `LEAF`: the frontend, games, saves | exFAT, made by the OS on the first start; read-write. Mounted as FAT (`utf8`, `shortname=mixed`) when someone has reformatted it as FAT. **Read-only** while a [card repair](#card-repair-leaf-storage-repair) holds it. |
| `/data` | the OS's own state (SSH keys, radio and display choices, the USB storage and install request marks) | ext4. The frontend writes there only at a path the OS hands it (`LEAF_XYLEM_USB_STORAGE_MARK`, `LEAF_XYLEM_INSTALL_REQUEST`) and in `/data/leaf`: its log in `logs` while it can't write to `/mnt/sdcard`, and what [Card repair](#card-repair-leaf-storage-repair) says. |
| `/roms` | the card in the second slot, when there is one: its first partition, or the whole card when it has no partitions | exFAT, or FAT with UTF-8 names, or, in a partition, what the kernel finds. **Read-only** while a [card repair](#card-repair-leaf-storage-repair) holds it. |

- The frontend is never started without `/mnt/sdcard` mounted. It can be
  started without `/data` (a card with no data partition): then
  `LEAF_XYLEM_USB_STORAGE_MARK` and `LEAF_XYLEM_INSTALL_REQUEST` are unset and
  the OS's commands that keep a choice fail or keep it only until the next
  restart, as each section says.
- `/roms` can be mounted a few seconds after the frontend starts: the OS waits
  up to 5 s for a slow card in the background. A card put in after that, or
  after the frontend started, is the frontend's to mount at `/roms`, by the
  same rule: the first partition, or the whole card when it has none. Board
  files name the slot (`XYLEM_ROMS_MMC`); a board without one has no `/roms`.
- When init shuts the unit down, it stops the frontend first, then unmounts
  `/mnt/sdcard`, `/roms` and `/data`. A games partition left dirty is checked
  and repaired at the next start, before it's mounted. The OS never checks or
  writes the second slot's card.
- In [USB storage mode](#usb-storage-mode) neither `/mnt/sdcard` nor `/roms`
  is mounted, and the frontend isn't started.

The frontend's own layout on `/mnt/sdcard` (`.system/leaf/platforms/BOARD/`,
`.userdata`, `Roms`) is Leaf's runtime path contract (`PATH-2`), not this one.

## The board file

`/etc/xylem/board` says what differs between boards. Every image has one.

Its format is a shell file meant to be read with `.`:

- one `KEY=value` per line, the key in capitals, digits and `_`;
- the value bare, or in double quotes when it has spaces;
- no shell expansion: no `$`, backquote or backslash anywhere in a value;
- empty lines and lines starting with `#` are comments.

A frontend **may** read it with `.` in a shell or line by line; a line reader
strips one pair of double quotes. It **must** ignore keys it doesn't know:
keys are added in later versions of this contract.

| Key | Value | Rule |
| --- | --- | --- |
| `XYLEM_BOARD` | the board's id: `mlp1`, `rgdsplus` | lowercase letters and digits. The name a frontend's files for this board go under, and the board part of a `BOARD-xylem` platform id (`STORE-CONTENT-1`). |
| `XYLEM_ROMS_MMC` | the second card slot's controller, as the kernel's platform device name (`fe2c0000.mmc`) | empty when the board has no second slot. The slot's card is under `/sys/bus/platform/devices/VALUE/mmc_host/`. |
| `XYLEM_TOP_CONNECTOR` | the DRM connector of the panel the OS's compositor uses (`DSI-2`) | not empty |
| `XYLEM_HDMI_CONNECTOR` | the DRM connector of the HDMI port a TV goes in (`HDMI-A-1`) | missing on a board with no HDMI port, and on an image from before it; empty means the same. It's for the OS's own commands: a frontend asks `xylem-display info` ([A TV](#a-tv-on-the-hdmi-port)). |
| `XYLEM_PA_CARDS` | the ALSA cards the sound server waits for, by id, space-separated (`aw88166 rk817hp`) | not empty |
| `XYLEM_SPLASH_TURN` | `1` when the panel is portrait and the boot picture is turned a quarter turn | `1` or empty, written bare |
| `XYLEM_CABLE` | the USB cable network's number NN: the unit is `10.NN.0.1`, the computer `10.NN.0.2` | 60 to 99. The board's default: a unit's setup file can change it (`cable=`). |
| `XYLEM_USB_PORT` | how the OS's screens name the port a computer's cable goes in (`port marked DC/USB`) | not empty; reads after "the" in a sentence |

Every key in the table except `XYLEM_HDMI_CONNECTOR` is present in every
board file.

A board file that breaks a rule above is the OS's bug. The reasons, in the
fixtures:

| Reason | Rule |
| --- | --- |
| `not-assignment` | a line that isn't empty, a comment, or `KEY=value` |
| `shell-expansion` | a value with `$`, a backquote, a backslash, or an unbalanced quote |
| `missing-key` | a key from the table is absent |
| `empty-key` | a key that may not be empty is |
| `bad-board-id` | `XYLEM_BOARD` isn't lowercase letters and digits |
| `bad-splash-turn` | `XYLEM_SPLASH_TURN` is neither `1` nor empty, or is quoted |
| `bad-board-cable` | `XYLEM_CABLE` isn't a number from 60 to 99 |

## os-release

`/etc/os-release` is a link to `/usr/lib/os-release`, in `os-release(5)`
form. A frontend reads `/etc/os-release` first and `/usr/lib/os-release` when
that is missing.

| Key | Value |
| --- | --- |
| `NAME` | `"xylem"` |
| `ID` | `xylem`: what tells xylem from another OS |
| `ID_LIKE` | `buildroot` |
| `VERSION` | the release's name for people and the commit it was built from: `"beta1 (4fc9fd2)"`; `"dev (COMMIT)"` on a build that names no version. A frontend shows it and doesn't order by it. |
| `VERSION_ID` | the version alone, the same as an update file's `version`: numbers joined by dots. `dev` when the build names no version, which a release never is. |
| `BUILD_ID` | the commit |
| `PRETTY_NAME` | a name for people, starting `xylem` |
| `VARIANT_ID` | the board's id, as `XYLEM_BOARD` |
| `OS_NAME` | `"Leaf"` on an image with the Leaf layer; absent without it |

- Leaf shows the OS as `NAME VERSION`, and `PRETTY_NAME` when either is
  missing.
- A frontend **may** order versions by `VERSION_ID`, number by number with a
  missing number counting as 0, as the OS orders update files. `dev` isn't
  ordered against anything. Beta 1 images say `beta1`, which a frontend reads
  as `0.1` (see [Older names](#older-names)).
- A frontend **must** ignore keys it doesn't know.

| Reason | Rule |
| --- | --- |
| `not-xylem` | `ID` isn't `xylem` |
| `missing-release-key` | `NAME`, `ID`, `VERSION`, `VERSION_ID`, `BUILD_ID` or `VARIANT_ID` is absent or empty |
| `bad-version-id` | `VERSION_ID` is neither numbers joined by dots, nor `dev`, nor beta 1's `beta1` |

## Starting the frontend

`/etc/init.d/leaf` starts the frontend from the LEAF drive and keeps it
running. The frontend's entry is one fixed path:

```text
/mnt/sdcard/.system/leaf/platforms/BOARD/launcher/leaf-xylem-session
```

BOARD is `XYLEM_BOARD`. The OS runs it as `/bin/sh ENTRY start`, in a session
of its own, with standard input and output on `/dev/null`, so the file needs
no execute bit (the LEAF drive is exFAT). It calls `ENTRY stop` to stop the
frontend and `ENTRY status` from its own `status`.

Before each start the OS has its compositor running: Weston, with the kiosk
shell, at the refresh rate [`xylem-display`](#the-panel-xylem-display)
gives it. Its socket is `/run/xylem/xdg/wayland-1`, and the OS hands the
frontend its place in `XDG_RUNTIME_DIR` and `WAYLAND_DISPLAY`.

The OS starts the frontend when all of these hold:

- the boot isn't in USB storage mode;
- the frontend isn't turned off (`leaf off`) or stopped (`leaf stop`);
- `/mnt/sdcard` is mounted;
- the entry exists.

Otherwise it waits, checking every 2 s, so a frontend copied onto a running
unit starts without a restart. With no entry on the card, the OS shows a
screen saying the frontend isn't installed.

Before each start, and while there is no entry, the OS installs a Leaf zip
from the LEAF drive when there is one to install (see
[Installing a Leaf zip](#installing-a-leaf-zip)).

When the entry's `start` ends, the OS starts it again. A run shorter than 30 s
counts as short, and each short run in a row doubles the wait before the next
start, from 5 s up to 60 s. A longer run starts again at once; one ended by
`leaf stop` waits for `leaf start`.

When the frontend's launcher is up, the frontend creates the file named in
`LEAF_XYLEM_READY_FILE`. The OS then marks the boot as finished.

The frontend turns the unit off or restarts it itself, once its own work is
done (see [Turning the unit off](#turning-the-unit-off)). When something else
turns it off through init (`poweroff` or `reboot` without `-f`), init runs
`leaf shutdown` first, which stops the frontend with `ENTRY stop`.

### Commands

| Command | Does | Answers |
| --- | --- | --- |
| `leaf stop` | stops the frontend (`ENTRY stop`, waiting up to 25 s) and keeps it stopped until `leaf start` or the next boot | exit 0; exit 1 while a Leaf zip is being installed, or when the session is still running after 25 s |
| `leaf start` | lets a stopped frontend start again, within a few seconds | exit 0 |
| `leaf restart` | `stop`, then `start` | exit 0 |
| `leaf off` | no frontend from now on, kept across restarts | exit 0 |
| `leaf on` | undoes `off` and starts the frontend | exit 0 |
| `leaf status` | | lines starting `leaf: `. While the session runs, a line `leaf: launcher up` once the ready file exists, then the entry's own `status` lines. |
| `leaf weston-restart` | stops the compositor and starts it again at the chosen rate, while the frontend runs | exit 0 when it's back; exit 3 when no compositor of this script's runs (nothing to do); exit 1 when it isn't back within 10 s |
| `leaf run` | init's entry: one start | |
| `leaf shutdown` | init's first step at shutdown: the frontend, then the compositor | |

The command is `/etc/init.d/leaf`. After `weston-restart` the frontend's Wayland
clients have lost their compositor and are started again by the frontend.

## The frontend's environment

What the OS sets when it starts the entry:

| Variable | Value | Set when |
| --- | --- | --- |
| `HOME` | `/root` | always |
| `LEAF_XYLEM_READY_FILE` | a file under `/run` the frontend creates once its launcher is up | always |
| `LEAF_XYLEM_USB_STORAGE_MARK` | the [USB storage mark](#usb-storage-mode)'s path | `/data` is mounted |
| `LEAF_XYLEM_INSTALL_REQUEST` | the [install request](#requesting-a-zip)'s path | `/data` is mounted |
| `XDG_RUNTIME_DIR` | `/run/xylem/xdg`, the compositor's directory | always |
| `WAYLAND_DISPLAY` | `wayland-1`, the compositor's socket in it | always |

The frontend **must** take the compositor from `XDG_RUNTIME_DIR` and
`WAYLAND_DISPLAY` and pass them on to the programs it starts. It **may** fall
back to its own default only when they're unset, which is the case on beta 1
images (see [Older names](#older-names)).

The rest of the environment is init's. Everything else the frontend needs (its
paths, its other display variables) it sets itself.

## Turning the unit off

The frontend turns the unit off, or restarts it, with BusyBox:

| Command | Does | Answers |
| --- | --- | --- |
| `busybox poweroff -f` | the kernel turns the unit off | nothing: it doesn't return, unless the kernel refused |
| `busybox reboot -f` | the kernel restarts the unit | the same |

- **`-f` goes past init**, so none of init's shutdown steps run: the
  frontend, the compositor, the radios and the sound server aren't stopped,
  and no card is unmounted. BusyBox writes out what the kernel still holds, no
  more.
- **The frontend closes the cards first.** It **must** stop everything it
  started, and then unmount `/mnt/sdcard`, `/roms` and `/data` or mount them
  read-only again. It **may** stop the compositor and the sound server for
  that: the OS doesn't start them again while the entry's `start` runs.
- A card left writable is left dirty. The OS checks a dirty LEAF drive at the
  next start, before it's mounted, and never the second slot's card.
- What waits for the next boot is done after either command: the
  [USB storage mark](#usb-storage-mode), an [install
  request](#requesting-a-zip), a [card repair](#card-repair-leaf-storage-repair).
- Without `-f` both go through init, which does all of this itself, the
  frontend's `stop` first.

## USB storage mode

For one boot the unit is a drive on a computer, over the cable: LEAF as the
first drive, the second slot's card, whole, as the second. The frontend isn't
started. A button, or the cable pulled once a computer had the drives,
restarts the unit into a normal boot.

Two ways into it, both for the next boot only:

- Volume Up held when the unit is switched on.
- The frontend creates the file named in `LEAF_XYLEM_USB_STORAGE_MARK`, then
  restarts the unit.

The mark:

- Only the file's existence counts; its content is ignored. Leaf writes
  `menu`.
- The frontend **must** make it durable before it restarts (`fsync` the file
  and its directory).
- It **may** remove it to change its mind before the restart.
- The OS removes it at the next boot, before anything else, so the boot after
  that is a normal one whatever happens.
- With `LEAF_XYLEM_USB_STORAGE_MARK` unset, the frontend offers no way into
  USB storage mode.

## Card repair: `leaf-storage-repair`

`/usr/sbin/leaf-storage-repair` checks or repairs a card's file system, exFAT
or FAT. It does so at the next start, before any card is mounted. Without the
file, the frontend offers no repair.

A card is known by its file system's ID, never by its mount point or device:
exFAT's volume serial number or FAT's volume ID, written as `6B3D-6EED`, in
capitals. `leaf-storage-repair uuid DEVICE` prints it, with a space and `exfat`
or `vfat` after it.

### Asking for it

```text
leaf-storage-repair request --uuid ID --source SOURCE --fs-type TYPE
    --device DEVICE --mode MODE [--allow-battery]
```

| Argument | Value |
| --- | --- |
| `SOURCE` | `launcher_sd` for the LEAF drive, `secondary_sd` for the second slot's card |
| `TYPE` | `exfat`, `vfat` or `msdos` |
| `DEVICE` | the device the card is mounted from, such as `/dev/mmcblk1p4` |
| `MODE` | `check`, which never writes to the card, or `repair` |
| `--allow-battery` | with `repair` only: no charger needed from 30% battery on |

It exits 0 with the request's ID on stdout. The frontend then restarts the unit.
Else it exits 1 with one of these on stderr, and there's no new request:

| Answer | Why |
| --- | --- |
| `power-required` | a repair needs the charger, or `--allow-battery` and at least 30% |
| `busy` | a request is waiting already, or the tool is at work |
| `not-found` | no card with this ID at `DEVICE` |
| `ambiguous` | two cards have this ID |
| `unknown-identity` | not an ID |
| `write-protected` | the card can't be written to |
| `unsupported-filesystem` | neither exFAT nor FAT |
| `tool-missing` | the image has no checker for this file system |
| `internal-storage-unavailable` | `/data` isn't mounted, can't be written to, or has less than 16 MiB free |
| `invalid source`, `invalid mode`, `invalid argument` | the frontend's mistake |

A frontend treats any other answer as a refusal too. There's one request at a
time, and no way to take it back.

### What happens at the next start

- The OS runs the request before it mounts a card or starts the frontend. That
  can take up to 10 minutes. On a boot into [USB storage
  mode](#usb-storage-mode) it doesn't, and the request waits.
- **From the request on, the card is held**: `/data/leaf/storage-repair/holds/ID`
  is there. A check or repair that ends well takes the hold away, and the card
  is mounted as ever. After any other end the hold stays.
- **A held card is mounted read-only**, so a frontend **must** start and run
  with a `/mnt/sdcard` it can't write to, and say why. It **must not** make a
  held card writable, nor mount one that way itself (see
  [Storage](#storage)). The hold is the file: a frontend goes by its name and
  needs nothing in it.
- The OS checks a held card again at each start, for up to 2 minutes, and takes
  the hold away when the card is sound, for instance after a computer repaired
  it. It never repairs one by itself, but for a held LEAF drive that doesn't
  even mount read-only: without it there's no frontend to ask.
- When that repair fails too, the frontend isn't started. The OS says so on the
  screen and turns the unit off after 10 minutes.
- A repair that lost its power isn't started again. It ends as `interrupted`,
  and the card is checked.

### The result

`/data/leaf/storage-repair/last-results/ID` holds the ID of the card's newest
request on one line. That one's result is in `results/REQUEST.summary` beside
it, one `key=value` a line:

| Key | Value |
| --- | --- |
| `request_id`, `uuid` | the request and the card |
| `mode` | `check` or `repair` |
| `origin` | `automatic-check` for the OS's check of a held card, else `user-request` |
| `trigger` | why the OS asked by itself: `unmountable` for a LEAF drive that didn't mount. Else empty. |
| `outcome` | see below |
| `mount_state` | `unmounted`: the tool is done before the card is mounted |
| `reported_changes` | how many files the repair says it changed |
| `changes_complete` | `true`, or `false` when it may have changed more than it says |

- A frontend ignores keys it doesn't know, and takes a value with anything but
  letters, digits and `.`, `_`, `:`, `/`, `-` in it as empty.
- A summary without an `outcome`, or whose `request_id` or `uuid` isn't the one
  the frontend looked for, is the OS's bug (`bad-repair-result`). A frontend
  treats it as no result.
- `clean` and `repaired` are the outcomes that end the hold. The others are
  `verify-failed` (a check found errors, or a repair left some), `failed`,
  `timed-out`, `interrupted`, `not-found`, `ambiguous`, `busy`, `unsupported`
  and `power-required`. A frontend treats an outcome it doesn't know as
  `failed`.
- A frontend that has shown a result creates `acks/REQUEST` beside `results`,
  and shows it once. The OS doesn't read it.
- The `.log` and `.json` beside a summary are for people, not an interface.

The tool's other commands are the OS's.

## The setup file

Two files a person copies to the top of the LEAF drive, for a unit with no
SSH yet. A release image reads them at every start, once `/data` and
`/mnt/sdcard` are mounted. Each is applied to
`/data`, then deleted, with the `._` copy a Mac leaves. What was done, or what
was wrong, goes to `xylem.log`.

### `xylem-setup.txt`

One `key=value` per line. Space around the key and the value is ignored, keys
are case-insensitive, `#` starts a comment line, Windows line ends and a UTF-8
byte-order mark are ignored, and unknown keys are ignored. When a key appears
twice, the last usable line wins.

| Key | Value | Does |
| --- | --- | --- |
| `hostname` | letters, digits and `-`, 1 to 63, not starting or ending with `-` | names the unit, from this start on |
| `ssh` | `on`, `yes`, `1`, `off`, `no` or `0`, any case | turns SSH on or off (`xylem-ssh on` or `off`) |
| `cable` | the board's own `XYLEM_CABLE`, or `63` to `99` | the cable network's number, at once: the computer sees the cable unplugged and plugged back in |

A line the OS can't use is skipped and logged, and the rest of the file is
applied. The reasons, in the fixtures:

| Reason | Line |
| --- | --- |
| `not-key-value` | a line that isn't empty, a comment, or `key=value` |
| `bad-hostname` | `hostname` that breaks its rule |
| `bad-ssh` | `ssh` that is none of its values |
| `bad-cable` | `cable` that is none of its values, and not 60, 61 or 62 |
| `reserved-cable` | `cable=60`, `61` or `62` when it isn't the board's own `XYLEM_CABLE`: those are the numbers the boards start with (60 the RG DS Plus, 61 the Miniloong Pocket 1, 62 the RG DS) |

### `authorized_keys`

Also read as `authorized_keys.txt`. SSH public keys, one per line, as an
OpenSSH `.pub` file has them. The usable lines replace root's keys, and SSH is
turned on unless `xylem-setup.txt` says `ssh=off` in the same start. A file
with no usable key leaves root's keys as they were and is still deleted:

| Reason | File |
| --- | --- |
| `private-key` | holds a private key and no public one |
| `no-public-key` | holds neither |

## SSH: `xylem-ssh`

`/usr/sbin/xylem-ssh` switches the OS's SSH server. Without the file, the image
has no SSH switch. Key logins only, on port 22; root has no password.

| Command | Does | Answers |
| --- | --- | --- |
| `xylem-ssh on` | SSH on now and at every start; makes the host key the first time | exit 0; exit 1 with a message on stderr (no `/data`, the server didn't start) |
| `xylem-ssh off` | SSH off now and from the next start; open sessions stay until they end | exit 0; exit 1 when the choice can't be written. Without `/data` it stops the server and keeps nothing. |
| `xylem-ssh status` | | `on` or `off`, the choice; exit 0 |
| `xylem-ssh info` | | `key=value` lines, exit 0 |
| `xylem-ssh boot` | init's: the server, if it's on | |

`info`'s keys:

| Key | Value |
| --- | --- |
| `state` | `on` or `off` |
| `running` | `yes` or `no` |
| `port` | `22` |
| `keys` | how many keys root has |
| `fingerprint` | the ED25519 host key's, `SHA256:...`; empty before the first `on` |

The keys and host keys live on `/data`, so the host key stays the same from
one start to the next and across OS updates. Keys come from the setup file;
the frontend doesn't write them.

`info` without one of its five keys is the OS's bug (`missing-info-key`).
A frontend **must** ignore keys it doesn't know.

## ADB over the cable: `xylem-usb`

`/usr/sbin/xylem-usb adb` switches ADB, Android's debugging link, over the USB
cable, beside the cable network. Without the file, the image has no ADB
switch. It is off until someone turns it on.

| Command | Does | Answers |
| --- | --- | --- |
| `xylem-usb adb on` | ADB on now and at every start | exit 0 once ADB is in the USB device; exit 1 with a message on stderr, and ADB stays off (no `/data`, USB storage mode, [headphones in the port](#a-port-shared-with-a-computer), it didn't start) |
| `xylem-usb adb off` | ADB off now and from the next start | exit 0; exit 1 with a message on stderr |
| `xylem-usb adb status` | | `on` or `off`, the choice; exit 0 |
| `xylem-usb adb boot` | the OS's own: ADB, if it's on | |

- **ADB has no login.** Whoever has the other end of the cable is root. A
  frontend **must** say so, and that ADB should be off before the unit is
  plugged into a computer or charger they don't trust, and have the person
  confirm it, before it runs `on`.
- `on` and `off` take the cable off the computer and put it back, about a
  second. Open SSH sessions over it go on with macOS. Windows ends them, since
  its network adapter goes with the cable; a new session connects at once.
- ADB doesn't run in [USB storage mode](#usb-storage-mode). The choice is
  kept, and applies again at the next normal start.
- When ADB's daemon keeps failing, the OS leaves ADB out until the next start
  or `on`, so the cable network stays. `status` says `on` then.
- A user's own `ewdbd.conf` in `/data/xylem/ewdb/` takes the place of the one
  the OS writes at every start: the whole file, not only the lines it has. So
  start from a copy of `/run/xylem/ewdbd.conf`. Without its `keep_bus = true`,
  the cable network goes down whenever ADB's daemon restarts.

## Wi-Fi and Bluetooth: `xylem-radio`

`/usr/sbin/xylem-radio` is the only way a frontend turns the radios on and
off. The frontend loads no modules and starts no daemons itself. Without the
file, the image has no radios.

| Command | Does | Answers |
| --- | --- | --- |
| `xylem-radio wifi status` | | one line: `on`, `off`, or `none` (no such radio); exit 0 |
| `xylem-radio bluetooth status` | | the same |
| `xylem-radio wifi on` | Wi-Fi up; blocks until done (a few seconds) | exit 0 and the choice kept; exit 1 on failure, the choice unchanged |
| `xylem-radio bluetooth on` | Bluetooth up; blocks until done (up to about 10 s) | the same |
| `xylem-radio wifi off`, `bluetooth off` | the radio down | exit 0 and the choice kept |
| `xylem-radio suspend` | before the system sleeps: Wi-Fi down if it's on | exit 0 |
| `xylem-radio resume` | after it wakes: Wi-Fi back up if `suspend` took it down; blocks until done | exit 0, also when Wi-Fi didn't come back |
| `xylem-radio boot`, `shutdown` | init's | |

- `on`, `off`, `suspend` and `resume` run one at a time. `status` answers
  while another command runs.
- The choice is kept across restarts on `/data`; without `/data`, until the
  next restart. On a card's first start, Wi-Fi is on and Bluetooth off.
- Bluetooth stays as it is over a sleep.
- A `status` answer other than `on`, `off` or `none` is the OS's bug
  (`unknown-radio-status`); a frontend treats it as `none`.

**Wi-Fi on** means: `wlan0` up and `wpa_supplicant` running, its control
socket at `/run/wpa_supplicant/wlan0` (`/var/run` is a link to `/run`). Its
configuration has `update_config=1`, so `save_config` keeps networks across
restarts. DHCP is the OS's: it asks for an address when the network connects
and drops it when it disconnects.

**Bluetooth on** means: the system D-Bus and `bluetoothd` running, the
controller powered and named after the device's model, `bluetoothctl`
available, and the sound server's Bluetooth modules loaded when the sound
server runs. A connected audio device is a PulseAudio sink whose name starts
`bluez_sink.` (see [A Bluetooth headset's sink](#a-bluetooth-headsets-sink)).
There is no BlueALSA.

## The panel: `xylem-display`

`/usr/sbin/xylem-display` sets the panel's refresh rate, its colour
temperature and what a TV on the HDMI port does. Without the file, the image
offers none of them.

| Command | Does | Answers |
| --- | --- | --- |
| `xylem-display rates` | | the rates offered in Hz, low to high, on one line (`60 100 120`); nothing on a board that offers no choice; exit 0 |
| `xylem-display rate` | | the rate chosen, or the panel's own until one is; nothing on a board that offers no choice; exit 0 |
| `xylem-display rate HZ` | chooses HZ: kept on `/data`, and the compositor restarted at it when `/etc/init.d/leaf` runs it (`leaf weston-restart`) | exit 0; exit 1 with a message on stderr when HZ isn't offered, there's no `/data`, the choice can't be written, or the compositor didn't come back at HZ |
| `xylem-display temperature` | | the colour temperature chosen, in kelvin, one line: `6500` until one is; exit 0 |
| `xylem-display temperature K` | chooses K, a whole number from 4000 to 10000; 6500 is no correction. Kept on `/data`, and put on the panel by the running compositor at once, its clients untouched; a compositor started later applies it at its start | exit 0 once the panel shows it, or at once when no compositor runs; exit 1 with a message on stderr when K isn't a whole number in range, there's no `/data`, the choice can't be written, or a running compositor didn't apply it within 1 s |
| `xylem-display hdmi` | | what a TV does, as chosen, one line: `off`, `tv` or `both`; `tv` until one is chosen; nothing on a board with no HDMI port; exit 0 |
| `xylem-display hdmi off\|tv\|both` | chooses: kept on `/data`, and taken by the running compositor at once, its clients untouched; a compositor started later takes it at its start | exit 0 once the running compositor has taken it, or at once when none runs: the screens follow a moment after; exit 1 with a message on stderr when it's another word, the board has no HDMI port, there's no `/data`, the choice can't be written, or a running compositor didn't take it within 1 s: that last one keeps the choice all the same |
| `xylem-display hdmi-picture` | | `on`, or `off` while the TV's picture is off, one line; nothing on a board with no HDMI port; exit 0 |
| `xylem-display hdmi-picture on\|off` | turns the TV's picture off for now, and on again: with it off the TV gets no signal and the OS turns no screen on. Not a choice and not kept: a compositor starts with it on | exit 0 once the running compositor has taken it, or at once when none runs: the TV follows a moment after; exit 1 with a message on stderr when it's another word, the board has no HDMI port, or a running compositor didn't take it within 1 s |
| `xylem-display info` | | `rates=` (as `rates`), `rate=` (as `rate`), `running=` (the rate the running compositor was started at; empty before one was), and on an image that offers colour temperature `temperature=` (as `temperature`) and `temperature-applied=` (what the running compositor's panel shows: empty or `6500` when it has corrected nothing, and empty while no compositor runs), and on a board with an HDMI port, on an image that offers it, `hdmi=` (as `hdmi`), `hdmi-connected=` (`1` with a TV in the port, else `0`; always `0` while the choice is `off`, and from boot until the first compositor's first frame), `hdmi-active=` (`off`, `tv` or `both`: what the running compositor shows now), `hdmi-mode=` (the TV's mode while `hdmi-active` isn't `off`, as `1280x720@60`, whole numbers; else empty) and `hdmi-picture=` (as `hdmi-picture`); exit 0 |
| `xylem-display weston-ini` | the compositor's start: writes its configuration at the chosen rate and prints the file's path | |

- A board offers a choice when `rates` lists two or more rates.
- `/run/xylem/display-rate` holds one line, the rate the running compositor
  was started at, for a frontend that asks often. It's missing on a board that
  offers no choice.
- After `rate HZ` the frontend's Wayland clients have lost their compositor;
  the frontend starts them again.
- A choice the board doesn't offer (from another board's card, or an older
  image) reads as the panel's own rate.
- Colour temperature corrects only the panel the compositor draws the
  frontend on (`XYLEM_TOP_CONNECTOR`), through the display's gamma table:
  `kmsgrab` reads the picture before it, so screenshots stay uncorrected.
  `temperature K` doesn't touch the compositor's clients. The choice holds
  over sleep, compositor restarts and reboots.
- An image offers colour temperature when `info` has `temperature=`. An
  image from before it has neither temperature key; a frontend shows no
  choice there.
- `info` without `rates=`, `rate=` or `running=`, or with `temperature=` but
  without `temperature-applied=`, is the OS's bug (`missing-info-key`); one
  whose `temperature=` or non-empty `temperature-applied=` isn't a whole
  number from 4000 to 10000 too (`bad-temperature`). A frontend **must**
  ignore keys it doesn't know.

### A TV on the HDMI port

| Choice | With a TV | Without one |
| --- | --- | --- |
| `tv` | the TV shows the frontend; the panel and its backlight are off | the panel, as ever |
| `both` | the TV and the panel show the same | the panel, as ever |
| `off` | the port isn't used, and the OS doesn't look for a TV | the panel, as ever |

- An image offers this when `info` has `hdmi=`. A frontend shows no choice
  where it's missing: an older image, or a board with no HDMI port.
- `hdmi-active` says what the screens show; `hdmi-connected` only that
  something is in the port. A TV the compositor can't use, or can't use yet,
  is `hdmi-connected=1` with `hdmi-active=off`, and the panel stays on.
  `hdmi-active` may follow a choice, a plug or a pull a moment later.
- `/run/xylem/display/hdmi-active` has the same on one line, `off` or
  `tv 1280x720@60`, for a frontend that watches for a TV: `hdmi-active`'s word,
  and with a TV on a space and `hdmi-mode`. Each change replaces the file. It's
  missing on a board with no HDMI port and until a compositor has started, and
  means nothing while none runs. Any other line is the OS's bug (`bad-hdmi`).
- After `hdmi CHOICE` exits 1 because the compositor didn't take it within 1 s,
  the choice is still the one kept: `hdmi` answers it, and the compositor may
  yet take it, or the next one does at its start. A frontend asks `hdmi` again
  instead of assuming the old one.
- A TV may come and go at any time, during sleep too. The choice holds over
  sleep, compositor restarts and reboots. The boot and power-off screens are
  the panel's; a TV comes on after the compositor's first frame.
- **Clients never hear of a TV.** They get no `wl_output` for it, no
  configure and no other size: they draw for the panel, and the TV shows that
  picture in its middle, pixel for pixel, with black around it. The mode is
  1280x720 at 60 Hz where the TV has it, else the TV's preferred one; a
  frontend reads it from `hdmi-mode` and **must not** assume it.
- **The TV sets the pace.** While `hdmi-active` is `tv`, frames follow the TV,
  at the Hz in `hdmi-mode`; while it's `both`, the faster of the two. `rates`,
  `rate` and `running` go on describing the panel. A frontend that tells a
  program the display's rate **must** give it the TV's while `hdmi-active` is
  `tv`.
- **The OS turns the panel and its backlight off and on again.** A frontend
  **must not** turn the backlight on while `hdmi-active` is `tv`, not after a
  sleep either.
- **Turning the screen off takes both.** Where `info` has `hdmi=`, a frontend
  that turns the panel's backlight off **must** also run `hdmi-picture off`, and
  `hdmi-picture on` when it turns it on again, whether or not a TV is in: a TV
  would go on showing the picture, and one that comes later would light up.
  Elsewhere there's nothing to run, and on a board with no HDMI port the command
  exits 1. While the picture is off:
  - programs go on as with it on, frames at the same pace;
  - `hdmi-active` and `hdmi-mode` stay as they are, with the rules that go by
    them, and `kmsgrab` may find no picture;
  - a TV that comes stays dark. When one goes, as many do in standby, a panel
    that was off for it stays off until `hdmi-picture on`, though `hdmi-active`
    is `off` by then.

  A frontend that starts **must** run `hdmi-picture on` when `info` says `off`:
  the one before it ended in the dark.
- Colour temperature stays the panel's own: a TV isn't corrected. One chosen
  while the panel is off is on it when it comes back, and `temperature-applied`
  names it at once.
- After `rate HZ` the new compositor finds the TV again after its first frame.
- **The TV's sound is a sink of its own**, `leaf_hdmi`, on the OS's sound
  server. It's there while `hdmi-active` isn't `off` and the TV says it can play
  sound: a monitor without speakers gets none. The OS makes it and takes it
  away, also after the sound server was started again. It waits for the sound
  card and the sound server first.
  - `/run/xylem/display/hdmi-audio` says so on one line, `leaf_hdmi` or `off`,
    for a frontend that watches for it. Each change replaces the file. It
    follows `hdmi-active` a moment later, at the first start a few seconds. A
    missing file means `off`. While the sound server doesn't answer, the file
    keeps what it said.
  - The OS never chooses it: a frontend that wants the sound on the TV makes it
    the default sink, and **must** make another sink the default when the TV
    goes. Until then the sound server picks one, but it still remembers
    `leaf_hdmi` by its name: when the TV comes back, the sound goes there by
    itself, unless another sink was chosen in between.
  - The sink plays stereo at 48 kHz. The first time after a boot it's at full
    level, which is the TV's own: a TV has its own volume. A sink made again
    later in the same boot has the level it had before. The OS doesn't keep the
    level over a reboot.
  - While `hdmi-picture` is `off` the TV gets no signal, so no sound either,
    though the sink stays and programs that play go on.
- `info` with `hdmi=` but without one of the other four keys is the OS's bug
  (`missing-info-key`). So is one where a value isn't as in the table above, or
  `hdmi-mode` is empty with a TV on or isn't without one (`bad-hdmi`).

## Reading the screen: `kmsgrab`

`/usr/bin/kmsgrab` reads what the panel shows, whoever drew it, as stock
LoongOS's tool of the same name does, or what a TV shows while the panel is
off. Root only.

| Command | Answers |
| --- | --- |
| `kmsgrab` | nothing on stdout; on stderr `Valid crtcs: N`, the first CRTC showing a picture, one that feeds an HDMI port only when no other does, or `Valid crtcs:` when none does; exit 1 |
| `kmsgrab --crtc N` | on stdout the CRTC's framebuffer as it is in memory: height rows of pitch bytes, each pixel B, G, R, X; on stderr a line `fb handle=H size=WxH(PITCH)`, possibly after other lines; exit 0 |

`--crtc N` exits 1, with a message on stderr, when CRTC N shows nothing, its
buffer isn't linear, or its format isn't XRGB8888 or ARGB8888. An exit 0
with no `size=` line on stderr is the OS's bug (`no-size-line`); a frontend
treats it as a failure.

With [a TV](#a-tv-on-the-hdmi-port) and `hdmi-active=tv` the panel's CRTC shows
nothing, so the CRTC to read changes when a TV comes or goes. A frontend
**must** ask at each grab and **must not** keep the answer. A TV's picture is
the TV's size and upright, also where the panel's lies on its side in memory:
the frontend's own picture is in its middle, at the panel's size, with black
around it.

## Programs the root holds

Every release image that starts the frontend has Python and can run 32-bit
ARM programs, as below. A development image (`VERSION_ID` `dev`) and an image
built without the frontend (xylem's `LEAF=0`) may have neither.

A root without one of these is the OS's bug: no `/usr/bin/python3`
(`missing-python`), no `ssl` or `sqlite3` module (`missing-python-module`),
no CA certificates in `/etc/ssl/certs` (`missing-ca-certificates`), no
`/lib/ld-linux-armhf.so.3` (`missing-32-bit-loader`), or one of the
libraries below missing from `/usr/lib32` (`missing-32-bit-library`).

### Python

`/usr/bin/python3` is Python 3 with its standard library.

- Which Python 3 it is isn't promised (3.14 on today's images). A program
  that needs a newer one brings its own.
- The standard library is all there apart from the modules that need a
  library the OS leaves out: `curses`, `readline`, `tkinter`, `dbm.gnu` and
  `dbm.ndbm`.
- `sqlite3` works, and so does `ssl`: `ssl.create_default_context()` checks
  certificates against the OS's own, in `/etc/ssl/certs`, so `urllib.request`
  reaches HTTPS sites with nothing set up first.
- There's no `pip`. A program keeps the packages it needs in its own folder
  and puts that on `sys.path` or `PYTHONPATH`. It **must not** install into
  the OS's Python.

### 32-bit programs

A 32-bit ARM program (armhf: hard-float, EABI) runs when it names
`/lib/ld-linux-armhf.so.3` as its interpreter, as armhf toolchains do, or
when it is started through that loader. The loader finds the libraries in
`/usr/lib32` by itself: no `LD_LIBRARY_PATH` is needed.

These are in `/usr/lib32`, by soname:

| Library | Sonames |
| --- | --- |
| glibc | `ld-linux-armhf.so.3`, `libc.so.6`, `libm.so.6`, `libdl.so.2`, `libpthread.so.0`, `librt.so.1`, `libresolv.so.2`, `libutil.so.1` |
| GCC's runtime | `libstdc++.so.6`, `libgcc_s.so.1` |
| the GPU | `libEGL.so.1`, `libGLESv1_CM.so.1`, `libGLESv2.so.2`, `libgbm.so.1` |
| SDL 2 | `libSDL2-2.0.so.0` |
| sound | `libasound.so.2`, `libpulse.so.0` |
| fonts and keyboard maps | `libfreetype.so.6`, `libxkbcommon.so.0` |

- Each comes with the libraries it needs itself.
- Only the soname is promised, not a version beyond it.
- EGL, GLES and GBM are the Mali driver's. There's no 32-bit Mesa.
- Anything else in `/usr/lib32` may change or go. A program **must not**
  count on it, and brings the libraries the table doesn't name.
- `libpulse` plays through the OS's [sound server](#the-sound-server).

## Hardware video: `xylem-video`

`/usr/sbin/xylem-video` loads the drivers of the hardware video decoders and of
the H.264 encoder. Without the file, the image has neither.

| Command | Does | Answers |
| --- | --- | --- |
| `xylem-video on` | loads both decoder drivers and waits for both decoders to appear; returns at once when already on | exit 0; exit 1 with a message on stderr naming what is missing if either isn't there within 2 s |
| `xylem-video status` | | one line: `on` (both decoders are there) or `off`; exit 0 |
| `xylem-video on encoder` | the same as `on`, for the encoder alone | exit 0; exit 1 with a message on stderr if it isn't there within 2 s |
| `xylem-video status encoder` | | one line: `on` (the encoder is there) or `off`; exit 0 |

An image can have the decoders and not the encoder: there both encoder commands
exit 2 with the usage on stderr, as any command it doesn't know does.

- The frontend loads no modules itself. A player runs `on` before it looks for
  a decoder, and a recorder runs `on encoder` before it looks for the encoder,
  each time it starts: the choice isn't kept, and nothing is loaded at boot.
  The drivers stay loaded until the unit restarts.
- After `on` the decoders are V4L2 stateless decoders (the request API), each
  a `/dev/videoN` with a `/dev/mediaN`. The numbers aren't fixed. A player
  finds a decoder by its driver name (`VIDIOC_QUERYCAP`'s `driver`) and the
  formats it lists:

  | Driver | Decodes |
  | --- | --- |
  | `rkvdec` | H.264, and HEVC Main and Main 10, up to 4096x2304 |
  | `hantro-vpu` | H.264 and MPEG-2 up to 1920x1088, and VP8 up to 3840x2160 |

- A player **must** play without a decoder too (decode on the CPU): when the
  file is missing, when `on` exits 1, and for a stream the decoders refuse.
  After an exit 1 one of the two may still be usable.
- After `on encoder` the encoder is a V4L2 stateful encoder: one `/dev/videoN`
  whose driver name is `rkvenc`. It takes NV12 frames and gives H.264.
- A frontend that records **must** do without an encoder too: when the file is
  missing, and when `on encoder` exits 1 or 2, it offers no recording.
- An answer to either `status` other than `on` or `off` is the OS's bug
  (`unknown-video-status`); a frontend treats it as `off`.

## The sound server

One PulseAudio plays the sound of every program on the unit. The OS starts it
at boot, in the background, and the frontend starts none itself.

- **Its socket is `/run/pulse/native`.** Any program on the unit may connect,
  without a cookie. `libpulse` and `pactl` find it by themselves
  (`/etc/pulse/client.conf`), and ALSA's `default` device plays through it
  (`/etc/asound.conf`). ALSA's `hw:` devices go past it, to a card the server
  may be holding.
- **It can be there later than the frontend.** The socket comes once the unit's
  own sinks are there, so a frontend **must** try again until then.
- **The OS may start it again** while the frontend runs: `xylem-radio bluetooth
  on` does, when the server hasn't answered for 3 s. Programs lose their
  connection. The new server has the unit's own sinks, and the OS makes
  [a TV's](#a-tv-on-the-hdmi-port) and [a USB card's](#usb-sound-leaf_usb)
  again. How much it remembers of the old one's levels and default sink differs
  by board and sink, so a frontend **must** choose its sink and set its level
  again. It tells by the socket, which is a new file with a new time.
- **A server that's stuck doesn't answer at all.** A frontend that waits for an
  answer (`pactl` does, for 30 s) sets a limit of its own.
- The OS keeps neither a level nor a chosen sink over a reboot.

### The unit's own sinks

| Board | Sink | Plays on |
| --- | --- | --- |
| RG DS Plus | `leaf_speaker` | the speakers |
| RG DS Plus | `leaf_headphones` | the headphone jack |
| Miniloong Pocket 1 | one, whose name isn't fixed | the headphone jack, and the speaker while its switch is on |

- On the Miniloong Pocket 1 it's the sink that is none of the others: not
  `leaf_usb`, not `leaf_hdmi`, not `auto_null`, and with a name that doesn't
  start `bluez_sink.`.
- `auto_null` is PulseAudio's stand-in while it has no sink, and plays nothing.
- At boot the sound goes to the speaker, at a low level. The frontend sets its
  own.
- **The OS doesn't follow the headphone jack.** The frontend watches it, on the
  input device below (`SW_HEADPHONE_INSERT`) or by the ALSA card's control
  `Headphones Jack`, and sends the sound where it belongs:

  | Board | ALSA card | Input device | When headphones go in |
  | --- | --- | --- | --- |
  | RG DS Plus | `rk817hp` | `rk817_hp Headphones` | make `leaf_headphones` the default sink, and `leaf_speaker` when they come out |
  | Miniloong Pocket 1 | `rk817ext` | `rk817_ext Headphones` | turn the card's control `Internal Speakers Switch` off, and on when they come out |

- The Miniloong Pocket 1's `Playback Mux` **must** stay at `HP`, which the OS
  sets when it starts the server: its speaker hangs on that output too.

### A Bluetooth headset's sink

A connected headset gets a sink whose name starts `bluez_sink.`. The rest of the
name is the headset's. It's there for as long as the headset is connected.

- No file says that it's there: a frontend asks the sound server for its sinks,
  or listens to it (`pactl subscribe`).
- **The OS never chooses it, but the server may.** With no sink chosen yet, the
  sound can go to a headset that comes. One that was chosen before gets it back
  by its name. So a frontend **must** choose the default sink itself, both when
  a headset comes and when it goes.
- The OS doesn't set its level. The first time after a boot it can be at full
  level, so a frontend **must** set the level before it makes the sink the
  default.

## USB sound: `leaf_usb`

USB-C headphones, or any other USB sound card that can play, get a sink of
their own on the OS's sound server, `leaf_usb`, for as long as they're plugged
in. The OS makes it and takes it away.

The RG DS Plus takes them in the port marked OTG, the Miniloong Pocket 1 in its
top USB-C port, which is also [a computer's](#a-port-shared-with-a-computer). On
a board with no port for them the sink never comes. A frontend goes by the sink
or the card, not by the board.

- **One sink, for the card that came last.** A second card takes it over from
  the first. When the card that has it goes, the sink goes, also with an earlier
  card still in: a frontend **must not** count on that one getting it back. A
  card with nothing to play on, such as a microphone or a webcam, doesn't get
  the sink and doesn't take it from another.
- **No file says that it's there**, as `hdmi-audio` does for a TV's. A frontend
  asks the sound server for its sinks, or looks for the card: a line with
  `: USB-Audio - ` in `/proc/asound/cards`, which starts with the card's number,
  and that card's playback device in `/dev/snd` (`pcmC2D0p` for card 2). The
  sink comes a moment after the card, so a frontend that goes by the card
  **must** try again when `leaf_usb` isn't there yet.
- **The OS never chooses it.** A frontend that wants the sound there makes it
  the default sink, and **must** make another sink the default when it goes.
  Until then the sound server picks one, but it still remembers `leaf_usb` by
  its name: when a card comes, the sound goes there by itself, unless another
  sink was chosen in between.
- **The OS doesn't set its level.** The first time after a boot it can be at
  full level, which is loud in headphones, so a frontend **must** set the level
  before it makes the sink the default. A sink made again later in the same boot
  has the level it had before, also for another card. The OS doesn't keep the
  level over a reboot.
- **When the OS starts the sound server again**, because it no longer answered,
  it makes the sink again too, for the card that came last of those still in.
  The default is one of the unit's own sinks then, so a frontend chooses
  `leaf_usb` anew.

### A port shared with a computer

The Miniloong Pocket 1's top port takes a computer's cable or headphones, one at
a time. The OS tells which it is and switches the port itself; the frontend does
nothing for it.

- **With headphones in, the computer's side is gone:** no cable network and no
  ADB. Both come back with the next cable to a computer, as they were chosen.
  Until then ADB can't be turned on: `xylem-usb adb on` exits 1. `off` can exit
  1 there and still have turned it off, so a frontend goes by `status` after an
  exit 1.
- **Power from outside makes it a computer's port.** With an adapter or a hub
  that passes a charger's power on to the unit, no sink comes. Pulling the
  charger isn't always enough: the adapter has to come out of the unit and go in
  again.
- **The port gives no power while the unit sleeps.** The card and its sink go,
  and come back after the wake if the headphones are still in, up to about 4
  seconds later with those tried. The frontend chooses the sink anew, as after
  any plug. Until then the sound is on the unit's own sink, and with it on the
  speaker, unless the frontend keeps that quiet. Leaf does, for 5 seconds at
  most.
- **Not before the first frame.** Headphones that were in at the start get their
  sink after it, so it can come when the frontend already runs. In
  [USB storage mode](#usb-storage-mode) the port is a computer's only.

## The update file

An update file replaces the OS: the root, the kernel, the device tree and the
boot script. It never changes the boot loader, the partition table, the data
partition or the LEAF drive. This is format 1, which beta 1.1 is the first
image to apply.

Format 1 is fixed from beta 1.1 on: its name and place, its container, its
manifest and the OS's checks. A change to any of them is a new format number,
which a unit that doesn't know it refuses, and xylem's build makes format 1
files for as long as units that know only format 1 are in use.

### Name and place

- The OS looks for update files at the top of the LEAF drive: files whose
  name ends in `.xup`, in any case. Files in folders are not looked at.
- xylem's build names one `xylem-BOARD-CHAIN-VERSION.xup`, for instance
  `xylem-mlp1-rkuboot-0.1.2.xup`. The name is for people: only the manifest
  decides what the file is for.
- Once the OS has written a file to the card, it deletes it. A file it
  refuses gets `.refused` added to its name, so it isn't looked at again, and
  the reason goes into `xylem.log` on the LEAF drive.

### The container

A tar archive in the POSIX ustar format, not compressed as a whole and not
signed. It holds five regular files, no folders, with exactly these names, in
this order:

| # | Member | What it holds |
| --- | --- | --- |
| 1 | `manifest` | the manifest, below |
| 2 | `root.ext4.gz` | the root file system image, gzip-compressed |
| 3 | `kernel` | the kernel as the chain's boot script loads it: LZ4 on the mainline chain, gzip on rkuboot |
| 4 | `devicetree` | the board's device tree blob |
| 5 | `boot.scr` | the chain's boot script, as a U-Boot legacy script image |

### The manifest

ASCII text with LF line ends, at most 8 KiB. The first line is the format:
`xylem-update 1`. Every other line is a field's name, one space, and its
value.

| Field | Value |
| --- | --- |
| `board` | the board it is for, as `XYLEM_BOARD`: `mlp1`, `rgdsplus` |
| `chain` | the boot chain it is for: `mainline`, `rkuboot` |
| `version` | numbers joined by dots, such as `0.1.2`; compared number by number, a missing number counting as 0 |
| `build` | what it was built from (a commit), no spaces |
| `name` | optional: the release's name for people, such as `beta 1.1` |
| `slot_size` | the root slot it is made for, in bytes (1 GiB: `1073741824`) |
| `root_size` | the root image unpacked, in bytes, no more than `slot_size` |
| `root_sha256` | the SHA-256 of the root image unpacked, in lowercase hex |
| `member` | `member NAME BYTES SHA256`: exactly one line for each of the four members after the manifest, its size in bytes and its SHA-256 in lowercase hex, as stored in the tar |

The OS ignores a field it doesn't know, so a later build may add one without
a new format number. Anything that changes how a file is applied takes a new
format number, which a unit that doesn't know it refuses.

A file is known by the SHA-256 of its manifest, which names every member's
hash. That is what the unit's history records.

Versions so far: beta 1 is `0.1`, beta 1.1 `0.1.1`, beta 2 `0.2`, and a first
stable release `1.0`.

### What the OS checks

Before it writes anything, in this order. The first check that fails refuses
the file, for the reason in the fixtures:

| # | Check | Reason |
| --- | --- | --- |
| 1 | the first line starts `xylem-update ` | `not-an-update` |
| 1 | the rest of it is `1` | `unknown-format` |
| 2 | `board` is this unit's board | `wrong-board` |
| 2 | `chain` is this card's boot chain | `wrong-chain` |
| 3 | `version` is numbers joined by dots | `bad-version` |
| 3 | `version` is newer than the running one, or the same with another `build`. While the running `VERSION_ID` is `dev`, any numbered version passes, so a development card can move onto a release by an update. | `not-newer` |
| 4 | the file isn't in the unit's history: applied, rolled back or given up on before | `in-history` |
| 5 | `slot_size` is the size of the slot not in use, and `root_size` is no more than it | `wrong-slot-size` |
| 6 | the manifest has one well-formed `member` line for each member | `bad-member` |
| 6 | the tar holds the five members in order, each the size and SHA-256 its `member` line says, and `boot.scr` is a U-Boot script image | |

The last check reads the tar itself and has no fixture.

The OS leaves a file on the LEAF drive, neither applied nor refused, while an
earlier update is on trial, and on a card that has no second root slot. A
card flashed before beta 1.1 has none: it takes updates only once it is
flashed again with beta 1.1 or later.

### How it is applied

- The OS writes the root image to the slot not in use, reads it back and
  compares it, and puts the kernel and device tree on the boot partition under
  that slot's name. Then it marks that slot for one trial and restarts.
- The new root confirms itself once the OS is healthy, not once a frontend
  is: the modules for the kernel it booted are there
  (`/lib/modules/RELEASE`, RELEASE as `uname -r` gives it), and its
  libraries load. So the root image and the `kernel` member come from the
  same build, or the update rolls back. A trial that
  doesn't confirm (a panic, a hang switched off, a root that isn't healthy)
  boots the old slot next time, and the file is then in the history as rolled
  back.
- The file's boot script replaces the card's own when the new root confirms,
  never before: the trial runs under the boot script the card already had. The
  card's fallback boot script is never replaced.
- A power cut at any point leaves a card that boots the confirmed slot.

### The frontend's side

A frontend may offer updates. It doesn't apply one itself: it puts the file on
the LEAF drive and restarts the unit.

1. It takes the board from `XYLEM_BOARD` and the boot chain from
   `xylem-update info`, below, and picks the file named for both:
   `xylem-BOARD-CHAIN-VERSION.xup`.
2. It writes the file at the top of the LEAF drive under a name that doesn't
   end in `.xup`, makes it durable, then renames it to its `.xup` name, so a
   power cut never leaves half a file under a name the OS reads.
3. It restarts the unit. The OS checks and applies the file at the next start,
   before the frontend starts.

After the restart, the running version in `xylem-update info` says whether
the update was taken. A frontend **must not** write the root slots, the boot
partition or the updater's state on `/data`.

Without `/usr/sbin/xylem-update`, or when `info` says `slot=none`, the image
takes no update files.

### The release manifest

Each xylem release on GitHub carries `xylem-update.json` beside its update
files, so a frontend can tell what the release offers without downloading one.
xylem's build writes it from the update files themselves. UTF-8 JSON, one
object:

| Field | Value |
| --- | --- |
| `schema` | `1` |
| `product` | `xylem` |
| `version` | the update files' `version` |
| `build` | the update files' `build` |
| `name` | optional: the update files' `name` |
| `channel` | `stable` or `beta` |
| `targets` | an object: `targets.BOARD.CHAIN` for each update file of the release, with the manifest's `board` and `chain` as keys |

Each target:

| Field | Value |
| --- | --- |
| `min_leaf_version` | optional: the oldest Leaf this OS runs with, as Leaf's own version (`1.0.0`, `1.0.0-beta.2`). Without it, any. |
| `artifact.kind` | `xylem_xup` |
| `artifact.name` | the update file's name, which is also the release asset's |
| `artifact.size` | the file's size in bytes |
| `artifact.sha256` | the file's SHA-256, in lowercase hex |
| `artifact.manifest_sha256` | the SHA-256 of the file's `manifest` member, in lowercase hex: what the unit's history knows the file by |

```json
{
  "schema": 1,
  "product": "xylem",
  "version": "0.2",
  "build": "a1b2c3d",
  "name": "beta 2",
  "channel": "beta",
  "targets": {
    "mlp1": {
      "mainline": {
        "min_leaf_version": "1.0.0",
        "artifact": {
          "kind": "xylem_xup",
          "name": "xylem-mlp1-mainline-0.2.xup",
          "size": 110612480,
          "sha256": "...",
          "manifest_sha256": "..."
        }
      }
    }
  }
}
```

- A frontend **must** ignore fields it doesn't know, and **must** leave alone a
  manifest whose `schema` or `product` isn't the one above, and an artifact
  whose `kind` it doesn't know.
- All boards share one version line: a `version` is the same release on every
  board. A release that leaves a board out leaves a gap in what that board sees,
  and its next one is simply higher.
- A release may carry every board or only some. A board or chain that isn't in
  `targets` has no update in that release, so the frontend looks through the
  releases and takes the highest `version` whose `targets` has its own board
  and chain, not simply the newest release. Versions compare number by number,
  a missing number counting as 0.
- A frontend offers a `beta` release only to a unit whose owner chose betas.
  A release counts as a beta when either `channel` or GitHub's pre-release flag
  says so: if the two disagree, beta wins.
- The frontend finds the file among the release's assets by its exact `name`,
  and checks its `size` and `sha256` before it puts it on the LEAF drive. The
  manifest decides nothing on the unit: the OS makes every check in
  [What the OS checks](#what-the-os-checks) on the file itself.

### `xylem-update`

| Command | Does | Answers |
| --- | --- | --- |
| `xylem-update info` | | `key=value` lines, for a frontend; exit 0 |
| `xylem-update status` | | lines for people; a frontend **must not** parse them; exit 0 |
| `xylem-update boot` | init's, after the storage is mounted and before the frontend starts: applies an update file, or confirms a trial | |

`info`'s keys:

| Key | Value |
| --- | --- |
| `slot` | `a` or `b`, the root slot running; `none` on a card with no slots, which takes no update files |
| `chain` | the card's boot chain: `mainline` or `rkuboot` |
| `version` | the running version, as `VERSION_ID` in os-release; empty when the image has none |
| `build` | what the running OS was built from, as `BUILD_ID`; empty when the image doesn't say |
| `state` | `none`; `trial` while an update is on trial; `applying` when a cut left an update half written, which the next start writes again |

`info` without one of its five keys is the OS's bug (`missing-info-key`). A
frontend **must** ignore keys it doesn't know.

The unit's history is `/data/xylem/update/history`: one line per update file
the OS is done with, `ID RESULT VERSION BUILD TIME`. `ID` is the SHA-256 of the
file's `manifest` member, `manifest_sha256` in the release manifest, and
`RESULT` is `confirmed`, `rolled-back` or `gave-up`. A frontend may read it, to
leave out a release the OS would refuse and to say how an update ended. Before
the first update there is no file.

## Installing a Leaf zip

`/usr/sbin/leaf-install` installs the frontend from a zip at the top of the
LEAF drive. `/etc/init.d/leaf` runs it before each start of the frontend, so
a zip a person copies there installs at the next start, with no SSH.

### The zip

- Its name is `Leaf` or `leaf`, anything, `-xylem-BOARD` (BOARD as
  `XYLEM_BOARD`), anything, and `.zip`. Leaf's build names it
  `Leaf-VERSION-xylem-BOARD.zip`; a browser's ` (1)` before `.zip` is fine.
  Files in folders are not looked at.
- Stored or deflated, without zip64: under 65,535 entries and 4 GiB.
- It holds the tree the frontend puts on the LEAF drive, with its release
  file first: `.system/leaf/platforms/BOARD/launcher/xylem-release`.

The release file has one `key=value` per line. The OS ignores keys it
doesn't know.

| Key | Value |
| --- | --- |
| `version` | the frontend's version: shown on the screen, and written into `.umrk/BOARD/release.json` |
| `build` | when the zip was made, in seconds since 1970. The OS orders zips by it. |
| `platform` | the board it is for, as `XYLEM_BOARD` |
| `min_xylem_version` | optional: the oldest xylem it runs on, numbers joined by dots as `VERSION_ID` is |

### Which zip, and what happens to it

A zip is newer when its `build` is higher than the installed frontend's, in
the release file under `.system/leaf/platforms/BOARD/launcher/`; with no such
file, every zip is newer. The running xylem takes a zip when the zip has no
`min_xylem_version`, when `VERSION_ID` is `dev`, or when `VERSION_ID` is
`min_xylem_version` or newer, number by number with a missing number counting
as 0 (`0.10` is newer than `0.9`). A `min_xylem_version` that isn't numbers
joined by dots is never met, except on `dev`, and a xylem whose own version
can't be read takes no zip with `min_xylem_version`.

Of the newer zips the running xylem takes, the OS installs the one with the
highest `build`. Each zip:

| The zip | What the OS does |
| --- | --- |
| installed | deletes it, with the `._` file a Mac leaves beside it |
| the same `build` as the installed frontend | deletes it |
| older | leaves it |
| newer, but `min_xylem_version` is newer than the running xylem | leaves it as it is: not unpacked, not renamed. The screen says which xylem it needs once per zip (name and size, remembered on `/data` for this xylem; once a boot without `/data`); later boots log it in `xylem.log` and start the installed frontend without waiting. With none installed, that screen stays across boots. |
| without a release file for this board, with a `build` that isn't a number, or that doesn't unpack | renames it `NAME.failed`, so it isn't tried again |
| more than the LEAF drive has room for | leaves it; the screen says how much room it needs |
| still being copied (its size changes) | leaves it this time |

Installing replaces `.system/leaf/platforms/BOARD/` whole and each
`Apps/BOARD/NAME.pak` the zip holds, copies the rest of the zip over, and
writes `.umrk/BOARD/release.json`. Nothing else on the LEAF drive changes. A
power cut at any point leaves the frontend that was installed or, finished
at the next start, the new one.

### `min_xylem_version`

It keeps a frontend made for a newer xylem off an older one, for instance
when a frontend put an update file and a zip on the LEAF drive together and
the update was refused or rolled back.

- Leaf's build writes it. A zip without it installs on any xylem, as zips
  made before the key do.
- Images made before the key (beta 1 and beta 1.1) ignore it: there, a zip
  installs at the next start whichever xylem runs then.
- A zip left for a newer xylem stays at the top of the LEAF drive until
  something takes it away: shown on the screen once (remembered on `/data`
  by xylem version, name and size), then logged on later boots so the
  installed frontend starts without waiting. An update file that rolled
  back is in the history and never applied again, and a refused one is
  renamed, so the xylem that zip needs may never come.

### Requesting a zip

To reinstall the same `build` or move to an older one, the frontend writes
the zip's filename to the file named in `LEAF_XYLEM_INSTALL_REQUEST`, makes
it durable (`fsync` the file and its directory), and restarts:

- The file holds one line: the name of a Leaf zip for this board, as
  [above](#installing-a-leaf-zip), at the top of the LEAF drive, without a
  path.
- `/usr/sbin/leaf-install` removes the file before trying, whether the
  install works or not, so it can never loop.
- If the file is empty, names anything else, or names a zip that isn't at the
  top of the LEAF drive, it is removed and ignored, and normal selection runs.
- The named zip still has to pass the `platform` and `min_xylem_version`
  checks. If it fails `min_xylem_version`, the screen is shown even if that
  zip was already remembered on `/data`.
- When it passes, that zip alone is installed on this run, even if a newer
  zip is also on the LEAF drive.
- A newer zip left at the top of the LEAF drive installs at the next start and
  undoes a downgrade, so the frontend moves the others off the top first.
- With `LEAF_XYLEM_INSTALL_REQUEST` unset (no `/data`, or an image before
  the marker), the OS doesn't read a request file.

## Older names

Beta 1 images use these names. A frontend that runs on beta 1 cards reads the
new name first and the older one when the new one is missing.

| Now | Beta 1 |
| --- | --- |
| `/etc/xylem/board` | `/etc/gg/board` |
| `XYLEM_BOARD` | `GG_BOARD` |
| `XYLEM_ROMS_MMC` | `ROMS_MMC` |
| `XYLEM_TOP_CONNECTOR` | `GG_TOP_CONNECTOR` |
| `XYLEM_PA_CARDS` | `PA_CARDS` |
| `XYLEM_SPLASH_TURN` | `GG_SPLASH_TURN` |
| `XYLEM_CABLE` | none: 61 on the Miniloong Pocket 1, 60 on the RG DS Plus |
| `XYLEM_USB_PORT` | none |
| `XYLEM_HDMI_CONNECTOR` | none |
| `VERSION_ID` numbers joined by dots | `beta1`, read as `0.1`: that one value, not a pattern |
| `/run/xylem/xdg/wayland-1` (the compositor's socket) | `/run/gg/xdg/wayland-1`, and `XDG_RUNTIME_DIR` and `WAYLAND_DISPLAY` unset |

The commands (`xylem-radio`, `xylem-display`, `xylem-ssh`), the setup file,
the USB storage mark and `/usr/bin/kmsgrab` have the same names on beta 1.

## Not described yet

A frontend also opens hardware through the kernel, and that isn't part of this
skeleton yet: the input devices of the buttons, the stick, the lid and the touch
screen, the backlight, the light ring, the rumble motor, the battery, the clock's
alarm and sleep itself. Their names are those of the board's kernel and device
tree. Leaf keeps a table of them for each board.

## Change procedure

`xylem-os-1` is a skeleton. It freezes when beta 2, the first release built
from xylem's own tree, ships, except the update file's format 1, which is
fixed from beta 1.1 on (see [The update file](#the-update-file)). Until then:

1. Change this file first.
2. Update `fixtures.json` and, if a rule changed, its reader in
   `validate_fixtures.py`, then run
   `python3 contracts/xylem-os/scripts/validate_fixtures.py`.
3. A new rejection reason gets a fixture naming it and a row in this file.
4. A xylem pull request that changes an interface here comes with a companion
   change to this file.

Once frozen, a breaking change is `xylem-os-2`, never a change to version 1.

## Related

- [`../contracts/xylem-os/fixtures.json`](../contracts/xylem-os/fixtures.json): the fixture set
- [`content-paks.md`](content-paks.md): `STORE-CONTENT-1`'s `BOARD-xylem` platform ids
- [`../contracts/leaf-services/README.md`](../contracts/leaf-services/README.md): `PATH-2`, Leaf's runtime paths
