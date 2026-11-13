from pydantic import BaseModel, ConfigDict, Field

class CategoryCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=50, description="Название категории")


class CategoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str


class ProductCategoryUpdate(BaseModel):
    category_id: int = Field(..., description="Новый ID категории для товара")