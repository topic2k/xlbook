import os
import shutil
import subprocess
import sys
import webbrowser
import urllib.parse
from email.message import EmailMessage
from email.utils import formataddr


def is_mail_client_available() -> bool:
    """
    Prüft, ob ein E-Mail-Client auf dem System verfügbar ist.
    Gibt True zurück, wenn MAPI (Windows) oder Thunderbird gefunden wurde.
    """
    if sys.platform.startswith('win'):
        # Prüfen ob ein Standard-Mail-Client per Windows-Registry registriert ist
        try:
            import winreg
            key = winreg.OpenKey(
                winreg.HKEY_LOCAL_MACHINE,
                r'SOFTWARE\Clients\Mail'
            )
            default_client, _ = winreg.QueryValueEx(key, '')
            winreg.CloseKey(key)
            if default_client:
                return True
        except (OSError, FileNotFoundError):
            pass

        # Prüfen ob MAPI-DLL vorhanden ist
        try:
            import ctypes
            mapi = ctypes.windll.LoadLibrary('MAPI32.DLL')
            if mapi:
                return True
        except OSError:
            pass

    # Thunderbird als plattformübergreifende Alternative
    if shutil.which('thunderbird'):
        return True

    return False


class MAPIError(Exception):
    def __init__(self, code=0):
        super().__init__()
        self.code = code
        
    def __str__(self):
        return f'Mail error {self.code}'


def send_mail(to, cc='', bcc='', subject='', body='', attach=''):
    """
    Sendet eine E-Mail über den bevorzugten E-Mail-Composer des Benutzers.
    Pre-fills die E-Mail Felder (Empfänger, Betreff, Text, Anhänge).
    Der Benutzer kann die E-Mail vor dem Senden im E-Mail-Programm anpassen.
    """
    
    # Anhänge normalisieren
    attachments = []
    if attach:
        if isinstance(attach, str):
            attach_work = attach.split(';')
        elif isinstance(attach, (list, tuple)):
            attach_work = attach
        else:
            raise TypeError(f"Unterstützter Typ '{type(attach)}' für 'attach' nicht gefunden.")
        
        for filename in attach_work:
            if os.path.exists(filename):
                attachments.append(os.path.abspath(filename))

    # Windows-spezifische MAPI-Logik (wenn verfügbar)
    if sys.platform.startswith('win'):
        try:
            # Import erst hier, um Abhängigkeiten zu minimieren (und falls simplemapi nicht da ist)
            from . import simplemapi
            simplemapi.send_mail(to=to, subject=subject, body=body, attach=attachments)
            return True
        except (ImportError, Exception) as e:
            # Fallback auf mailto, falls MAPI fehlschlägt
            pass

    # Thunderbird-spezifische Logik (wenn Thunderbird installiert ist)
    # Thunderbird wird oft direkt unterstützt, auch für Anhänge
    thunderbird_path = shutil.which('thunderbird')
    if thunderbird_path:
        attach_str = ','.join(attachments)
        compose_args = []
        if to: compose_args.append(f"to='{to}'")
        if cc: compose_args.append(f"cc='{cc}'")
        if bcc: compose_args.append(f"bcc='{bcc}'")
        if subject: compose_args.append(f"subject='{subject}'")
        if body: 
            # Body für Thunderbird-Aufruf vorbereiten
            compose_args.append(f"body='{body}'")
        if attach_str:
            compose_args.append(f"attachment='{attach_str}'")
        
        mailto_string = ",".join(compose_args)
        subprocess.Popen([thunderbird_path, '-compose', mailto_string])
        return True

    # Generischer Fall: mailto-URL (Anhänge werden hier oft nicht unterstützt!)
    query = {}
    if cc: query['cc'] = cc
    if bcc: query['bcc'] = bcc
    if subject: query['subject'] = subject
    if body: 
        # HTML zu Text für mailto-URL (sehr rudimentär)
        # Wenn HTML vorhanden ist, versuchen wir zumindest Zeilenumbrüche zu bewahren
        if '<html>' in body.lower():
             import re
             # Sehr einfacher Strip von HTML-Tags für mailto:
             clean_body = re.sub(r'<br\s*/?>', '\n', body, flags=re.IGNORECASE)
             clean_body = re.sub('<[^<]+?>', '', clean_body)
             query['body'] = clean_body
        else:
            query['body'] = body
    
    # 'attachment' ist kein RFC-Standard für mailto: aber viele Clients unterstützen es.
    if attachments:
        query['attachment'] = ','.join(attachments)
    
    url = f"mailto:{to}?" + urllib.parse.urlencode(query, quote_via=urllib.parse.quote)
    return webbrowser.open(url)


if __name__ == '__main__':
    # Test-Aufruf
    send_mail(
        to="info@atlogger.de",
        subject="Test-Betreff",
        body="Dies ist eine Test-E-Mail aus der überarbeiteten send_mail.py",
        attach=__file__
    )
