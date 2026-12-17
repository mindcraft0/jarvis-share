"""Alex runs this ONCE (double-click save_kasa_login.bat). It asks for his TP-Link/Kasa login and stores it in
Windows Credential Manager (keyring), so lights.py can talk to the bulbs locally. Claude never sees or types it."""
import getpass, keyring
email = input("Kasa / TP-Link account email: ").strip()
pw = input("Kasa password (visible so you can check it): ")
keyring.set_password("kasa-lights", "username", email)
keyring.set_password("kasa-lights", "password", pw)
print("Saved to Windows Credential Manager. You can close this window.")
