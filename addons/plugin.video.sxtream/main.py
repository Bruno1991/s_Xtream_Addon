# -*- coding: utf-8 -*-
"""Ponto de entrada do plugin.video.sxtream.

Kodi chama este arquivo com:
  sys.argv[0] = plugin://plugin.video.sxtream/
  sys.argv[1] = handle (int)
  sys.argv[2] = ?querystring
"""
import sys

from resources.lib import router


def main():
    query = sys.argv[2] if len(sys.argv) > 2 else ""
    router.dispatch(query)


if __name__ == "__main__":
    main()
