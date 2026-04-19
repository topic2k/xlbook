import json
import getpass
from pathlib import Path
from securesystemslib import interface

def decrypt_keys():
    # Pfad zur Konfiguration relativ zum ATLogger4 Verzeichnis
    config_path = Path('../ATLogger4-upd-repo/.tufup-repo-config').resolve()
    
    if not config_path.exists():
        print(f"Fehler: Konfigurationsdatei nicht gefunden unter {config_path}")
        print("Stellen Sie sicher, dass das Repository-Verzeichnis existiert.")
        return

    with open(config_path, 'r', encoding='utf-8') as f:
        config = json.load(f)

    repo_root = config_path.parent
    keys_dir_name = config.get('keys_dir', 'keystore')
    keys_dir = repo_root / keys_dir_name
    encrypted_keys = config.get('encrypted_keys', [])

    if not encrypted_keys:
        print("Keine verschlüsselten Schlüssel in der Konfiguration gefunden.")
        return

    print(f"Gefundene verschlüsselte Schlüssel: {', '.join(encrypted_keys)}")
    password = getpass.getpass("Geben Sie das Passwort für die Schlüssel ein: ")

    new_encrypted_keys = []
    success_count = 0

    for role in list(encrypted_keys):
        key_path = keys_dir / role
        if not key_path.exists():
            print(f"Warnung: Schlüsseldatei für '{role}' nicht gefunden in {key_path}")
            new_encrypted_keys.append(role)
            continue
        
        try:
            # Importiere den verschlüsselten Key (mit Passwort)
            private_key = interface.import_ed25519_privatekey_from_file(str(key_path), password)
            
            # Speichere den Key unverschlüsselt (einfaches JSON-Dump des Dicts)
            with open(key_path, 'w', encoding='utf-8') as f:
                json.dump(private_key, f, indent=4)
            
            print(f"  [OK] Schlüssel für '{role}' entschlüsselt.")
            success_count += 1
        except Exception as e:
            print(f"  [FEHLER] Konnte '{role}' nicht entschlüsseln: {e}")
            new_encrypted_keys.append(role)

    # Update config
    config['encrypted_keys'] = new_encrypted_keys
    with open(config_path, 'w', encoding='utf-8') as f:
        json.dump(config, f, indent=4)

    print("\nFertig!")
    if success_count > 0:
        print(f"{success_count} Schlüssel wurden entschlüsselt und die Konfiguration wurde aktualisiert.")
    if new_encrypted_keys:
        print(f"Folgende Schlüssel sind weiterhin verschlüsselt: {', '.join(new_encrypted_keys)}")
    else:
        print("Alle Schlüssel sind nun unverschlüsselt. Es wird kein Passwort mehr abgefragt.")

if __name__ == "__main__":
    decrypt_keys()
