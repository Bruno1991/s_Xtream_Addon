# -*- coding: utf-8 -*-
"""Coloca as libs dos addons no sys.path, como o Kodi faz em tempo de execução.

Importado pelos módulos de teste. Mantém os testes rodando sem o Kodi instalado:
só o código Python puro (sem import de xbmc*) é exercitado aqui.
"""

import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ADDONS = os.path.join(ROOT, "addons")

_LIBS = [
    os.path.join(ADDONS, "script.module.sxtream.core", "lib"),
    os.path.join(ADDONS, "script.module.sxtream.epg", "lib"),
    os.path.join(ADDONS, "plugin.video.sxtream", "resources", "lib"),
    os.path.join(ADDONS, "plugin.audio.sradio", "resources", "lib"),
]

for _p in _LIBS:
    if _p not in sys.path:
        sys.path.insert(0, _p)
