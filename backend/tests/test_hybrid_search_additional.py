
from types import SimpleNamespace
from unittest.mock import MagicMock
from uuid import uuid4

import pytest

from app.services import hybrid_search as hs


@pytest.fixture
def sqlite_db():
    db = MagicMock()
    db.get_bind().dialect.name = "sqlite"
    db.reset_mock()
    return db


@pytest.fixture
def postgres_db():
    db = MagicMock()
    db.get_bind().dialect.name = "postgresql"
    return db


# HS-18: 대소문자 구분 없이 키워드 검색
def test_keyword_case_insensitive(sqlite_db):
    chunk = SimpleNamespace(
        id=uuid4(),
        content="Python FastAPI",
    )
    sqlite_db.scalars.return_value = [chunk]

    result = hs._keyword_scores(
        sqlite_db, uuid4(), ["PYTHON"]
    )

    assert result == {chunk.id: 1.0}


# HS-19: 중복 키워드 제거
def test_duplicate_keywords(sqlite_db):
    chunk = SimpleNamespace(
        id=uuid4(),
        content="Python",
    )
    sqlite_db.scalars.return_value = [chunk]

    result = hs._keyword_scores(
        sqlite_db,
        uuid4(),
        ["python python", "fastapi"],
    )

    assert result == {chunk.id: 0.5}


# HS-20: 빈 검색어
@pytest.mark.parametrize("queries", [[], [""], ["   "]])
def test_empty_keyword_queries(sqlite_db, queries):
    sqlite_db.scalars.return_value = [
        SimpleNamespace(
            id=uuid4(),
            content="Python",
        )
    ]

    result = hs._keyword_scores(
        sqlite_db, uuid4(), queries
    )

    assert result == {}


# HS-21: 일치하는 키워드 없음
def test_no_keyword_match(sqlite_db):
    sqlite_db.scalars.return_value = [
        SimpleNamespace(
            id=uuid4(),
            content="Python",
        )
    ]

    result = hs._keyword_scores(
        sqlite_db, uuid4(), ["Java"]
    )

    assert result == {}


# HS-22: 검색용 임베딩 없음
def test_empty_query_embeddings(sqlite_db):
    result = hs._vector_scores(
        sqlite_db, uuid4(), []
    )

    assert result == {}
    sqlite_db.execute.assert_not_called()


# HS-23: 가장 높은 벡터 유사도 선택
def test_multiple_embeddings_select_max(sqlite_db):
    chunk_id = uuid4()

    sqlite_db.execute.return_value = [
        (chunk_id, [1.0, 0.0])
    ]

    result = hs._vector_scores(
        sqlite_db,
        uuid4(),
        [[0.0, 1.0], [1.0, 0.0]],
    )

    assert result[chunk_id] == pytest.approx(1.0)


# HS-24: PostgreSQL 키워드 점수 최댓값 선택
def test_postgres_keyword_max_score(postgres_db):
    chunk_id = uuid4()
    other_id = uuid4()

    first = MagicMock()
    first.all.return_value = [
        (chunk_id, 0.3),
        (other_id, None),
    ]

    second = MagicMock()
    second.all.return_value = [
        (chunk_id, 0.8),
        (other_id, 0.5),
    ]

    third = MagicMock()
    third.all.return_value = [
        (chunk_id, 0.2),
    ]

    postgres_db.execute.side_effect = [
        first, second, third
    ]

    result = hs._keyword_scores(
        postgres_db,
        uuid4(),
        ["python", "fastapi", "sql"],
    )

    assert result[chunk_id] == pytest.approx(0.8)
    assert result[other_id] == pytest.approx(0.5)


# HS-25: PostgreSQL 빈 검색어 생략
def test_postgres_blank_keywords(postgres_db):
    result = hs._keyword_scores(
        postgres_db, uuid4(), ["", "   "]
    )

    assert result == {}
    postgres_db.execute.assert_not_called()


# HS-26: 벡터 거리에서 유사도로 변환
@pytest.mark.parametrize(
    "distance, expected",
    [
        (0.0, 1.0),
        (0.3, 0.7),
        (1.0, 0.0),
        (2.0, 0.0),
    ],
)
def test_postgres_vector_similarity(
    postgres_db, distance, expected
):
    chunk_id = uuid4()

    postgres_db.execute.return_value.all.return_value = [
        (chunk_id, distance)
    ]

    result = hs._vector_scores(
        postgres_db,
        uuid4(),
        [[1.0, 0.0]],
    )

    assert result[chunk_id] == pytest.approx(expected)


# HS-27: NULL 벡터 거리 처리
def test_postgres_null_distance(postgres_db):
    chunk_id = uuid4()

    postgres_db.execute.return_value.all.return_value = [
        (chunk_id, None)
    ]

    result = hs._vector_scores(
        postgres_db,
        uuid4(),
        [[1.0, 0.0]],
    )

    assert result[chunk_id] == 0.0


# 추가: PostgreSQL 복수 벡터 점수 최댓값 선택
def test_postgres_vector_max_score(postgres_db):
    chunk_id = uuid4()

    responses = []

    for distance in [0.8, 0.2, 0.5]:
        response = MagicMock()
        response.all.return_value = [
            (chunk_id, distance)
        ]
        responses.append(response)

    postgres_db.execute.side_effect = responses

    result = hs._vector_scores(
        postgres_db,
        uuid4(),
        [[1.0, 0.0]] * 3,
    )

    assert result[chunk_id] == pytest.approx(0.8)


# HS-28: 청크 조회 결과 누락
def test_missing_chunk(sqlite_db, monkeypatch):
    chunk_id = uuid4()

    monkeypatch.setattr(
        hs,
        "_keyword_scores",
        lambda *args: {chunk_id: 1.0},
    )
    monkeypatch.setattr(
        hs,
        "_vector_scores",
        lambda *args: {},
    )

    sqlite_db.execute.return_value.scalars.return_value = []

    result = hs.search(
        sqlite_db, uuid4(), ["python"], []
    )

    assert result == []


# HS-29: 문서 조회 결과 누락
def test_missing_document(sqlite_db, monkeypatch):
    chunk_id = uuid4()

    chunk = SimpleNamespace(
        id=chunk_id,
        document_id=uuid4(),
    )

    monkeypatch.setattr(
        hs,
        "_keyword_scores",
        lambda *args: {chunk_id: 1.0},
    )
    monkeypatch.setattr(
        hs,
        "_vector_scores",
        lambda *args: {},
    )

    chunk_response = MagicMock()
    chunk_response.scalars.return_value = [chunk]

    document_response = MagicMock()
    document_response.scalars.return_value = []

    sqlite_db.execute.side_effect = [
        chunk_response,
        document_response,
    ]

    result = hs.search(
        sqlite_db, uuid4(), ["python"], []
    )

    assert result == []


# HS-30: 음수 top_k 입력
@pytest.mark.parametrize("top_k", [-1, -100])
def test_negative_top_k(sqlite_db, top_k):
    result = hs.search(
        sqlite_db,
        uuid4(),
        ["python"],
        [],
        top_k=top_k,
    )

    assert result == []
    assert sqlite_db.mock_calls == []
