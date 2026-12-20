"""Runner job entry point for GitHub Actions (runner-jobs.yml). Prints only counts (public logs, R-300).

  python -m akif.jobs recover        # gateway + corrections recovery after a crash/restart
  python -m akif.jobs status-sync    # re-send status messages Telegram missed (R-105)
  python -m akif.jobs corrections    # run READY free corrections (paid ones never run without approval)
"""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

from akif.client import Control


def main(argv: list[str]) -> int:
    job = argv[1] if len(argv) > 1 else ""
    ctl = Control.from_env()
    if job == "recover":
        a = ctl.call("/api/ops/recover")
        b = ctl.call("/api/corrections/recover")
        print(f"recovered ops={len(a) if isinstance(a, list) else 'ok'} corrections={len(b) if isinstance(b, list) else 'ok'}")
    elif job == "status-sync":
        r = ctl.call("/api/telegram/status-dirty")
        ctl.call("/api/telegram/flush")
        print(f"status messages synced: {len(r) if isinstance(r, list) else 0}")
    elif job == "corrections":
        from akif.regen.executor import execute
        from akif.regen.providers import Registry
        from akif.regen.storage import LocalStorage
        root = Path(__file__).resolve().parents[2]
        reg = Registry.from_yaml(root / "config" / "regen.yaml")
        ready = ctl.call("/api/corrections/ready")
        done = 0
        with tempfile.TemporaryDirectory() as w:
            storage = LocalStorage(Path(w) / "store")   # R2 adapter replaces this after the owner approves R2 (D-47)
            for c in ready if isinstance(ready, list) else []:
                r = execute(ctl, storage, reg, c["id"], Path(w))
                done += r.get("status") == "review"
        print(f"corrections ready={len(ready) if isinstance(ready, list) else 0} finished={done}")
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
