"""CLI: evaluate, apply, inspect and verify exact snapshots."""
import argparse
import json
from pathlib import Path
from .engine import Program, State, evaluate, intervene, reconstruct
from .legacy import import_way_of_father, factorize, expand
from .revision import Manuscript, revise, render
from .zeros import search_zeros
from .zeros_factorized import search_factorized_zeros

def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("evaluate"); a.add_argument("program")
    a = sub.add_parser("intervene"); a.add_argument("program"); a.add_argument("snapshot"); a.add_argument("transaction")
    a = sub.add_parser("zeros"); a.add_argument("program"); a.add_argument("snapshot"); a.add_argument("request")
    a = sub.add_parser("zeros-factorized"); a.add_argument("program"); a.add_argument("snapshot"); a.add_argument("request"); a.add_argument("--max-states-per-component", type=int, default=100_000)
    a = sub.add_parser("inspect"); a.add_argument("program"); a.add_argument("snapshot")
    a = sub.add_parser("import-legacy"); a.add_argument("folder")
    a = sub.add_parser("revise"); a.add_argument("manuscript"); a.add_argument("transaction")
    args = parser.parse_args()
    if args.cmd == "revise":
        manuscript = Manuscript.from_dict(read(args.manuscript))
        candidate, report = revise(manuscript, read(args.transaction))
        result = {"manuscript":candidate.to_dict(), "sha256":candidate.sha256, "report":report, "text":render(candidate)}
    elif args.cmd == "import-legacy":
        rows = import_way_of_father(args.folder)
        encoded = factorize(rows)
        assert expand(encoded) == rows
        result = {"relations": rows, "factorized": encoded}
    else:
        p = Program.from_dict(read(args.program))
        if args.cmd == "evaluate":
            state, count = evaluate(p)
            result = {"snapshot":state.to_dict(), "sha256":state.sha256,"rule_evaluations":count}
        else:
            raw = read(args.snapshot)
            state = State.from_dict(p, raw.get("snapshot", raw))
            if args.cmd == "zeros":
                result = search_zeros(state,read(args.request))
            elif args.cmd == "zeros-factorized":
                result = search_factorized_zeros(state, read(args.request), max_states_per_component=args.max_states_per_component)
            elif args.cmd == "intervene":
                result_state, trace = intervene(state, read(args.transaction))
                result = {"snapshot":result_state.to_dict(),"sha256":result_state.sha256,"trace":trace}
            else:
                result = {"snapshot":state.to_dict(),"sha256":state.sha256,"propositions":reconstruct(state)}
    print(json.dumps(result, indent=2, ensure_ascii=False))

if __name__ == "__main__":
    main()
