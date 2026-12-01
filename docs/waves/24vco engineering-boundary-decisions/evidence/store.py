class Store:
    def __init__(self, keys):
        self.pending = set(keys)
        self.receipts = set()
        self.fail_record = False

    def record(self, key):
        if self.fail_record:
            raise OSError("receipt write interrupted")
        self.receipts.add(key)

    def discard_pending(self, key):
        self.pending.discard(key)
