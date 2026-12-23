"""Archive the two built mods and a portable source snapshot. No deployment."""
from io import BytesIO
from pathlib import Path
import re
from zipfile import ZipFile, ZIP_DEFLATED


MODS = ('quick_trade', 'quick_trade_uiod')
SOURCE = ('src', 'tests', 'assets', 'scripts', 'docs', 'config.example.json',
          'README.md', 'LICENSE', 'CHANGELOG.md')
SKIP = {'.git', '__pycache__', '.pytest_cache', '.mypy_cache', '.ruff_cache',
        '.venv', '.cache', '.ds_store', 'thumbs.db', 'desktop.ini', 'config.json',
        'config.local.json', 'local.config.json', 'config.user.json', '.env'}
NUMBER = r'(0|[1-9][0-9]*)'
SEMVER = re.compile(r'v?' + r'\.'.join([NUMBER]*3) +
                    r'(?:-([0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*))?'
                    r'(?:\+[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*)?')


def _version(name):
    match = SEMVER.fullmatch(name)
    if not match:
        return None
    major, minor, patch, suffix = match.groups()
    parts = suffix.split('.') if suffix else []
    if any(p.isdigit() and p.startswith('0') and len(p)>1 for p in parts):
        return None
    # Release sorts after prerelease; numeric components sort before textual ones.
    return (int(major), int(minor), int(patch), suffix is None,
            tuple((0, int(p)) if p.isdigit() else (1, p) for p in parts))


def _files(path):
    name = path.name.lower()
    if name in SKIP or name.startswith('.env.') or name.endswith(('.pyc','.pyo','.bak','.tmp','~','.local.json')):
        return
    if path.is_symlink():
        raise ValueError(f'Cannot archive a symbolic link: {path}')
    if path.is_dir():
        for child in sorted(path.iterdir()):
            yield from _files(child)
    elif path.is_file():
        yield path
    else:
        raise FileNotFoundError(path)


def _mod_entries(root, slug, version):
    folder = root / 'mod' / slug
    if folder.parent.is_symlink():
        raise ValueError('mod must be a local directory')
    entries = {p.relative_to(folder.parent).as_posix(): p.read_bytes() for p in _files(folder)}
    internal = entries[f'{slug}/descriptor.mod'].decode('utf-8-sig')
    if re.search(r'(?im)^\s*(?:path|archive)\s*=', internal):
        raise ValueError(f'{slug}: internal descriptor contains an installation path')
    declared = re.findall(r'(?m)^\s*version\s*=\s*"?([^"\s#]+)', internal)
    if len(declared)!=1 or declared[0].removeprefix('v') != version.removeprefix('v'):
        raise ValueError(f'{slug}: expected {version}, found {declared}')
    if len(entries)<2 or any(key.lower().endswith(('.py','.ps1','.bat','.cmd','.zip','.mod'))
                             and key != f'{slug}/descriptor.mod' for key in entries):
        raise ValueError(f'{slug}: missing payload or unexpected development files')
    entries[f'{slug}.mod'] = (internal.rstrip()+f'\npath="mod/{slug}"\n').encode('utf-8')
    return entries


def _check(stream, entries):
    with ZipFile(stream) as package:
        if package.namelist()!=list(entries) or package.testzip() is not None:
            raise ValueError('Invalid ZIP manifest or CRC')
        if any(package.read(key)!=data for key,data in entries.items()):
            raise ValueError('ZIP payload differs from input')


def _retire(root, current, keep):
    history = []
    for folder in current.parent.iterdir():
        key = _version(folder.name)
        if key is not None and folder != current and not folder.is_symlink() and folder.is_dir():
            history.append((key, folder))
    for _, old in sorted(history, reverse=True)[keep:]:
        recycle = root / 'RecycleBin'
        if recycle.is_symlink() or (recycle / 'releases').is_symlink():
            raise ValueError('RecycleBin must be local')
        destination = recycle / 'releases' / old.name
        destination.parent.mkdir(parents=True, exist_ok=True)
        index = 0
        while destination.exists() or destination.is_symlink():
            index += 1
            destination = destination.with_name(f'{old.name}-{index}')
        if old.resolve().parent != current.parent or destination.resolve().parent != recycle / 'releases':
            raise ValueError('Unexpected release move target')
        old.rename(destination)


def archive(root: Path, version: str, keep=5):
    """Return (standard, UIOD, source) ZIP paths. Keep current plus `keep` older releases."""
    if _version(version) is None or not isinstance(keep, int) or keep<0:
        raise ValueError('Expected semantic version and non-negative retention count')
    root = root.resolve(strict=True)
    releases = root / 'releases'
    current = releases / version
    if releases.is_symlink():
        raise ValueError('releases must be local')
    if current.exists() or current.is_symlink():
        raise FileExistsError(current)
    packages = {slug:_mod_entries(root, slug, version) for slug in MODS}
    packages['source'] = {p.relative_to(root).as_posix():p.read_bytes()
                          for name in SOURCE for p in _files(root / name)}
    # Validate all inputs and ZIPs before reserving the version. mkdir is exclusive
    # even if another process published the same version during compression.
    outputs = {}
    for slug, entries in packages.items():
        data = BytesIO()
        with ZipFile(data, 'w', ZIP_DEFLATED) as package:
            for name, payload in entries.items():
                package.writestr(name, payload)
        _check(data, entries)
        outputs[current / f'{slug}-{version}.zip'] = (data.getvalue(), entries)
    current.mkdir(parents=True, exist_ok=False)
    for path, (payload, entries) in outputs.items():
        with path.open('xb') as stream:
            stream.write(payload)
        _check(path, entries)
    _retire(root, current, keep)
    return tuple(outputs)
