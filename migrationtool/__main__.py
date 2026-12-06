import argparse
import getpass
import json
from pathlib import Path
from .core import load_export, create_backup, verify_backup, restore_backup, compare_backups, inspect_export
from .catalog import apply_profile, matches, searchable_content
from .differential import create_differential, rebuild_full, restore_differential
from .backup_profiles import save_backup_profile, load_backup_profile, run_backup_profile
from .encryption import encrypt_file, decrypt_file, verify_encrypted
from .codex_schema import diagnose_backup
from .codex_portable import prepare_migration
from .account_migration import compare_accounts

def main():
    parser = argparse.ArgumentParser(description="MigrationTool : sauvegarde locale")
    subs = parser.add_subparsers(dest="action")
    ls = subs.add_parser("list")
    ls.add_argument("export")
    ls.add_argument("--classification")
    ls.add_argument("--query")
    ls.add_argument("--full-text", action="store_true")
    inspect = subs.add_parser("inspect")
    inspect.add_argument("export")
    diff = subs.add_parser("compare")
    diff.add_argument("old")
    diff.add_argument("new")
    backup = subs.add_parser("backup")
    backup.add_argument("output")
    backup.add_argument("--export")
    backup.add_argument("--classification")
    backup.add_argument("--project", help="Filtrer par nom de projet explicite")
    backup.add_argument("--codex")
    backup.add_argument("--documents")
    backup.add_argument("--original", action="store_true", help="Inclure l'export complet du compte")
    backup.add_argument("--attachments", action="store_true", help="Inclure les pièces jointes du compte et l'export complet")
    backup.add_argument("--linked-attachments", action="store_true", help="Copier uniquement les pièces jointes liées aux chats sélectionnés")
    for action in ("delta", "rebuild", "restore-delta"):
        cmd = subs.add_parser(action)
        cmd.add_argument("base")
        cmd.add_argument("latest" if action == "delta" else "delta")
        cmd.add_argument("output")
    profile = subs.add_parser("profile-save")
    profile.add_argument("profile")
    for key in ("export", "codex", "documents", "classification", "project"):
        profile.add_argument("--" + key)
    profile.add_argument("--attachment-mode", choices=("none", "original", "account", "linked"), default="none")
    run = subs.add_parser("profile-run")
    run.add_argument("profile")
    run.add_argument("output")
    run.add_argument("--export")
    for action in ("encrypt", "decrypt", "verify-encrypted"):
        cmd = subs.add_parser(action)
        cmd.add_argument("source")
        if action != "verify-encrypted":
            cmd.add_argument("output")
    schema = subs.add_parser("codex-schema")
    schema.add_argument("archive")
    schema.add_argument("output")
    portable = subs.add_parser("prepare-migration")
    portable.add_argument("archive")
    portable.add_argument("destination")
    account = subs.add_parser("account-compare")
    account.add_argument("before")
    account.add_argument("after")
    account.add_argument("output")
    projects = subs.add_parser("library-projects")
    projects.add_argument("archive")
    handover = subs.add_parser("handover")
    handover.add_argument("archive")
    handover.add_argument("project", help="Identifiant exact retourné par library-projects")
    handover.add_argument("destination")
    scan = subs.add_parser("local-scan")
    scan.add_argument("output")
    for action in ("verify", "restore"):
        cmd = subs.add_parser(action)
        cmd.add_argument("archive")
        if action == "restore":
            cmd.add_argument("destination")
    try:
        args = parser.parse_args()
        if args.action is None:
            from .gui import launch
            launch()
        elif args.action == "list":
            chats = load_export(args.export)
            if args.classification:
                apply_profile(args.classification, chats)
            for c in chats:
                if not args.query or matches(c, args.query, searchable_content(c) if args.full_text else None):
                    print(f"{c.key}\t{c.project}\t{c.title}")
        elif args.action == "inspect":
            print(json.dumps(inspect_export(args.export), ensure_ascii=False, indent=2))
        elif args.action == "compare":
            print(json.dumps(compare_backups(args.old, args.new), ensure_ascii=False, indent=2))
        elif args.action == "backup":
            chats = load_export(args.export) if args.export else []
            if args.classification:
                if not args.export:
                    parser.error("--classification exige --export")
                apply_profile(args.classification, chats)
            if args.project:
                chats = [c for c in chats if c.project == args.project]
            if args.linked_attachments and (args.original or args.attachments):
                parser.error("--linked-attachments est incompatible avec --original et --attachments")
            if (args.original or args.attachments or args.linked_attachments) and not args.export:
                parser.error("--original/--attachments exige --export")
            result = create_backup(args.output, chats, codex=args.codex, documents=args.documents,
                                   original=args.export if args.original or args.attachments else None,
                                   attachments=args.attachments, linked_source=args.export if args.linked_attachments else None)
            print(json.dumps({"conversations": result["conversations"], "codex": result.get("codex"), "warnings": result["warnings"]}, ensure_ascii=False, indent=2))
        elif args.action == "delta":
            print(json.dumps(create_differential(args.base, args.latest, args.output), ensure_ascii=False))
        elif args.action == "rebuild":
            rebuild_full(args.base, args.delta, args.output)
            print("Archive complète reconstruite et vérifiée.")
        elif args.action == "restore-delta":
            restore_differential(args.base, args.delta, args.output)
            print("Restauration différentielle terminée.")
        elif args.action == "profile-save":
            settings = {key: getattr(args, key) for key in
                        ("export", "codex", "documents", "classification", "project", "attachment_mode")}
            save_backup_profile(args.profile, settings)
            print("Profil enregistré. Garder ce fichier privé.")
        elif args.action == "profile-run":
            result = run_backup_profile(load_backup_profile(args.profile), args.output, export_override=args.export)
            print(json.dumps({"conversations": result["conversations"], "codex": result.get("codex"), "warnings": result["warnings"]}, ensure_ascii=False))
        elif args.action in ("encrypt", "decrypt", "verify-encrypted"):
            import sys
            if not sys.stdin.isatty():
                raise ValueError("Un terminal interactif est requis pour saisir le mot de passe sans écho.")
            password = getpass.getpass("Phrase de passe : ")
            if args.action == "encrypt":
                if password != getpass.getpass("Confirmer : "):
                    raise ValueError("Les phrases de passe diffèrent.")
                encrypt_file(args.source, args.output, password)
                print("Fichier chiffré et authentifié. Source conservée.")
            elif args.action == "decrypt":
                decrypt_file(args.source, args.output, password)
                print("Fichier authentifié et déchiffré. Vérifier ensuite le ZIP si applicable.")
            else:
                size = verify_encrypted(args.source, password)
                print(f"Authentification réussie ({size} octets de données).")
        elif args.action == "codex-schema":
            report = diagnose_backup(args.archive, args.output)
            print(f"Rapport structurel : {len(report['databases'])} bases analysées.")
        elif args.action == "prepare-migration":
            report = prepare_migration(args.archive, args.destination)
            print(json.dumps(report, ensure_ascii=False, indent=2))
        elif args.action == "account-compare":
            report = compare_accounts(args.before, args.after, args.output)
            print(json.dumps(report, ensure_ascii=False, indent=2))
        elif args.action in ("library-projects", "handover"):
            from .project_library import ProjectLibrary
            from .handover import create_handover
            lib = ProjectLibrary(args.archive)
            try:
                if args.action == "library-projects":
                    print(json.dumps(lib.projects, ensure_ascii=False, indent=2))
                else:
                    report = create_handover(lib, args.project, args.destination)
                    print(json.dumps({"sources": len(report["sources"]), "goals": report["goal_count"]}, ensure_ascii=False))
            finally:
                lib.close()
        elif args.action == "local-scan":
            from .local_scan import save_scan
            report = save_scan(args.output)
            print(json.dumps({"sources": len(report["sources"]), "mode": report["mode"]}, ensure_ascii=False))
        elif args.action == "verify":
            print("Archive vérifiée :", verify_backup(args.archive)["conversations"], "conversations")
        else:
            restore_backup(args.archive, args.destination)
            print("Restauration terminée :", Path(args.destination))
    except Exception as exc:
        parser.exit(1, f"Erreur : {exc}\n")

if __name__ == "__main__":
    main()
