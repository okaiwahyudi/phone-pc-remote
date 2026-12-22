# -*- mode: python ; coding: utf-8 -*-


a = Analysis(
    ['../app.py'],
    pathex=[],
    binaries=[],
    datas=[('../static', 'static'), ('../pair.html', '.')],
    hiddenimports=['segno'],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['setuptools', 'pkg_resources', 'ssl', '_ssl', '_hashlib', 'asyncio', 'multiprocessing', 'unittest', 'pydoc', 'lzma', 'bz2'],  # tidak dipakai
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='OKAI Remote',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=['../touchpad.ico'],
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='OKAI Remote',
)
