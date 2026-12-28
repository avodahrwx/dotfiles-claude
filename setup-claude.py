#!/usr/bin/env python3
"""Sets up Claude Code from a saved list. Run it with --help."""

import sys

if sys.version_info < (3, 12):  # noqa: UP036 - an older Python can still start this file
    sys.exit("setup-claude.py needs Python 3.12 or later.")

from setup_claude.cli import main

sys.exit(main())
