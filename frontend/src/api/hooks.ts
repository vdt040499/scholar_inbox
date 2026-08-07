import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api } from './client'
import type { DigestOut, HealthOut, OnboardingPaperOut, RatingIn, UserCreateOut, UserOut } from './types'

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
