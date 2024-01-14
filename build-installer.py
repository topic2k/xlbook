# -*- coding: utf-8 -*-

import subprocess
from version import VERSION, NAME, BASE_VERSION, BASE_URL


cmd = (
    fr'"c:\Program Files (x86)\Inno Setup 6\iscc.exe" '
    f'/O"dist" '
    f'/F"{NAME}-{VERSION}-Setup" '
    f'/dMyAppName="{NAME}" '
    f'/dMyAppExeName="{NAME}.exe" '
    f'/dMyAppPublisher="Torsten Pieper & ALARM-TEC GmbH" '
    f'/dMyAppVersion="{VERSION}" '
    f'/dMyAppVersionNumbersOnly="{VERSION}" '
    f'/dMyAppPath="Version {VERSION}" '
    f'/dMyAppURL="{BASE_URL}" '
    f'"installer.iss"'
)


if __name__ == '__main__':
    print(cmd)
    proc = subprocess.Popen(cmd, shell=False, stdout=subprocess.PIPE)
    while True:
        line = proc.stdout.readline()
        print(line.decode('utf-8').rstrip())
        if not line:
            break
    proc.wait()
