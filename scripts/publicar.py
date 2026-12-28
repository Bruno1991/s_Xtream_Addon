"""Publica uma versão do addon: valida, empacota, marca a tag e cria o Release.

Fluxo (só rodar com OK do usuário):
  1. confere que tudo está na main do GitHub e roda os testes;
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


def exigir_tudo_no_github():
    """O que vai para o Release tem de ser exatamente o que está na main do GitHub."""
    run(["git", "fetch", "origin", "main"])
    pendente = subprocess.check_output(["git", "status", "--porcelain"], cwd=ROOT, text=True)
    local, remoto = subprocess.check_output(
        ["git", "rev-parse", "HEAD", "origin/main"], cwd=ROOT, text=True
    ).split()
    if pendente or local != remoto:
        sys.exit("Faça o commit e o push de tudo na main antes de publicar.")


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
    import glob

    tag = "v%s" % version
    run(["git", "tag", "-a", tag, "-m", "sXtream Kodi %s" % tag])
    run(["git", "push", "origin", tag])
    repo_zip = zip_repo()
    # Todos os zips de addons + o repo/ zipado.
    assets = sorted(glob.glob(os.path.join(BUILD_DIR, "*.zip")))
    if repo_zip not in assets:
        assets.append(repo_zip)
    run(
        [
            "gh",
            "release",
            "create",
            tag,
            *assets,
            "--title",
            "sXtream Kodi %s" % tag,
            "--notes",
            "Ecossistema sXtream para Kodi — versão %s. "
            "Instale o repository.sxtream para atualização automática." % version,
        ]
    )


def publish_pages():
    """Publica o conteúdo de repo/ na RAIZ da branch gh-pages (worktree temporário).

    A raiz do gh-pages é a raiz do GitHub Pages, exatamente de onde o addon
    repository.sxtream busca addons.xml e zips/.
    """
    tmp = tempfile.mkdtemp(prefix="sx-pages-")
    try:
        # Prioriza o gh-pages REMOTO (evita history divergente/non-fast-forward).
        subprocess.run(["git", "fetch", "origin", "gh-pages"], cwd=ROOT)
        remote = (
            subprocess.run(
                ["git", "show-ref", "--verify", "--quiet", "refs/remotes/origin/gh-pages"], cwd=ROOT
            ).returncode
            == 0
        )
        local = (
            subprocess.run(
                ["git", "show-ref", "--verify", "--quiet", "refs/heads/gh-pages"], cwd=ROOT
            ).returncode
            == 0
        )
        if local:
            run(["git", "branch", "-D", "gh-pages"])
        if remote:
            run(["git", "worktree", "add", "-B", "gh-pages", tmp, "origin/gh-pages"])
        else:
            run(["git", "worktree", "add", "--orphan", "-b", "gh-pages", tmp])
        # Limpa tudo que havia no gh-pages (menos .git) e copia repo/ para a raiz.
        for name in os.listdir(tmp):
            if name == ".git":
                continue
            p = os.path.join(tmp, name)
            shutil.rmtree(p) if os.path.isdir(p) else os.remove(p)
        for name in os.listdir(REPO_DIR):
            src = os.path.join(REPO_DIR, name)
            dst = os.path.join(tmp, name)
            shutil.copytree(src, dst) if os.path.isdir(src) else shutil.copy2(src, dst)
        # .nojekyll: impede o Jekyll de esconder pastas/arquivos do feed.
        open(os.path.join(tmp, ".nojekyll"), "w").close()
        subprocess.run(["git", "add", "-A"], cwd=tmp, check=True)
        subprocess.run(
            ["git", "commit", "-m", "chore(pages): atualiza repo Kodi sXtream"], cwd=tmp, check=True
        )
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
    if not args.so_build:
        exigir_tudo_no_github()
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
