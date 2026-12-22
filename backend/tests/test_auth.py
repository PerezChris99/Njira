import jwt
from app.auth import create_access_token
from app.config import get_settings

def test_jwt_token_has_expiry_and_expected_subject():
    token = create_access_token(get_settings().admin_email)
    payload = jwt.decode(token, get_settings().jwt_secret_key, algorithms=[get_settings().jwt_algorithm])
    assert payload["sub"] == get_settings().admin_email
    assert "exp" in payload
