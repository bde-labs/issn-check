import hashlib
import os
import random
import subprocess
import sys
import unittest
from unittest import mock

from issn_check import cli


class CliTests(unittest.TestCase):
    def run_cli(self, *args, module='issn_check', env=None):
        return subprocess.run([sys.executable, '-B', '-m', module, *args],
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env)

    def assert_result(self, result, code, out=b'', err=b''):
        self.assertEqual((result.returncode, result.stdout, result.stderr), (code, out, err))

    def run_mocked(self, reads, mode=0o100644, open_error=None, path='file'):
        output = mock.Mock()
        with mock.patch.object(sys, 'argv', ['issn-check', path]), \
             mock.patch.object(sys, 'stdout', output), \
             mock.patch.object(cli.os, 'lstat', return_value=mock.Mock(st_mode=mode)), \
             mock.patch.object(cli.os, 'open', side_effect=open_error, return_value=123) as opener, \
             mock.patch.object(cli.os, 'read', side_effect=reads), \
             mock.patch.object(cli.os, 'close'):
            code = cli.main()
        return code, ''.join(call.args[0] for call in output.write.call_args_list), opener

    def assert_bytes(self, raw, expected):
        code, out, _ = self.run_mocked([raw, b''])
        self.assertEqual((code, out), (0 if expected.startswith('issn ') else 1, expected + '\n'))

    def test_help_exact_two_lines(self):
        for arg in ('-h', '--help'):
            self.assert_result(self.run_cli(arg), 0, b'issn-check reads one saved ISSN file.\nusage: issn-check FILE\n')

    def test_help_ignores_columns(self):
        for columns in ('40', '200'):
            env = {'COLUMNS': columns}
            self.assert_result(self.run_cli('--help', env=env), 0, b'issn-check reads one saved ISSN file.\nusage: issn-check FILE\n')

    def test_help_with_extra_argument_is_usage(self):
        self.assert_result(self.run_cli('-h', 'samples/clean.txt'), 2, err=b'usage arguments\n')

    def test_usage_no_arguments(self):
        self.assert_result(self.run_cli(), 2, err=b'usage arguments\n')

    def test_usage_two_paths(self):
        self.assert_result(self.run_cli('samples/clean.txt', 'missing'), 2, err=b'usage arguments\n')

    def test_usage_unknown_flag(self):
        self.assert_result(self.run_cli('--unknown'), 2, err=b'usage arguments\n')

    def test_usage_newline_in_argument(self):
        self.assert_result(self.run_cli('-bad\nargument'), 2, err=b'usage arguments\n')

    def test_dash_filename_is_not_a_flag(self):
        self.assert_result(self.run_cli('-x'), 2, err=b'usage arguments\n')
        with mock.patch.object(sys, 'argv', ['issn-check', '-']), mock.patch.object(sys, 'stdout') as out, \
             mock.patch.object(cli.os, 'lstat', side_effect=OSError):
            self.assertEqual(cli.main(), 1)
            self.assertEqual(''.join(c.args[0] for c in out.write.call_args_list), 'error unreadable\n')

    def test_module_issn_check(self):
        self.assert_result(self.run_cli('samples/clean.txt'), 0, b'issn 0317-8471\n')

    def test_module_issn_check_cli(self):
        self.assert_result(self.run_cli('samples/clean.txt', module='issn_check.cli'), 0, b'issn 0317-8471\n')

    def test_cli_file_guard(self):
        result = subprocess.run([sys.executable, '-B', 'issn_check/cli.py', 'samples/clean.txt'], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.assert_result(result, 0, b'issn 0317-8471\n')

    def test_missing_path(self):
        self.assert_result(self.run_cli('missing-path'), 1, b'error unreadable\n')

    def test_directory_path(self):
        self.assert_result(self.run_cli('samples'), 1, b'error unreadable\n')

    def test_symlink_path(self):
        code, out, opener = self.run_mocked([], mode=0o120777)
        self.assertEqual((code, out), (1, 'error symlink\n'))
        opener.assert_not_called()

    def test_oserror_is_unreadable(self):
        code, out, _ = self.run_mocked([], open_error=OSError())
        self.assertEqual((code, out), (1, 'error unreadable\n'))
        code, out, _ = self.run_mocked([OSError()])
        self.assertEqual((code, out), (1, 'error unreadable\n'))

    def test_sixty_five_bytes_too_large(self):
        self.assert_bytes(b'A' * 65, 'error too-large')

    def test_sixty_four_bytes_are_parsed(self):
        self.assert_bytes(b'A' * 64, 'error bad-char')

    def test_short_reads_that_sum_past_cap(self):
        code, out, _ = self.run_mocked([b'A' * 32, b'A' * 33])
        self.assertEqual((code, out), (1, 'error too-large\n'))

    def test_published_hyphen_and_plain(self):
        for raw in (b'0317-8471\n', b'03178471'):
            self.assert_bytes(raw, 'issn 0317-8471')

    def test_published_x_is_bad_check(self):
        self.assert_bytes(b'0317-847X\n', 'error bad-check')
        for char in b'023456789X':
            self.assert_bytes(b'0317847' + bytes([char]), 'error bad-check')
        self.assert_bytes(b'03178471', 'issn 0317-8471')

    def test_remainder_one_capital_x(self):
        for raw in (b'3317-847X', b'3317847X'):
            self.assert_bytes(raw, 'issn 3317-847X')
        self.assert_bytes(b'3317-8471', 'error bad-check')

    def test_remainder_zero_digit_zero(self):
        for raw in (b'0017-8470', b'00178470'):
            self.assert_bytes(raw, 'issn 0017-8470')

    def test_zero_sum(self):
        for raw in (b'0000-0000', b'00000000'):
            self.assert_bytes(raw, 'issn 0000-0000')
        self.assert_bytes(b'00000001', 'error bad-check')

    def test_remainder_two_digit_nine(self):
        for raw in (b'0000-0019', b'00000019'):
            self.assert_bytes(raw, 'issn 0000-0019')
        self.assert_bytes(b'00000010', 'error bad-check')

    def test_second_hyphen_is_bad_char(self):
        for raw in (b'0317--471', b'0317-8471-'):
            self.assert_bytes(raw, 'error bad-char')

    def test_hyphen_position_is_bad_length(self):
        for raw in (b'03178-471', b'-03178471', b'03178471-'):
            self.assert_bytes(raw, 'error bad-length')

    def test_x_in_the_base_is_bad_length(self):
        for raw in (b'X3178471', b'031X-8471'):
            self.assert_bytes(raw, 'error bad-length')

    def test_short_and_long_and_empty(self):
        for raw in (b'0317-847', b'0317847', b'031784711', b'0317-84711', b'', b'-'):
            self.assert_bytes(raw, 'error bad-length')

    def test_lone_line_feed_is_bad_length(self):
        self.assert_bytes(b'\n', 'error bad-length')

    def test_one_trailing_line_feed_is_removed(self):
        for raw in (b'0317-8471\n', b'0317-8471'):
            self.assert_bytes(raw, 'issn 0317-8471')

    def test_carriage_return_and_second_line_feed(self):
        for raw in (b'0317-8471\r\n', b'0317-8471\n\n'):
            self.assert_bytes(raw, 'error bad-char')

    def test_space_lowercase_x_and_leading_word(self):
        for raw in (b'0317 8471', b'0317847x', b'0317-847x', b'ISSN 0317-8471'):
            self.assert_bytes(raw, 'error bad-char')

    def test_other_disallowed_bytes(self):
        for raw in (b'\t', b'A', '\uff10'.encode('utf-8'), b'\xef\xbb\xbf0317-8471'):
            self.assert_bytes(raw, 'error bad-char')

    def test_samples_match_md5(self):
        for path, file_hash, output_hash, code in (
            ('samples/clean.txt', 'cf18ed37386adeb477431540f5c21947', 'cd28a4e5a9cf6f291811fe598cfaad46', 0),
            ('samples/failing.txt', 'ca69710021f9db59ab5f81c789f20fc4', 'de7b50bd37fe82697068743acd95f631', 1),
        ):
            with open(path, 'rb') as source:
                self.assertEqual(hashlib.md5(source.read()).hexdigest(), file_hash)
            result = self.run_cli(path)
            self.assertEqual((result.returncode, result.stderr, hashlib.md5(result.stdout).hexdigest()), (code, b'', output_hash))

    def test_fuzz_stays_in_the_closed_set(self):
        rng = random.Random(3113)
        errors = {'error too-large', 'error bad-char', 'error bad-length', 'error bad-check'}
        for _ in range(4000):
            raw = bytes(rng.randrange(256) for _ in range(rng.randrange(65)))
            result = cli.check_bytes(raw)
            if result not in errors:
                body = raw.removesuffix(b'\n').replace(b'-', b'').decode('ascii')
                self.assertEqual(result, 'issn ' + body[:4] + '-' + body[4:])
        for _ in range(1000):
            base = ''.join(str(rng.randrange(10)) for _ in range(7))
            last = rng.choice('0123456789X')
            body = base + last
            raw = (body[:4] + '-' + body[4:] if rng.randrange(2) else body).encode('ascii')
            if rng.randrange(2):
                raw += b'\n'
            remainder = sum(int(d) * w for d, w in zip(base, range(8, 1, -1))) % 11
            expected = '0' if remainder == 0 else ('X' if remainder == 1 else str(11 - remainder))
            result = cli.check_bytes(raw)
            self.assertEqual(result, 'issn ' + body[:4] + '-' + body[4:] if last == expected else 'error bad-check')


if __name__ == '__main__':
    unittest.main()
