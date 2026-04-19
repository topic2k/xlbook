import json
import getpass
from pathlib import Path
from securesystemslib import keys

def encrypt_keys():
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

    # Alle Rollen finden, die einen Key im Keystore haben
    # Wir nehmen die Rollen aus der key_map
    all_roles = config.get('key_map', {}).keys()
    
    to_encrypt = []
    for role in all_roles:
        if role not in encrypted_keys:
            key_path = keys_dir / role
            if key_path.exists():
                to_encrypt.append(role)

    if not to_encrypt:
        print("Alle Schlüssel sind bereits verschlüsselt oder keine Schlüssel gefunden.")
        return

    print(f"Folgende Schlüssel werden verschlüsselt: {', '.join(to_encrypt)}")
    password = getpass.getpass("Geben Sie das Passwort für die Verschlüsselung ein: ")
    if not password:
        print("Fehler: Passwort darf nicht leer sein.")
        return
        
    confirm_password = getpass.getpass("Passwort bestätigen: ")
    if password != confirm_password:
        print("Fehler: Passwörter stimmen nicht überein.")
        return

    success_count = 0
    new_encrypted_keys = list(encrypted_keys)

    for role in to_encrypt:
        key_path = keys_dir / role
        try:
            # Lade den unverschlüsselten Key
            with open(key_path, 'r', encoding='utf-8') as f:
                key_dict = json.load(f)
            
            # Verschlüssele den Key
            encrypted_str = keys.encrypt_key(key_dict, password)
            
            # Speichere den verschlüsselten Key
            with open(key_path, 'w', encoding='utf-8') as f:
                f.write(encrypted_str)
            
            print(f"  [OK] Schlüssel für '{role}' verschlüsselt.")
            if role not in new_encrypted_keys:
                new_encrypted_keys.append(role)
            success_count += 1
        except Exception as e:
            print(f"  [FEHLER] Konnte '{role}' nicht verschlüsseln: {e}")

    # Update config
    config['encrypted_keys'] = new_encrypted_keys
    with open(config_path, 'w', encoding='utf-8') as f:
        json.dump(config, f, indent=4)

    print("\nFertig!")
    if success_count > 0:
        print(f"{success_count} Schlüssel wurden verschlüsselt und die Konfiguration wurde aktualisiert.")
    
if __name__ == "__main__":
    encrypt_keys()
