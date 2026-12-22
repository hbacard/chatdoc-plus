"""ChatDoc+: chat with your documents on your own machine."""

import os

__version__ = "2.0.0"

# ChatDoc+ contacts nobody except the servers you configure, not even to check for updates.
os.environ.setdefault("PYDANTIC_AI_NO_VERSION_CHECK", "1")
os.environ.setdefault("PYDANTIC_AI_NO_BANNER", "1")
