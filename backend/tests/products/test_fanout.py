from unittest.mock import MagicMock

from fastapi.testclient import TestClient

from user.application import create_app


def test_fanout_api() -> None:
    app = create_app()
    connection = MagicMock()
    execute = connection.execution_options.return_value.execute
    result = execute.return_value.__enter__.return_value
    result.partitions.return_value = [[(1,), (2,)], [(3,)]]
    app.state.database = MagicMock()
    app.state.database.connect.return_value.__enter__.return_value = connection
    path = "/api/load-tests/product-details/{}/fanout"
    with TestClient(app) as client:
        assert client.get(path.format(0)).status_code == 422
        execute.assert_not_called()
        response = client.get(path.format(101))
        assert response.status_code == 200
        assert response.headers["Cache-Control"] == "no-store"
        assert response.json() == {"product_id": 101, "row_count": 3}
        assert execute.call_args.args[1] == {"product_id": 101}
        result.partitions.return_value = []
        missing = client.get(path.format(102))
        assert missing.status_code == 404
        assert missing.json()["error"]["code"] == "PRODUCT_NOT_FOUND"
        assert path.format("{product_id}") not in app.openapi()["paths"]
