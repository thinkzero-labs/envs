"""Sales report. Six steps, each writes one file. See SPEC.md."""
import sys


def step1(src, work, out):
    raise NotImplementedError


def step2(src, work, out):
    raise NotImplementedError


def step3(src, work, out):
    raise NotImplementedError


def step4(src, work, out):
    raise NotImplementedError


def step5(src, work, out):
    raise NotImplementedError


def step6(src, work, out):
    raise NotImplementedError


STEPS = [step1, step2, step3, step4, step5, step6]


def run(src="data/sales.csv", out_dir="out", work_dir="work", only=None):
    for n, step in enumerate(STEPS, 1):
        if only in (None, n):
            step(src, work_dir, out_dir)


if __name__ == "__main__":
    run(only=int(sys.argv[1]) if len(sys.argv) > 1 else None)
