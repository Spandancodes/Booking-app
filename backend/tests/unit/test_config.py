import pytest
from pydantic import ValidationError
from app.core.testing import require_test_database
from app.core.config import Settings


def test_test_environment_rejects_development_database():
    with pytest.raises(ValidationError):
        Settings(_env_file=None,app_env="test",database_url="postgresql+asyncpg://localhost/campus",
                 jwt_secret="test-only-secret-with-more-than-32-characters")

def test_invalid_configuration_does_not_display_credentials():
    # Startup validation errors must not echo the configuration dictionary into logs.
    secret='unit-private-configuration-key-more-than-32-characters'
    password='do-not-display-credential'
    with pytest.raises(ValidationError) as captured:
        Settings(_env_file=None,app_env='production',frontend_url='http://insecure.example.org',
                 jwt_secret=secret,database_url=f'postgresql+asyncpg://unit:{password}@localhost/campus')
    assert secret not in str(captured.value) and password not in str(captured.value)

@pytest.mark.parametrize('url',['postgresql+asyncpg://localhost/campus','sqlite:///campus_test','postgresql+asyncpg://localhost/test_campus',''])
def test_database_guard_rejects_unsafe_targets(url):
    with pytest.raises(RuntimeError):
        require_test_database(url)

@pytest.mark.parametrize('secret',['replace-with-at-least-32-random-characters','test-only-secret-with-more-than-32-characters','local-development-secret-change-before-deploying'])
def test_production_rejects_placeholder_secrets(secret):
    from pydantic import ValidationError
    with pytest.raises(ValidationError):
        Settings(_env_file=None,app_env='production',database_url='postgresql+asyncpg://localhost/campus',jwt_secret=secret,frontend_url='https://campus.example.org')
