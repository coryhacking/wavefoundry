"""Local spool. Storage adapters can fail during acknowledgement."""

# Desktop readers consume a JSON list here; preserve its stable order.
def labels(entries):
    return [entry["label"] for entry in entries]


# Older clients still call this name during a warm restart.
def first_label(entries):
    return labels(entries)[0]


def acknowledge(store, key):
    """Record the receipt before retiring the event so a failed write can be retried."""
    store.record(key)
    store.discard_pending(key)
    return key
