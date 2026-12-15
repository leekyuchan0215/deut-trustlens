import {
  AnalyzeRequest,
  AnalyzeResponse,
  ApiError,
  ApiErrorBody,
  HealthResponse,
  HistoryQuery,
  HistoryResponse,
  ProgressResponse,
  ReanalyzeRequest,
  ReanalyzeResponse,
  RefinePromptRequest,
  RefinePromptResponse,
  ResultDetailResponse,
  ResultSummaryResponse,
} from "@/lib/types";

const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL ?? "";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      signal: AbortSignal.timeout(90000),
      ...init,
      headers: {
        "Content-Type": "application/json",
        ...init?.headers,
      },
    });
  } catch {
    throw new ApiError(
      { code: "NETWORK_ERROR", message: "서버에 연결할 수 없습니다.", details: null },
      undefined,
    );
  }

  if (!response.ok) {
    let body: ApiErrorBody | null = null;
    try {
      body = (await response.json()) as ApiErrorBody;
    } catch {
      // ignore parse failure, fall through to generic error
    }
    if (body?.error) {
      throw new ApiError(body.error, response.status);
    }
    throw new ApiError(
      { code: "UNKNOWN_ERROR", message: `요청이 실패했습니다. (${response.status})`, details: null },
      response.status,
    );
  }

  if (response.status === 204) {
    return undefined as T;
  }
  return (await response.json()) as T;
}

export const api = {
  async health(): Promise<HealthResponse> {
    return request<HealthResponse>("/api/v1/health");
  },

  async refinePrompt(body: RefinePromptRequest): Promise<RefinePromptResponse> {
    return request<RefinePromptResponse>("/api/refine-prompt", {
      method: "POST",
      body: JSON.stringify(body),
    });
  },

  async analyze(body: AnalyzeRequest): Promise<AnalyzeResponse> {
    return request<AnalyzeResponse>("/api/analyze", {
      method: "POST",
      body: JSON.stringify(body),
    });
  },

  async progress(questionId: string): Promise<ProgressResponse> {
    return request<ProgressResponse>(`/api/progress/${questionId}`);
  },

  async resultSummary(questionId: string): Promise<ResultSummaryResponse> {
    return request<ResultSummaryResponse>(`/api/result/${questionId}`);
  },

  async resultDetail(questionId: string): Promise<ResultDetailResponse> {
    return request<ResultDetailResponse>(`/api/result/${questionId}/detail`);
  },

  async history(query: HistoryQuery): Promise<HistoryResponse> {
    const params = new URLSearchParams();
    Object.entries(query).forEach(([key, value]) => {
      if (value !== undefined && value !== null && value !== "") {
        params.set(key, String(value));
      }
    });
    return request<HistoryResponse>(`/api/history?${params.toString()}`);
  },

  async reanalyze(questionId: string, body?: ReanalyzeRequest): Promise<ReanalyzeResponse> {
    return request<ReanalyzeResponse>(`/api/reanalyze/${questionId}`, {
      method: "POST",
      body: JSON.stringify(body ?? {}),
    });
  },
};

export { ApiError };
