from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, UUID4, field_validator, model_validator

Text = Annotated[str, Field(strict=True, min_length=1, max_length=100)]
Phone = Annotated[str, Field(strict=True, pattern=r"^\+[1-9][0-9]{7,14}$")]
Notes = Annotated[str, Field(strict=True, max_length=1000)]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Credentials(StrictModel):
    # No modificar silenciosamente espacios de una contraseña.
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=False)
    email: EmailStr = Field(max_length=254)
    password: str = Field(strict=True, min_length=12, max_length=128)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value):
        return str(value).lower()


class UserOut(BaseModel):
    id: int
    email: str


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int


class PetData(StrictModel):
    name: Text
    contact_name: Text
    phone: Phone
    photo: Literal["dog", "cat"] = "dog"
    status: Literal["normal", "perdido"] = "normal"
    medical_notes: Notes = ""
    behavior_notes: Notes = ""
    area: Annotated[str, Field(strict=True, max_length=100)] = ""
    alternate_name: Text | None = None
    alternate_phone: Phone | None = None

    @model_validator(mode="after")
    def alternate_contact(self):
        if bool(self.alternate_name) != bool(self.alternate_phone):
            raise ValueError("El contacto alternativo requiere nombre y teléfono")
        return self


class PetCreate(PetData):
    public_consent: bool = Field(strict=True)

    @field_validator("public_consent")
    @classmethod
    def consent(cls, value):
        if not value:
            raise ValueError("Debés aceptar que los datos de rescate sean públicos")
        return value


class PetOut(PetData):
    id: str
    tag_uuid: str | None = None


class PetChanges(StrictModel):
    name: Text | None = None
    contact_name: Text | None = None
    phone: Phone | None = None
    photo: Literal["dog", "cat"] | None = None
    status: Literal["normal", "perdido"] | None = None
    medical_notes: Notes | None = None
    behavior_notes: Notes | None = None
    area: Annotated[str, Field(strict=True, max_length=100)] | None = None
    alternate_name: Text | None = None
    alternate_phone: Phone | None = None

    @model_validator(mode="after")
    def meaningful_changes(self):
        changes = self.model_dump(exclude_unset=True)
        if not changes:
            raise ValueError("Enviá al menos un campo para modificar")
        for field, value in changes.items():
            if value is None and field not in ("alternate_name", "alternate_phone"):
                raise ValueError(f"{field} no puede ser null")
        return self


class Activation(StrictModel):
    pet_id: UUID4
    code: str = Field(strict=True, min_length=16, max_length=128)


class ContactLinks(BaseModel):
    call: str
    whatsapp: str
    alternate_call: str | None = None
    alternate_whatsapp: str | None = None


class PublicPet(PetData):
    links: ContactLinks


class PublicProfile(BaseModel):
    state: Literal["new", "active"]
    pet: PublicPet | None = None


class ErrorOut(BaseModel):
    error: str
