from enum import StrEnum


class AnswerPurpose(StrEnum):
    fact_check = "fact_check"
    concept_understanding = "concept_understanding"
    decision_support = "decision_support"
    evidence_focused = "evidence_focused"
    risk_analysis = "risk_analysis"


class QuestionType(StrEnum):
    calculation = "calculation"
    simple_fact = "simple_fact"
    comparison = "comparison"
    current_information = "current_information"
    medical = "medical"
    legal = "legal"
    recommendation = "recommendation"
    opinion = "opinion"
    general = "general"


class VerificationBasis(StrEnum):
    deterministic = "deterministic"
    authoritative_fact = "authoritative_fact"
    web_evidence = "web_evidence"
    mixed = "mixed"
    subjective = "subjective"


class ClaimType(StrEnum):
    fact = "fact"
    numeric = "numeric"
    calculation = "calculation"
    definition = "definition"
    comparison = "comparison"
    cause_effect = "cause_effect"
    latest_info = "latest_info"
    recommendation = "recommendation"
    opinion = "opinion"


class ClaimImportance(StrEnum):
    core = "core"
    supporting = "supporting"


class VerificationStatus(StrEnum):
    pending = "pending"
    verified = "verified"
    weak_evidence = "weak_evidence"
    unsupported = "unsupported"
    contradicted = "contradicted"


class SourceType(StrEnum):
    deterministic_verifier = "deterministic_verifier"
    official = "official"
    government = "government"
    academic = "academic"
    paper = "paper"
    documentation = "documentation"
    news = "news"
    blog = "blog"
    community = "community"
    unknown = "unknown"


ANSWER_PURPOSE_VALUES = [e.value for e in AnswerPurpose]
QUESTION_TYPE_VALUES = [e.value for e in QuestionType]
VERIFICATION_BASIS_VALUES = [e.value for e in VerificationBasis]
CLAIM_TYPE_VALUES = [e.value for e in ClaimType]
CLAIM_IMPORTANCE_VALUES = [e.value for e in ClaimImportance]
VERIFICATION_STATUS_VALUES = [e.value for e in VerificationStatus]
SOURCE_TYPE_VALUES = [e.value for e in SourceType]

# 7-step display pipeline shown on the loading screen, in order.
DISPLAY_STEP_ORDER: list[tuple[str, str]] = [
    ("question_analysis", "질문 분석"),
    ("ai_generation", "AI 답변 생성"),
    ("claim_extraction", "Claim 추출"),
    ("evidence_search", "외부 근거 검색"),
    ("hybrid_search", "Hybrid Search"),
    ("claim_verification", "Claim 검증"),
    ("final_answer", "최종 답변 생성"),
]

# Detailed backend pipeline stages, in execution order, mapped to a display
# stage and the progress_percent reached once that stage completes.
PIPELINE_STEPS: list[tuple[str, str, int]] = [
    ("question_analysis", "question_analysis", 5),
    ("ai_generation", "ai_generation", 25),
    ("claim_extraction", "claim_extraction", 32),
    ("claim_consolidation", "claim_extraction", 36),
    ("verification_strategy", "claim_extraction", 40),
    ("deterministic_verification", "evidence_search", 46),
    ("search_query_generation", "evidence_search", 50),
    ("evidence_search", "evidence_search", 58),
    ("chunking", "hybrid_search", 68),
    ("embedding", "hybrid_search", 74),
    ("evidence_selection", "hybrid_search", 84),
    ("claim_verification", "claim_verification", 89),
    ("cross_review", "claim_verification", 92),
    ("risk_analysis", "claim_verification", 94),
    ("final_answer", "final_answer", 98),
    ("result_storage", "final_answer", 99),
    ("completed", "final_answer", 100),
]
