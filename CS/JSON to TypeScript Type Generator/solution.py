# Input : line 1 = T; then per case: line A = root name, line B = compact JSON.
# Output: per-case blocks joined by a line `---`, ending with one '\n'.

import json
import sys


class FieldInfo:
    def __init__(self, key):
        self.key = key
        self.present = 0
        self.primitives = set()
        self.object_node = None
        self.array_seen = False
        self.array_primitives = set()
        self.array_object_node = None


class InterfaceNode:
    def __init__(self, base_name):
        self.base_name = base_name
        self.name = None
        self.count = 0
        self.fields = {}


def iface_base_from_key(key):
    return key[0].upper() + key[1:]


def primitive_type(value):
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "boolean"
    if isinstance(value, (int, float)):
        return "number"
    if isinstance(value, str):
        return "string"
    return None


def merge_object(node, obj):
    node.count += 1
    for key, value in obj.items():
        field = node.fields.get(key)
        if field is None:
            field = FieldInfo(key)
            node.fields[key] = field
        field.present += 1
        merge_value(field, value)


def merge_value(field, value):
    typ = primitive_type(value)
    if typ is not None:
        field.primitives.add(typ)
    elif isinstance(value, list):
        field.array_seen = True
        for item in value:
            item_typ = primitive_type(item)
            if item_typ is not None:
                field.array_primitives.add(item_typ)
            elif isinstance(item, dict):
                if field.array_object_node is None:
                    field.array_object_node = InterfaceNode(iface_base_from_key(field.key))
                merge_object(field.array_object_node, item)
    elif isinstance(value, dict):
        if field.object_node is None:
            field.object_node = InterfaceNode(iface_base_from_key(field.key))
        merge_object(field.object_node, value)


def assign_names(root, root_name):
    root.name = root_name
    used = {root_name}

    def choose(base):
        if base not in used:
            used.add(base)
            return base
        suffix = 2
        while f"{base}{suffix}" in used:
            suffix += 1
        name = f"{base}{suffix}"
        used.add(name)
        return name

    def visit(node):
        for key in sorted(node.fields):
            field = node.fields[key]
            child = field.object_node or field.array_object_node
            if child is not None:
                child.name = choose(child.base_name)
                visit(child)

    visit(root)


def collect_nodes(root):
    nodes = []

    def walk(node):
        nodes.append(node)
        for key in sorted(node.fields):
            field = node.fields[key]
            child = field.object_node or field.array_object_node
            if child is not None:
                walk(child)

    walk(root)
    return nodes


def array_type(field):
    parts = set(field.array_primitives)
    if field.array_object_node is not None:
        parts.add(field.array_object_node.name)
    if not parts:
        return "unknown[]"
    ordered = sorted(parts)
    if len(ordered) == 1:
        return ordered[0] + "[]"
    return "(" + " | ".join(ordered) + ")[]"


def field_type(field):
    parts = set(field.primitives)
    if field.object_node is not None:
        parts.add(field.object_node.name)
    if field.array_seen:
        parts.add(array_type(field))
    return " | ".join(sorted(parts))


def emit_interface(node):
    if not node.fields:
        return f"export interface {node.name} {{}}"

    lines = [f"export interface {node.name} {{"]
    for key in sorted(node.fields):
        field = node.fields[key]
        opt = "?" if field.present < node.count else ""
        lines.append(f"  {key}{opt}: {field_type(field)};")
    lines.append("}")
    return "\n".join(lines)


def solve(root_name, json_text):
    data = json.loads(json_text)
    root = InterfaceNode(root_name)
    for obj in data:
        merge_object(root, obj)

    assign_names(root, root_name)
    nodes = sorted(collect_nodes(root), key=lambda n: n.name)
    return "\n\n".join(emit_interface(node) for node in nodes)


def main():
    lines = sys.stdin.read().split("\n")
    t = int(lines[0])

    blocks = []
    for i in range(t):
        root_name = lines[1 + 2 * i]
        json_text = lines[2 + 2 * i]
        blocks.append(solve(root_name, json_text))

    sys.stdout.write("\n---\n".join(blocks) + "\n")


if __name__ == "__main__":
    main()
