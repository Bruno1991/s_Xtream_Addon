# -*- coding: utf-8 -*-
"""Publica uma versão do addon: valida, empacota, marca a tag e cria o Release.

Fluxo (só rodar com OK do usuário):
  1. roda os testes;
  2. roda o build (gera build/ e repo/);
  3. cria a tag vX.Y.Z (da versão de plugin.video.sxtream) e faz push;
  4. cria o GitHub Release vX.Y.Z com os zips de build/ e o repo/ zipado;
  5. com --pages, publica o conteúdo de repo/ na branch gh-pages
     (necessário para a atualização automática dentro do Kodi).

Uso:
  python scripts/publicar.py                 # valida + build + tag + release
  python scripts/publicar.py --so-build      # só valida e empacota
  python scripts/publicar.py --pages         # também publica repo/ no gh-pages
"""
import argparse
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile
from xml.etree import ElementTree as ET

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PLUGIN = os.path.join(ROOT, "addons", "plugin.video.sxtream", "addon.xml")
REPO_DIR = os.path.join(ROOT, "repo")
BUILD_DIR = os.path.join(ROOT, "build")


def run(cmd, **kw):
    print("$", " ".join(cmd))
    subprocess.run(cmd, check=True, cwd=ROOT, **kw)


def plugin_version():
    return ET.parse(PLUGIN).getroot().attrib["version"]


def validar():
    run([sys.executable, "-m", "unittest", "discover", "-s", "tests"])


def build():
    run([sys.executable, os.path.join("scripts", "build.py")])


def zip_repo():
    out = os.path.join(BUILD_DIR, "repo.zip")
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zf:
        for root, _dirs, files in os.walk(REPO_DIR):
            for f in files:
                full = os.path.join(root, f)
                zf.write(full, os.path.relpath(full, REPO_DIR))
    return out


def tag_and_release(version):
    tag = "v%s" % version
    run(["git", "tag", "-a", tag, "-m", "sXtream Kodi %s" % tag])
    run(["git", "push", "origin", tag])
    repo_zip = zip_repo()
    assets = [
        os.path.join(BUILD_DIR, "plugin.video.sxtream-%s.zip" % version),
        os.path.join(BUILD_DIR, "repository.sxtream-%s.zip" % version),
        repo_zip,
    ]
    run(["gh", "release", "create", tag, *assets,
         "--title", "sXtream Kodi %s" % tag,
         "--notes", "Addon de vídeo Xtream para Kodi — versão %s." % version])


def publish_pages():
    """Publica repo/ na branch gh-pages via worktree temporário."""
    tmp = tempfile.mkdtemp(prefix="sx-pages-")
    try:
        # Cria a branch gh-pages se não existir.
        exists = subprocess.run(["git", "show-ref", "--verify", "--quiet",
                                 "refs/heads/gh-pages"], cwd=ROOT).returncode == 0
        if not exists:
            run(["git", "worktree", "add", "--orphan", "-b", "gh-pages", tmp])
        else:
            run(["git", "worktree", "add", tmp, "gh-pages"])
        # Limpa e copia repo/ para a raiz do gh-pages, dentro de /repo.
        dest = os.path.join(tmp, "repo")
        if os.path.isdir(dest):
            shutil.rmtree(dest)
        shutil.copytree(REPO_DIR, dest)
        subprocess.run(["git", "add", "-A"], cwd=tmp, check=True)
        subprocess.run(["git", "commit", "-m", "chore(pages): atualiza repo Kodi"],
                       cwd=tmp, check=True)
        subprocess.run(["git", "push", "origin", "gh-pages"], cwd=tmp, check=True)
    finally:
        subprocess.run(["git", "worktree", "remove", "--force", tmp], cwd=ROOT)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--so-build", action="store_true", help="só valida e empacota")
    ap.add_argument("--pages", action="store_true", help="também publica repo/ no gh-pages")
    args = ap.parse_args()

    version = plugin_version()
    print("== sXtream Kodi %s ==" % version)
    validar()
    build()
    if args.so_build:
        print("Pronto (só build). Zips em build/ e repositório em repo/.")
        return
    tag_and_release(version)
    if args.pages:
        publish_pages()
    print("Publicado:", version)


if __name__ == "__main__":
    main()
