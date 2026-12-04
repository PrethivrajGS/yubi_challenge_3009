from concurrent.futures import ThreadPoolExecutor


class BatchProcessor:
    def __init__(self, auditor, repository, workers=4):
        self.auditor = auditor
        self.repository = repository
        self.executor = ThreadPoolExecutor(max_workers=workers) if workers > 1 else None

    def process(self, calls):
        chunks = [calls[start:start + 64] for start in range(0, len(calls), 64)]
        if self.executor and len(chunks) > 1:
            groups = self.executor.map(self.auditor.evaluate, chunks)
        else:
            groups = map(self.auditor.evaluate, chunks)
        return self.repository.save([record for group in groups for record in group])

    def close(self):
        if self.executor:
            self.executor.shutdown()
