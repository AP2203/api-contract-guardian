from backend.services.typescript_ast import analyze_typescript, compare_typescript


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


def test_request_optional_to_required_is_breaking():
    old = "interface User { email?: string; }"
    new = "interface User { email: string; }"

    result = compare_typescript(old, new, direction="request")

    assert result["breaking"] is True
    assert result["direction"] == "request"
    assert result["breaking_changes"][0]["kind"] == "property_became_required"


def test_response_required_to_optional_is_breaking():
    old = "interface User { email: string; }"
    new = "interface User { email?: string; }"

    result = compare_typescript(old, new, direction="response")

    assert result["breaking"] is True
    assert result["direction"] == "response"
    assert result["breaking_changes"][0]["kind"] == "property_became_optional"


def test_response_optional_to_required_is_not_breaking():
    old = "interface User { email?: string; }"
    new = "interface User { email: string; }"

    result = compare_typescript(old, new, direction="response")

    assert result["breaking"] is False
    assert result["breaking_changes"] == []


def test_invalid_comparison_direction_is_rejected():
    import pytest

    with pytest.raises(ValueError):
        compare_typescript(
            "interface User { id: number; }",
            "interface User { id: number; }",
            direction="invalid",
        )










def test_nested_property_removal_is_breaking():
    old = """
    interface User {
        profile: {
            address: {
                city: string;
            };
        };
    }
    """
    new = """
    interface User {
        profile: {
            address: {};
        };
    }
    """

    result = compare_typescript(old, new)

    assert result["breaking"] is True
    assert result["breaking_changes"][0]["kind"] == "property_removed"
    assert result["breaking_changes"][0]["property"] == (
        "User.profile.address.city"
    )


def test_nested_required_property_addition_is_breaking():
    old = """
    interface User {
        profile: {
            address: {
                city: string;
            };
        };
    }
    """
    new = """
    interface User {
        profile: {
            address: {
                city: string;
                country: string;
            };
        };
    }
    """

    result = compare_typescript(old, new)

    assert result["breaking"] is True
    assert result["breaking_changes"][0]["kind"] == "required_property_added"
    assert result["breaking_changes"][0]["property"] == (
        "User.profile.address.country"
    )


def test_nested_optional_property_addition_is_not_breaking():
    old = """
    interface User {
        profile: {
            address: {
                city: string;
            };
        };
    }
    """
    new = """
    interface User {
        profile: {
            address: {
                city: string;
                country?: string;
            };
        };
    }
    """

    result = compare_typescript(old, new)

    assert result["valid"] is True
    assert result["breaking"] is False
    assert result["breaking_changes"] == []


def test_nested_formatting_only_change_is_not_breaking():
    old = """
    interface User {
        profile: {
            address: {
                city: string;
            };
        };
    }
    """
    new = """
    interface User {
        profile: {
            address: { city: string };
        };
    }
    """

    result = compare_typescript(old, new)

    assert result["valid"] is True
    assert result["breaking"] is False


def test_nested_property_type_change_is_breaking():
    old = """
    interface User {
        profile: {
            address: {
                city: string;
            };
        };
    }
    """
    new = """
    interface User {
        profile: {
            address: {
                city: number;
            };
        };
    }
    """

    result = compare_typescript(old, new)

    assert result["breaking"] is True
    assert result["breaking_changes"][0]["kind"] == "property_type_changed"
    assert result["breaking_changes"][0]["property"] == (
        "User.profile.address.city"
    )


def test_nested_optional_to_required_respects_request_direction():
    old = """
    interface User {
        profile: {
            address?: {
                city: string;
            };
        };
    }
    """
    new = """
    interface User {
        profile: {
            address: {
                city: string;
            };
        };
    }
    """

    result = compare_typescript(old, new, direction="request")

    assert result["breaking"] is True
    assert result["breaking_changes"][0]["kind"] == (
        "property_became_required"
    )
    assert result["breaking_changes"][0]["property"] == (
        "User.profile.address"
    )


def test_parser_identifies_empty_object_type():
    result = analyze_typescript(
        "interface User { metadata: {}; name: string; }"
    )

    assert result["valid"] is True
    properties = {
        prop["name"]: prop
        for prop in result["declarations"][0]["properties"]
    }

    assert properties["metadata"]["is_object"] is True
    assert properties["name"]["is_object"] is False


def test_empty_object_to_primitive_is_breaking():
    result = compare_typescript(
        "interface User { metadata: {}; }",
        "interface User { metadata: string; }",
    )

    assert result["breaking"] is True
    assert result["breaking_changes"][0]["kind"] == (
        "property_type_changed"
    )
    assert result["breaking_changes"][0]["property"] == "User.metadata"


def test_primitive_to_empty_object_is_breaking():
    result = compare_typescript(
        "interface User { metadata: string; }",
        "interface User { metadata: {}; }",
    )

    assert result["breaking"] is True
    assert result["breaking_changes"][0]["kind"] == (
        "property_type_changed"
    )
    assert result["breaking_changes"][0]["property"] == "User.metadata"


def test_extract_numeric_and_string_enum_members():
    result = analyze_typescript("""
    enum Status {
        Pending,
        Active = "active",
        Complete = 3,
    }
    """)

    assert result["valid"] is True
    declaration = result["declarations"][0]

    assert declaration["name"] == "Status"
    assert declaration["kind"] == "enum"
    assert declaration["members"] == [
        {"name": "Pending", "value": "0"},
        {"name": "Active", "value": '"active"'},
        {"name": "Complete", "value": "3"},
    ]


def test_enum_member_removal_is_breaking():
    result = compare_typescript(
        'enum Status { Pending, Active = "active" }',
        'enum Status { Pending }',
    )

    assert result["valid"] is True
    assert result["breaking"] is True
    assert any(
        item["kind"] == "enum_member_removed"
        and item["member"] == "Status.Active"
        for item in result["breaking_changes"]
    )


def test_enum_member_value_change_is_breaking():
    result = compare_typescript(
        'enum Status { Active = "active" }',
        'enum Status { Active = "enabled" }',
    )

    assert result["breaking"] is True
    assert any(
        item["kind"] == "enum_member_value_changed"
        for item in result["breaking_changes"]
    )


def test_enum_member_addition_respects_api_direction():
    old = 'enum Status { Pending }'
    new = 'enum Status { Pending, Active = "active" }'

    request_result = compare_typescript(old, new, direction="request")
    response_result = compare_typescript(old, new, direction="response")

    assert request_result["valid"] is True
    assert request_result["breaking"] is False

    assert response_result["valid"] is True
    assert response_result["breaking"] is True
    assert any(
        item["kind"] == "enum_member_added"
        for item in response_result["breaking_changes"]
    )


def test_implicit_numeric_enum_values_are_resolved():
    result = analyze_typescript("""
    enum Status {
        Pending,
        Active,
        Complete = 5,
        Archived,
    }
    """)

    assert result["valid"] is True
    assert result["declarations"][0]["members"] == [
        {"name": "Pending", "value": "0"},
        {"name": "Active", "value": "1"},
        {"name": "Complete", "value": "5"},
        {"name": "Archived", "value": "6"},
    ]


def test_reordering_implicit_enum_members_detects_value_changes():
    result = compare_typescript(
        "enum Status { Pending, Active }",
        "enum Status { Active, Pending }",
    )

    assert result["valid"] is True
    assert result["breaking"] is True
    assert sum(
        item["kind"] == "enum_member_value_changed"
        for item in result["breaking_changes"]
    ) == 2


def test_enum_numeric_literals_are_normalized():
    result = analyze_typescript("""
    enum NumericValues {
        Negative = -1,
        Decimal = 1.5,
        Exponent = 1e3,
        Hex = 0x10,
        Separated = 1_000,
    }
    """)

    assert result["valid"] is True
    assert result["declarations"][0]["members"] == [
        {"name": "Negative", "value": "-1"},
        {"name": "Decimal", "value": "1.5"},
        {"name": "Exponent", "value": "1000"},
        {"name": "Hex", "value": "16"},
        {"name": "Separated", "value": "1000"},
    ]


def test_equivalent_numeric_enum_values_are_not_reported_as_changes():
    result = compare_typescript(
        "enum Status { Active = 0x10 }",
        "enum Status { Active = 16 }",
    )

    assert result["valid"] is True
    assert result["breaking"] is False
    assert result["breaking_changes"] == []


def test_large_numeric_enum_values_preserve_precision():
    result = analyze_typescript("""
    enum LargeValues {
        Exact = 1234567890123456789012345678901234567890,
        Next,
    }
    """)

    assert result["valid"] is True
    assert result["declarations"][0]["members"] == [
        {
            "name": "Exact",
            "value": "1234567890123456789012345678901234567890",
        },
        {
            "name": "Next",
            "value": "1234567890123456789012345678901234567891",
        },
    ]


def test_large_exponent_enum_value_preserves_precision():
    result = analyze_typescript("""
    enum LargeValues {
        Exact = 1.23456789012345678901234567890123456789e30,
    }
    """)

    assert result["valid"] is True
    assert result["declarations"][0]["members"][0]["value"] == (
        "1234567890123456789012345678901.23456789"
    )
