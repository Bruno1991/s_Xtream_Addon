"""Diálogos e menus interativos de sincronização LAN e gerenciamento de estado."""

from __future__ import annotations

import json
import os
import socket
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from sxtream.app.services import AppContainer


def _get_local_ip() -> str:
    """Detecta o IP local do dispositivo na rede interna."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("8.8.8.8", 80))
            return s.getsockname()[0]
    except Exception:
        return "127.0.0.1"


def _exception_fingerprint(exc: Exception) -> str:
    """Gera rastreio útil sem mensagem, URL, credencial ou caminho pessoal."""
    frames: list[str] = []
    traceback = exc.__traceback__
    while traceback is not None:
        filename = os.path.basename(traceback.tb_frame.f_code.co_filename)
        frames.append(f"{filename}:{traceback.tb_lineno}")
        traceback = traceback.tb_next
    return " > ".join(frames[-8:]) or "sem-rastreio"


def show_sync_dialog(app: AppContainer) -> None:
    """Exibe o menu modal de sincronização e gerenciamento de dados do sXtream."""
    import xbmc
    import xbmcgui
    from sxtream_core.notifications import (
        notify_error,
        notify_info,
        notify_success,
        sanitize_error_message,
    )

    from sxtream.app.backup import apply_import_payload, build_export_payload
    from sxtream.app.sync import sync_full_catalog

    options = [
        "Sincronizar Tudo (Catálogo + EPG)",
        "Sincronizar Catálogo Completo (Xtream)",
        "Sincronizar Guia de Programação (EPG)",
        "Sincronizar com Outros Aparelhos (App sXtream e Kodi)",
        "Exportar Backup (Salvar Arquivo)",
        "Importar Backup (Restaurar Arquivo)",
        "Limpar Catálogo e Cache Local",
    ]

    dialog = xbmcgui.Dialog()
    choice = dialog.select("sXtream — Sincronizar Dados", options)

    if choice == 0:
        if not sync_full_catalog(app):
            return
        progress = xbmcgui.DialogProgress()
        progress.create("sXtream", "Sincronizando Guia de Programação (EPG)...")
        try:
            progress.update(50, "Baixando guia de programação (EPG)...")
            result = app.sync_epg(refresh_live_catalog=False)
            progress.update(100, "Sincronização concluída!")
            notify_success(
                "sXtream",
                f"Tudo atualizado! {result.get('program_count', 0)} programas no guia.",
            )
            xbmc.executebuiltin("Container.Refresh")
        except Exception as exc:
            notify_error("sXtream", f"Falha na sincronização do EPG: {sanitize_error_message(exc)}")
        finally:
            progress.close()

    elif choice == 1:
        if sync_full_catalog(app):
            xbmc.executebuiltin("Container.Refresh")

    elif choice == 2:
        if not app.xtream.is_configured:
            notify_error("sXtream", "Configure os dados do Xtream antes de sincronizar o EPG")
            return
        progress = xbmcgui.DialogProgress()
        progress.create("sXtream", "Sincronizando guia oficial Claro TV+...")
        try:
            progress.update(10, "Atualizando grade e horários...")
            result = app.sync_epg(refresh_live_catalog=True)
            progress.update(100, "EPG atualizado")
            message = (
                f"EPG ({result.get('source', 'local')}): "
                f"{result['channel_count']} canais e {result['program_count']} programas"
            )
            if result.get("program_count"):
                notify_success("sXtream", message)
            else:
                notify_info("sXtream", f"{message}. O provedor não enviou horários.")
            xbmc.executebuiltin("Container.Refresh")
        except Exception as exc:
            from sxtream_epg import EpgSyncError

            error_code = getattr(exc, "code", "EPG-UNEXPECTED")
            xbmc.log(
                f"[sXtream][EPG] {type(exc).__name__} {error_code} ({_exception_fingerprint(exc)})",
                xbmc.LOGERROR,
            )
            if isinstance(exc, EpgSyncError):
                message = str(exc)
            else:
                message = f"Falha interna ao processar o guia [{error_code}]"
            notify_error("sXtream", message)
        finally:
            progress.close()

    elif choice == 3:
        progress = xbmcgui.DialogProgress()
        progress.create("sXtream", "Procurando aparelhos da mesma conta na rede local...")
        try:
            progress.update(30, "Trocando favoritos e progresso...")
            result = app.sync_lan()
            if result["peers_synced"]:
                notify_success(
                    "sXtream",
                    f"{result['peers_synced']} aparelho(s): "
                    f"+{result['favorites_added']} / -{result['favorites_removed']} favoritos, "
                    f"{result['progress_updated']} progresso(s)",
                )
                xbmc.executebuiltin("Container.Refresh")
            elif result["peers_found"]:
                notify_error("sXtream", "Aparelho encontrado, mas a troca de dados falhou.")
            else:
                dialog.ok(
                    "sXtream — Sincronizar Aparelhos",
                    "Nenhum outro aparelho com a mesma conta foi encontrado.\n\n"
                    f"Seu IP Local: {_get_local_ip()}\n"
                    "Deixe o app sXtream aberto na tela (ou o Kodi ligado) no outro aparelho, "
                    "na mesma rede, com o mesmo usuário e senha e a versão mais recente.",
                )
        except Exception as exc:
            notify_error("sXtream", f"Erro na sincronização LAN: {sanitize_error_message(exc)}")
        finally:
            progress.close()

    elif choice == 4:
        profile_path = app.settings.get("profile_path", "")
        if not profile_path:
            notify_error("sXtream", "Caminho do perfil não localizado")
            return

        export_data = build_export_payload(app)
        export_file = os.path.join(profile_path, "stv_backup.json")
        try:
            with open(export_file, "w", encoding="utf-8") as f:
                json.dump(export_data, f, indent=2, ensure_ascii=False)
            notify_success("sXtream", "Backup salvo em stv_backup.json")
        except Exception as exc:
            notify_error("sXtream", f"Erro ao exportar: {sanitize_error_message(exc)}")

    elif choice == 5:
        profile_path = app.settings.get("profile_path", "")
        export_file = os.path.join(profile_path, "stv_backup.json")
        if not os.path.exists(export_file):
            dialog.ok(
                "sXtream — Importar Dados",
                "Nenhum arquivo stv_backup.json encontrado na pasta de perfil.",
            )
            return

        try:
            with open(export_file, encoding="utf-8") as f:
                data = json.load(f)
            count = apply_import_payload(app, data)
            notify_success("sXtream", f"{count} favoritos restaurados com sucesso!")
            xbmc.executebuiltin("Container.Refresh")
        except Exception as exc:
            notify_error("sXtream", f"Erro ao importar: {sanitize_error_message(exc)}")

    elif choice == 6:
        confirm = dialog.yesno(
            "sXtream — Limpar Cache",
            "Deseja apagar todo o catálogo local e forçar novo download?",
        )
        if confirm:
            try:
                with app.database.connect() as conn:
                    conn.execute("DELETE FROM categories")
                    conn.execute("DELETE FROM media_items")
                    conn.execute("DELETE FROM catalog_sync_state")
                    conn.execute("DELETE FROM tmdb_season_cache")
                app.epg.clear("")
                notify_success("sXtream", "Catálogo local limpo com sucesso!")
                xbmc.executebuiltin("Container.Refresh")
            except Exception as exc:
                notify_error("sXtream", f"Erro ao limpar banco: {sanitize_error_message(exc)}")
