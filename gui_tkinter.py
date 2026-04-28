"""
Interface Graphique Tkinter — Application Unifiée
Gestion de Notes & Détection de Faux Billets
Formulaires de saisie et tableaux d'affichage des données.
Communique avec l'API Flask via des requêtes HTTP.
"""

import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import requests
import json
import threading
import os

# ═══════════════════════════════════════════════════════════════
# CONFIGURATION
# ═══════════════════════════════════════════════════════════════

import urllib3
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

API_BASE = "https://localhost:5000/api/v1"

class Application(tk.Tk):
    """Fenêtre principale de l'application."""

    def __init__(self):
        super().__init__()
        self.title("Gestion de Notes & Détection de Faux Billets — Keyce B2")
        self.geometry("1100x700")
        self.configure(bg="#1a1a2e")
        self.token = None
        self.role = None
        self.user_id = None

        # Style
        self.style = ttk.Style()
        self.style.theme_use('clam')
        self.style.configure("TFrame", background="#1a1a2e")
        self.style.configure("TLabel", background="#1a1a2e", foreground="#e0e0e0",
                             font=("Segoe UI", 10))
        self.style.configure("Title.TLabel", background="#1a1a2e", foreground="#00d2ff",
                             font=("Segoe UI", 18, "bold"))
        self.style.configure("TButton", font=("Segoe UI", 10, "bold"), padding=8)
        self.style.configure("Accent.TButton", background="#0f3460", foreground="white")
        self.style.configure("TEntry", font=("Segoe UI", 10), padding=6)
        self.style.configure("Treeview", background="#16213e", foreground="#e0e0e0",
                             fieldbackground="#16213e", font=("Segoe UI", 9), rowheight=28)
        self.style.configure("Treeview.Heading", background="#0f3460", foreground="white",
                             font=("Segoe UI", 10, "bold"))
        self.style.map("Treeview", background=[("selected", "#e94560")])

        self.afficher_page_connexion()

    # ───────────────────────────────────────────────────────────
    # HELPERS
    # ───────────────────────────────────────────────────────────

    def headers(self):
        """Retourne les headers avec le token JWT."""
        h = {"Content-Type": "application/json"}
        if self.token:
            h["Authorization"] = f"Bearer {self.token}"
        return h

    def headers_multipart(self):
        """Retourne les headers pour multipart (sans Content-Type)."""
        h = {}
        if self.token:
            h["Authorization"] = f"Bearer {self.token}"
        return h

    def vider_fenetre(self):
        """Supprime tous les widgets de la fenêtre."""
        for widget in self.winfo_children():
            widget.destroy()

    def requete_api(self, methode, endpoint, json_data=None, files=None):
        """Effectue une requête vers l'API."""
        url = f"{API_BASE}{endpoint}"
        try:
            if files:
                r = requests.request(methode, url, headers=self.headers_multipart(), files=files, verify=False)
            else:
                r = requests.request(methode, url, headers=self.headers(), json=json_data, verify=False)
            return r
        except requests.ConnectionError:
            messagebox.showerror("Erreur de Connexion",
                                 "Impossible de se connecter à l'API.\n"
                                 "Vérifiez que le serveur Flask est démarré sur le port 5000.")
            return None

    # ═══════════════════════════════════════════════════════════
    # PAGE DE CONNEXION
    # ═══════════════════════════════════════════════════════════

    def afficher_page_connexion(self):
        self.vider_fenetre()

        frame = ttk.Frame(self, padding=40)
        frame.place(relx=0.5, rely=0.5, anchor="center")

        ttk.Label(frame, text="🔐  Connexion à l'API", style="Title.TLabel").grid(
            row=0, column=0, columnspan=2, pady=(0, 30))

        ttk.Label(frame, text="Nom d'utilisateur :").grid(row=1, column=0, sticky="e", padx=5, pady=8)
        self.entry_username = ttk.Entry(frame, width=30)
        self.entry_username.grid(row=1, column=1, pady=8)

        ttk.Label(frame, text="Mot de passe :").grid(row=2, column=0, sticky="e", padx=5, pady=8)
        self.entry_password = ttk.Entry(frame, width=30, show="•")
        self.entry_password.grid(row=2, column=1, pady=8)

        ttk.Button(frame, text="Se Connecter", style="Accent.TButton",
                   command=self.action_connexion).grid(row=3, column=0, columnspan=2, pady=20)

        ttk.Label(frame, text="─── Pas encore de compte ? ───",
                  foreground="#888").grid(row=4, column=0, columnspan=2, pady=5)

        ttk.Button(frame, text="Créer un Compte",
                   command=self.afficher_page_inscription).grid(row=5, column=0, columnspan=2, pady=5)

    def action_connexion(self):
        username = self.entry_username.get().strip()
        password = self.entry_password.get().strip()

        if not username or not password:
            messagebox.showwarning("Champs vides", "Veuillez remplir tous les champs.")
            return

        r = self.requete_api("POST", "/auth/login", {"username": username, "password": password})
        if r is None:
            return

        if r.status_code == 200:
            data = r.json()
            self.token = data["access_token"]
            self.role = data["role"]
            self.user_id = data["user_id"]
            messagebox.showinfo("Succès", data.get("message", "Connecté !"))
            self.afficher_page_principale()
        else:
            erreur = r.json()
            messagebox.showerror("Erreur", erreur.get("detail", "Identifiants incorrects."))

    # ═══════════════════════════════════════════════════════════
    # PAGE D'INSCRIPTION
    # ═══════════════════════════════════════════════════════════

    def afficher_page_inscription(self):
        self.vider_fenetre()

        frame = ttk.Frame(self, padding=40)
        frame.place(relx=0.5, rely=0.5, anchor="center")

        ttk.Label(frame, text="📝  Créer un Compte", style="Title.TLabel").grid(
            row=0, column=0, columnspan=2, pady=(0, 20))

        labels = ["Prénom :", "Nom :", "Nom d'utilisateur :", "Mot de passe :"]
        self.reg_entries = {}
        for i, label in enumerate(labels):
            ttk.Label(frame, text=label).grid(row=i+1, column=0, sticky="e", padx=5, pady=6)
            entry = ttk.Entry(frame, width=30, show="•" if "passe" in label else "")
            entry.grid(row=i+1, column=1, pady=6)
            self.reg_entries[label] = entry

        ttk.Label(frame, text="Rôle :").grid(row=5, column=0, sticky="e", padx=5, pady=6)
        self.reg_role = ttk.Combobox(frame, values=["professeur", "etudiant"], state="readonly", width=27)
        self.reg_role.set("etudiant")
        self.reg_role.grid(row=5, column=1, pady=6)

        btn_frame = ttk.Frame(frame)
        btn_frame.grid(row=6, column=0, columnspan=2, pady=20)
        ttk.Button(btn_frame, text="S'inscrire", style="Accent.TButton",
                   command=self.action_inscription).pack(side="left", padx=10)
        ttk.Button(btn_frame, text="Retour",
                   command=self.afficher_page_connexion).pack(side="left", padx=10)

    def action_inscription(self):
        donnees = {
            "first_name": self.reg_entries["Prénom :"].get().strip(),
            "last_name": self.reg_entries["Nom :"].get().strip(),
            "username": self.reg_entries["Nom d'utilisateur :"].get().strip(),
            "password": self.reg_entries["Mot de passe :"].get().strip(),
            "role": self.reg_role.get(),
        }

        if not all(donnees.values()):
            messagebox.showwarning("Champs vides", "Veuillez remplir tous les champs.")
            return

        r = self.requete_api("POST", "/auth/register", donnees)
        if r is None:
            return

        if r.status_code == 201:
            messagebox.showinfo("Succès", "Compte créé ! Vous pouvez maintenant vous connecter.")
            self.afficher_page_connexion()
        else:
            erreur = r.json()
            messagebox.showerror("Erreur", erreur.get("detail", "Erreur lors de l'inscription."))

    # ═══════════════════════════════════════════════════════════
    # PAGE PRINCIPALE (TABLEAU DE BORD)
    # ═══════════════════════════════════════════════════════════

    def afficher_page_principale(self):
        self.vider_fenetre()

        # ── Barre de navigation ──
        navbar = ttk.Frame(self, padding=10)
        navbar.pack(fill="x")

        ttk.Label(navbar, text=f"👤 Connecté en tant que : {self.role.upper()}",
                  style="Title.TLabel", font=("Segoe UI", 12, "bold")).pack(side="left", padx=10)

        ttk.Button(navbar, text="🚪 Déconnexion", command=self.action_deconnexion).pack(side="right", padx=10)

        # ── Onglets ──
        self.notebook = ttk.Notebook(self)
        self.notebook.pack(fill="both", expand=True, padx=10, pady=10)

        # Onglet Étudiants
        self.tab_etudiants = ttk.Frame(self.notebook)
        self.notebook.add(self.tab_etudiants, text="  📚 Étudiants  ")
        self.construire_onglet_etudiants()

        # Onglet Notes
        self.tab_notes = ttk.Frame(self.notebook)
        self.notebook.add(self.tab_notes, text="  📝 Notes  ")
        self.construire_onglet_notes()

        # Onglet Détection
        self.tab_detection = ttk.Frame(self.notebook)
        self.notebook.add(self.tab_detection, text="  🔍 Détection Billets  ")
        self.construire_onglet_detection()

        # Onglet Logs (Professeur uniquement)
        if self.role == "professeur":
            self.tab_logs = ttk.Frame(self.notebook)
            self.notebook.add(self.tab_logs, text="  🖥️ Logs Serveur  ")
            self.construire_onglet_logs()

    def action_deconnexion(self):
        self.token = None
        self.role = None
        self.user_id = None
        self.afficher_page_connexion()

    # ───────────────────────────────────────────────────────────
    # ONGLET LOGS SERVEUR
    # ───────────────────────────────────────────────────────────

    def construire_onglet_logs(self):
        btn_frame = ttk.Frame(self.tab_logs)
        btn_frame.pack(fill="x", padx=10, pady=5)
        ttk.Button(btn_frame, text="🔄 Rafraîchir les logs", command=self.charger_logs).pack(side="left", padx=5)

        self.text_logs = tk.Text(self.tab_logs, bg="#0d1117", fg="#58a6ff",
                                 font=("Consolas", 10), state="disabled", wrap="word")
        self.text_logs.pack(fill="both", expand=True, padx=10, pady=5)
        
        self.charger_logs()

    def charger_logs(self):
        r = self.requete_api("GET", "/logs")
        self.text_logs.config(state="normal")
        self.text_logs.delete("1.0", "end")
        if r and r.status_code == 200:
            lignes = r.json()
            texte = "".join(lignes)
            if not texte:
                texte = "Aucun log serveur trouvé."
            self.text_logs.insert("end", texte)
            self.text_logs.see("end")  # Scroll to bottom
        else:
            msg = r.text if r else "Erreur de connexion"
            self.text_logs.insert("end", f"Impossible de charger les logs : {msg}")
        self.text_logs.config(state="disabled")

    # ───────────────────────────────────────────────────────────
    # ONGLET ÉTUDIANTS
    # ───────────────────────────────────────────────────────────

    def construire_onglet_etudiants(self):
        # Formulaire d'ajout (visible pour les professeurs)
        if self.role == "professeur":
            form = ttk.LabelFrame(self.tab_etudiants, text="  Ajouter un Étudiant  ", padding=10)
            form.pack(fill="x", padx=10, pady=10)

            ttk.Label(form, text="Prénom :").grid(row=0, column=0, padx=5, pady=4)
            self.etu_prenom = ttk.Entry(form, width=20)
            self.etu_prenom.grid(row=0, column=1, padx=5, pady=4)

            ttk.Label(form, text="Nom :").grid(row=0, column=2, padx=5, pady=4)
            self.etu_nom = ttk.Entry(form, width=20)
            self.etu_nom.grid(row=0, column=3, padx=5, pady=4)

            ttk.Label(form, text="Niveau :").grid(row=0, column=4, padx=5, pady=4)
            self.etu_niveau = ttk.Entry(form, width=15)
            self.etu_niveau.insert(0, "Bachelor 2")
            self.etu_niveau.grid(row=0, column=5, padx=5, pady=4)

            ttk.Button(form, text="➕ Ajouter", style="Accent.TButton",
                       command=self.action_ajouter_etudiant).grid(row=0, column=6, padx=10)

        # Tableau
        cols = ("ID", "Prénom", "Nom", "Niveau")
        self.tree_etudiants = ttk.Treeview(self.tab_etudiants, columns=cols, show="headings", height=15)
        for col in cols:
            self.tree_etudiants.heading(col, text=col)
            self.tree_etudiants.column(col, width=150 if col != "ID" else 60, anchor="center")
        self.tree_etudiants.pack(fill="both", expand=True, padx=10, pady=5)

        # Boutons sous le tableau
        btn_frame = ttk.Frame(self.tab_etudiants)
        btn_frame.pack(fill="x", padx=10, pady=5)
        ttk.Button(btn_frame, text="🔄 Rafraîchir", command=self.charger_etudiants).pack(side="left", padx=5)
        if self.role == "professeur":
            ttk.Button(btn_frame, text="🗑️ Supprimer sélectionné",
                       command=self.action_supprimer_etudiant).pack(side="left", padx=5)

        self.charger_etudiants()

    def charger_etudiants(self):
        for item in self.tree_etudiants.get_children():
            self.tree_etudiants.delete(item)

        r = self.requete_api("GET", "/students")
        if r and r.status_code == 200:
            for etu in r.json():
                self.tree_etudiants.insert("", "end", values=(
                    etu["id"], etu["first_name"], etu["last_name"], etu["grade_level"]
                ))

    def action_ajouter_etudiant(self):
        prenom = self.etu_prenom.get().strip()
        nom = self.etu_nom.get().strip()
        niveau = self.etu_niveau.get().strip()

        if not prenom or not nom:
            messagebox.showwarning("Champs vides", "Prénom et Nom sont requis.")
            return

        r = self.requete_api("POST", "/students",
                             {"first_name": prenom, "last_name": nom, "grade_level": niveau})
        if r and r.status_code == 201:
            messagebox.showinfo("Succès", "Étudiant ajouté !")
            self.etu_prenom.delete(0, "end")
            self.etu_nom.delete(0, "end")
            self.charger_etudiants()
        elif r:
            messagebox.showerror("Erreur", r.json().get("detail", "Erreur"))

    def action_supprimer_etudiant(self):
        selection = self.tree_etudiants.selection()
        if not selection:
            messagebox.showwarning("Sélection", "Veuillez sélectionner un étudiant.")
            return

        etu_id = self.tree_etudiants.item(selection[0])["values"][0]
        if messagebox.askyesno("Confirmation", f"Supprimer l'étudiant ID {etu_id} ?"):
            r = self.requete_api("DELETE", f"/students/{etu_id}")
            if r and r.status_code == 204:
                messagebox.showinfo("Succès", "Étudiant supprimé.")
                self.charger_etudiants()

    # ───────────────────────────────────────────────────────────
    # ONGLET NOTES
    # ───────────────────────────────────────────────────────────

    def construire_onglet_notes(self):
        # Formulaire d'ajout (professeur)
        if self.role == "professeur":
            form = ttk.LabelFrame(self.tab_notes, text="  Ajouter une Note  ", padding=10)
            form.pack(fill="x", padx=10, pady=10)

            ttk.Label(form, text="ID Étudiant :").grid(row=0, column=0, padx=5, pady=4)
            self.note_etu_id = ttk.Entry(form, width=10)
            self.note_etu_id.grid(row=0, column=1, padx=5, pady=4)

            ttk.Label(form, text="Matière :").grid(row=0, column=2, padx=5, pady=4)
            self.note_matiere = ttk.Entry(form, width=20)
            self.note_matiere.grid(row=0, column=3, padx=5, pady=4)

            ttk.Label(form, text="Note (/20) :").grid(row=0, column=4, padx=5, pady=4)
            self.note_score = ttk.Entry(form, width=8)
            self.note_score.grid(row=0, column=5, padx=5, pady=4)

            ttk.Button(form, text="➕ Ajouter", style="Accent.TButton",
                       command=self.action_ajouter_note).grid(row=0, column=6, padx=10)

        # Tableau
        cols = ("ID", "Étudiant ID", "Matière", "Note", "Date", "Prof ID")
        self.tree_notes = ttk.Treeview(self.tab_notes, columns=cols, show="headings", height=15)
        for col in cols:
            self.tree_notes.heading(col, text=col)
            w = 60 if "ID" in col else 150
            self.tree_notes.column(col, width=w, anchor="center")
        self.tree_notes.pack(fill="both", expand=True, padx=10, pady=5)

        btn_frame = ttk.Frame(self.tab_notes)
        btn_frame.pack(fill="x", padx=10, pady=5)
        ttk.Button(btn_frame, text="🔄 Rafraîchir", command=self.charger_notes).pack(side="left", padx=5)
        if self.role == "professeur":
            ttk.Button(btn_frame, text="🗑️ Supprimer sélectionnée",
                       command=self.action_supprimer_note).pack(side="left", padx=5)

        self.charger_notes()

    def charger_notes(self):
        for item in self.tree_notes.get_children():
            self.tree_notes.delete(item)

        r = self.requete_api("GET", "/grades")
        if r and r.status_code == 200:
            for note in r.json():
                self.tree_notes.insert("", "end", values=(
                    note["id"], note["student_id"], note["subject"],
                    note["score"], note["date_added"][:10], note["added_by_prof_id"]
                ))

    def action_ajouter_note(self):
        try:
            etu_id = int(self.note_etu_id.get().strip())
        except ValueError:
            messagebox.showwarning("Erreur", "L'ID étudiant doit être un nombre.")
            return

        matiere = self.note_matiere.get().strip()
        try:
            score = float(self.note_score.get().strip())
        except ValueError:
            messagebox.showwarning("Erreur", "La note doit être un nombre.")
            return

        if not matiere:
            messagebox.showwarning("Champs vides", "La matière est requise.")
            return

        r = self.requete_api("POST", "/grades",
                             {"student_id": etu_id, "subject": matiere, "score": score})
        if r and r.status_code == 201:
            messagebox.showinfo("Succès", "Note ajoutée !")
            self.note_etu_id.delete(0, "end")
            self.note_matiere.delete(0, "end")
            self.note_score.delete(0, "end")
            self.charger_notes()
        elif r:
            messagebox.showerror("Erreur", r.json().get("detail", "Erreur"))

    def action_supprimer_note(self):
        selection = self.tree_notes.selection()
        if not selection:
            messagebox.showwarning("Sélection", "Veuillez sélectionner une note.")
            return

        note_id = self.tree_notes.item(selection[0])["values"][0]
        if messagebox.askyesno("Confirmation", f"Supprimer la note ID {note_id} ?"):
            r = self.requete_api("DELETE", f"/grades/{note_id}")
            if r and r.status_code == 204:
                messagebox.showinfo("Succès", "Note supprimée.")
                self.charger_notes()

    # ───────────────────────────────────────────────────────────
    # ONGLET DÉTECTION DE BILLETS
    # ───────────────────────────────────────────────────────────

    def construire_onglet_detection(self):
        # Formulaire d'envoi d'image (professeur)
        if self.role == "professeur":
            form = ttk.LabelFrame(self.tab_detection, text="  Analyser un Billet  ", padding=10)
            form.pack(fill="x", padx=10, pady=10)

            # Ligne 1 : Sélection du fichier
            left_frame = ttk.Frame(form)
            left_frame.pack(fill="x")

            ttk.Button(left_frame, text="📁 Choisir Image",
                       command=self.action_choisir_image).pack(side="left", padx=5)

            self.det_fichier_label = ttk.Label(left_frame, text="Aucun fichier sélectionné",
                                                foreground="#888")
            self.det_fichier_label.pack(side="left", padx=10)

            ttk.Button(left_frame, text="🔍 Lancer l'Analyse", style="Accent.TButton",
                       command=self.action_analyser_billet).pack(side="right", padx=10)

            self.det_fichier_path = None

            # Ligne 2 : Aperçu de l'image (vide au départ)
            self.det_preview_frame = ttk.Frame(form)
            self.det_preview_frame.pack(fill="x", pady=5)
            self.det_preview_label = ttk.Label(self.det_preview_frame, text="")
            self.det_preview_label.pack()
            self._photo_image = None  # Référence pour éviter garbage collection

            # Ligne 3 : Indicateur de progression
            self.det_status_label = ttk.Label(form, text="", foreground="#00d2ff")
            self.det_status_label.pack(anchor="w", padx=5)

        # Tableau historique (visible par tous)
        cols = ("ID", "Image", "Décision", "Confiance", "Score", "Date", "Prof ID")
        self.tree_detection = ttk.Treeview(self.tab_detection, columns=cols, show="headings", height=12)
        for col in cols:
            self.tree_detection.heading(col, text=col)
            w = 50 if col == "ID" else 130
            self.tree_detection.column(col, width=w, anchor="center")
        self.tree_detection.pack(fill="both", expand=True, padx=10, pady=5)

        # Zone de détails JSON
        self.det_details_text = tk.Text(self.tab_detection, height=6, bg="#16213e", fg="#e0e0e0",
                                        font=("Consolas", 9), state="disabled", wrap="word")
        self.det_details_text.pack(fill="x", padx=10, pady=5)

        self.tree_detection.bind("<<TreeviewSelect>>", self.afficher_details_detection)

        btn_frame = ttk.Frame(self.tab_detection)
        btn_frame.pack(fill="x", padx=10, pady=5)
        ttk.Button(btn_frame, text="🔄 Rafraîchir", command=self.charger_detections).pack(side="left", padx=5)
        ttk.Button(btn_frame, text="📄 Exporter en PDF", command=self.action_exporter_pdf).pack(side="left", padx=5)

        self.charger_detections()

    def action_choisir_image(self):
        path = filedialog.askopenfilename(
            title="Sélectionner une image de billet",
            filetypes=[
                ("Images", "*.jpg *.jpeg *.png *.bmp *.webp"),
                ("Tous les fichiers", "*.*")
            ]
        )
        if path:
            self.det_fichier_path = path
            nom = os.path.basename(path)
            taille = os.path.getsize(path) / 1024  # Ko
            self.det_fichier_label.config(
                text=f"📄 {nom}  ({taille:.0f} Ko)",
                foreground="#e0e0e0"
            )

            # Aperçu de l'image
            try:
                from PIL import Image, ImageTk
                img = Image.open(path)
                # Redimensionner pour l'aperçu (max 200px de large)
                ratio = min(200 / img.width, 80 / img.height)
                new_size = (int(img.width * ratio), int(img.height * ratio))
                img_resized = img.resize(new_size, Image.LANCZOS)
                self._photo_image = ImageTk.PhotoImage(img_resized)
                self.det_preview_label.config(image=self._photo_image, text="")
            except ImportError:
                # Pillow non installé → pas d'aperçu, pas grave
                self.det_preview_label.config(text=f"[Aperçu indisponible — installer Pillow]",
                                               image="", foreground="#666")
            except Exception:
                self.det_preview_label.config(text="[Impossible de charger l'aperçu]",
                                               image="", foreground="#666")

    def action_analyser_billet(self):
        if not self.det_fichier_path:
            messagebox.showwarning("Fichier manquant", "Veuillez d'abord sélectionner une image.")
            return

        self.det_status_label.config(text="⏳ Analyse en cours... Veuillez patienter.")

        def envoyer():
            try:
                with open(self.det_fichier_path, "rb") as f:
                    nom_fichier = os.path.basename(self.det_fichier_path)
                    r = self.requete_api("POST", "/detection",
                                         files={"file": (nom_fichier, f, "image/jpeg")})

                if r and r.status_code == 200:
                    data = r.json()
                    decision = data.get("decision", "?")
                    score = data.get("score_global", "?")
                    confiance = data.get("niveau_confiance", "?")

                    # Couleur selon la décision
                    if decision == "AUTHENTIQUE":
                        couleur = "#00e676"
                        icone = "✅"
                    elif decision == "SUSPECT":
                        couleur = "#ffab00"
                        icone = "⚠️"
                    else:
                        couleur = "#ff1744"
                        icone = "🚨"

                    self.after(0, lambda: self.det_status_label.config(
                        text=f"{icone} Résultat : {decision}  |  Score : {score}%  |  Confiance : {confiance}",
                        foreground=couleur
                    ))
                    self.after(0, lambda: messagebox.showinfo(
                        "Résultat de l'Analyse",
                        f"Décision : {decision}\n"
                        f"Score global : {score}%\n"
                        f"Confiance : {confiance}\n"
                        f"Recommandation : {data.get('recommandation', 'N/A')}"
                    ))
                    self.after(0, self.charger_detections)
                elif r:
                    erreur = r.json().get("detail", "Erreur inconnue")
                    self.after(0, lambda: self.det_status_label.config(
                        text=f"❌ Erreur : {erreur}", foreground="#ff1744"))
                    self.after(0, lambda: messagebox.showerror("Erreur", erreur))
                else:
                    self.after(0, lambda: self.det_status_label.config(
                        text="❌ Connexion échouée", foreground="#ff1744"))
            except Exception as e:
                self.after(0, lambda: self.det_status_label.config(
                    text=f"❌ Erreur : {str(e)}", foreground="#ff1744"))
                self.after(0, lambda: messagebox.showerror("Erreur", str(e)))

        threading.Thread(target=envoyer, daemon=True).start()

    def charger_detections(self):
        for item in self.tree_detection.get_children():
            self.tree_detection.delete(item)

        self._detections_data = []
        r = self.requete_api("GET", "/detection")
        if r and r.status_code == 200:
            self._detections_data = r.json()
            for det in self._detections_data:
                self.tree_detection.insert("", "end", values=(
                    det.get("id", ""),
                    det.get("image_name", ""),
                    det.get("decision", ""),
                    f"{det.get('confidence', 0)}%",
                    det.get("score_global", ""),
                    det.get("analysis_date", "")[:10] if det.get("analysis_date") else "",
                    det.get("analyzed_by_prof_id", ""),
                ))

    def action_exporter_pdf(self):
        selection = self.tree_detection.selection()
        if not selection:
            messagebox.showwarning("Sélection", "Veuillez sélectionner une analyse dans l'historique.")
            return

        idx = self.tree_detection.index(selection[0])
        if idx >= len(self._detections_data):
            return
            
        det = self._detections_data[idx]
        rapport_texte = self.det_details_text.get("1.0", "end-1c")
        
        path = filedialog.asksaveasfilename(
            title="Enregistrer le rapport PDF",
            initialfile=f"Rapport_Analyse_{det.get('id')}.pdf",
            defaultextension=".pdf",
            filetypes=[("Fichiers PDF", "*.pdf")]
        )
        if not path:
            return
            
        try:
            from fpdf import FPDF
            pdf = FPDF()
            pdf.add_page()
            
            # Gestion basique de l'encodage (remplacement des emojis par des equivalents texte)
            texte_clean = rapport_texte.replace("🚨", "[ALERTE]").replace("✅", "[OK]").replace("📊", "[STATS]").replace("🔍", "[INFO]").replace("💡", "[RECOMMANDATION]").replace("⚠️", "[ATTENTION]")
            
            pdf.set_font("Helvetica", size=11)
            for ligne in texte_clean.split("\n"):
                pdf.cell(200, 7, txt=ligne.encode('latin-1', 'replace').decode('latin-1'), ln=True)
                
            pdf.output(path)
            messagebox.showinfo("Succès", f"Rapport exporté en PDF avec succès :\n{path}")
        except ImportError:
            messagebox.showerror("Erreur", "La bibliothèque fpdf2 n'est pas installée. Le rapport PDF ne peut être généré.")
        except Exception as e:
            messagebox.showerror("Erreur", f"Échec de la génération PDF : {str(e)}")

    def afficher_details_detection(self, event):
        selection = self.tree_detection.selection()
        if not selection:
            return

        idx = self.tree_detection.index(selection[0])
        if idx < len(self._detections_data):
            det = self._detections_data[idx]
            details = det.get("details", {})
            
            # Formattage du rapport détaillé
            rapport = f"RAPPORT D'ANALYSE — {det.get('image_name', 'Billet')}\n"
            rapport += "=" * 50 + "\n"
            rapport += f"Décision finale : {det.get('decision', 'N/A')} (Score global : {det.get('score_global', 0)}%)\n"
            
            # Justification des anomalies
            anomalies = details.get("anomalies_detectees", [])
            if anomalies and anomalies != ["Aucune anomalie détectée"]:
                rapport += "\n🚨 JUSTIFICATION (ANOMALIES DÉTECTÉES) :\n"
                for a in anomalies:
                    rapport += f"   - {a}\n"
            else:
                rapport += "\n✅ Aucune anomalie critique détectée par les algorithmes.\n"
                
            # Détails par module
            rapport += "\n📊 DÉTAILS DE L'ÉVALUATION PAR MODULE :\n"
            scores = details.get("scores_par_module", {})
            rapport += f"   - Analyse Visuelle (Contraste, Trame, Feutre) : {scores.get('analyse_visuelle', 'N/A')}\n"
            rapport += f"   - Analyse Fréquentielle (FFT, micro-détails)  : {scores.get('analyse_fft', 'N/A')}\n"
            rapport += f"   - Analyse Texte (OCR) : {scores.get('texte_ocr', 'Désactivé')}\n"
            rapport += f"   - Réseau de Neurones  : {scores.get('reseau_neurones', 'Désactivé')}\n"
            
            etat = details.get("etat_billet", {})
            rapport += f"\n🔍 ÉTAT PHYSIQUE ESTIMÉ :\n"
            rapport += f"   - Niveau d'usure calculé : {etat.get('niveau_usure', 'N/A')} (Coefficient: {etat.get('coefficient_usure', 'N/A')})\n"
            
            rapport += f"\n💡 RECOMMANDATION SYSTÈME :\n"
            rapport += f"   > {details.get('recommandation', 'N/A')}\n"

            self.det_details_text.config(state="normal")
            self.det_details_text.delete("1.0", "end")
            self.det_details_text.insert("1.0", rapport)
            self.det_details_text.config(state="disabled")


# ═══════════════════════════════════════════════════════════════
# LANCEMENT
# ═══════════════════════════════════════════════════════════════

if __name__ == "__main__":
    os.environ.setdefault("PYTHONDONTWRITEBYTECODE", "1")
    app = Application()
    app.mainloop()
