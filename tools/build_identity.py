"""Fingerprint shipped source inputs; exclude local logs, paths and build outputs."""
import hashlib
from pathlib import Path


def source_id(root: Path) -> str:
    inputs = [root / 'tools/build.py', root / 'tools/build_identity.py']
    for name in ('huya-compat-src', 'huya-module-src', 'huya-native-src'):
        inputs.extend(path for path in (root / 'tools' / name).rglob('*') if path.is_file())
    digest = hashlib.sha256()
    for path in sorted((path for path in inputs if path.is_file()), key=lambda path: path.relative_to(root).as_posix()):
        name = path.relative_to(root).as_posix().encode('utf-8')
        content = path.read_bytes()
        digest.update(len(name).to_bytes(8, 'big'))
        digest.update(name)
        digest.update(len(content).to_bytes(8, 'big'))
        digest.update(content)
    return digest.hexdigest()[:16]
