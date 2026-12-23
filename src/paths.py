"""Resolve Steam libraries and redirected Documents on Windows and WSL."""
import json, os, re, shutil, subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
config = ROOT / 'config.json'
cfg = json.loads(config.read_text(encoding='utf-8-sig')) if config.exists() else {}

def local(s):
    s = str(s).replace('\\', '/')
    if os.name != 'nt' and re.match(r'^[A-Za-z]:/', s):
        s = '/mnt/' + s[0].lower() + s[2:]
    return (ROOT / Path(s).expanduser()).resolve()

def powershell(command):
    return subprocess.check_output(['powershell.exe', '-NoProfile', '-Command',
        '[Console]::OutputEncoding=[Text.Encoding]::UTF8;'+command], encoding='utf-8').strip()

def libraries():
    if os.name == 'nt':
        import winreg
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r'Software\Valve\Steam') as key:
                yield local(winreg.QueryValueEx(key, 'SteamPath')[0])
        except OSError:
            pass
    elif shutil.which('powershell.exe'):
        path = powershell("(Get-ItemProperty 'HKCU:\\Software\\Valve\\Steam' -ErrorAction Ignore).SteamPath; exit 0")
        if path:
            yield local(path)
    yield Path.home()/'.steam/steam'
    for drive in 'CDEFGHIJKLMNOPQRSTUVWXYZ':
        for folder in ('Program Files (x86)/Steam','SteamLibrary','Games/SteamLibrary','Steam'):
            yield local(f'{drive}:/{folder}')

def game():
    if cfg.get('game'):
        return local(cfg['game'])
    for base in libraries():
        vdf = base/'steamapps/libraryfolders.vdf'
        others = re.findall(r'"path"\s+"([^"]+)"',vdf.read_text(encoding='utf-8-sig')) if vdf.is_file() else []
        for library in [base, *map(local, others)]:
            candidate = library/'steamapps/common/Stellaris'
            if (candidate/'interface/market_view.gui').is_file():
                return candidate
    raise SystemExit('Stellaris not found: set game in config.json')

def documents():
    if cfg.get('documents'):
        return local(cfg['documents'])
    folder = local(powershell("[Environment]::GetFolderPath('MyDocuments')")) if shutil.which('powershell.exe') else Path.home()/'Documents'
    return folder/'Paradox Interactive/Stellaris'
