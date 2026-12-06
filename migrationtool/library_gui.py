"""Tk project browser integrated with the app worker."""
import os
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from pathlib import Path
from .project_library import ProjectLibrary

class LibraryPane:
    def __init__(self, parent, app):
        self.app, self.library = app, None
        self.groups = []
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
