"""Çalma sırası: karıştır (shuffle) ve tekrar (kapalı / liste / tek video) mantığı. Arayüzden bağımsız."""
import random


class PlayOrder:
    def __init__(self, shuffle=False, repeat="off"):
        self.shuffle = shuffle
        self.repeat = repeat  # off | all | one
        self._perm = []
        self._next_round = []

    def set_shuffle(self, on):
        self.shuffle = on
        self._perm = []
        self._next_round = []

    def _sequence(self, items, current):
        if not self.shuffle:
            return list(items)
        fresh = not self._perm
        present = set(items)
        self._perm = [x for x in self._perm if x in present]
        known = set(self._perm)
        new = [x for x in items if x not in known]
        random.shuffle(new)
        self._perm += new
        if fresh and current in present:
            self._perm.remove(current)
            self._perm.insert(0, current)
        return self._perm

    def peek(self, items, current, auto=False):
        """Sırayı tüketmeden bir sonraki videoyu göster."""
        if not items:
            return None
        if auto and self.repeat == "one":
            return current
        seq = self._sequence(items, current)
        if current in seq:
            i = seq.index(current)
            if i + 1 < len(seq):
                return seq[i + 1]
            if self.repeat != "all":
                return None
            if not self.shuffle or len(seq) == 1:
                return seq[0]
            if set(self._next_round) != set(seq) or self._next_round[0] == current:
                self._next_round = list(seq)
                random.shuffle(self._next_round)
                if self._next_round[0] == current:
                    self._next_round[0], self._next_round[1] = self._next_round[1], current
            return self._next_round[0]
        return seq[0]

    def next(self, items, current, auto=False):
        nxt = self.peek(items, current, auto)
        if nxt is None:
            return None
        if self.shuffle and nxt != current and current == self._perm[-1]:
            self._perm, self._next_round = self._next_round, []
        return nxt

    def prev(self, items, current):
        if not items:
            return None
        if self.shuffle:
            return None
        if current in items:
            i = items.index(current)
            if i > 0:
                return items[i - 1]
            return items[-1] if self.repeat == "all" else None
        return items[0]

