import argparse
import json
from pathlib import Path
from .core import load_export, create_backup, verify_backup, restore_backup

def main():
    parser = argparse.ArgumentParser(description="MigrationTool : sauvegarde locale")
    subs = parser.add_subparsers(dest="action")
    ls = subs.add_parser("list")
    ls.add_argument("export")
    backup = subs.add_parser("backup")
    backup.add_argument("output")
    backup.add_argument("--export")
    backup.add_argument("--project", help="Filtrer par nom de projet explicite")
    backup.add_argument("--codex")
    backup.add_argument("--documents")
    backup.add_argument("--original", action="store_true", help="Inclure l'export complet du compte")
    backup.add_argument("--attachments", action="store_true", help="Inclure les pièces jointes du compte et l'export complet")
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
            for c in load_export(args.export):
                print(f"{c.key}\t{c.project}\t{c.title}")
        elif args.action == "backup":
            chats = load_export(args.export) if args.export else []
            if args.project:
                chats = [c for c in chats if c.project == args.project]
            if (args.original or args.attachments) and not args.export:
                parser.error("--original/--attachments exige --export")
            result = create_backup(args.output, chats, codex=args.codex, documents=args.documents,
                                   original=args.export if args.original or args.attachments else None,
                                   attachments=args.attachments)
            print(json.dumps({"conversations": result["conversations"], "warnings": result["warnings"]}, ensure_ascii=False, indent=2))
        elif args.action == "verify":
            print("Archive vérifiée :", verify_backup(args.archive)["conversations"], "conversations")
        else:
            restore_backup(args.archive, args.destination)
            print("Restauration terminée :", Path(args.destination))
    except Exception as exc:
        parser.exit(1, f"Erreur : {exc}\n")

if __name__ == "__main__":
    main()
