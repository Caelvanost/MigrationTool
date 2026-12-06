"""Tk project browser integrated with the app worker."""
import os
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, simpledialog
from pathlib import Path
from .project_library import ProjectLibrary
from .handover import create_handover, build_prompt
from .core import safe_path, safe_name

class LibraryPane:
    def __init__(self, parent, app):
        self.app, self.library = app, None
        self.groups = []
        self.last_handover = None
        self.query = tk.StringVar()
        self.full = tk.BooleanVar()
        toolbar = ttk.Frame(parent)
        toolbar.pack(fill="x", pady=4)
        for label, fn in (("Ouvrir une sauvegarde ZIP", self.load), ("Fermer la bibliothèque", self.close),
                          ("Exporter le fichier", self.export), ("Ouvrir un dossier local", self.open_folder)):
            b = ttk.Button(toolbar, text=label, command=fn)
            b.pack(side="left", padx=3)
            app.buttons.append(b)
        row = ttk.Frame(parent)
        row.pack(fill="x", pady=4)
        ttk.Entry(row, textvariable=self.query).pack(side="left", fill="x", expand=True)
        ttk.Checkbutton(row, text="Contenu (aperçu 2 Mio max.)", variable=self.full).pack(side="left")
        b = ttk.Button(row, text="Rechercher", command=self.refresh)
        b.pack(side="left")
        app.buttons.append(b)
        handover_row = ttk.Frame(parent)
        handover_row.pack(fill="x", pady=4)
        self.handover_choices = {name: tk.BooleanVar(value=True) for name in ("Conversation", "Mémoire", "Document")}
        for name, value in self.handover_choices.items():
            ttk.Checkbutton(handover_row, text=name, variable=value).pack(side="left", padx=3)
        for label, fn in (("Générer le dossier de reprise", self.handover),
                          ("Copier le prompt de reprise", self.copy_prompt)):
            b = ttk.Button(handover_row, text=label, command=fn)
            b.pack(side="left", padx=3)
            app.buttons.append(b)
        self.info = tk.StringVar(value="Choisir un ZIP privé. Les données restent locales.")
        ttk.Label(parent, textvariable=self.info, wraplength=950).pack(anchor="w", pady=3)
        pane = ttk.Panedwindow(parent, orient="horizontal")
        pane.pack(fill="both", expand=True)
        left = ttk.Frame(pane)
        right = ttk.Frame(pane)
        pane.add(left, weight=1)
        pane.add(right, weight=3)
        self.project_list = tk.Listbox(left, exportselection=False, width=28)
        sb = ttk.Scrollbar(left, orient="vertical", command=self.project_list.yview)
        self.project_list.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.project_list.pack(fill="both", expand=True)
        self.project_list.bind("<<ListboxSelect>>", lambda _: self.refresh())
        table = ttk.Frame(right)
        table.pack(fill="both", expand=True)
        self.tree = ttk.Treeview(table, columns=("type", "title", "source"), show="headings", selectmode="browse", height=7)
        for name, title, width in (("type", "Type", 95), ("title", "Titre", 285), ("source", "Source", 110)):
            self.tree.heading(name, text=title)
            self.tree.column(name, width=width)
        scroll = ttk.Scrollbar(table, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        self.tree.pack(fill="both", expand=True)
        self.tree.bind("<<TreeviewSelect>>", lambda _: self.show())
        preview = ttk.Frame(right)
        preview.pack(fill="both", expand=True, pady=4)
        self.text = tk.Text(preview, wrap="word", height=12, state="disabled")
        scroll = ttk.Scrollbar(preview, orient="vertical", command=self.text.yview)
        self.text.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        self.text.pack(fill="both", expand=True)

    def set_text(self, text):
        self.text.configure(state="normal")
        self.text.delete("1.0", "end")
        self.text.insert("1.0", text)
        self.text.configure(state="disabled")

    def close(self):
        if self.app.busy:
            return
        if self.library:
            self.library.close()
            self.library = None
        self.groups = []
        self.last_handover = None
        self.project_list.delete(0, "end")
        self.tree.delete(*self.tree.get_children())
        self.set_text("")
        self.info.set("Bibliothèque fermée. Cache temporaire supprimé.")

    def load(self):
        if self.app.busy:
            return
        archive = filedialog.askopenfilename(title="Sauvegarde MigrationTool", filetypes=[("ZIP", "*.zip")])
        if not archive:
            return
        if not messagebox.askyesno("Bibliothèque privée", "Le ZIP sera vérifié. Des documents temporaires en clair peuvent être créés à côté du ZIP et supprimés à la fermeture normale. Choisir uniquement un emplacement privé. Continuer ?"):
            return
        self.close()
        def done(lib):
            self.library = lib
            self.groups = [None] + sorted(lib.projects, key=lambda p: lib.projects[p].casefold())
            self.project_list.insert("end", "Tous les projets")
            for p in self.groups[1:]:
                self.project_list.insert("end", lib.projects[p])
            self.project_list.selection_set(0)
            self.app.status.set("Bibliothèque chargée.")
            self.refresh()
        self.app.work(lambda: ProjectLibrary(archive), done, "library-open")

    def group(self):
        sel = self.project_list.curselection()
        return self.groups[sel[0]] if sel and self.groups else None

    def refresh(self):
        if not self.library or self.app.busy:
            return
        lib = self.library
        group, query, full = self.group(), self.query.get(), self.full.get()
        def done(indices):
            self.tree.delete(*self.tree.get_children())
            for i in indices:
                e = lib.entries[i]
                self.tree.insert("", "end", iid=str(i), values=(e.category, e.title, e.source))
            self.info.set(f"{len(indices)} éléments affichés — {len(lib.warnings)} avertissements d'extraction. Les catalogues ne sont pas des historiques.")
            roots = lib.roots.get(group, [])
            self.set_text("Dossiers de travail enregistrés (à vérifier manuellement) :\n" + "\n".join(roots) if roots else "Sélectionner un élément pour le consulter.")
            self.app.status.set("Recherche terminée.")
        self.app.work(lambda: lib.search(group, query, full), done)

    def selected(self):
        sel = self.tree.selection()
        return self.library.entries[int(sel[0])] if self.library and sel else None

    def show(self):
        if self.app.busy:
            return
        entry = self.selected()
        if entry:
            try:
                self.set_text(entry.title + "\n" + entry.source + "\n" + entry.note + "\n\n" + self.library.preview(entry))
            except Exception as exc:
                self.set_text(str(exc))

    def export(self):
        entry = self.selected()
        if self.app.busy or not entry or not entry.path:
            return
        output = filedialog.asksaveasfilename(title="Exporter vers un nouveau fichier privé",
                                              initialfile=Path(entry.path).name)
        if output:
            lib = self.library
            self.app.work(lambda: lib.export(entry, output),
                          lambda _: self.app.status.set("Fichier exporté."), "library-export")

    def handover(self):
        if self.app.busy or not self.library:
            return
        group = self.group()
        lib = self.library
        if group is None or group == "none":
            messagebox.showwarning("Reprise", "Sélectionner un seul projet dans la liste de gauche.")
            return
        categories = [name for name, value in self.handover_choices.items() if value.get()]
        if not categories:
            messagebox.showwarning("Reprise", "Choisir au moins une catégorie de sources.")
            return
        parent = filedialog.askdirectory(title="Dossier parent privé, hors du dépôt et de Codex")
        if not parent:
            return
        name = simpledialog.askstring("Dossier de reprise", "Nom du nouveau dossier :",
                                      initialvalue=safe_name(lib.projects[group]) + "-reprise")
        if not name:
            return
        try:
            if len(safe_path(name).parts) != 1:
                raise ValueError("Choisir un nom de dossier simple.")
        except ValueError as exc:
            messagebox.showerror("Reprise", str(exc))
            return
        destination = Path(parent) / name
        if not messagebox.askyesno("Reprise privée", "Exporter les sources du projet sélectionné en clair, avec les objectifs historiques ? Les fichiers de projet binaires et les autres projets restent exclus. Relire le dossier avant tout partage."):
            return
        def done(report):
            self.last_handover = destination.resolve()
            self.app.status.set("Dossier de reprise créé.")
            self.set_text(build_prompt(self.last_handover))
            messagebox.showinfo("Reprise", f"Dossier créé :\n{destination}\n\n"
                f"Sources : {len(report['sources'])}\nObjectifs historiques : {report['goal_count']}\n"
                "Lire CONTEXT.md et INDEX.json, puis copier le prompt de reprise.")
        self.app.work(lambda: create_handover(lib, group, destination, categories), done, "library-handover")

    def copy_prompt(self):
        if self.app.busy:
            return
        if not self.last_handover:
            messagebox.showinfo("Reprise", "Générer d'abord un dossier de reprise.")
            return
        self.app.root.clipboard_clear()
        self.app.root.clipboard_append(build_prompt(self.last_handover))
        self.app.status.set("Prompt de reprise copié. Relire avant envoi.")

    def open_folder(self):
        if self.app.busy or not self.library:
            return
        # An archived path is never executed or opened automatically.
        folder = filedialog.askdirectory(title="Choisir le dossier de développement local")
        if not folder:
            return
        if os.name != "nt":
            messagebox.showinfo("Dossier", folder)
            return
        if folder.startswith(("//", "\\\\")) or not Path(folder).is_dir():
            messagebox.showwarning("Dossier", "Choisir un dossier local existant.")
            return
        if messagebox.askyesno("Ouvrir le dossier", "Ouvrir dans l'Explorateur :\n" + folder):
            try:
                os.startfile(folder)
            except OSError as exc:
                messagebox.showerror("Dossier", str(exc))
