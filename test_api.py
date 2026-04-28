"""
Script de test complet de l'API unifiée.
Lance ce script pendant que le serveur Flask tourne.
"""
import requests
import json
import sys

BASE = "http://localhost:5000/api/v1"
PASS = 0
FAIL = 0


def test(nom, condition, detail=""):
    global PASS, FAIL
    if condition:
        PASS += 1
        print(f"  ✅ {nom}")
    else:
        FAIL += 1
        print(f"  ❌ {nom} — {detail}")


print("=" * 60)
print("  TESTS FONCTIONNELS — API Gestion de Notes & Détection")
print("=" * 60)

# ── SANTÉ ──
print("\n📡 Santé de l'API")
r = requests.get(f"{BASE}/sante")
test("GET /sante retourne 200", r.status_code == 200)
test("Statut OK", r.json().get("statut") == "OK")

# ── INSCRIPTION ──
print("\n📝 Inscription")
r = requests.post(f"{BASE}/auth/register", json={
    "username": "test_prof", "password": "pass1234",
    "role": "professeur", "first_name": "Prof", "last_name": "Test"
})
test("Inscription professeur → 201", r.status_code == 201)

r = requests.post(f"{BASE}/auth/register", json={
    "username": "test_etu", "password": "pass5678",
    "role": "etudiant", "first_name": "Etu", "last_name": "Test"
})
test("Inscription étudiant → 201", r.status_code == 201)

# Doublon
r = requests.post(f"{BASE}/auth/register", json={
    "username": "test_prof", "password": "pass1234",
    "role": "professeur", "first_name": "Prof", "last_name": "Doublon"
})
test("Doublon username → 409", r.status_code == 409)

# Rôle invalide
r = requests.post(f"{BASE}/auth/register", json={
    "username": "bad_role", "password": "pass",
    "role": "admin", "first_name": "X", "last_name": "Y"
})
test("Rôle invalide → 400", r.status_code == 400)

# ── CONNEXION ──
print("\n🔐 Connexion")
r = requests.post(f"{BASE}/auth/login", json={"username": "test_prof", "password": "pass1234"})
test("Login professeur → 200", r.status_code == 200)
token_prof = r.json()["access_token"]
h_prof = {"Authorization": f"Bearer {token_prof}", "Content-Type": "application/json"}

r = requests.post(f"{BASE}/auth/login", json={"username": "test_etu", "password": "pass5678"})
test("Login étudiant → 200", r.status_code == 200)
token_etu = r.json()["access_token"]
h_etu = {"Authorization": f"Bearer {token_etu}", "Content-Type": "application/json"}

r = requests.post(f"{BASE}/auth/login", json={"username": "test_prof", "password": "mauvais"})
test("Mauvais mdp → 401", r.status_code == 401)

# ── ÉTUDIANTS ──
print("\n📚 Étudiants")
r = requests.post(f"{BASE}/students", headers=h_prof, json={
    "first_name": "Alice", "last_name": "Mbarga", "grade_level": "Bachelor 2"
})
test("Prof ajoute étudiant → 201", r.status_code == 201)
test("Retourne objet non-null", r.json() is not None)
alice_id = r.json()["id"]

r = requests.get(f"{BASE}/students", headers=h_prof)
test("Liste étudiants → 200", r.status_code == 200)
test("Au moins 2 étudiants", len(r.json()) >= 2)

r = requests.get(f"{BASE}/students/{alice_id}", headers=h_prof)
test(f"GET étudiant/{alice_id} → 200", r.status_code == 200)

r = requests.put(f"{BASE}/students/{alice_id}", headers=h_prof, json={"grade_level": "Master 1"})
test("PUT modifier étudiant → 200", r.status_code == 200)
test("Niveau modifié", r.json()["grade_level"] == "Master 1")

r = requests.get(f"{BASE}/students/999", headers=h_prof)
test("GET étudiant inexistant → 404", r.status_code == 404)

# Étudiant ne peut pas ajouter
r = requests.post(f"{BASE}/students", headers=h_etu, json={
    "first_name": "Hack", "last_name": "Er"
})
test("Étudiant ajoute étudiant → 403", r.status_code == 403)

# ── NOTES ──
print("\n📝 Notes")
etu_test_id = 1  # L'étudiant créé lors de l'inscription

r = requests.post(f"{BASE}/grades", headers=h_prof, json={
    "student_id": etu_test_id, "subject": "API REST", "score": 16.5
})
test("Prof ajoute note → 201", r.status_code == 201)
test("Note retournée non-null", r.json() is not None)
note_id = r.json()["id"]

r = requests.post(f"{BASE}/grades", headers=h_prof, json={
    "student_id": etu_test_id, "subject": "Python", "score": 18.0
})
test("Prof ajoute 2ème note → 201", r.status_code == 201)

r = requests.post(f"{BASE}/grades", headers=h_prof, json={
    "student_id": alice_id, "subject": "Maths", "score": 14.0
})
test("Note pour Alice → 201", r.status_code == 201)

# Prof voit toutes les notes
r = requests.get(f"{BASE}/grades", headers=h_prof)
test("Prof voit toutes notes → 200", r.status_code == 200)
test("Prof voit 3+ notes", len(r.json()) >= 3)

# Étudiant ne voit que SES notes
r = requests.get(f"{BASE}/grades", headers=h_etu)
test("Étudiant voit ses notes → 200", r.status_code == 200)
notes_etu = r.json()
test("Étudiant voit 2 notes (ses propres)", len(notes_etu) == 2)

# Modifier note
r = requests.put(f"{BASE}/grades/{note_id}", headers=h_prof, json={"score": 17.0})
test("PUT modifier note → 200", r.status_code == 200)
test("Score modifié → 17.0", r.json()["score"] == 17.0)

# Validation: note > 20
r = requests.post(f"{BASE}/grades", headers=h_prof, json={
    "student_id": etu_test_id, "subject": "Test", "score": 25
})
test("Note > 20 → 400", r.status_code == 400)

# Validation: note < 0
r = requests.post(f"{BASE}/grades", headers=h_prof, json={
    "student_id": etu_test_id, "subject": "Test", "score": -5
})
test("Note < 0 → 400", r.status_code == 400)

# Étudiant ne peut pas ajouter
r = requests.post(f"{BASE}/grades", headers=h_etu, json={
    "student_id": etu_test_id, "subject": "Triche", "score": 20
})
test("Étudiant ajoute note → 403", r.status_code == 403)

# Supprimer note
r = requests.delete(f"{BASE}/grades/{note_id}", headers=h_prof)
test("DELETE note → 204", r.status_code == 204)

# ── DÉTECTION ──
print("\n🔍 Détection de Billets")

# Historique accessible par étudiant
r = requests.get(f"{BASE}/detection", headers=h_etu)
test("Étudiant GET /detection → 200", r.status_code == 200)

# Historique accessible par prof
r = requests.get(f"{BASE}/detection", headers=h_prof)
test("Prof GET /detection → 200", r.status_code == 200)

# Étudiant ne peut pas POST /detection
r = requests.post(f"{BASE}/detection", headers=h_etu)
test("Étudiant POST /detection → 403", r.status_code == 403)

# ── ACCÈS SANS TOKEN ──
print("\n🔒 Sécurité")
r = requests.get(f"{BASE}/students")
test("Sans token → 401", r.status_code == 401)

r = requests.get(f"{BASE}/grades")
test("Notes sans token → 401", r.status_code == 401)

# ── RÉSUMÉ ──
print("\n" + "=" * 60)
print(f"  RÉSULTAT : {PASS} passés / {FAIL} échoués sur {PASS + FAIL} tests")
print("=" * 60)

if FAIL > 0:
    sys.exit(1)
