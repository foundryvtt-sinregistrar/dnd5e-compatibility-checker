#!/usr/bin/env python3
"""Reversible patch for the QA installation of Patrol 5.0.12."""

import argparse
import hashlib
import json
import os
import shutil
import tempfile
from pathlib import Path


ORIGINAL_SHA256 = "2642285b0d1268f72d394c6c939c52ae01f5c3fb970aa2c2490206e46d20140a"
PATCHED_SHA256 = "e22a71c58371d50200c4e71d7750f0e01503f9b744240b3aa480aeea802ad4c2"
ORIGINAL_OPTIONS = b'{types:["patrolArea"],label:game.i18n.localize("TYPES.RegionBehavior.patrol.patrolArea")}'
# Foundry localizes the registered label. The options keep the original byte length.
PATCHED_OPTIONS = b'{types:[behaviorKey], makeDefault: true, label: "TYPES.RegionBehavior.patrol.patrolArea"}'


def patch(module_dir, *, revert=False):
    module_dir = module_dir.resolve(strict=True)
    manifest = json.loads((module_dir / "module.json").read_text(encoding="utf-8-sig"))
    if (manifest.get("id"), manifest.get("version"), manifest.get("esmodules")) != ("patrol", "5.0.12", ["index.js"]):
        raise ValueError("Se esperaba el módulo Patrol 5.0.12 con index.js como entrada")

    bundle = module_dir / "index.js"
    if bundle.is_symlink() or not bundle.is_file():
        raise ValueError("index.js debe ser un archivo del directorio del módulo")
    current = bundle.read_bytes()
    current_hash = hashlib.sha256(current).hexdigest()
    before, after = ORIGINAL_SHA256, PATCHED_SHA256
    old, new = ORIGINAL_OPTIONS, PATCHED_OPTIONS
    if revert:
        before, after = after, before
        old, new = new, old
    if current_hash == after:
        return "index.js ya coincide con el estado solicitado"
    if current_hash != before or current.count(old) != 1:
        raise ValueError(f"El empaquetado no coincide con el SHA-256 esperado: {current_hash}")

    updated = current.replace(old, new, 1)
    if len(updated) != len(current) or hashlib.sha256(updated).hexdigest() != after:
        raise ValueError("El resultado del parche no coincide con el SHA-256 esperado")

    with tempfile.NamedTemporaryFile(dir=module_dir, prefix=".patrol-sheet-", delete=False) as handle:
        temporary = Path(handle.name)
    try:
        temporary.write_bytes(updated)
        shutil.copymode(bundle, temporary)
        if bundle.read_bytes() != current:
            raise ValueError("index.js cambió durante la operación")
        os.replace(temporary, bundle)
    finally:
        temporary.unlink(missing_ok=True)
    return f"index.js actualizado. SHA-256: {after}"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("module_dir", type=Path, help="Directorio del módulo Patrol instalado en QA")
    parser.add_argument("--revert", action="store_true", help="Restaurar el archivo original verificado")
    args = parser.parse_args()
    try:
        print(patch(args.module_dir, revert=args.revert))
    except (OSError, ValueError) as error:
        parser.exit(1, f"Patrol: {error}\n")


if __name__ == "__main__":
    main()
