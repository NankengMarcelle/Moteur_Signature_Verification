"""Connecteur de Base de Données Utilisateurs (SQL / LDAP / SQLite).

Permet au module de signature d'interagir avec la base de données des utilisateurs
(sur le Serveur 1 VM ou sur la baie MSA 2050) afin d'associer automatiquement les
certificats S/MIME aux comptes agents.
"""

from __future__ import annotations

import logging
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional

import config

logger = logging.getLogger("signature-cm.db")


class ErreurConnecteurDB(Exception):
    """Exception levée en cas d'erreur de base de données."""
    pass


class ConnecteurBaseDonnees:
    """Interface d'accès universelle à la base de données utilisateurs."""

    def __init__(self, driver: Optional[str] = None):
        self.driver = (driver or config.DB_DRIVER).lower()

    def _assurer_repertoire_sqlite(self) -> None:
        dossier = Path(config.UTILISATEURS_DB).parent
        dossier.mkdir(parents=True, exist_ok=True)

    @contextmanager
    def obtenir_connexion(self) -> Iterator[Any]:
        """Fournit un contexte de connexion selon le driver configuré."""
        if self.driver == "sqlite":
            self._assurer_repertoire_sqlite()
            conn = sqlite3.connect(str(config.UTILISATEURS_DB), timeout=10)
            conn.row_factory = sqlite3.Row
            try:
                self._initialiser_sqlite(conn)
                yield conn
                conn.commit()
            except sqlite3.Error as exc:
                conn.rollback()
                raise ErreurConnecteurDB(f"Erreur SQLite: {exc}") from exc
            except Exception:
                conn.rollback()
                raise
            finally:
                conn.close()

        elif self.driver in ("postgresql", "postgres"):
            try:
                import psycopg2
                import psycopg2.extras
            except ImportError:
                # Fallback SQLite si driver non disponible en local
                logger.warning("psycopg2 non installé, bascule sur SQLite.")
                self.driver = "sqlite"
                with self.obtenir_connexion() as conn:
                    yield conn
                return

            try:
                conn = psycopg2.connect(
                    host=config.DB_HOST,
                    port=config.DB_PORT,
                    dbname=config.DB_NAME,
                    user=config.DB_USER,
                    password=config.DB_PASS,
                    cursor_factory=psycopg2.extras.RealDictCursor,
                )
                yield conn
                conn.commit()
            except Exception as exc:
                conn.rollback()
                raise ErreurConnecteurDB(f"Erreur PostgreSQL: {exc}") from exc
            finally:
                conn.close()

        elif self.driver in ("mysql", "mariadb"):
            try:
                import mysql.connector
            except ImportError:
                logger.warning("mysql-connector non installé, bascule sur SQLite.")
                self.driver = "sqlite"
                with self.obtenir_connexion() as conn:
                    yield conn
                return

            try:
                conn = mysql.connector.connect(
                    host=config.DB_HOST,
                    port=config.DB_PORT,
                    database=config.DB_NAME,
                    user=config.DB_USER,
                    password=config.DB_PASS,
                )
                yield conn
                conn.commit()
            except Exception as exc:
                conn.rollback()
                raise ErreurConnecteurDB(f"Erreur MySQL/MariaDB: {exc}") from exc
            finally:
                conn.close()

        else:
            raise ErreurConnecteurDB(f"Driver de base de données non supporté: {self.driver}")

    def _initialiser_sqlite(self, conn: sqlite3.Connection) -> None:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS utilisateurs (
                email TEXT PRIMARY KEY COLLATE NOCASE,
                nom TEXT NOT NULL,
                cree_le TEXT NOT NULL,
                maj_le TEXT NOT NULL,
                notes TEXT NOT NULL DEFAULT ''
            )
            """
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_utilisateurs_nom ON utilisateurs(nom)"
        )


# Instance globale réutilisable
connecteur = ConnecteurBaseDonnees()
