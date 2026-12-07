"""Keeps the test suite independent of the developer's machine.

Runs before any test module is imported (and so before `supportpilot.main` builds its app):
SupportPilot and OpenAI settings from the shell are removed, and the `.env` file is turned off.
Tests that need settings pass them explicitly.
"""

import os

for name in list(os.environ):
    if name.startswith("SUPPORTPILOT_") or name.startswith("OPENAI_"):
        del os.environ[name]
os.environ["SUPPORTPILOT_ENV_FILE"] = ""
