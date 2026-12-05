from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator
class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")
class Password(Input):
    password: str = Field(min_length=12, max_length=128)
    @field_validator("password")
    @classmethod
    def strong(cls, value):
        if not any(c.isalpha() for c in value) or not any(c.isdigit() for c in value):
            raise ValueError("Use letters and numbers")
        return value
class Register(Password):
    email: EmailStr
    first_name: str = Field(min_length=1,max_length=80)
    last_name: str = Field(min_length=1,max_length=80)
class Login(Input):
    email: EmailStr
    password: str = Field(max_length=128)
class Email(Input):
    email: EmailStr
class Token(Input):
    token: str = Field(min_length=20,max_length=256)
class Reset(Password):
    token: str = Field(min_length=20,max_length=256)
class Change(Password):
    current_password: str = Field(max_length=128)
