import time

TERMINAL_STATUSES = {"completed", "failed"}


def _wait_for_terminal_status(client, question_id: str, timeout: float = 15.0) -> dict:
    deadline = time.monotonic() + timeout
    body = {}
    while time.monotonic() < deadline:
        response = client.get(f"/api/progress/{question_id}")
        assert response.status_code == 200
        body = response.json()
        if body["status"] in TERMINAL_STATUSES:
            return body
        time.sleep(0.2)
    raise AssertionError(f"question {question_id} did not reach a terminal status in time: {body}")


def test_full_mock_analysis_flow(client):
    analyze_response = client.post(
        "/api/analyze",
        json={
            "question": "25 × 4는 얼마야?",
            "original_question": "25 곱하기 4는 얼마야?",
            "refined_question": "25 × 4는 얼마야?",
            "answer_purpose": "fact_check",
        },
    )
    assert analyze_response.status_code == 202
    created = analyze_response.json()
    assert created["status"] == "queued"
    question_id = created["question_id"]

    progress = _wait_for_terminal_status(client, question_id)
    assert progress["status"] == "completed"
    assert progress["progress_percent"] == 100

    summary_response = client.get(f"/api/result/{question_id}")
    assert summary_response.status_code == 200
    summary = summary_response.json()
    assert summary["status"] == "completed"
    assert 0 <= summary["trust_score"] <= 100
    assert summary["claim_summary"]["total"] > 0

    detail_response = client.get(f"/api/result/{question_id}/detail")
    assert detail_response.status_code == 200
    detail = detail_response.json()
    assert len(detail["claims"]) == summary["claim_summary"]["total"]
    assert len(detail["deterministic_checks"]) > 0
    assert all(c["check_passed"] for c in detail["deterministic_checks"])

    # claim_evidence_relations must be grouped one-entry-per-claim with a
    # nested evidences[] list (not one flat entry per claim/evidence pair) --
    # this is the shape app/schemas/common.py::ClaimEvidenceRelationObject and
    # the frontend's GraphTab rely on.
    relations = detail["claim_evidence_relations"]
    assert len(relations) == len(detail["claims"])
    for relation in relations:
        assert "claim_text" in relation
        assert "verification_status" in relation
        assert isinstance(relation["evidences"], list)
        for evidence_ref in relation["evidences"]:
            assert set(evidence_ref.keys()) == {"evidence_id", "title", "domain"}

    history_response = client.get("/api/history")
    assert history_response.status_code == 200
    history = history_response.json()
    assert any(item["question_id"] == question_id for item in history["items"])

    reanalyze_response = client.post(
        f"/api/reanalyze/{question_id}", json={"answer_purpose": "risk_analysis"}
    )
    assert reanalyze_response.status_code == 202
    reanalyzed = reanalyze_response.json()
    assert reanalyzed["original_question_id"] == question_id
    new_question_id = reanalyzed["question_id"]
    assert new_question_id != question_id

    _wait_for_terminal_status(client, new_question_id)
    new_summary = client.get(f"/api/result/{new_question_id}").json()
    assert new_summary["answer_purpose"] == "risk_analysis"

    original_summary_again = client.get(f"/api/result/{question_id}").json()
    assert original_summary_again["answer_purpose"] == "fact_check"
    assert original_summary_again["trust_score"] == summary["trust_score"]


def test_result_not_found(client):
    response = client.get("/api/result/00000000-0000-0000-0000-000000000000")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "QUESTION_NOT_FOUND"


def test_result_not_ready(client, monkeypatch):
    from app.services import pipeline

    # Arrange
    def fake_run_pipeline(question_id):
        pass

    monkeypatch.setattr(
        pipeline,
        "run_pipeline",
        fake_run_pipeline,
    )

    payload = {
        "question": "25 × 4는 얼마야?",
        "original_question": "25 × 4는 얼마야?",
        "answer_purpose": "fact_check",
    }

    # Act - 분석 접수
    analyze_response = client.post(
        "/api/analyze",
        json=payload,
    )

    # Assert - 분석 접수 검증
    assert analyze_response.status_code == 202

    created = analyze_response.json()
    assert created["status"] == "queued"

    question_id = created["question_id"]

    try:
        # Act - 결과 조회
        response = client.get(f"/api/result/{question_id}")

        # Assert - 미완료 결과 조회 검증
        assert response.status_code == 409
        assert response.json()["error"]["code"] == "RESULT_NOT_READY"
    finally:
        # 실제 분석을 실행해 테스트용 대기 작업을 정리
        monkeypatch.undo()
        pipeline.run_pipeline(question_id)



def test_demo_unsupported_question(client):
    # Arrange
    payload = {
        "question": "테스트용 질문입니다",
        "original_question": "테스트용 질문입니다",
        "answer_purpose": "fact_check",
    }

    # Act
    response = client.post("/api/analyze", json=payload)

    # Assert
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "DEMO_UNSUPPORTED"
