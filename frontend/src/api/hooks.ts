import { useInfiniteQuery, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api } from './client'
import type {
  DigestOut,
  HealthOut,
  OnboardingPaperOut,
  RatedPapersOut,
  RatingIn,
  RecommendJobOut,
  UserCreateOut,
  UserOut,
} from './types'

const RATED_PAPERS_PAGE_SIZE = 20

export function useUsers() {
  return useQuery({
    queryKey: ['users'],
    queryFn: () => api.get<UserOut[]>('/api/users'),
  })
}

export function useCreateUser() {
  return useMutation({
    mutationFn: () => api.post<UserCreateOut>('/api/users', {}),
  })
}

export function useOnboardingPapers(userId: number | undefined) {
  return useQuery({
    queryKey: ['onboarding-papers', userId],
    queryFn: () => api.get<OnboardingPaperOut[]>(`/api/onboarding/papers?user_id=${userId}`),
    enabled: userId !== undefined,
    staleTime: Infinity,
  })
}

export function useDigest(userId: number | undefined, date?: string) {
  return useQuery({
    queryKey: ['digest', userId, date ?? 'latest'],
    queryFn: () => api.get<DigestOut>(`/api/users/${userId}/digest${date ? `?date=${date}` : ''}`),
    enabled: userId !== undefined,
  })
}

export function useHealth() {
  return useQuery({
    queryKey: ['health'],
    queryFn: () => api.get<HealthOut>('/api/health'),
    refetchInterval: 60_000,
  })
}

export function useRatedPapers(userId: number | undefined) {
  return useInfiniteQuery({
    queryKey: ['rated-papers', userId],
    queryFn: ({ pageParam }) =>
      api.get<RatedPapersOut>(
        `/api/users/${userId}/ratings?limit=${RATED_PAPERS_PAGE_SIZE}&offset=${pageParam}`,
      ),
    initialPageParam: 0,
    getNextPageParam: (lastPage, allPages) =>
      lastPage.has_more ? allPages.length * RATED_PAPERS_PAGE_SIZE : undefined,
    enabled: userId !== undefined,
  })
}

export function useTriggerRecommend(userId: number | undefined) {
  return useMutation({
    mutationFn: () => api.post<RecommendJobOut>(`/api/users/${userId}/recommend`, {}),
  })
}

export function useRecommendStatus(userId: number | undefined, enabled: boolean) {
  return useQuery({
    queryKey: ['recommend-status', userId],
    queryFn: () => api.get<RecommendJobOut>(`/api/users/${userId}/recommend/status`),
    enabled: enabled && userId !== undefined,
    refetchInterval: (query) => (query.state.data?.status === 'running' ? 2000 : false),
  })
}

export function useRatePaper(userId: number | undefined, date?: string) {
  const queryClient = useQueryClient()
  const queryKey = ['digest', userId, date ?? 'latest']

  return useMutation({
    mutationFn: (rating: RatingIn) => api.post('/api/ratings', rating),
    onMutate: async (rating: RatingIn) => {
      await queryClient.cancelQueries({ queryKey })
      const previous = queryClient.getQueryData<DigestOut>(queryKey)

      queryClient.setQueryData<DigestOut>(queryKey, (old) =>
        old
          ? {
              ...old,
              items: old.items.map((item) =>
                item.arxiv_id === rating.arxiv_id ? { ...item, user_rating: rating.rating } : item,
              ),
            }
          : old,
      )

      return { previous }
    },
    onError: (_err, _rating, context) => {
      if (context?.previous) queryClient.setQueryData(queryKey, context.previous)
    },
  })
}
