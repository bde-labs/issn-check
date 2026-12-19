import os
import sys


def check_bytes(raw: bytes) -> str:
    if len(raw) > 64:
        return 'error too-large'
    if raw.endswith(b'\n'):
        raw = raw[:-1]
    if any(not (48 <= byte <= 57 or byte in (45, 88)) for byte in raw):
        return 'error bad-char'
    if raw.count(b'-') >= 2:
        return 'error bad-char'
    if b'-' in raw and raw.index(b'-') != 4:
        return 'error bad-length'
    body = raw.replace(b'-', b'')
    if len(body) != 8 or any(not 48 <= byte <= 57 for byte in body[:7]):
        return 'error bad-length'
    remainder = sum((byte - 48) * weight for byte, weight in zip(body[:7], range(8, 1, -1))) % 11
    digit = 0 if remainder == 0 else 11 - remainder
    expected = 88 if digit == 10 else 48 + digit
    if body[7] != expected:
        return 'error bad-check'
    return 'issn ' + body[:4].decode('ascii') + '-' + body[4:].decode('ascii')


def main() -> int:
    args = sys.argv[1:]
    if len(args) == 1 and args[0] in ('-h', '--help'):
        print('issn-check reads one saved ISSN file.\nusage: issn-check FILE')
        return 0
    if len(args) != 1 or (args[0].startswith('-') and args[0] != '-'):
        print('usage arguments', file=sys.stderr)
        return 2
    try:
        info = os.lstat(args[0])
        if info.st_mode & 0o170000 == 0o120000:
            print('error symlink')
            return 1
        fd = os.open(args[0], os.O_RDONLY | os.O_NOFOLLOW)
        try:
            raw = b''
            while len(raw) < 65:
                chunk = os.read(fd, 65 - len(raw))
                if not chunk:
                    break
                raw += chunk
        finally:
            os.close(fd)
    except OSError:
        print('error unreadable')
        return 1
    result = check_bytes(raw)
    print(result)
    return 0 if result.startswith('issn ') else 1


if __name__ == '__main__':
    sys.exit(main())
