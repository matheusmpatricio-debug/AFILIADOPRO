#!/usr/bin/env python3
"""Runner unico de testes do AfiliadoPro.

Cobre os testes de `tests/` (pytest) e os scripts de verificacao avulsos que
usam o projeto. Nenhum teste escreve no banco real: quem precisa de banco usa
arquivo temporario (ver tests/conftest.py).

Uso:
    python run_tests.py            # suíte completa
    python run_tests.py -q         # modo quiet
"""
import os
import subprocess
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
TESTS_DIR = os.path.join(BASE, "tests")

# scripts de verificacao que rodam sem rede/estado (asserts puros)
SCRIPTS = []


def run_pytest():
    env = dict(os.environ)
    env["PYTHONPATH"] = BASE + os.pathsep + env.get("PYTHONPATH", "")
    cmd = [sys.executable, "-m", "pytest", TESTS_DIR, "-q"]
    return subprocess.run(cmd, cwd=BASE, env=env).returncode


def run_scripts():
    env = dict(os.environ)
    env["PYTHONPATH"] = BASE + os.pathsep + env.get("PYTHONPATH", "")
    falhas = []
    for s in SCRIPTS:
        if not os.path.exists(s):
            continue
        print(f"\n{'=' * 60}\n[RUN] {os.path.relpath(s, BASE)}\n{'=' * 60}")
        res = subprocess.run([sys.executable, s], cwd=BASE, env=env,
                             capture_output=True, text=True)
        print(res.stdout)
        if res.returncode != 0:
            falhas.append(s)
            print("STDERR:", res.stderr)
    return falhas


def main():
    print("AfiliadoPro - suíte de testes")
    rc = run_pytest()
    falhas = run_scripts() if rc == 0 else []
    if rc != 0:
        print(f"\n[PYTEST] falhou (exit {rc})")
    if falhas:
        print(f"\n[SCRIPTS] falha em: {falhas}")
    ok = rc == 0 and not falhas
    print("\nRESULTADO:", "TUDO OK" if ok else "FALHAS")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
