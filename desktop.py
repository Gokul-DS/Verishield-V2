"""Interactive launcher. Each profile runs in its own fresh process."""

import os
import webbrowser
from getpass import getpass
from pathlib import Path
from tempfile import TemporaryDirectory

import vault


def main():
    root = Path.home() / ".verishield-profiles"
    print("VeriShield | Private workspace")
    choice = input("Open profile [O] or create profile [C]? ").strip().lower()
    if choice not in ("o", "c"):
        raise ValueError("Choose O or C.")
    name = input("Profile name (letters, digits, _ or -): ").strip().lower()
    password = getpass("Vault passphrase (minimum 12 characters): ")
    if choice == "c":
        if password != getpass("Confirm vault passphrase: "):
            raise ValueError("Passphrases differ.")
        print(
            "Next create a separate browser login password. Keep both passwords safe."
        )
    with (
        vault.profile(root, name, password, choice == "c"),
        TemporaryDirectory(prefix="vs-scan-") as folder,
    ):
        del password
        os.environ.update(
            DEMO_MODE="false",
            LIVE_DATABASE_URL="sqlite:///:memory:",
            LIVE_ADMIN_PASSWORD="",
            DEFAULT_ADMIN_USER=name,
            VERISHIELD_DATA_DIR=folder,
        )
        from werkzeug.serving import WSGIRequestHandler, make_server

        from app import app

        class PrivateRequestHandler(WSGIRequestHandler):
            def log_request(self, code="-", size="-"):
                # Do not put query strings or screening identifiers in console logs.
                self.log("info", "%s %s", self.command, code)

        with make_server(
            "127.0.0.1", 0, app, threaded=False, request_handler=PrivateRequestHandler
        ) as server:
            url = f"http://127.0.0.1:{server.server_port}/"
            print(f"Browser username: {name}. Open {url}")
            print(
                "Sign out, then press Ctrl+C here to close this profile before switching."
            )
            webbrowser.open(url)
            server.serve_forever()


if __name__ == "__main__":
    try:
        main()
    except vault.InvalidToken:
        raise SystemExit(
            "Cannot unlock this profile. Check the passphrase or restore a backup."
        )
    except (OSError, RuntimeError, ValueError) as exc:
        raise SystemExit(f"Cannot start workspace: {exc}")
