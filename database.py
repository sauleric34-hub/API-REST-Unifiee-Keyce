"""
Module Base de Données — Application Unifiée
Gestion de Notes + Détection de Faux Billets
Persistance SQLite avec validation stricte.
"""

import sqlite3
import json
import uuid
import os
from datetime import datetime, timezone
from werkzeug.security import generate_password_hash, check_password_hash

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "app_database.db")


def get_connection():
    """Retourne une connexion SQLite avec row_factory."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def initialiser_db():
    """Crée toutes les tables nécessaires à l'application."""
    conn = get_connection()
    cursor = conn.cursor()

    # ── Table Utilisateurs (Authentification & Rôles) ──
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL CHECK(role IN ('professeur', 'etudiant')),
            first_name TEXT NOT NULL,
            last_name TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
    ''')

    # ── Table Étudiants ──
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS students (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER UNIQUE,
            first_name TEXT NOT NULL,
            last_name TEXT NOT NULL,
            grade_level TEXT NOT NULL DEFAULT 'Bachelor 2',
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE SET NULL
        )
    ''')

    # ── Table Notes ──
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS grades (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL,
            subject TEXT NOT NULL,
            score REAL NOT NULL CHECK(score >= 0 AND score <= 20),
            date_added TEXT NOT NULL,
            added_by_prof_id INTEGER NOT NULL,
            FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE,
            FOREIGN KEY (added_by_prof_id) REFERENCES users(id)
        )
    ''')

    # ── Table Historique Détection Billets ──
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS detections (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            analysis_uuid TEXT UNIQUE NOT NULL,
            image_name TEXT NOT NULL,
            is_genuine INTEGER NOT NULL,
            confidence REAL NOT NULL,
            decision TEXT NOT NULL,
            score_global INTEGER NOT NULL,
            analyzed_by_prof_id INTEGER NOT NULL,
            analysis_date TEXT NOT NULL,
            details_json TEXT,
            FOREIGN KEY (analyzed_by_prof_id) REFERENCES users(id)
        )
    ''')

    conn.commit()
    conn.close()
    print("[DB] Base de données initialisée avec succès.")


# ═══════════════════════════════════════════════════════════════
# UTILISATEURS
# ═══════════════════════════════════════════════════════════════

def creer_utilisateur(username, password, role, first_name, last_name):
    """Crée un nouvel utilisateur avec mot de passe haché."""
    conn = get_connection()
    try:
        with conn:
            conn.execute(
                "INSERT INTO users (username, password_hash, role, first_name, last_name, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                (username, generate_password_hash(password), role, first_name, last_name,
                 datetime.now(timezone.utc).isoformat())
            )
            user = conn.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()

            # Si c'est un étudiant, créer automatiquement l'entrée dans la table students
            if role == "etudiant":
                conn.execute(
                    "INSERT INTO students (user_id, first_name, last_name) VALUES (?, ?, ?)",
                    (user["id"], first_name, last_name)
                )
            return dict(user)
    except sqlite3.IntegrityError:
        return None
    finally:
        conn.close()


def authentifier_utilisateur(username, password):
    """Vérifie les identifiants et retourne l'utilisateur ou None."""
    conn = get_connection()
    try:
        user = conn.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
        if user and check_password_hash(user["password_hash"], password):
            return dict(user)
        return None
    finally:
        conn.close()


def obtenir_utilisateur_par_id(user_id):
    """Récupère un utilisateur par son ID."""
    conn = get_connection()
    try:
        user = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        return dict(user) if user else None
    finally:
        conn.close()


# ═══════════════════════════════════════════════════════════════
# ÉTUDIANTS
# ═══════════════════════════════════════════════════════════════

def lister_etudiants():
    """Retourne la liste de tous les étudiants."""
    conn = get_connection()
    try:
        rows = conn.execute("SELECT * FROM students ORDER BY last_name, first_name").fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def obtenir_etudiant(student_id):
    """Retourne un étudiant par son ID."""
    conn = get_connection()
    try:
        row = conn.execute("SELECT * FROM students WHERE id = ?", (student_id,)).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def obtenir_etudiant_par_user_id(user_id):
    """Retourne un étudiant par son user_id."""
    conn = get_connection()
    try:
        row = conn.execute("SELECT * FROM students WHERE user_id = ?", (user_id,)).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def creer_etudiant(first_name, last_name, grade_level="Bachelor 2", user_id=None):
    """Crée un nouvel étudiant."""
    conn = get_connection()
    try:
        with conn:
            cursor = conn.execute(
                "INSERT INTO students (user_id, first_name, last_name, grade_level) VALUES (?, ?, ?, ?)",
                (user_id, first_name, last_name, grade_level)
            )
            new_id = cursor.lastrowid
        # Requête hors du bloc with pour récupérer l'enregistrement créé
        row = conn.execute("SELECT * FROM students WHERE id = ?", (new_id,)).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def modifier_etudiant(student_id, first_name=None, last_name=None, grade_level=None):
    """Modifie un étudiant existant."""
    conn = get_connection()
    try:
        etudiant = obtenir_etudiant(student_id)
        if not etudiant:
            return None
        with conn:
            conn.execute(
                "UPDATE students SET first_name=?, last_name=?, grade_level=? WHERE id=?",
                (
                    first_name or etudiant["first_name"],
                    last_name or etudiant["last_name"],
                    grade_level or etudiant["grade_level"],
                    student_id
                )
            )
        return obtenir_etudiant(student_id)
    finally:
        conn.close()


def supprimer_etudiant(student_id):
    """Supprime un étudiant."""
    conn = get_connection()
    try:
        with conn:
            cursor = conn.execute("DELETE FROM students WHERE id = ?", (student_id,))
            return cursor.rowcount > 0
    finally:
        conn.close()


# ═══════════════════════════════════════════════════════════════
# NOTES
# ═══════════════════════════════════════════════════════════════

def lister_notes(student_id=None):
    """Retourne toutes les notes ou celles d'un étudiant spécifique."""
    conn = get_connection()
    try:
        if student_id:
            rows = conn.execute(
                "SELECT * FROM grades WHERE student_id = ? ORDER BY date_added DESC",
                (student_id,)
            ).fetchall()
        else:
            rows = conn.execute("SELECT * FROM grades ORDER BY date_added DESC").fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def obtenir_note(grade_id):
    """Retourne une note par son ID."""
    conn = get_connection()
    try:
        row = conn.execute("SELECT * FROM grades WHERE id = ?", (grade_id,)).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def creer_note(student_id, subject, score, prof_id):
    """Crée une nouvelle note."""
    conn = get_connection()
    try:
        with conn:
            cursor = conn.execute(
                "INSERT INTO grades (student_id, subject, score, date_added, added_by_prof_id) VALUES (?, ?, ?, ?, ?)",
                (student_id, subject, score, datetime.now(timezone.utc).isoformat(), prof_id)
            )
            new_id = cursor.lastrowid
        row = conn.execute("SELECT * FROM grades WHERE id = ?", (new_id,)).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def modifier_note(grade_id, subject=None, score=None):
    """Modifie une note existante."""
    conn = get_connection()
    try:
        note = obtenir_note(grade_id)
        if not note:
            return None
        with conn:
            conn.execute(
                "UPDATE grades SET subject=?, score=? WHERE id=?",
                (subject or note["subject"], score if score is not None else note["score"], grade_id)
            )
        return obtenir_note(grade_id)
    finally:
        conn.close()


def supprimer_note(grade_id):
    """Supprime une note."""
    conn = get_connection()
    try:
        with conn:
            cursor = conn.execute("DELETE FROM grades WHERE id = ?", (grade_id,))
            return cursor.rowcount > 0
    finally:
        conn.close()


# ═══════════════════════════════════════════════════════════════
# DÉTECTION DE BILLETS
# ═══════════════════════════════════════════════════════════════

def sauvegarder_detection(analysis_uuid, image_name, is_genuine, confidence, decision,
                          score_global, prof_id, details=None):
    """Sauvegarde le résultat d'une analyse de billet."""
    conn = get_connection()
    try:
        with conn:
            cursor = conn.execute(
                """INSERT INTO detections 
                   (analysis_uuid, image_name, is_genuine, confidence, decision, score_global,
                    analyzed_by_prof_id, analysis_date, details_json)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (analysis_uuid, image_name, 1 if is_genuine else 0, confidence,
                 decision, score_global, prof_id,
                 datetime.now(timezone.utc).isoformat(),
                 json.dumps(details) if details else None)
            )
            return cursor.lastrowid
    finally:
        conn.close()


def lister_detections():
    """Retourne l'historique de toutes les détections."""
    conn = get_connection()
    try:
        rows = conn.execute("SELECT * FROM detections ORDER BY analysis_date DESC").fetchall()
        results = []
        for r in rows:
            d = dict(r)
            if d.get("details_json"):
                d["details"] = json.loads(d["details_json"])
            d.pop("details_json", None)
            d["is_genuine"] = bool(d["is_genuine"])
            results.append(d)
        return results
    finally:
        conn.close()


def obtenir_detection(detection_id):
    """Retourne une détection par son ID."""
    conn = get_connection()
    try:
        row = conn.execute("SELECT * FROM detections WHERE id = ?", (detection_id,)).fetchone()
        if row:
            d = dict(row)
            if d.get("details_json"):
                d["details"] = json.loads(d["details_json"])
            d.pop("details_json", None)
            d["is_genuine"] = bool(d["is_genuine"])
            return d
        return None
    finally:
        conn.close()


# ── Initialisation au chargement ──
initialiser_db()
