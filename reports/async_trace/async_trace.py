"""Isolated trace sink. A writer thread owns both files; FIFO drain precedes close."""
import bisect
import copy
import json
import os
import queue
import threading
import time
from contextlib import contextmanager


def enabled():
    return os.environ.get('MEDIFLOW_ASYNC_TRACE') == '1'


class Writer:
    def __init__(self, file, spans):
        self.file = file
        self.spans = spans
        self.pending = queue.SimpleQueue()
        self.count = self.written = 0
        self.error = None
        self.thread = threading.Thread(target=self.consume, name='packet-log-writer')
        self.thread.start()

    def emit(self, row):
        start = time.monotonic_ns()
        # Wire records contain only scalars and are never edited by the receiver.
        snapshot = row.copy() if row.get('event') in ('wire_tx','wire_rx') else copy.deepcopy(row)
        self.pending.put((snapshot, None))
        self.pending.put((None,(start,time.monotonic_ns(),row.get('event'))))
        self.count += 1

    def consume(self):
        try:
            while True:
                item = self.pending.get()
                if item is None:
                    break
                row, span = item
                if span is not None:
                    self.spans.write(json.dumps(span,separators=(',',':'))+'\n')
                else:
                    key = {'wire_tx':'packet_hex','wire_rx':'raw_hex'}.get(row.get('event'))
                    if key is not None and isinstance(row.get(key),bytes):
                        row[key]=row[key].hex()
                    self.file.write(json.dumps(row,ensure_ascii=False,allow_nan=False,separators=(',',':'))+'\n')
                    self.written += 1
        except BaseException as error:
            self.error = error

    def close(self):
        self.pending.put(None)
        self.thread.join()
        if self.error or self.written != self.count:
            raise RuntimeError(f'trace writer incomplete: {self.written}/{self.count}') from self.error
        self.file.flush()
        self.spans.flush()


@contextmanager
def open_trace(path):
    if not enabled():
        with path.open('x',encoding='utf-8',buffering=1) as file:
            yield None, file
        return
    with path.open('x',encoding='utf-8',buffering=262144) as file, path.with_name('enqueue_spans.jsonl').open('x',buffering=262144) as spans:
        writer = Writer(file,spans)
        try:
            yield writer, file
        finally:
            writer.close()


class PendingSampler:
    """Observe TX queue without making the control thread wait for an ioctl."""
    def __init__(self, serial):
        self.serial = serial
        self.stop = threading.Event()
        self.points = []
        self.thread = threading.Thread(target=self.observe,name='tx-pending-observer')
        self.thread.start()

    def observe(self):
        while not self.stop.is_set():
            begin = time.monotonic_ns()
            try:
                value = self.serial.out_waiting if getattr(self.serial,'is_open',False) else None
            except (OSError,ValueError,TypeError):
                value = None
            self.points.append((begin,time.monotonic_ns(),value))
            self.stop.wait(.002)

    def close(self):
        self.stop.set()
        self.thread.join()

    def match(self, records):
        starts = [p[0] for p in self.points]
        ends = [p[1] for p in self.points]
        for i,row in enumerate(records):
            start,end,_,_,*rest=row
            left=bisect.bisect_right(ends,start)-1
            right=bisect.bisect_left(starts,end)
            before=self.points[left] if left>=0 and start-ends[left]<=10000000 else None
            after=self.points[right] if right<len(starts) and starts[right]-end<=10000000 else None
            records[i]=(start,end,before[2] if before else None,after[2] if after else None,*rest,
                        before[0:2] if before else None,after[0:2] if after else None)
