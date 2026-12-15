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



def compare_typescript(old_source: str, new_source: str) -> dict:
    """Compare two TypeScript versions and report breaking changes."""
    old_result = analyze_typescript(old_source)
    new_result = analyze_typescript(new_source)

    if not old_result["valid"] or not new_result["valid"]:
        return {
            "valid": False,
            "breaking": False,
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

    for name, old_decl in old_declarations.items():
        new_decl = new_declarations.get(name)

        if new_decl is None:
            changes.append({
                "kind": "declaration_removed",
                "declaration": name,
                "message": f"Declaration '{name}' was removed.",
            })
            continue

        if old_decl["kind"] != new_decl["kind"]:
            changes.append({
                "kind": "declaration_kind_changed",
                "declaration": name,
                "message": f"Declaration '{name}' changed from {old_decl['kind']} to {new_decl['kind']}.",
            })
            continue

        if old_decl["kind"] == "type" and not old_decl["properties"]:
            if old_decl.get("value_type") != new_decl.get("value_type"):
                changes.append({
                    "kind": "type_alias_changed",
                    "declaration": name,
                    "old_type": old_decl.get("value_type"),
                    "new_type": new_decl.get("value_type"),
                    "message": f"Type alias '{name}' changed its underlying type.",
                })
            continue

        old_properties = {
            prop["name"]: prop for prop in old_decl["properties"]
        }
        new_properties = {
            prop["name"]: prop for prop in new_decl["properties"]
        }

        for prop_name, old_prop in old_properties.items():
            new_prop = new_properties.get(prop_name)

            if new_prop is None:
                changes.append({
                    "kind": "property_removed",
                    "declaration": name,
                    "property": prop_name,
                    "message": f"Property '{name}.{prop_name}' was removed.",
                })
                continue

            if old_prop["type"] != new_prop["type"]:
                changes.append({
                    "kind": "property_type_changed",
                    "declaration": name,
                    "property": prop_name,
                    "old_type": old_prop["type"],
                    "new_type": new_prop["type"],
                    "message": f"Property '{name}.{prop_name}' changed type.",
                })

            if old_prop["optional"] and not new_prop["optional"]:
                changes.append({
                    "kind": "property_became_required",
                    "declaration": name,
                    "property": prop_name,
                    "old_optional": True,
                    "new_optional": False,
                    "message": f"Optional property '{name}.{prop_name}' became required.",
                })

            if not old_prop["readonly"] and new_prop["readonly"]:
                changes.append({
                    "kind": "property_became_readonly",
                    "declaration": name,
                    "property": prop_name,
                    "message": f"Property '{name}.{prop_name}' became readonly.",
                })

        for prop_name, new_prop in new_properties.items():
            if prop_name not in old_properties and not new_prop["optional"]:
                changes.append({
                    "kind": "required_property_added",
                    "declaration": name,
                    "property": prop_name,
                    "message": f"Required property '{name}.{prop_name}' was added.",
                })

    return {
        "valid": True,
        "breaking": bool(changes),
        "breaking_changes": changes,
        "summary": {
            "total_breaking_changes": len(changes),
        },
    }
