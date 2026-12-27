"""priority_queue.py - a min-heap written from scratch (used by Dijkstra).

The heap is a list where the children of position i sit at 2i+1 and 2i+2.
The smallest priority is always at position 0.
    push  O(log n)     pop  O(log n)     peek  O(1)
"""


class MinHeap:
    def __init__(self):
        self._a = []          # entries are (priority, counter, item)
        self._count = 0       # tie-breaker, so two equal priorities never make Python compare the items

    def __len__(self):
        return len(self._a)

    def is_empty(self):
        return not self._a

    def push(self, priority, item):
        self._a.append((priority, self._count, item))
        self._count += 1
        self._sift_up(len(self._a) - 1)

    def peek(self):
        if not self._a:
            raise IndexError("peek from an empty heap")
        return self._a[0][0], self._a[0][2]

    def pop(self):
        """Removes and returns (priority, item) with the smallest priority."""
        if not self._a:
            raise IndexError("pop from an empty heap")
        top = self._a[0]
        last = self._a.pop()
        if self._a:
            self._a[0] = last
            self._sift_down(0)
        return top[0], top[2]

    # ---- the two heap repairs ----
    def _sift_up(self, i):
        a = self._a
        while i > 0:
            parent = (i - 1) // 2
            if a[i] < a[parent]:
                a[i], a[parent] = a[parent], a[i]
                i = parent
            else:
                break

    def _sift_down(self, i):
        a, n = self._a, len(self._a)
        while True:
            left, right, smallest = 2 * i + 1, 2 * i + 2, i
            if left < n and a[left] < a[smallest]:
                smallest = left
            if right < n and a[right] < a[smallest]:
                smallest = right
            if smallest == i:
                return
            a[i], a[smallest] = a[smallest], a[i]
            i = smallest


# ---------------------------------------------------------------- self test
if __name__ == "__main__":
    import random

    h = MinHeap()
    for p in (5, 3, 8, 1, 9, 2):
        h.push(p, f"item{p}")
    assert h.peek() == (1, "item1")
    assert [h.pop()[0] for _ in range(6)] == [1, 2, 3, 5, 8, 9]
    assert h.is_empty()
    print("small example: OK")

    data = [random.randint(0, 1000) for _ in range(5000)]
    h = MinHeap()
    for x in data:
        h.push(x, x)
    assert [h.pop()[0] for _ in range(len(data))] == sorted(data)
    print("5000 random numbers come out sorted: OK")

    h = MinHeap()
    h.push(1, {"a": 1})
    h.push(1, {"b": 2})                      # equal priorities with items that cannot be compared
    h.pop(), h.pop()
    print("equal priorities: OK")

    try:
        MinHeap().pop()
    except IndexError:
        print("pop from empty heap raises an error: OK")
