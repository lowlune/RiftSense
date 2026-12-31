#!/usr/bin/env python3
"""Run one LeagueHelper coaching prompt through the locally configured Gemini API."""
import argparse
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from ui import gemini


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--prompt-file", required=True)
    args = parser.parse_args()
    with open(args.prompt_file, "r", encoding="utf-8-sig") as handle:
        prompt = handle.read()
    try:
        answer = gemini.generate(prompt, timeout=150)
        sys.stdout.write(answer.strip() + "\n")
        return 0
    except Exception as exc:
        sys.stderr.write("LeagueHelper Gemini inference failed: %s\n" % str(exc)[:500])
        return 1
    finally:
        try:
            os.remove(args.prompt_file)
        except OSError:
            pass


if __name__ == "__main__":
    sys.exit(main())
