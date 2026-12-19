from pydantic import BaseModel, Field, ConfigDict


class RoleCreate(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    description: str | None = None


class RoleUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=100)
    description: str | None = None


class RoleAssignmentRequest(BaseModel):
    role_ids: list[int] = Field(min_length=1)


class RolePermissionUpdate(BaseModel):
    permission_ids: list[int]


class RoleResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    description: str | None
    is_active: bool