# -*- coding: utf-8 -*-
"""Empacota os addons e monta o repositório Kodi.

Gera:
  build/<id>-<ver>.zip              (para instalar à mão em cada addon)
  repo/addons.xml                   (catálogo do repositório)
  repo/addons.xml.md5               (checksum do catálogo)
  repo/<id>/<id>-<ver>.zip          (zips servidos pelo repositório)
  repo/<id>/icon.png, fanart.jpg    (arte exibida no navegador do Kodi)

O conteúdo de repo/ é o que deve ir para o GitHub Pages (ou release) para que
o addon repository.sxtream entregue atualizações automáticas.

Uso: python scripts/build.py
"""
import hashlib
import os
import shutil
import zipfile
from xml.etree import ElementTree as ET

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ADDONS_DIR = os.path.join(ROOT, "addons")
BUILD_DIR = os.path.join(ROOT, "build")
REPO_DIR = os.path.join(ROOT, "repo")

# Não empacotar lixo de desenvolvimento.
EXCLUDE_DIRS = {"__pycache__", ".git", ".idea", ".vscode"}
EXCLUDE_EXT = {".pyc", ".pyo"}
EXCLUDE_NAMES = {".DS_Store", "Thumbs.db"}


def addon_dirs():
    for name in sorted(os.listdir(ADDONS_DIR)):
        path = os.path.join(ADDONS_DIR, name)
        if os.path.isdir(path) and os.path.exists(os.path.join(path, "addon.xml")):
            yield name, path


def read_version(addon_path):
    tree = ET.parse(os.path.join(addon_path, "addon.xml"))
    return tree.getroot().attrib["version"]


def _included(root, dirs, filename):
    dirs[:] = [d for d in dirs if d not in EXCLUDE_DIRS]
    if filename in EXCLUDE_NAMES:
        return False
    if os.path.splitext(filename)[1] in EXCLUDE_EXT:
        return False
    return True


def zip_addon(addon_id, addon_path, dest_zip):
    with zipfile.ZipFile(dest_zip, "w", zipfile.ZIP_DEFLATED) as zf:
        for root, dirs, files in os.walk(addon_path):
            for filename in files:
                if not _included(root, dirs, filename):
                    continue
                full = os.path.join(root, filename)
                rel = os.path.relpath(full, addon_path)
                # Kodi exige uma pasta de topo com o id exato do addon.
                arcname = os.path.join(addon_id, rel).replace(os.sep, "/")
                zf.write(full, arcname)


def build():
    if os.path.isdir(REPO_DIR):
        shutil.rmtree(REPO_DIR)
    os.makedirs(REPO_DIR)
    os.makedirs(BUILD_DIR, exist_ok=True)

    addons_root = ET.Element("addons")

    for addon_id, addon_path in addon_dirs():
        version = read_version(addon_path)
        # Entrada no addons.xml (o <addon> inteiro do próprio addon.xml).
        addon_el = ET.parse(os.path.join(addon_path, "addon.xml")).getroot()
        addons_root.append(addon_el)

        # Pasta do addon no repositório.
        repo_addon_dir = os.path.join(REPO_DIR, addon_id)
        os.makedirs(repo_addon_dir)
        zip_name = "%s-%s.zip" % (addon_id, version)
        zip_addon(addon_id, addon_path, os.path.join(repo_addon_dir, zip_name))
        # Cópia também em build/ para instalação manual.
        zip_addon(addon_id, addon_path, os.path.join(BUILD_DIR, zip_name))

        for art in ("icon.png", "fanart.jpg"):
            src = os.path.join(addon_path, art)
            if os.path.exists(src):
                shutil.copy2(src, os.path.join(repo_addon_dir, art))
        # changelog para o navegador do Kodi.
        clog = os.path.join(addon_path, "changelog.txt")
        if os.path.exists(clog):
            shutil.copy2(clog, os.path.join(repo_addon_dir, "changelog-%s.txt" % version))

        print("empacotado: %s %s" % (addon_id, version))

    # addons.xml + md5
    ET.indent(addons_root, space="  ")
    xml_bytes = b'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n' + \
        ET.tostring(addons_root, encoding="utf-8")
    addons_xml_path = os.path.join(REPO_DIR, "addons.xml")
    with open(addons_xml_path, "wb") as fh:
        fh.write(xml_bytes)
    md5 = hashlib.md5(xml_bytes).hexdigest()
    with open(addons_xml_path + ".md5", "w", encoding="utf-8") as fh:
        fh.write(md5)
    print("addons.xml md5:", md5)

    write_autoindex(REPO_DIR)
    print("repo pronto em:", REPO_DIR)


def write_autoindex(base):
    """Gera index.html de listagem em cada pasta do repo.

    O GitHub Pages não lista diretórios; sem isso o Kodi recebe 404 ao navegar
    na fonte HTTP. O Kodi lê a listagem pelos links <a href>: subpastas levam
    barra no fim, arquivos são o nome puro.
    """
    for root, dirs, files in os.walk(base):
        dirs.sort()
        files.sort()
        entries = ['<a href="%s/">%s/</a>' % (d, d) for d in dirs]
        entries += ['<a href="%s">%s</a>' % (f, f)
                    for f in files if f != "index.html"]
        rel = os.path.relpath(root, base).replace(os.sep, "/")
        title = "repo/" if rel == "." else "repo/%s/" % rel
        html = (
            "<!DOCTYPE html>\n<html><head><meta charset=\"utf-8\">"
            "<title>%s</title></head><body>\n<h1>%s</h1>\n%s\n</body></html>\n"
            % (title, title, "<br>\n".join(entries))
        )
        with open(os.path.join(root, "index.html"), "w", encoding="utf-8") as fh:
            fh.write(html)


if __name__ == "__main__":
    build()
