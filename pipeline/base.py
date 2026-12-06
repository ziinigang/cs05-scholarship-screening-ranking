"""Base class for every pipeline stage (inheritance). Subclasses override run()."""
import time


class PipelineStage:
    name = "Stage"

    def __init__(self):
        self.rejected = []
        self.records_in = 0
        self.records_out = 0
        self.status = "pending"
        self.seconds = 0.0

    def run(self, records):
        raise NotImplementedError("Each stage must override run()")

    def reject(self, row, reason):
        self.rejected.append({"stage": self.name, "row": row, "reason": reason})

    def execute(self, records):
        """Run the stage and log records in/out, status and time."""
        self.records_in = len(records)
        start = time.perf_counter()
        try:
            output = self.run(records)
        except Exception:
            self.status = "failed"
            raise
        else:
            self.status = "done"
            self.records_out = len(output)
            return output
        finally:
            self.seconds = round(time.perf_counter() - start, 4)

    def summary(self):
        return {
            "stage": self.name, "status": self.status,
            "records_in": self.records_in, "records_out": self.records_out,
            "rejected": len(self.rejected), "seconds": self.seconds,
        }
