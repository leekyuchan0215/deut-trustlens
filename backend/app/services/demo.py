"""Local provider samples. No network clients or saved analysis results."""

import re
from hashlib import sha256

from app.agents.schemas import (
    ClaimVerificationOutput,
    DeterministicExtractionOutput,
    EvidenceEvaluationOutput,
    ExtractedClaim,
)
from app.core.errors import ApiError
from app.models.document_embedding import EMBEDDING_DIMENSION
from app.services.question_analysis import classify_question, refine_question
from app.services.tavily_service import TavilyResult
from app.utils.enums import ANSWER_PURPOSE_VALUES

SAMPLES = {
    "25 × 4는 얼마야?": ("25 * 4", "100"),
    "12 + 8은 얼마인가요?": ("12 + 8", "20"),
    "Python의 len 함수는 무엇을 반환하나요?": ("len", "len 함수는 객체의 항목 수를 반환합니다."),
    "달빛 도서관의 이용 시간은?": ("도서관", "달빛 도서관은 오후 9시에 닫습니다."),
}
PROVIDERS = ("gpt", "claude", "gemini")


def resolve(text: str) -> tuple[str, str]:
    for title, sample in SAMPLES.items():
        if title == text.strip() or any(
            text == refine_question(title, p, classify_question(title)[0]) for p in ANSWER_PURPOSE_VALUES
        ):
            return sample
    raise ApiError("DEMO_UNSUPPORTED", "데모에서는 홈의 예시 질문만 지원합니다.", 422)


class DemoEmbedding:
    """Stable token counts in the same vector space for documents and queries."""

    model_name = "demo-token-hash-v1"

    def embed(self, texts: list[str]) -> list[list[float]]:
        vectors = []
        for text in texts:
            vector = [0.0] * EMBEDDING_DIMENSION
            for token in re.findall(r"\w+", text.casefold()):
                bucket = int.from_bytes(sha256(token.encode()).digest()[:4], "big") % EMBEDDING_DIMENSION
                vector[bucket] += 1.0
            vectors.append(vector)
        return vectors


class DemoJudge:
    provider = "demo"
    model_name = "sample-v1"

    def __init__(self, text: str):
        self.expression, self.answer = resolve(text)
        self.query = text + " " + self.expression
        self.math = self.answer.isdigit()

    def response(self, provider: str) -> str:
        prefix = {"gpt": "답변", "claude": "풀이", "gemini": "요약"}[provider]
        body = f"{self.expression} = {self.answer}" if self.math else self.answer
        # Intentional disagreement in the sample responses, not in verdicts.
        if self.expression == "12 + 8" and provider == "gemini":
            body = f"{self.expression} = 21"
        return f"{prefix} · {body}"

    def extract(self, response: str) -> ExtractedClaim:
        body = response.split(" · ", 1)[1]
        return ExtractedClaim(
            claim_text=body,
            normalized_claim=body,
            claim_type="calculation" if self.math else "fact",
            importance="core",
            verification_basis="deterministic" if self.math else "web_evidence",
        )

    def calculation(self, claim: str) -> DeterministicExtractionOutput:
        return DeterministicExtractionOutput(
            check_type="calculator",
            input_expression=claim.split(" = ")[0],
            ai_claimed_result=claim.split(" = ")[1],
        )

    def search(self) -> list[TavilyResult]:
        if self.expression != "len":
            return []
        excerpts = [
            ("range", "range objects support indexing and len() for sequences."),
            ("len", "len(s) — Return the length (the number of items) of an object."),
        ]
        return [
            TavilyResult(
                f"Python {name} (데모 자료)",
                f"https://docs.python.org/3/library/functions.html#{name}",
                "docs.python.org",
                content,
                "documentation",
                None,
                self.expression,
                sha256(content.encode()).hexdigest(),
            )
            for name, content in excerpts
        ]

    def evaluate(self, candidates: list[dict]) -> EvidenceEvaluationOutput:
        return EvidenceEvaluationOutput(
            selected_evidences=[
                dict(
                    evidence_id=c["evidence_id"],
                    source_type=c["source_type"],
                    relation="support",
                    source_quality_score=90,
                    directness_score=95,
                    support_score=95,
                    selection_reason="모의 Judge · 함수 정의 발췌",
                )
                for c in candidates
                if "number of items" in c["snippet"]
            ]
        )

    def verify(self, evidence: list[dict]) -> ClaimVerificationOutput:
        return ClaimVerificationOutput(
            verification_basis="web_evidence",
            verification_status="verified",
            verification_confidence=95,
            verification_reason="모의 Judge · 항목 수를 반환한다는 정의와 일치합니다.",
            evidence_ids=[e["evidence_id"] for e in evidence],
        )
