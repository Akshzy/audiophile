import argparse
import json
import sys

from .engine import FORMATS, acquire, export, inspect


def main():
    parser = argparse.ArgumentParser(description="Audiophile audio preservation")
    subcommands = parser.add_subparsers(dest="command", required=True)

    inspection = subcommands.add_parser("inspect")
    inspection.add_argument("source")

    conversion = subcommands.add_parser("convert")
    conversion.add_argument("source")
    conversion.add_argument("destination")
    conversion.add_argument("--format", choices=FORMATS, required=True)
    conversion.add_argument("--allow-quantization", action="store_true",
                            help="Allow FLAC or ALAC to change decoded sample precision")

    acquisition = subcommands.add_parser("acquire")
    acquisition.add_argument("url")
    acquisition.add_argument("directory")
    acquisition.add_argument("--authorized", action="store_true")

    args = parser.parse_args()
    try:
        if args.command == "inspect":
            result = inspect(args.source)
        elif args.command == "convert":
            result = export(
                args.source, args.destination, args.format,
                allow_pcm_change=args.allow_quantization,
            )
        else:
            source = acquire(
                args.url, args.directory, args.authorized,
                progress=lambda message: print(message, file=sys.stderr),
            )
            result = {"source": str(source), "manifest": str(source.parent / "provenance.json")}
        print(json.dumps(result, indent=2))
    except KeyboardInterrupt:
        parser.exit(130, "Cancelled.\n")
    except (ValueError, RuntimeError, OSError) as exc:
        parser.exit(1, f"Error: {exc}\n")


if __name__ == "__main__":
    main()
