from fastapi import FastAPI
from fastapi.testclient import TestClient

from brainseg.api.main import app
from brainseg.errors import use_our_errors

INVALID = {
    "code": "invalid_request",
    "message": "This link doesn't look right. Go back to Cases and open it from there.",
}


def test_an_unknown_address_gets_the_shared_shape() -> None:
    response = TestClient(app).get("/api/nothing")

    assert (response.status_code, response.json()) == (404, INVALID)


def test_a_method_the_address_does_not_have_gets_the_shared_shape() -> None:
    response = TestClient(app).post("/api/health")

    assert (response.status_code, response.json()) == (405, INVALID)


def test_an_unexpected_failure_hides_its_cause() -> None:
    broken = FastAPI()
    use_our_errors(broken)

    @broken.get("/")
    def fail() -> None:
        raise RuntimeError("a private detail")

    response = TestClient(broken, raise_server_exceptions=False).get("/")

    assert response.status_code == 500
    assert response.json() == {
        "code": "unexpected_error",
        "message": "Something went wrong on our side. Please try again.",
    }
