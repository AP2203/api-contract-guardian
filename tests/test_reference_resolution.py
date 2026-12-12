from copy import deepcopy

from backend.services.contract_diff import compare_openapi_specs


def test_referenced_request_body_change_is_detected():
    old_spec = {
        "openapi": "3.0.3",
        "info": {"title": "Test API", "version": "1.0"},
        "paths": {
            "/students": {
                "post": {
                    "requestBody": {
                        "$ref": "#/components/requestBodies/StudentInput"
                    },
                    "responses": {"201": {"description": "Created"}},
                }
            }
        },
        "components": {
            "requestBodies": {
                "StudentInput": {
                    "content": {
                        "application/json": {
                            "schema": {
                                "type": "object",
                                "properties": {
                                    "id": {"type": "integer"},
                                    "email": {"type": "string"},
                                },
                            }
                        }
                    }
                }
            }
        },
    }

    new_spec = deepcopy(old_spec)
    del new_spec["components"]["requestBodies"]["StudentInput"][
        "content"
    ]["application/json"]["schema"]["properties"]["email"]

    result = compare_openapi_specs(old_spec, new_spec)

    assert result["breaking"] is True


def test_referenced_response_change_is_detected():
    old_spec = {
        "openapi": "3.0.3",
        "info": {"title": "Test API", "version": "1.0"},
        "paths": {
            "/students": {
                "get": {
                    "responses": {
                        "200": {
                            "$ref": "#/components/responses/StudentResponse"
                        }
                    }
                }
            }
        },
        "components": {
            "responses": {
                "StudentResponse": {
                    "description": "Student response",
                    "content": {
                        "application/json": {
                            "schema": {
                                "type": "object",
                                "properties": {
                                    "id": {"type": "integer"},
                                    "email": {"type": "string"},
                                },
                            }
                        }
                    },
                }
            }
        },
    }

    new_spec = deepcopy(old_spec)
    del new_spec["components"]["responses"]["StudentResponse"][
        "content"
    ]["application/json"]["schema"]["properties"]["email"]

    result = compare_openapi_specs(old_spec, new_spec)

    assert result["breaking"] is True


def test_referenced_parameter_type_change_is_detected():
    old_spec = {
        "openapi": "3.0.3",
        "info": {"title": "Test API", "version": "1.0"},
        "paths": {
            "/students": {
                "get": {
                    "parameters": [
                        {"$ref": "#/components/parameters/Limit"}
                    ],
                    "responses": {"200": {"description": "Success"}},
                }
            }
        },
        "components": {
            "parameters": {
                "Limit": {
                    "name": "limit",
                    "in": "query",
                    "schema": {"type": "integer"},
                }
            }
        },
    }

    new_spec = deepcopy(old_spec)
    new_spec["components"]["parameters"]["Limit"]["schema"]["type"] = "string"

    result = compare_openapi_specs(old_spec, new_spec)

    assert result["breaking"] is True
