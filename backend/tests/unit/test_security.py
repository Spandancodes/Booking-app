import pytest
from pydantic import ValidationError
from app.modules.auth.schemas import Register

@pytest.mark.parametrize("field,value",[("role","platform_admin"),("roles",["platform_admin"])])
def test_public_registration_cannot_accept_role_fields(field,value):
    # Unit schema rejection supplements real API authorization tests; it does not
    # prove a database-backed permission boundary by itself.
    with pytest.raises(ValidationError):
        Register(email="student@example.org",first_name="A",last_name="B",
                 password="valid-password-123",**{field:value})
