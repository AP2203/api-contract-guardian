from backend.services.typescript_ast import analyze_typescript


def test_extract_interface_properties():
    result = analyze_typescript("""
    interface User {
        id: number;
        name: string;
        email?: string;
        readonly role: string;
    }
    """)

    assert result["valid"] is True
    assert result["errors"] == []

    user = result["declarations"][0]

    assert user["name"] == "User"
    assert user["kind"] == "interface"

    properties = {
        item["name"]: item
        for item in user["properties"]
    }

    assert properties["id"]["type"] == "number"
    assert properties["email"]["optional"] is True
    assert properties["role"]["readonly"] is True


def test_extract_object_type_alias():
    result = analyze_typescript("""
    type UserResponse = {
        success: boolean;
        data: User;
    };
    """)

    assert result["valid"] is True

    declaration = result["declarations"][0]

    assert declaration["name"] == "UserResponse"
    assert declaration["kind"] == "type"
    assert declaration["value_type"].startswith("{")

    properties = {
        item["name"]: item
        for item in declaration["properties"]
    }

    assert properties["success"]["type"] == "boolean"
    assert properties["data"]["type"] == "User"


def test_extract_union_and_array_types():
    result = analyze_typescript("""
    interface ApiResponse {
        status: "success" | "error";
        users: User[];
        count: number | null;
    }
    """)

    assert result["valid"] is True

    properties = {
        item["name"]: item
        for item in result["declarations"][0]["properties"]
    }

    assert properties["status"]["type"] == '"success" | "error"'
    assert properties["users"]["type"] == "User[]"
    assert properties["count"]["type"] == "number | null"


def test_invalid_typescript_syntax():
    result = analyze_typescript("""
    interface User {
        id: number
        name:
    """)

    assert result["valid"] is False
    assert len(result["errors"]) > 0


def test_empty_source():
    result = analyze_typescript("")

    assert result["valid"] is True
    assert result["errors"] == []
    assert result["declarations"] == []


def test_source_size_limit():
    from backend.services.typescript_ast import MAX_SOURCE_SIZE

    result = analyze_typescript("a" * (MAX_SOURCE_SIZE + 1))

    assert result["valid"] is False
    assert "1 MB limit" in result["errors"][0]["message"]


def test_non_string_source():
    result = analyze_typescript(None)

    assert result["valid"] is False
    assert result["declarations"] == []


def test_compare_typescript_no_breaking_changes():
    from backend.services.typescript_ast import compare_typescript

    result = compare_typescript(
        "interface User { id: number; }",
        "interface User { id: number; nickname?: string; }",
    )

    assert result["valid"] is True
    assert result["breaking"] is False
    assert result["breaking_changes"] == []


def test_compare_typescript_detects_removed_property():
    from backend.services.typescript_ast import compare_typescript

    result = compare_typescript(
        "interface User { id: number; name: string; }",
        "interface User { id: number; }",
    )

    assert result["breaking"] is True
    assert any(
        item["kind"] == "property_removed"
        for item in result["breaking_changes"]
    )


def test_compare_typescript_detects_required_property():
    from backend.services.typescript_ast import compare_typescript

    result = compare_typescript(
        "interface User { email?: string; }",
        "interface User { email: string; }",
    )

    assert result["breaking"] is True
    assert result["breaking_changes"][0]["kind"] == "property_became_required"


def test_compare_typescript_required_to_optional_is_not_breaking():
    from backend.services.typescript_ast import compare_typescript

    result = compare_typescript(
        "interface User { email: string; }",
        "interface User { email?: string; }",
    )

    assert result["valid"] is True
    assert result["breaking"] is False


def test_compare_typescript_detects_type_change():
    from backend.services.typescript_ast import compare_typescript

    result = compare_typescript(
        "interface User { id: number; }",
        "interface User { id: string; }",
    )

    assert result["breaking"] is True
    assert any(
        item["kind"] == "property_type_changed"
        for item in result["breaking_changes"]
    )


def test_compare_typescript_invalid_source():
    from backend.services.typescript_ast import compare_typescript

    result = compare_typescript(
        "interface User { id: number; }",
        "interface User { id: }",
    )

    assert result["valid"] is False
    assert result["breaking"] is False
    assert result["errors"]["new"]
