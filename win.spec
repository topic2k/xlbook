# -*- mode: python ; coding: utf-8 -*-

block_cipher = None


a = Analysis(
    [r'D:\ATLogger4\src\ATLogger.py'],
    pathex=['D:\\ATLogger4', 'D:\\ATLogger4'],
    binaries=[],
    datas=[
        ('src/Template.xls', '.'),
        ('src/atl/images/', 'atl/images'),
        ('src/atl/devices/ABI/*.py', 'atl/devices/ABI/'),
        ('src/atl/devices/Esser_IQ8/*.py', 'atl/devices/Esser_IQ8/'),
        ('src/atl/devices/Hekatron_Integral_b5evt_log/*.py', 'atl/devices/Hekatron_Integral_b5evt_log/'),
        ('src/atl/devices/Hekatron_Integral_revi/*.py', 'atl/devices/Hekatron_Integral_revi/'),
        ('src/atl/devices/Hekatron_Integral_v6/*.py', 'atl/devices/Hekatron_Integral_v6/'),
        ('src/atl/devices/Morley_IAS/*.py', 'atl/devices/Morley_IAS/'),
        ('src/atl/devices/Notifire_NF30/*.py', 'atl/devices/Notifire_NF30/'),
        ('src/atl/devices/Notifire_NF3000/*.py', 'atl/devices/Notifire_NF3000/'),
        ('src/atl/devices/Telenot_Comfire/*.py', 'atl/devices/Telenot_Comfire/'),
        ('src/atl/devices/Telenot_Complex/*.py', 'atl/devices/Telenot_Complex/'),
        ('src/atl/devices/Telenot_hiplex/*.py', 'atl/devices/Telenot_hiplex/')
    ],
    hiddenimports=[
        'xlbook.gridmisc',
        'atl.devices.ABI',
        'atl.devices.ABI.device',
        'atl.devices.ABI.parser',
        'atl.devices.Esser_IQ8',
        'atl.devices.Esser_IQ8.device',
        'atl.devices.Esser_IQ8.parser',
        'atl.devices.Hekatron_Integral_b5evt_log',
        'atl.devices.Hekatron_Integral_b5evt_log.device',
        'atl.devices.Hekatron_Integral_b5evt_log.parser',
        'atl.devices.Hekatron_Integral_revi',
        'atl.devices.Hekatron_Integral_revi.device',
        'atl.devices.Hekatron_Integral_revi.parser',
        'atl.devices.Hekatron_Integral_v6',
        'atl.devices.Hekatron_Integral_v6.device',
        'atl.devices.Hekatron_Integral_v6.parser',
        'atl.devices.Morley_IAS',
        'atl.devices.Morley_IAS.device',
        'atl.devices.Morley_IAS.parser',
        'atl.devices.Notifire_NF30',
        'atl.devices.Notifire_NF30.device',
        'atl.devices.Notifire_NF30.parser',
        'atl.devices.Notifire_NF3000',
        'atl.devices.Notifire_NF3000.device',
        'atl.devices.Notifire_NF3000.parser',
        'atl.devices.Telenot_Comfire',
        'atl.devices.Telenot_Comfire.device',
        'atl.devices.Telenot_Comfire.parser',
        'atl.devices.Telenot_Complex',
        'atl.devices.Telenot_Complex.device',
        'atl.devices.Telenot_Complex.parser',
        'atl.devices.Telenot_hiplex',
        'atl.devices.Telenot_hiplex.device',
        'atl.devices.Telenot_hiplex.parser'
    ],
    # hookspath=[r'd:\ATLogger4\.venv311win\Lib\site-packages\pyupdater\hooks'],
    runtime_hooks=[],
    excludes=[],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=True
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='ATLogger',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    icon='src\\atl\\images\\Newsfire.ico'
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name='ATLogger4'
)
