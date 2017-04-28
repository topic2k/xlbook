# -*- mode: python -*-

block_cipher = None


a = Analysis(['ATLogger.py'],
             pathex=['D:\\devel\\ATLogger3'],
             binaries=[],
             datas=[
                ('./atl/images/*.png', 'atl/images'),
                ('./atl/images/*.ico', 'atl/images'),
             ],
             hiddenimports=[],
             hookspath=[],
             runtime_hooks=[],
             excludes=[],
             win_no_prefer_redirects=False,
             win_private_assemblies=False,
             cipher=block_cipher)
pyz = PYZ(a.pure, a.zipped_data,
             cipher=block_cipher)
exe = EXE(pyz,
          a.scripts,
          exclude_binaries=True,
          name='ATLogger-32',
          debug=False,
          strip=False,
          upx=True,
          console=True,
          icon='atl\\images\\Newsfire.ico'
)
coll = COLLECT(exe,
               a.binaries,
               a.zipfiles,
               a.datas,
               strip=False,
               upx=True,
               name='ATLogger-32')
