/**
 * Query hooks for organization-scoped REST resources (list, create, update, deactivate).
 * Every query key starts with the resource and the organization, so switching
 * organization never shows another tenant's cached data.
 */
import {
  keepPreviousData,
  useMutation,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";

import { api } from "@/api/client";
import { getOrganizationId } from "@/api/organization";

export type Page<T> = {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
};

export type ListParams = Record<string, string | number | boolean | undefined | null>;

function cleanParams(params: ListParams) {
  return Object.fromEntries(
    Object.entries(params).filter(([, value]) => value !== undefined && value !== null && value !== ""),
  );
}

export function resourceKey(resource: string, ...rest: unknown[]) {
  return [resource, getOrganizationId(), ...rest];
}

export function useList<T>(resource: string, params: ListParams = {}, enabled = true) {
  const cleaned = cleanParams(params);
  return useQuery({
    queryKey: resourceKey(resource, "list", cleaned),
    queryFn: async () => (await api.get<Page<T>>(`/${resource}/`, { params: cleaned })).data,
    placeholderData: keepPreviousData,
    enabled,
  });
}

/** Loads all rows (up to 100) for select inputs, for example the categories of a form. */
export function useOptions<T>(resource: string, params: ListParams = {}, enabled = true) {
  return useList<T>(resource, { page_size: 100, ...params }, enabled);
}

export function useDetail<T>(resource: string, id: number | string | undefined) {
  return useQuery({
    queryKey: resourceKey(resource, "detail", id),
    queryFn: async () => (await api.get<T>(`/${resource}/${id}/`)).data,
    enabled: id !== undefined,
  });
}

export function useSave<T, TInput = Partial<T>>(resource: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async ({ id, data }: { id?: number; data: TInput }) => {
      const response = id
        ? await api.patch<T>(`/${resource}/${id}/`, data)
        : await api.post<T>(`/${resource}/`, data);
      return response.data;
    },
    onSuccess: () => queryClient.invalidateQueries({ queryKey: [resource] }),
  });
}

/** DELETE: deactivates business records, deletes units. */
export function useRemove(resource: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (id: number) => api.delete(`/${resource}/${id}/`),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: [resource] }),
  });
}
