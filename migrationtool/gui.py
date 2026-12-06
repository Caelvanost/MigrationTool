"""Tkinter interface; heavy work in one worker, UI updates on main thread."""
import queue
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, simpledialog
from pathlib import Path
from .core import load_export, create_backup, verify_backup, restore_backup, compare_backups, inspect_export
from .catalog import save_profile, apply_profile, searchable_content, matches
from .differential import create_differential, rebuild_full
from .backup_profiles import save_backup_profile, load_backup_profile, run_backup_profile
from .encryption import encrypt_file, decrypt_file, verify_encrypted
from .history import History
from .codex_backup import expand_path
from .codex_schema import diagnose_backup
from .codex_portable import prepare_migration
from .account_migration import compare_accounts
from .library_gui import LibraryPane
from .local_scan import save_scan
from . import __version__

class App:
    def __init__(self, root):
        self.root = root
        root.title(f"MigrationTool {__version__} — ChatGPT & Codex")
        root.geometry("1050x720")
        root.minsize(850, 580)
        self.chats = []
        self.source = None
        self.content_index = {}
        self.full_text = tk.BooleanVar()
        self.search_job = None
        self.codex = tk.StringVar()
        self.documents = tk.StringVar()
        self.search = tk.StringVar()
        self.original = tk.BooleanVar()
        self.attachments = tk.BooleanVar()
        self.linked_attachments = tk.BooleanVar()
        self.status = tk.StringVar(value="Choisir un export ou un dossier Codex.")
        self.jobs = queue.Queue()
        self.busy = False
        self.history = History()
        self.record_history = tk.BooleanVar(value=False)
        self.selection_status = tk.StringVar(value="0 conversation")
        frame = ttk.Frame(root, padding=12)
        frame.pack(fill="both", expand=True)
        notebook = ttk.Notebook(frame)
        notebook.pack(fill="both", expand=True)
        chats_tab, backup_tab, account_tab, library_tab, scan_tab, security_tab, history_tab = [ttk.Frame(notebook, padding=10) for _ in range(7)]
        for tab, label in ((chats_tab, "Conversations"), (backup_tab, "Sauvegardes"), (account_tab, "Changement de compte"), (library_tab, "Bibliothèque"), (scan_tab, "Exploration locale"), (security_tab, "Sécurité"), (history_tab, "Historique")):
            notebook.add(tab, text=label)
        toolbar = ttk.Frame(chats_tab)
        toolbar.pack(fill="x")
        self.buttons = []
        self.library_pane = LibraryPane(library_tab, self)
        ttk.Label(scan_tab, text="Inventaire local des emplacements OpenAI", font=("TkDefaultFont", 14, "bold")).pack(anchor="w", pady=6)
        ttk.Label(scan_tab, text="Inventaire des fichiers par extension et taille : .codex, dossiers OpenAI/ChatGPT dans AppData et emplacements de packages Windows reconnus. Aucun contenu ouvert. Présence des dossiers de navigateurs uniquement, sans exploration de leurs profils. Les caches et magasins sensibles sont exclus.",
                  wraplength=850, justify="left").pack(anchor="w", pady=8)
        b = ttk.Button(scan_tab, text="Analyser les données locales", command=self.scan_local_data)
        b.pack(anchor="w", pady=6)
        self.buttons.append(b)
        scan_frame = ttk.Frame(scan_tab)
        scan_frame.pack(fill="both", expand=True)
        self.scan_tree = ttk.Treeview(scan_frame, columns=("source", "status", "files", "mib"), show="headings")
        for col, label, width in (("source", "Emplacement", 300), ("status", "État", 150), ("files", "Fichiers", 90), ("mib", "Mio", 90)):
            self.scan_tree.heading(col, text=label)
            self.scan_tree.column(col, width=width)
        scroll = ttk.Scrollbar(scan_frame, orient="vertical", command=self.scan_tree.yview)
        self.scan_tree.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        self.scan_tree.pack(fill="both", expand=True)
        ttk.Label(scan_tab, text="Le rapport JSON indique les types estimés, omissions et erreurs. Il ne contient pas les conversations, les identifiants ni les chemins personnels. Relire avant partage.", wraplength=850).pack(anchor="w", pady=8)
        for label, fn in (("Importer ZIP / JSON", self.load), ("Classer la sélection", self.assign),
                          ("Tout sélectionner", lambda: self.tree.selection_set(self.tree.get_children())),
                          ("Lire le chat", self.preview), ("Exporter sélection", self.save)):
            b = ttk.Button(toolbar, text=label, command=fn)
            b.pack(side="left", padx=3)
            self.buttons.append(b)
        row = ttk.Frame(chats_tab)
        row.pack(fill="x", pady=8)
        ttk.Label(row, text="Rechercher :").pack(side="left")
        ttk.Entry(row, textvariable=self.search).pack(side="left", fill="x", expand=True, padx=8)
        ttk.Checkbutton(row, text="Contenu (toutes branches)", variable=self.full_text, command=self.refresh).pack(side="left")
        self.search.trace_add("write", lambda *_: self.schedule_search())
        profiles = ttk.Frame(chats_tab)
        profiles.pack(fill="x", pady=4)
        for label, fn in (("Enregistrer le classement", self.save_classification), ("Charger le classement", self.load_classification), ("Inventaire de l’export", self.inspect)):
            b = ttk.Button(profiles, text=label, command=fn)
            b.pack(side="left", padx=3)
            self.buttons.append(b)
        advanced = ttk.LabelFrame(backup_tab, text="Différentiels et profils", padding=8)
        advanced.pack(fill="x", pady=4)
        for label, fn in (("Créer différentiel", self.make_delta), ("Reconstruire ZIP", self.rebuild), ("Créer profil", self.make_profile), ("Exécuter profil", self.run_profile)):
            b = ttk.Button(advanced, text=label, command=fn)
            b.pack(side="left", padx=3)
            self.buttons.append(b)
        ttk.Label(security_tab, text="Chiffrement facultatif des fichiers .mtenc. Les sources restent en clair.", wraplength=760).pack(anchor="w", pady=8)
        security = ttk.Frame(security_tab)
        security.pack(fill="x", pady=4)
        for label, fn in (("Chiffrer un fichier", lambda: self.crypto("encrypt")),
                          ("Déchiffrer", lambda: self.crypto("decrypt")),
                          ("Vérifier le chiffrement", lambda: self.crypto("verify"))):
            b = ttk.Button(security, text=label, command=fn)
            b.pack(side="left", padx=3)
            self.buttons.append(b)
        ttk.Label(chats_tab, textvariable=self.selection_status).pack(anchor="w", pady=4)
        table = ttk.Frame(chats_tab)
        table.pack(fill="both", expand=True)
        self.tree = ttk.Treeview(table, columns=("project", "title"), show="headings", selectmode="extended")
        self.tree.heading("project", text="Projet")
        self.tree.heading("title", text="Conversation")
        self.tree.column("project", width=220)
        self.tree.column("title", width=650)
        scroll = ttk.Scrollbar(table, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        self.tree.pack(side="left", fill="both", expand=True)
        self.tree.bind("<Double-1>", lambda _: self.preview())
        self.tree.bind("<<TreeviewSelect>>", lambda _: self.update_selection())
        ttk.Label(backup_tab, text="Sources et périmètre : la sélection des conversations est définie dans le premier onglet.", wraplength=760).pack(anchor="w", pady=8)
        for label, var in (("Codex (optionnel)", self.codex), ("Documents / mémoire (optionnel)", self.documents)):
            row = ttk.Frame(backup_tab)
            row.pack(fill="x", pady=4)
            ttk.Label(row, text=label, width=32).pack(side="left")
            ttk.Entry(row, textvariable=var).pack(side="left", fill="x", expand=True)
            ttk.Button(row, text="Parcourir", command=lambda v=var: self.pick_dir(v)).pack(side="left")
            if var is self.codex:
                ttk.Button(row, text="Détecter .codex", command=self.detect_codex).pack(side="left", padx=4)
        ttk.Checkbutton(backup_tab, text="Inclure l'export original COMPLET du compte", variable=self.original).pack(anchor="w")
        ttk.Checkbutton(backup_tab, text="Inclure les pièces jointes repérables (compte entier, inclut l'original)", variable=self.attachments).pack(anchor="w")
        ttk.Checkbutton(backup_tab, text="Pièces jointes liées à la sélection uniquement (sans export original)", variable=self.linked_attachments).pack(anchor="w")
        ttk.Label(backup_tab, text="Archives non chiffrées : conserver dans un emplacement privé. Fermer Codex avant sa sauvegarde.", wraplength=950).pack(anchor="w", pady=5)
        row = ttk.Frame(backup_tab)
        row.pack(fill="x", pady=6)
        for label, fn in (("Exporter sélection / sources", self.save), ("Vérifier une archive", self.verify), ("Comparer deux archives", self.compare), ("Restaurer dans un nouveau dossier", self.restore)):
            b = ttk.Button(row, text=label, command=fn)
            b.pack(side="left", padx=3)
            self.buttons.append(b)
        diagnostic = ttk.LabelFrame(backup_tab, text="Diagnostic Codex", padding=8)
        diagnostic.pack(fill="x", pady=6)
        b = ttk.Button(diagnostic, text="Analyser un ZIP Codex existant", command=self.diagnose_codex)
        b.pack(side="left", padx=3)
        self.buttons.append(b)
        b = ttk.Button(diagnostic, text="Préparer la migration", command=self.prepare_codex)
        b.pack(side="left", padx=3)
        self.buttons.append(b)
        ttk.Label(account_tab, text="Changement de compte sur ce PC", font=("TkDefaultFont", 14, "bold")).pack(anchor="w", pady=6)
        ttk.Label(account_tab, text="1. Avant déconnexion : fermer Codex et créer une sauvegarde, ou réutiliser ton ZIP existant.\n"
                  "2. Se connecter manuellement au nouveau compte. Vérifier les projets visibles, puis fermer Codex.\n"
                  "3. Créer une sauvegarde après connexion et comparer les deux ZIP.\n"
                  "Le diagnostic ne modifie aucun fichier Codex et ne transfère pas les droits de compte.",
                  wraplength=800, justify="left").pack(anchor="w", pady=12)
        for label, fn in (("Créer sauvegarde AVANT", lambda: self.account_capture("avant")),
                          ("Créer sauvegarde APRÈS", lambda: self.account_capture("apres")),
                          ("Comparer AVANT / APRÈS", self.account_compare),
                          ("Préparer une récupération documentaire", self.prepare_codex)):
            b = ttk.Button(account_tab, text=label, command=fn)
            b.pack(anchor="w", fill="x", pady=4)
            self.buttons.append(b)
        ttk.Label(account_tab, text="Conserver les archives dans un emplacement privé. Ne jamais écraser .codex, auth.json ou les bases du nouveau compte.",
                  wraplength=800).pack(anchor="w", pady=12)
        ttk.Label(history_tab, text="Journal facultatif : date UTC, type d'opération et résultat uniquement. Aucun chemin, message ou mot de passe.", wraplength=760).pack(anchor="w", pady=6)
        ttk.Checkbutton(history_tab, text="Enregistrer les opérations pendant cette session", variable=self.record_history).pack(anchor="w")
        history_controls = ttk.Frame(history_tab)
        history_controls.pack(fill="x", pady=8)
        for label, fn in (("Actualiser", self.refresh_history), ("Effacer le journal", self.clear_history)):
            b = ttk.Button(history_controls, text=label, command=fn)
            b.pack(side="left", padx=3)
            self.buttons.append(b)
        history_frame = ttk.Frame(history_tab)
        history_frame.pack(fill="both", expand=True)
        self.history_tree = ttk.Treeview(history_frame, columns=("date", "operation", "status"), show="headings")
        for key, label in (("date", "Date UTC"), ("operation", "Opération"), ("status", "Résultat")):
            self.history_tree.heading(key, text=label)
        history_scroll = ttk.Scrollbar(history_frame, orient="vertical", command=self.history_tree.yview)
        self.history_tree.configure(yscrollcommand=history_scroll.set)
        history_scroll.pack(side="right", fill="y")
        self.history_tree.pack(fill="both", expand=True)
        self.refresh_history()
        self.progress = ttk.Progressbar(frame, mode="indeterminate")
        self.progress.pack(fill="x", pady=(8, 0))
        ttk.Label(frame, textvariable=self.status, wraplength=950).pack(anchor="w", pady=6)
        root.protocol("WM_DELETE_WINDOW", self.close)
        root.after(100, self.poll)

    def account_capture(self, phase):
        import os
        root = expand_path(self.codex.get().strip() or os.environ.get("CODEX_HOME") or Path.home() / ".codex")
        if not root.is_dir():
            messagebox.showwarning("Codex", "Choisir le dossier .codex dans l'onglet Sauvegardes.")
            return
        if not messagebox.askyesno("Sauvegarde", f"Capturer l'état {phase} depuis :\n{root}\n\nCodex et ChatGPT doivent être complètement fermés. Continuer ?"):
            return
        output = filedialog.asksaveasfilename(title="Nouveau ZIP privé", initialfile="codex-" + phase + ".zip",
                                              defaultextension=".zip", filetypes=[("ZIP", "*.zip")])
        if output:
            self.work(lambda: create_backup(output, [], codex=root),
                      lambda result: self.report("Sauvegarde " + phase + " vérifiée", result), "backup")

    def account_compare(self):
        before = filedialog.askopenfilename(title="ZIP AVANT le changement de compte", filetypes=[("ZIP", "*.zip")])
        if not before:
            return
        after = filedialog.askopenfilename(title="ZIP APRÈS le changement de compte", filetypes=[("ZIP", "*.zip")])
        if not after:
            return
        output = filedialog.asksaveasfilename(title="Rapport de diagnostic privé", initialfile="account_comparison.json",
                                              defaultextension=".json", filetypes=[("JSON", "*.json")])
        if not output:
            return
        def done(report):
            lines = ["Comparaison des instantanés locaux (avant → après)."]
            for table, label in (("threads", "Conversations cataloguées"), ("projects", "Projets catalogués")):
                row = report["state"][table]
                if row["status"] == "available":
                    lines.append(f"{label} : {row['before']} → {row['after']} ; absents après : {row['missing']}")
                else:
                    lines.append(label + " : comparaison indisponible")
            for group, label in (("sessions", "Fichiers de sessions"), ("archived_sessions", "Sessions archivées")):
                row = report["files"][group]
                lines.append(f"{label} : {row['before']} → {row['after']} ; chemins absents : {row['missing']}")
            changed = report["technical_files"]["changed"]
            lines.append("Fichiers techniques modifiés : " + (", ".join(changed) or "aucun reconnu"))
            lines.append("Visibilité réelle dans l'application : à vérifier manuellement.")
            self.status.set("Comparaison de compte enregistrée.")
            messagebox.showinfo("Diagnostic de compte", "\n".join(lines))
        self.work(lambda: compare_accounts(before, after, output), done, "account-compare")

    def prepare_codex(self):
        archive = filedialog.askopenfilename(title="Sauvegarde Codex existante", filetypes=[("ZIP", "*.zip")])
        if not archive:
            return
        parent = filedialog.askdirectory(title="Dossier parent privé pour la migration")
        if not parent:
            return
        name = simpledialog.askstring("Dossier de migration", "Nom du nouveau dossier :", initialvalue=Path(archive).stem + "-migration")
        if not name:
            return
        from .core import safe_path
        try:
            if len(safe_path(name).parts) != 1:
                raise ValueError("Nom de dossier simple requis.")
        except ValueError as exc:
            messagebox.showerror("Dossier", str(exc))
            return
        destination = Path(parent) / name
        if not messagebox.askyesno("Données privées", "Créer des documents lisibles en clair contenant la mémoire et les messages disponibles ? Choisir un emplacement privé. Les sources ne seront pas modifiées."):
            return
        def done(report):
            c = report["counts"]
            self.status.set("Dossier de migration créé.")
            messagebox.showinfo("Migration documentaire",
                f"Projets : {c.get('projects', 0)}\nConversations cataloguées : {c.get('threads', 0)}\n"
                f"Mémoires : {c.get('memory_rows', 0)}\nTranscriptions SQLite : {c.get('history_transcripts', 0)}\n"
                f"Transcriptions de sessions : {c.get('rollout_transcripts', 0)} / {c.get('rollout_files', 0)}\n"
                f"Avertissements : {len(report['warnings'])}\n\nConsulter REPORT.json et RESTORE.md. Ne pas partager les documents privés.")
        self.work(lambda: prepare_migration(archive, destination), done, "prepare-migration")

    def diagnose_codex(self):
        archive = filedialog.askopenfilename(title="Sauvegarde Codex existante", filetypes=[("ZIP", "*.zip")])
        if not archive:
            return
        output = filedialog.asksaveasfilename(title="Rapport de structure uniquement", initialfile="codex_schema.json",
                                              defaultextension=".json", filetypes=[("JSON", "*.json")])
        if not output:
            return
        def done(report):
            counts = report["session_files"]
            self.status.set("Diagnostic structurel enregistré.")
            messagebox.showinfo("Diagnostic Codex",
                f"{len(report['databases'])} bases analysées.\n"
                f"Sessions : {sum(counts['sessions'].values())}\n"
                f"Sessions archivées : {sum(counts['archived_sessions'].values())}\n"
                "Rapport enregistré : codex_schema.json ou nom choisi.\n"
                "Aucune valeur des lignes exportée. Vérifier le rapport avant partage.")
        self.work(lambda: diagnose_backup(archive, output), done, "codex-schema")

    def update_selection(self):
        self.selection_status.set(f"{len(self.tree.selection())} sélectionnée(s) — {len(self.tree.get_children())} visible(s) / {len(self.chats)} importée(s)")

    def refresh_history(self):
        try:
            rows = self.history.entries()
            self.history_tree.delete(*self.history_tree.get_children())
            for date, operation, status in rows:
                self.history_tree.insert("", "end", values=(date, operation, "Réussi" if status == "success" else "Échec"))
        except Exception:
            self.status.set("Journal local indisponible.")

    def clear_history(self):
        if messagebox.askyesno("Journal", "Effacer définitivement les entrées du journal local ?"):
            try:
                self.history.clear()
                self.refresh_history()
            except Exception:
                messagebox.showwarning("Journal", "Impossible d'effacer le journal.")

    def close(self):
        if self.busy:
            messagebox.showwarning("Traitement", "Attendre la fin du traitement avant de fermer.")
            return
        self.library_pane.close()
        self.root.destroy()

    def schedule_search(self):
        if self.search_job is not None:
            self.root.after_cancel(self.search_job)
        self.search_job = self.root.after(200, self.refresh)

    def scan_local_data(self):
        if self.busy:
            return
        output = filedialog.asksaveasfilename(title="Rapport d'inventaire local expurgé", initialfile="local_storage_inventory.json",
                                              defaultextension=".json", filetypes=[("JSON", "*.json")])
        if not output:
            return
        def done(report):
            self.scan_tree.delete(*self.scan_tree.get_children())
            for row in report["sources"]:
                files = sum(row["bytes"].values())
                # Counts include additional known-type markers; bytes are disjoint.
                count = sum(v for k, v in row["counts"].items() if k not in ("known_codex_database", "project_instruction_candidate", "leveldb_directory"))
                self.scan_tree.insert("", "end", values=(row["source"], row["status"], count, f"{files / 1024**2:.2f}"))
            for row in report["browsers"]:
                self.scan_tree.insert("", "end", values=(row["browser"] + " (présence seule)", row["status"], "—", "—"))
            self.status.set("Inventaire local terminé. Rapport JSON enregistré.")
            messagebox.showinfo("Exploration locale", "Rapport créé. Aucun fichier de données ouvert ni copié. Relire le JSON avant de le partager.")
        self.work(lambda: save_scan(output), done, "local-scan")

    def detect_codex(self):
        import os
        root = expand_path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")
        if root.is_dir():
            self.codex.set(str(root))
            self.status.set("Dossier Codex trouvé. Fermer Codex avant de sauvegarder.")
        else:
            messagebox.showwarning("Codex", "Aucun dossier par défaut trouvé. Choisir le dossier manuellement.")

    def pick_dir(self, var):
        path = filedialog.askdirectory(initialdir=str(Path.home()))
        if path:
            var.set(path)

    def work(self, fn, done, operation=None):
        if self.busy:
            return
        self.busy = True
        self.status.set("Traitement en cours…")
        self.progress.start(12)
        record = self.record_history.get()
        for button in self.buttons:
            button.configure(state="disabled")
        def worker():
            try:
                result, error = fn(), None
            except Exception as exc:
                result, error = None, str(exc)
            journal_error = False
            if record and operation:
                try:
                    self.history.append(operation, error is None)
                except Exception:
                    journal_error = True
            self.jobs.put((done, result, error, journal_error))
        threading.Thread(target=worker, daemon=True).start()

    def poll(self):
        try:
            done, result, error, journal_error = self.jobs.get_nowait()
        except queue.Empty:
            self.root.after(100, self.poll)
            return
        self.busy = False
        self.progress.stop()
        for button in self.buttons:
            button.configure(state="normal")
        if error is not None:
            self.status.set("Échec : " + error)
            messagebox.showerror("Erreur", error)
        else:
            try:
                done(result)
            except Exception as exc:
                messagebox.showerror("Interface", str(exc))
        self.refresh_history()
        if journal_error:
            messagebox.showwarning("Journal", "L’opération a terminé, mais son résultat n’a pas pu être enregistré dans le journal.")
        self.root.after(100, self.poll)

    def load(self):
        path = filedialog.askopenfilename(filetypes=[("Exports ChatGPT", "*.zip *.json"), ("Tous", "*.*")])
        if path:
            def done(chats):
                self.chats = chats
                self.content_index.clear()
                self.source = path
                self.refresh()
                self.status.set(f"{len(chats)} conversations importées.")
            self.work(lambda: load_export(path), done, "import")

    def refresh(self):
        if not hasattr(self, "tree"):
            return
        self.search_job = None
        old = set(self.tree.selection())
        self.tree.delete(*self.tree.get_children())
        q = self.search.get()
        for c in self.chats:
            content = None
            if q.strip() and self.full_text.get():
                if c.key not in self.content_index:
                    self.content_index[c.key] = searchable_content(c)
                content = self.content_index[c.key]
            if matches(c, q, content):
                self.tree.insert("", "end", iid=c.key, values=(c.project, c.title))
                if c.key in old:
                    self.tree.selection_add(c.key)
        self.update_selection()

    def selected(self):
        keys = set(self.tree.selection())
        return [c for c in self.chats if c.key in keys]

    def assign(self):
        chats = self.selected()
        if not chats:
            return
        project = simpledialog.askstring("Classer", "Nom du projet :")
        if project and project.strip():
            if len(project.strip()) > 1024:
                messagebox.showerror("Projet", "Nom trop long (1024 caractères maximum).")
                return
            for c in chats:
                c.project = project.strip()
            self.refresh()

    def save_classification(self):
        if not self.chats:
            return
        path = filedialog.asksaveasfilename(defaultextension=".json", filetypes=[("Classement JSON", "*.json")])
        if path:
            chats = list(self.chats)
            self.work(lambda: save_profile(path, chats),
                      lambda r: messagebox.showinfo("Classement", f"{r['saved']} affectations enregistrées ; {r['ambiguous']} ambiguës ignorées. Fichier privé, non chiffré."), "classification-save")

    def load_classification(self):
        if not self.chats:
            return
        path = filedialog.askopenfilename(filetypes=[("Classement JSON", "*.json")])
        if path:
            try:
                result = apply_profile(path, self.chats)
                self.refresh()
                messagebox.showinfo("Classement", f"{result['matched']} affectations restaurées ; {result['unmatched']} absentes ; {result['ambiguous']} ambiguës.")
            except Exception as exc:
                messagebox.showerror("Erreur", str(exc))

    def inspect(self):
        if not self.source:
            messagebox.showwarning("Export requis", "Importer un export ChatGPT.")
            return
        source, chats = self.source, list(self.chats)
        def done(report):
            import json
            window = tk.Toplevel(self.root)
            window.title("Inventaire de l'export")
            widget = tk.Text(window, wrap="word")
            widget.pack(fill="both", expand=True)
            widget.insert("1.0", json.dumps(report, ensure_ascii=False, indent=2))
            widget.configure(state="disabled")
            self.status.set("Inventaire terminé.")
        self.work(lambda: inspect_export(source, chats), done, "inspect")

    def zip_pair(self, second_title):
        first = filedialog.askopenfilename(title="Sauvegarde complète de référence", filetypes=[("ZIP", "*.zip")])
        if not first:
            return None
        second = filedialog.askopenfilename(title=second_title, filetypes=[("ZIP", "*.zip")])
        if not second:
            return None
        output = filedialog.asksaveasfilename(title="Nouveau ZIP", defaultextension=".zip", filetypes=[("ZIP", "*.zip")])
        return (first, second, output) if output else None

    def make_delta(self):
        paths = self.zip_pair("Nouvelle sauvegarde complète")
        if paths:
            def done(result):
                self.status.set("Différentiel créé et reconstruction vérifiée.")
                messagebox.showinfo("Différentiel", f"{result['changed']} fichiers ajoutés/modifiés ; {result['removed']} retirés. Conserver la sauvegarde complète de référence.")
            self.work(lambda: create_differential(*paths), done, "delta")

    def rebuild(self):
        paths = self.zip_pair("Archive différentielle")
        if paths:
            self.work(lambda: rebuild_full(*paths), lambda result: self.report("ZIP complet reconstruit", result), "rebuild")

    def make_profile(self):
        if self.linked_attachments.get() and (self.original.get() or self.attachments.get()):
            messagebox.showwarning("Options incompatibles", "Choisir un seul mode de pièces jointes.")
            return
        project = simpledialog.askstring("Profil", "Nom exact du projet (vide = tous les chats, pas seulement la sélection) :")
        if project is None:
            return
        classification = None
        if self.source and messagebox.askyesno("Classement", "Utiliser un fichier de classement JSON déjà enregistré ?"):
            classification = filedialog.askopenfilename(filetypes=[("JSON", "*.json")])
            if not classification:
                return
        mode = ("linked" if self.linked_attachments.get() else "account" if self.attachments.get()
                else "original" if self.original.get() else "none")
        settings = {"export": self.source, "codex": self.codex.get().strip() or None,
                    "documents": self.documents.get().strip() or None,
                    "classification": classification, "project": project.strip() or None,
                    "attachment_mode": mode}
        path = filedialog.asksaveasfilename(title="Nouveau profil privé", defaultextension=".json", filetypes=[("JSON", "*.json")])
        if path:
            def done(_):
                self.status.set("Profil enregistré.")
                messagebox.showinfo("Profil", "Les chemins et options sont enregistrés, pas les messages. Garder ce fichier privé.")
            self.work(lambda: save_backup_profile(path, settings), done, "profile-save")

    def run_profile(self):
        path = filedialog.askopenfilename(title="Profil de sauvegarde", filetypes=[("JSON", "*.json")])
        if not path:
            return
        try:
            settings = load_backup_profile(path)
        except Exception as exc:
            messagebox.showerror("Profil invalide", str(exc))
            return
        override = None
        if settings["export"] and messagebox.askyesno("Export", "Remplacer l'export ChatGPT par un export plus récent ?"):
            override = filedialog.askopenfilename(filetypes=[("Export ChatGPT", "*.zip *.json")])
            if not override:
                return
        import json
        shown = dict(settings)
        if override:
            shown["export"] = override
        if not messagebox.askyesno("Vérifier le périmètre", "Exécuter ce profil ? Les dossiers et options de compte entier peuvent contenir des données privées.\n\n" + json.dumps(shown, ensure_ascii=False, indent=2)):
            return
        output = filedialog.asksaveasfilename(title="Nouvelle sauvegarde", defaultextension=".zip", filetypes=[("ZIP", "*.zip")])
        if output:
            self.work(lambda: run_backup_profile(settings, output, export_override=override),
                      lambda result: self.report("Sauvegarde du profil vérifiée", result), "profile-run")

    def crypto(self, action):
        source = filedialog.askopenfilename(title="Fichier source",
            filetypes=[("Tous les fichiers", "*.*")] if action == "encrypt" else [("Conteneur chiffré", "*.mtenc"), ("Tous les fichiers", "*.*")])
        if not source:
            return
        output = None
        if action != "verify":
            output = filedialog.asksaveasfilename(title="Nouveau fichier",
                defaultextension=".mtenc" if action == "encrypt" else "",
                initialfile=Path(source).name + ".mtenc" if action == "encrypt" else Path(source).stem)
            if not output:
                return
        password = simpledialog.askstring("Phrase de passe", "Phrase de passe (12 caractères minimum pour chiffrer) :", show="*")
        if password is None:
            return
        if action == "encrypt":
            confirmation = simpledialog.askstring("Confirmation", "Confirmer la phrase de passe :", show="*")
            if password != confirmation:
                messagebox.showwarning("Phrase de passe", "Les phrases de passe diffèrent.")
                return
            if not messagebox.askyesno("Chiffrement", "La source non chiffrée sera conservée. Sans la phrase de passe, le conteneur sera irrécupérable. Continuer ?"):
                return
            fn = lambda: encrypt_file(source, output, password)
            result_message = "Fichier chiffré et authentifié. Source conservée."
        elif action == "decrypt":
            if not messagebox.askyesno("Déchiffrement", "Le fichier de destination sera en clair. Choisir un stockage privé. Continuer ?"):
                return
            fn = lambda: decrypt_file(source, output, password)
            result_message = "Fichier authentifié et déchiffré. Vérifier ensuite le ZIP si applicable."
        else:
            fn = lambda: verify_encrypted(source, password)
            result_message = "Authentification cryptographique réussie."
        def done(_):
            self.status.set(result_message)
            messagebox.showinfo("Chiffrement", result_message)
        self.work(fn, done, "verify-encrypted" if action == "verify" else action)

    def compare(self):
        a = filedialog.askopenfilename(title="Ancienne sauvegarde", filetypes=[("Sauvegarde ZIP", "*.zip")])
        if not a:
            return
        b = filedialog.askopenfilename(title="Nouvelle sauvegarde", filetypes=[("Sauvegarde ZIP", "*.zip")])
        if not b:
            return
        def done(result):
            window = tk.Toplevel(self.root)
            window.title("Comparaison des sauvegardes")
            widget = tk.Text(window, wrap="word")
            widget.pack(fill="both", expand=True)
            for key, label in (("added", "Ajouts"), ("removed", "Suppressions"), ("changed", "Modifications")):
                widget.insert("end", f"{label} : {len(result[key])}\n" + "\n".join(result[key]) + "\n\n")
            widget.insert("end", f"Fichiers inchangés : {result['unchanged']}")
            widget.configure(state="disabled")
            self.status.set("Comparaison terminée.")
        self.work(lambda: compare_backups(a, b), done, "compare")

    def preview(self):
        chats = self.selected()
        if not chats or self.busy:
            return
        try:
            text = chats[0].transcript()
        except Exception as exc:
            messagebox.showerror("Erreur", str(exc))
            return
        window = tk.Toplevel(self.root)
        window.title(chats[0].title)
        widget = tk.Text(window, wrap="word")
        widget.pack(fill="both", expand=True)
        widget.insert("1.0", text)
        widget.configure(state="disabled")

    def save(self):
        chats = self.selected()
        codex, docs = self.codex.get().strip() or None, self.documents.get().strip() or None
        if not chats and not codex and not docs and not self.original.get() and not self.attachments.get():
            messagebox.showwarning("Sélection", "Sélectionner des conversations ou un dossier.")
            return
        attachments = self.attachments.get()
        linked = self.linked_attachments.get()
        if linked and (self.original.get() or attachments):
            messagebox.showwarning("Options incompatibles", "Choisir les pièces jointes liées OU la sauvegarde du compte entier.")
            return
        if linked and (not self.source or not chats):
            messagebox.showwarning("Sélection", "Importer un ZIP et sélectionner les conversations.")
            return
        linked_source = self.source if linked else None
        original = self.source if self.original.get() or attachments else None
        if (self.original.get() or attachments) and not self.source:
            messagebox.showwarning("Export requis", "Importer un export ChatGPT.")
            return
        if not messagebox.askyesno("Confirmer", f"Sauvegarder {len(chats)} conversations ? Les dossiers optionnels et l'export original peuvent contenir des données privées de tout le compte. Les bases Codex et métadonnées peuvent contenir des informations sensibles ; fermer Codex avant de continuer."):
            return
        output = filedialog.asksaveasfilename(defaultextension=".zip", filetypes=[("Sauvegarde ZIP", "*.zip")])
        if output:
            self.work(lambda: create_backup(output, chats, codex=codex, documents=docs, original=original,
                                            attachments=attachments, linked_source=linked_source),
                      lambda result: self.report("Sauvegarde vérifiée", result), "backup")

    def report(self, title, manifest):
        text = f"{title} : {manifest['conversations']} conversations ChatGPT."
        counts = manifest.get("codex")
        if isinstance(counts, dict):
            text += (f"\nFichiers de sessions Codex : {counts.get('session_files', 0)}"
                     f"\nFichiers de sessions archivées : {counts.get('archived_session_files', 0)}"
                     f"\nBases SQLite sauvegardées : {counts.get('sqlite_databases', 0)}"
                     f"\nFichiers de mémoire : {counts.get('memory_files', 0)}"
                     f"\nFichiers de projets : {counts.get('project_files', 0)}"
                     f"\nAutres fichiers Codex : {counts.get('other_files', 0)}")
        files = manifest.get("files", {})
        text += f"\nFichiers vérifiés : {len(files)} — {sum(v['size'] for v in files.values()) / 1024**2:.2f} Mio non compressés."
        self.status.set(title + " — " + str(len(files)) + " fichiers vérifiés.")
        warnings = manifest.get("warnings", [])
        messagebox.showinfo(title, text + ("\n\nAvertissements :\n" + "\n".join(warnings[:20]) +
                            ("\nVoir manifest.json pour la liste complète." if len(warnings) > 20 else "") if warnings else ""))

    def verify(self):
        path = filedialog.askopenfilename(filetypes=[("Sauvegarde ZIP", "*.zip")])
        if path:
            self.work(lambda: verify_backup(path), lambda result: self.report("Intégrité confirmée", result), "verify")

    def restore(self):
        path = filedialog.askopenfilename(filetypes=[("Sauvegarde ZIP", "*.zip")])
        if not path:
            return
        parent = filedialog.askdirectory(title="Dossier parent de la restauration")
        if not parent:
            return
        name = simpledialog.askstring("Nouveau dossier", "Nom du nouveau dossier :", initialvalue=Path(path).stem + "-restored")
        if not name:
            return
        if name in (".", "..") or any(c in name for c in "/\\:") or Path(name).name != name:
            messagebox.showerror("Erreur", "Nom de dossier invalide.")
            return
        destination = Path(parent) / name
        self.work(lambda: restore_backup(path, destination), lambda result: self.report("Restauration terminée", result), "restore")

def launch():
    root = tk.Tk()
    App(root)
    root.mainloop()
