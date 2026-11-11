import { useQuery } from "@tanstack/react-query";

import { rootApi } from "@/api/client";
import type { components } from "@/api/schema";

type Health = components["schemas"]["Health"];

export function HomePage() {
  const health = useQuery({
    queryKey: ["health"],
    queryFn: async () => (await rootApi.get<Health>("/health/")).data,
  });

  return (
    <main className="mx-auto max-w-xl p-8">
      <h1 className="mb-4 text-2xl font-bold">Inventory</h1>
      <p>
        API:{" "}
        {health.isLoading ? "..." : health.isError ? "unreachable" : health.data?.status}
      </p>
    </main>
  );
}
