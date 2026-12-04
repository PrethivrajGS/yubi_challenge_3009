def decide(findings, issues):
    """A confirmed rule violation always takes precedence over uncertainty."""
    if any(finding["source"] == "rule" for finding in findings):
        return "UNSAFE"
    if findings or issues:
        return "REVIEW"
    return "SAFE"
