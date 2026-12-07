import uuid
from unittest.mock import AsyncMock, MagicMock, patch
import pytest
from fastapi import HTTPException
from pydantic import ValidationError
from user_service.models.reviews import Review
from user_service.models.user import User
from user_service.schemas.review import ReviewCreate, ReviewReplyCreate
from user_service.schemas.user import LoginRequest, RegisterRequest
from user_service.service.auth import AuthService
from user_service.service.review import ReviewService, StandardFeedbackFactory


def _mock_scalar_one_or_none(value):
    result = AsyncMock()
    result.scalar_one_or_none = MagicMock(return_value=value)
    return result


def _mock_scalars_all(values):
    scalars_mock = MagicMock()
    scalars_mock.all.return_value = values
    result = MagicMock()
    result.scalars_all.return_value = scalars_mock
    return result


# AuthService

@pytest.mark.asyncio
async def test_register_new_user_success(mock_db):
    mock_db.execute.return_value = _mock_scalar_one_or_none(None)
    service = AuthService(mock_db)

    with patch("user_service.service.auth.PasswordHasher.hash", return_value="hashed_pwd"):
        created = await service.register(
            RegisterRequest(name="a", email="a@mail.ru", password="testpassword")
        )

    assert created.name == "a"
    assert created.email == "a@mail.ru"
    assert created.password_hash == "hashed_pwd"
    mock_db.commit.assert_awaited_once()



@pytest.mark.asyncio
async def test_register_duplicated_email_raises_400(mock_db):
    existing_user = User(id=uuid.uuid4(), name="a", email="a@mail.ru", password_hash="hash")
    mock_db.execute.return_value = _mock_scalar_one_or_none(existing_user)
    service = AuthService(mock_db)

    with pytest.raises(HTTPException) as exc_info:
        await service.register(
            RegisterRequest(name="a", email="a@mail.ru", password="pass")
        )

    assert exc_info.value.status_code == 400
    assert "registered" in exc_info.value.detail.lower() 



@pytest.mark.asyncio
async def test_login_invalid_password_raises_401(mock_db):
    existing_user = User(id=uuid.uuid4(), name="a", email="a@mail.ru", password_hash="hashed_pwd")
    mock_db.execute.return_value = _mock_scalar_one_or_none(existing_user)
    service = AuthService(mock_db)

    with patch("user_service.service.auth.PasswordHasher.verify", return_value=False):
        with pytest.raises(HTTPException) as exc_info:
            await service.login(LoginRequest(email="a@mail.ru", password="wrong"))

    assert exc_info.value.status_code == 401


@pytest.mark.asyncio
async def test_refresh_token_success(mock_db):
    user_id = uuid.uuid4()
    user = User(id=user_id, name="a", email="a@mail.ru", password_hash="hash")
    service = AuthService(mock_db)

    with(
        patch("user_service.service.auth.token_manager.verify_refresh_token", return_value=user_id),
        patch.object(service.user_service, "get_user_by_id", new=AsyncMock(return_value=user)),
        patch("user_service.service.auth.token_manager.create_access_token", return_value="new_access"),
        patch("user_service.service.auth.token_manager.create_refresh_token", return_value="new_refresh"),
    ):
        tokens = await service.refresh_tokens("valid_refresh_token")

    assert tokens.access_token == "new_access"
    assert tokens.refresh_token == "new_refresh"



# ReviewService


@pytest.mark.parametrize("rating", [1,5])
def test_factory_create_review_boundary_ratings_valid(rating, user_id, product_id):
    factory = StandardFeedbackFactory()
    review = factory.create_review(
        user_id=user_id,
        data=ReviewCreate(product_id=product_id, rating=rating, comment="test"),
    )

    assert review.rating == rating
    assert review.comment == "test"


@pytest.mark.parametrize("rating", [0,-1, 6, 10])
def test_factory_create_review_out_of_bounds_raises_400(rating, user_id, product_id):
    factory = StandardFeedbackFactory()
    with pytest.raises(ValidationError) as exc_info:
        factory.create_review(
            user_id=user_id,
            data=ReviewCreate(product_id=product_id, rating=rating, comment="test"),
        )


@pytest.mark.parametrize("rating", [0,-1, 6, 10])
def test_factory_update_review_out_of_bounds_raises_400(rating, user_id, product_id):
    factory = StandardFeedbackFactory()
    data = ReviewCreate(product_id=product_id, rating=3, comment='test')

    data.rating = rating

    with pytest.raises(HTTPException) as exc_info:
        factory.create_review(user_id=user_id, data=data)

    assert exc_info.value.status_code == 400


def test_factory_create_review_empty_comment_becomes_none(user_id, product_id):
    factory = StandardFeedbackFactory()
    review_empty = factory.create_review(
        user_id=user_id,
        data=ReviewCreate(product_id=product_id, rating=4, comment=""),
    )
    review_spaces = factory.create_review(
        user_id=user_id,
        data=ReviewCreate(product_id=product_id, rating=4, comment="   "),
    )

    assert review_empty.comment is None
    assert review_spaces.comment is None


def test_factory_create_reply_whitespace_only_raises_400(user_id):
    """Пустой текст ответа (или только пробелы) вызывает HTTPException 400."""
    factory = StandardFeedbackFactory()
    with pytest.raises(HTTPException) as exc_info:
        factory.create_reply(
            author_id=user_id,
            data=ReviewReplyCreate(review_id=uuid.uuid4(), reply_text="    "),
        )

    assert exc_info.value.status_code == 400


@pytest.mark.asyncio
async def test_add_reply_to_missing_review_raises_404(mock_db, user_id):
    """Исключение 404 при попытке ответить на несуществующий отзыв."""
    mock_db.execute.return_value = _mock_scalar_one_or_none(None)
    service = ReviewService(mock_db)

    with pytest.raises(HTTPException) as exc_info:
        await service.add_reply(
            author_id=user_id,
            data=ReviewReplyCreate(review_id=uuid.uuid4(), reply_text="Спасибо за отзыв!"),
        )

    assert exc_info.value.status_code == 404


@pytest.mark.asyncio
async def test_get_reviews_for_product_empty_list(mock_db, product_id):
    """Пустой список отзывов возвращается без ошибок."""
    mock_db.execute.return_value = _mock_scalars_all([])
    service = ReviewService(mock_db)

    reviews = await service.get_reviews_by_product(product_id)
    assert reviews == []