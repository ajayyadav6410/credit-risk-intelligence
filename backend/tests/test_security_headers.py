from app import create_app


def test_security_headers():

    app = create_app()

    with app.test_client() as client:

        response = client.get("/")

        assert (
            response.headers["X-Content-Type-Options"]
            == "nosniff"
        )

        assert (
            response.headers["X-Frame-Options"]
            == "DENY"
        )

        assert (
            "Content-Security-Policy"
            in response.headers
        )

        assert (
            "Referrer-Policy"
            in response.headers
        )


def test_security_health_endpoint():

    app = create_app()

    with app.test_client() as client:

        response = client.get("/health/security")

        assert response.status_code in (200, 503)