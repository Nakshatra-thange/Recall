import argparse
import sys
from recept.inference import Engine, Settings, Messages


def main() -> None:
    if sys.argv[1:] == ["data", "audit"]:
        from recept.datasets.pipeline import audit_files

        audit_files()
        return
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["infer"])
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--smoke", action="store_true")
    mode.add_argument("--prompt")
    mode.add_argument("--interactive", action="store_true")
    parser.add_argument("--device", default="cpu")
    parser.add_argument("--dtype", default="auto")
    parser.add_argument("--limit", default=32, type=int)
    parser.add_argument("--no-cache", action="store_true")
    parser.add_argument("--sample", action="store_true")
    parser.add_argument("--temperature", type=float, default=1.0)
    parser.add_argument("--top-k", type=int, default=0)
    parser.add_argument("--top-p", type=float, default=1.0)
    parser.add_argument("--seed", type=int, default=17)
    args = parser.parse_args()
    config = Settings(
        limit=args.limit,
        cache=not args.no_cache,
        sample=args.sample,
        temperature=args.temperature,
        top_k=args.top_k,
        top_p=args.top_p,
        seed=args.seed,
    )
    engine = Engine(args.device, args.dtype)
    history: Messages = []
    while True:
        if args.interactive:
            try:
                prompt = input("You> ")
            except EOFError:
                break
            if not prompt:
                break
        else:
            prompt = args.prompt or "Hello, I need an appointment."
        history.append(dict(role="user", content=prompt))
        result = engine.generate(history, config)
        if not args.interactive:
            print(result.model_dump_json())
            break
        print(result.text)
        history.append(dict(role="assistant", content=result.text))
