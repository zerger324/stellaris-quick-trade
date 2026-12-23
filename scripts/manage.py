"""Build, validate, archive or register Quick Trade. Never edit playsets."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from datetime import datetime

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src'))
import paths
from build import VERSION
from archive import archive

TARGETS = {'vanilla':'quick_trade', 'uiod':'quick_trade_uiod'}
OUTPUT = ROOT/'mod'


def offline():
    if shutil.which('powershell.exe') and paths.powershell(
        "Get-Process -Name 'stellaris','Paradox Launcher','dowser' -ErrorAction Ignore | Select-Object -ExpandProperty Name; exit 0"):
        raise SystemExit('Exit Stellaris and Paradox Launcher first.')


def run(task, target, output):
    env = dict(os.environ, QUICK_TRADE_TARGET=target, QUICK_TRADE_OUTPUT=str(output),
               PYTHONPATH=str(ROOT/'src'), PYTHONUTF8='1', PYTHONOPTIMIZE='0')
    print(f'[{target}] {task}', flush=True)
    subprocess.run([sys.executable,'-B',str(ROOT/task)],cwd=ROOT,env=env,check=True)


def backup(file, key):
    folder = ROOT/'RecycleBin'/key/datetime.now().strftime('%Y%m%d-%H%M%S-%f')
    folder.mkdir(parents=True)
    shutil.copy2(file,folder/file.name)


def publish(staged, slug):
    # Stage and verify before touching the live directory. Do not remove user files.
    source, dest = staged/slug, OUTPUT/slug
    if dest.resolve()!=ROOT/'mod'/slug:
        raise SystemExit(f'Unexpected output path: {dest}')
    files = {p.relative_to(source) for p in source.rglob('*') if p.is_file()}
    for p in dest.rglob('*'):
        if p.is_symlink() or (p.is_file() and p.relative_to(dest) not in files):
            raise SystemExit(f'Unexpected file in build output: {p}')
    for rel in sorted(files):
        p = dest/rel
        p.parent.mkdir(parents=True,exist_ok=True)
        if p.exists() and p.read_bytes()==(source/rel).read_bytes():
            continue
        (source/rel).replace(p)


def install(target):
    slug = TARGETS[target]
    mod = OUTPUT/slug
    directory = paths.documents()/'mod'
    if not directory.is_dir():
        raise SystemExit(f'Set documents in config.json: missing {directory}')
    name = directory/(slug+'.mod')
    location = mod.as_posix()
    if os.name!='nt' and shutil.which('wslpath'):
        location = subprocess.check_output(['wslpath','-m',str(mod)],encoding='utf-8').strip()
    meta = (mod/'descriptor.mod').read_text(encoding='utf-8').rstrip()
    data = (meta+f'\npath="{location}"\n').encode('utf-8')
    if name.is_symlink():
        raise SystemExit('Refusing to replace a symbolic link')
    if name.exists():
        if name.read_bytes()==data:
            print('Already installed:',name);return
        if 'Quick Trade |' not in name.read_text(encoding='utf-8-sig'):
            raise SystemExit(f'Unrelated descriptor: {name}')
        backup(name,'descriptors')
    with TemporaryDirectory(dir=directory) as tmp:
        entry = Path(tmp)/'descriptor.tmp'
        entry.write_bytes(data)
        entry.replace(name)
    print('Installed:',name,'->',location)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['build','verify','release','install'])
    parser.add_argument('--target',choices=TARGETS)
    args = parser.parse_args()
    if args.action=='install' and not args.target:
        parser.error('install requires --target vanilla or --target uiod')
    if args.action=='release' and args.target:
        parser.error('release always archives both editions')
    if args.action=='release' and (ROOT/'releases'/VERSION).exists():
        parser.error('Version already archived. Update VERSION before release.')
    targets = [args.target] if args.target else list(TARGETS)
    if args.action!='verify':
        offline()
    if args.action in ('build','release'):
        with TemporaryDirectory(prefix='.build-',dir=ROOT) as tmp:
            staged=Path(tmp)
            for target in targets:
                run('src/build.py',target,staged)
                run('tests/verify.py',target,staged)
            offline()
            for target in targets:
                publish(staged,TARGETS[target])
        if args.action=='release':
            (ROOT/'releases/manual').mkdir(parents=True,exist_ok=True)
            for path in archive(ROOT, VERSION):
                print(path)
    else:
        for target in targets:
            run('tests/verify.py',target,OUTPUT)
        if args.action=='install':
            offline()
            install(args.target)


if __name__=='__main__':
    main()
