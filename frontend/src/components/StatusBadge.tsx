import { useTranslation } from "react-i18next";

import { Badge, type Tone } from "./badges";

const TONES: Record<string, Tone> = {
  DRAFT: "gray",
  SUBMITTED: "yellow",
  APPROVED: "blue",
  CONFIRMED: "blue",
  PARTIALLY_RECEIVED: "purple",
  IN_TRANSIT: "purple",
  RECEIVED: "green",
  DISPATCHED: "green",
  REJECTED: "red",
  CANCELLED: "red",
};

/** A document status, translated from `<namespace>:status.<STATUS>`. */
export function StatusBadge({ status, namespace }: { status: string; namespace: string }) {
  const { t } = useTranslation(namespace);
  return <Badge tone={TONES[status] ?? "gray"}>{t(`status.${status}`)}</Badge>;
}
