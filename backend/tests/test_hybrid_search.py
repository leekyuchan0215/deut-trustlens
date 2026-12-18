
import math
import uuid

from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from app.services import hybrid_search
from app.services.hybrid_search import _cosine_similarity


# ==========================================
# 1. 코사인 유사도
# ==========================================

@pytest.mark.parametrize(
    "left, right, expected",
    [
        ([1, 2], [1, 2], 1.0),
        ([1, 0], [0, 1], 0.0),
        ([1, 0], [-1, 0], 0.0),
        ([0, 0], [1, 2], 0.0),
        ([1, 2], [2, 4], 1.0),
        ([1, 0], [1, 1], math.sqrt(2) / 2),
    ],
)
def test_cosine_similarity(left, right, expected):
    result = _cosine_similarity(left, right)

    assert result == pytest.approx(expected)
    assert 0 <= result <= 1


def test_cosine_dimension_mismatch():
    with pytest.raises(ValueError):
        _cosine_similarity([1, 2], [1, 2, 3])


# ==========================================
# 2. Hybrid Search 공통 테스트 환경
# ==========================================

@pytest.fixture
def search_setup(monkeypatch):
    def setup(rows):
        documents = {}
        chunks = []
        keyword_scores = {}
        vector_scores = {}

        for url, index, keyword, vector in rows:
            if url not in documents:
                documents[url] = SimpleNamespace(
                    id=uuid.uuid4(),
                    url=url,
                )

            document = documents[url]

            chunk = SimpleNamespace(
                id=uuid.uuid4(),
                document_id=document.id,
                chunk_index=index,
            )

            chunks.append(chunk)

            if keyword is not None:
                keyword_scores[chunk.id] = keyword

            if vector is not None:
                vector_scores[chunk.id] = vector

        monkeypatch.setattr(
            hybrid_search,
            "_keyword_scores",
            lambda *args: keyword_scores,
        )

        monkeypatch.setattr(
            hybrid_search,
            "_vector_scores",
            lambda *args: vector_scores,
        )

        db = Mock()

        chunk_response = Mock()
        chunk_response.scalars.return_value = chunks

        document_response = Mock()
        document_response.scalars.return_value = list(
            documents.values()
        )

        db.execute.side_effect = [
            chunk_response,
            document_response,
        ]

        return db

    return setup


# ==========================================
# 3. 가중치 계산
# ==========================================

@pytest.mark.parametrize(
    "keyword, vector, expected",
    [
        (0.8, 0.5, 0.68),
        (1.0, None, 0.6),
        (None, 1.0, 0.4),
    ],
)
def test_hybrid_score(
    search_setup, keyword, vector, expected
):
    db = search_setup([
        ("https://a.example", 0, keyword, vector)
    ])

    results = hybrid_search.search(
        db, uuid.uuid4(), [], []
    )

    assert len(results) == 1
    assert results[0].hybrid_score == pytest.approx(expected)


# ==========================================
# 4. 후보 없음
# ==========================================

def test_search_no_candidates(search_setup):
    db = search_setup([])

    results = hybrid_search.search(
        db, uuid.uuid4(), [], []
    )

    assert results == []
    db.execute.assert_not_called()


# ==========================================
# 5. 점수순 정렬
# ==========================================

def test_search_score_order(search_setup):
    db = search_setup([
        ("https://a.example", 0, 0.3, 0.2),
        ("https://b.example", 0, 0.9, 0.8),
        ("https://c.example", 0, 0.5, 0.5),
    ])

    results = hybrid_search.search(
        db, uuid.uuid4(), [], []
    )

    assert [r.document.url for r in results] == [
        "https://b.example",
        "https://c.example",
        "https://a.example",
    ]


# ==========================================
# 6. 문서 중복 제거
# ==========================================

def test_search_document_deduplication(search_setup):
    db = search_setup([
        ("https://a.example", 0, 0.3, 0.4),
        ("https://a.example", 1, 0.9, 0.8),
        ("https://b.example", 0, 0.5, 0.5),
    ])

    results = hybrid_search.search(
        db, uuid.uuid4(), [], []
    )

    assert len(results) == 2
    assert results[0].document.url == "https://a.example"
    assert results[0].chunk.chunk_index == 1


# ==========================================
# 7. 동일 점수 정렬
# ==========================================

def test_search_tie_break_url(search_setup):
    db = search_setup([
        ("https://b.example", 0, 0.5, 0.5),
        ("https://a.example", 0, 0.5, 0.5),
    ])

    results = hybrid_search.search(
        db, uuid.uuid4(), [], []
    )

    assert [r.document.url for r in results] == [
        "https://a.example",
        "https://b.example",
    ]


def test_search_tie_break_chunk_index(search_setup):
    db = search_setup([
        ("https://a.example", 2, 0.5, 0.5),
        ("https://a.example", 1, 0.5, 0.5),
    ])

    results = hybrid_search.search(
        db, uuid.uuid4(), [], []
    )

    assert len(results) == 1
    assert results[0].chunk.chunk_index == 1


# ==========================================
# 8. 최대 후보 개수 제한
# ==========================================

def test_search_top_k(search_setup):
    db = search_setup([
        (f"https://{i}.example", 0, 0.5, 0.5)
        for i in range(10)
    ])

    results = hybrid_search.search(
        db,
        uuid.uuid4(),
        [],
        [],
        top_k=5,
    )

    assert len(results) == 5

# BUG-004: 최대 검색 결과 0개 요청
def test_search_top_k_zero(search_setup):
    db = search_setup([
        ("https://a.example", 0, 0.8, 0.5)
    ])

    results = hybrid_search.search(
        db,
        uuid.uuid4(),
        [],
        [],
        top_k=0,
    )

    assert results == []