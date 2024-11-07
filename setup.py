import sys
from cx_Freeze import setup, Executable

# base="Win32GUI" should be used only for Windows GUI app
base = "Win32GUI"

# Dependencies are automatically detected, but it might need
# fine tuning.
sys.path.append('./src')
build_options = {
    'packages': ['atl', 'xlwt', 'odfdo'],
    'excludes': ['tkinter'],
    'no_compress': True,
    'silent_level': 1,
}


executables = [
    Executable(
        script='./src/ATLogger.py',
        base=base,
        copyright="Copyright (C) 2009-2024 T.Pieper & ALARM-TEC GmbH",
        target_name='ATLogger',
        icon=r".\src\atl\images\Newsfire.ico",
        shortcut_name="ATLogger 4",
        shortcut_dir="ATLogger 4",
    )
]

with open(r"src\atl\__init__.py", 'r') as file:
    exec(file.read(), globals(), locals())

setup(
    name='ATLogger',
    version=f"{__version__}",
    description='',
    options={
        'build_exe': build_options
    },
    executables=executables
)
