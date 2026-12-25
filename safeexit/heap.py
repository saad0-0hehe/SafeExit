"""Array-based binary min-heap (the priority queue used by Dijkstra and A*).

Implemented from scratch for the DAA project instead of using ``heapq`` so the
sift-up / sift-down logic can be analysed and tested.

push / pop are O(log n); peek is O(1).
"""
from __future__ import annotations


class MinHeap:
    def __init__(self):
        self._a: list[tuple] = []
        self._count = 0  # unique tiebreaker -> items themselves are never compared

    def __len__(self) -> int:
        return len(self._a)

    def __bool__(self) -> bool:
        return bool(self._a)

    def push(self, priority: float, item) -> None:
        self._a.append((priority, self._count, item))
        self._count += 1
        self._sift_up(len(self._a) - 1)

    def peek(self):
        if not self._a:
            raise IndexError("peek from empty heap")
        return self._a[0][0], self._a[0][2]

    def pop(self):
        a = self._a
        if not a:
            raise IndexError("pop from empty heap")
        top = a[0]
        last = a.pop()
        if a:
            a[0] = last
            self._sift_down(0)
        return top[0], top[2]

    def _sift_up(self, i: int) -> None:
        a = self._a
        entry = a[i]
        while i > 0:
            parent = (i - 1) // 2
            if a[parent] <= entry:
                break
            a[i] = a[parent]
            i = parent
        a[i] = entry

    def _sift_down(self, i: int) -> None:
        a = self._a
        n = len(a)
        entry = a[i]
        while True:
            left = 2 * i + 1
            if left >= n:
                break
            right = left + 1
            child = right if right < n and a[right] < a[left] else left
            if not (a[child] < entry):
                break
            a[i] = a[child]
            i = child
        a[i] = entry
