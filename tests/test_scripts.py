"""Regression checks using disposable fixtures; no personal data is accessed."""

import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import unittest

ROOT = Path(__file__).resolve().parents[1]


class Scripts(unittest.TestCase):
    def setUp(self):
        self.tempdir = tempfile.TemporaryDirectory(prefix='misc-scripts-')
        self.addCleanup(self.tempdir.cleanup)
        self.work = Path(self.tempdir.name)
        self.bin = self.work / 'bin'
        self.bin.mkdir()
        self.env = dict(os.environ, PATH=f'{self.bin}{os.pathsep}{os.environ["PATH"]}',
                        HOME=str(self.work), TMPDIR=str(self.work))
        for key in (
            'ALSA_CONFIG_PATH', 'ALSACTL_INITFILE', 'BASH_ENV', 'CDPATH', 'CLIENT_STATUS',
            'DEBUG', 'DEBUGOPTS', 'DEBUG_OPTS', 'ENV',
            'HOME_BIND_USER', 'HOME_BIND_SKEL', 'LESSFILE_NAME', 'LESSFILTER',
            'NOTE_DIR', 'NOTE_TIME_FMT', 'player_count', 'XDG_DATA_HOME',
            'YTDL_IN', 'YTDL_OUT', 'YTDL_LOG',
        ):
            self.env.pop(key, None)

    def fixture(self, name, contents):
        file = self.work / name
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(contents, encoding='utf-8')
        return file

    def mock_command(self, name, script):
        command = self.fixture(f'bin/{name}', '#!/bin/sh\n' + script)
        command.chmod(0o700)

    def run_script(self, name, *args, data='', expected=0, env=None):
        path = Path(name)
        if not path.is_absolute():
            path = ROOT / path
        command = [str(path)]
        with path.open('rb') as stream:
            if b'python3' in stream.readline():
                command.insert(0, sys.executable)
        result = subprocess.run([*command, *map(str, args)], input=data, text=True,
                                capture_output=True, cwd=self.work, timeout=15,
                                env=self.env | (env or {}))
        self.assertEqual(result.returncode, expected, result.stderr)
        return result.stdout

    def test_count_html_tags(self):
        file = self.fixture('some file.html', '<p>one</p><br/>')
        self.assertEqual(self.run_script('count_html_tags.py', data='<p>x</p>'), '1\n')
        self.assertEqual(self.run_script('count_html_tags.py', file, file).splitlines(),
                         [f'2 {file}', f'2 {file}'])
        self.assertIn('0 missing', self.run_script('count_html_tags.py', file, 'missing', expected=1))

    def test_finddups(self):
        self.fixture('files/a', 'duplicate')
        self.fixture('files/nested/b', 'duplicate')
        self.fixture('files/c', 'different')
        os.mkfifo(self.work / 'files/fifo')
        self.assertEqual(self.run_script('finddups.py', 'files'), '')
        output = self.run_script('finddups.py', '-r', 'files', 'files/a')
        self.assertIn('files/a\nfiles/nested/b\n', output)
        self.assertNotIn('files/c', output)
        self.run_script('finddups.py', 'missing', expected=1)

    def test_finddups_resolves_parent_after_symlink(self):
        self.fixture('other/a', 'duplicate')
        self.fixture('files/a', 'duplicate')
        self.fixture('a', 'different')
        self.fixture('files/nested/entry', '')
        (self.work / 'link').symlink_to('files/nested')
        output = self.run_script('finddups.py', 'a', 'other/a', 'link/../a', 'files/a')
        self.assertEqual(output.splitlines()[1:], ['link/../a', 'other/a'])

    def test_firefox_json(self):
        session = {'windows': [{'tabs': [
            {'index': 2, 'entries': [{'url': 'old'}, {'title': 'Example', 'url': 'https://example.com'}]},
            {'index': 0, 'entries': []},
        ]}]}
        file = self.fixture('recovery.js', json.dumps(session))
        self.assertEqual(self.run_script('firefox_list_tabs.py', '-f', file),
                         'Example (https://example.com)\n')

    @unittest.skipUnless(importlib.util.find_spec('lz4'), 'optional lz4 package is missing')
    def test_firefox_jsonlz4(self):
        from lz4.block import compress

        file = self.work / 'recovery.jsonlz4'
        data = {'windows': [{'tabs': [{'index': 1, 'entries': [{'url': 'https://example.com'}]}]}]}
        file.write_bytes(b'mozLz40\0' + compress(json.dumps(data).encode()))
        self.assertEqual(self.run_script('firefox_list_tabs.py', '%s | %s', '-f', file),
                         'https://example.com | https://example.com\n')
        file.write_bytes(b'mozLz40\0garbage')
        self.run_script('firefox_list_tabs.py', '-f', file, expected=1)

    def test_firefox_uses_next_valid_session_in_profile(self):
        profile = '.mozilla/firefox/example.default'
        self.fixture(f'{profile}/sessionstore-backups/recovery.jsonlz4', 'invalid')
        self.fixture(f'{profile}/sessionstore.js', '{"windows":{} }')
        self.fixture(f'{profile}/sessionstore-backups/previous.js', (
            '{"windows":[{"tabs":[{"entries":[{"url":"https://example.com"}]}]}]}'
        ))
        self.assertEqual(self.run_script('firefox_list_tabs.py'),
                         'https://example.com (https://example.com)\n')

    def test_lesspipe_fallback_and_cleanup(self):
        original = self.fixture('input with spaces', 'original\n')
        self.mock_command('filter', 'printf partial; exit 1\n')
        env = {'LESSFILTER': str(self.bin / 'filter')}
        self.assertEqual(self.run_script('lesspipe', original, env=env), 'original\n')
        self.assertEqual(self.run_script('lesspipe', '-', data='stdin\n', env=env), 'stdin\n')
        self.run_script('lesspipe', original, original, env=env)
        self.assertTrue(original.exists())
        link = self.work / 'lessfile'
        link.symlink_to(ROOT / 'lesspipe')
        self.run_script(link, original, original, expected=1, env=env)
        self.assertTrue(original.exists())
        output = Path(self.run_script(link, original, env=env).strip())
        self.assertEqual(output.read_text(), 'original\n')
        self.run_script(link, original, output, env=env)
        self.assertFalse(output.exists())
        self.mock_command('filter', 'printf transformed\n')
        self.assertEqual(self.run_script('lesspipe', original, env=env), 'transformed')

    @unittest.skipUnless(shutil.which('less'), 'less is missing')
    def test_less_integration_with_quoted_filename(self):
        original = self.fixture("file with 'quote'", 'original')
        link = self.work / 'lessfile'
        link.symlink_to(ROOT / 'lesspipe')
        self.mock_command('filter', 'printf transformed\n')
        env = self.env | {'LESSFILTER': str(self.bin / 'filter'), 'SHELL': '/bin/sh'}
        for script in (ROOT / 'lesspipe', link):
            result = subprocess.run(
                ['sh', '-c', 'eval "$("$1")"; less "$2"', 'sh', str(script), str(original)],
                env=env, text=True, capture_output=True, timeout=10, check=True,
            )
            self.assertEqual(result.stdout, 'transformed')
            self.assertFalse(list(self.work.glob('misc-lessfile-*')))

    def test_envf2sh_literal_values(self):
        source = self.run_script('envf2sh', data=(
            '# comment\nFOO="hello world"\nEMPTY=\nCMD=$(touch marker)\n'
            'MULTI=one\\\ntwo\n'))
        shell = subprocess.run(['sh'], input=source + 'printf "%s|%s|%s|%s" "$FOO" "$EMPTY" "$CMD" "$MULTI"\n',
                               text=True, capture_output=True, cwd=self.work, check=True)
        self.assertEqual(shell.stdout, 'hello world||$(touch marker)|onetwo')
        self.assertFalse((self.work / 'marker').exists())
        self.run_script('envf2sh', data='bad key=value\n', expected=1)

    def test_envf2sh_expands_only_unescaped_named_variables(self):
        source = self.run_script('envf2sh', data=(
            'BASE="$HOME/some folder"\n'
            'BIN=$BASE/bin:${HOME}/other\n'
            "TEXT='$BASE'\"/$HOME\" # comment\n"
            'COMMAND=$(printf "%s" "$HOME")\n'
            'ESCAPED="\\$HOME"\n'
        ))
        result = subprocess.run(
            ['sh'], input=source + 'printf "%s\\n" "$BIN" "$TEXT" "$COMMAND" "$ESCAPED"\n',
            env=self.env | {'HOME': '/home/example'}, text=True, capture_output=True, check=True,
        )
        self.assertEqual(result.stdout.splitlines(), [
            '/home/example/some folder/bin:/home/example/other',
            '$BASE//home/example',
            '$(printf "%s" "$HOME")',
            '$HOME',
        ])

    def test_note_legacy_files_and_safe_clear(self):
        directory = self.work / 'notes'
        directory.mkdir()
        original = self.fixture('notes/2020-01-02T03:04:05', 'legacy note\n')
        keep = self.fixture('notes/other.txt', 'unrelated\n')
        (directory / 'folder').mkdir()
        (directory / '2020-01-02T03:04:06').symlink_to(keep)
        env = {'NOTE_DIR': str(directory)}
        self.assertIn('legacy note', self.run_script('note', 'print', env=env))
        self.run_script('note', 'new', data='new content\n', env=env)
        self.assertIn('new content', self.run_script('note', 'search', 'CONTENT', env=env))
        self.run_script('note', 'remove', '0', data='y\n', env=env)
        self.assertFalse(original.exists())
        self.run_script('note', 'clear', data='yes\n', env=env)
        self.assertEqual(keep.read_text(), 'unrelated\n')
        self.assertTrue((directory / 'folder').is_dir())
        self.assertTrue((directory / '2020-01-02T03:04:06').is_symlink())

    def test_betty_patterns_and_output(self):
        self.fixture('source/my_file.c', '/**\n * my_func - description\n */\n')
        self.fixture('source/other.txt', 'other')
        output = self.run_script('betty_readme_gen', '-s', '@(*.c|*.h)', 'source')
        self.assertEqual(output, '* **my\\_file.c**\n  * my\\_func - description\n')
        self.run_script('betty_readme_gen', '-x', '-s', '\\.c$', '-o', 'README.md', 'source')
        self.assertEqual((self.work / 'source/README.md').read_text(), output)
        self.run_script('betty_readme_gen', '-x', '-s', '[', 'source', expected=2)

    def test_video_download_eof_and_failure(self):
        self.mock_command('yt-dlp', 'printf "%s\\n" "$@"\ncase "$*" in *fail*) exit 1;; esac\n')
        self.run_script('video-dl.sh', '--fixture', 'downloads', data='first\nfail',
                        expected=1, env={'YTDL_LOG': 'log.txt'})
        log = (self.work / 'downloads/log.txt').read_text()
        self.assertIn('Success first', log)
        self.assertIn('Failure fail', log)
        self.assertEqual(log.count('Starting'), 2)

    def test_video_download_ignores_cdpath(self):
        (self.work / 'elsewhere/downloads').mkdir(parents=True)
        self.mock_command('yt-dlp', 'touch downloaded\n')
        self.run_script('video-dl.sh', 'downloads', data='url\n',
                        env={'CDPATH': str(self.work / 'elsewhere')})
        self.assertTrue((self.work / 'downloads/downloaded').is_file())
        self.assertFalse((self.work / 'elsewhere/downloads/downloaded').exists())

    def test_shtee_early_reader_and_failure(self):
        output = self.run_script('shtee', 'head -n 1', 'cat', data='first\nsecond\n')
        self.assertEqual(output, 'first\nfirst\nsecond\n')
        self.run_script('shtee', 'exit 7', 'cat', data='text\n', expected=1)

    def test_shtee_delivers_input_before_eof(self):
        commands = ['IFS= read -r line && printf "%s\\n" "$line" > observed', 'cat']
        with subprocess.Popen([ROOT / 'shtee', *commands], stdin=subprocess.PIPE,
                              stdout=subprocess.PIPE, cwd=self.work, env=self.env) as child:
            try:
                child.stdin.write(b'first\n')
                child.stdin.flush()
                deadline = time.monotonic() + 5
                observed = self.work / 'observed'
                while not observed.exists() and time.monotonic() < deadline:
                    time.sleep(0.01)
                self.assertTrue(observed.exists(), 'reader did not receive input before EOF')
                output, _ = child.communicate(b'second\n', timeout=5)
                self.assertEqual(child.returncode, 0)
            finally:
                if child.poll() is None:
                    child.terminate()
                    child.communicate(timeout=5)
        self.assertEqual(observed.read_text(), 'first\n')
        self.assertEqual(output, b'first\nsecond\n')

    def test_terminal_output(self):
        for index, style in enumerate(('block', 'underline', 'bar')):
            self.assertEqual(self.run_script('urxvt-cursor-style', style),
                             f'\x1b[{index * 2 + 1} q')
            self.assertEqual(self.run_script('urxvt-cursor-style', '+b', style),
                             f'\x1b[{index * 2 + 2} q')
        self.assertEqual(self.run_script('urxvt-set-font', 'Mono', '12'), '\x1b]50;xft:Mono-12\x07')
        self.run_script('urxvt-set-font', 'bad\x07font', expected=2)

    def test_palette(self):
        data = 'color10:#ffffff\n*.color2 : #000000\n*color0: #123456\n'
        self.assertEqual(self.run_script('xres2palette', data=data), '#123456:#000000:#ffffff\n')
        self.mock_command('tput', 'printf "%s\\n" "$*"\n')
        self.assertEqual(self.run_script('vtcolorize', '-n', data='color0:#ff0080\n'),
                         'initc 0 1000 0 502\n')
        self.assertEqual(self.run_script('vtcolorize', data='color1:#ffffff\n'),
                         'initc 1 1000 1000 1000\nclear\n')
        self.assertEqual(self.run_script('vtcolorize', '-r'), 'oc\n')

    def test_alsa_and_ip(self):
        self.mock_command('alsactl', 'printf "%s\\n" "$@"\n')
        self.assertEqual(self.run_script('alsaunmute', '0', env={'ALSA_CONFIG_PATH': '/custom'}).splitlines(),
                         ['--env', 'ALSA_CONFIG_PATH=/custom', '--initfile=/usr/share/alsa/init/00main', 'init', '0'])
        self.mock_command('ip', 'printf "%s\\n" "1: lo inet 127.0.0.1/8 scope host" "2: eth0 inet 192.0.2.1/24 scope global"\n')
        self.assertEqual(self.run_script('show-attached-ipv4'), '127.0.0.1\n192.0.2.1\n')

    def test_urxvt_daemon_retry(self):
        self.mock_command('urxvtc', 'test -e "$HOME/started" && exit 0; exit "${CLIENT_STATUS:-2}"\n')
        self.mock_command('urxvtd', 'touch "$HOME/started"\n')
        self.run_script('urxvtcd', env={'CLIENT_STATUS': '1'}, expected=1)
        self.assertFalse((self.work / 'started').exists())
        self.run_script('urxvtcd')
        self.assertTrue((self.work / 'started').exists())

    def test_catimg_slideshow_failure_and_paths(self):
        self.fixture('images/a b', '')
        self.fixture('images/sub/c', '')
        self.mock_command('catimg', 'printf "%s\\n" "$@"; exit 1\n')
        self.assertEqual(self.run_script('catimg-slideshow.sh', '-d', '0', 'images', expected=1),
                         'images/a b\nimages/sub/c\n')
        (self.work / 'empty').mkdir()
        self.run_script('catimg-slideshow.sh', 'empty', expected=1)

    def test_bindmount_generator(self):
        skel = self.work / 'skel'
        skel.mkdir()
        (skel / '.config').mkdir()
        (skel / 'foo-bar').mkdir()
        (skel / 'linked').symlink_to(skel / 'foo-bar', target_is_directory=True)
        self.mock_command('systemd-escape', r'''test "$1" = --path && test "$2" = --suffix=mount || exit 2
printf '%s.mount\n' "$(printf '%s' "$3" | sed 's@^/@@;s@-@\\x2d@g;s@/@-@g')"
''')
        output = self.work / 'generator'
        self.run_script('home-user-bindmount-generator', output,
                        env={'HOME_BIND_USER': 'test', 'HOME_BIND_SKEL': str(skel)})
        self.assertIn('Where=/home/test/.config', (output / 'home-test-.config.mount').read_text())
        unit = output / r'home-test-foo\x2dbar.mount'
        self.assertIn('What=/users/test/foo-bar', unit.read_text())
        self.assertIn('Options=rbind,nofail\n', unit.read_text())
        self.assertEqual((output / 'multi-user.target.wants' / unit.name).resolve(), unit.resolve())
        self.assertFalse((output / 'home-test-linked.mount').exists())

    def test_shcrabble_connects_and_checks_cross_words(self):
        dictionary = self.fixture('words', 'CAT\nDOG\nHAT\nETR\nETS\nCE\nTS\n')
        self.mock_command('awk', 'cat >/dev/null; printf "%s\\n" CATERS_HITDOGZQQ\n')
        output = self.run_script('shcrabble', '-d', dictionary, '2', data=(
            'play CAT 1 1 H\nplay CAT 7 8 H\n'
            'play DOG 2 2 H\nplay HAT 8 7 V\n'
            'play ETR 7 9 H\nplay ETS 7 9 H\n'
        ))
        self.assertIn('The opening word must cover the center.', output)
        self.assertIn('The play must connect to a tile on the board.', output)
        self.assertIn('Word is not in the dictionary: TR', output)
        self.assertIn('Player 1 played for 10 points', output)
        self.assertIn('Player 2 played for 6 points', output)
        self.assertIn('Player 1 played for 13 points (total 23)', output)

    def test_shcrabble_scores_blank_bingo_and_rack_penalties(self):
        dictionary = self.fixture('words', 'retains\n')
        self.mock_command('awk', 'cat >/dev/null; printf "%s\\n" RETA_NSQZJXK_A\n')
        output = self.run_script('shcrabble', '-d', dictionary, '2',
                                 data='play RETA?INS 5 8 H\n')
        self.assertIn('Player 1 played for 62 points', output)
        self.assertIn('Player 1, final score 104', output)
        self.assertIn('Player 2, final score -42', output)
        self.assertIn('Player 1 wins.', output)

    def test_shcrabble_exchanges_and_ends_after_six_scoreless_turns(self):
        dictionary = self.fixture('words', 'CAT\n')
        self.mock_command('awk', '''
IFS= read -r bag
if [ "${#bag}" -eq 100 ]; then
  printf '%s\\n' ABCDEFGHIJKLMN
else
  printf '%s\\n' "$bag"
fi
''')
        output = self.run_script('shcrabble', '-d', dictionary,
                                 data='exchange A\n' + 'pass\n' * 6)
        self.assertIn('Player 1 exchanged tiles (1).', output)
        self.assertIn('Rack BCDEFGH, Bag 7', output)
        self.assertEqual(output.count('Player 1 passed.'), 5)
        self.assertIn('Player 1, final score -19', output)

    @unittest.skipUnless(shutil.which('zsh'), 'zsh is missing')
    def test_mouse_toggle(self):
        command = f'source "{ROOT / "mouse.zsh"}"; zle-toggle-mouse 1; print -r -- "$ZLE_USE_MOUSE"; zle-toggle-mouse 0; print -r -- "${{ZLE_USE_MOUSE:-off}}"'
        result = subprocess.run(['zsh', '-f', '-c', command], text=True, capture_output=True,
                                env=self.env | {'TERM': 'xterm', 'ZSH_X_COPY_PASTING': '0'},
                                timeout=5, check=True)
        self.assertEqual(result.stdout, '1\noff\n')

    def test_which_interpreter(self):
        for interpreter in ('sh', 'bash', 'zsh', 'dash', 'python3', 'ruby', 'perl', 'node', 'tclsh', 'csh', 'tcsh'):
            if shutil.which(interpreter):
                with self.subTest(interpreter=interpreter):
                    result = subprocess.run([interpreter, str(ROOT / 'which-interpreter')],
                                            text=True, capture_output=True, env=self.env,
                                            timeout=5, check=True)
                    self.assertTrue(result.stdout.strip())

    def test_xterm_title_validation(self):
        self.run_script('get_xterm_title', env={'DISPLAY': '', 'TERM': 'xterm'}, expected=1)


if __name__ == '__main__':
    unittest.main()
