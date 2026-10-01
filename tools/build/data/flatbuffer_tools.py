"""Small, schema-conscious helpers for preserving the original FlatBuffer graph."""
import struct
import flatbuffers


class Data:
    def __init__(self, raw):
        self.raw = raw
        self.root = self.u32(0)

    def u32(self, at):
        return struct.unpack_from('<I', self.raw, at)[0]

    def fields(self, table):
        vt = table - struct.unpack_from('<i', self.raw, table)[0]
        size = struct.unpack_from('<H', self.raw, vt)[0]
        return {i: table + off for i in range((size - 4) // 2)
                if (off := struct.unpack_from('<H', self.raw, vt + 4 + 2*i)[0])}

    def number(self, table, field, default=0, byte=False):
        at = self.fields(table).get(field)
        return default if at is None else self.raw[at] if byte else self.u32(at)

    def target(self, table, field):
        at = self.fields(table).get(field)
        return at + self.u32(at) if at is not None else None

    def vector(self, table, field):
        at = self.target(table, field)
        if at is None:
            return []
        return [p + self.u32(p) for p in range(at+4, at+4+self.u32(at)*4, 4)]

    def scalars(self, table, pointers=()):
        """Fields in the patched schemas are <=32 bits. Preserve each raw value.

        Infer byte fields from packed layout; trailing padding is harmless.
        Pointer fields MUST be supplied explicitly, never guessed from values.
        """
        fields = self.fields(table)
        vt = table - struct.unpack_from('<i', self.raw, table)[0]
        end = table + struct.unpack_from('<H', self.raw, vt+2)[0]
        positions = sorted(fields.values()) + [end]
        out = {}
        for key, at in fields.items():
            if key in pointers:
                continue
            size = positions[positions.index(at)+1] - at
            out[key] = (self.raw[at], 1) if size < 4 else (self.u32(at), 4)
        return out


class Editor:
    def __init__(self, data):
        self.data = data
        self.builder = flatbuffers.Builder(len(data.raw)+1024)
        # Embed the pristine graph as an opaque, aligned tail. All its relative
        # offsets remain valid. New nodes may safely refer to any old node.
        self.builder.head = len(self.builder.Bytes)-len(data.raw)
        self.builder.Bytes[self.builder.head:] = data.raw
        self.builder.minalign = 4
        self.original_size = len(data.raw)

    def old(self, at):
        return self.original_size-at

    def vector(self, nodes):
        b = self.builder
        b.StartVector(4, len(nodes), 4)
        for node in reversed(nodes):
            b.PrependUOffsetTRelative(node)
        return b.EndVector()

    def blob(self, raw):
        # Encrypted strings in this game are FlatBuffer strings of binary data.
        return self.builder.CreateString(raw)

    def table(self, values, refs=None, field_count=None):
        refs = refs or {}
        b = self.builder
        b.StartObject(field_count or max([*values, *refs], default=-1)+1)
        for k, (v, size) in values.items():
            if size == 1:
                b.PrependUint8Slot(k, v, 0)
            else:
                b.PrependUint32Slot(k, v, 0)
        for k, offset in refs.items():
            b.PrependUOffsetTRelativeSlot(k, offset, 0)
        return b.EndObject()

    def clone(self, at, pointer_fields=(), changes=None, refs=None, remove=()):
        values = self.data.scalars(at, pointer_fields)
        old_refs = {k: self.old(p) for k in pointer_fields
                    if (p := self.data.target(at, k)) is not None}
        values.update(changes or {})
        old_refs.update(refs or {})
        for k in remove:
            values.pop(k, None)
            old_refs.pop(k, None)
        return self.table(values, old_refs)

    def finish(self, root):
        self.builder.Finish(root)
        return bytes(self.builder.Output())
