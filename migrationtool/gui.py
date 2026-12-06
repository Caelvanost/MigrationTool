"""Tkinter interface; heavy work in one worker, UI updates on main thread."""
import queue
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, simpledialog
from pathlib import Path
from .core import load_export, create_backup, verify_backup, restore_backup

class App:
    def __init__(self, root):
        self.root = root
        root.title("MigrationTool — ChatGPT & Codex")
        root.geometry("1000x700")
        self.chats = []
        self.source = None
        self.codex = tk.StringVar()
        self.documents = tk.StringVar()
        self.search = tk.StringVar()
        self.original = tk.BooleanVar()
        self.attachments = tk.BooleanVar()
        self.status = tk.StringVar(value="Choisir un export ou un dossier Codex.")
        self.jobs = queue.Queue()
        self.busy = False
        frame = ttk.Frame(root, padding=12)
        frame.pack(fill="both", expand=True)
        toolbar = ttk.Frame(frame)
        toolbar.pack(fill="x")
        self.buttons = []
        for label, fn in (("Importer ZIP / JSON", self.load), ("Classer la sélection", self.assign),
                          ("Tout sélectionner", lambda: self.tree.selection_set(self.tree.get_children())),
                          ("Lire le chat", self.preview), ("Exporter sélection", self.save)):
            b = ttk.Button(toolbar, text=label, command=fn)
            b.pack(side="left", padx=3)
            self.buttons.append(b)
        row = ttk.Frame(frame)
        row.pack(fill="x", pady=8)
        ttk.Label(row, text="Rechercher titre / projet :").pack(side="left")
        ttk.Entry(row, textvariable=self.search).pack(side="left", fill="x", expand=True, padx=8)
        self.search.trace_add("write", lambda *_: self.refresh())
        table = ttk.Frame(frame)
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
        for label, var in (("Codex (optionnel)", self.codex), ("Documents / mémoire (optionnel)", self.documents)):
            row = ttk.Frame(frame)
            row.pack(fill="x", pady=4)
            ttk.Label(row, text=label, width=32).pack(side="left")
            ttk.Entry(row, textvariable=var).pack(side="left", fill="x", expand=True)
            ttk.Button(row, text="Parcourir", command=lambda v=var: self.pick_dir(v)).pack(side="left")
        ttk.Checkbutton(frame, text="Inclure l'export original COMPLET du compte", variable=self.original).pack(anchor="w")
        ttk.Checkbutton(frame, text="Inclure les pièces jointes repérables (compte entier, inclut l'original)", variable=self.attachments).pack(anchor="w")
        ttk.Label(frame, text="Archives non chiffrées : conserver dans un emplacement privé. Fermer Codex avant sa sauvegarde.", wraplength=950).pack(anchor="w", pady=5)
        row = ttk.Frame(frame)
        row.pack(fill="x")
        for label, fn in (("Vérifier une archive", self.verify), ("Restaurer dans un nouveau dossier", self.restore)):
            b = ttk.Button(row, text=label, command=fn)
            b.pack(side="left", padx=3)
            self.buttons.append(b)
        ttk.Label(frame, textvariable=self.status, wraplength=950).pack(anchor="w", pady=6)
        root.after(100, self.poll)

    def pick_dir(self, var):
        path = filedialog.askdirectory(initialdir=str(Path.home()))
        if path:
            var.set(path)

    def work(self, fn, done):
        if self.busy:
            return
        self.busy = True
        self.status.set("Traitement en cours…")
        for button in self.buttons:
            button.configure(state="disabled")
        def worker():
            try:
                self.jobs.put((done, fn(), None))
            except Exception as exc:
                self.jobs.put((done, None, str(exc)))
        threading.Thread(target=worker, daemon=True).start()

    def poll(self):
        try:
            done, result, error = self.jobs.get_nowait()
        except queue.Empty:
            self.root.after(100, self.poll)
            return
        self.busy = False
        for button in self.buttons:
            button.configure(state="normal")
        if error is not None:
            self.status.set("Échec : " + error)
            messagebox.showerror("Erreur", error)
        else:
            done(result)
        self.root.after(100, self.poll)

    def load(self):
        path = filedialog.askopenfilename(filetypes=[("Exports ChatGPT", "*.zip *.json"), ("Tous", "*.*")])
        if path:
            def done(chats):
                self.chats = chats
                self.source = path
                self.refresh()
                self.status.set(f"{len(chats)} conversations importées.")
            self.work(lambda: load_export(path), done)

    def refresh(self):
        if not hasattr(self, "tree"):
            return
        old = set(self.tree.selection())
        self.tree.delete(*self.tree.get_children())
        q = self.search.get().casefold()
        for c in self.chats:
            if q in (c.title + " " + c.project).casefold():
                self.tree.insert("", "end", iid=c.key, values=(c.project, c.title))
                if c.key in old:
                    self.tree.selection_add(c.key)

    def selected(self):
        keys = set(self.tree.selection())
        return [c for c in self.chats if c.key in keys]

    def assign(self):
        chats = self.selected()
        if not chats:
            return
        project = simpledialog.askstring("Classer", "Nom du projet :")
        if project and project.strip():
            for c in chats:
                c.project = project.strip()
            self.refresh()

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
        if not chats and not codex and not docs:
            messagebox.showwarning("Sélection", "Sélectionner des conversations ou un dossier.")
            return
        attachments = self.attachments.get()
        original = self.source if self.original.get() or attachments else None
        if (self.original.get() or attachments) and not self.source:
            messagebox.showwarning("Export requis", "Importer un export ChatGPT.")
            return
        if not messagebox.askyesno("Confirmer", f"Sauvegarder {len(chats)} conversations ? Les dossiers optionnels et l'export original peuvent contenir des données privées de tout le compte."):
            return
        output = filedialog.asksaveasfilename(defaultextension=".zip", filetypes=[("Sauvegarde ZIP", "*.zip")])
        if output:
            self.work(lambda: create_backup(output, chats, codex=codex, documents=docs, original=original,
                                            attachments=attachments),
                      lambda result: self.report("Sauvegarde vérifiée", result))

    def report(self, title, manifest):
        text = f"{title} : {manifest['conversations']} conversations."
        self.status.set(text)
        warnings = manifest.get("warnings", [])
        messagebox.showinfo(title, text + ("\n\nAvertissements :\n" + "\n".join(warnings[:20]) +
                            ("\nVoir manifest.json pour la liste complète." if len(warnings) > 20 else "") if warnings else ""))

    def verify(self):
        path = filedialog.askopenfilename(filetypes=[("Sauvegarde ZIP", "*.zip")])
        if path:
            self.work(lambda: verify_backup(path), lambda result: self.report("Intégrité confirmée", result))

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
        self.work(lambda: restore_backup(path, destination), lambda result: self.report("Restauration terminée", result))

def launch():
    root = tk.Tk()
    App(root)
    root.mainloop()
