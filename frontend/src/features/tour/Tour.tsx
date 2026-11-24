import { type CSSProperties, useCallback, useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";

import { Button } from "@/components/form";
import { hasRole, type Role } from "@/features/organizations/OrganizationProvider";
import { formatNumber } from "@/lib/format";

import { type TourStep, tourSteps } from "./steps";

const CARD_WIDTH = 340;
const GAP = 12; // between the highlighted element and the card
const PADDING = 6; // around the highlighted element
const MARGIN = 8; // between the card and the window edge

type Props = {
  role: Role | null;
  onClose: () => void;
  steps?: TourStep[];
};

function findTarget(step: TourStep): HTMLElement | null {
  return step.target ? document.querySelector<HTMLElement>(`[data-tour="${step.target}"]`) : null;
}

function clamp(value: number, min: number, max: number) {
  return Math.max(min, Math.min(value, max));
}

/**
 * Where the card goes. Menu items in the sidebar get the card beside them, on the side the
 * text flows to (right in English, left in Persian). Everything else gets it below, or above
 * when there is no room below.
 */
function placeCard(rect: DOMRect, inSidebar: boolean, cardHeight: number, rtl: boolean) {
  const width = window.innerWidth;
  const height = window.innerHeight;
  const maxLeft = Math.max(MARGIN, width - CARD_WIDTH - MARGIN);
  const maxTop = Math.max(MARGIN, height - cardHeight - MARGIN);

  if (inSidebar) {
    const left = rtl ? rect.left - GAP - CARD_WIDTH : rect.right + GAP;
    return { top: clamp(rect.top - PADDING, MARGIN, maxTop), left: clamp(left, MARGIN, maxLeft) };
  }
  const below = rect.bottom + GAP + PADDING;
  const top = below + cardHeight <= height - MARGIN ? below : rect.top - GAP - PADDING - cardHeight;
  // Align the card with the element's start edge.
  const left = rtl ? rect.right - CARD_WIDTH : rect.left;
  return { top: clamp(top, MARGIN, maxTop), left: clamp(left, MARGIN, maxLeft) };
}

/** A step-by-step tour of the main screen. It only highlights things; it never changes data. */
export function Tour({ role, onClose, steps = tourSteps }: Props) {
  const { t, i18n } = useTranslation("tour");
  const rtl = i18n.dir() === "rtl";
  const [visible, setVisible] = useState<TourStep[] | null>(null);
  const [index, setIndex] = useState(0);
  const [rect, setRect] = useState<DOMRect | null>(null);
  const [cardStyle, setCardStyle] = useState<CSSProperties>({});
  const cardRef = useRef<HTMLDivElement>(null);
  const nextRef = useRef<HTMLButtonElement>(null);

  // Decide once, after the page has been drawn, which steps apply to this user and this page.
  useEffect(() => {
    const frame = requestAnimationFrame(() =>
      setVisible(
        steps.filter(
          (step) => (!step.roles || hasRole(role, step.roles)) && (!step.target || findTarget(step)),
        ),
      ),
    );
    return () => cancelAnimationFrame(frame);
  }, [steps, role]);

  const step = visible?.[index];
  const isLast = visible !== null && index === visible.length - 1;

  const position = useCallback(() => {
    if (!step) return;
    const target = findTarget(step);
    const card = cardRef.current;
    const cardHeight = card?.offsetHeight ?? 200;
    if (!target) {
      setRect(null);
      setCardStyle({ top: "50%", left: "50%", transform: "translate(-50%, -50%)" });
      return;
    }
    const box = target.getBoundingClientRect();
    setRect(box);
    setCardStyle(placeCard(box, target.closest("aside") !== null, cardHeight, rtl));
  }, [step, rtl]);

  // Bring the element into view, then place the card; again whenever the window changes.
  useEffect(() => {
    if (!step) return;
    findTarget(step)?.scrollIntoView?.({ block: "nearest" });
    // Measure after the card is drawn, so its real height is known.
    const frame = requestAnimationFrame(position);
    window.addEventListener("resize", position);
    window.addEventListener("scroll", position, true);
    return () => {
      cancelAnimationFrame(frame);
      window.removeEventListener("resize", position);
      window.removeEventListener("scroll", position, true);
    };
  }, [step, position]);

  useEffect(() => {
    nextRef.current?.focus();
  }, [index]);

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => event.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  if (!visible || !step) return null;

  const lang = i18n.language;
  return (
    <div className="fixed inset-0 z-50">
      {rect ? (
        <div
          aria-hidden="true"
          className="pointer-events-none fixed rounded-lg ring-2 ring-blue-400 transition-all duration-200"
          style={{
            top: rect.top - PADDING,
            left: rect.left - PADDING,
            width: rect.width + PADDING * 2,
            height: rect.height + PADDING * 2,
            boxShadow: "0 0 0 9999px rgba(17, 24, 39, 0.55)",
          }}
        />
      ) : (
        <div aria-hidden="true" className="fixed inset-0 bg-gray-900/55" />
      )}
      <div
        ref={cardRef}
        role="dialog"
        aria-modal="true"
        aria-labelledby="tour-title"
        aria-describedby="tour-body"
        className="fixed rounded-lg bg-white p-5 shadow-xl"
        style={{ width: `min(${CARD_WIDTH}px, calc(100vw - ${MARGIN * 2}px))`, ...cardStyle }}
      >
        <div className="mb-1 text-xs text-gray-500">
          {t("progress", {
            current: formatNumber(index + 1, lang),
            total: formatNumber(visible.length, lang),
          })}
        </div>
        <h2 id="tour-title" className="mb-2 text-lg font-semibold">
          {t(`steps.${step.id}.title`)}
        </h2>
        <p id="tour-body" className="text-sm leading-6 text-gray-700">
          {t(`steps.${step.id}.body`)}
        </p>
        <div className="mt-4 flex items-center gap-2">
          {!isLast && (
            <button type="button" className="me-auto text-sm text-gray-500 hover:underline" onClick={onClose}>
              {t("skip")}
            </button>
          )}
          {isLast && <span className="me-auto" />}
          {index > 0 && (
            <Button variant="secondary" onClick={() => setIndex(index - 1)}>
              {t("back")}
            </Button>
          )}
          <Button ref={nextRef} onClick={() => (isLast ? onClose() : setIndex(index + 1))}>
            {isLast ? t("finish") : t("next")}
          </Button>
        </div>
      </div>
    </div>
  );
}
