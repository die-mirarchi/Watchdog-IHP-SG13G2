# SPDX-License-Identifier: GPL-3.0-or-later
# Changed for the Watchdog-IHP-SG13G2 repository, 2026-12-31: the nearest ends of an unwired resistor.
"""Which way round each MOS is connected.

The source and the drain of a MOS are the same to the official LVS. Both ends of
an unwired device can take either of its two nets. What is wired at one of them
decides the device, and the other end takes the rest.

Nothing here is stored. Every extraction decides again from the metal alone, so an
erased wire, Undo and a reopened file all give the same answer, and the order in
which something was drawn does not count.

An unwired MOS is shown as in the schematic. An unwired resistor is shown the way
round that gives the shortest guide lines, so a row of pieces in series is joined
from one to the next at the same side. It can still take either way.
"""
from collections import defaultdict


def unit(label):
    """The device of a terminal label: X1/M1[0].S[1] gives X1/M1[0]."""
    return label.rpartition(".")[0]


def turn(anchor):
    """The same terminal if its device is the other way round. It is then the other pin of the schematic."""
    name, _, pin = anchor.label.rpartition(".")
    return anchor._replace(net=anchor.other, other=anchor.net, label=f"{name}.{other_pin(pin)}")


def other_pin(pin):
    return {"S": "D", "D": "S", "P": "M", "M": "P"}.get(pin[:1], pin[:1]) + pin[1:]


class Swap:
    """The devices of one extraction, and what they are connected to.

    keys has the connected metal of each anchor, None without any. points has the places of
    the anchors, if these are not their own.
    """

    def __init__(self, anchors, keys, points=None):
        self.fixed, self.units, self.at = {}, {}, defaultdict(list)
        self.resistors = {unit(a.label) for a in anchors if a.other and a.label.rpartition(".")[2][:1] in ("P", "M")}
        self.spots = defaultdict(list)  # Net -> (device, whether it is the net of the other way round, place)
        if self.resistors:
            for a, p in zip(anchors, points or (a.point for a in anchors)):
                name = unit(a.label) if a.other else None
                self.spots[a.net].append((name, False, p))
                if a.other:
                    self.spots[a.other].append((name, True, p))
        for a, key in zip(anchors, keys):
            if not a.other:
                if key is not None:
                    self.fixed.setdefault(key, set()).add(a.net)
            elif key is not None:
                name = unit(a.label)
                self.units.setdefault(name, []).append((key, a.net, a.other))
                self.at[key].append(name)

    def settle(self, joined=(), net=None):
        """(devices that are turned, metal that can still take another net).

        joined is metal to regard as one piece, with this net if there is one.
        The second result has {key: (group, net, other net)}. Everything in one
        group changes together.

        Each round looks at all devices beside new facts before it adds what
        they say, so the result does not depend on any order.
        """
        units, at, facts = self.units, self.at, dict(self.fixed)
        first = min(joined) if joined else None
        if joined:
            known = set().union(*(facts.pop(key, ()) for key in joined), (net,) if net else ())
            if known:
                facts[first] = known
            here = sorted((name for key in joined for name in at.get(key, ())), key=list(units).index)
            units, at = dict(units), {**at, first: here}
            for name in here:
                units[name] = [(first if key in joined else key, *nets) for key, *nets in units[name]]
            for key in joined:
                if key != first:
                    at.pop(key, None)
        for key, names in at.items():
            if key not in facts and len(names) > 1:
                # Two devices in series share one net, whatever else they are connected to.
                common = set.intersection(*({a, b} for name in names for k, a, b in units[name] if k == key))
                if len(common) == 1:
                    facts[key] = common
        way, fresh = {}, list(facts)
        while fresh:
            decided = {}
            for name in {name for key in fresh for name in at.get(key, ()) if name not in way}:
                wrong = [0, 0]
                for key, *nets in units[name]:
                    if key in facts:
                        for i in range(2):
                            wrong[i] += nets[i] not in facts[key]
                if wrong[0] != wrong[1]:
                    decided[name] = wrong[1] < wrong[0]
            way.update(decided)
            grown = {}
            for name, turned in decided.items():
                for key, *nets in units[name]:
                    if key not in facts:
                        grown.setdefault(key, set()).add(nets[turned])
            facts.update(grown)
            fresh = list(grown)
        return self._groups(units, at, facts, way, self._nearest(units, at, facts, way))

    def _nearest(self, units, at, facts, way):
        """{resistor without any wire: whether it is turned} with the shortest way to what it belongs to.

        Resistors in series form a row, and the best choice for the whole row is found from one end to the other.
        """
        free = [name for name in units if name in self.resistors and name not in way
                and all(key not in facts and len(at[key]) == 1 for key, *_ in units[name])]
        if not free:
            return {}
        chosen, ends, rest, users = set(free), {}, {}, defaultdict(list)
        for name in free:
            nets = units[name][0][1:]
            ends[name] = {net: ([], []) for net in nets}
            for net in nets:
                users[net].append(name)
        for net in users:
            rest[net] = []
            for name, turned, p in self.spots[net]:
                if name in chosen:
                    ends[name][net][turned].append(p)
                elif turned == way.get(name, False):
                    rest[net].append(p)

        def gap(a, b):
            return min((abs(p.x - q.x) + abs(p.y - q.y) for p in a for q in b), default=0)

        links = {name: [] for name in free}
        for net, names in users.items():
            if len(names) == 2 and not rest[net]:
                for name, beside in (names, names[::-1]):
                    links[name].append((net, beside))
        alone = {name: [sum(gap(spots[turned], rest[net]) for net, spots in ends[name].items()) for turned in (0, 1)]
                 for name in free}
        result = {}
        for start in sorted(free, key=lambda name: len(links[name]) > 1):  # The ends of a row, then closed rings.
            if start in result:
                continue
            # (length, resistors that are turned) for both ways of the last one, and how to get there.
            row, best, back = [start], [(alone[start][t], t) for t in (0, 1)], []
            result[start] = False
            while step := next(((net, beside) for net, beside in links[row[-1]] if beside not in result), None):
                net, name = step
                near = [[gap(ends[row[-1]][net][before], ends[name][net][t]) for before in (0, 1)] for t in (0, 1)]
                ways = [min((best[before][0] + near[t][before] + alone[name][t], best[before][1] + t, before)
                            for before in (0, 1)) for t in (0, 1)]
                best = [way[:2] for way in ways]
                back.append([way[2] for way in ways])
                result[name] = False
                row.append(name)
            turned = min((0, 1), key=lambda t: best[t])
            for name, before in zip(reversed(row), [*reversed(back), None]):
                result[name] = bool(turned)
                turned = before and before[turned]
        return result

    @staticmethod
    def _groups(units, at, facts, way, nearest):
        """The rest are as in the schematic, where the devices that are joined to each other allow it."""
        free, open_ = dict.fromkeys(name for name in units if name not in way), {}
        for group, start in enumerate(free):
            if start in way:
                continue
            way[start], stack, members, nets = nearest.get(start, False), [start], [start], {}
            while stack:
                name = stack.pop()
                for key, net, other in units[name]:
                    if key in facts or key in nets:
                        continue
                    here, there = (other, net) if way[name] else (net, other)
                    nets[key] = here, there
                    for beside in at[key]:
                        if beside not in way:
                            pair = next(rest for k, *rest in units[beside] if k == key)
                            if set(pair) == {here, there}:
                                way[beside] = pair[1] == here
                                stack.append(beside)
                                members.append(beside)
            if start not in nearest and 2 * sum(way[name] for name in members) > len(members):
                way.update((name, not way[name]) for name in members)
                nets = {key: pair[::-1] for key, pair in nets.items()}
            for key, pair in nets.items():
                if all(rest[::-1 if way.get(name) else 1] == [*pair]
                       for name in at[key] for k, *rest in units[name] if k == key):
                    open_[key] = (group, *pair)
        return {name for name, turned in way.items() if turned}, open_
