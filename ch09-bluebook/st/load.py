#!/usr/bin/env python3
"""
Lay out a Balloon image in M, for blue.ma and the host in micro.c.

st/bench.image.gz is Balloon's kernel and st/Bench.st, compiled by
Balloon's bootstrap compiler, tools/stc.py, into Balloon's image format
(balloon/vm/image.c: "BLN0", a version, the number of objects, then each
object: format, class, length, pointers, and its body). `make image`
makes it again from a sibling checkout of Balloon.

In M, as in Balloon's object memory (balloon/vm/om.h), an oop is a
SmallInteger (2v + 1) or 2i, entry i of the object table; but here the
table is M itself from address 0: M[i] is the address of object i's
body. Before the body come three words, as in Balloon's heap: the size
in words, header included; the class; the object's own oop. A body is a
word for each pointer field, each 16-bit word and each byte: a method's
bytecodes, one to a word, as in chapter 8.

    python3 st/load.py st/bench.image.gz build/bench.bm
"""
import gzip
import struct
import sys

FMT_POINTERS, FMT_WORDS, FMT_BYTES, FMT_METHOD = 0, 1, 2, 3
SPARE = 60000                   # object table entries for the host to allocate
MEMSIZE = 1 << 20


def read(path):
    data = gzip.open(path).read() if path.endswith(".gz") else open(path, "rb").read()
    assert data[:4] == b"BLN0", "not a Balloon image"
    version, count = struct.unpack_from("<II", data, 4)
    assert version == 1
    p, objects = 12, []
    for _ in range(count):
        fmt, cls, length, pointers = struct.unpack_from("<IIII", data, p)
        p += 16
        if fmt == FMT_POINTERS:
            body = list(struct.unpack_from(f"<{length}I", data, p))
            p += 4 * length
        elif fmt == FMT_WORDS:
            body = list(struct.unpack_from(f"<{length}H", data, p))
            p += (2 * length + 3) & ~3
        elif fmt == FMT_BYTES:
            body = list(data[p:p + length])
            p += (length + 3) & ~3
        else:
            body = list(struct.unpack_from(f"<{pointers}I", data, p))
            p += 4 * pointers
            body += list(data[p:p + length])
            p += (length + 3) & ~3
        objects.append((fmt, cls, body))
    return objects


def main(source, dest):
    objects = read(source)
    count = len(objects)
    table = count + 1 + SPARE           # entries 1 .. count, then free ones
    memory = [0] * table
    for k, (fmt, cls, body) in enumerate(objects):
        oop = 2 * (k + 1)
        memory[k + 1] = len(memory) + 3
        memory += [len(body) + 3, cls, oop] + body
    if len(memory) > MEMSIZE:
        sys.exit("load.py: the image does not fit in M")

    def body(oop):
        return memory[oop >> 1]

    def string(oop):
        b = body(oop)
        return bytes(memory[b:b + memory[b - 3] - 3]).decode("latin-1")

    # Name what the host needs by name: the class Bench, and the selectors
    # of its tests. A class's field 5 is its name, a Symbol.
    # The special objects are the fourth object (oop 8); entry 8 is the
    # class Symbol (balloon/vm/interp.h, SO_CLASS_SYMBOL).
    symbol = objects[3][2][8]
    names = {}
    for k, (fmt, cls, b) in enumerate(objects):
        if fmt == FMT_BYTES and cls == symbol:
            names.setdefault(bytes(b).decode("latin-1"), 2 * (k + 1))
    called_bench = {2 * (k + 1) for k, (fmt, cls, b) in enumerate(objects)
                    if fmt == FMT_BYTES and bytes(b) == b"Bench"}
    bench = next(2 * (k + 1) for k, (fmt, cls, b) in enumerate(objects)
                 if fmt == FMT_POINTERS and len(b) > 5 and b[5] in called_bench
                 and objects[(cls >> 1) - 1][2][5:6] != [b[5]])  # the class, not its metaclass
    with open(dest, "w") as f:
        f.write(f"# {dest}: {source} laid out in M by st/load.py\n")
        f.write(f"ot {count + 1:x} {table:x} {len(memory):x}\n")
        f.write(f"class Bench {bench:x}\n")
        for name, oop in sorted(names.items()):
            if name.startswith("test"):
                f.write(f"sel {name} {oop:x}\n")
        for a in range(0, len(memory), 16):
            words = memory[a:a + 16]
            if any(words):
                f.write(f"@{a:x} " + " ".join(f"{w:x}" for w in words) + "\n")
    print(f"load.py: {count} objects, {len(memory)} words of M")


if __name__ == "__main__":
    main(*sys.argv[1:])
