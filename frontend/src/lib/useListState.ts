import { useCallback, useState } from "react";

/** Search, ordering, page and extra filters of a list page. Changing a filter resets the page. */
export function useListState(defaultOrdering = "", initialFilters: Record<string, string> = {}) {
  const [search, setSearchState] = useState("");
  const [ordering, setOrderingState] = useState(defaultOrdering);
  const [page, setPage] = useState(1);
  const [filters, setFilters] = useState<Record<string, string>>(initialFilters);

  const setSearch = useCallback((value: string) => {
    setSearchState(value);
    setPage(1);
  }, []);

  const setOrdering = useCallback((value: string) => {
    setOrderingState(value);
    setPage(1);
  }, []);

  const setFilter = useCallback((name: string, value: string) => {
    setFilters((current) => ({ ...current, [name]: value }));
    setPage(1);
  }, []);

  return {
    search,
    setSearch,
    ordering,
    setOrdering,
    page,
    setPage,
    filters,
    setFilter,
    params: { search, ordering, page, ...filters },
  };
}
