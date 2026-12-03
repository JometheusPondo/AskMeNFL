"""
Pin gold answers for finished seasons into eval/expected.json.

Run after changing a gold query or rebuilding the data. Review the diff:
a changed pin means either the gold query or the data changed meaning.

    python -m eval.pin
"""
import asyncio
import json

from eval.cases import EXPECTED_PATH, gold_answer, load_cases
from eval.run import make_backend, run_gold


async def main() -> None:
    backend = make_backend()
    pins = {}

    for case in load_cases():
        if case.live or case.match == "error":
            continue

        columns, rows = await run_gold(backend, case)
        pins[case.id] = [list(t) for t in gold_answer(case, columns, rows)]

    with open(EXPECTED_PATH, "w") as handle:
        json.dump(pins, handle, indent=1, sort_keys=True, default=str)
        handle.write("\n")

    print(f"Pinned {len(pins)} cases to {EXPECTED_PATH}")


if __name__ == "__main__":
    asyncio.run(main())
