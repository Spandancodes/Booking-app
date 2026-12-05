from typing import Literal
from pydantic import Field,EmailStr,HttpUrl
from app.modules.auth.schemas import Input
class InstitutionInput(Input):
    name: str = Field(min_length=2,max_length=160)
    slug: str = Field(pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$",max_length=180)
    institution_type: Literal["school","college","university"]
    description: str | None = Field(default=None,max_length=2000)
    email: EmailStr | None = None
    phone: str | None = Field(default=None,max_length=30)
    website_url: HttpUrl | None = None
    city: str | None = Field(default=None,max_length=100)
    state: str | None = Field(default=None,max_length=100)
    address: str | None = Field(default=None,max_length=500)
    postal_code: str | None = Field(default=None,max_length=20)
class Enrollment(Input):
    student_number: str | None = Field(default=None,max_length=80)
    education_level: str = Field(min_length=1,max_length=80)
    grade: str | None = Field(default=None,max_length=80)
    section: str | None = Field(default=None,max_length=80)
    department: str | None = Field(default=None,max_length=120)
    course: str | None = Field(default=None,max_length=120)
    academic_year: str | None = Field(default=None,max_length=30)
    graduation_year: int | None = Field(default=None,ge=2000,le=2150)
class Roles(Input):
    roles: list[Literal["student","organizer","faculty","institution_admin","volunteer"]] = Field(min_length=1,max_length=5)
