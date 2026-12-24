import {
  AxiosError,
  type AxiosResponse,
  type InternalAxiosRequestConfig,
} from "axios"
import { beforeEach, describe, expect, it, vi } from "vitest"

import { getIdToken } from "@/lib/auth/cognito"
import { api } from "@/lib/api"

vi.mock("@/lib/auth/cognito", () => ({
  getIdToken: vi.fn(),
}))

const mockGetIdToken = vi.mocked(getIdToken)

describe("API authentication interceptor", () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  it("refreshes the token and retries a request after 401", async () => {
    mockGetIdToken
      .mockResolvedValueOnce("old-token")
      .mockResolvedValueOnce("refreshed-token")
      .mockResolvedValue("old-token")

    const authorizationHeaders: (string | undefined)[] = []
    let requestCount = 0

    const adapter = async (
      config: InternalAxiosRequestConfig,
    ): Promise<AxiosResponse> => {
      requestCount++
      authorizationHeaders.push(config.headers.Authorization as string)

      if (requestCount === 1) {
        const response = {
          data: { detail: "Unauthorized" },
          status: 401,
          statusText: "Unauthorized",
          headers: {},
          config,
        }

        throw new AxiosError(
          "Unauthorized",
          "ERR_BAD_REQUEST",
          config,
          undefined,
          response,
        )
      }

      return {
        data: { success: true },
        status: 200,
        statusText: "OK",
        headers: {},
        config,
      }
    }

    const response = await api.get("/test", { adapter })

    expect(response.data.success).toBe(true)
    expect(requestCount).toBe(2)
    expect(authorizationHeaders[0]).toBe("Bearer old-token")
    expect(authorizationHeaders[1]).toBe("Bearer refreshed-token")
    expect(mockGetIdToken).toHaveBeenCalledWith(true)
  })
})