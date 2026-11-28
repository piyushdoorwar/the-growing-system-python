from cadence.main import app


def test_the_app_has_the_booking_route() -> None:
    assert "/api/bookings" in app.openapi()["paths"]
