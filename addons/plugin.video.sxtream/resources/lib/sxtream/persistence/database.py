from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager, suppress
from hashlib import sha256
from itertools import count
from pathlib import Path

CURRENT_SCHEMA_VERSION = 9

# Dados de cada perfil (principal e Kids).
_PROFILE_TABLES = {
    "favorites": """
CREATE TABLE IF NOT EXISTS favorites (
    profile_id TEXT NOT NULL DEFAULT 'main',
    media_type TEXT NOT NULL,
    item_id TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (profile_id, media_type, item_id)
)""",
    # Remoções: sem elas a sincronização traria de volta o favorito apagado.
    "favorite_removals": """
CREATE TABLE IF NOT EXISTS favorite_removals (
    profile_id TEXT NOT NULL DEFAULT 'main',
    media_type TEXT NOT NULL,
    item_id TEXT NOT NULL,
    removed_at TEXT NOT NULL,
    PRIMARY KEY (profile_id, media_type, item_id)
)""",
    "playback_progress": """
CREATE TABLE IF NOT EXISTS playback_progress (
    profile_id TEXT NOT NULL DEFAULT 'main',
    media_type TEXT NOT NULL,
    item_id TEXT NOT NULL,
    position REAL NOT NULL DEFAULT 0,
    total REAL NOT NULL DEFAULT 0,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (profile_id, media_type, item_id)
)""",
}

SCHEMA = """
PRAGMA foreign_keys = ON;
CREATE TABLE IF NOT EXISTS schema_version (version INTEGER NOT NULL);

CREATE TABLE IF NOT EXISTS categories (
    media_type TEXT NOT NULL,
    category_id TEXT NOT NULL,
    name TEXT NOT NULL,
    parent_id TEXT NOT NULL DEFAULT '0',
    generation_id INTEGER NOT NULL DEFAULT 0,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (media_type, category_id)
);

CREATE TABLE IF NOT EXISTS media_items (
    media_type TEXT NOT NULL,
    item_id TEXT NOT NULL,
    category_id TEXT NOT NULL DEFAULT '',
    name TEXT NOT NULL,
    icon TEXT NOT NULL DEFAULT '',
    fanart TEXT NOT NULL DEFAULT '',
    plot TEXT NOT NULL DEFAULT '',
    extension TEXT NOT NULL DEFAULT '',
    epg_id TEXT NOT NULL DEFAULT '',
    source_name TEXT NOT NULL DEFAULT '',
    normalized_name TEXT NOT NULL DEFAULT '',
    payload_json TEXT NOT NULL DEFAULT '{}',
    generation_id INTEGER NOT NULL DEFAULT 0,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (media_type, item_id)
);

CREATE INDEX IF NOT EXISTS idx_media_items_category
ON media_items(media_type, category_id, name COLLATE NOCASE);

CREATE INDEX IF NOT EXISTS idx_media_items_search
ON media_items(media_type, name COLLATE NOCASE);

CREATE TABLE IF NOT EXISTS catalog_sync_state (
    media_type TEXT PRIMARY KEY,
    generation_id INTEGER NOT NULL,
    completed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- A que série pertence o episódio (o progresso guarda só o id do episódio).
CREATE TABLE IF NOT EXISTS episode_refs (
    item_id TEXT PRIMARY KEY,
    series_id TEXT NOT NULL,
    season INTEGER NOT NULL,
    number INTEGER NOT NULL,
    title TEXT NOT NULL DEFAULT '',
    extension TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS user_preferences (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

INSERT OR IGNORE INTO user_preferences (key, value) VALUES ('view_mode', '54');

CREATE TABLE IF NOT EXISTS tmdb_season_cache (
    series_name TEXT NOT NULL,
    season_num INTEGER NOT NULL,
    payload_json TEXT NOT NULL DEFAULT '{}',
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (series_name, season_num)
);
"""

SCHEMA += ";".join(_PROFILE_TABLES.values()) + ";"

_FTS_TRIGGERS = ("trg_media_items_ai", "trg_media_items_ad", "trg_media_items_au")


def _build_fts5_schema(tokenize_clause: str = "") -> str:
    extra = f",\n    tokenize='{tokenize_clause}'" if tokenize_clause else ""
    return f"""
CREATE VIRTUAL TABLE IF NOT EXISTS media_items_fts USING fts5(
    media_type UNINDEXED,
    item_id UNINDEXED,
    name,
    plot,
    category_id UNINDEXED,
    content='media_items',
    content_rowid='rowid'{extra}
);

CREATE TRIGGER IF NOT EXISTS trg_media_items_ai AFTER INSERT ON media_items BEGIN
    INSERT INTO media_items_fts(rowid, media_type, item_id, name, plot, category_id)
    VALUES (new.rowid, new.media_type, new.item_id, new.name, new.plot, new.category_id);
END;

CREATE TRIGGER IF NOT EXISTS trg_media_items_ad AFTER DELETE ON media_items BEGIN
    INSERT INTO media_items_fts(
        media_items_fts, rowid, media_type, item_id, name, plot, category_id
    )
    VALUES ('delete', old.rowid, old.media_type, old.item_id, old.name, old.plot, old.category_id);
END;

CREATE TRIGGER IF NOT EXISTS trg_media_items_au AFTER UPDATE ON media_items BEGIN
    INSERT INTO media_items_fts(
        media_items_fts, rowid, media_type, item_id, name, plot, category_id
    )
    VALUES ('delete', old.rowid, old.media_type, old.item_id, old.name, old.plot, old.category_id);
    INSERT INTO media_items_fts(rowid, media_type, item_id, name, plot, category_id)
    VALUES (new.rowid, new.media_type, new.item_id, new.name, new.plot, new.category_id);
END;
"""


FTS5_SCHEMA = _build_fts5_schema("unicode61 remove_diacritics 2")
FTS5_FALLBACK_SCHEMA = _build_fts5_schema()


def _drop_fts_triggers(connection: sqlite3.Connection) -> None:
    for trigger in _FTS_TRIGGERS:
        with suppress(Exception):
            connection.execute(f"DROP TRIGGER IF EXISTS {trigger}")


def _rebuild_fts(connection: sqlite3.Connection) -> None:
    try:
        connection.execute("INSERT INTO media_items_fts(media_items_fts) VALUES ('rebuild')")
        connection.executescript(FTS5_SCHEMA)
    except Exception:
        with suppress(Exception):
            connection.executescript(FTS5_FALLBACK_SCHEMA)


def _ensure_covering_indexes(connection: sqlite3.Connection) -> None:
    connection.execute(
        "CREATE INDEX IF NOT EXISTS idx_media_items_normalized "
        "ON media_items(media_type, normalized_name)"
    )
    connection.execute(
        "CREATE INDEX IF NOT EXISTS idx_favorites_order "
        "ON favorites(profile_id, media_type, created_at DESC, item_id)"
    )
    connection.execute(
        "CREATE INDEX IF NOT EXISTS idx_categories_order "
        "ON categories(media_type, name COLLATE NOCASE)"
    )


def _split_by_profile(connection: sqlite3.Connection) -> None:
    """Versão 9: o que já existe passa a ser do perfil principal; ou muda tudo, ou nada."""
    connection.commit()
    connection.execute("BEGIN IMMEDIATE")
    for table, create in _PROFILE_TABLES.items():
        columns = [row["name"] for row in connection.execute(f"PRAGMA table_info({table})")]
        if "profile_id" in columns:
            continue  # o serviço e o plugin podem abrir o banco antigo ao mesmo tempo
        names = ", ".join(columns)
        connection.execute(f"ALTER TABLE {table} RENAME TO {table}_v8")
        connection.execute(create)
        connection.execute(f"INSERT INTO {table} ({names}) SELECT {names} FROM {table}_v8")
        connection.execute(f"DROP TABLE {table}_v8")
    connection.execute("UPDATE schema_version SET version = 9")


def _setup_fts(connection: sqlite3.Connection) -> bool:
    """Configura FTS5 ou remove triggers caso FTS5 não esteja compilado no SQLite."""
    fts_flavor: str | None = None
    try:
        connection.execute(
            "CREATE VIRTUAL TABLE IF NOT EXISTS temp._probe_fts5 "
            "USING fts5(x, tokenize='unicode61 remove_diacritics 2')"
        )
        connection.execute("DROP TABLE IF EXISTS temp._probe_fts5")
        fts_flavor = "unicode61"
    except Exception:
        try:
            connection.execute("CREATE VIRTUAL TABLE IF NOT EXISTS temp._probe_fts5 USING fts5(x)")
            connection.execute("DROP TABLE IF EXISTS temp._probe_fts5")
            fts_flavor = "basic"
        except Exception:
            fts_flavor = None

    if fts_flavor is not None:
        with suppress(Exception):
            connection.executescript(
                FTS5_SCHEMA if fts_flavor == "unicode61" else FTS5_FALLBACK_SCHEMA
            )
            return True

    _drop_fts_triggers(connection)
    with suppress(Exception):
        connection.execute("DROP TABLE IF EXISTS media_items_fts")
    return False


_ACCOUNT_KEY = "account"


def _read_account(connection: sqlite3.Connection) -> str:
    row = connection.execute(
        "SELECT value FROM user_preferences WHERE key = ?", (_ACCOUNT_KEY,)
    ).fetchone()
    return str(row["value"]) if row else ""


class Database:
    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.fts_available = False
        self.account = ""  # conta dona do banco, lida em initialize()

    def claim(self, account: str) -> None:
        """Fica com o banco se ele não tem dono; o serviço e o plugin podem chegar juntos."""
        with self.connect() as connection:
            connection.execute(
                "INSERT OR IGNORE INTO user_preferences (key, value) VALUES (?, ?)",
                (_ACCOUNT_KEY, account),
            )
            self.account = _read_account(connection)

    def set_account(self, account: str) -> None:
        with self.connect() as connection:
            connection.execute(
                "INSERT OR REPLACE INTO user_preferences (key, value) VALUES (?, ?)",
                (_ACCOUNT_KEY, account),
            )
        self.account = account

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        connection = sqlite3.connect(self.path, timeout=10)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA journal_mode = WAL")
        connection.execute("PRAGMA busy_timeout = 10000")
        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def optimize(self) -> None:
        """Executa otimização de estatísticas e query planner no SQLite."""
        with suppress(Exception), self.connect() as connection:
            connection.execute("PRAGMA optimize")

    def initialize(self) -> None:
        """Cria ou migra o banco; já pronto, só lê, para não disputar a escrita a cada clique.

        Tabela ou gatilho novo só chega a quem já tem o banco se a versão do schema subir.
        """
        with self.connect() as connection:
            ready = connection.execute("PRAGMA user_version").fetchone()[0]
            if ready == CURRENT_SCHEMA_VERSION:
                self.fts_available = (
                    connection.execute(
                        "SELECT 1 FROM sqlite_master WHERE name = 'media_items_fts'"
                    ).fetchone()
                    is not None
                )
                self.account = _read_account(connection)
                return
            self._create_or_migrate(connection)
            connection.execute(f"PRAGMA user_version = {CURRENT_SCHEMA_VERSION}")
            self.account = _read_account(connection)

    def _create_or_migrate(self, connection: sqlite3.Connection) -> None:
        connection.executescript(SCHEMA)
        self.fts_available = _setup_fts(connection)

        row = connection.execute("SELECT version FROM schema_version LIMIT 1").fetchone()
        if row is None:
            connection.execute(
                "INSERT INTO schema_version(version) VALUES (?)",
                (CURRENT_SCHEMA_VERSION,),
            )
            _ensure_covering_indexes(connection)
            return

        version = int(row["version"])
        if version > CURRENT_SCHEMA_VERSION:
            raise RuntimeError(f"Schema sXtream não suportado: {version}")

        if version < 4:
            columns = {
                str(item["name"])
                for item in connection.execute("PRAGMA table_info(media_items)").fetchall()
            }
            if "epg_id" not in columns:
                connection.execute(
                    "ALTER TABLE media_items ADD COLUMN epg_id TEXT NOT NULL DEFAULT ''"
                )
            connection.execute("DROP TABLE IF EXISTS epg_programs")
            connection.execute("UPDATE schema_version SET version = ?", (4,))

        if version < 5:
            if self.fts_available:
                _drop_fts_triggers(connection)
            columns = {
                str(item["name"])
                for item in connection.execute("PRAGMA table_info(media_items)").fetchall()
            }
            if "source_name" not in columns:
                connection.execute(
                    "ALTER TABLE media_items ADD COLUMN source_name TEXT NOT NULL DEFAULT ''"
                )
            if "normalized_name" not in columns:
                connection.execute(
                    "ALTER TABLE media_items ADD COLUMN normalized_name TEXT NOT NULL DEFAULT ''"
                )

            from sxtream_epg import (
                clean_channel_title,
                normalize_channel_name,
                normalize_search_term,
            )

            rows = connection.execute(
                "SELECT media_type, item_id, name FROM media_items"
            ).fetchall()
            updates = []
            for item in rows:
                source_name = str(item["name"])
                if str(item["media_type"]) == "live":
                    display_name = clean_channel_title(source_name)
                    normalized_name = normalize_channel_name(source_name)
                else:
                    display_name = source_name
                    normalized_name = normalize_search_term(source_name)
                updates.append(
                    (
                        display_name,
                        source_name,
                        normalized_name,
                        item["media_type"],
                        item["item_id"],
                    )
                )
            connection.executemany(
                """
                UPDATE media_items
                SET name = ?, source_name = ?, normalized_name = ?
                WHERE media_type = ? AND item_id = ?
                """,
                updates,
            )
            connection.execute("UPDATE schema_version SET version = ?", (5,))
            if self.fts_available:
                _rebuild_fts(connection)

        if version < 8:
            if self.fts_available:
                _drop_fts_triggers(connection)

            from sxtream_epg import normalize_search_term

            rows = connection.execute(
                "SELECT media_type, item_id, name, source_name, normalized_name "
                "FROM media_items WHERE media_type != 'live' OR normalized_name = ''"
            ).fetchall()
            vod_updates = [
                (
                    normalize_search_term(str(item["source_name"]) or str(item["name"])),
                    item["media_type"],
                    item["item_id"],
                )
                for item in rows
            ]
            if vod_updates:
                connection.executemany(
                    "UPDATE media_items SET normalized_name = ? "
                    "WHERE media_type = ? AND item_id = ?",
                    vod_updates,
                )

            connection.execute("UPDATE schema_version SET version = ?", (8,))
            if self.fts_available:
                _rebuild_fts(connection)

        if version < 9:
            _split_by_profile(connection)

        _ensure_covering_indexes(connection)


_FIRST_DATABASE = "sxtream.db"


def _fingerprints(username: str, password: str, server: str) -> list[str]:
    return [
        sha256(f"sxtream|{value}".encode()).hexdigest()[:16]
        for value in (username, f"{username}|{password}", server.lower().rstrip("/"))
    ]


def is_same_account(saved: str, account: str) -> bool:
    """Mesmo usuário e, além dele, a mesma senha ou o mesmo endereço.

    Assim trocar só a senha ou só o endereço não perde os favoritos, e usuários iguais em
    provedores diferentes não se misturam.
    """
    ours, theirs = account.split("|"), saved.split("|")
    return len(ours) == len(theirs) == 3 and (
        ours[0] == theirs[0] and (ours[1] == theirs[1] or ours[2] == theirs[2])
    )


def open_account_database(
    folder: str | Path, username: str, password: str, server: str
) -> Database:
    """Banco da conta: cada uma tem catálogo, favoritos e progresso próprios.

    ``sxtream.db`` fica com a primeira conta que o usar, o que preserva os dados de quem já
    tinha o add-on.
    """
    root = Path(folder)
    account = "|".join(_fingerprints(username, password, server)) if username and password else ""
    first = Database(root / _FIRST_DATABASE)
    first.initialize()
    if account and not first.account:
        first.claim(account)
    if first.account == account:
        return first

    if not account:
        database = Database(root / "sxtream-sem-conta.db")
        database.initialize()
        return database

    candidates = [first]
    for path in root.glob("sxtream-*.db"):
        database = Database(path)
        database.initialize()
        if database.account == account:
            return database
        candidates.append(database)
    for database in candidates:
        if is_same_account(database.account, account):
            database.set_account(account)
            return database
    # O nome é só um número: ele aparece na tela e não pode dizer nada sobre a conta.
    for number in count(2):
        database = Database(root / f"sxtream-{number}.db")
        database.initialize()
        if not database.account:
            database.claim(account)
        if database.account == account:
            return database
    raise AssertionError("inalcançável")


def clear_catalogs(folder: str | Path) -> None:
    """Apaga o catálogo de todas as contas do aparelho; favoritos e progresso ficam."""
    root = Path(folder)
    for path in (root / _FIRST_DATABASE, *root.glob("sxtream-*.db")):
        database = Database(path)
        database.initialize()
        with database.connect() as connection:
            for table in ("categories", "media_items", "catalog_sync_state", "tmdb_season_cache"):
                connection.execute(f"DELETE FROM {table}")
            connection.commit()
            with suppress(sqlite3.Error):  # em uso: o espaço é devolvido na próxima limpeza
                connection.execute("VACUUM")
