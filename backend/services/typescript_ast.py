from tree_sitter import Language, Parser
import tree_sitter_typescript as ts


MAX_SOURCE_SIZE = 1024 * 1024



def _node_text(node) -> str:
    return node.text.decode("utf-8")


def _extract_properties(container) -> list[dict]:
    properties = []

    for node in container.named_children:
        if node.type != "property_signature":
            continue

        name_node = node.child_by_field_name("name")
        type_node = node.child_by_field_name("type")

        if name_node is None:
            continue

        type_text = (
            _node_text(type_node).lstrip(":").strip()
            if type_node is not None
            else "unknown"
        )

        object_node = None
        if type_node is not None:
            object_node = next(
                (
                    child
                    for child in type_node.named_children
                    if child.type == "object_type"
                ),
                None,
            )

        properties.append(
            {
                "name": _node_text(name_node),
                "type": type_text,
                "optional": any(
                    child.type == "?" for child in node.children
                ),
                "readonly": any(
                    child.type == "readonly" for child in node.children
                ),
                "is_object": object_node is not None,
                "properties": (
                    _extract_properties(object_node)
                    if object_node is not None
                    else []
                ),
            }
        )

    return properties


def _extract_declarations(root) -> list[dict]:
    declarations = []

    for node in root.named_children:
        if node.type == "interface_declaration":
            name_node = node.child_by_field_name("name")
            body = node.child_by_field_name("body")

            if name_node is None or body is None:
                continue

            declarations.append(
                {
                    "name": _node_text(name_node),
                    "kind": "interface",
                    "properties": _extract_properties(body),
                }
            )

        elif node.type == "type_alias_declaration":
            name_node = node.child_by_field_name("name")
            value_node = node.child_by_field_name("value")

            if name_node is None or value_node is None:
                continue

            properties = (
                _extract_properties(value_node)
                if value_node.type == "object_type"
                else []
            )

            declarations.append(
                {
                    "name": _node_text(name_node),
                    "kind": "type",
                    "value_type": _node_text(value_node),
                    "properties": properties,
                }
            )

    return declarations


def _collect_syntax_errors(node) -> list[dict]:
    errors = []

    if node.type == "ERROR" or node.is_missing:
        errors.append(
            {
                "message": (
                    "Missing syntax element."
                    if node.is_missing
                    else "Invalid TypeScript syntax."
                ),
                "line": node.start_point.row + 1,
                "column": node.start_point.column + 1,
                "text": _node_text(node)[:120],
            }
        )

    for child in node.children:
        errors.extend(_collect_syntax_errors(child))

    return errors


def analyze_typescript(content: str) -> dict:
    if not isinstance(content, str):
        return {
            "valid": False,
            "errors": [{"message": "Source must be text."}],
            "declarations": [],
        }

    source = content.encode("utf-8")

    if len(source) > MAX_SOURCE_SIZE:
        return {
            "valid": False,
            "errors": [
                {
                    "message": "TypeScript source exceeds the 1 MB limit."
                }
            ],
            "declarations": [],
        }

    parser = Parser(Language(ts.language_typescript()))
    tree = parser.parse(source)
    errors = _collect_syntax_errors(tree.root_node)

    return {
        "valid": not tree.root_node.has_error,
        "errors": errors,
        "declarations": _extract_declarations(tree.root_node),
    }



def compare_typescript(
    old_source: str,
    new_source: str,
    direction: str = "request",
) -> dict:
    """Compare TypeScript API contracts recursively."""
    if direction not in {"request", "response"}:
        raise ValueError("direction must be 'request' or 'response'")

    old_result = analyze_typescript(old_source)
    new_result = analyze_typescript(new_source)

    if not old_result["valid"] or not new_result["valid"]:
        return {
            "valid": False,
            "breaking": False,
            "direction": direction,
            "errors": {
                "old": old_result["errors"],
                "new": new_result["errors"],
            },
            "breaking_changes": [],
            "summary": {"total_breaking_changes": 0},
        }

    changes = []
    old_declarations = {
        item["name"]: item for item in old_result["declarations"]
    }
    new_declarations = {
        item["name"]: item for item in new_result["declarations"]
    }

    def add_change(change: dict, breaking: bool = True) -> None:
        if breaking:
            changes.append(change)

    def is_object_type(prop: dict) -> bool:
        return prop.get("is_object", False)

    def compare_properties(
        old_properties: list[dict],
        new_properties: list[dict],
        declaration: str,
        parent_path: str = "",
    ) -> None:
        old_map = {prop["name"]: prop for prop in old_properties}
        new_map = {prop["name"]: prop for prop in new_properties}

        for prop_name, old_prop in old_map.items():
            property_path = (
                f"{parent_path}.{prop_name}" if parent_path
                else f"{declaration}.{prop_name}"
            )
            new_prop = new_map.get(prop_name)

            if new_prop is None:
                add_change({
                    "kind": "property_removed",
                    "declaration": declaration,
                    "property": property_path,
                    "message": f"Property '{property_path}' was removed.",
                })
                continue

            old_is_object = is_object_type(old_prop)
            new_is_object = is_object_type(new_prop)

            if old_is_object != new_is_object:
                add_change({
                    "kind": "property_type_changed",
                    "declaration": declaration,
                    "property": property_path,
                    "old_type": old_prop["type"],
                    "new_type": new_prop["type"],
                    "message": f"Property '{property_path}' changed type.",
                })
            elif not old_is_object and old_prop["type"] != new_prop["type"]:
                add_change({
                    "kind": "property_type_changed",
                    "declaration": declaration,
                    "property": property_path,
                    "old_type": old_prop["type"],
                    "new_type": new_prop["type"],
                    "message": f"Property '{property_path}' changed type.",
                })

            if old_prop["optional"] != new_prop["optional"]:
                became_required = (
                    old_prop["optional"] and not new_prop["optional"]
                )
                kind = (
                    "property_became_required"
                    if became_required
                    else "property_became_optional"
                )
                breaking = (
                    (direction == "request" and became_required)
                    or (direction == "response" and not became_required)
                )
                add_change({
                    "kind": kind,
                    "declaration": declaration,
                    "property": property_path,
                    "old_optional": old_prop["optional"],
                    "new_optional": new_prop["optional"],
                    "message": (
                        f"Property '{property_path}' "
                        f"{'became required' if became_required else 'became optional'}."
                    ),
                }, breaking)

            if not old_prop["readonly"] and new_prop["readonly"]:
                add_change({
                    "kind": "property_became_readonly",
                    "declaration": declaration,
                    "property": property_path,
                    "message": f"Property '{property_path}' became readonly.",
                })

            if old_is_object and new_is_object:
                compare_properties(
                    old_prop["properties"],
                    new_prop["properties"],
                    declaration,
                    property_path,
                )

        for prop_name, new_prop in new_map.items():
            if prop_name not in old_map and not new_prop["optional"]:
                property_path = (
                    f"{parent_path}.{prop_name}" if parent_path
                    else f"{declaration}.{prop_name}"
                )
                add_change({
                    "kind": "required_property_added",
                    "declaration": declaration,
                    "property": property_path,
                    "message": (
                        f"Required property '{property_path}' was added."
                    ),
                })

    for name, old_decl in old_declarations.items():
        new_decl = new_declarations.get(name)

        if new_decl is None:
            add_change({
                "kind": "declaration_removed",
                "declaration": name,
                "message": f"Declaration '{name}' was removed.",
            })
            continue

        if old_decl["kind"] != new_decl["kind"]:
            add_change({
                "kind": "declaration_kind_changed",
                "declaration": name,
                "message": (
                    f"Declaration '{name}' changed from "
                    f"{old_decl['kind']} to {new_decl['kind']}."
                ),
            })
            continue

        if old_decl["kind"] == "type" and not old_decl["properties"]:
            if old_decl.get("value_type") != new_decl.get("value_type"):
                add_change({
                    "kind": "type_alias_changed",
                    "declaration": name,
                    "old_type": old_decl.get("value_type"),
                    "new_type": new_decl.get("value_type"),
                    "message": (
                        f"Type alias '{name}' changed its underlying type."
                    ),
                })
            continue

        compare_properties(
            old_decl["properties"],
            new_decl["properties"],
            name,
        )

    return {
        "valid": True,
        "breaking": bool(changes),
        "direction": direction,
        "breaking_changes": changes,
        "summary": {"total_breaking_changes": len(changes)},
    }
