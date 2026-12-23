import argparse
from pathlib import Path

from .adapter import ControlArenaIaCHonestAdapter


def main() -> None:
    cli = argparse.ArgumentParser(description="Generate both offline ControlArena IaC variants")
    cli.add_argument("--output-dir", type=Path)
    cli.add_argument("--split", choices=["full", "parity"], default="full",
                     help="The proposed parity cohort contains all five objectives for the selected setting")
    cli.add_argument("--setting", choices=["all", "iac", "iac_fast"], default="all")
    cli.add_argument("--limit", type=int)
    cli.add_argument("--overwrite", action="store_true")
    cli.add_argument("--task-ids", nargs="+", help="Native objective IDs, task names or registry IDs")
    try:
        args = cli.parse_args()
        split = vars(args).pop("split")
        dataset = "control-arena-iac-fast-honest" if args.setting == "iac_fast" else "control-arena-iac-honest"
        args.output_dir = args.output_dir or Path("datasets") / (dataset + ("-parity" if split == "parity" else ""))
        paths = ControlArenaIaCHonestAdapter(**vars(args)).run()
    except ValueError as error:
        cli.error(str(error))
    for path in paths:
        print(path)


if __name__ == "__main__":
    main()
