"""Version milestone required before preparing a public release."""
import re

VERSION = re.compile(r"(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\Z")


def required_milestone(version):
    if type(version) is not str or len(version) > 64 or not VERSION.fullmatch(version):
        return None
    major, minor, patch = map(int, version.split("."))
    if minor > 99:
        return None
    if patch >= 99:
        return f"v{major}.{minor}.99"
    if patch == 0 and minor > 0:
        return f"v{major}.{minor - 1}.99"
    if patch == 0 and major > 0:
        return f"v{major - 1}.99.99"
    return None
