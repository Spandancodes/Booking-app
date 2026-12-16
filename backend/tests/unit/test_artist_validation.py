from uuid import uuid4
import pytest
from pydantic import ValidationError
from app.modules.artists.router import Create


@pytest.mark.parametrize(
    "override",
    [
        dict(name="  "),
        dict(artist_type="admin"),
        dict(status="verified"),
        dict(created_by=uuid4()),
    ],
)
def test_artist_claims_and_validation(override):
    with pytest.raises(ValidationError):
        Create.model_validate(
            dict(
                name="DJ Photon",
                artist_type="dj",
                biography="",
                genre_ids=[],
                institution_id=uuid4(),
            )
            | override
        )


from app.modules.artists.program import Details, FIELDS, Bill


@pytest.mark.parametrize("kind", FIELDS)
def test_program_shape(kind):
    fields = {key: "10" for key in FIELDS[kind]}
    policy = dict(kind=kind, version=1, audience="standard")
    assert Details(**policy, details=fields).details == fields
    with pytest.raises(ValidationError):
        Details(**policy, details=fields | {"approved": "yes"})


def test_invalid_booking():
    with pytest.raises(ValidationError):
        Bill(
            version=1,
            billing_role="manager",
            billing_order=-1,
            announcement_status="verified",
        )
