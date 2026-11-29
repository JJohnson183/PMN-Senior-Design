import hashlib

partSeparator = "\x1f"  # Goes between parts so ["ab", "c"] and ["a", "bc"] differ (a character no site text has)
fingerprintLength = 16  # How long the fingerprint is, long enough to avoid duplicates

#============================ Fingerprint ==============================#

# Turn a list of values into a short code that changes whenever any value changes
# ["Civil Rights Board", "2026-12-02T17:00:00Z"] -> "b9ca1f5903c5d9c3"
def fingerprint(parts: list[str | None]) -> str:
    # 1) Join the parts, with a missing one as empty text so the others keep their places
    texts = []
    for part in parts:
        texts.append(part or "") # empty string if the part is None
    joined = partSeparator.join(texts)

    # 2) Hash the joined text and keep the start of the hash
    digest = hashlib.sha256(joined.encode("utf-8")).hexdigest()
    return digest[:fingerprintLength]
