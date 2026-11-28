from cadence.main import app


def test_the_app_has_the_booking_route() -> None:
    paths = {r.path for r in app.routes}  # type: ignore[attr-defined]
    assert "/api/bookings" in paths
