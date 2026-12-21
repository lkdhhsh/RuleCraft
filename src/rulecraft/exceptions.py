"""Domain exceptions exposed by RuleCraft."""


class RuleCraftError(Exception):
    """Base exception for expected RuleCraft failures."""


class ConfigLoadError(RuleCraftError):
    """Raised when the project configuration cannot be loaded or validated."""


class AssetLoadError(RuleCraftError):
    """Raised when a rule or skill asset cannot be loaded or validated."""


class ManifestError(RuleCraftError):
    """Raised when the local sync manifest cannot be read or written."""


class SyncError(RuleCraftError):
    """Raised when a planned filesystem operation cannot be completed."""
