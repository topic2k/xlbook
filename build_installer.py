# -*- coding: utf-8 -*-

import ftplib
import subprocess
import zipfile


hostname = 'alfa3045.alfahosting-server.de'
username = 'web1010'
password = '3PTKJr-V_Sx9tDjmpZmUPmmJzP8eFonf'


meta = dict()
with open(r'src/atl/__init__.py', 'rt') as fh:
    exec(fh.read(), meta)


with zipfile.ZipFile(rf'.\pyu-data\files\ATLogger-win-{meta["__version__"]}.zip') as zfile:
    zfile.extractall(r'.\.build')


cmd = (
    r'"c:\Program Files (x86)\Inno Setup 6\iscc.exe" '
    f'/dMyAppName="{meta["__app__"]}" '
    f'/dMyAppVersion="{meta["__version__"]}" '
    f'/dMyAppVersionNumbersOnly="{meta["__version_numbersonly__"]}" '
    '"installer.iss"'
)
print("executing:", cmd)
proc = subprocess.Popen(cmd, shell=False, stdout=subprocess.PIPE)
output = list()
while True:
    line = proc.stdout.readline()
    if not line:
        break
    else:
        print('.', end='', flush=True)
        line = line.decode('utf-8').strip()
        if line:
            # print(line)
            output.append(line)
proc.wait()
print()
for line in output[-2:]:
    print(line)

import shutil
shutil.rmtree(rf".\.build\{meta['__app__']}")

with ftplib.FTP_TLS(hostname, username, password) as session:
    session.cwd('/html/atlogger/upd')
    fname = f"{meta['__app__']}-{meta['__version__']}-setup.exe"
    with open(rf".\.dist\{fname}", 'rb') as setup_file:
        print("uploading setup file ...")
        session.storbinary(f'STOR {fname}', setup_file)
        print("done.")
