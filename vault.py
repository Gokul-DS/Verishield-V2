"""Local, single-process encrypted SQLite snapshots for small evaluation profiles."""
import base64
import os
import re
import tempfile
from contextlib import contextmanager
from pathlib import Path
from cryptography.fernet import Fernet, InvalidToken
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt

active = None


class Vault:
    def __init__(self, path, password):
        self.path = path
        raw = path.read_bytes() if path.exists() else None
        if raw is not None and (len(raw) < 21 or raw[:4] != b'VS01'):
            raise ValueError('Unreadable profile. Keep the original file and restore a backup.')
        self.salt = raw[4:20] if raw else os.urandom(16)
        kdf = Scrypt(salt=self.salt, length=32, n=2**17, r=8, p=1)
        self.cipher = Fernet(base64.urlsafe_b64encode(kdf.derive(password.encode())))
        self.initial = self.cipher.decrypt(raw[20:]) if raw else None
        self.failed = False

    def save(self, data):
        with tempfile.NamedTemporaryFile(dir=self.path.parent, delete=False) as out:
            temp = Path(out.name)
            try:
                out.write(b'VS01' + self.salt + self.cipher.encrypt(data))
                out.flush()
                os.fsync(out.fileno())
            except BaseException:
                out.close()
                temp.unlink(missing_ok=True)
                raise
        try:
            os.replace(temp, self.path)
        finally:
            temp.unlink(missing_ok=True)


@contextmanager
def profile(root, name, password, create):
    global active
    if not re.fullmatch('[a-z][a-z0-9_-]{1,31}', name) or len(password)<12:
        raise ValueError('Use a 2–32 character profile name beginning with a letter and 12+ password characters.')
    if re.fullmatch('con|nul|prn|aux|com[1-9]|lpt[1-9]',name):
        raise ValueError('Choose a different profile name.')
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    path = root / (name+'.vault')
    with (root/(name+'.lock')).open('a+b') as handle:
        if os.name == 'nt':
            import msvcrt
            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if path.exists() == create:
            raise ValueError('Profile already exists.' if create else 'Profile does not exist.')
        active = Vault(path, password)
        try:
            yield active
        finally:
            active = None


def attach(app, db):
    from sqlalchemy import event
    vault = active
    if vault is None:
        return
    if app.config['SQLALCHEMY_DATABASE_URI'] != 'sqlite:///:memory:' or app.config['DEMO_MODE']:
        raise RuntimeError('Profiles require live, in-memory SQLite.')
    @event.listens_for(db.engine, 'connect')
    def restore(connection, _):
        if hasattr(vault,'connection'):
            raise RuntimeError('Restart to reopen this profile.')
        if vault.initial:
            connection.deserialize(vault.initial)
            vault.initial = None
        connection.execute('PRAGMA temp_store=MEMORY')
        connection.execute('PRAGMA secure_delete=ON')
        vault.connection = connection
        vault.changes = -1

    @app.before_request
    def storage_ready():
        if vault.failed:
            return 'Storage unavailable. Stop the launcher and check available disk space.', 503

    @app.after_request
    def persist(response):
        if not vault.failed and vault.connection.total_changes != vault.changes:
            try:
                checkpoint(vault)
            except Exception:
                vault.failed = True
                return app.response_class('Save failed. Stop the launcher. The previous saved state was retained.',503)
        return response


def checkpoint(vault):
    vault.save(vault.connection.serialize())
    vault.changes = vault.connection.total_changes
