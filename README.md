# Miscellaneous Scripts

A collection of standalone utilities and experiments.

## Script recommendations

**Keep** scripts that offer a distinct capability at low maintenance cost.
**Keep if used** when the script serves a specific workflow or has an adequate
replacement for most uses.

| Script | Recommendation | Assessment |
| --- | --- | --- |
| `count_html_tags.py` | Keep | A dependency-free parser-based counter for closing and self-closing tags. |
| `envf2sh` | Keep | Converts environment files to shell exports, with named variable expansion and literal treatment of command substitutions. |
| `firefox_list_tabs.py` | Keep | Recovers tab titles and URLs from saved Firefox sessions, even when the browser cannot open them. |
| `show-attached-ipv4` | Keep | Gives scripts one address-per-line output format across Linux and macOS/BSD. |
| `shcrabble` | Keep | A playable crossword tile game for one to four players using POSIX `sh` and a local dictionary. |
| `shtee` | Keep | Fans one input stream out to multiple shell commands and collects their output in argument order. That combination is awkward to reproduce with ordinary `tee`. |
| `urxvt-cursor-style` | Keep | Provides a readable interface to a cursor-style escape sequence supported by multiple terminal emulators. |
| `which-interpreter` | Keep | A small polyglot experiment worth keeping as a reference. |
| `xres2palette` | Keep | Converts Xresources colors into a colon-separated palette for reuse outside X11. |
| `alsaunmute` | Keep if used | Retain where the custom ALSA config or init file matters; otherwise use `alsactl init` directly. |
| `betty_readme_gen` | Keep if used | Retain for projects that generate Markdown from Betty-style C comments. |
| `catimg-slideshow.sh` | Keep if used | Retain for recursive, timed terminal slideshows; `catimg` alone covers individual images. |
| `finddups.py` | Keep if used | Retain if callers need its checksum-grouped output. `fdupes` covers interactive duplicate-file searches. |
| `get_xterm_title` | Keep if used | Retain for shell integrations that query the current xterm title. |
| `home-user-bindmount-generator` | Keep if used | Retain on hosts with the `/users` to `/home` layout. Check systemd generator installations before retiring it. |
| `lesspipe` | Keep if used | Retain if a custom `LESSFILTER` or `lessfile` setup depends on it; a packaged `lesspipe` covers common file previews. |
| `mouse.zsh` | Keep if used | Retain where ZLE depends on the X selection or GPM integration. Verify the bindings on the target setup before adopting changes. |
| `note` | Keep if used | Retain for a timestamped plain-text note workflow. Preserve the notes directory if switching tools. |
| `urxvt-set-font` | Keep if used | Retain where rxvt-unicode font changes are bound to a shortcut or used interactively. |
| `urxvtcd` | Keep if used | Retain if launchers expect on-demand `urxvtd` startup; call `urxvtc` directly if the daemon is already managed. |
| `video-dl.sh` | Keep if used | Retain if callers need custom input/output descriptors or per-URL logging. `yt-dlp --batch-file` covers ordinary URL lists. |
| `vtcolorize` | Keep if used | Retain where a Linux virtual console shares an Xresources palette. |

## Playing shcrabble

Run `./shcrabble 2` for two players or `./shcrabble` for solo practice.
It uses `/usr/share/dict/words` by default. Supply your own list with
`./shcrabble -d words.txt 2`; the file should have one playable word per
line. For the opening move, `play CAT 7 8 H` places `CAT` horizontally
across the center if you have the tiles. Enter `help` for exchanges,
passing, and blank tiles.

Scoring includes cross words, letter and word premiums, and a 50-point
bonus for using all seven tiles in one turn. The game ends when a player
empties their rack with the bag empty, or after six consecutive scoreless
turns.

## Behavior changes worth noting

- `envf2sh` and `note` use Python 3 and the standard library. `envf2sh`
  preserves unescaped `$NAME` and `${NAME}` references for expansion when
  the output is sourced. Single-quoted values stay literal.
  `note` accepts legacy timestamp filenames and uses microseconds for new notes.
- `finddups.py` prints SHA-256 checksums in place of MD5. It reports content
  matches and leaves the files in place.
- `lessfile` remains available as a symlink or renamed copy of `lesspipe`.
  Setup falls back to pipe mode with upstream less versions below 606 because
  their LESSCLOSE handling can interpolate unquoted filenames.
  [Upstream fix](https://github.com/gwsw/less/commit/c6ac6de49698be84d264a0c4c0c40bb870b10144)
- `home-user-bindmount-generator` defaults to the original `pat` user and
  `/etc/skel`. Set `HOME_BIND_USER` and `HOME_BIND_SKEL` to override them.
  Systemd mount names use `systemd-escape --path --suffix=mount`.
  [systemd mount units](https://www.freedesktop.org/software/systemd/man/latest/systemd.mount.html)
- `video-dl.sh` downloads URLs sequentially to completion, prefers `yt-dlp`,
  accepts a final URL without a trailing newline and returns a failure status
  if any download failed.
- `shtee` streams identical input to concurrent shell commands and prints their
  collected output in argument order. A command can stop reading without
  cutting off the other commands.
- `which-interpreter` retains its original polyglot code. Python currently
  warns about invalid escape sequences; changing its shared syntax would
  require broader interpreter compatibility testing.

## Running the checks

The regression suite uses temporary fixtures and command mocks. The compressed
Firefox session check requires the optional `lz4` package.

```sh
python3 -B -m unittest discover -s tests -v
```

To include compressed Firefox sessions using an isolated environment:

```sh
uv run --no-project --python 3.13 --with lz4 python -B -m unittest discover -s tests -v
```

Live ALSA devices, systemd boot mounts, X11 clipboard/mouse events, actual
terminal emulator launches, console palette changes, image rendering and
network video downloads still require the corresponding target environments.
Tests of those integrations used fixtures or mocked commands.
