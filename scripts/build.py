"""Empacota os addons do ecossistema sXtream e monta o repositório Kodi.

Gera:
  build/<id>-<ver>.zip                   (para instalar à mão em cada addon)
  repo/addons.xml                        (catálogo do repositório)
  repo/addons.xml.md5                    (checksum do catálogo)
  repo/zips/<id>/<id>-<ver>.zip          (zips servidos pelo repositório)
  repo/zips/<id>/icon.png, fanart.jpg    (arte exibida no navegador do Kodi)
  repo/zips/<id>/changelog-<ver>.txt     (quando existir)
  repo/index.html                        (página de download para humanos)

O conteúdo de repo/ é publicado na RAIZ do GitHub Pages, onde o addon
repository.sxtream busca addons.xml e zips/ para a atualização automática.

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
ZIPS_DIR = os.path.join(REPO_DIR, "zips")

# Não empacotar lixo de desenvolvimento.
EXCLUDE_DIRS = {"__pycache__", ".git", ".idea", ".vscode"}
EXCLUDE_EXT = {".pyc", ".pyo"}
EXCLUDE_NAMES = {".DS_Store", "Thumbs.db"}


def addon_dirs():
    for name in sorted(os.listdir(ADDONS_DIR)):
        path = os.path.join(ADDONS_DIR, name)
        if os.path.isdir(path) and os.path.exists(os.path.join(path, "addon.xml")):
            yield name, path


def read_meta(addon_path):
    root = ET.parse(os.path.join(addon_path, "addon.xml")).getroot()
    name = root.attrib.get("name", root.attrib["id"])
    version = root.attrib["version"]
    summary = ""
    for s in root.iter("summary"):
        summary = (s.text or "").strip()
        break
    return name, version, summary


def _included(root, dirs, filename):
    dirs[:] = [d for d in dirs if d not in EXCLUDE_DIRS]
    if filename in EXCLUDE_NAMES:
        return False
    return os.path.splitext(filename)[1] not in EXCLUDE_EXT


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
    os.makedirs(ZIPS_DIR)
    if os.path.isdir(BUILD_DIR):
        shutil.rmtree(BUILD_DIR)
    os.makedirs(BUILD_DIR)

    addons_root = ET.Element("addons")
    catalogo = []  # (id, name, version, summary)

    for addon_id, addon_path in addon_dirs():
        name, version, summary = read_meta(addon_path)
        # Entrada no addons.xml (o <addon> inteiro do próprio addon.xml).
        addon_el = ET.parse(os.path.join(addon_path, "addon.xml")).getroot()
        addons_root.append(addon_el)

        # Pasta do addon no repositório: repo/zips/<id>/
        repo_addon_dir = os.path.join(ZIPS_DIR, addon_id)
        os.makedirs(repo_addon_dir)
        zip_name = "%s-%s.zip" % (addon_id, version)
        zip_addon(addon_id, addon_path, os.path.join(repo_addon_dir, zip_name))
        # Cópia também em build/ para instalação manual.
        zip_addon(addon_id, addon_path, os.path.join(BUILD_DIR, zip_name))

        for art in ("icon.png", "fanart.jpg"):
            src = os.path.join(addon_path, art)
            if os.path.exists(src):
                shutil.copy2(src, os.path.join(repo_addon_dir, art))
        clog = os.path.join(addon_path, "changelog.txt")
        if os.path.exists(clog):
            shutil.copy2(clog, os.path.join(repo_addon_dir, "changelog-%s.txt" % version))

        catalogo.append((addon_id, name, version, summary))
        print("empacotado: %s %s" % (addon_id, version))

    # addons.xml + md5
    ET.indent(addons_root, space="  ")
    xml_bytes = b'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n' + ET.tostring(
        addons_root, encoding="utf-8"
    )
    addons_xml_path = os.path.join(REPO_DIR, "addons.xml")
    with open(addons_xml_path, "wb") as fh:
        fh.write(xml_bytes)
    md5 = hashlib.md5(xml_bytes).hexdigest()
    with open(addons_xml_path + ".md5", "w", encoding="utf-8") as fh:
        fh.write(md5)
    print("addons.xml md5:", md5)

    # Zip do repositório na RAIZ do Pages: ao navegar a fonte HTTP em
    # "Instalar de um arquivo ZIP", o Kodi lista os arquivos do nível atual;
    # com o zip na raiz ele aparece direto, sem precisar descer em zips/.
    repo_entry = next((c for c in catalogo if c[0] == "repository.sxtream"), None)
    if repo_entry:
        rid, _rn, rv, _rs = repo_entry
        root_zip_src = os.path.join(ZIPS_DIR, rid, "%s-%s.zip" % (rid, rv))
        if os.path.exists(root_zip_src):
            shutil.copy2(root_zip_src, os.path.join(REPO_DIR, "%s-%s.zip" % (rid, rv)))

    write_autoindex(ZIPS_DIR)
    write_landing(catalogo)
    print("repo pronto em:", REPO_DIR)


def write_autoindex(base):
    """index.html de listagem em cada pasta de zips/ (GitHub Pages não lista dirs)."""
    for root, dirs, files in os.walk(base):
        dirs.sort()
        files.sort()
        entries = ['<a href="%s/">%s/</a>' % (d, d) for d in dirs]
        entries += ['<a href="%s">%s</a>' % (f, f) for f in files if f != "index.html"]
        rel = os.path.relpath(root, REPO_DIR).replace(os.sep, "/")
        title = rel + "/"
        html = (
            '<!DOCTYPE html>\n<html><head><meta charset="utf-8">'
            "<title>%s</title></head><body>\n<h1>%s</h1>\n%s\n</body></html>\n"
            % (title, title, "<br>\n".join(entries))
        )
        with open(os.path.join(root, "index.html"), "w", encoding="utf-8") as fh:
            fh.write(html)


def write_landing(catalogo):
    """Página de download para humanos na raiz de repo/ (template em scripts/)."""
    tpl_path = os.path.join(ROOT, "scripts", "pages_index.html")
    repo_id = "repository.sxtream"
    repo_entry = next((c for c in catalogo if c[0] == repo_id), None)
    rows = []
    for aid, name, version, summary in catalogo:
        rows.append(
            "<tr><td><code>%s</code></td><td>%s</td><td>%s</td>"
            '<td><a href="zips/%s/%s-%s.zip">baixar .zip</a></td></tr>'
            % (name, aid, version, aid, aid, version)
        )
    repo_zip_link = ""
    if repo_entry:
        aid, _n, v, _s = repo_entry
        # Zip na raiz do Pages (copiado em build()): o Kodi acha direto ao
        # navegar a fonte, e o download humano também funciona.
        repo_zip_link = "%s-%s.zip" % (aid, v)
    table = "\n".join(rows)
    with open(tpl_path, encoding="utf-8") as fh:
        tpl = fh.read()
    html = tpl.replace("{{TABELA}}", table).replace("{{REPO_ZIP}}", repo_zip_link)
    with open(os.path.join(REPO_DIR, "index.html"), "w", encoding="utf-8") as fh:
        fh.write(html)


if __name__ == "__main__":
    build()
