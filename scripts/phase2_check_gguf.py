#!/usr/bin/env python3
"""List tensor names and key metadata from a GGUF file header (read-only)."""
import struct
import sys

TYPES = {}
GGUF_MAGIC = b"GGUF"


def read_string(f):
    (n,) = struct.unpack("<Q", f.read(8))
    return f.read(n).decode("utf-8", errors="replace")


def skip_value(f, vtype):
    if vtype in (0, 1):  # uint8, int8
        f.read(1)
    elif vtype in (2, 3):  # uint16, int16
        f.read(2)
    elif vtype in (4, 5):  # uint32, int32
        f.read(4)
    elif vtype in (6,):  # float32
        f.read(4)
    elif vtype in (7,):  # bool
        f.read(1)
    elif vtype in (8,):  # string
        read_string(f)
    elif vtype in (9,):  # array
        (atype,) = struct.unpack("<I", f.read(4))
        (count,) = struct.unpack("<Q", f.read(8))
        for _ in range(count):
            skip_value(f, atype)
    elif vtype in (10, 11, 12):  # uint64, int64, float64
        f.read(8)
    else:
        raise ValueError(f"unknown gguf value type {vtype}")


def main(path):
    with open(path, "rb") as f:
        magic = f.read(4)
        if magic != GGUF_MAGIC:
            raise SystemExit(f"not a gguf: {magic!r}")
        (version,) = struct.unpack("<I", f.read(4))
        (tensor_count,) = struct.unpack("<Q", f.read(8))
        (kv_count,) = struct.unpack("<Q", f.read(8))
        print(f"version={version} tensors={tensor_count} kv={kv_count}")
        meta = {}
        for _ in range(kv_count):
            key = read_string(f)
            (vtype,) = struct.unpack("<I", f.read(4))
            if vtype == 8:
                (n,) = struct.unpack("<Q", f.read(8))
                val = f.read(n).decode("utf-8", errors="replace")
            elif vtype == 9:
                (atype,) = struct.unpack("<I", f.read(4))
                (count,) = struct.unpack("<Q", f.read(8))
                # skip array but keep count for display of short lists is not needed
                for _ in range(count):
                    skip_value(f, atype)
                val = f"<array type={atype} count={count}>"
            elif vtype in (4, 5, 6, 7, 10, 11, 12, 0, 1, 2, 3):
                if vtype == 0:
                    val = struct.unpack("<B", f.read(1))[0]
                elif vtype == 1:
                    val = struct.unpack("<b", f.read(1))[0]
                elif vtype == 2:
                    val = struct.unpack("<H", f.read(2))[0]
                elif vtype == 3:
                    val = struct.unpack("<h", f.read(2))[0]
                elif vtype == 4:
                    val = struct.unpack("<I", f.read(4))[0]
                elif vtype == 5:
                    val = struct.unpack("<i", f.read(4))[0]
                elif vtype == 6:
                    val = struct.unpack("<f", f.read(4))[0]
                elif vtype == 7:
                    val = bool(struct.unpack("<B", f.read(1))[0])
                elif vtype == 10:
                    val = struct.unpack("<Q", f.read(8))[0]
                elif vtype == 11:
                    val = struct.unpack("<q", f.read(8))[0]
                elif vtype == 12:
                    val = struct.unpack("<d", f.read(8))[0]
            meta[key] = val
        for k in sorted(meta):
            if any(s in k.lower() for s in ("pre", "arch", "name", "context_length", "block_count", "mrope", "nextn")):
                print(f"meta {k} = {meta[k]}")
        mtp = []
        for _ in range(tensor_count):
            name = read_string(f)
            (n_dims,) = struct.unpack("<I", f.read(4))
            dims = struct.unpack(f"<{n_dims}Q", f.read(8 * n_dims))
            (ttype,) = struct.unpack("<I", f.read(4))
            f.read(8)  # offset
            if any(s in name.lower() for s in ("mtp", "nextn", "blk.32")):
                mtp.append((name, dims, ttype))
        print(f"mtp_tensor_count={len(mtp)}")
        for name, dims, ttype in mtp[:20]:
            print(f"  mtp: {name} dims={dims} type={ttype}")


if __name__ == "__main__":
    main(sys.argv[1])
