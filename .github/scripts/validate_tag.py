#!/usr/bin/env python3
"""Validate a release tag taken from the environment.

The tag is attacker-influenced text (release name, manual workflow input), so
it is only ever read from the ``TAG`` environment variable, checked against a
strict version pattern, and only then published as step outputs. Nothing is
echoed back on failure.
"""

from __future__ import annotations

import os
import re
import sys

TAG_PATTERN = re.compile(r"v?[0-9]+\.[0-9]+\.[0-9]+(?:[.-][0-9A-Za-z.]+)?")


def main() -> int:
    tag = os.environ.get("TAG", "")
    if not TAG_PATTERN.fullmatch(tag):
        print("::error::Release tag must look like v1.2.3 (optionally -rc.1)")
        return 1

    version = tag.removeprefix("v")
    output_path = os.environ.get("GITHUB_OUTPUT")
    if output_path:
        with open(output_path, "a", encoding="utf-8") as output:
            output.write(f"tag={tag}\nversion={version}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
