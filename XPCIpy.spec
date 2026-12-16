# -*- mode: python ; coding: utf-8 -*-
import os
import sys

block_cipher = None

project_dir = SPECPATH  # folder of this .spec file, given by PyInstaller
a = Analysis(
    ['gui.py'],
    pathex=[project_dir],
    binaries=[],
    datas=[('GUI\\assets', 'GUI\\assets'), ('Resources', 'Resources'), ('GUI\\config', 'GUI\\config')],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        'pytest',
        'IPython',
        'jupyter',
        'matplotlib.tests',
        'tkinter.test',
        'cv2',
        'notebook',
        'PyQt5',
        'PySide2',
        'PySide6',
    ],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)
pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='XPCIpy',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon='GUI\\assets\\logo.ico',
)
coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name='XPCIpy',
)
