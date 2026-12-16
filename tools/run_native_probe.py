"""Build and run a trusted local Linux C harness with A-04 checkpoints.

Usage: python3 -B tools/run_native_probe.py sample.rpx plan.json
Plan (paths relative to the plan file):
{"harness":"harness.c","blocks":[{"recipe":"caller.json","output":"caller.c"},
                                {"recipe":"leaf.json","output":"leaf.c"}]}

Only use reviewed inputs. The harness is native code, not sandboxed. The plan
cannot supply a command, binary, compiler options or output directory.
"""
import argparse
from contextlib import contextmanager
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
if __package__ in (None, ""):
    sys.path.insert(0, str(ROOT))
from tools import emit_checkpoint as checkpoint

MAX_BLOCKS = 256
MAX_PLAN = 1024 * 1024


class ProbeError(RuntimeError):
    """Failure with an explicit stage for CLI callers and test harnesses."""


@contextmanager
def stage(name):
    try:
        yield
    except subprocess.CalledProcessError as exc:
        raise ProbeError(f"{name}: process returned {exc.returncode}") from exc
    except subprocess.TimeoutExpired as exc:
        raise ProbeError(f"{name}: timeout after {exc.timeout}s") from exc
    except (OSError, ValueError, RecursionError) as exc:
        raise ProbeError(f"{name}: {exc}") from exc
    print(f"{name}: ok", file=sys.stderr, flush=True)


def read_json(path, limit):
    data = checkpoint.read_limited(path, limit)
    return json.loads(data.decode("utf-8"), object_pairs_hook=checkpoint.unique_object)


def local_input(parent, value):
    if not isinstance(value, str) or not value:
        raise ValueError("expected a local file path")
    path = (parent / value).resolve(strict=True)
    if not path.is_file():
        raise ValueError(f"not a regular input file: {path}")
    return path


def generate(rpx, plan_path, work):
    plan = read_json(plan_path, MAX_PLAN)
    if not isinstance(plan, dict) or set(plan) != {"harness", "blocks"}:
        raise ValueError("plan must contain only harness and blocks")
    blocks = plan["blocks"]
    if not isinstance(blocks, list) or not 1 <= len(blocks) <= MAX_BLOCKS:
        raise ValueError(f"expected 1..{MAX_BLOCKS} blocks")
    harness = local_input(plan_path.parent, plan["harness"])
    if harness.suffix != ".c":
        raise ValueError("expected a local .c harness")

    raw = checkpoint.read_limited(rpx, checkpoint.MAX_RPX)
    outputs = {harness.name}
    names = set()
    specs = []
    sources = []
    for index, block in enumerate(blocks):
        if not isinstance(block, dict) or set(block) != {"recipe", "output"}:
            raise ValueError(f"block {index}: expected recipe and output")
        output = block["output"]
        if not isinstance(output, str) or not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]*\.c", output):
            raise ValueError(f"block {index}: expected a plain .c filename")
        if output in outputs:
            raise ValueError(f"block {index}: duplicate output {output}")
        outputs.add(output)
        try:
            path = local_input(plan_path.parent, block["recipe"])
            spec = read_json(path, checkpoint.MAX_RECIPE)
            checkpoint.validate(spec)
        except (OSError, ValueError, RecursionError) as exc:
            raise ValueError(f"block {index} ({output}): {exc}") from exc
        name = spec["name"]  # validated by A-04
        if name in names:
            raise ValueError(f"block {index}: duplicate function {name}")
        names.add(name)
        specs.append(spec)
        sources.append(work / output)

    # Exhaust every planned block before handing any sources to the compiler.
    generated = checkpoint.emit_batch(raw, specs)
    for index, dest in enumerate(sources):
        try:
            source = next(generated)
        except StopIteration as exc:
            raise ValueError("incomplete checkpoint batch") from exc
        except (OSError, ValueError, RecursionError) as exc:
            raise ValueError(f"batch through block {index} ({dest.name}): {exc}") from exc
        with dest.open("x", encoding="utf-8", newline="\n") as stream:
            stream.write(source)
    return sources, harness


def run_probe(rpx, plan):
    if sys.platform != "linux":
        raise ProbeError("host: Linux required")
    with tempfile.TemporaryDirectory(prefix="native-probe-") as tmp:
        work = Path(tmp).resolve()
        with stage("generation"):
            sources, harness = generate(Path(rpx), Path(plan).resolve(strict=True), work)

        with stage("compilation"):
            exe = work / "native-probe"
            argv = ["cc", "-std=c11", "-O2", "-Wall", "-Wextra", "-I", str(ROOT),
                    *map(str, sources), str(harness), "-o", str(exe)]
            subprocess.run(argv, cwd=work, check=True, timeout=120)
            info = exe.lstat()
            if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or not os.access(exe, os.X_OK):
                raise ValueError("expected a newly linked regular executable")
            with exe.open("rb") as stream:
                if stream.read(4) != b"\x7fELF":
                    raise ValueError("compiler did not produce an ELF image")

        with stage("execution"):
            subprocess.run([str(exe)], cwd=work, check=True, timeout=60)


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("rpx", type=Path)
    parser.add_argument("plan", type=Path)
    args = parser.parse_args()
    try:
        run_probe(args.rpx, args.plan)
    except (ProbeError, OSError) as exc:
        parser.exit(2, f"native probe: {exc}\n")


if __name__ == "__main__":
    main()
