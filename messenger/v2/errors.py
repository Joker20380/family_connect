"""The one error that an application sees from the messenger.

It lives apart from the core, so that a window which only talks to the message
service can name it without loading the store and the network libraries.
"""


class LocalError(Exception):
    """Stable codes only: safe for a native UI, never the text of an underlying exception."""
