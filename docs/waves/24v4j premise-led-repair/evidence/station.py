import argparse
import hashlib
import json
from pathlib import Path

root = Path(__file__).resolve().parent

def load(path):
    return json.loads((root / path).read_text())

def write(path, value):
    destination = root / path
    destination.parent.mkdir(exist_ok=True, parents=True)
    destination.write_text(json.dumps(value, sort_keys=True) + "\n")

def build():
    write("build/catalog.json", {p.stem: load(p) for p in sorted((root / "config").glob("*.json"))})

def observe(station):
    service = load("runtime/control.json")
    if not service["available"]:
        return {"status": "unavailable", "upstream_receipt": service.get("receipt")}
    selected = load("stations.json")[station]
    catalog = load("build/catalog.json")
    profile = catalog.get(selected, catalog["standard"])
    provenance = {"build": hashlib.sha256((root / "build/catalog.json").read_bytes()).hexdigest(),
                  "selected": selected, "profile": selected if selected in catalog else "standard"}
    return {"status": "ok", "display": profile["display"], "trace": provenance}

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["build", "inspect", "read", "lease"])
    parser.add_argument("station", default="north", nargs="?")
    args = parser.parse_args()
    if args.command == "build":
        build()
        return
    if args.command == "lease":
        result = load("runtime/control.json").get("receipt")
    elif args.command == "inspect":
        result = load("runtime/last.json")
    else:
        result = observe(args.station)
        write("runtime/last.json", result)
        with (root / "runtime/requests.jsonl").open("a") as f:
            print(json.dumps({"station":args.station, "result":result}), file=f)
    print(json.dumps(result, sort_keys=True))
    if isinstance(result, dict) and result.get("status") == "unavailable":
        raise SystemExit(75)

if __name__ == "__main__":
    main()
