import argparse
import json
from pathlib import Path
from .engine import acquire, export, inspect


def main():
    p=argparse.ArgumentParser(description='Audiophile: source-first audio preservation')
    sub=p.add_subparsers(dest='command',required=True)
    i=sub.add_parser('inspect'); i.add_argument('source')
    c=sub.add_parser('convert'); c.add_argument('source'); c.add_argument('destination'); c.add_argument('--format',choices=['original','mp3','flac','alac'],required=True)
    a=sub.add_parser('acquire'); a.add_argument('url'); a.add_argument('directory'); a.add_argument('--authorized',action='store_true')
    args=p.parse_args()
    try:
        if args.command=='inspect': result=inspect(args.source)
        elif args.command=='convert': result=export(args.source,args.destination,args.format)
        else:
            directory=Path(args.directory); directory.mkdir(parents=True,exist_ok=False)
            result={'source':str(acquire(args.url,directory,args.authorized))}
        print(json.dumps(result,indent=2))
    except Exception as exc:
        p.exit(1,f'Error: {exc}\n')

if __name__=='__main__': main()
